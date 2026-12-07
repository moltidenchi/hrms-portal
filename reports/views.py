import datetime as dt
from decimal import Decimal

from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from attendance.models import AttendanceRecord
from comms.views import visible_announcements
from leads.models import Lead
from leave.models import LeaveRequest, balances
from payroll.models import Payslip
from people.models import Employee
from people.permissions import employee_required, hr_required, team_members
from performance.models import Review, ReviewCycle

from . import metrics
from .exports import csv_response


@employee_required
def dashboard(request):
    me = request.employee
    today = timezone.localdate()
    ctx = {
        "today": today,
        "today_record": AttendanceRecord.objects.filter(employee=me, date=today).first(),
        "balances": balances(me, today.year),
        "latest_payslip": Payslip.objects.filter(employee=me).first(),
        "announcements": visible_announcements(me)[:4],
        "my_open_reviews": Review.objects.filter(
            employee=me, stage=Review.Stage.SELF, cycle__status=ReviewCycle.Status.OPEN
        ).select_related("cycle"),
    }
    if me.is_hr or me.is_manager:
        team = team_members(me).exclude(pk=me.pk)
        present_ids = set(
            AttendanceRecord.objects.filter(employee__in=team, date=today, check_in__isnull=False).values_list(
                "employee_id", flat=True
            )
        )
        ctx.update(
            team_size=team.count(),
            team_present=len(present_ids),
            pending_approvals=LeaveRequest.objects.filter(
                employee__in=team, status=LeaveRequest.Status.PENDING
            ).count(),
            on_leave_today=LeaveRequest.objects.filter(
                employee__in=team, status=LeaveRequest.Status.APPROVED, start_date__lte=today, end_date__gte=today
            ).select_related("employee__user", "leave_type"),
            reviews_to_give=Review.objects.filter(
                reviewer=me, stage=Review.Stage.MANAGER, cycle__status=ReviewCycle.Status.OPEN
            ).count(),
            attendance_chart=metrics.attendance_trend(today, 30, team),
        )
    if me.is_hr:
        payroll = metrics.payroll_trend(6)
        ctx.update(
            headcount=Employee.objects.filter(status=Employee.Status.ACTIVE).count(),
            new_joiners=Employee.objects.filter(date_of_joining__gte=today - dt.timedelta(days=90)).count(),
            new_leads=Lead.objects.filter(status=Lead.Status.NEW).count(),
            dept_chart=metrics.headcount_by_department(),
            leave_chart=metrics.leave_by_type(today.year),
            payroll_chart={k: payroll[k] for k in ("labels", "gross", "net")},
            last_payroll=payroll["rows"][-1] if payroll["rows"] else None,
        )
    return render(request, "reports/dashboard.html", ctx)


def _period(request):
    today = timezone.localdate()
    try:
        year = int(request.GET.get("year", today.year))
        month = int(request.GET.get("month", today.month))
        dt.date(year, month, 1)
    except ValueError:
        year, month = today.year, today.month
    return today, year, month


@hr_required
def mis(request):
    today, year, month = _period(request)
    if "month" not in request.GET:
        # Default to the last payroll period so every MIS section has data.
        latest = Payslip.objects.order_by("-year", "-month").first()
        if latest:
            year, month = latest.year, latest.month
    cycles = ReviewCycle.objects.all()
    cycle = cycles.filter(pk=request.GET.get("cycle")).first() if request.GET.get("cycle", "").isdigit() else None
    cycle = cycle or cycles.first()
    pay_rows = metrics.payroll_by_department(year, month)
    ctx = {
        "year": year,
        "month": month,
        "months": range(1, 13),
        "cycles": cycles,
        "cycle": cycle,
        "headcount_dept": metrics.headcount_by_department(),
        "headcount_type": metrics.headcount_by_type(),
        "leave_chart": metrics.leave_by_type(year),
        "attendance_rows": metrics.attendance_by_department(year, month, today),
        "attendance_chart": metrics.attendance_trend(today, 30),
        "pay_rows": pay_rows,
        "pay_total": {k: sum((r[k] for r in pay_rows), Decimal(0)) for k in ("gross", "deductions", "net")},
        "payroll_chart": {k: v for k, v in metrics.payroll_trend(12).items() if k != "rows"},
        "rating_chart": metrics.rating_distribution(cycle) if cycle else None,
        "review_progress": (
            dict(Review.objects.filter(cycle=cycle).values_list("stage").annotate(n=Count("id"))) if cycle else {}
        ),
    }
    return render(request, "reports/mis.html", ctx)


@hr_required
def export(request, report):
    today, year, month = _period(request)
    if report == "headcount":
        rows = (
            [
                e.employee_code,
                e.full_name,
                e.email,
                e.department.name,
                e.designation,
                e.get_role_display(),
                e.get_employment_type_display(),
                e.get_status_display(),
                e.date_of_joining.isoformat(),
                e.manager.full_name if e.manager else "",
            ]
            for e in Employee.objects.select_related("user", "department", "manager__user")
        )
        return csv_response(
            "headcount.csv",
            ["code", "name", "email", "department", "designation", "role", "type", "status", "joined", "manager"],
            rows,
        )
    if report == "leave":
        rows = (
            [
                r.employee.employee_code,
                r.employee.full_name,
                r.leave_type.name,
                r.start_date.isoformat(),
                r.end_date.isoformat(),
                float(r.days),
                r.get_status_display(),
                r.decided_by.full_name if r.decided_by else "",
            ]
            for r in LeaveRequest.objects.filter(start_date__year=year).select_related(
                "employee__user", "leave_type", "decided_by__user"
            )
        )
        return csv_response(
            f"leave-{year}.csv", ["code", "name", "type", "start", "end", "days", "status", "decided_by"], rows
        )
    if report == "attendance":
        rows = (
            [
                r.employee.employee_code,
                r.employee.full_name,
                r.date.isoformat(),
                timezone.localtime(r.check_in).strftime("%H:%M") if r.check_in else "",
                timezone.localtime(r.check_out).strftime("%H:%M") if r.check_out else "",
                r.hours or "",
                "yes" if r.is_late else "no",
                r.get_source_display(),
                r.marked_by.full_name if r.marked_by else "",
            ]
            for r in AttendanceRecord.objects.filter(date__year=year, date__month=month).select_related(
                "employee__user", "marked_by__user"
            )
        )
        return csv_response(
            f"attendance-{year}-{month:02d}.csv",
            ["code", "name", "date", "check_in", "check_out", "hours", "late", "source", "marked_by"],
            rows,
        )
    if report == "payroll":
        rows = (
            [
                p.employee.employee_code,
                p.employee.full_name,
                p.employee.department.name,
                p.working_days,
                float(p.lop_days),
                float(p.gross),
                float(p.pf),
                float(p.professional_tax),
                float(p.tds),
                float(p.net_pay),
            ]
            for p in Payslip.objects.filter(year=year, month=month).select_related(
                "employee__user", "employee__department"
            )
        )
        return csv_response(
            f"payroll-{year}-{month:02d}.csv",
            ["code", "name", "department", "working_days", "lop_days", "gross", "pf", "pt", "tds", "net"],
            rows,
        )
    if report == "performance":
        cycle = get_object_or_404(ReviewCycle, pk=request.GET.get("cycle", 0) or 0)
        rows = (
            [
                r.employee.employee_code,
                r.employee.full_name,
                r.reviewer.full_name if r.reviewer else "",
                r.get_stage_display(),
                r.self_rating or "",
                r.manager_rating or "",
            ]
            for r in cycle.reviews.select_related("employee__user", "reviewer__user")
        )
        return csv_response(
            f"performance-{cycle.pk}.csv", ["code", "name", "reviewer", "stage", "self_rating", "manager_rating"], rows
        )
    raise Http404("Unknown report")
