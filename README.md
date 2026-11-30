# BoardEase

Boarding House and Apartment Rental and Billing System (CSIT327 Information Management 2).

Stack: Django (templates) + PostgreSQL / Supabase.

## Features

### Standard features (Project Development 1)
- Registration with validation and hashed passwords
- Login / logout with protected pages
- Role-based dashboards (Landlord, Caretaker, Tenant)
- User profile view and edit (with photo)

### Core feature (Project Development 2): property and room inventory
- Landlords can create, view, update, and delete their own properties and rooms.
- Tenants and caretakers can browse available rooms and monthly rent rates.
- Every property belongs to its landlord; rooms belong to a property and record their creator.
- Room numbers are unique within a property, rent must be positive, and room capacity must be at least one.
- All inventory pages require login. Landlords cannot access another landlord's inventory.

Open **Properties & rooms** from the landlord dashboard to manage inventory, or **Available rooms** from the tenant and caretaker dashboards to browse listings.

## Setup
Run these commands from the repository directory (`BoardEase-Sangasina-Andrew-G8`):

```bash
python -m venv venv
venv\Scripts\activate        # Windows Command Prompt
# PowerShell: .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env       # Windows; then fill in your real Supabase/PostgreSQL values
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The superuser has no role and is treated as the Landlord. Register caretaker and tenant accounts through the registration page.

### Tests
Rental feature tests use an isolated in-memory SQLite database so they do not create or alter a test database on the configured Supabase instance:

```bash
python manage.py test rentals --settings=boardease.test_settings
```
