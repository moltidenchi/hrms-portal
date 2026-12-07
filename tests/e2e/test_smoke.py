"""Browser smoke test: employee applies for leave, manager approves, attendance is marked.

Run: uv run pytest -m e2e  (needs `uv run playwright install chromium` once)
"""

import datetime as dt

import pytest
from django.utils import timezone

from attendance.models import AttendanceRecord
from leave.models import LeaveRequest
from tests.conftest import PASSWORD

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True)]


def _login(page, base, username):
    page.goto(f"{base}/login/")
    page.fill("#id_username", username)
    page.fill("#id_password", PASSWORD)
    page.click("button:has-text('Sign in')")
    page.wait_for_url(f"{base}/dashboard/")


def _next_monday() -> dt.date:
    d = timezone.localdate() + dt.timedelta(days=7)
    return d - dt.timedelta(days=d.weekday())


def test_leave_and_attendance_workflow(page, live_server, org, leave_types):
    base = live_server.url
    start = _next_monday()
    if start.year != (start + dt.timedelta(days=1)).year:
        pytest.skip("year boundary")

    # Employee: self check-in and leave application.
    _login(page, base, "emp")
    page.click("button:has-text('Check in')")
    page.wait_for_selector("text=Checked in at")
    page.goto(f"{base}/leave/")
    page.select_option("#id_leave_type", label="Casual Leave")
    page.fill("#id_start_date", start.isoformat())
    page.fill("#id_end_date", (start + dt.timedelta(days=1)).isoformat())
    page.fill("#id_reason", "Family function")
    page.click("button:has-text('Submit request')")
    page.wait_for_selector("text=Leave request submitted")
    assert page.locator("td >> text=Pending").count() == 1
    page.click("button:has-text('Log out')")

    # Manager: approve and mark manual attendance for yesterday.
    _login(page, base, "mgr")
    page.goto(f"{base}/leave/approvals/")
    page.click("button:has-text('Approve')")
    page.wait_for_selector("text=Request approved")
    page.goto(f"{base}/attendance/team/")
    past = timezone.localdate() - dt.timedelta(days=1)
    while past.weekday() >= 5:
        past -= dt.timedelta(days=1)
    page.select_option("#id_employee", index=1)
    page.fill("#id_date", past.isoformat())
    page.fill("#id_check_in", "09:10")
    page.click("button:has-text('Save attendance')")
    page.wait_for_selector("text=Attendance marked")

    assert LeaveRequest.objects.get(employee=org["emp"]).status == LeaveRequest.Status.APPROVED
    assert AttendanceRecord.objects.get(employee=org["emp"], date=timezone.localdate()).source == "SELF"
    rec = AttendanceRecord.objects.get(employee=org["emp"], date=past)
    assert rec.source == AttendanceRecord.Source.MANUAL and rec.marked_by == org["mgr"]


def test_employee_cannot_open_hr_pages(page, live_server, org):
    _login(page, live_server.url, "emp")
    resp = page.goto(f"{live_server.url}/reports/")
    assert resp.status == 403
    assert "Access denied" in page.content()


def test_dashboard_charts_render_for_hr(page, live_server, org):
    _login(page, live_server.url, "hr")
    page.wait_for_function("() => typeof Chart !== 'undefined' && document.querySelectorAll('canvas').length > 0")
    assert page.evaluate("() => Object.keys(Chart.instances).length") >= 4
