import datetime as dt

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from people.permissions import can_supervise, employee_required, manager_or_hr_required, team_members

from .forms import DecisionForm, LeaveRequestForm
from .models import LeaveRequest, balances, days_taken, entitlement


@employee_required
def my_leave(request):
    year = timezone.localdate().year
    form = LeaveRequestForm(request.POST or None, employee=request.employee)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Leave request submitted for approval.")
        return redirect("leave:mine")
    return render(
        request,
        "leave/mine.html",
        {
            "form": form,
            "year": year,
            "balances": balances(request.employee, year),
            "requests": request.employee.leave_requests.select_related("leave_type", "decided_by__user"),
        },
    )


@employee_required
@require_POST
def cancel(request, pk):
    lr = get_object_or_404(LeaveRequest, pk=pk, employee=request.employee)
    if lr.status != LeaveRequest.Status.PENDING:
        messages.error(request, "Only pending requests can be cancelled.")
    else:
        lr.status = LeaveRequest.Status.CANCELLED
        lr.save(update_fields=["status"])
        messages.success(request, "Leave request cancelled.")
    return redirect("leave:mine")


@manager_or_hr_required
def approvals(request):
    team = team_members(request.employee).exclude(pk=request.employee.pk)
    status = request.GET.get("status", LeaveRequest.Status.PENDING)
    qs = LeaveRequest.objects.filter(employee__in=team).select_related("employee__user", "leave_type")
    if status in LeaveRequest.Status.values:
        qs = qs.filter(status=status)
    return render(
        request,
        "leave/approvals.html",
        {"requests": qs[:200], "status": status, "statuses": LeaveRequest.Status.choices},
    )


@manager_or_hr_required
@require_POST
def decide(request, pk):
    form = DecisionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Invalid decision.")
        return redirect("leave:approvals")
    with transaction.atomic():
        lr = get_object_or_404(LeaveRequest.objects.select_for_update().select_related("employee", "leave_type"), pk=pk)
        if not can_supervise(request.employee, lr.employee):
            raise PermissionDenied
        if lr.status != LeaveRequest.Status.PENDING:
            messages.error(request, "This request has already been decided.")
            return redirect("leave:approvals")
        approve = form.cleaned_data["decision"] == "approve"
        if approve and lr.leave_type.is_paid:
            year = lr.start_date.year
            available = entitlement(lr.employee, lr.leave_type, year) - days_taken(lr.employee, lr.leave_type, year)
            if lr.days > available:
                messages.error(request, f"Cannot approve: only {available} day(s) of balance left.")
                return redirect("leave:approvals")
        lr.status = LeaveRequest.Status.APPROVED if approve else LeaveRequest.Status.REJECTED
        lr.decided_by = request.employee
        lr.decided_at = timezone.now()
        lr.decision_note = form.cleaned_data["note"]
        lr.save()
    messages.success(request, f"Request {lr.get_status_display().lower()} for {lr.employee.full_name}.")
    return redirect("leave:approvals")


@manager_or_hr_required
def team_calendar(request):
    """Who is on approved leave in the next 30 days (team-scoped)."""
    today = timezone.localdate()
    horizon = today + dt.timedelta(days=30)
    qs = (
        LeaveRequest.objects.filter(
            employee__in=team_members(request.employee),
            status=LeaveRequest.Status.APPROVED,
            end_date__gte=today,
            start_date__lte=horizon,
        )
        .select_related("employee__user", "leave_type")
        .order_by("start_date")
    )
    return render(request, "leave/calendar.html", {"requests": qs, "today": today, "horizon": horizon})
