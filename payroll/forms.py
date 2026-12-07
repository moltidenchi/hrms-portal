from django import forms
from django.utils import timezone

from .models import SalaryStructure


class SalaryStructureForm(forms.ModelForm):
    class Meta:
        model = SalaryStructure
        fields = [
            "basic",
            "hra",
            "special_allowance",
            "other_allowance",
            "pf_percent",
            "professional_tax",
            "tds_monthly",
            "effective_from",
        ]
        widgets = {"effective_from": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


class GeneratePayrollForm(forms.Form):
    year = forms.IntegerField(min_value=2000, max_value=2100)
    month = forms.IntegerField(min_value=1, max_value=12)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        self.initial.setdefault("year", today.year)
        self.initial.setdefault("month", today.month)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")
