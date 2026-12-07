"""Central, server-side role and object-level access rules.

Every view goes through these helpers so the rules live in one place:
- Admin: everything, including role management.
- HR: all employee, leave, attendance, payroll, review, report and lead data.
- Manager: their own data plus their direct reports.
- Employee: only their own data.
"""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import QuerySet

from .models import Employee


def get_employee(user) -> Employee | None:
    if not user.is_authenticated:
        return None
    try:
        return user.employee
    except Employee.DoesNotExist:
        return None


def employee_required(view):
    """Login required and the user must have an Employee profile."""

    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        emp = get_employee(request.user)
        if emp is None:
            raise PermissionDenied("No employee profile is linked to this account.")
        request.employee = emp
        return view(request, *args, **kwargs)

    return wrapper


def hr_required(view):
    @employee_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.employee.is_hr:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


def admin_required(view):
    @employee_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.employee.is_admin:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


def manager_or_hr_required(view):
    @employee_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not (request.employee.is_hr or request.employee.is_manager):
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


def visible_employees(viewer: Employee) -> QuerySet[Employee]:
    """Employees whose full record the viewer may see."""
    qs = Employee.objects.select_related("user", "department", "manager__user")
    if viewer.is_hr:
        return qs
    if viewer.is_manager:
        return qs.filter(pk=viewer.pk) | qs.filter(manager=viewer)
    return qs.filter(pk=viewer.pk)


def team_members(viewer: Employee) -> QuerySet[Employee]:
    """Employees the viewer supervises (HR/Admin supervise everyone)."""
    qs = Employee.objects.select_related("user", "department").filter(status=Employee.Status.ACTIVE)
    if viewer.is_hr:
        return qs
    return qs.filter(manager=viewer)


def can_view_employee(viewer: Employee, target: Employee) -> bool:
    return viewer.is_hr or viewer.pk == target.pk or viewer.manages(target)


def can_supervise(viewer: Employee, target: Employee) -> bool:
    """May approve leave / mark attendance / review for target. Never for oneself."""
    if viewer.pk == target.pk:
        return False
    return viewer.is_hr or viewer.manages(target)
