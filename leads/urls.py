from django.urls import path

from . import views

app_name = "leads"
urlpatterns = [
    path("", views.lead_list, name="list"),
    path("export.csv", views.export_csv, name="export"),
    path("<int:pk>/", views.lead_detail, name="detail"),
]
