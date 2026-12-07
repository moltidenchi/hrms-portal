from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from django.views.generic import RedirectView

from leads import views as lead_views
from people.auth import ThrottledLoginView
from reports import views as report_views

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="dashboard", permanent=False)),
    path("dashboard/", report_views.dashboard, name="dashboard"),
    path("login/", ThrottledLoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path(
        "password/",
        auth_views.PasswordChangeView.as_view(success_url="/dashboard/"),
        name="password_change",
    ),
    path("contact/", lead_views.capture, name="public_contact"),
    path("contact/thanks/", lead_views.thanks, name="public_contact_thanks"),
    path("employees/", include("people.urls")),
    path("leave/", include("leave.urls")),
    path("attendance/", include("attendance.urls")),
    path("payroll/", include("payroll.urls")),
    path("performance/", include("performance.urls")),
    path("info/", include("comms.urls")),
    path("leads/", include("leads.urls")),
    path("reports/", include("reports.urls")),
    path("django-admin/", admin.site.urls),
]
