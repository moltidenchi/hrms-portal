import datetime as dt
from decimal import Decimal

from django.urls import reverse

from leave.models import LeaveRequest
from payroll.models import Payslip, compute_payslip, unpaid_leave_days


def test_compute_full_month(org):
    p = compute_payslip(org["emp"].salary_structure, 2026, 3)  # March 2026: 22 working days
    assert p.working_days == 22 and p.lop_days == 0
    assert p.gross == Decimal("50000.00")
    assert p.pf == Decimal("3600.00")  # 12% of 30000
    assert p.professional_tax == Decimal("200.00") and p.tds == Decimal("1500.00")
    assert p.total_deductions == Decimal("5300.00")
    assert p.net_pay == Decimal("44700.00")


def test_loss_of_pay_prorates(org, leave_types):
    LeaveRequest.objects.create(
        employee=org["emp"],
        leave_type=leave_types["LWP"],
        start_date=dt.date(2026, 2, 26),
        end_date=dt.date(2026, 3, 3),
        days=4,
        reason="x",
        status=LeaveRequest.Status.APPROVED,
    )
    # Only Mon 2 and Tue 3 March fall in March.
    assert unpaid_leave_days(org["emp"], 2026, 3) == 2
    p = compute_payslip(org["emp"].salary_structure, 2026, 3)
    assert p.lop_days == 2 and p.paid_days == 20
    assert p.basic == Decimal("27272.73")  # 30000 * 20/22
    assert p.net_pay == p.gross - p.total_deductions


def test_paid_and_pending_leave_do_not_reduce_pay(org, leave_types):
    LeaveRequest.objects.create(
        employee=org["emp"],
        leave_type=leave_types["CL"],
        start_date=dt.date(2026, 3, 2),
        end_date=dt.date(2026, 3, 3),
        days=2,
        reason="x",
        status=LeaveRequest.Status.APPROVED,
    )
    LeaveRequest.objects.create(
        employee=org["emp"],
        leave_type=leave_types["LWP"],
        start_date=dt.date(2026, 3, 9),
        end_date=dt.date(2026, 3, 9),
        days=1,
        reason="x",
    )
    assert compute_payslip(org["emp"].salary_structure, 2026, 3).lop_days == 0


def test_regenerate_updates_not_duplicates(org):
    s = org["emp"].salary_structure
    compute_payslip(s, 2026, 3)
    s.basic = Decimal("40000")
    s.save()
    p = compute_payslip(s, 2026, 3)
    assert Payslip.objects.filter(employee=org["emp"]).count() == 1
    assert p.basic == Decimal("40000.00")


def test_payroll_run_view_generates_for_all(org, login):
    resp = login(org["hr"]).post(reverse("payroll:run"), {"year": 2026, "month": 3})
    assert resp.status_code == 302
    assert Payslip.objects.filter(year=2026, month=3).count() == len(org)
    resp = login(org["hr"]).get(reverse("payroll:run") + "?year=2026&month=3")
    assert resp.context["totals"]["n"] == len(org)


def test_payroll_run_rejects_bad_month(org, login):
    resp = login(org["hr"]).post(reverse("payroll:run"), {"year": 2026, "month": 13})
    assert resp.status_code == 200 and not Payslip.objects.exists()


def test_pdf_download(org, login):
    p = compute_payslip(org["emp"].salary_structure, 2026, 3)
    resp = login(org["emp"]).get(reverse("payroll:pdf", args=[p.pk]))
    assert resp["Content-Type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF")
    assert "attachment" in resp["Content-Disposition"]


def test_printable_payslip_view(org, login):
    p = compute_payslip(org["emp"].salary_structure, 2026, 3)
    html = login(org["emp"]).get(reverse("payroll:detail", args=[p.pk])).content.decode()
    assert "March 2026" in html and "44,700.00" in html


def test_hr_edits_salary_structure(org, login):
    url = reverse("payroll:salary_edit", args=[org["emp"].pk])
    data = {
        "basic": "35000",
        "hra": "14000",
        "special_allowance": "5000",
        "other_allowance": "1000",
        "pf_percent": "12",
        "professional_tax": "200",
        "tds_monthly": "2000",
        "effective_from": "2026-04-01",
    }
    assert login(org["hr"]).post(url, data).status_code == 302
    org["emp"].salary_structure.refresh_from_db()
    assert org["emp"].salary_structure.basic == Decimal("35000")
    assert login(org["mgr"]).post(url, data).status_code == 403
