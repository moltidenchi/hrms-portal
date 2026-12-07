import csv
import datetime as dt
import io

from django.urls import reverse
from django.utils import timezone

from attendance.models import AttendanceRecord
from leave.models import LeaveRequest
from payroll.models import compute_payslip
from performance.models import Review, ReviewCycle


def _rows(resp):
    return list(csv.reader(io.StringIO(resp.content.decode())))


def test_hr_dashboard_has_company_kpis(org, login):
    AttendanceRecord.objects.create(employee=org["emp"], date=timezone.localdate(), check_in=timezone.now())
    ctx = login(org["hr"]).get(reverse("dashboard")).context
    assert ctx["headcount"] == len(org)
    assert ctx["team_present"] == 1
    assert sum(ctx["dept_chart"]["values"]) == len(org)


def test_manager_dashboard_is_team_scoped(org, login):
    ctx = login(org["mgr"]).get(reverse("dashboard")).context
    assert ctx["team_size"] == 1 and "headcount" not in ctx


def test_employee_dashboard_has_no_team_data(org, login):
    ctx = login(org["emp"]).get(reverse("dashboard")).context
    assert "team_size" not in ctx and "headcount" not in ctx


def test_mis_report_renders_all_sections(org, login, leave_types):
    compute_payslip(org["emp"].salary_structure, 2026, 3)
    LeaveRequest.objects.create(
        employee=org["emp"],
        leave_type=leave_types["CL"],
        start_date=dt.date(2026, 3, 2),
        end_date=dt.date(2026, 3, 2),
        days=1,
        reason="x",
        status="APPROVED",
    )
    cycle = ReviewCycle.objects.create(name="C1", start_date=dt.date(2026, 1, 1), end_date=dt.date(2026, 6, 30))
    Review.objects.create(cycle=cycle, employee=org["emp"], reviewer=org["mgr"], stage="DONE", manager_rating=4)
    resp = login(org["hr"]).get(reverse("reports:mis") + "?year=2026&month=3")
    assert resp.status_code == 200
    ctx = resp.context
    assert ctx["leave_chart"]["approved"][0] == 1.0
    assert ctx["pay_rows"][0]["n"] == 1
    assert ctx["rating_chart"]["values"][3] == 1
    assert {r["department"] for r in ctx["attendance_rows"]} == {"Engineering", "Sales"}


def test_mis_handles_bad_period(org, login):
    assert login(org["hr"]).get(reverse("reports:mis") + "?year=abc&month=99").status_code == 200


def test_csv_exports_content(org, login, leave_types):
    c = login(org["hr"])
    rows = _rows(c.get(reverse("reports:export", args=["headcount"])))
    assert rows[0][0] == "code" and len(rows) == len(org) + 1
    compute_payslip(org["emp"].salary_structure, 2026, 3)
    rows = _rows(c.get(reverse("reports:export", args=["payroll"]) + "?year=2026&month=3"))
    assert rows[1][-1] == "44700.0"
    AttendanceRecord.objects.create(
        employee=org["emp"], date=dt.date(2026, 3, 2), check_in=timezone.now(), source="MANUAL", marked_by=org["mgr"]
    )
    rows = _rows(c.get(reverse("reports:export", args=["attendance"]) + "?year=2026&month=3"))
    assert len(rows) == 2 and rows[1][-1] == org["mgr"].full_name
    rows = _rows(c.get(reverse("reports:export", args=["leave"]) + "?year=2026"))
    assert len(rows) == 1
    cycle = ReviewCycle.objects.create(name="C1", start_date=dt.date(2026, 1, 1), end_date=dt.date(2026, 6, 30))
    Review.objects.create(cycle=cycle, employee=org["emp"], reviewer=org["mgr"])
    rows = _rows(c.get(reverse("reports:export", args=["performance"]) + f"?cycle={cycle.pk}"))
    assert len(rows) == 2


def test_unknown_report_404(org, login):
    assert login(org["hr"]).get(reverse("reports:export", args=["nope"])).status_code == 404


def test_mis_defaults_to_latest_payroll_period(org, login):
    compute_payslip(org["emp"].salary_structure, 2025, 11)
    ctx = login(org["hr"]).get(reverse("reports:mis")).context
    assert (ctx["year"], ctx["month"]) == (2025, 11) and ctx["pay_rows"]
