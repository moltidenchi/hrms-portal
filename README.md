# HRMS Portal

A complete, self-hostable **Human Resource Management System** web portal built with Django 5.2.
It covers the full employee lifecycle for a small or mid-sized company: employee records, leave
requests with approvals and balances, attendance (portal self check-in **and** supervisor manual
check-in), payroll with downloadable PDF payslips, performance review cycles, dashboards and MIS
reports with CSV export, announcements and policy documents, and a public lead-capture form.

All demo data is **synthetic** (names like "Demo Employee 07", `@example.com` emails).

![HR dashboard](docs/screenshots/01-hr-dashboard.png)

## Features

| Module | What it does |
| --- | --- |
| **Employees** | Directory with search and department filter; full employee record (employment, contact, emergency contact, masked bank account, salary structure); HR creates and edits records; employees update their own contact details. |
| **Leave** | Leave types with annual quotas (paid/unpaid), per-employee allocations, Mon-Fri day counting, balance checks (used / pending / available), overlap and cross-year validation, manager/HR approve or reject with a note, cancel while pending, 30-day team leave calendar. |
| **Attendance** | Portal self check-in / check-out, late flag (configurable start time), 30-day history; supervisors mark **manual check-in/out** for their direct reports (e.g. field staff), recorded with who marked it; daily team view with present/late/absent. |
| **Payroll** | Salary structure per employee (basic, HRA, allowances, PF %, professional tax, TDS); monthly payroll run generates payslips with loss-of-pay proration from approved unpaid leave; printable payslip page and **PDF download**; employees see only their own payslips. |
| **Performance** | HR opens review cycles (auto-creates a review for each active employee, assigned to their manager); self review -> manager review -> completed, ratings 1-5 with comments; cycles can be closed (read-only). |
| **Dashboards & MIS** | Role-aware dashboard (HR: headcount, present today, pending leave, payroll cost, charts; manager: team KPIs; employee: check-in, balances, latest payslip). MIS page: headcount by department/type, leave by type and status, attendance rate by department, payroll summary by department and trend, rating distribution, review progress. **CSV export** for headcount, leave, attendance, payroll and performance. |
| **Information sharing** | Announcements (company-wide or per department, pinning) and policy documents (upload by HR, private download for signed-in employees only). |
| **Lead capture** | Public `/contact/` form (consent checkbox, honeypot, per-IP rate limit) feeding a leads list for HR/Admin with status pipeline (New -> Contacted -> Qualified -> Converted/Lost), owner, notes and CSV export. |

## Roles and access

Access is enforced **server-side** in one module (`people/permissions.py`) plus object-level checks
in each view. The test-suite contains a role x page matrix and object-level tests that prove it.

| Role | Can do |
| --- | --- |
| **Admin** | Everything HR can, plus change roles, edit Admin accounts and use the Django admin. |
| **HR** | All employee records, salary structures, payroll runs, all leave approvals and attendance, review cycles, MIS reports, CSV exports, announcements, documents and leads. Cannot change roles. |
| **Manager / Supervisor** | Own data, plus records, leave approvals, manual attendance and reviews for **direct reports only**. Cannot see anyone's pay. |
| **Employee** | Own record, leave, attendance, payslips and reviews; company directory (basic work info only), announcements and documents. |

Nobody can approve their own leave, mark their own manual attendance or give themselves a manager review.

## Screenshots

| | |
| --- | --- |
| ![Directory](docs/screenshots/02-employee-directory.png) Employee directory | ![Profile](docs/screenshots/03-employee-profile.png) Employee record |
| ![Leave approvals](docs/screenshots/04-leave-approvals.png) Manager leave approvals | ![Attendance](docs/screenshots/05-team-attendance-manual-checkin.png) Team attendance with supervisor manual check-in |
| ![Payslip](docs/screenshots/06-payslip.png) Payslip (printable, PDF download) | ![Performance](docs/screenshots/07-performance-reviews.png) Performance review cycles |

MIS reports: [docs/screenshots/08-mis-reports.png](docs/screenshots/08-mis-reports.png)

## Quickstart

Requirements: Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
export DJANGO_DEBUG=true            # local development only
uv run python manage.py migrate
uv run python manage.py seed_demo   # synthetic demo data
uv run python manage.py runserver
```

Open http://127.0.0.1:8000 and sign in with a demo account.

### Demo logins (seeded demo only)

All seeded accounts use the password `Demo-Pass-2026` (override with `HRMS_DEMO_PASSWORD` before seeding).

| Username | Role | Notes |
| --- | --- | --- |
| `admin` | Admin | Also Django admin superuser |
| `hr` | HR | Full HR access |
| `manager1` / `manager2` / `manager3` | Manager | Engineering / Sales / Operations + Finance teams |
| `emp01` ... `emp24` | Employee | `emp01` has a self review waiting |

`seed_demo` refuses to run with `DEBUG` off unless you pass `--force`, so demo credentials never end
up in a real deployment by accident. Use `--reset` to wipe and reseed.

## Configuration and deployment

Settings come from environment variables; see [.env.example](.env.example). Load them with your
process manager, or with `uv run --env-file .env ...`.

- `DEBUG` is **off by default**; `DJANGO_SECRET_KEY` is required when it is off.
- SQLite by default. For PostgreSQL: `uv sync --extra postgres` and set
  `DATABASE_URL=postgres://user:pass@host:5432/dbname`.
- Static files are served by WhiteNoise: run `uv run python manage.py collectstatic` before starting.
- Serve with any WSGI server (e.g. gunicorn) behind HTTPS; set `DJANGO_ALLOWED_HOSTS`,
  `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_BEHIND_PROXY=true`, `DJANGO_SECURE_SSL_REDIRECT=true` and
  `DJANGO_HSTS_SECONDS` as appropriate.
- Uploaded policy documents live in `DJANGO_MEDIA_ROOT` (default `private_media/`) and are never
  served publicly; they are streamed through an authenticated view.
- `HRMS_COMPANY_NAME`, `HRMS_WORKDAY_START` (late threshold, default `09:30`) and
  `DJANGO_TIME_ZONE` (default `Asia/Kolkata`) tune the business rules.

No Dockerfile is included; the app is a standard Django project and runs anywhere Python 3.12 does.

## Security

- Django authentication with password validators (min length 10, common/numeric/similarity checks).
- CSRF protection on every form; all state changes are POST-only.
- Role and **object-level** permission checks on every view (see tests).
- Login throttling (10 failures per IP + username per 15 minutes) and lead-form rate limiting with a honeypot.
- Upload allow-list (pdf, txt, md, docx, xlsx, pptx), 5 MB limit, random server-side file names, attachment-only downloads.
- CSV exports neutralise spreadsheet formula injection.
- Only the last 4 digits of bank accounts are stored.
- `X-Frame-Options: DENY`, `nosniff`, same-origin referrer policy, secure cookies when `DEBUG` is off.
- No secrets in the repository; `.env` is git-ignored.

Known limitations: rate limits use the per-process cache (configure a shared cache such as Redis for
multi-process deployments) and the client IP from `REMOTE_ADDR`. Payroll uses a simplified Indian
salary model (flat PF %, fixed professional tax and monthly TDS input); it is not a statutory tax engine.
Public holidays are not modelled (working days are Monday-Friday).

## Architecture

```text
config/        settings (env-driven), URLs, WSGI, test settings
people/        Employee, Department, roles; permissions.py (all access rules); seed_demo command; login throttle
leave/         LeaveType, LeaveAllocation, LeaveRequest; balance logic; approvals
attendance/    AttendanceRecord; self check-in/out; supervisor manual marking
payroll/       SalaryStructure, Payslip; compute_payslip(); ReportLab PDF rendering
performance/   ReviewCycle, Review; self -> manager -> done workflow
comms/         Announcement, PolicyDocument (private file storage)
leads/         Lead; public capture form; HR pipeline + CSV
reports/       dashboards, MIS aggregations (metrics.py), CSV export helpers
templates/     server-rendered Bootstrap 5 templates
static/        app CSS/JS + pinned vendor copies of Bootstrap, Bootstrap Icons, Chart.js
tests/         pytest + pytest-django suite; tests/e2e Playwright smoke tests
scripts/       screenshots.py (regenerates docs/screenshots)
```

Server-rendered Django views keep the app simple to host (no separate SPA build); charts are
rendered client-side by Chart.js from data embedded with Django's `json_script` (XSS-safe).

## Development

```bash
uv run pytest -m "not e2e" --cov      # unit + integration tests
uv run playwright install chromium    # once
uv run pytest -m e2e                  # browser smoke tests (live server)
uv run ruff check . && uv run ruff format --check .
```

CI (GitHub Actions) runs lint, `manage.py check --deploy`, migration check, `collectstatic`,
the full test-suite and the Playwright smoke tests on every push.

Regenerate screenshots against a running seeded instance:

```bash
uv run python scripts/screenshots.py --base http://127.0.0.1:8000 --out docs/screenshots
```

## Credits

Built by Molti Denchi with AI assistance. Open-source software used (see
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)):

- [Django](https://www.djangoproject.com/) (BSD-3-Clause)
- [Bootstrap 5.3.9](https://getbootstrap.com/) and [Bootstrap Icons 1.13.2](https://icons.getbootstrap.com/) (MIT)
- [Chart.js 4.6.3](https://www.chartjs.org/) (MIT)
- [ReportLab](https://www.reportlab.com/opensource/) (BSD), [WhiteNoise](https://whitenoise.readthedocs.io/) (MIT),
  [dj-database-url](https://github.com/jazzband/dj-database-url) (BSD)
- Dev: pytest, pytest-django, pytest-cov, Playwright, Ruff

## License

[MIT](LICENSE)
