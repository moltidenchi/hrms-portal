from django.urls import path

from . import views

app_name = "attendance"
urlpatterns = [
    path("", views.my_attendance, name="mine"),
    path("check/", views.self_check, name="check"),
    path("team/", views.team_attendance, name="team"),
]
