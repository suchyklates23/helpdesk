import os
from functools import wraps

import mysql.connector
from dotenv import load_dotenv
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect
from mysql.connector import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_connection

load_dotenv()

app = Flask(__name__)
secret_key = os.getenv("SECRET_KEY")
if not secret_key:
    raise RuntimeError("Brak SECRET_KEY. Skopiuj .env.example do .env i ustaw własny klucz.")

app.config["SECRET_KEY"] = secret_key
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.getenv("COOKIE_SECURE", "0") == "1"

csrf = CSRFProtect(app)

STATUSES = {
    "new": "Nowe",
    "in_progress": "W trakcie",
    "resolved": "Rozwiązane",
}

PRIORITIES = {
    "low": "Niski",
    "medium": "Średni",
    "high": "Wysoki",
}


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        return view(**kwargs)

    return wrapped_view


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped_view(**kwargs):
        if g.user["role"] != "admin":
            abort(403)
        return view(**kwargs)

    return wrapped_view


@app.before_request
def load_user():
    user_id = session.get("user_id")
    g.user = None

    if user_id is not None:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT id, name, email, role FROM users WHERE id = %s",
            (user_id,),
        )
        g.user = cursor.fetchone()
        cursor.close()
        connection.close()


@app.context_processor
def add_template_data():
    return {
        "statuses": STATUSES,
        "priorities": PRIORITIES,
    }


@app.route("/")
def index():
    if g.user:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Wypełnij wszystkie pola.", "error")
        elif len(password) < 8:
            flash("Hasło musi mieć co najmniej 8 znaków.", "error")
        else:
            connection = get_connection()
            cursor = connection.cursor()

            try:
                cursor.execute(
                    "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
                    (name, email, generate_password_hash(password)),
                )
                connection.commit()
                user_id = cursor.lastrowid
                session.clear()
                session["user_id"] = user_id
                flash("Konto zostało utworzone.", "success")
                return redirect(url_for("dashboard"))
            except IntegrityError:
                flash("Konto z takim adresem e-mail już istnieje.", "error")
            finally:
                cursor.close()
                connection.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        connection.close()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Nieprawidłowy e-mail lub hasło.", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("Wylogowano.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    status = request.args.get("status", "")
    priority = request.args.get("priority", "")

    query = """
        SELECT tickets.*, users.name AS creator_name
        FROM tickets
        JOIN users ON tickets.user_id = users.id
    """
    conditions = []
    values = []

    if g.user["role"] != "admin":
        conditions.append("tickets.user_id = %s")
        values.append(g.user["id"])

    if status in STATUSES:
        conditions.append("tickets.status = %s")
        values.append(status)
    else:
        status = ""

    if priority in PRIORITIES:
        conditions.append("tickets.priority = %s")
        values.append(priority)
    else:
        priority = ""

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY tickets.created_at DESC"

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute(query, tuple(values))
    tickets = cursor.fetchall()
    cursor.close()
    connection.close()

    return render_template(
        "dashboard.html",
        tickets=tickets,
        selected_status=status,
        selected_priority=priority,
    )


@app.route("/tickets/new", methods=["GET", "POST"])
@login_required
def new_ticket():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        priority = request.form.get("priority", "medium")

        if not title or not description:
            flash("Podaj tytuł i opis zgłoszenia.", "error")
        elif priority not in PRIORITIES:
            flash("Wybierz prawidłowy priorytet.", "error")
        else:
            connection = get_connection()
            cursor = connection.cursor()
            cursor.execute(
                """
                INSERT INTO tickets (user_id, title, description, priority)
                VALUES (%s, %s, %s, %s)
                """,
                (g.user["id"], title, description, priority),
            )
            connection.commit()
            cursor.close()
            connection.close()
            flash("Zgłoszenie zostało dodane.", "success")
            return redirect(url_for("dashboard"))

    return render_template("ticket_form.html", ticket=None)


def get_ticket(ticket_id):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT tickets.*, users.name AS creator_name, users.email AS creator_email
        FROM tickets
        JOIN users ON tickets.user_id = users.id
        WHERE tickets.id = %s
        """,
        (ticket_id,),
    )
    ticket = cursor.fetchone()
    cursor.close()
    connection.close()

    if ticket is None:
        abort(404)

    if g.user["role"] != "admin" and ticket["user_id"] != g.user["id"]:
        abort(403)

    return ticket


@app.route("/tickets/<int:ticket_id>")
@login_required
def ticket_details(ticket_id):
    ticket = get_ticket(ticket_id)
    return render_template("ticket_details.html", ticket=ticket)


@app.route("/tickets/<int:ticket_id>/edit", methods=["GET", "POST"])
@login_required
def edit_ticket(ticket_id):
    ticket = get_ticket(ticket_id)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        priority = request.form.get("priority", "medium")
        status = ticket["status"]

        if g.user["role"] == "admin":
            status = request.form.get("status", ticket["status"])

        if not title or not description:
            flash("Tytuł i opis nie mogą być puste.", "error")
        elif priority not in PRIORITIES or status not in STATUSES:
            flash("Wybrano nieprawidłową wartość.", "error")
        else:
            connection = get_connection()
            cursor = connection.cursor()
            cursor.execute(
                """
                UPDATE tickets
                SET title = %s, description = %s, priority = %s, status = %s
                WHERE id = %s
                """,
                (title, description, priority, status, ticket_id),
            )
            connection.commit()
            cursor.close()
            connection.close()
            flash("Zmiany zostały zapisane.", "success")
            return redirect(url_for("ticket_details", ticket_id=ticket_id))

        ticket["title"] = title
        ticket["description"] = description
        ticket["priority"] = priority
        ticket["status"] = status

    return render_template("ticket_form.html", ticket=ticket)


@app.route("/tickets/<int:ticket_id>/delete", methods=["POST"])
@admin_required
def delete_ticket(ticket_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("DELETE FROM tickets WHERE id = %s", (ticket_id,))
    connection.commit()
    cursor.close()
    connection.close()

    flash("Zgłoszenie zostało usunięte.", "success")
    return redirect(url_for("dashboard"))


@app.errorhandler(403)
def forbidden(error):
    return render_template("error.html", title="Brak dostępu", message="Nie masz uprawnień do tej strony."), 403


@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", title="Nie znaleziono", message="Szukana strona lub zgłoszenie nie istnieje."), 404


@app.errorhandler(mysql.connector.Error)
def database_error(error):
    app.logger.error("Błąd bazy danych: %s", error)
    return render_template(
        "error.html",
        title="Problem z bazą danych",
        message="Nie udało się połączyć z bazą danych. Sprawdź ustawienia i uruchom MySQL.",
    ), 500


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")
