"""Aggregations shared by dashboards and MIS reports."""

import calendar
import datetime as dt

from django.db.models import Count, Q, Sum

from attendance.models import AttendanceRecord
from leave.models import LeaveRequest, LeaveType, working_days
from payroll.models import Payslip
from people.models import Department, Employee
from performance.models import RATING_CHOICES, Review


def headcount_by_department():
    rows = Department.objects.annotate(
        n=Count("employees", filter=Q(employees__status=Employee.Status.ACTIVE))
    ).order_by("name")
    return {"labels": [d.name for d in rows], "values": [d.n for d in rows]}


def headcount_by_type():
    rows = (
        Employee.objects.filter(status=Employee.Status.ACTIVE)
        .values("employment_type")
        .annotate(n=Count("id"))
        .order_by("employment_type")
    )
    labels = dict(Employee.EmploymentType.choices)
    return {"labels": [labels[r["employment_type"]] for r in rows], "values": [r["n"] for r in rows]}


def leave_by_type(year: int):
    data = {"labels": [], "approved": [], "pending": [], "rejected": []}
    for lt in LeaveType.objects.all():
        agg = LeaveRequest.objects.filter(leave_type=lt, start_date__year=year).aggregate(
            approved=Sum("days", filter=Q(status=LeaveRequest.Status.APPROVED)),
            pending=Sum("days", filter=Q(status=LeaveRequest.Status.PENDING)),
            rejected=Sum("days", filter=Q(status=LeaveRequest.Status.REJECTED)),
        )
        data["labels"].append(lt.name)
        for key in ("approved", "pending", "rejected"):
            data[key].append(float(agg[key] or 0))
    return data


def attendance_trend(end: dt.date, days: int = 30, employees=None):
    start = end - dt.timedelta(days=days - 1)
    qs = AttendanceRecord.objects.filter(date__range=(start, end), check_in__isnull=False)
    if employees is not None:
        qs = qs.filter(employee__in=employees)
    counts = dict(qs.values_list("date").annotate(n=Count("id")))
    labels, values = [], []
    d = start
    while d <= end:
        if d.weekday() < 5:
            labels.append(d.strftime("%d %b"))
            values.append(counts.get(d, 0))
        d += dt.timedelta(days=1)
    return {"labels": labels, "values": values}


def attendance_by_department(year: int, month: int, today: dt.date):
    """Attendance rate = days present / (active headcount x elapsed working days in the month)."""
    first = dt.date(year, month, 1)
    last = min(dt.date(year, month, calendar.monthrange(year, month)[1]), today)
    wd = working_days(first, last)
    rows = []
    for dept in Department.objects.all():
        emps = Employee.objects.filter(department=dept, status=Employee.Status.ACTIVE)
        recs = AttendanceRecord.objects.filter(employee__in=emps, date__range=(first, last), check_in__isnull=False)
        present = recs.count()
        late = sum(1 for r in recs if r.is_late)
        possible = emps.count() * wd
        rows.append(
            {
                "department": dept.name,
                "headcount": emps.count(),
                "present_days": present,
                "late_days": late,
                "rate": round(100 * present / possible, 1) if possible else 0.0,
            }
        )
    return rows


def payroll_trend(months: int = 6):
    rows = list(
        Payslip.objects.values("year", "month")
        .annotate(gross=Sum("gross"), net=Sum("net_pay"), n=Count("id"))
        .order_by("-year", "-month")[:months]
    )[::-1]
    return {
        "labels": [f"{calendar.month_abbr[r['month']]} {r['year']}" for r in rows],
        "gross": [float(r["gross"]) for r in rows],
        "net": [float(r["net"]) for r in rows],
        "rows": rows,
    }


def payroll_by_department(year: int, month: int):
    return list(
        Payslip.objects.filter(year=year, month=month)
        .values("employee__department__name")
        .annotate(n=Count("id"), gross=Sum("gross"), deductions=Sum("total_deductions"), net=Sum("net_pay"))
        .order_by("employee__department__name")
    )


def rating_distribution(cycle):
    counts = dict(
        Review.objects.filter(cycle=cycle, manager_rating__isnull=False)
        .values_list("manager_rating")
        .annotate(n=Count("id"))
    )
    return {"labels": [label for _, label in RATING_CHOICES], "values": [counts.get(v, 0) for v, _ in RATING_CHOICES]}
