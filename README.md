# BoardEase

Boarding House and Apartment Rental and Billing System (CSIT327 Information Management 2).

Stack: Django (templates) + PostgreSQL / Supabase.

## Features so far (Project Development 1)
- Registration with validation and hashed passwords
- Login / logout with protected pages
- Role-based dashboards (Landlord, Caretaker, Tenant)
- User profile view and edit (with photo)

## Setup
```bash
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
cp .env.example .env         # then fill in your real values
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
The superuser has no role and is treated as the Landlord.
