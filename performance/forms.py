from django import forms

from .models import RATING_CHOICES, Review, ReviewCycle


def _style(form):
    for field in form.fields.values():
        css = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
        field.widget.attrs.setdefault("class", css)


class CycleForm(forms.ModelForm):
    class Meta:
        model = ReviewCycle
        fields = ["name", "start_date", "end_date"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("start_date") and cleaned.get("end_date") and cleaned["end_date"] < cleaned["start_date"]:
            raise forms.ValidationError("End date must be after start date.")
        return cleaned


class SelfReviewForm(forms.ModelForm):
    self_rating = forms.TypedChoiceField(choices=RATING_CHOICES, coerce=int)

    class Meta:
        model = Review
        fields = ["goals", "self_rating", "self_comments"]
        widgets = {"goals": forms.Textarea(attrs={"rows": 3}), "self_comments": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["self_comments"].required = True
        _style(self)


class ManagerReviewForm(forms.ModelForm):
    manager_rating = forms.TypedChoiceField(choices=RATING_CHOICES, coerce=int)

    class Meta:
        model = Review
        fields = ["manager_rating", "manager_comments"]
        widgets = {"manager_comments": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["manager_comments"].required = True
        _style(self)
