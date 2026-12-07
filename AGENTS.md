# AGENTS.md

## Project overview

Django 5.2 HRMS portal (employees, leave, attendance, payroll, performance, MIS reports,
announcements/policies, lead capture). Server-rendered templates, SQLite by default, Postgres via
`DATABASE_URL`. See README for features, roles and architecture.

## Rules for changes

- Use uv (`uv sync`, `uv run ...`); keep `uv.lock` updated.
- All access rules live in `people/permissions.py`; every new view must use one of its decorators
  and, for object views, an object-level check. Add a test to `tests/test_rbac.py` for any new page.
- Keep data synthetic: demo names like "Demo Employee 07" and `@example.com` emails only.
- No secrets in the repo; new settings go through environment variables and `.env.example`.
- Before committing: `uv run ruff check . && uv run ruff format --check . && uv run pytest`.
- Conventional Commits, short imperative summaries.
