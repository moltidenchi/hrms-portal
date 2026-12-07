from django.db import models

from people.models import Employee


class Lead(models.Model):
    class Status(models.TextChoices):
        NEW = "NEW", "New"
        CONTACTED = "CONTACTED", "Contacted"
        QUALIFIED = "QUALIFIED", "Qualified"
        CONVERTED = "CONVERTED", "Converted"
        LOST = "LOST", "Lost"

    class Interest(models.TextChoices):
        DEMO = "DEMO", "Product demo"
        PRICING = "PRICING", "Pricing"
        PARTNERSHIP = "PARTNERSHIP", "Partnership"
        CAREERS = "CAREERS", "Careers"
        OTHER = "OTHER", "Other"

    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    company = models.CharField(max_length=120, blank=True)
    interest = models.CharField(max_length=12, choices=Interest.choices, default=Interest.DEMO)
    message = models.TextField(max_length=2000, blank=True)
    source = models.CharField(max_length=50, default="website")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.NEW)
    assigned_to = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name="leads")
    notes = models.TextField(blank=True)
    consent = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} <{self.email}>"
