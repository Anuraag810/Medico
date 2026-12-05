# Medico — Healthcare Backend API

A RESTful backend for a healthcare application, built with **Django**, **Django REST Framework**, **SimpleJWT** and **PostgreSQL**. Users register and log in with JWT, manage their patients, keep a shared list of doctors, and assign doctors to patients.

**Live API:** https://medico-api-aep8.onrender.com

**Swagger UI:** https://medico-api-aep8.onrender.com/api/docs/

> Hosted on Render's free plan, which sleeps when idle. The first request after a pause can take up to a minute.

## Tech stack

- Python 3.12+ · Django 5.x · Django REST Framework
- PostgreSQL (via `psycopg`)
- JWT authentication with `djangorestframework-simplejwt` (refresh rotation + logout blacklist)
- `django-filter` for filtering, search and ordering
- `drf-spectacular` for Swagger / ReDoc API docs
- `python-dotenv` for environment variables
- Deployed on Render with `gunicorn`, `whitenoise` and `dj-database-url`

## Project structure

```
Medico/
├── healthcare_backend/   # Project settings, root URLs, shared validators
├── accounts/             # Custom User model (email login), register/login/logout/profile
├── healthcare/           # Doctor, Patient, PatientDoctorMapping, Appointment
├── postman_collection.json
├── requirements.txt
├── .env.example
├── render.yaml           # Render blueprint: web service + PostgreSQL
├── build.sh              # Render build: install, collectstatic, migrate
└── manage.py
```

## Setup

### 1. Clone and create a virtual environment

```bash
git clone https://github.com/Anuraag810/Medico.git
cd Medico
python -m venv venv
```

Activate it:

```bash
# Windows (PowerShell)
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Create the PostgreSQL database

```bash
psql -U postgres -c "CREATE DATABASE healthcare_db;"
```

(Or create a database named `healthcare_db` from pgAdmin.)

### 4. Configure environment variables

Copy the example file and fill in your own values, especially `DB_PASSWORD` and `SECRET_KEY`:

```bash
# Windows
copy .env.example .env
# macOS / Linux
cp .env.example .env
```

| Variable | Description |
|---|---|
| `SECRET_KEY` | Django secret key |
| `DEBUG` | `True` for development, `False` in production |
| `ALLOWED_HOSTS` | Comma-separated hostnames |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | PostgreSQL connection |
| `CORS_ALLOWED_ORIGINS` | Comma-separated frontend origins |
| `DATABASE_URL` | Optional full connection string; overrides the `DB_*` values (set automatically on Render) |
| `CSRF_TRUSTED_ORIGINS` | Optional comma-separated trusted origins for the admin site |

### 5. Run migrations and start the server

```bash
python manage.py migrate
python manage.py createsuperuser   # optional, for /admin/
python manage.py runserver
```

The API is now at `http://127.0.0.1:8000/`.
Interactive docs: **Swagger UI** at `/api/docs/` · **ReDoc** at `/api/redoc/`.

## Authentication

Register or log in to get an `access` token, then send it on every protected request:

```
Authorization: Bearer <access_token>
```

Access tokens are valid for 60 minutes and refresh tokens for 7 days. All patient, doctor, mapping and appointment endpoints return **401** without a valid token.

## API endpoints

### Authentication — `/api/auth/`

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register/` | Register with `name`, `email`, `password` → returns user + JWT |
| POST | `/api/auth/login/` | Log in with `email`, `password` → returns `access` and `refresh` tokens |
| POST | `/api/auth/token/refresh/` | Get a new access token using `refresh` |
| POST | `/api/auth/logout/` | Blacklist the `refresh` token |
| GET / PATCH | `/api/auth/me/` | View or update your profile |

### Patients — `/api/patients/`

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/patients/` | Add a new patient |
| GET | `/api/patients/` | List patients created by the logged-in user |
| GET | `/api/patients/<id>/` | Get a patient's details |
| PUT / PATCH | `/api/patients/<id>/` | Update a patient |
| DELETE | `/api/patients/<id>/` | Delete a patient |

Patients are private: another user's patient returns **404**.
Supports `?search=`, `?gender=`, `?blood_group=` and `?ordering=`.

### Doctors — `/api/doctors/`

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/doctors/` | Add a new doctor |
| GET | `/api/doctors/` | List all doctors |
| GET | `/api/doctors/<id>/` | Get a doctor's details |
| PUT / PATCH | `/api/doctors/<id>/` | Update a doctor |
| DELETE | `/api/doctors/<id>/` | Delete a doctor |
| GET | `/api/doctors/<id>/patients/` | Your patients assigned to this doctor |

Doctors are a shared directory that every authenticated user can view and manage.
Supports `?search=`, `?specialization=`, `?is_active=` and `?ordering=`.

### Patient–doctor mappings — `/api/mappings/`

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/mappings/` | Assign a doctor to a patient (`patient`, `doctor`, `notes`) |
| GET | `/api/mappings/` | List all mappings for your patients |
| GET | `/api/mappings/<patient_id>/` | All doctors assigned to that patient |
| DELETE | `/api/mappings/<id>/` | Remove a doctor from a patient (by mapping id) |

You can only assign doctors to your own patients, and the same doctor cannot be assigned to the same patient twice.

### Appointments — `/api/appointments/` (extra)

Standard create, list, retrieve, update and delete for appointments between a patient and a doctor.

## Validation and error handling

- Strong passwords are required (Django password validators).
- User, doctor and patient emails are normalised to lowercase. User and doctor emails are unique across the system; patient emails are unique per user.
- Doctor license numbers are unique.
- Phone numbers must contain 7–15 digits.
- Date of birth cannot be in the future.
- A doctor cannot be assigned to the same patient twice.
- Invalid input returns **400** with field-level error messages, a missing or invalid token returns **401**, and records that don't exist or belong to another user return **404**.

Example error:

```json
{
  "email": ["patient with this email already exists."]
}
```

## Testing

### Automated tests

```bash
# Against PostgreSQL (the DB user needs permission to create a test database)
python manage.py test

# Without PostgreSQL, using in-memory SQLite
python manage.py test --settings=healthcare_backend.settings_test
```

### Postman

The collection has 25 requests in six folders: Authentication, Patients, Doctors, Mappings, Appointments and Cleanup.

1. Import `postman_collection.json` into Postman.
2. Start the server with `python manage.py runserver`, or test the live API by setting the collection variable `baseUrl` to `https://medico-api-aep8.onrender.com`.
3. Run the collection top to bottom (or use the Collection Runner).

**Register** and **Login** save the JWT automatically, and the create requests save the new ids, so later requests work without copying anything by hand. Delete requests are in the last **Cleanup** folder, so the mapping tests can use the patient and doctor created earlier.

Use a fresh database, or change the email in **Register User**: registering an email that already exists returns 400.

From the command line:

```bash
npm install -g newman
newman run postman_collection.json
```

## Deployment (Render)

`render.yaml` defines a free PostgreSQL database (`medico-db`) and a Python web service (`medico-api`).

- **Build:** `build.sh` installs dependencies, runs `collectstatic` and applies migrations.
- **Start:** `gunicorn healthcare_backend.wsgi:application`
- **Configuration:** Render supplies `DATABASE_URL` from the database and generates `SECRET_KEY`. `DEBUG` is `False`, the database connection uses SSL, and WhiteNoise serves static files.

To deploy your own copy, create a new **Blueprint** in Render, connect this repository, and Render reads `render.yaml`.

## Security notes

- Passwords are hashed by Django; they are never stored or returned in plain text.
- Secrets and database credentials are read from `.env`, which is git-ignored.
- Each user's patients are filtered at the database query level.
- For production, set `DEBUG=False`, a strong `SECRET_KEY` and real `ALLOWED_HOSTS`, and serve over HTTPS.
