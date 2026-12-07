from django.contrib import admin

from .models import Department, Employee


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "code")


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("employee_code", "full_name", "role", "department", "designation", "status")
    list_filter = ("role", "department", "status")
    search_fields = ("employee_code", "user__first_name", "user__last_name", "user__email")
    raw_id_fields = ("user", "manager")
