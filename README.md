# CINEVERSE

A premium, responsive cinema discovery and reservation platform built with Django.

## Stack
Python 3.14+, Django 6.1.4, Django Templates, semantic HTML, custom CSS, vanilla JavaScript. SQLite is used for local development; PostgreSQL is recommended for production.

## Setup
```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py bootstrap_hall
python manage.py createsuperuser
python manage.py runserver
```
Visit `http://127.0.0.1:8000/`, `/staff/`, and `/admin/`. The superuser created above can access the staff console and Django Admin. To grant a normal account staff access, set `is_staff=True` for that user in Django Admin. Set a strong `SECRET_KEY` in `.env`; never commit real secrets.

The staff console supports adding/editing films, publishing catalogue entries, creating/editing screenings, reviewing today's programme and upcoming showtimes, and searching/filtering the grouped booking ledger. Advanced user, hall, seat, and reservation administration remains in Django Admin.

## Inventory model
Run `python manage.py bootstrap_hall` after migrations to create the initial Grand Hall with 11 rows (A–K), 11 seats per row: A–E NORMAL (TZS 8,000), F–H PREMIUM (TZS 12,000), I–K VIP (TZS 18,000). The command is idempotent. Physical seats belong to halls; reservations and availability belong to screenings.

No online payment integration is included. Customers pay at the cinema.

## Checks
```bash
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py test
```
