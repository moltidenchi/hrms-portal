import datetime as dt

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from attendance.models import AttendanceRecord


def test_self_check_in_and_out(org, login):
    c = login(org["emp"])
    c.post(reverse("attendance:check"), {"action": "check_in"})
    rec = AttendanceRecord.objects.get(employee=org["emp"], date=timezone.localdate())
    assert rec.check_in and not rec.check_out and rec.source == AttendanceRecord.Source.SELF
    first_in = rec.check_in
    c.post(reverse("attendance:check"), {"action": "check_in"})  # idempotent
    rec.refresh_from_db()
    assert rec.check_in == first_in
    c.post(reverse("attendance:check"), {"action": "check_out"})
    rec.refresh_from_db()
    assert rec.check_out and rec.check_out >= rec.check_in
    assert rec.hours is not None


def test_check_out_without_check_in_creates_nothing(org, login):
    login(org["emp"]).post(reverse("attendance:check"), {"action": "check_out"})
    assert not AttendanceRecord.objects.exists()


def test_check_requires_post(org, login):
    assert login(org["emp"]).get(reverse("attendance:check")).status_code == 405


def test_supervisor_manual_check_in(org, login):
    resp = login(org["mgr"]).post(
        reverse("attendance:team"),
        {"employee": org["emp"].pk, "date": "2026-03-02", "check_in": "09:05", "check_out": "17:45", "note": "site"},
    )
    assert resp.status_code == 302
    rec = AttendanceRecord.objects.get(employee=org["emp"], date=dt.date(2026, 3, 2))
    assert rec.source == AttendanceRecord.Source.MANUAL and rec.marked_by == org["mgr"]
    assert timezone.localtime(rec.check_in).strftime("%H:%M") == "09:05"
    assert rec.hours == 8.67


def test_manual_overrides_existing_record(org, login):
    c = login(org["mgr"])
    data = {"employee": org["emp"].pk, "date": "2026-03-02", "check_in": "09:05"}
    c.post(reverse("attendance:team"), data)
    c.post(reverse("attendance:team"), {**data, "check_in": "08:55"})
    assert AttendanceRecord.objects.filter(employee=org["emp"]).count() == 1


def test_manual_validation(org, login):
    c = login(org["mgr"])
    future = (timezone.localdate() + dt.timedelta(days=2)).isoformat()
    resp = c.post(reverse("attendance:team"), {"employee": org["emp"].pk, "date": future, "check_in": "09:00"})
    assert "future" in str(resp.context["form"].errors)
    resp = c.post(
        reverse("attendance:team"),
        {"employee": org["emp"].pk, "date": "2026-03-02", "check_in": "18:00", "check_out": "09:00"},
    )
    assert "after check-in" in str(resp.context["form"].errors)
    later = (timezone.localtime() + dt.timedelta(minutes=5)).time()
    if later > timezone.localtime().time():  # skip the check right before midnight
        resp = c.post(
            reverse("attendance:team"),
            {"employee": org["emp"].pk, "date": timezone.localdate().isoformat(), "check_in": later.strftime("%H:%M")},
        )
        assert "future" in str(resp.context["form"].errors)


def test_manager_cannot_mark_self(org, login):
    resp = login(org["mgr"]).post(
        reverse("attendance:team"), {"employee": org["mgr"].pk, "date": "2026-03-02", "check_in": "09:00"}
    )
    assert "employee" in resp.context["form"].errors


@override_settings(HRMS_WORKDAY_START="09:30")
def test_is_late(org):
    tz = timezone.get_current_timezone()
    day = dt.date(2026, 3, 2)
    on_time = AttendanceRecord(
        employee=org["emp"], date=day, check_in=timezone.make_aware(dt.datetime(2026, 3, 2, 9, 29), tz)
    )
    late = AttendanceRecord(
        employee=org["emp"], date=day, check_in=timezone.make_aware(dt.datetime(2026, 3, 2, 9, 45), tz)
    )
    assert not on_time.is_late and late.is_late


def test_team_view_shows_present_count(org, login):
    AttendanceRecord.objects.create(employee=org["emp"], date=timezone.localdate(), check_in=timezone.now())
    resp = login(org["mgr"]).get(reverse("attendance:team"))
    assert resp.context["present"] == 1 and resp.context["total"] == 1
