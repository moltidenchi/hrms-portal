from django.contrib import admin

from .models import Payslip, SalaryStructure

admin.site.register(SalaryStructure)


@admin.register(Payslip)
class PayslipAdmin(admin.ModelAdmin):
    list_display = ("employee", "year", "month", "gross", "net_pay")
    list_filter = ("year", "month")
