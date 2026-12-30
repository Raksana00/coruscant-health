from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from . import models as m


class RegisterForm(UserCreationForm):
    role = forms.ChoiceField(choices=[("patient", "Patient"), ("doctor", "Doctor")])
    license_number = forms.CharField(required=False, help_text="Doctors only")

    class Meta:
        model = m.User
        fields = ["username", "first_name", "last_name", "email", "role"]

    def clean(self):
        data = super().clean()
        if data.get("role") == "doctor" and not data.get("license_number"):
            self.add_error("license_number", "Enter your medical license number.")
        return data


class LoginForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not (user.is_approved or user.is_superuser):
            raise forms.ValidationError("Your account is waiting for administrator approval.")


def model_form(model_class, names):
    return forms.modelform_factory(model_class, fields=names)


ReadingForm = model_form(m.BiometricReading, ["heart_rate", "spo2", "temperature", "systolic", "diastolic"])
ReportForm = model_form(m.MedicalReport, ["diagnosis", "prescription"])
OrderForm = model_form(m.ServiceOrder, ["service", "notes"])
MessageForm = model_form(m.Message, ["body"])


class FileForm(forms.Form):
    file = forms.FileField(help_text="Maximum 5 MB")

    def clean_file(self):
        f = self.cleaned_data["file"]
        if f.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Choose a file smaller than 5 MB.")
        return f


class CsvForm(FileForm):
    pass


class ResultForm(forms.Form):
    result = forms.CharField(widget=forms.Textarea)
    file = forms.FileField(required=False)

    clean_file = lambda self: FileForm.clean_file(self) if self.cleaned_data.get("file") else None


class IntakeForm(forms.Form):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    complaint = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}))
    priority = forms.TypedChoiceField(choices=[(1, "Critical"), (2, "Urgent"), (3, "Stable")], coerce=int)
    blood_type = forms.CharField(required=False, max_length=3)
    allergies = forms.CharField(required=False)
