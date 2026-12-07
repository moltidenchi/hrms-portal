import datetime as dt

from django.conf import settings
from django.db import models
from django.utils import timezone

from people.models import Employee


class AttendanceRecord(models.Model):
    class Source(models.TextChoices):
        SELF = "SELF", "Self (portal)"
        MANUAL = "MANUAL", "Manual (supervisor)"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="attendance")
    date = models.DateField()
    check_in = models.DateTimeField(null=True, blank=True)
    check_out = models.DateTimeField(null=True, blank=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.SELF)
    marked_by = models.ForeignKey(
        Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name="attendance_marked"
    )
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "employee__employee_code"]
        constraints = [models.UniqueConstraint(fields=["employee", "date"], name="uniq_attendance_per_day")]

    def __str__(self) -> str:
        return f"{self.employee} {self.date}"

    @property
    def hours(self) -> float | None:
        if self.check_in and self.check_out:
            return round((self.check_out - self.check_in).total_seconds() / 3600, 2)
        return None

    @property
    def is_late(self) -> bool:
        if not self.check_in:
            return False
        h, m = (int(x) for x in settings.HRMS_WORKDAY_START.split(":"))
        local = timezone.localtime(self.check_in)
        return local.time() > dt.time(h, m)
