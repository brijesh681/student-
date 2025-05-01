from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import *
from .models import User


class UserRegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ["username", "email", "password1", "password2"]


class EmailForm(forms.ModelForm):
    class Meta:
        model = EmailList
        fields = ["email"]


class SubjectMasterForm(forms.ModelForm):
    class Meta:
        model = SubjectMaster
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control rounded-pill"}),
        }

    def clean_name(self):
        name = self.cleaned_data.get("name")
        if SubjectMaster.objects.filter(name=name).exists():
            raise forms.ValidationError("This subject already exists.")
        return name


class BatchForm(forms.ModelForm):
    class Meta:
        model = Batch
        fields = ["name"]


class StudentForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = ["roll_no", "name", "email", "batch"]


class StudentSubjectForm(forms.ModelForm):
    class Meta:
        model = StudentSubject
        fields = ["student", "subject", "pdf_url", "pdf"]
