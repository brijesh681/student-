import csv
import os
import tempfile
import openpyxl
from django.shortcuts import render, get_object_or_404, redirect
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage
from django.core.validators import validate_email
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import get_template, render_to_string
from django.utils.timezone import now
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from django.contrib.auth import views as auth_views
from .forms import *
from .forms import UserRegisterForm
from .models import *
from .models import Batch, OTPVerification, Student, StudentSubject
from .utils import send_otp_email
from django.shortcuts import render
from django.http import HttpResponse
from django.template.loader import render_to_string
import json
from weasyprint import HTML
# Your credentials JSON file path


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVICE_ACCOUNT_FILE = os.path.join(BASE_DIR, "config/credentials.json")
SCOPES = ["https://www.googleapis.com/auth/drive.file"]

@login_required
def profile_view(request):
    user = request.user
    if user:
        try:
            student=Student.objects.get(email=request.user.email)
        except:
            student=None
        
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated successfully.")
            return redirect("profile")
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = ProfileForm(instance=user)

    return render(request, "main/profile.html", {"form": form,"student":student})


def validate_email_backend(email):
    try:
        validate_email(email)  # Email format validation
        return True
    except ValidationError:
        return False


def login_view(request):
    if request.method == "POST":
        # Handle POST request (login logic)
        email = request.POST["email"]
        password = request.POST["password"]
        user = authenticate(request, username=email, password=password)
        if user is not None:
            login(request, user)
            return JsonResponse({"success": True, "redirect_url": "/dashboard/"})
        else:
            return JsonResponse({"success": False, "error": "Invalid credentials"})
    # Handle GET request (render login form)
    return render(request, "main/registration/login.html")


# views.py


class CustomPasswordResetView(auth_views.PasswordResetView):
    template_name = "main/registration/forgot_password.html"
    email_template_name = "main/registration/password_reset_email.html"
    subject_template_name = "main/registration/password_reset_subject.txt"
    success_url = "/password_reset/done/"

    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class CustomPasswordResetDoneView(auth_views.PasswordResetDoneView):
    template_name = "main/registration/password_reset_done.html"


class CustomPasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    template_name = "main/registration/password_reset_confirm.html"
    success_url = "/reset/done/"  # Redirect after successful password reset.


class CustomPasswordResetCompleteView(auth_views.PasswordResetCompleteView):
    template_name = "main/registration/password_reset_complete.html"


# Register
def register_view(request):
    if request.method == "POST":
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data.get("email")
            if validate_email_backend(email):  # assuming you have this function
                if not EmailList.objects.filter(email=email).exists():
                    messages.error(
                        request,
                        "You are not authorized to register. Please contact the admin.",
                    )
                else:
                    form.save()
                    messages.success(request, "Account created successfully!")
                    return redirect("login")
            else:
                messages.error(request, "Invalid email address.")
    else:
        form = UserRegisterForm()

    return render(request, "main/registration/register.html", {"form": form})


# Logout
def logout_view(request):
    logout(request)
    return redirect("login")


# Dashboard
@login_required
def dashboard(request):
    subjects = SubjectMaster.objects.all()
    batches = Batch.objects.all()
    selected_subject = request.GET.get("subject")
    selected_batch = request.GET.get("batch")

    student_subjects = StudentSubject.objects.select_related("student", "subject")

    if selected_subject:
        student_subjects = student_subjects.filter(subject__name=selected_subject)
    if selected_batch:
        student_subjects = student_subjects.filter(student__batch=selected_batch)
    return render(
        request,
        "main/registration/dashboard.html",
        {
            "subjects": subjects,
            "batches": batches,
            "student_subjects": student_subjects,
            "selected_subject": selected_subject,
            "selected_batch": selected_batch,
        },
    )


def student_login(request):
    if request.method == "POST":
        roll_no = request.POST.get("roll_no")
        email = request.POST.get("email")
        student = Student.objects.filter(roll_no=roll_no).first()
        if student:
            # Only update email if it's empty or None
            if not student.email:
                # Send OTP email to the student (implement this later)
                if validate_email_backend(email):
                    # Email is valid
                    # Save student email in DB
                    student.email = email
                    student.save()
                    send_otp_email(
                        student
                    )  # Send OTP when the verification page is opened
                    return render(request, "main/otp_verification.html")
                else:
                    # Email is not valid
                    return render(
                        request, "main/student_login.html", {"error": "Invalid Email"}
                    )
            send_otp_email(student)  # Send OTP when the verification page is opened
            return redirect(
                "otp_verification", roll_no=student.roll_no
            )  # return render(request, 'main/otp_verification.html')
    return render(request, "main/student_login.html")


def validate_roll_no(request):
    roll_no = request.GET.get("roll_no")
    student = Student.objects.filter(roll_no=roll_no).first()
    if student:
        return JsonResponse(
            {"exists": True, "name": student.name, "has_email": bool(student.email)}
        )
    else:
        return JsonResponse({"exists": False})


def otp_verification(request, roll_no):
    student = get_object_or_404(Student, roll_no=roll_no)
    semesters = StudentSemester.objects.filter(
            student=student
        ).select_related(
            "semester"
        ).order_by(
            "semester__semester_number"
        )
    if request.method == "POST":
        entered_otp = request.POST.get("otp")
        otp_obj = (
            OTPVerification.objects.filter(student=student)
            .order_by("-generated_at")
            .first()
        )

        if otp_obj and not otp_obj.is_expired() and str(otp_obj.otp) == entered_otp:
            # OTP is valid
            return render(
                request,
                "main/student_dashboard.html",
                {"student": student,"semesters":semesters},
            )
        else:
            return render(
                request,
                "main/otp_verification.html",
                {"roll_no": roll_no, "error": "Invalid or expired OTP."},
            )

    return render(request, "main/otp_verification.html", {"roll_no": roll_no})

def student_dashboard(request, roll_no):
    student = get_object_or_404(
        Student,
        roll_no=roll_no
    )

    otp_obj = (
        OTPVerification.objects.filter(
            student=student
        )
        .order_by("-generated_at")
        .first()
    )

    if not otp_obj or otp_obj.is_expired():

        return render(
            request,
            "main/student_login.html",
            {
                "roll_no": roll_no,
                "error": "Expired Session."
            },
        )

    semesters = StudentSemester.objects.filter(
        student=student
    ).select_related(
        "semester"
    ).order_by(
        "semester__semester_number"
    )

    context = {
        "student": student,
        "semesters": semesters,
    }

    return render(
        request,
        "main/student_dashboard.html",
        context,
    )

def resend_otp(request, roll_no):
    student = get_object_or_404(Student, roll_no=roll_no)
    send_otp_email(student)
    return render(
        request,
        "main/otp_verification.html",
        {"roll_no": roll_no, "message": "A new OTP has been sent to your email."},
    )


def student_logout(request, roll_no):
    student = Student.objects.filter(roll_no=roll_no).first()
    if student:
        # Delete all OTPs for this student
        OTPVerification.objects.filter(student=student).delete()
    # Redirect to login page (or wherever you want)
    return redirect("student_login")


def home(request):
    # If the user is logged in and verified, render the home page
    return render(request, "main/home.html")

def filter_subjects(request):
    batch = request.GET.get('batch', '')
    subject_name = request.GET.get('subject', '')
    
    # Filter the data based on the received parameters
    student_subjects = StudentSubject.objects.all()
    if batch:
        student_subjects = student_subjects.filter(student__batch__name=batch)
    if subject_name:
        student_subjects = student_subjects.filter(subject__name=subject_name)

    # Render the filtered table to return as HTML
    html = render_to_string('main/subject_list.html', {
        'student_subjects': student_subjects,
        'batches': Batch.objects.all(),
        'subjects': SubjectMaster.objects.all()
    })
    
    return JsonResponse({'html': html})


# def filter_subjects(request):
#     batch = request.GET.get("batch")
#     subject = request.GET.get("subject")

#     student_subjects = StudentSubject.objects.all()

#     if batch:
#         student_subjects = student_subjects.filter(student__batch__name=batch)
#     if subject:
#         student_subjects = student_subjects.filter(subject__name=subject)

#     html = render_to_string(
#         "main/subject_list.html", {"student_subjects": student_subjects}
#     )
#     return JsonResponse({"html": html})

@login_required
def delete_pdf(request, id):
    subject_pdf = get_object_or_404(StudentSubject, id=id)

    if subject_pdf.pdf:
        # Delete file from Google Drive if it exists
        if subject_pdf.drive_file_id:
            try:
                credentials = service_account.Credentials.from_service_account_file(
                    SERVICE_ACCOUNT_FILE, scopes=SCOPES
                )
                service = build("drive", "v3", credentials=credentials)
                service.files().delete(fileId=subject_pdf.drive_file_id).execute()
                messages.success(request, "PDF deleted from Google Drive successfully!")
            except Exception as e:
                messages.warning(request, f"Could not delete PDF from Drive: {e}")

        # Delete file from storage
        subject_pdf.pdf_url = None  # Clear the file field
        subject_pdf.save()

        messages.success(request, "PDF deleted successfully!")
    else:
        messages.warning(request, "No PDF found to delete.")

    return redirect("dashboard")


# def upload_pdf(request, student_subject_id):
#     # Get the StudentSubject object based on the provided ID
#     student_subject = get_object_or_404(StudentSubject, id=student_subject_id)

#     # Handle the form submission for the PDF upload
#     if request.method == 'POST' and request.FILES['pdf']:
#         student_subject.pdf = request.FILES['pdf']  # Save the uploaded file to the pdf field
#         student_subject.save()  # Save the model instance
#         return redirect('dashboard')  # Redirect to the dashboard or another appropriate page

#     # If no file is uploaded, return an error or redirect
#     return HttpResponse('No file uploaded', status=400)


def student_profile(request, roll_no):
    student = get_object_or_404(Student, roll_no=roll_no)
    # You can also get any related information, like the subjects the student is enrolled in
    subjects = StudentSubject.objects.filter(student=student).select_related("subject")
    otp_obj = (
        OTPVerification.objects.filter(student=student)
        .order_by("-generated_at")
        .first()
    )
    if otp_obj and not otp_obj.is_expired():
        # OTP is valid
        subjects = StudentSubject.objects.filter(student=student).select_related(
            "subject"
        )
        return render(
            request,
            "main/student_profile.html",
            {
                "student": student,
                "subjects": subjects,
            },
        )
    else:
        return render(
            request,
            "main/student_login.html",
            {"roll_no": roll_no, "error": "expired Session."},
        )

@login_required
def email_list(request):
    form = EmailForm()
    if request.method == "POST":
        form = EmailForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Email added successfully!")
            return redirect("email_list")  # Use your actual URL name here
        else:
            messages.warning(request, "Enter Valid Email or Email already exist .")
            return redirect("email_list")  # Use your actual URL name here

    emails = EmailList.objects.all()
    return render(request, "main/email_list.html", {"form": form, "emails": emails})

@login_required
def delete_email(request, email_id):
    email = get_object_or_404(EmailList, pk=email_id)
    email.delete()
    messages.success(request, "Email deleted successfully!")
    return redirect("email_list")

@login_required
def add_subject(request):
    if request.method == "POST":
        form = SubjectMasterForm(request.POST)
        if form.is_valid():
            # Save the subject to the database
            form.save()
            messages.success(request, "Subject added successfully.")
            return redirect("subject_list")  # Redirect to the subject list view
        else:
            messages.warning(request, "Enter Valid Subject or Subject already exist .")
            return redirect("subject_list")  # Redirect to the subject list view
    else:
        form = SubjectMasterForm()

    subjects = SubjectMaster.objects.all()
    return render(
        request, "main/subject_list_add.html", {"form": form, "subjects": subjects}
    )

@login_required
def delete_subject(request, id):
    # Get the subject or return 404 if not found
    subject = get_object_or_404(SubjectMaster, id=id)

    # Delete the subject
    subject.delete()

    # Show success message
    messages.success(request, "Subject deleted successfully.")

    # Redirect to the subject list page
    return redirect("subject_list")

@login_required
def batch_list_and_add(request):
    if request.method == "POST":
        form = BatchForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Batch added successfully!")
            return redirect(
                "batch_list_and_add"
            )  # Redirect to itself after form submission
        else:
            messages.warning(request, "Enter Valid Batch or Batch already exist .")
            return redirect(
                "batch_list_and_add"
            )  # Redirect to itself after form submission
    else:
        form = BatchForm()

    batches = Batch.objects.all()
    return render(
        request, "main/batch_list_and_add.html", {"form": form, "batches": batches}
    )

@login_required
def delete_batch(request, batch_id):
    # Fetch the batch object
    batch = get_object_or_404(Batch, id=batch_id)

    # Check if the user is authorized to delete the batch
    if request.user.is_authenticated and request.user.is_staff:
        batch.delete()
        messages.success(request, "Batch deleted successfully.")
    else:
        messages.warning(request, "You are not authorized to perform this action.")

    # Redirect to the batch list page
    return redirect("batch_list_and_add")


@login_required
def student_list_add_view(request):
    form = StudentForm()
    if request.method == "POST":
        form = StudentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Student added successfully!")
            return redirect("student_list_add")
        else:
            messages.error(request, "Failed to add student. Please check the form.")
    batch=Batch.objects.all()
    students = Student.objects.all()
    context = {
        "form": form,
        "batch":batch,
        "students": students,
    }
    return render(request, "main/student_list_add.html", context)


def student_list_ajax(request):
    if request.method == "GET" and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        batch_ids = request.GET.getlist('batch[]')
        
        if batch_ids:
            students = Student.objects.filter(batch__id__in=batch_ids)
        else:
            students = Student.objects.all()
        data = []
        for student in students:
            data.append({
                'roll_no': student.roll_no,
                'name': student.name,
                'email': student.email if student.email else "N/A",
                'batch': student.batch.name if student.batch else "N/A",
            })

        return JsonResponse({'data': data}, status=200)

    return JsonResponse({'error': 'Invalid request'}, status=400)

def student_subjectlist_ajax(request):
    if request.method == "GET" and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        batch_ids = request.GET.getlist('batch[]')
        subject_ids = request.GET.getlist('subject[]')
        studentsubject_list=StudentSubject.objects.select_related("student", "subject")
        if batch_ids:
            studentsubject_list = studentsubject_list.filter(student__batch__in=batch_ids)
        if subject_ids:
            studentsubject_list=studentsubject_list.filter(subject__id__in=subject_ids)
        data = []
        for student in studentsubject_list:
            data.append({
                'id': student.id,
                'sub_id': student.subject.id,
                'subject': student.subject.name,
                'name': student.student.name,
                'attendance': student.attendance,
                'pdf_url': student.pdf_url if student.pdf_url else "",
            })
        return JsonResponse({'data': data}, status=200)

    return JsonResponse({'error': 'Invalid request'}, status=400)
  
@login_required
def delete_student(request, pk):
    student = get_object_or_404(Student, pk=pk)
    student.delete()
    messages.success(request, "Student deleted successfully.")
    return redirect("student_list_add")

@login_required
def edit_student(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == "POST":
        form = StudentForm(request.POST, instance=student)
        if form.is_valid():
            form.save()
            messages.success(request, "Student updated successfully.")
            return redirect("student_list_add")  # or your student list view name
    else:
        form = StudentForm(instance=student)
    return render(request, "main/edit_student.html", {"form": form, "student": student})


def is_valid_email(email):
    try:
        validate_email(email)
        return True
    except ValidationError:
        return False


def send_upload_report(use_for,errors, user_name, to_email, path):
    from_email = settings.EMAIL_HOST_USER
    if errors:
        message = get_template("main/error_email.html").render(
            {
                "errors": errors,
                "type": f'{use_for} Upload',
                "name": user_name,
            }
        )
        subject = f"{use_for} Upload - Errors Found"
    else:
        message = f"All {use_for} uploaded successfully."
        subject = f"{use_for} Upload - Success"

    mail = EmailMessage(
        subject=subject,
        body=message,
        from_email=from_email,
        to=[to_email],
    )
    mail.content_subtype = "html"
    if errors:
        mail.attach_file(path)
    mail.send()


from .models import Batch, Student, StudentSubject, SubjectMaster

@login_required
def upload_students(request):
    if request.method == "POST" and request.FILES.get("excel_file"):
        excel_file = request.FILES["excel_file"]
        wb = openpyxl.load_workbook(excel_file)
        sheet = wb.active

        errors = []
        success_count = 0
        timestamp = str(int(now().timestamp()))
        error_csv_path = os.path.join(
            settings.MEDIA_ROOT, f"uploads/student_errors_{timestamp}.csv"
        )

        for i, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            roll_no, name, email, batch_name = row[:4]

            if not all([roll_no, name, batch_name]):
                errors.append(
                    {"row": i, "remark": "Fail", "reason": "Missing required fields"}
                )
                continue

            batch = Batch.objects.filter(name=batch_name.strip()).first()
            if not batch:
                errors.append(
                    {
                        "row": i,
                        "remark": "Fail",
                        "reason": f'Batch "{batch_name}" does not exist',
                    }
                )
                continue
            if email:
                if not is_valid_email(email):
                    errors.append(
                        {
                            "row": i,
                            "remark": "Fail",
                            "reason": f"Invalid email: {email}",
                        }
                    )
                    continue
                if Student.objects.filter(email=email).exists():
                    errors.append(
                        {
                            "row": i,
                            "remark": "Fail",
                            "reason": f"Duplicate email: {email}",
                        }
                    )
                    continue

            if Student.objects.filter(roll_no=roll_no).exists():
                errors.append(
                    {
                        "row": i,
                        "remark": "Fail",
                        "reason": f"Duplicate roll number: {roll_no}",
                    }
                )
                continue

            # Create Student
            student = Student.objects.create(
                roll_no=roll_no, name=name, email=email, batch=batch
            )
            success_count += 1

        # Write errors to CSV
        if errors:
            os.makedirs(os.path.dirname(error_csv_path), exist_ok=True)
            with open(error_csv_path, "w", newline="") as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=["row", "remark", "reason"])
                writer.writeheader()
                writer.writerows(errors)

        if success_count:
            messages.success(
                request, f"{success_count} students uploaded successfully."
            )
        if errors:
            messages.error(
                request, f"{len(errors)} rows failed. Email sent with error report."
            )
        use_for = "Student"
        send_upload_report(use_for,
            errors, request.user.username, request.user.email, error_csv_path
        )

    else:
        messages.error(request, "No file uploaded.")

    return redirect("student_list_add")  # Replace with actual redirect

@login_required
def student_subject_list(request):
    subjects = StudentSubject.objects.all()
    subjects_master = SubjectMaster.objects.all()
    batch = Batch.objects.all()
    form = StudentSubjectForm()

    if request.method == "POST":
        form = StudentSubjectForm(request.POST, request.FILES)
        if form.is_valid():
            student = form.cleaned_data["student"]
            subject = form.cleaned_data["subject"]
            uploaded_file = request.FILES.get("pdf")  # Expecting file input named 'pdf'

            # Check if assignment already exists
            if StudentSubject.objects.filter(student=student, subject=subject).exists():
                messages.warning(
                    request, "This subject is already assigned to the student."
                )
                return redirect("student_subject_list")

            # Create entry but don't save yet
            student_subject = form.save(commit=False)

            # Upload file to Google Drive if provided
            if uploaded_file:
                with tempfile.NamedTemporaryFile(
                    delete=False, suffix=".pdf"
                ) as temp_file:
                    for chunk in uploaded_file.chunks():
                        temp_file.write(chunk)
                    temp_file_path = temp_file.name

                try:
                    # Google Drive authentication
                    credentials = service_account.Credentials.from_service_account_file(
                        SERVICE_ACCOUNT_FILE, scopes=SCOPES
                    )
                    service = build("drive", "v3", credentials=credentials)

                    # Upload
                    file_metadata = {"name": uploaded_file.name}
                    media = MediaFileUpload(temp_file_path, mimetype="application/pdf")
                    file = (
                        service.files()
                        .create(body=file_metadata, media_body=media, fields="id")
                        .execute()
                    )

                    file_id = file.get("id")

                    # Make public
                    service.permissions().create(
                        fileId=file_id,
                        body={"type": "anyone", "role": "reader"},
                    ).execute()

                    shared_link = f"https://drive.google.com/file/d/{file_id}/view"
                    student_subject.pdf_url = shared_link
                    student_subject.drive_file_id = file_id

                finally:
                    os.remove(temp_file_path)

            student_subject.save()
            messages.success(
                request,
                (
                    "Student Subject added successfully with PDF."
                    if uploaded_file
                    else "Student Subject added."
                ),
            )
            return redirect("student_subject_list")

        else:
            messages.error(request, "There was an error submitting the form.")

    context = {
        "form": form,
        "batch": batch,
        "subjects": subjects,
        "subjects_master":subjects_master,
    }
    return render(request, "main/student_subject_list.html", context)


def student_autocomplete(request):
    q = request.GET.get("q", "")
    students = Student.objects.filter(name__icontains=q).values("id", "name")[:50]
    return JsonResponse(
        {"results": [{"id": s["id"], "text": s["name"]} for s in students]}
    )


def subject_autocomplete(request):
    q = request.GET.get("q", "")
    subjects = SubjectMaster.objects.filter(name__icontains=q).values("id", "name")[:50]
    return JsonResponse(
        {"results": [{"id": s["id"], "text": s["name"]} for s in subjects]}
    )

@login_required
def delete_student_subject(request, pk):
    student_subject = get_object_or_404(StudentSubject, pk=pk)

    if request.method == "GET":
        # Delete file from Google Drive if it exists
        if student_subject.drive_file_id:
            try:
                credentials = service_account.Credentials.from_service_account_file(
                    SERVICE_ACCOUNT_FILE, scopes=SCOPES
                )
                service = build("drive", "v3", credentials=credentials)
                service.files().delete(fileId=student_subject.drive_file_id).execute()
            except Exception as e:
                messages.warning(request, f"Could not delete file from Drive: {e}")

        student_subject.delete()
        messages.success(request, "Student subject and PDF deleted successfully!")
        return redirect("student_subject_list")

    messages.error(request, "Invalid request method.")
    return redirect("student_subject_list")

@login_required
def upload_pdf(request, student_subject_id):
    student_subject = get_object_or_404(StudentSubject, id=student_subject_id)

    if request.method == "POST" and request.FILES.get("pdf"):
        # Save file temporarily
        uploaded_file = request.FILES["pdf"]
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_file:
            for chunk in uploaded_file.chunks():
                temp_file.write(chunk)
            temp_file_path = temp_file.name

        # Authenticate with Google Drive
        credentials = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE, scopes=SCOPES
        )
        service = build("drive", "v3", credentials=credentials)

        # Upload to Google Drive
        file_metadata = {"name": uploaded_file.name}
        media = MediaFileUpload(temp_file_path, mimetype="application/pdf")
        file = (
            service.files()
            .create(body=file_metadata, media_body=media, fields="id")
            .execute()
        )

        file_id = file.get("id")

        # Make file publicly viewable
        service.permissions().create(
            fileId=file_id,
            body={"type": "anyone", "role": "reader"},
        ).execute()

        shared_link = f"https://drive.google.com/file/d/{file_id}/view"
        student_subject.drive_file_id = file_id
        # Save link to the model
        student_subject.pdf_url = shared_link
        student_subject.save()

        # Delete the temp file
        os.remove(temp_file_path)

        return redirect("dashboard")

    return HttpResponse("No file uploaded", status=400)

@login_required
def upload_subjects(request):
    if request.method == "POST" and request.FILES.get("excel_file"):
        excel_file = request.FILES["excel_file"]
        wb = openpyxl.load_workbook(excel_file)
        sheet = wb.active

        errors = []
        success_count = 0
        timestamp = str(int(now().timestamp()))
        error_csv_path = os.path.join(
            settings.MEDIA_ROOT, f"uploads/subject_errors_{timestamp}.csv"
        )

        for i, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            subject_name = row[0]  # Assuming the subject name is in the first column

            # Validate if subject name exists
            if not subject_name:
                errors.append(
                    {"row": i, "remark": "Fail", "reason": "Subject name is missing"}
                )
                continue

            # Check if subject already exists
            if SubjectMaster.objects.filter(name=subject_name.strip()).exists():
                errors.append(
                    {
                        "row": i,
                        "remark": "Fail",
                        "reason": f'Subject "{subject_name}" already exists',
                    }
                )
                continue

            # Create new SubjectMaster entry
            SubjectMaster.objects.create(name=subject_name.strip())
            success_count += 1

        # Write errors to CSV
        if errors:
            os.makedirs(os.path.dirname(error_csv_path), exist_ok=True)
            with open(error_csv_path, "w", newline="") as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=["row", "remark", "reason"])
                writer.writeheader()
                writer.writerows(errors)

        # Show success and error messages
        if success_count:
            messages.success(
                request, f"{success_count} subjects uploaded successfully."
            )
        if errors:
            messages.error(
                request, f"{len(errors)} rows failed. Email sent with error report."
            )
        use_for="Subject"
        send_upload_report(use_for,
            errors, request.user.username, request.user.email, error_csv_path
        )

    else:
        messages.error(request, "No file uploaded.")

    return redirect("subject_list")

@login_required
def upload_emails(request):
    if request.method == "POST" and request.FILES.get("excel_file"):
        excel_file = request.FILES["excel_file"]
        timestamp = str(int(now().timestamp()))
        error_csv_path = os.path.join(
            settings.MEDIA_ROOT, f"uploads/email_errors_{timestamp}.csv"
        )
        errors = []
        success_count = 0

        try:
            # Open the Excel file using openpyxl
            wb = openpyxl.load_workbook(excel_file)
            sheet = wb.active

            # Find the column index for 'Email Address'
            header = [cell.value for cell in sheet[1]]  # Get the first row (header)
            if "Email Address" not in header:
                messages.error(
                    request, 'The Excel file must contain an "Email Address" column.'
                )
                return redirect("email_list")

            email_column_index = header.index(
                "Email Address"
            )  # Find the index of the 'Email Address' column

            # Process the rows in the Excel sheet
            for i, row in enumerate(
                sheet.iter_rows(min_row=2, values_only=True), start=2
            ):  # start=2 to match Excel row numbers
                email = str(
                    row[email_column_index]
                ).strip()  # Get the email from the correct column and remove spaces

                if not email:
                    errors.append(
                        {"row": i, "remark": "Fail", "reason": "Email is empty"}
                    )
                    continue

                # Check if the email already exists
                if EmailList.objects.filter(email=email).exists():
                    errors.append(
                        {
                            "row": i,
                            "remark": "Fail",
                            "reason": f'Email "{email}" already exists',
                        }
                    )
                    continue

                # Create new EmailList entry
                EmailList.objects.create(email=email)
                success_count += 1

            # Write errors to CSV if any
            if errors:
                os.makedirs(os.path.dirname(error_csv_path), exist_ok=True)
                with open(error_csv_path, "w", newline="") as csvfile:
                    writer = csv.DictWriter(
                        csvfile, fieldnames=["row", "remark", "reason"]
                    )
                    writer.writeheader()
                    writer.writerows(errors)

            # Display success and error messages
            if success_count:
                messages.success(
                    request, f"{success_count} emails uploaded successfully."
                )
            if errors:
                messages.error(
                    request, f"{len(errors)} rows failed. Email sent with error report."
                )
            use_for="Email List"
            # Send the error report to the user
            send_upload_report(use_for,
                errors, request.user.username, request.user.email, error_csv_path
            )

        except Exception as e:
            messages.error(request, f"Error uploading file: {e}")
            return redirect("email_list")

    return redirect("email_list")

@login_required
def upload_batches(request):
    if request.method == "POST" and request.FILES.get("excel_file"):
        excel_file = request.FILES["excel_file"]
        timestamp = str(int(now().timestamp()))
        error_csv_path = os.path.join(
            settings.MEDIA_ROOT, f"uploads/batch_errors_{timestamp}.csv"
        )
        errors = []
        success_count = 0

        try:
            # Open the Excel file using openpyxl
            wb = openpyxl.load_workbook(excel_file)
            sheet = wb.active

            # Find the column index for 'Batch Name'
            header = [cell.value for cell in sheet[1]]  # Get the first row (header)
            if "Batch Name" not in header:
                messages.error(
                    request, 'The Excel file must contain a "Batch Name" column.'
                )
                return redirect("batch_list_and_add")

            batch_column_index = header.index(
                "Batch Name"
            )  # Find the index of the 'Batch Name' column

            # Process the rows in the Excel sheet
            for i, row in enumerate(
                sheet.iter_rows(min_row=2, values_only=True), start=2
            ):  # start=2 to match Excel row numbers
                batch_name = str(
                    row[batch_column_index]
                ).strip()  # Get the batch name from the correct column and remove spaces

                if not batch_name:
                    errors.append(
                        {"row": i, "remark": "Fail", "reason": "Batch name is empty"}
                    )
                    continue

                # Check if the batch name already exists
                if Batch.objects.filter(name=batch_name).exists():
                    errors.append(
                        {
                            "row": i,
                            "remark": "Fail",
                            "reason": f'Batch "{batch_name}" already exists',
                        }
                    )
                    continue

                # Create new Batch entry
                Batch.objects.create(name=batch_name)
                success_count += 1

            # Write errors to CSV if any
            if errors:
                os.makedirs(os.path.dirname(error_csv_path), exist_ok=True)
                with open(error_csv_path, "w", newline="") as csvfile:
                    writer = csv.DictWriter(
                        csvfile, fieldnames=["row", "remark", "reason"]
                    )
                    writer.writeheader()
                    writer.writerows(errors)

            # Display success and error messages
            if success_count:
                messages.success(
                    request, f"{success_count} batches uploaded successfully."
                )
            if errors:
                messages.error(
                    request, f"{len(errors)} rows failed. Error report generated."
                )
            use_for= "Batch"
            # Send the error report to the user if any
            send_upload_report(use_for,
                errors, request.user.username, request.user.email, error_csv_path
            )

        except Exception as e:
            messages.error(request, f"Error uploading file: {e}")
            return redirect("batch_list_and_add")

    return redirect("batch_list_and_add")

@login_required
def upload_student_subjects(request):
    if request.method == "POST" and request.FILES.get("excel_file"):
        excel_file = request.FILES["excel_file"]
        timestamp = str(int(now().timestamp()))
        error_csv_path = os.path.join(
            settings.MEDIA_ROOT, f"uploads/student_subject_errors_{timestamp}.csv"
        )
        errors = []
        success_count = 0

        try:
            wb = openpyxl.load_workbook(excel_file)
            sheet = wb.active
            header = [cell.value for cell in sheet[1]]
            
            try:
                roll_no_index = header.index("Roll No")
                subject_index = header.index("Subject")
                attendance_index = header.index("Attendance")
            except ValueError as ve:
                messages.error(request, f"Missing expected header: {ve}")
                return redirect("student_subject_list")

            for i, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
                roll_no = str(row[roll_no_index]).strip() if row[roll_no_index] else ""
                subject_name = str(row[subject_index]).strip() if row[subject_index] else ""
                attendance = str(row[attendance_index]).strip() if row[attendance_index] else ""

                if not roll_no or not subject_name:
                    errors.append({
                        "row": i,
                        "remark": "Fail",
                        "reason": "Missing Roll No or Subject",
                    })
                    continue

                try:
                    student = Student.objects.get(roll_no=roll_no)
                except Student.DoesNotExist:
                    errors.append({
                        "row": i,
                        "remark": "Fail",
                        "reason": f'Student with roll no "{roll_no}" not found',
                    })
                    continue

                try:
                    subject = SubjectMaster.objects.get(name=subject_name)
                except SubjectMaster.DoesNotExist:
                    errors.append({
                        "row": i,
                        "remark": "Fail",
                        "reason": f'Subject "{subject_name}" not found',
                    })
                    continue

                if StudentSubject.objects.filter(student=student, subject=subject).exists():
                    errors.append({
                        "row": i,
                        "remark": "Fail",
                        "reason": "Duplicate student-subject entry",
                    })
                    continue

                # Create StudentSubject entry with attendance
                StudentSubject.objects.create(
                    student=student,
                    subject=subject,
                    attendance=attendance
                )
                success_count += 1

            # Write errors to CSV
            if errors:
                os.makedirs(os.path.dirname(error_csv_path), exist_ok=True)
                with open(error_csv_path, "w", newline="") as csvfile:
                    writer = csv.DictWriter(
                        csvfile, fieldnames=["row", "remark", "reason"]
                    )
                    writer.writeheader()
                    writer.writerows(errors)

            if success_count:
                messages.success(
                    request,
                    f"{success_count} student-subject records uploaded successfully.",
                )
            if errors:
                messages.error(
                    request, f"{len(errors)} rows failed. Error report generated."
                )

            use_for = "Student Subject"
            send_upload_report(
                use_for, errors, request.user.username, request.user.email, error_csv_path
            )

        except Exception as e:
            messages.error(request, f"Error processing file: {e}")
            return redirect("student_subject_list")

    return redirect("student_subject_list")


def update_student_subject(request, pk):
    if request.method == "POST":
        try:
            subject_id = request.POST.get("subject")
            attendance = request.POST.get("attendance")
            student_subject = StudentSubject.objects.get(pk=pk)

            if subject_id:
                subject = SubjectMaster.objects.get(pk=subject_id)
                student_subject.subject = subject

            student_subject.attendance = attendance
            student_subject.save()
            return JsonResponse({"success": True})
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)}, status=400)
        

from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST
from djqscsv import render_to_csv_response

@require_POST
def download_students(request):
    batch_filter = [i for i in request.POST.get('batch_filter', '').split(',') if i]
    if batch_filter:
        student_list = Student.objects.filter(batch__in=batch_filter)
    else:
        student_list = Student.objects.all()

    field_header_map = {
        'roll_no': _('Roll No.'),
        'name': _('Name'),
        'email': _('Email'),
        'batch__name': _('Batch'),
    }

    selected_columns = request.POST.get('selected_cloumn', '').strip()
    if selected_columns:
        field_names = [f.strip() for f in selected_columns.split(',') if f.strip() in field_header_map]
    else:
        # Default to all columns
        field_names = list(field_header_map.keys())

    # Filter header map based on selected fields
    filtered_field_header_map = {key: field_header_map[key] for key in field_names}

    queryset = student_list.values(*field_names).order_by('id')

    return render_to_csv_response(
        queryset,
        append_datestamp=True,
        filename='Student_List',
        field_header_map=filtered_field_header_map
    )
 
@require_POST
def download_students_subject(request):
    batch_ids = [i for i in request.POST.get('batch_filter', '').split(',') if i]
    subject_ids= [i for i in request.POST.get('subject_filter', '').split(',') if i]
    studentsubject_list=StudentSubject.objects.select_related("student", "subject")
    if batch_ids:
        studentsubject_list = studentsubject_list.filter(student__batch__in=batch_ids)
    if subject_ids:
        studentsubject_list=studentsubject_list.filter(subject__id__in=subject_ids)
    field_header_map = {
        'student__roll_no': _('Roll No.'),
        'student__name': _('Name'),
        'subject__name': _('Subject'),
        'attendance': _('Attendance'),
    }

    selected_columns = request.POST.get('selected_cloumn', '').strip()
    if selected_columns:
        field_names = [f.strip() for f in selected_columns.split(',') if f.strip() in field_header_map]
    else:
        # Default to all columns
        field_names = list(field_header_map.keys())

    # Filter header map based on selected fields
    filtered_field_header_map = {key: field_header_map[key] for key in field_names}

    queryset = studentsubject_list.values(*field_names).order_by('id')

    return render_to_csv_response(
        queryset,
        append_datestamp=True,
        filename='Student_subject_List',
        field_header_map=filtered_field_header_map
    )
from django.core.paginator import Paginator
from django.db.models import Q
def add_and_list_questions(request):
    subjects = SubjectMaster.objects.all()
    subsubjects = Subsubject.objects.none()
    # Get distinct levels and wheres
    levels = InternalquestionList.objects.values_list('level', flat=True).distinct()
    wheres = InternalquestionList.objects.values_list('where', flat=True).distinct()
    
    if request.method == 'POST':
        try:
            form = InternalquestionForm(request.POST)
            if form.is_valid():
                question = form.save(commit=False)
                subject_id = request.POST.get('subject')
                subsubject_id = request.POST.get('subsubject')
                if subject_id:
                    question.subject_id = subject_id
                if subsubject_id:
                    question.subsubject_id = subsubject_id
                question.save()
                messages.success(request, "Question added successfully.")
                return redirect('add_and_list_questions')
            else:
                messages.error(request, f"Form validation failed: {form.errors}")
        except Exception as e:
            messages.error(request, f"Error adding question: {str(e)}")
    else:
        form = InternalquestionForm()

    # Handle AJAX for subsubjects
    if request.headers.get("x-requested-with") == "XMLHttpRequest" and request.method == 'GET' and 'subject_id' in request.GET:
        try:
            subject_id = request.GET.get('subject_id')
            if subject_id:
                subsubjects = Subsubject.objects.filter(subject_id=subject_id)
                return JsonResponse({'subsubjects': list(subsubjects.values('id', 'name'))})
            else:
                return JsonResponse({'subsubjects': [], 'error': 'Missing subject ID'}, status=400)
        except Exception as e:
            return JsonResponse({'subsubjects': [], 'error': f"Failed to fetch subsubjects: {str(e)}"}, status=500)

    # Handle DataTables server-side processing
    if request.headers.get("x-requested-with") == "XMLHttpRequest" and 'draw' in request.GET:
        try:
            draw = int(request.GET.get('draw'))
            start = int(request.GET.get('start'))
            length = int(request.GET.get('length'))
            search_value = request.GET.get('search[value]')
            filter_subject = request.GET.get('filter_subject')
            filter_subsubject = request.GET.getlist('filter_subsubject[]')
            filter_level = request.GET.getlist('filter_level[]')
            filter_where = request.GET.getlist('filter_where[]')

            # Base queryset
            queryset = InternalquestionList.objects.select_related('subject', 'subsubject')

            # Apply filters
            if filter_subject:
                queryset = queryset.filter(subject_id=filter_subject)
            if filter_subsubject and '' not in filter_subsubject:
                queryset = queryset.filter(subsubject__id__in=filter_subsubject)
            if filter_level and '' not in filter_level:
                queryset = queryset.filter(level__in=filter_level)
            if filter_where and '' not in filter_where:
                queryset = queryset.filter(where__in=filter_where)

            # Search filtering
            if search_value:
                queryset = queryset.filter(
                    Q(question__icontains=search_value) |
                    Q(subject__name__icontains=search_value) |
                    Q(subsubject__name__icontains=search_value) |
                    Q(level__icontains=search_value) |
                    Q(where__icontains=search_value) |
                    Q(when__icontains=search_value)
                )

            # Ordering
            order_column = request.GET.get('order[0][column]')
            order_dir = request.GET.get('order[0][dir]')
            order_field = {
                '1': 'question',
                '2': 'subject__name',
                '3': 'subsubject__name',
                '4': 'level',
                '5': 'where',
                '6': 'when',
            }.get(order_column, 'id')
            if order_dir == 'desc':
                order_field = f'-{order_field}'
            queryset = queryset.order_by(order_field)

            # Pagination
            total_records = queryset.count()
            filtered_records = total_records
            queryset = queryset[start:start + length]

            # Prepare data
            data = [{
                's_no': index + start + 1,
                'id': q.id,
                'question': q.question,
                'subject': q.subject.name if q.subject else 'N/A',
                'subsubject': q.subsubject.name if q.subsubject else 'N/A',
                'level': q.level,
                'where': q.where,
                'when': q.when,
                'actions': (
                    f'<a href="/update_question/{q.id}/" class="btn btn-primary btn-sm"><i class="fa fa-edit"></i></a> '
                    f'<a href="/delete_question/{q.id}/" class="btn btn-danger btn-sm" '
                    f'onclick="return confirm(\'Are you sure you want to delete this question?\');">'
                    f'<i class="fa fa-trash"></i></a>'
                )
            } for index, q in enumerate(queryset)]

            return JsonResponse({
                'draw': draw,
                'recordsTotal': total_records,
                'recordsFiltered': filtered_records,
                'data': data,
            })
        except Exception as e:
            return JsonResponse({'error': f"Failed to load questions: {str(e)}"}, status=500)

    return render(request, 'main/internal_questions.html', {
        'form': form,
        'subjects': subjects,
        'subsubjects': subsubjects,
        'levels': levels,
        'wheres': wheres,
    })
from datetime import datetime
def upload_internal_questions(request):
    if request.method == 'POST' and request.FILES.get('excel_file'):
        excel_file = request.FILES['excel_file']
        timestamp = str(int(datetime.now().timestamp()))
        error_csv_path = os.path.join(
            settings.MEDIA_ROOT, f"uploads/question_errors_{timestamp}.csv"
        )
        errors = []
        success_count = 0

        try:
            wb = openpyxl.load_workbook(excel_file)
            sheet = wb.active

            # Get header row
            header = [cell.value for cell in sheet[1]]
            required_columns = ["Question", "Level", "Subject", "Sub-subject", "Where", "When"]

            # Validate headers
            for col in required_columns:
                if col not in header:
                    messages.error(request, f"The Excel file must contain a '{col}' column.")
                    return redirect("add_and_list_questions")

            # Get column indexes to handle dynamic column order
            column_indexes = {col: header.index(col) for col in required_columns}

            # Valid values for Level and Where
            valid_levels = ["Easy", "Moderate", "Difficult"]
            valid_where = ["NET", "GATE", "UNIVERSITY EXAM", "STATE ENTRANCE", "GOVT EXAM"]

            for i, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
                try:
                    # Extract and clean row data
                    question = str(row[column_indexes["Question"]]).strip() if row[column_indexes["Question"]] else ""
                    level = str(row[column_indexes["Level"]]).strip() if row[column_indexes["Level"]] else ""
                    subject_name = str(row[column_indexes["Subject"]]).strip() if row[column_indexes["Subject"]] else ""
                    subsubject_name = str(row[column_indexes["Sub-subject"]]).strip() if row[column_indexes["Sub-subject"]] else ""
                    where = str(row[column_indexes["Where"]]).strip() if row[column_indexes["Where"]] else ""
                    when = str(row[column_indexes["When"]]).strip() if row[column_indexes["When"]] else ""

                    # Validate required fields
                    missing_fields = []
                    if not question:
                        missing_fields.append("Question")
                    if not level or level not in valid_levels:
                        missing_fields.append(f"Level (must be one of {', '.join(valid_levels)})")
                    if not subject_name:
                        missing_fields.append("Subject")
                    if not subsubject_name:
                        missing_fields.append("Sub-subject")
                    if not where or where not in valid_where:
                        missing_fields.append(f"Where (must be one of {', '.join(valid_where)})")
                    if not when or not when.isdigit() or not (2000 <= int(when) <= 2025):
                        missing_fields.append("When (must be a year between 2000 and 2025)")

                    if missing_fields:
                        errors.append({
                            "row": i,
                            "remark": "Fail",
                            "reason": f"Missing or invalid fields: {', '.join(missing_fields)}"
                        })
                        continue

                    # Create or get subject and subsubject
                    subject, _ = SubjectMaster.objects.get_or_create(
                        name__iexact=subject_name.strip(),
                        defaults={'name': subject_name}
                    )
                    subsubject, _ = Subsubject.objects.get_or_create(
                        name__iexact=subsubject_name.strip(),
                        subject=subject,
                        defaults={'name': subsubject_name, 'subject': subject}
                    )

                    # Create the question
                    InternalquestionList.objects.create(
                        question=question,
                        level=level,
                        subject=subject,
                        subsubject=subsubject,
                        where=where,
                        when=when
                    )
                    success_count += 1

                except Exception as db_error:
                    errors.append({
                        "row": i,
                        "remark": "Fail",
                        "reason": f"Database error: {db_error}"
                    })

            # Write error CSV
            if errors:
                os.makedirs(os.path.dirname(error_csv_path), exist_ok=True)
                with open(error_csv_path, "w", newline="", encoding="utf-8-sig") as csvfile:
                    writer = csv.DictWriter(csvfile, fieldnames=["row", "remark", "reason"])
                    writer.writeheader()
                    writer.writerows(errors)

            # Send report (assuming send_upload_report accepts these parameters)
            use_for="Internal Question List"
            send_upload_report(use_for,errors, request.user.username, request.user.email, error_csv_path)

            # Display messages
            if success_count:
                messages.success(request, f"{success_count} questions uploaded successfully.")
            if errors:
                messages.error(request, f"{len(errors)} rows failed. Error report saved at {error_csv_path}.")

        except Exception as e:
            messages.error(request, f"Error processing file: {e}")
            return redirect("add_and_list_questions")

    return redirect("add_and_list_questions")


def delete_question(request, pk):
    question = get_object_or_404(InternalquestionList, pk=pk)
    question.delete()
    messages.success(request, "Question deleted successfully.")
    return redirect('add_and_list_questions')


def update_question(request, question_id):
    question = get_object_or_404(InternalquestionList, id=question_id)
    if request.method == 'POST':
        form = InternalQuestionForm(request.POST, instance=question)
        if form.is_valid():
            form.save()
            messages.success(request, 'Question updated successfully.')
            return redirect('add_and_list_questions')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = InternalQuestionForm(instance=question)

    context = {
        'form': form,
        'subjects': SubjectMaster.objects.all(),
        'subsubjects': Subsubject.objects.filter(subject_id=question.subject.id),
        'question': question_id,
        'edit_mode': True
    }
    return render(request, 'main/edit_question.html', context)

def get_subsubjects_ajax(request):
    subject_id = request.GET.get('subject_id')
    subsubjects = Subsubject.objects.filter(subject_id=subject_id).values('id', 'name')
    return JsonResponse({'subsubjects': list(subsubjects)})





# pdf_splitter/views.py
import json
from django.shortcuts import render, HttpResponse
from django.contrib.auth.decorators import login_required
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
import io
from .models import InternalquestionList, SubjectMaster

@login_required
def preview_questions(request):
    if request.method == 'POST':
        selected_subject = request.POST.get('selected_subject')
        selected_questions = json.loads(request.POST.get('selected_questions', '[]'))

        # Fetch subjects for dropdown
        subjects = SubjectMaster.objects.all()
        
        # Fetch selected questions
        questions = InternalquestionList.objects.filter(pk__in=selected_questions).order_by('id')

        # Get subject name if selected
        subject_name = None
        if selected_subject:
            try:
                subject = SubjectMaster.objects.get(id=selected_subject)
                subject_name = subject.name
            except SubjectMaster.DoesNotExist:
                subject_name = None
        
        context = {
            'selected_subject': selected_subject,
            'my_list': selected_questions,
            'subjects': subjects,
            'questions': questions,
            'subject_name': subject_name.title() if subject_name else None,
        }
        return render(request, 'main/preview.html', context)

    return HttpResponse("Invalid request", status=400)

def generate_pdf(request):
    if request.method != 'POST':
        messages.error(request, "Method not allowed")
        return redirect('preview')  # Redirect to form page

    try:
        selected_questions = request.POST.get('selected_questions', '[]')
        
        # Parse selected_questions as a list of text strings
        try:
            selected_questions_texts = json.loads(selected_questions)
            
            if not isinstance(selected_questions_texts, list):
                selected_questions_texts = []
        except json.JSONDecodeError:
            messages.error(request, "Invalid question data")
            # Store form data in session to repopulate
            request.session['form_data'] = request.POST.dict()
            return redirect('preview')

        # Create mock Question objects with question text
        questions = [
            type('Question', (), {'question': text})()
            for text in selected_questions_texts
        ]

        # Get other form data
        subject_id = request.POST.get('subject')
        max_marks = request.POST.get('max_marks', '10')
        time = request.POST.get('time', '1 hr')
        class_name = request.POST.get('class_name', 'B.Tech 4th Sem')
        exam_date = request.POST.get('exam_date')#,f"datetime.now().strftime('%Y-%m-%d')")
        formatted_exam_date = datetime.strptime(exam_date, '%Y-%m-%d').strftime('%d-%m-%Y')
        exam_type = request.POST.get('exam_type', '1st Internal Exam')
        exam_note = request.POST.get('exam_note', 'Attempt any four questions')
        num_parts = int(request.POST.get('num_parts', 1))
        # Get subject name
        subject_name = SubjectMaster.objects.get(id=subject_id).name if subject_id else 'Selected Questions'
        # Build context for template
        context = {
            'questions': questions,
            'subject_name': subject_name,
            'class_name': class_name,
            'exam_date': formatted_exam_date,
            'exam_type': exam_type,
            'exam_note': exam_note,
            'max_marks': int(max_marks) if max_marks.isdigit() else 10,
            'time': time,
            'num_parts': num_parts,
            'num_parts_range': range(num_parts),
        }    
                
        # Render the PDF-specific template
        html_string = render_to_string('main/pdf_a4_preview.html', context, request=request)
        
        # Use the request's base URL for WeasyPrint
        base_url = request.build_absolute_uri('/')
        html = HTML(string=html_string, base_url=base_url)
        pdf_file = html.write_pdf()

        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="exam_questions.pdf"'
        response.write(pdf_file)
        return response
    except Exception as e:
        messages.error(request, f"Error generating PDF: {str(e)}")
        request.session['form_data'] = request.POST.dict()
        return redirect('preview')




from django.shortcuts import render, redirect, get_object_or_404
from .models import *
from .forms import *
from django.http import JsonResponse

def json_success(message="Success"):
    return JsonResponse({'status': 'success', 'message': message})

def school_list(request):
    schools = Schoolname.objects.all()

    if request.method == "POST":
        form = SchoolForm(request.POST)

        if form.is_valid():
            name = form.cleaned_data['name']

            # 🔥 duplicate check (case insensitive)
            exists = Schoolname.objects.filter(name__iexact=name).exists()

            if exists:
                messages.warning(request, "This school already exists!")
                return redirect("school_list")

            else:
                form.save()
                messages.success(request, "School added successfully!")

            return redirect("school_list")

        else:
            messages.error(request, "Failed to add school. Please check the form.")
        return redirect("school_list")

    else:
        form = SchoolForm()

    return render(request, 'main/school_list.html', {
        'form': form,
        'schools': schools
    })

def update_school(request, id):
    school = Schoolname.objects.get(id=id)

    if request.method == "POST":
        form = SchoolForm(request.POST, instance=school)

        if form.is_valid():
            name = form.cleaned_data['name']

            # 🔥 duplicate check (exclude current)
            exists = Schoolname.objects.filter(
                name__iexact=name
            ).exclude(id=school.id).exists()

            if exists:
                messages.warning(request, "This school already exists!")
                return redirect("school_list")

            else:
                form.save()
                messages.success(request, "School updated successfully.")
                return redirect('school_list')

        else:
            messages.warning(request, "Update failed.")
            return redirect("school_list")

    else:
        form = SchoolForm(instance=school)

    return render(request, 'main/update_school.html', {
        'form': form
    })


def delete_school(request, id):
    Schoolname.objects.get(id=id).delete()
    messages.success(request, "School deleted successfully.")
    return redirect("school_list")



def load_departments(request):
    school_id = request.GET.get('school_id')
    departments = Department.objects.filter(school_id=school_id).values('id', 'name')
    return JsonResponse(list(departments), safe=False)


def department_list(request):
    departments = Department.objects.select_related('school')

    if request.method == "POST":
        form = DepartmentForm(request.POST)

        if form.is_valid():
            name = form.cleaned_data['name']
            school = form.cleaned_data['school']

            # 🔥 duplicate check (same school + same name)
            exists = Department.objects.filter(
                name__iexact=name,
                school=school
            ).exists()

            if exists:
                messages.warning(request, "This department already exists in selected school!")
                return redirect("department_list")

            else:
                form.save()
                messages.success(request, "Department added successfully!")

            return redirect("department_list")

        else:
            messages.warning(request, "Failed to add department.")
            return redirect("department_list")

    else:
        form = DepartmentForm()

    return render(request, 'main/department_list.html', {
        'form': form,
        'departments': departments
    })

def update_department(request, id):
    dept = Department.objects.get(id=id)

    if request.method == "POST":
        form = DepartmentForm(request.POST, instance=dept)

        if form.is_valid():
            name = form.cleaned_data['name']
            school = form.cleaned_data['school']

            # 🔥 duplicate check (exclude current)
            exists = Department.objects.filter(
                name__iexact=name,
                school=school
            ).exclude(id=dept.id).exists()

            if exists:
                messages.warning(request, "This department already exists!")
                return redirect("course_list")

            else:
                form.save()
                messages.success(request, "Department updated successfully!")
                return redirect("department_list")
    else:
        form = DepartmentForm(instance=dept)

    return render(request, 'main/update_department.html', {
        'form': form
    })
# 🔹 DELETE
def delete_department(request, id):
    Department.objects.get(id=id).delete()
    messages.success(request, "Department deleted successfully!")
    return redirect("department_list")


def course_list(request):
    courses = Course.objects.all()

    if request.method == "POST":
        form = CourseForm(request.POST)

        if form.is_valid():
            name = form.cleaned_data['name']

            # 🔥 duplicate check (case insensitive)
            exists = Course.objects.filter(name__iexact=name).exists()

            if exists:
                messages.warning(request, "This course already exists!")
                return redirect("course_list")

            else:
                form.save()
                messages.success(request, "Course added successfully!")

            return redirect("course_list")

        else:
            messages.warning(request, "Failed to add course.")
            return redirect("course_list")

    else:
        form = CourseForm()

    return render(request, 'main/course_list.html', {
        'form': form,
        'courses': courses
    })

def update_course(request, id):
    course = Course.objects.get(id=id)

    if request.method == "POST":
        form = CourseForm(request.POST, instance=course)

        if form.is_valid():
            name = form.cleaned_data['name']

            # 🔥 duplicate check (exclude current)
            exists = Course.objects.filter(
                name__iexact=name
            ).exclude(id=course.id).exists()

            if exists:
                messages.warning(request, "This course already exists!")
                return redirect("course_list")

            else:
                form.save()
                messages.success(request, "Course updated successfully!")
                return redirect("course_list")
    else:
        form = CourseForm(instance=course)

    return render(request, 'main/update_course.html', {
        'form': form
    })

# 🔹 DELETE
def delete_course(request, id):
    Course.objects.get(id=id).delete()
    messages.success(request, "Course deleted successfully!")
    return redirect("course_list")

def sync_semesters_for_batch(batch):
    total = batch.duration * 2  # 2 semesters per year

    # existing semester numbers
    existing = set(
        Semester.objects.filter(batch=batch)
        .values_list('semester_number', flat=True)
    )

    # ➕ create missing
    for i in range(1, total + 1):
        if i not in existing:
            Semester.objects.create(batch=batch, semester_number=i)

    # ➖ delete extra (अगर duration घटा)
    Semester.objects.filter(
        batch=batch,
        semester_number__gt=total
    ).delete()

def batch_list(request):
    batches = Batch.objects.all()

    if request.method == "POST":
        form = BatchForm(request.POST)

        if form.is_valid():
            name = form.cleaned_data['name']
            duration = form.cleaned_data['duration']

            exists = Batch.objects.filter(name=name).exists()

            if exists:
                messages.warning(request, "This batch already exists!")
                return redirect("batch_list")

            else:
                batch = form.save()

                sync_semesters_for_batch(batch)

                messages.success(
                    request,
                    f"Batch added with {duration * 2} semesters!"
                )

            return redirect("batch_list")

        else:
            messages.warning(request, "This batch already exists!!")
            return redirect("batch_list")

    else:
        form = BatchForm()

    return render(request, 'main/batch_list.html', {
        'form': form,
        'batches': batches
    })

def update_batch(request, id):
    batch = Batch.objects.get(id=id)

    if request.method == "POST":
        form = BatchForm(request.POST, instance=batch)

        if form.is_valid():
            name = form.cleaned_data['name']
            duration = form.cleaned_data['duration']

            exists = Batch.objects.filter(name=name).exclude(id=batch.id).exists()

            if exists:
                messages.warning(request, "This batch already exists!")
                return redirect("batch_list")
            else:
                batch = form.save()

                # 🔥 semesters auto adjust
                sync_semesters_for_batch(batch)

                messages.success(
                    request,
                    f"Batch updated with {duration * 2} semesters!"
                )
                return redirect("batch_list")
        else:
            messages.warning(request, "Update failed.")
            return redirect("batch_list")

    else:
        form = BatchForm(instance=batch)

    return render(request, 'main/update_batch.html', {
        'form': form
    })

# 🔹 DELETE
def delete_batch(request, id):
    Batch.objects.get(id=id).delete()
    messages.success(request, "Batch deleted successfully!")
    return redirect("batch_list")

def semester_list(request):
    semesters = Semester.objects.select_related('batch')

    if request.method == "POST":
        form = SemesterForm(request.POST)

        if form.is_valid():
            batch = form.cleaned_data['batch']
            semester_number = form.cleaned_data['semester_number']

            # 🔥 duplicate check
            exists = Semester.objects.filter(
                batch=batch,
                semester_number=semester_number
            ).exists()

            if exists:
                messages.warning(request, "This semester already exists for selected batch!")
                return redirect('semester_list')
                
            else:
                form.save()
                messages.success(request, "Semester added successfully!")

            return redirect('semester_list')

        else:
            messages.warning(request, "Failed to add semester.")
            return redirect('semester_list')

    else:
        form = SemesterForm()

    return render(request, 'main/semester_list.html', {
        'form': form,
        'semesters': semesters
    })

def update_semester(request, id):
    sem = Semester.objects.get(id=id)

    if request.method == "POST":
        form = SemesterForm(request.POST, instance=sem)

        if form.is_valid():
            batch = form.cleaned_data['batch']
            semester_number = form.cleaned_data['semester_number']

            # 🔥 duplicate check (exclude current)
            exists = Semester.objects.filter(
                batch=batch,
                semester_number=semester_number
            ).exclude(id=sem.id).exists()

            if exists:
                messages.warning(request, "This semester already exists!")
                return redirect('semester_list')

            else:
                form.save()
                messages.success(request, "Semester updated successfully!")
                return redirect('semester_list')

        else:
            messages.warning(request, "Update failed.")
            return redirect('semester_list')
    else:
        form = SemesterForm(instance=sem)

    return render(request, 'main/update_semester.html', {
        'form': form
    })

# 🔹 DELETE
def delete_semester(request, id):
    Semester.objects.get(id=id).delete()
    messages.success(request, "Semester deleted successfully!")
    return redirect('semester_list')


def subject_list(request):
    subjects = Subjects.objects.select_related('department', 'semester', 'course')

    if request.method == "POST":
        form = SubjectForm(request.POST)

        if form.is_valid():
            name = form.cleaned_data['name']
            department = form.cleaned_data['department']
            course = form.cleaned_data['course']
            semester = form.cleaned_data['semester']

            # 🔥 duplicate check
            exists = Subjects.objects.filter(
                name=name,
                department=department,
                course=course,
                semester=semester
            ).exists()

            if exists:
                messages.warning(request, "This subject already exists for selected course, department and semester!")
                return redirect('subjects_list')

            else:
                form.save()
                messages.success(request, "Subject added successfully!")
            return redirect('subjects_list')

        else:
            messages.warning(request, "Failed to add subject.")
            return redirect('subjects_list')
    else:
        form = SubjectForm()

    return render(request, 'main/subjects_list.html', {
        'form': form,
        'subjects': subjects
    })

def update_subject(request, id):
    subject = Subjects.objects.get(id=id)

    if request.method == "POST":
        form = SubjectForm(request.POST, instance=subject)

        if form.is_valid():
            name = form.cleaned_data['name']
            department = form.cleaned_data['department']
            course = form.cleaned_data['course']
            semester = form.cleaned_data['semester']

            # 🔥 duplicate check (exclude current record)
            exists = Subjects.objects.filter(
                name=name,
                department=department,
                course=course,
                semester=semester
            ).exclude(id=subject.id).exists()

            if exists:
                messages.warning(request, "This subject already exists!")
                return redirect('subjects_list')

            else:
                form.save()
                messages.success(request, "Subject updated successfully!")
                return redirect('subjects_list')

        else:
            messages.warning(request, "Update failed.")
            return redirect('subjects_list')

    else:
        form = SubjectForm(instance=subject)

    return render(request, 'main/update_subject.html', {
        'form': form
    })
# 🔹 DELETE
def delete_subject(request, id):
    Subjects.objects.get(id=id).delete()
    messages.success(request, "Subject deleted successfully!")
    return redirect('subjects_list')



















from django.shortcuts import render, redirect
from django.contrib import messages
from django.db import IntegrityError, transaction

def students_subject_list(request):
    data = StudentSubjects.objects.select_related(
        'student_semester__student',
        'student_semester__semester',
        'subject'
    )

    students = Student.objects.all()
    semesters = Semester.objects.all()
    subjects = Subjects.objects.none()

    if request.method == "POST":
        student_id = request.POST.get('student')
        semester_id = request.POST.get('semester')
        subject_ids = request.POST.getlist('subjects')

        if not student_id or not semester_id:
            messages.error(request, "Please select student and semester")
            return redirect('students_subject_list')

        if not subject_ids:
            messages.warning(request, "Please select at least one subject")
            return redirect('students_subject_list')

        # 🔥 create/get student_semester
        ss, _ = StudentSemester.objects.get_or_create(
            student_id=student_id,
            semester_id=semester_id
        )

        # 🔥 existing subjects (single query)
        existing_ids = set(
            StudentSubjects.objects.filter(student_semester=ss)
            .values_list('subject_id', flat=True)
        )

        # 🔥 split new vs duplicate
        subject_ids = [int(s) for s in subject_ids]
        new_ids = [sid for sid in subject_ids if sid not in existing_ids]
        dup_ids = [sid for sid in subject_ids if sid in existing_ids]

        created_count = 0

        # 🔥 bulk create (fast)
        objs = [
            StudentSubjects(student_semester=ss, subject_id=sid)
            for sid in new_ids
        ]

        if objs:
            try:
                with transaction.atomic():
                    StudentSubjects.objects.bulk_create(objs, ignore_conflicts=True)
                created_count = len(objs)
            except IntegrityError:
                # fallback (rare)
                for sid in new_ids:
                    StudentSubjects.objects.get_or_create(
                        student_semester=ss,
                        subject_id=sid
                    )
                created_count = len(new_ids)

        # 🔥 messages
        if created_count:
            messages.success(request, f"{created_count} subject(s) added successfully.")

        if dup_ids:
            messages.warning(
                request,
                f"{len(dup_ids)} subject(s) were already assigned and were skipped."
            )

        return redirect('students_subject_list')

    return render(request, 'main/students_subject_list.html', {
        'data': data,
        'students': students,
        'semesters': semesters,
        'subjects': subjects
    })
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages

def update_student_subject(request, pk):
    obj = get_object_or_404(StudentSubjects, pk=pk)

    student_sem = obj.student_semester

    subjects = Subjects.objects.filter(
        semester=student_sem.semester
    )

    # 🔥 already selected subjects
    selected = set(
        StudentSubjects.objects.filter(
            student_semester=student_sem
        ).values_list('subject_id', flat=True)
    )

    if request.method == "POST":
        subject_ids = request.POST.getlist('subjects')
        subject_ids = set(map(int, subject_ids))

        added = 0
        skipped = 0

        for sid in subject_ids:
            if sid in selected:
                skipped += 1
            else:
                StudentSubjects.objects.create(
                    student_semester=student_sem,
                    subject_id=sid
                )
                added += 1

        # 🔥 messages
        if added:
            messages.success(request, f"{added} subject(s) added successfully!")

        if skipped:
            messages.warning(request, f"{skipped} subject(s) already exist!")

        return redirect('students_subject_list')

    return render(request, 'main/update_student_subject.html', {
        'student_sem': student_sem,
        'subjects': subjects,
        'selected': selected
    })

# 🔹 DELETE
def delete_student_subject(request, pk):
    obj = get_object_or_404(StudentSubjects, id=pk)
    obj.delete()
    messages.success(request, "Deleted successfully!")
    return redirect('students_subject_list')






def student_semester_list(request):
    data = StudentSemester.objects.select_related('student', 'semester')

    if request.method == "POST":
        form = StudentSemesterForm(request.POST)

        if form.is_valid():
            student = form.cleaned_data['student']
            semester = form.cleaned_data['semester']

            # 🔥 check duplicate
            exists = StudentSemester.objects.filter(
                student=student,
                semester=semester
            ).exists()

            if exists:
                messages.warning(request, "This student semester already exists!")
            else:
                form.save()
                messages.success(request, "Student Semester added successfully!")

            return redirect('student_semester_list')

        else:
            messages.error(request, "Failed to add record.")
    else:
        form = StudentSemesterForm()

    return render(request, 'main/student_semester_list.html', {
        'form': form,
        'data': data
    })

def update_student_semester(request, id):
    obj = StudentSemester.objects.get(id=id)

    if request.method == "POST":
        form = StudentSemesterForm(request.POST, instance=obj)

        if form.is_valid():
            student = form.cleaned_data['student']
            semester = form.cleaned_data['semester']

            exists = StudentSemester.objects.filter(
                student=student,
                semester=semester
            ).exclude(id=obj.id).exists()
            if exists:
                messages.warning(request, "This combination already exists!")
                return redirect('student_semester_list')
            else:
                form.save()
                messages.success(request, "Updated successfully!")
                return redirect('student_semester_list')

        else:
            messages.error(request, "Update failed.")
            return redirect('student_semester_list')
    else:
        form = StudentSemesterForm(instance=obj)

    return render(request, 'main/update_student_semester.html', {
        'form': form
    })


# 🔹 DELETE
def delete_student_semester(request, id):
    StudentSemester.objects.get(id=id).delete()
    messages.success(request, "Deleted successfully!")
    return redirect('student_semester_list')




from django.http import JsonResponse

def get_filtered_subjects(request):
    student_id = request.GET.get('student_id')
    semester_id = request.GET.get('semester_id')


    if student_id and semester_id:
        student = Student.objects.get(id=student_id)

        subjects = Subjects.objects.filter(
            semester_id=semester_id,
            department=student.department,
            course=student.course
        ).values('id', 'name', 'semester__semester_number')
    return JsonResponse(list(subjects), safe=False)



from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from .models import Marks
from .forms import MarksForm


from django.shortcuts import render, redirect
from django.contrib import messages
from .models import Marks
from .forms import MarksForm


def marks_list(request):

    marks_data = Marks.objects.select_related(
        'student',
        'subject'
    ).all()

    form = MarksForm()

    if request.method == 'POST':

        student_id = request.POST.get('student')
        subject_id = request.POST.get('subject')

        form = MarksForm(
            request.POST,
            student_id=student_id
        )

        # Duplicate Check
        already_exists = Marks.objects.filter(
            student_id=student_id,
            subject_id=subject_id
        ).exists()

        if already_exists:

            messages.warning(
                request,
                "This student's marks for this subject already exist."
            )

        elif form.is_valid():

            form.save()

            messages.success(
                request,
                "Marks Added Successfully"
            )

            return redirect('marks_list')

    context = {
        'marks_data': marks_data,
        'form': form
    }

    return render(
        request,
        'main/marks_list.html',
        context
    )


def marks_update(request, pk):

    marks = get_object_or_404(Marks, id=pk)

    form = MarksForm(instance=marks)

    if request.method == 'POST':

        form = MarksForm(request.POST, instance=marks)

        if form.is_valid():

            form.save()

            messages.success(request, "Marks Updated Successfully")
            return redirect('marks_list')

    context = {
        'form': form
    }

    return render(request, 'main/marks_update.html', context)


def marks_delete(request, pk):

    marks = get_object_or_404(Marks, id=pk)

    marks.delete()

    messages.success(request, "Marks Deleted Successfully")

    return redirect('marks_list')




from django.http import JsonResponse

def load_subjects(request):

    student_id = request.GET.get('student_id')

    subjects = StudentSubjects.objects.filter(
        student_semester__student_id=student_id
    ).select_related('subject')

    data = []

    for s in subjects:

        data.append({
            'id': s.subject.id,
            'name': s.subject.name
        })

    return JsonResponse(data, safe=False)

def semester_result(request, semester_id, roll_no):

    student = get_object_or_404(
        Student,
        roll_no=roll_no
    )

    subjects = StudentSubjects.objects.filter(
        student_semester__student=student,
        student_semester__semester_id=semester_id
    ).select_related('subject')

    result_data = []

    total_marks = 0
    obtained_marks = 0

    for item in subjects:

        mark_obj = Marks.objects.filter(
            student=student,
            subject=item.subject
        ).first()

        marks = 0

        if mark_obj and mark_obj.marks is not None:
            marks = mark_obj.marks

        total_marks += item.subject.max_marks
        obtained_marks += marks

        result_data.append({
            'subject': item.subject.name,
            'max_marks': item.subject.max_marks,
            'marks': marks,
        })

    percentage = 0

    if total_marks > 0:
        percentage = (obtained_marks / total_marks) * 100
    semester = Semester.objects.get(id=semester_id)
    context = {
        'student': student,
        'semester': semester,
        'result_data': result_data,
        'total_marks': total_marks,
        'obtained_marks': obtained_marks,
        'percentage': round(percentage, 2)
    }

    return render(
        request,
        'main/semester_result.html',
        context
    )

from django.template.loader import render_to_string
from django.http import HttpResponse


def download_result_pdf(request, semester_id, roll_no):

    student = get_object_or_404(
        Student,
        roll_no=roll_no
    )

    semester = Semester.objects.get(
        id=semester_id
    )

    subjects = StudentSubjects.objects.filter(
        student_semester__student=student,
        student_semester__semester_id=semester_id
    ).select_related('subject')

    result_data = []

    total_marks = 0
    obtained_marks = 0

    for item in subjects:

        mark_obj = Marks.objects.filter(
            student=student,
            subject=item.subject
        ).first()

        marks = 0

        if mark_obj and mark_obj.marks:
            marks = mark_obj.marks

        total_marks += item.subject.max_marks
        obtained_marks += marks

        result_data.append({
            'subject': item.subject.name,
            'max_marks': item.subject.max_marks,
            'marks': marks,
            'status': 'Pass' if marks >= 33 else 'Fail'
        })

    percentage = 0

    if total_marks > 0:

        percentage = (
            obtained_marks / total_marks
        ) * 100

    html_string = render_to_string(

        'main/result_pdf.html',

        {
            'student': student,
            'semester': semester,
            'result_data': result_data,
            'total_marks': total_marks,
            'obtained_marks': obtained_marks,
            'percentage': round(percentage, 2)
        }

    )

    html = HTML(
        string=html_string,
        base_url=request.build_absolute_uri('/')
    )

    response = HttpResponse(
        content_type='application/pdf'
    )

    response[
        'Content-Disposition'
    ] = f'attachment; filename="Result_{student.roll_no}.pdf"'

    html.write_pdf(response)

    return response