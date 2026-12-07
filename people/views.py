from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from .forms import EmployeeForm, MyContactForm
from .models import Department, Employee
from .permissions import can_view_employee, employee_required, hr_required


@employee_required
def directory(request):
    """Company directory: basic work info for everyone; full records are permission-checked."""
    qs = Employee.objects.select_related("user", "department").exclude(status=Employee.Status.EXITED)
    q = request.GET.get("q", "").strip()
    dept = request.GET.get("department", "")
    if q:
        qs = qs.filter(
            Q(user__first_name__icontains=q)
            | Q(user__last_name__icontains=q)
            | Q(employee_code__icontains=q)
            | Q(designation__icontains=q)
        )
    if dept.isdigit():
        qs = qs.filter(department_id=int(dept))
    page = Paginator(qs, 20).get_page(request.GET.get("page"))
    viewable = {e.pk for e in page if can_view_employee(request.employee, e)}
    return render(
        request,
        "people/directory.html",
        {"page": page, "q": q, "dept": dept, "departments": Department.objects.all(), "viewable": viewable},
    )


@employee_required
def employee_detail(request, pk):
    emp = get_object_or_404(Employee.objects.select_related("user", "department", "manager__user"), pk=pk)
    if not can_view_employee(request.employee, emp):
        raise PermissionDenied
    salary = getattr(emp, "salary_structure", None)
    show_salary = request.employee.is_hr or request.employee.pk == emp.pk
    return render(
        request,
        "people/detail.html",
        {
            "emp": emp,
            "salary": salary if show_salary else None,
            "reports": emp.direct_reports.select_related("user").all(),
        },
    )


@employee_required
def my_profile(request):
    return redirect("people:detail", pk=request.employee.pk)


@employee_required
def edit_my_contact(request):
    form = MyContactForm(request.POST or None, instance=request.employee)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your contact details were updated.")
        return redirect("people:me")
    return render(request, "people/form.html", {"form": form, "title": "Update my contact details"})


@hr_required
def employee_create(request):
    form = EmployeeForm(request.POST or None, editor=request.employee)
    if request.method == "POST" and form.is_valid():
        emp = form.save()
        messages.success(request, f"Employee {emp.full_name} created.")
        return redirect("people:detail", pk=emp.pk)
    return render(request, "people/form.html", {"form": form, "title": "Add employee"})


@hr_required
def employee_edit(request, pk):
    emp = get_object_or_404(Employee, pk=pk)
    if emp.is_admin and not request.employee.is_admin:
        raise PermissionDenied("Only Admins can edit Admin accounts.")
    form = EmployeeForm(request.POST or None, instance=emp, editor=request.employee)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Employee record updated.")
        return redirect("people:detail", pk=emp.pk)
    return render(request, "people/form.html", {"form": form, "title": f"Edit {emp.full_name}"})
