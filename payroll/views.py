from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from people.models import Employee
from people.permissions import employee_required, hr_required

from .forms import GeneratePayrollForm, SalaryStructureForm
from .models import Payslip, SalaryStructure, compute_payslip
from .pdf import render_payslip_pdf


def _get_visible_payslip(request, pk) -> Payslip:
    """Employees (and managers) only ever see their own payslips; HR/Admin see all."""
    p = get_object_or_404(Payslip.objects.select_related("employee__user", "employee__department"), pk=pk)
    if not (request.employee.is_hr or p.employee_id == request.employee.pk):
        raise PermissionDenied
    return p


@employee_required
def my_payslips(request):
    return render(
        request,
        "payroll/mine.html",
        {
            "payslips": Payslip.objects.filter(employee=request.employee),
            "salary": getattr(request.employee, "salary_structure", None),
        },
    )


@employee_required
def payslip_detail(request, pk):
    return render(request, "payroll/payslip.html", {"p": _get_visible_payslip(request, pk)})


@employee_required
def payslip_pdf(request, pk):
    p = _get_visible_payslip(request, pk)
    resp = HttpResponse(render_payslip_pdf(p), content_type="application/pdf")
    resp["Content-Disposition"] = (
        f'attachment; filename="payslip-{p.employee.employee_code}-{p.year}-{p.month:02d}.pdf"'
    )
    return resp


@hr_required
def payroll_run(request):
    form = GeneratePayrollForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        year, month = form.cleaned_data["year"], form.cleaned_data["month"]
        structures = SalaryStructure.objects.select_related("employee").filter(
            employee__status__in=[Employee.Status.ACTIVE, Employee.Status.ON_NOTICE]
        )
        with transaction.atomic():
            count = len([compute_payslip(s, year, month, request.employee) for s in structures])
        messages.success(request, f"Generated {count} payslip(s) for {month:02d}/{year}.")
        return redirect(f"{request.path}?year={year}&month={month}")
    year = request.GET.get("year")
    month = request.GET.get("month")
    payslips = Payslip.objects.select_related("employee__user", "employee__department")
    if year and month and year.isdigit() and month.isdigit():
        payslips = payslips.filter(year=int(year), month=int(month))
    else:
        latest = Payslip.objects.order_by("-year", "-month").first()
        payslips = payslips.filter(year=latest.year, month=latest.month) if latest else payslips.none()
    totals = payslips.aggregate(
        gross=Sum("gross"), net=Sum("net_pay"), deductions=Sum("total_deductions"), n=Count("id")
    )
    missing = Employee.objects.filter(status=Employee.Status.ACTIVE, salary_structure__isnull=True).select_related(
        "user"
    )
    return render(
        request,
        "payroll/run.html",
        {"form": form, "payslips": payslips, "totals": totals, "missing": missing},
    )


@hr_required
def salary_edit(request, employee_pk):
    emp = get_object_or_404(Employee, pk=employee_pk)
    instance = getattr(emp, "salary_structure", None)
    form = SalaryStructureForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        s = form.save(commit=False)
        s.employee = emp
        s.save()
        messages.success(request, f"Salary structure saved for {emp.full_name}.")
        return redirect("people:detail", pk=emp.pk)
    return render(request, "people/form.html", {"form": form, "title": f"Salary structure - {emp.full_name}"})
