from django.urls import path

from . import views

app_name = "reports"
urlpatterns = [
    path("", views.mis, name="mis"),
    path("export/<slug:report>.csv", views.export, name="export"),
]
