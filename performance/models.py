from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from people.models import Employee

RATING_CHOICES = [
    (1, "1 - Needs improvement"),
    (2, "2 - Partially meets expectations"),
    (3, "3 - Meets expectations"),
    (4, "4 - Exceeds expectations"),
    (5, "5 - Outstanding"),
]
rating_validators = [MinValueValidator(1), MaxValueValidator(5)]


class ReviewCycle(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        CLOSED = "CLOSED", "Closed"

    name = models.CharField(max_length=100, unique=True)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    created_by = models.ForeignKey(Employee, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self) -> str:
        return self.name


class Review(models.Model):
    class Stage(models.TextChoices):
        SELF = "SELF", "Awaiting self review"
        MANAGER = "MANAGER", "Awaiting manager review"
        DONE = "DONE", "Completed"

    cycle = models.ForeignKey(ReviewCycle, on_delete=models.CASCADE, related_name="reviews")
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="reviews")
    reviewer = models.ForeignKey(
        Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviews_to_give"
    )
    stage = models.CharField(max_length=10, choices=Stage.choices, default=Stage.SELF)
    goals = models.TextField(blank=True)
    self_rating = models.PositiveSmallIntegerField(
        null=True, blank=True, choices=RATING_CHOICES, validators=rating_validators
    )
    self_comments = models.TextField(blank=True)
    manager_rating = models.PositiveSmallIntegerField(
        null=True, blank=True, choices=RATING_CHOICES, validators=rating_validators
    )
    manager_comments = models.TextField(blank=True)
    self_submitted_at = models.DateTimeField(null=True, blank=True)
    manager_submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["cycle", "employee__employee_code"]
        constraints = [models.UniqueConstraint(fields=["cycle", "employee"], name="uniq_review_per_cycle")]

    def __str__(self) -> str:
        return f"{self.cycle} - {self.employee}"
