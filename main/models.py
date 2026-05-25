from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


# 1. Custom User model (Admin/Teacher login)
class User(AbstractUser):
    email = models.EmailField(unique=True)
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]  # email will be used as username

    def __str__(self):
        return self.email

class Schoolname(models.Model):
    name = models.CharField(max_length=200, unique=True)
    def __str__(self):
        return self.name
    
class Department(models.Model):
    school = models.ForeignKey(Schoolname, on_delete=models.CASCADE)
    name = models.CharField(max_length=200, unique=True)
    def __str__(self):
        return self.name

class Course(models.Model):
    name = models.CharField(max_length=100)  # B.Tech
    duration = models.IntegerField()  # in years (4)

    def __str__(self):
        return self.name
    
class Batch(models.Model):
    name = models.CharField(max_length=100, unique=True)
    duration = models.IntegerField()  # years, e.g. 4, 2
    def __str__(self):
        return self.name
class Semester(models.Model):
    batch = models.ForeignKey(Batch, on_delete=models.CASCADE)
    semester_number = models.IntegerField()  # 1 to 8

    def __str__(self):
        return f"Sem {self.semester_number} - {self.batch}"



# 2. Student model
class Student(models.Model):
    roll_no = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    email = models.EmailField(blank=True, null=True)
    batch = models.ForeignKey(Batch, on_delete=models.SET_NULL, null=True, blank=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    # Student Photo
    photo = models.ImageField(upload_to='student_photos/',null=True,blank=True)
    course= models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.roll_no} - {self.name}"

class Subjects(models.Model):
    name = models.CharField(max_length=100)
    department = models.ForeignKey(Department, on_delete=models.CASCADE)
    course= models.ForeignKey(Course, on_delete=models.CASCADE, null=True, blank=True)
    semester = models.ForeignKey(Semester, on_delete=models.CASCADE)
    max_marks = models.IntegerField()
    def __str__(self):
        return f"{self.name} (Sem {self.semester.semester_number})"
    
class StudentSemester(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    semester = models.ForeignKey(Semester, on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.student} - {self.semester}"
    
class StudentSubjects(models.Model):
    student_semester = models.ForeignKey(StudentSemester, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subjects, on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.student_semester} - {self.subject}"
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['student_semester', 'subject'],
                name='unique_student_subject'
            )
        ]
    
class Marks(models.Model):

    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subjects, on_delete=models.CASCADE)
    marks = models.IntegerField(null=True, blank=True)
    def __str__(self):
        return f"{self.student} - {self.subject}"
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['student', 'subject'],
                name='unique_student_subject_marks'
            )
        ]
    
# 3. SubjectMaster model (subject list)
class SubjectMaster(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name

class StudentSubject(models.Model):
    student = models.ForeignKey(
        Student, related_name="student_subjects", on_delete=models.CASCADE
    )
    subject = models.ForeignKey(SubjectMaster, on_delete=models.CASCADE)
    attendance = models.CharField(max_length=25, blank=True, null=True)
    pdf = models.FileField(upload_to="subject_pdfs/", blank=True, null=True)
    pdf_url = models.URLField(blank=True, null=True)
    drive_file_id = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self):
        return f"{self.student.roll_no} - {self.subject.name}"
    

# models.py

from datetime import timedelta

from django.db import models
from django.utils import timezone


class OTPVerification(models.Model):
    student = models.ForeignKey("Student", on_delete=models.CASCADE)
    otp = models.IntegerField()
    generated_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True)

    def __str__(self):
        return f"OTP for {self.student.roll_no}"

    def is_expired(self):
        return timezone.now() > self.expires_at

    def generate_expiration(self):
        self.expires_at = self.generated_at + timedelta(
            minutes=30
        )  # OTP expires in 5 minutes
        self.save()


class EmailList(models.Model):
    email = models.EmailField(unique=True)  # Store unique email addresses
    created_at = models.DateTimeField(
        auto_now_add=True
    )  # Timestamp of when the email was added

    def __str__(self):
        return self.email

    class Meta:
        verbose_name = "Email List"
        verbose_name_plural = "Email Lists"

# 3. SubjectMaster model (subject list)
class Subsubject(models.Model):
    subject=models.ForeignKey(SubjectMaster, on_delete=models.CASCADE)
    name = models.CharField(max_length=100, unique=True)
    def __str__(self):
        return self.name


class InternalquestionList(models.Model):
    Level = (
        ("Easy", "Easy"),
        ("Moderate", "Moderate"),
        ("Difficult", "Difficult"),
    )
    question = models.CharField(max_length=500, blank=True, null=True)
    level = models.CharField(choices=Level ,max_length=50, null=True, blank=True)
    subject = models.ForeignKey(SubjectMaster, on_delete=models.CASCADE)
    subsubject = models.ForeignKey(Subsubject,on_delete=models.CASCADE,null=True)
    where = models.CharField(max_length=50, blank=True, null=True, db_column='where')
    when = models.CharField(max_length=50, blank=True, null=True, db_column='when')
    created_at = models.DateTimeField(auto_now_add=True)  # Timestamp of when the email was added

    def __str__(self):
        return f"{self.subject.name} - {self.subsubject} - {self.level}"

    class Meta:
        verbose_name = "Internal Questions List"
        verbose_name_plural = "Internal Questions List"


