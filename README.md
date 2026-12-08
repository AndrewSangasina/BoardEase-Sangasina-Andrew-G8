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

## Deployment

**Live site:** https://boardease-sangasina-andrew-g8.onrender.com
**Repository:** https://github.com/AndrewSangasina/BoardEase-Sangasina-Andrew-G8

Hosted on Render (free web service, gunicorn) with a Supabase PostgreSQL database. The free tier sleeps when idle, so the first load can take 30-60 seconds.

### Test accounts (test passwords only)

| Role      | Username        | Password             |
|-----------|-----------------|----------------------|
| Landlord  | `landlord_test`  | `BoardEase#Test2026` |
| Caretaker | `caretaker_test` | `BoardEase#Test2026` |
| Tenant    | `tenant_test`    | `BoardEase#Test2026` |

The landlord account owns two sample properties with several rooms (available and occupied) so the core feature can be demonstrated.

### Deployment steps followed

1. Created a Supabase project and copied the **Session pooler** connection details (host, port 5432, user `postgres.<project-ref>`, password). The pooler is IPv4-compatible, which Render requires.
2. Added `gunicorn` and `whitenoise` to `requirements.txt`.
3. Updated `boardease/settings.py`: WhiteNoise middleware, `STATIC_ROOT`, `CSRF_TRUSTED_ORIGINS`, Render hostname support, HTTPS proxy header, and `SECURE_SSL_REDIRECT`. `SECRET_KEY`, `DEBUG` and the database credentials are all read from environment variables.
4. Added `build.sh` (install, `collectstatic`, `migrate`, optional `seed_demo`) and `render.yaml`.
5. Added the `seed_demo` management command that creates one test account per role and sample properties and rooms.
6. Merged the `deploy/production-settings` branch into `develop` by pull request, then `develop` into `main` by pull request.
7. On Render, created a **Web Service** from the `main` branch with build command `./build.sh` and start command `gunicorn boardease.wsgi:application`.
8. Set these environment variables in Render: `SECRET_KEY`, `DEBUG=False`, `SECURE_COOKIES=True`, `SECURE_SSL_REDIRECT=True`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `SEED_DEMO=True`.
9. Deployed, then checked in a private window: HTTPS, login for each role, the property and room feature, and the custom 404 page.

Known limitation: Render's free disk is ephemeral, so uploaded profile photos reset when the service redeploys.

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


<!-- PD4: deployment section added -->
