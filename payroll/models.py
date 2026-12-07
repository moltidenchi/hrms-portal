import calendar
import datetime as dt
from decimal import ROUND_HALF_UP, Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from leave.models import LeaveRequest, working_days
from people.models import Employee

TWO = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(TWO, rounding=ROUND_HALF_UP)


class SalaryStructure(models.Model):
    """Monthly salary components (INR)."""

    employee = models.OneToOneField(Employee, on_delete=models.CASCADE, related_name="salary_structure")
    basic = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    hra = models.DecimalField("HRA", max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    special_allowance = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    other_allowance = models.DecimalField(max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    pf_percent = models.DecimalField(
        "PF % of basic",
        max_digits=4,
        decimal_places=2,
        default=Decimal("12.00"),
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    professional_tax = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("200.00"))
    tds_monthly = models.DecimalField("TDS (monthly)", max_digits=10, decimal_places=2, default=0)
    effective_from = models.DateField()

    def __str__(self) -> str:
        return f"Salary structure for {self.employee}"

    @property
    def gross(self) -> Decimal:
        return self.basic + self.hra + self.special_allowance + self.other_allowance


class Payslip(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="payslips")
    year = models.PositiveIntegerField()
    month = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)])
    working_days = models.PositiveSmallIntegerField()
    lop_days = models.DecimalField(max_digits=4, decimal_places=1, default=0)
    basic = models.DecimalField(max_digits=10, decimal_places=2)
    hra = models.DecimalField(max_digits=10, decimal_places=2)
    special_allowance = models.DecimalField(max_digits=10, decimal_places=2)
    other_allowance = models.DecimalField(max_digits=10, decimal_places=2)
    gross = models.DecimalField(max_digits=10, decimal_places=2)
    pf = models.DecimalField(max_digits=10, decimal_places=2)
    professional_tax = models.DecimalField(max_digits=8, decimal_places=2)
    tds = models.DecimalField(max_digits=10, decimal_places=2)
    total_deductions = models.DecimalField(max_digits=10, decimal_places=2)
    net_pay = models.DecimalField(max_digits=10, decimal_places=2)
    generated_by = models.ForeignKey(Employee, null=True, on_delete=models.SET_NULL, related_name="payslips_generated")
    generated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-year", "-month", "employee__employee_code"]
        constraints = [models.UniqueConstraint(fields=["employee", "year", "month"], name="uniq_payslip_month")]

    def __str__(self) -> str:
        return f"Payslip {self.period_label} - {self.employee}"

    @property
    def period_label(self) -> str:
        return f"{calendar.month_name[self.month]} {self.year}"

    @property
    def paid_days(self) -> Decimal:
        return Decimal(self.working_days) - self.lop_days


def month_bounds(year: int, month: int) -> tuple[dt.date, dt.date]:
    return dt.date(year, month, 1), dt.date(year, month, calendar.monthrange(year, month)[1])


def unpaid_leave_days(employee: Employee, year: int, month: int) -> Decimal:
    """Working days of approved unpaid leave falling inside the month (loss of pay)."""
    first, last = month_bounds(year, month)
    total = 0
    for lr in LeaveRequest.objects.filter(
        employee=employee,
        status=LeaveRequest.Status.APPROVED,
        leave_type__is_paid=False,
        start_date__lte=last,
        end_date__gte=first,
    ):
        total += working_days(max(lr.start_date, first), min(lr.end_date, last))
    return Decimal(total)


def compute_payslip(structure: SalaryStructure, year: int, month: int, generated_by=None) -> Payslip:
    """Create or refresh the payslip for one employee and month."""
    first, last = month_bounds(year, month)
    wd = working_days(first, last)
    lop = min(unpaid_leave_days(structure.employee, year, month), Decimal(wd))
    factor = (Decimal(wd) - lop) / Decimal(wd) if wd else Decimal(0)
    basic = money(structure.basic * factor)
    hra = money(structure.hra * factor)
    special = money(structure.special_allowance * factor)
    other = money(structure.other_allowance * factor)
    gross = basic + hra + special + other
    pf = money(basic * structure.pf_percent / 100)
    pt = money(structure.professional_tax) if gross > 0 else Decimal("0.00")
    tds = money(min(structure.tds_monthly, gross))
    deductions = pf + pt + tds
    payslip, _ = Payslip.objects.update_or_create(
        employee=structure.employee,
        year=year,
        month=month,
        defaults={
            "working_days": wd,
            "lop_days": lop,
            "basic": basic,
            "hra": hra,
            "special_allowance": special,
            "other_allowance": other,
            "gross": gross,
            "pf": pf,
            "professional_tax": pt,
            "tds": tds,
            "total_deductions": deductions,
            "net_pay": max(gross - deductions, Decimal("0.00")),
            "generated_by": generated_by,
        },
    )
    return payslip
