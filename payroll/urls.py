from django.urls import path

from . import views

app_name = "payroll"
urlpatterns = [
    path("", views.my_payslips, name="mine"),
    path("payslip/<int:pk>/", views.payslip_detail, name="detail"),
    path("payslip/<int:pk>/pdf/", views.payslip_pdf, name="pdf"),
    path("run/", views.payroll_run, name="run"),
    path("salary/<int:employee_pk>/", views.salary_edit, name="salary_edit"),
]
