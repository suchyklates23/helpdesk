import os
from functools import wraps

import mysql.connector
from dotenv import load_dotenv
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect
from mysql.connector import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

if not app.config["SECRET_KEY"]:
    raise RuntimeError("Ustaw SECRET_KEY w pliku .env")

csrf = CSRFProtect(app)

STATUS = {
    "new": "Nowe",
    "in_progress": "W trakcie",
    "resolved": "Rozwiązane"
}

PRIORITY = {
    "low": "Niski",
    "medium": "Średni",
    "high": "Wysoki"
}


def connect_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "helpdesk")
    )


def login_required(view):
    @wraps(view)
    def check_login(*args, **kwargs):
        if not g.user:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return check_login


@app.before_request
def load_user():
    g.user = None

    if "user_id" in session:
        db = connect_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute(
            "SELECT id, name, email, role FROM users WHERE id = %s",
            (session["user_id"],)
        )
        g.user = cursor.fetchone()
        cursor.close()
        db.close()


@app.context_processor
def template_data():
    return {"STATUS": STATUS, "PRIORITY": PRIORITY}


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
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if not name or not email or len(password) < 8:
            flash("Wypełnij pola. Hasło musi mieć minimum 8 znaków.")
        else:
            db = connect_db()
            cursor = db.cursor()

            try:
                cursor.execute(
                    "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
                    (name, email, generate_password_hash(password))
                )
                db.commit()
                session["user_id"] = cursor.lastrowid
                return redirect(url_for("dashboard"))
            except IntegrityError:
                flash("Konto z takim adresem e-mail już istnieje.")
            finally:
                cursor.close()
                db.close()

    return render_template("konto.html", register=True)


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        db = connect_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        db.close()

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))

        flash("Nieprawidłowy e-mail lub hasło.")

    return render_template("konto.html", register=False)


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    status = request.args.get("status", "")
    priority = request.args.get("priority", "")

    sql = """
        SELECT tickets.*, users.name AS author
        FROM tickets
        JOIN users ON tickets.user_id = users.id
    """
    conditions = []
    values = []

    if g.user["role"] != "admin":
        conditions.append("tickets.user_id = %s")
        values.append(g.user["id"])

    if status in STATUS:
        conditions.append("tickets.status = %s")
        values.append(status)
    else:
        status = ""

    if priority in PRIORITY:
        conditions.append("tickets.priority = %s")
        values.append(priority)
    else:
        priority = ""

    if conditions:
        sql += " WHERE " + " AND ".join(conditions)

    sql += " ORDER BY tickets.created_at DESC"

    db = connect_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute(sql, tuple(values))
    tickets = cursor.fetchall()
    cursor.close()
    db.close()

    return render_template(
        "dashboard.html",
        tickets=tickets,
        selected_status=status,
        selected_priority=priority
    )


def find_ticket(ticket_id):
    db = connect_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT tickets.*, users.name AS author
        FROM tickets
        JOIN users ON tickets.user_id = users.id
        WHERE tickets.id = %s
        """,
        (ticket_id,)
    )
    ticket = cursor.fetchone()
    cursor.close()
    db.close()

    if not ticket:
        abort(404)

    if g.user["role"] != "admin" and ticket["user_id"] != g.user["id"]:
        abort(403)

    return ticket


@app.route("/tickets/new", methods=["GET", "POST"])
@login_required
def new_ticket():
    if request.method == "POST":
        title = request.form["title"].strip()
        description = request.form["description"].strip()
        priority = request.form.get("priority", "medium")

        if not title or not description:
            flash("Podaj tytuł i opis zgłoszenia.")
        elif priority not in PRIORITY:
            flash("Nieprawidłowy priorytet.")
        else:
            db = connect_db()
            cursor = db.cursor()
            cursor.execute(
                """
                INSERT INTO tickets (user_id, title, description, priority)
                VALUES (%s, %s, %s, %s)
                """,
                (g.user["id"], title, description, priority)
            )
            db.commit()
            cursor.close()
            db.close()
            return redirect(url_for("dashboard"))

    return render_template("ticket.html", ticket=None, mode="new")


@app.route("/tickets/<int:ticket_id>")
@login_required
def ticket_details(ticket_id):
    ticket = find_ticket(ticket_id)
    return render_template("ticket.html", ticket=ticket, mode="view")


@app.route("/tickets/<int:ticket_id>/edit", methods=["GET", "POST"])
@login_required
def edit_ticket(ticket_id):
    ticket = find_ticket(ticket_id)

    if request.method == "POST":
        title = request.form["title"].strip()
        description = request.form["description"].strip()
        priority = request.form.get("priority", "medium")
        status = ticket["status"]

        if g.user["role"] == "admin":
            status = request.form.get("status", status)

        if not title or not description:
            flash("Podaj tytuł i opis zgłoszenia.")
        elif priority not in PRIORITY or status not in STATUS:
            flash("Nieprawidłowe dane.")
        else:
            db = connect_db()
            cursor = db.cursor()
            cursor.execute(
                """
                UPDATE tickets
                SET title = %s, description = %s, priority = %s, status = %s
                WHERE id = %s
                """,
                (title, description, priority, status, ticket_id)
            )
            db.commit()
            cursor.close()
            db.close()
            return redirect(url_for("ticket_details", ticket_id=ticket_id))

        ticket["title"] = title
        ticket["description"] = description
        ticket["priority"] = priority
        ticket["status"] = status

    return render_template("ticket.html", ticket=ticket, mode="edit")


@app.route("/tickets/<int:ticket_id>/delete", methods=["POST"])
@login_required
def delete_ticket(ticket_id):
    if g.user["role"] != "admin":
        abort(403)

    db = connect_db()
    cursor = db.cursor()
    cursor.execute("DELETE FROM tickets WHERE id = %s", (ticket_id,))
    db.commit()
    cursor.close()
    db.close()

    return redirect(url_for("dashboard"))


@app.errorhandler(mysql.connector.Error)
def database_error(error):
    app.logger.error("Blad bazy danych: %s", error)
    return "Nie udalo sie polaczyc z baza danych. Sprawdz ustawienia w pliku .env.", 500


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")
