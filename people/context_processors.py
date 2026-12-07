from django.conf import settings

from .permissions import get_employee


def current_employee(request):
    emp = get_employee(getattr(request, "user", None)) if hasattr(request, "user") else None
    return {
        "me": emp,
        "company_name": settings.HRMS_COMPANY_NAME,
        "is_hr": bool(emp and emp.is_hr),
        "is_admin_role": bool(emp and emp.is_admin),
        "is_manager": bool(emp and emp.is_manager),
    }
