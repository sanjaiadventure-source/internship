# Online Poll & Survey System (PY-BN-005)

A complete **Online Poll & Survey System** built with **Django**, **Django REST Framework**, **MySQL 8.x** (with SQLite fallback for local development), **Bootstrap 5**, **Chart.js**, **ReportLab (PDF)**, and **OpenPyXL (Excel)**.

- **Task ID**: `PY-BN-005`
- **Task Link**: https://freeinternships.in (Remote Python Full Stack Internship — Data Alcott Systems)

## Features
- **Multiple Question Types**: Multiple Choice (`mcq`), Checkbox (`checkbox`), Rating (`rating`), Scale (`scale`), Text (`text`), Date (`date`), and Email (`email`).
- **Survey Creation & Builder**: Create/edit surveys, add/delete/reorder questions, manage choices, preview surveys, and publish/close/archive.
- **Response Collection**: Validated survey-taking UI, response time tracking (`started_at` -> `completed_at`), anonymous mode, and duplicate submission prevention.
- **Real-Time Results & Analytics**: Live Chart.js visualizations with 5-second DRF API polling, completion rate, average time, and per-question breakdowns.
- **Export Reports**: Downloadable **CSV**, **Excel (`.xlsx`)**, and **PDF** reports.
- **Survey Sharing**: Unique shareable token links (`/s/<token>/`) and `<iframe>` embed support (`?embed=1`).
- **Admin & REST API**: Full Django Admin customization and DRF endpoints under `/api/surveys/`.

## Database Dump (`database.sql`)
A complete database dump including schema and seeded sample data is included in [`database.sql`](database.sql) (alongside [`mysql_setup.sql`](mysql_setup.sql) for creating the MySQL database and user).

To restore into SQLite:
```powershell
sqlite3 db.sqlite3 < database.sql
```

## Setup Instructions

1. **Clone the repository**
   ```bash
   git clone <your-github-repo-url>
   cd <repo-folder>
   ```

2. **Create a virtual environment & install dependencies**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. **Database Configuration (MySQL 8.x or SQLite)**
   - **SQLite** (default out-of-the-box): no extra setup needed.
   - **MySQL 8.x**: run `mysql_setup.sql` on your MySQL server, copy `.env.example` to `.env`, and set `DB_ENGINE=mysql`.

4. **Run Migrations & Seed Sample Data**
   ```powershell
   python manage.py migrate
   python manage.py seed_data
   ```
   Sample accounts created by `seed_data`:
   - Admin: `admin` / `admin1234`
   - Demo user: `demo` / `demo1234`

5. **Run Tests**
   ```powershell
   python manage.py test
   ```

6. **Start Development Server**
   ```powershell
   python manage.py runserver
   ```
   Visit `http://127.0.0.1:8000/`.
