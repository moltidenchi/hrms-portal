from pathlib import Path

from django import forms

from .models import MAX_DOC_BYTES, Announcement, PolicyDocument


class AnnouncementForm(forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ["title", "body", "department", "pinned"]
        widgets = {"body": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name == "pinned":
                field.widget.attrs["class"] = "form-check-input"
            else:
                css = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
                field.widget.attrs.setdefault("class", css)


class PolicyDocumentForm(forms.ModelForm):
    class Meta:
        model = PolicyDocument
        fields = ["title", "category", "description", "file"]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs.setdefault("class", css)

    def clean_file(self):
        f = self.cleaned_data["file"]
        if f and f.size > MAX_DOC_BYTES:
            raise forms.ValidationError("Files must be 5 MB or smaller.")
        return f

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.original_filename = Path(self.cleaned_data["file"].name).name[:255]
        if commit:
            obj.save()
        return obj
