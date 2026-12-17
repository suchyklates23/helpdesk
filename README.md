# HelpDesk – system zgłoszeń IT

Prosta aplikacja webowa do zgłaszania i obsługi problemów technicznych. Projekt wykorzystuje Python, Flask, MySQL, HTML, CSS i JavaScript.

## Funkcje
- Rejestracja i logowanie użytkowników.
- Bezpieczne przechowywanie haseł w postaci hashy.
- Dodawanie i edytowanie zgłoszeń.
- Priorytety: niski, średni i wysoki.
- Statusy: nowe, w trakcie i rozwiązane.
- Filtrowanie zgłoszeń po statusie i priorytecie.
- Panel administratora z podglądem wszystkich zgłoszeń.
- Zmiana statusu i usuwanie zgłoszeń przez administratora.
- Kontrola dostępu do zgłoszeń i ochrona formularzy tokenem CSRF.

## Wymagania
- Python 3.10 lub nowszy.
- MySQL albo MariaDB (np. uruchomiony przez XAMPP).
- pip.

## Uruchomienie lokalne
1. Uruchom MySQL w XAMPP.
2. W phpMyAdmin uruchom zawartość pliku `schema.sql`.
3. Utwórz środowisko: `python -m venv .venv`.
4. Aktywuj je w Windows PowerShell: `.venv\Scripts\Activate.ps1`.
5. Zainstaluj biblioteki: `pip install -r requirements.txt`.
6. Skopiuj `.env.example` do `.env` i ustaw własny `SECRET_KEY` oraz dane do MySQL.
7. Uruchom aplikację: `python app.py`.
8. Otwórz `http://127.0.0.1:5000`.

## Konto administratora
Nowe konta mają zwykłą rolę `user`. Aby nadać sobie rolę administratora, po rejestracji wykonaj w phpMyAdmin zapytanie, podstawiając swój adres e-mail:

`UPDATE users SET role = 'admin' WHERE email = 'twoj@email.pl';`

Wyloguj się i zaloguj ponownie, żeby odświeżyć rolę.

## Bezpieczeństwo
- Nie publikuj pliku `.env` ani prawdziwych haseł.
- Ustaw własny, losowy `SECRET_KEY`.
- Na serwerze z HTTPS ustaw `COOKIE_SECURE=1`.
- Przed wdrożeniem produkcyjnym dodaj testy, ograniczenie liczby prób logowania i resetowanie hasła.

## Struktura
```text
helpdesk/
├── app.py
├── db.py
├── schema.sql
├── requirements.txt
├── .env.example
├── templates/
└── static/
```
