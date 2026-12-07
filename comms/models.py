import uuid
from pathlib import Path

from django.core.validators import FileExtensionValidator
from django.db import models

from people.models import Department, Employee

ALLOWED_DOC_EXTENSIONS = ["pdf", "txt", "md", "docx", "xlsx", "pptx"]
MAX_DOC_BYTES = 5 * 1024 * 1024


def policy_upload_to(instance, filename: str) -> str:
    # Random server-side name: never trust the client filename for paths.
    return f"policies/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"


class Announcement(models.Model):
    title = models.CharField(max_length=200)
    body = models.TextField()
    department = models.ForeignKey(
        Department,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        help_text="Leave empty to publish to the whole company.",
    )
    pinned = models.BooleanField(default=False)
    published_by = models.ForeignKey(Employee, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pinned", "-created_at"]

    def __str__(self) -> str:
        return self.title


class PolicyDocument(models.Model):
    class Category(models.TextChoices):
        POLICY = "POLICY", "Policy"
        HANDBOOK = "HANDBOOK", "Handbook"
        FORM = "FORM", "Form / template"
        OTHER = "OTHER", "Other"

    title = models.CharField(max_length=200)
    category = models.CharField(max_length=10, choices=Category.choices, default=Category.POLICY)
    description = models.TextField(blank=True)
    file = models.FileField(upload_to=policy_upload_to, validators=[FileExtensionValidator(ALLOWED_DOC_EXTENSIONS)])
    original_filename = models.CharField(max_length=255, blank=True)
    uploaded_by = models.ForeignKey(Employee, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category", "title"]

    def __str__(self) -> str:
        return self.title
