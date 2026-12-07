from django.urls import path

from . import views

app_name = "performance"
urlpatterns = [
    path("", views.overview, name="overview"),
    path("cycles/new/", views.create_cycle, name="create_cycle"),
    path("cycles/<int:pk>/close/", views.close_cycle, name="close_cycle"),
    path("reviews/<int:pk>/", views.review_detail, name="detail"),
]
