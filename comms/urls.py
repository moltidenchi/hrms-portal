from django.urls import path

from . import views

app_name = "comms"
urlpatterns = [
    path("", views.board, name="board"),
    path("announcements/new/", views.post_announcement, name="post_announcement"),
    path("announcements/<int:pk>/delete/", views.delete_announcement, name="delete_announcement"),
    path("documents/new/", views.upload_document, name="upload_document"),
    path("documents/<int:pk>/download/", views.download_document, name="download_document"),
]
