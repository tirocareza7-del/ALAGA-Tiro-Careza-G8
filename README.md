# ALAGA: Where Compassion Takes Action

ALAGA is a web application for residents of pilot barangays in Cebu City. Residents report stray, sick, lost, or found animals, admins monitor and moderate the reports, and verified responders (a later increment) will help resolve them. It gives the community one place to post, find, and track animal cases that are otherwise scattered across social media and word of mouth.

Course: CSIT327 Information Management, Section G8
Student: Tiro, Careza

## Deployment

Live site: https://alaga-tiro-careza-g8.onrender.com

GitHub repository: https://github.com/tirocareza7-del/ALAGA-Tiro-Careza-G8

The free Render plan sleeps when unused, so the first load can take about a minute.

## Test Accounts

| Role | Email | Password |
|---|---|---|
| Admin | admin.test@example.com | Test@12345 |
| Resident | resident.test@example.com | Test@12345 |

These are throwaway accounts for grading only.

## Deployment Steps

1. Create a Supabase project and copy the Session pooler connection string.
2. Create a public Supabase Storage bucket named `case-photos` and generate S3 access keys.
3. Merge `develop` into `main` through a pull request.
4. On Render, create a new Web Service from this repository and select the `main` branch.
5. Set the build command:

```
pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate && python manage.py seed_barangays && python manage.py seed_test_accounts
```

6. Set the start command:

```
gunicorn alaga.wsgi:application
```

7. Add these environment variables on Render: `SECRET_KEY`, `DEBUG=False`, `DATABASE_URL`, `PYTHON_VERSION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_STORAGE_BUCKET_NAME`, `AWS_S3_ENDPOINT_URL`, `AWS_S3_CUSTOM_DOMAIN`, `AWS_S3_REGION_NAME`.
8. Deploy, then open the live link and log in with a test account.

## Core Feature: Animal Case Reporting & Tracking

Residents report animals that need help, are lost, or were found. Each case has a type, animal, urgency level, description, map pin, landmark, and 1 to 3 photos. A case is tracked from **open** to **being handled** to **resolved**, and every status change is saved in a history.

What each role can do:

| Role | Abilities |
|---|---|
| Resident | Report an animal, browse My Cases and the community feed (with filters and search), edit or delete their own cases, and update the status of their own cases |
| Admin | View all cases including hidden ones, hide or restore cases, reopen resolved cases, and see case statistics on the dashboard |

Business rules enforced in the code:

- A case needs 1 to 3 valid images of at most 5 MB each
- The map pin must be inside Cebu City and within the chosen barangay's radius
- A user can post at most 10 cases per day
- Status can only move from open to being handled to resolved, and only the reporter or an admin can change it
- Every status change creates a history record
- Cases are never permanently deleted. Deleting a case hides it.
- Users can only edit or delete their own cases, and resolved cases cannot be edited

## Standard Features

- Registration with validation and hashed passwords
- Login and logout with protected pages
- Role-based dashboards for Resident and Admin
- Profile view and edit
- Change password from the profile page

## Tech Stack

- Python and Django 5.2 (backend and frontend through Django templates)
- PostgreSQL on Supabase
- Supabase Storage for case photos
- Render for hosting, with Gunicorn and WhiteNoise
- Bootstrap 5 and Leaflet (OpenStreetMap) for the interface and maps
- Pillow for image uploads

## Project Structure

```
alaga/          project settings and root URLs
accounts/       users, barangays, registration, login, profile
dashboard/      role-based dashboards
cases/          core feature: models, forms, views, status rules
templates/      all HTML templates
docs/           project reports and the Final SRS
```

## Local Setup

Requirements: Python 3.10 or newer, Git, and a Supabase (or PostgreSQL) database.

1. Clone the repository

```
git clone https://github.com/tirocareza7-del/ALAGA-Tiro-Careza-G8.git
cd ALAGA-Tiro-Careza-G8
```

2. Create and activate a virtual environment

```
python -m venv venv
venv\Scripts\activate
```

3. Install the dependencies

```
pip install -r requirements.txt
```

4. Create your `.env` file from the example

```
copy .env.example .env
```

Open `.env` and fill in these values:

| Variable | Description |
|---|---|
| `SECRET_KEY` | A long random string. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `DEBUG` | `True` for local development |
| `ALLOWED_HOSTS` | `127.0.0.1,localhost` |
| `DATABASE_URL` | Your Supabase Session pooler connection string, or a local PostgreSQL URL |
| `AWS_*` variables | Optional. Only needed to store photos in Supabase Storage instead of the local disk |

The `.env` file is ignored by Git and must never be committed.

5. Create the database tables and starting data

```
python manage.py migrate
python manage.py seed_barangays
python manage.py seed_test_accounts
```

To create your own admin account instead, run `python manage.py createsuperuser`. When it asks for the barangay, enter `1`.

Run `python manage.py seed_barangays` again after pulling updates, so the barangay center points are saved.

6. Run the server

```
python manage.py runserver
```

Open http://127.0.0.1:8000 in your browser.

## Using the App

1. Register a resident account at `/register/`, or log in with a test account
2. As a resident, use **Report an Animal** to post a case, then open **My Cases** to track it
3. Log in as the admin to see **All Cases**, hide or restore cases, and view the Admin dashboard

Case photos are stored in a Supabase Storage bucket. Without the `AWS_*` variables, they fall back to the local `media/` folder.

## Running the Tests

```
python manage.py test
```

The test command switches to an in-memory SQLite database, so it never touches Supabase data. The application itself runs on PostgreSQL (Supabase). The tests cover the case flow (valid and invalid input), login requirements, blocked access to other users' cases, status rules, and the account features.

## Branching

- `main`: stable code only
- `develop`: integration branch
- `feature/<name>`: one branch per feature
- `fix/<issue>`, `hardening/<area>`, `test/<area>`, `deploy/<task>`, `docs/<name>`: work branches merged into `develop` through pull requests

## Known Limitations

- Email/OTP verification is not implemented yet
- A resident cannot undo a status change by design (BR-11). An admin must reopen the case.
- The free Render plan sleeps when unused, so the first request after a pause is slow

## Planned Features

Responder verification, messaging, notifications and follow-up emails, health and pest alerts, a vet clinic list, post flagging, an activity log, and a map view of all cases.