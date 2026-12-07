import datetime as dt
from decimal import Decimal

from django.db import models
from django.db.models import Sum

from people.models import Employee


def working_days(start: dt.date, end: dt.date) -> int:
    """Mon-Fri days between start and end, inclusive."""
    if end < start:
        return 0
    days = 0
    current = start
    while current <= end:
        if current.weekday() < 5:
            days += 1
        current += dt.timedelta(days=1)
    return days


class LeaveType(models.Model):
    name = models.CharField(max_length=50, unique=True)
    code = models.CharField(max_length=10, unique=True)
    annual_quota = models.DecimalField(max_digits=5, decimal_places=1, default=Decimal("0"))
    is_paid = models.BooleanField(default=True, help_text="Unpaid leave reduces payslip pay (loss of pay).")

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class LeaveAllocation(models.Model):
    """Per-employee, per-year entitlement. Defaults to the leave type quota when absent."""

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leave_allocations")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.CASCADE)
    year = models.PositiveIntegerField()
    days = models.DecimalField(max_digits=5, decimal_places=1)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["employee", "leave_type", "year"], name="uniq_leave_allocation")]

    def __str__(self) -> str:
        return f"{self.employee} {self.leave_type} {self.year}: {self.days}"


class LeaveRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leave_requests")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT)
    start_date = models.DateField()
    end_date = models.DateField()
    days = models.DecimalField(max_digits=5, decimal_places=1)
    reason = models.TextField(max_length=1000)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    decided_by = models.ForeignKey(
        Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name="leave_decisions"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.employee} {self.leave_type} {self.start_date}..{self.end_date}"


def entitlement(employee: Employee, leave_type: LeaveType, year: int) -> Decimal:
    alloc = LeaveAllocation.objects.filter(employee=employee, leave_type=leave_type, year=year).first()
    return alloc.days if alloc else leave_type.annual_quota


def days_taken(employee: Employee, leave_type: LeaveType, year: int, statuses=None) -> Decimal:
    statuses = statuses or [LeaveRequest.Status.APPROVED]
    total = LeaveRequest.objects.filter(
        employee=employee, leave_type=leave_type, start_date__year=year, status__in=statuses
    ).aggregate(t=Sum("days"))["t"]
    return total or Decimal("0")


def balances(employee: Employee, year: int) -> list[dict]:
    rows = []
    for lt in LeaveType.objects.all():
        allocated = entitlement(employee, lt, year)
        used = days_taken(employee, lt, year)
        pending = days_taken(employee, lt, year, [LeaveRequest.Status.PENDING])
        rows.append(
            {
                "type": lt,
                "allocated": allocated,
                "used": used,
                "pending": pending,
                "available": allocated - used - pending if lt.is_paid else None,
            }
        )
    return rows
