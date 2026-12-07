import datetime as dt
from decimal import Decimal

from django.urls import reverse

from leave.models import LeaveAllocation, LeaveRequest, balances, working_days

MON = dt.date(2026, 3, 2)


def apply(client, lt, start, end, reason="Family event"):
    return client.post(
        reverse("leave:mine"),
        {"leave_type": lt.pk, "start_date": start.isoformat(), "end_date": end.isoformat(), "reason": reason},
    )


def test_working_days_excludes_weekends():
    assert working_days(MON, MON + dt.timedelta(days=6)) == 5
    assert working_days(dt.date(2026, 3, 7), dt.date(2026, 3, 8)) == 0
    assert working_days(MON, MON - dt.timedelta(days=1)) == 0


def test_full_request_approve_flow_updates_balance(org, login, leave_types):
    cl = leave_types["CL"]
    resp = apply(login(org["emp"]), cl, MON, MON + dt.timedelta(days=2))
    assert resp.status_code == 302
    lr = LeaveRequest.objects.get(employee=org["emp"])
    assert lr.days == 3 and lr.status == LeaveRequest.Status.PENDING
    bal = {b["type"].code: b for b in balances(org["emp"], 2026)}["CL"]
    assert bal["pending"] == 3 and bal["available"] == 2

    resp = login(org["mgr"]).post(reverse("leave:decide", args=[lr.pk]), {"decision": "approve", "note": "ok"})
    assert resp.status_code == 302
    lr.refresh_from_db()
    assert lr.status == LeaveRequest.Status.APPROVED and lr.decided_by == org["mgr"] and lr.decision_note == "ok"
    bal = {b["type"].code: b for b in balances(org["emp"], 2026)}["CL"]
    assert bal["used"] == 3 and bal["pending"] == 0 and bal["available"] == 2


def test_reject_flow(org, login, leave_types):
    apply(login(org["emp"]), leave_types["CL"], MON, MON)
    lr = LeaveRequest.objects.get()
    login(org["hr"]).post(reverse("leave:decide", args=[lr.pk]), {"decision": "reject"})
    lr.refresh_from_db()
    assert lr.status == LeaveRequest.Status.REJECTED


def test_cannot_decide_twice(org, login, leave_types):
    apply(login(org["emp"]), leave_types["CL"], MON, MON)
    lr = LeaveRequest.objects.get()
    c = login(org["mgr"])
    c.post(reverse("leave:decide", args=[lr.pk]), {"decision": "approve"})
    c.post(reverse("leave:decide", args=[lr.pk]), {"decision": "reject"})
    lr.refresh_from_db()
    assert lr.status == LeaveRequest.Status.APPROVED


def test_insufficient_balance_rejected(org, login, leave_types):
    resp = apply(login(org["emp"]), leave_types["CL"], MON, MON + dt.timedelta(days=7))  # 6 working days > 5
    assert resp.status_code == 200
    assert "Insufficient" in str(resp.context["form"].errors)
    assert not LeaveRequest.objects.exists()


def test_allocation_overrides_quota(org, login, leave_types):
    LeaveAllocation.objects.create(employee=org["emp"], leave_type=leave_types["CL"], year=2026, days=Decimal(10))
    assert apply(login(org["emp"]), leave_types["CL"], MON, MON + dt.timedelta(days=7)).status_code == 302


def test_unpaid_leave_has_no_balance_limit(org, login, leave_types):
    assert apply(login(org["emp"]), leave_types["LWP"], MON, MON + dt.timedelta(days=11)).status_code == 302


def test_overlap_rejected(org, login, leave_types):
    c = login(org["emp"])
    apply(c, leave_types["CL"], MON, MON + dt.timedelta(days=1))
    resp = apply(c, leave_types["LWP"], MON + dt.timedelta(days=1), MON + dt.timedelta(days=3))
    assert "overlapping" in str(resp.context["form"].errors)


def test_invalid_ranges(org, login, leave_types):
    c = login(org["emp"])
    assert "End date" in str(apply(c, leave_types["CL"], MON, MON - dt.timedelta(days=1)).context["form"].errors)
    weekend = dt.date(2026, 3, 7)
    assert "no working days" in str(
        apply(c, leave_types["CL"], weekend, weekend + dt.timedelta(days=1)).context["form"].errors
    )
    assert "two calendar years" in str(
        apply(c, leave_types["LWP"], dt.date(2026, 12, 30), dt.date(2027, 1, 2)).context["form"].errors
    )


def test_cancel_pending_only(org, login, leave_types):
    c = login(org["emp"])
    apply(c, leave_types["CL"], MON, MON)
    lr = LeaveRequest.objects.get()
    c.post(reverse("leave:cancel", args=[lr.pk]))
    lr.refresh_from_db()
    assert lr.status == LeaveRequest.Status.CANCELLED
    lr.status = LeaveRequest.Status.APPROVED
    lr.save()
    c.post(reverse("leave:cancel", args=[lr.pk]))
    lr.refresh_from_db()
    assert lr.status == LeaveRequest.Status.APPROVED


def test_approval_rechecks_balance(org, login, leave_types):
    """Two pending requests that together exceed quota: the second approval is blocked."""
    LeaveRequest.objects.create(
        employee=org["emp"],
        leave_type=leave_types["CL"],
        start_date=MON,
        end_date=MON + dt.timedelta(days=3),
        days=4,
        reason="a",
        status=LeaveRequest.Status.APPROVED,
    )
    lr = LeaveRequest.objects.create(
        employee=org["emp"],
        leave_type=leave_types["CL"],
        start_date=MON + dt.timedelta(days=7),
        end_date=MON + dt.timedelta(days=8),
        days=2,
        reason="b",
    )
    login(org["mgr"]).post(reverse("leave:decide", args=[lr.pk]), {"decision": "approve"})
    lr.refresh_from_db()
    assert lr.status == LeaveRequest.Status.PENDING


def test_team_calendar_shows_upcoming_approved(org, login, leave_types):
    from django.utils import timezone

    today = timezone.localdate()
    LeaveRequest.objects.create(
        employee=org["emp"],
        leave_type=leave_types["LWP"],
        start_date=today,
        end_date=today + dt.timedelta(days=1),
        days=1,
        reason="a",
        status=LeaveRequest.Status.APPROVED,
    )
    resp = login(org["mgr"]).get(reverse("leave:calendar"))
    assert len(resp.context["requests"]) == 1
    assert len(login(org["mgr2"]).get(reverse("leave:calendar")).context["requests"]) == 0
