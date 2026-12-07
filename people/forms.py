from django import forms
from django.contrib.auth import get_user_model, password_validation

from .models import Employee, Role

User = get_user_model()


class EmployeeForm(forms.ModelForm):
    """HR/Admin form for creating and editing employee records."""

    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    username = forms.CharField(max_length=150)
    password = forms.CharField(
        widget=forms.PasswordInput,
        required=False,
        help_text="Required for new employees. Leave blank to keep the current password.",
    )

    class Meta:
        model = Employee
        fields = [
            "employee_code",
            "role",
            "department",
            "designation",
            "manager",
            "employment_type",
            "status",
            "date_of_joining",
            "date_of_birth",
            "phone",
            "address",
            "emergency_contact_name",
            "emergency_contact_phone",
            "bank_account_last4",
        ]
        widgets = {
            "date_of_joining": forms.DateInput(attrs={"type": "date"}),
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "address": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, editor: Employee, **kwargs):
        super().__init__(*args, **kwargs)
        self.editor = editor
        self.fields["manager"].queryset = Employee.objects.select_related("user").filter(status=Employee.Status.ACTIVE)
        if self.instance.pk:
            self.fields["manager"].queryset = self.fields["manager"].queryset.exclude(pk=self.instance.pk)
            u = self.instance.user
            self.initial.update(first_name=u.first_name, last_name=u.last_name, email=u.email, username=u.username)
        # Only Admins may grant or change roles; HR can't escalate anyone (incl. themselves).
        if not editor.is_admin:
            self.fields["role"].disabled = True
            self.fields["role"].help_text = "Only Admins can change roles."
        for field in self.fields.values():
            css = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs.setdefault("class", css)

    def clean_username(self):
        username = self.cleaned_data["username"]
        qs = User.objects.filter(username__iexact=username)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.user_id)
        if qs.exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def clean_bank_account_last4(self):
        value = self.cleaned_data["bank_account_last4"]
        if value and (len(value) != 4 or not value.isdigit()):
            raise forms.ValidationError("Enter exactly 4 digits.")
        return value

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password")
        if not self.instance.pk and not password:
            self.add_error("password", "A password is required for new employees.")
        if password:
            user = (
                self.instance.user
                if self.instance.pk
                else User(username=cleaned.get("username", ""), email=cleaned.get("email", ""))
            )
            try:
                password_validation.validate_password(password, user)
            except forms.ValidationError as exc:
                self.add_error("password", exc)
        return cleaned

    def save(self, commit=True):
        emp = super().save(commit=False)
        user = emp.user if emp.pk else User()
        user.username = self.cleaned_data["username"]
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]
        if self.cleaned_data.get("password"):
            user.set_password(self.cleaned_data["password"])
        user.is_staff = emp.role == Role.ADMIN
        user.save()
        emp.user = user
        if commit:
            emp.save()
        return emp


class MyContactForm(forms.ModelForm):
    """Fields an employee may update on their own record."""

    class Meta:
        model = Employee
        fields = ["phone", "address", "emergency_contact_name", "emergency_contact_phone"]
        widgets = {"address": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")
