from decimal import Decimal

from django import forms

from .models import LeaveRequest, LeaveType, days_taken, entitlement, working_days


class LeaveRequestForm(forms.ModelForm):
    class Meta:
        model = LeaveRequest
        fields = ["leave_type", "start_date", "end_date", "reason"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "reason": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, employee, **kwargs):
        super().__init__(*args, **kwargs)
        self.employee = employee
        self.fields["leave_type"].queryset = LeaveType.objects.all()
        for field in self.fields.values():
            css = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs.setdefault("class", css)

    def clean(self):
        cleaned = super().clean()
        start, end, lt = cleaned.get("start_date"), cleaned.get("end_date"), cleaned.get("leave_type")
        if not (start and end and lt):
            return cleaned
        if end < start:
            raise forms.ValidationError("End date must be on or after the start date.")
        if start.year != end.year:
            raise forms.ValidationError("A leave request cannot span two calendar years; split it in two.")
        days = Decimal(working_days(start, end))
        if days == 0:
            raise forms.ValidationError("The selected range contains no working days.")
        overlap = LeaveRequest.objects.filter(
            employee=self.employee,
            status__in=[LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED],
            start_date__lte=end,
            end_date__gte=start,
        )
        if overlap.exists():
            raise forms.ValidationError("You already have a pending or approved request overlapping these dates.")
        if lt.is_paid:
            committed = days_taken(
                self.employee, lt, start.year, [LeaveRequest.Status.APPROVED, LeaveRequest.Status.PENDING]
            )
            available = entitlement(self.employee, lt, start.year) - committed
            if days > available:
                raise forms.ValidationError(
                    f"Insufficient {lt.name} balance: {available} day(s) available, {days} requested."
                )
        cleaned["days"] = days
        return cleaned

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.employee = self.employee
        obj.days = self.cleaned_data["days"]
        if commit:
            obj.save()
        return obj


class DecisionForm(forms.Form):
    decision = forms.ChoiceField(choices=[("approve", "Approve"), ("reject", "Reject")])
    note = forms.CharField(max_length=500, required=False)
