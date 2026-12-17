# HelpDesk

Prosta aplikacja do zgłaszania problemów z komputerem lub siecią. Użytkownik może dodać zgłoszenie i sprawdzić, czy zostało rozwiązane. Administrator widzi wszystkie zgłoszenia i może zmieniać ich status.

## Technologie

Python, Flask, MySQL, HTML i CSS.

## Jak uruchomić

1. Uruchom MySQL w XAMPP.
2. Otwórz phpMyAdmin i zaimportuj plik database.sql.
3. W terminalu projektu wpisz:

   python -m venv .venv

4. Aktywuj środowisko w PowerShell:

   .venv\Scripts\Activate.ps1

5. Zainstaluj potrzebne biblioteki:

   pip install -r requirements.txt

6. Skopiuj .env.example jako .env i wpisz swoje dane do MySQL. Ustaw też własny SECRET_KEY.
7. Uruchom aplikację:

   python app.py

8. Wejdź na stronę http://127.0.0.1:5000.

## Administrator

Po założeniu konta można nadać mu uprawnienia administratora w phpMyAdmin:

    UPDATE users SET role = 'admin' WHERE email = 'twoj@email.pl';

## Pliki

- app.py – kod aplikacji
- database.sql – tabele bazy danych
- templates – strony HTML
- static/style.css – wygląd strony
- .env – lokalne ustawienia, tego pliku nie wrzucaj na GitHuba
