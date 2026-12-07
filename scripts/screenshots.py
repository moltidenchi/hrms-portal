"""Capture README screenshots from a running, seeded instance.

Usage:
    uv run python manage.py seed_demo            # in a DEBUG dev DB
    uv run python manage.py runserver 8000 &
    uv run python scripts/screenshots.py --base http://127.0.0.1:8000 --out docs/screenshots
Set PW_CHANNEL=chrome to use a system Chrome instead of Playwright's Chromium.
"""

import argparse
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

PASSWORD = os.environ.get("HRMS_DEMO_PASSWORD", "Demo-Pass-2026")

SHOTS = [
    ("hr", "/dashboard/", "01-hr-dashboard.png"),
    ("hr", "/employees/", "02-employee-directory.png"),
    ("hr", "/employees/{emp01}/", "03-employee-profile.png"),
    ("manager1", "/leave/approvals/", "04-leave-approvals.png"),
    ("manager3", "/attendance/team/", "05-team-attendance-manual-checkin.png"),
    ("emp01", "/payroll/payslip/{payslip}/", "06-payslip.png"),
    ("hr", "/performance/", "07-performance-reviews.png"),
    ("hr", "/reports/", "08-mis-reports.png"),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--out", default="docs/screenshots")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.environ.get("PW_CHANNEL") or None)
        ids = {}
        for user, path, name in SHOTS:
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()
            page.goto(f"{args.base}/login/")
            page.fill("#id_username", user)
            page.fill("#id_password", PASSWORD)
            page.click("button:has-text('Sign in')")
            page.wait_for_url("**/dashboard/")
            if "{emp01}" in path and "emp01" not in ids:
                page.goto(f"{args.base}/employees/?q=Employee+01")
                href = page.locator("a:has-text('View record')").first.get_attribute("href")
                ids["emp01"] = href.strip("/").split("/")[-1]
            if "{payslip}" in path and "payslip" not in ids:
                page.goto(f"{args.base}/payroll/")
                href = page.locator("a:has-text('View')").first.get_attribute("href")
                ids["payslip"] = href.strip("/").split("/")[-1]
            page.goto(args.base + path.format(**ids))
            page.wait_for_load_state("networkidle")
            if "attendance" in path:
                page.select_option("#id_employee", index=2)
                page.fill("#id_check_in", "09:05")
                page.fill("#id_note", "Marked on site")
            page.wait_for_timeout(400)
            page.screenshot(path=str(out / name), full_page=name.startswith("08-"))
            print("saved", out / name)
            ctx.close()
        browser.close()


if __name__ == "__main__":
    main()
