import datetime as dt

from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from people.permissions import employee_required, manager_or_hr_required, team_members

from .forms import ManualAttendanceForm
from .models import AttendanceRecord


@employee_required
def my_attendance(request):
    today = timezone.localdate()
    record = AttendanceRecord.objects.filter(employee=request.employee, date=today).first()
    history = AttendanceRecord.objects.filter(
        employee=request.employee, date__gte=today - dt.timedelta(days=30)
    ).select_related("marked_by__user")
    return render(request, "attendance/mine.html", {"today_record": record, "history": history, "today": today})


@employee_required
@require_POST
def self_check(request):
    """Portal self check-in / check-out for the current day."""
    action = request.POST.get("action")
    now = timezone.now()
    today = timezone.localdate()
    record, created = AttendanceRecord.objects.get_or_create(
        employee=request.employee, date=today, defaults={"source": AttendanceRecord.Source.SELF}
    )
    if action == "check_in":
        if record.check_in:
            messages.info(request, "You have already checked in today.")
        else:
            record.check_in = now
            record.save()
            messages.success(request, f"Checked in at {timezone.localtime(now):%H:%M}.")
    elif action == "check_out":
        if not record.check_in:
            messages.error(request, "Check in before checking out.")
        elif record.check_out:
            messages.info(request, "You have already checked out today.")
        else:
            record.check_out = now
            record.save()
            messages.success(request, f"Checked out at {timezone.localtime(now):%H:%M}.")
    else:
        messages.error(request, "Unknown action.")
    if created and not record.check_in:
        record.delete()
    return redirect("attendance:mine")


@manager_or_hr_required
def team_attendance(request):
    team = team_members(request.employee).exclude(pk=request.employee.pk)
    form = ManualAttendanceForm(request.POST or None, team=team)
    if request.method == "POST" and form.is_valid():
        rec = form.save(marked_by=request.employee)
        messages.success(request, f"Attendance marked for {rec.employee.full_name} on {rec.date}.")
        return redirect("attendance:team")
    try:
        day = dt.date.fromisoformat(request.GET.get("date", ""))
    except ValueError:
        day = timezone.localdate()
    records = {r.employee_id: r for r in AttendanceRecord.objects.filter(employee__in=team, date=day)}
    rows = [{"emp": e, "rec": records.get(e.pk)} for e in team.order_by("employee_code")]
    present = sum(1 for r in rows if r["rec"] and r["rec"].check_in)
    return render(
        request,
        "attendance/team.html",
        {"form": form, "rows": rows, "day": day, "present": present, "total": len(rows)},
    )
