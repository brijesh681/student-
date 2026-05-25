from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import *
from .models import User
from django.contrib.auth import get_user_model
User = get_user_model()



class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name']
        widgets = {
            "username": forms.TextInput(attrs={"class": "form-control rounded-pill"}),
            "email": forms.EmailInput(attrs={"class": "form-control rounded-pill"}),
            "first_name": forms.TextInput(attrs={"class": "form-control rounded-pill"}),
            "last_name": forms.TextInput(attrs={"class": "form-control rounded-pill"}),
        }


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


class SchoolForm(forms.ModelForm):
    class Meta:
        model = Schoolname
        fields = '__all__'


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = '__all__'


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = '__all__'


class BatchForm(forms.ModelForm):
    class Meta:
        model = Batch
        fields = '__all__'


class SemesterForm(forms.ModelForm):
    class Meta:
        model = Semester
        fields = '__all__'
class StudentForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = '__all__'


class StudentSubjectForm(forms.ModelForm):
    class Meta:
        model = StudentSubject
        fields = ["student", "subject", "attendance", "pdf_url", "pdf"]

class InternalQuestionForm(forms.ModelForm):
    class Meta:
        model = InternalquestionList
        fields = ['question', 'level', 'subject', 'subsubject', 'where', 'when']
class InternalquestionForm(forms.ModelForm):
    class Meta:
        model = InternalquestionList
        exclude = ['subject', 'subsubject']


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subjects
        fields = '__all__'


class StudentSubjectForm(forms.ModelForm):
    class Meta:
        model = StudentSubjects
        fields = ['student_semester'] 
class StudentSemesterForm(forms.ModelForm):
    class Meta:
        model = StudentSemester
        fields = '__all__'


from django import forms
from .models import Marks, Subjects, StudentSubjects


class MarksForm(forms.ModelForm):

    class Meta:
        model = Marks

        fields = ['student', 'subject', 'marks']

        widgets = {

            'student': forms.Select(
                attrs={
                    'class': 'form-select rounded-pill'
                }
            ),

            'subject': forms.Select(
                attrs={
                    'class': 'form-select rounded-pill'
                }
            ),

            'marks': forms.NumberInput(
                attrs={
                    'class': 'form-control rounded-pill',
                    'placeholder': 'Enter Marks'
                }
            ),
        }

    def __init__(self, *args, **kwargs):

        student_id = kwargs.pop('student_id', None)

        super().__init__(*args, **kwargs)

        # Initially empty
        self.fields['subject'].queryset = Subjects.objects.none()

        # Load mapped subjects
        if student_id:

            mapped_subjects = StudentSubjects.objects.filter(
                student_semester__student_id=student_id
            ).values_list('subject_id', flat=True)

            self.fields['subject'].queryset = Subjects.objects.filter(
                id__in=mapped_subjects
            )