import datetime as dt

from django import forms
from django.utils import timezone

from .models import AttendanceRecord


class ManualAttendanceForm(forms.Form):
    """Supervisor marks attendance for a team member (e.g. on-site staff without portal access)."""

    employee = forms.ModelChoiceField(queryset=None)
    date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    check_in = forms.TimeField(widget=forms.TimeInput(attrs={"type": "time"}))
    check_out = forms.TimeField(widget=forms.TimeInput(attrs={"type": "time"}), required=False)
    note = forms.CharField(max_length=255, required=False)

    def __init__(self, *args, team, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["employee"].queryset = team
        self.fields["employee"].label_from_instance = lambda e: f"{e.full_name} ({e.employee_code})"
        self.initial.setdefault("date", timezone.localdate())
        for field in self.fields.values():
            css = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs.setdefault("class", css)

    def clean(self):
        cleaned = super().clean()
        day, cin, cout = cleaned.get("date"), cleaned.get("check_in"), cleaned.get("check_out")
        if day and day > timezone.localdate():
            raise forms.ValidationError("Attendance cannot be marked for a future date.")
        if day and cin and day == timezone.localdate() and cin > timezone.localtime().time():
            raise forms.ValidationError("Check-in time cannot be in the future.")
        if cin and cout and cout <= cin:
            raise forms.ValidationError("Check-out must be after check-in.")
        return cleaned

    def save(self, marked_by) -> AttendanceRecord:
        tz = timezone.get_current_timezone()
        d = self.cleaned_data
        cin = timezone.make_aware(dt.datetime.combine(d["date"], d["check_in"]), tz)
        cout = timezone.make_aware(dt.datetime.combine(d["date"], d["check_out"]), tz) if d["check_out"] else None
        record, _ = AttendanceRecord.objects.update_or_create(
            employee=d["employee"],
            date=d["date"],
            defaults={
                "check_in": cin,
                "check_out": cout,
                "source": AttendanceRecord.Source.MANUAL,
                "marked_by": marked_by,
                "note": d["note"],
            },
        )
        return record
