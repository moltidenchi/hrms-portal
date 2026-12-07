# Third-party notices

Vendored front-end assets (unmodified except that `sourceMappingURL` comments were removed so
`collectstatic` with hashed file names works without shipping source maps):

| Asset | Version | License | Location |
| --- | --- | --- | --- |
| Bootstrap | 5.3.9 | MIT | `static/vendor/bootstrap/` (LICENSE included) |
| Bootstrap Icons | 1.13.2 | MIT | `static/vendor/bootstrap-icons/` (LICENSE included) |
| Chart.js | 4.6.3 | MIT | `static/vendor/chartjs/` (LICENSE.md included) |

Python dependencies are installed from PyPI and pinned in `uv.lock`:
Django (BSD-3-Clause), ReportLab (BSD), WhiteNoise (MIT), dj-database-url (BSD), psycopg (LGPL-3.0, optional extra),
and development tools pytest, pytest-django, pytest-cov (MIT), Playwright (Apache-2.0), Ruff (MIT).
