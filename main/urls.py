from django.conf import settings
from django.conf.urls.static import static
from django.urls import path

from . import views
from .views import (
    CustomPasswordResetCompleteView,
    CustomPasswordResetConfirmView,
    CustomPasswordResetDoneView,
    CustomPasswordResetView,
)

urlpatterns = [
    # Authentication
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    # Forgot password
    path("password_reset/", CustomPasswordResetView.as_view(), name="password_reset"),
    path("password_reset/done/",CustomPasswordResetDoneView.as_view(),name="password_reset_done",),
    path("reset/<uidb64>/<token>/",CustomPasswordResetConfirmView.as_view(),name="password_reset_confirm",),
    path("reset/done/",CustomPasswordResetCompleteView.as_view(),name="password_reset_complete",),
    # Dashboard
    path("dashboard/", views.dashboard, name="dashboard"),
    path("upload_pdf/<int:student_subject_id>/", views.upload_pdf, name="upload_pdf"),
    path("delete-pdf/<int:id>/", views.delete_pdf, name="delete_pdf"),
    path("filter-subjects/", views.filter_subjects, name="filter_subjects"),
    path("student-login/", views.student_login, name="student_login"),
    path("validate-roll-no/", views.validate_roll_no, name="validate_roll_no"),
    path("student/verify/<str:roll_no>/", views.otp_verification, name="otp_verification"),
    path("student_dashboard/<str:roll_no>/",views.student_dashboard,name="student_dashboard",),
    path("student/resend-otp/<str:roll_no>/", views.resend_otp, name="resend_otp"),
    path("student_logout/<str:roll_no>/", views.student_logout, name="student_logout"),
    path("student/profile/<str:roll_no>/", views.student_profile, name="student_profile"),
    path("email-list/", views.email_list, name="email_list"),
    path("delete-email/<int:email_id>/", views.delete_email, name="delete_email"),
    path("subjects/", views.add_subject, name="subject_list"),
    path("subjects/delete/<int:id>/", views.delete_subject, name="delete_subject"),
    path("batches-list/", views.batch_list_and_add, name="batch_list_and_add"),
    path("delete_batch/<int:batch_id>/", views.delete_batch, name="delete_batch"),
    path("students/", views.student_list_add_view, name="student_list_add"),
    path("students/delete/<int:pk>/", views.delete_student, name="delete_student"),
    path("student/edit/<int:pk>/", views.edit_student, name="edit_student"),
    path("profile/", views.profile_view, name="profile"),
    path("upload-students/", views.upload_students, name="upload_students"),
    path("student-subjects/", views.student_subject_list, name="student_subject_list"),
    path("ajax/student-autocomplete/",views.student_autocomplete,name="student-autocomplete",),
    path("ajax/subject-autocomplete/",views.subject_autocomplete,name="subject-autocomplete",),
    path("upload-pdf/<int:student_subject_id>/", views.upload_pdf, name="upload_pdf"),
    path("delete-student-subject/<int:pk>/",views.delete_student_subject,name="delete-student-subject",),
    path("upload_subjects/", views.upload_subjects, name="upload_subjects"),
    path("upload_emails/", views.upload_emails, name="upload_emails"),
    path("upload_batches/", views.upload_batches, name="upload_batches"),
    path("upload-student-subjects/",views.upload_student_subjects,name="upload_student_subjects",),
    path("update-student-subject/<int:pk>/", views.update_student_subject, name="update_student_subject"),
    path('students/download/', views.download_students, name='download_students'),
    path('student_list_ajax/', views.student_list_ajax, name='student_list_ajax'),
    path('student_subjectlist_ajax/', views.student_subjectlist_ajax, name='student_subjectlist_ajax'),
    path('download_students_subject/', views.download_students_subject, name='download_students_subject'),

    path('upload-internal-questions/', views.upload_internal_questions, name='upload_internal_questions'),
    path('internal-questions/delete/<int:pk>/', views.delete_question, name='delete_question'),
    path('add-and-list-questions/', views.add_and_list_questions, name='add_and_list_questions'),
    path('ajax/get-subsubjects/', views.get_subsubjects_ajax, name='get_subsubjects_ajax'),
    path('update-question/<int:question_id>/', views.update_question, name='update_question'),
    path('download-subject/', views.download_students_subject, name='download_students_subject'),
    path('preview/', views.preview_questions, name='preview_questions'),
    path('generate-pdf/', views.generate_pdf, name='generate_pdf'),
    path("", views.home, name="home"),  #


    #-------------new urls------------------------

    path('schools/', views.school_list, name='school_list'),
    path('update-school/<int:id>/', views.update_school, name='update_school'),
    path('delete-school/<int:id>/', views.delete_school, name='delete_school'),

    path('load-departments/', views.load_departments, name='load_departments'),

    path('departments/', views.department_list, name='department_list'),
    path('update-department/<int:id>/', views.update_department, name='update_department'),
    path('delete-department/<int:id>/', views.delete_department, name='delete_department'),

    path('courses/', views.course_list, name='course_list'),
    path('update-course/<int:id>/', views.update_course, name='update_course'),
    path('delete-course/<int:id>/', views.delete_course, name='delete_course'),

    path('batches/', views.batch_list, name='batch_list'),
    path('update-batch/<int:id>/', views.update_batch, name='update_batch'),
    path('delete-batch/<int:id>/', views.delete_batch, name='delete_batch'),

    path('semesters/', views.semester_list, name='semester_list'),
    path('update-semester/<int:id>/', views.update_semester, name='update_semester'),
    path('delete-semester/<int:id>/', views.delete_semester, name='delete_semester'),

    path('subject/', views.subject_list, name='subjects_list'),
    path('update-subject/<int:id>/', views.update_subject, name='update_subject'),
    path('delete-subject/<int:id>/', views.delete_subject, name='delete_subject'),

    path('student-subjects-list/', views.students_subject_list, name='students_subject_list'),
    path('update-student-subject/<int:pk>/', views.update_student_subject, name='update_student_subject'),
    path('delete-student-subject/<int:pk>/', views.delete_student_subject, name='delete_student_subject'),



    path('student-semesters/', views.student_semester_list, name='student_semester_list'),
    path('update-student-semester/<int:id>/', views.update_student_semester, name='update_student_semester'),
    path('delete-student-semester/<int:id>/', views.delete_student_semester, name='delete_student_semester'),

    path('get-subjects/', views.get_filtered_subjects, name='get_filtered_subjects'),
    path('marks/', views.marks_list, name='marks_list'),

    path('marks/update/<int:pk>/',
        views.marks_update,
        name='marks_update'),

    path('marks/delete/<int:pk>/',
        views.marks_delete,
        name='marks_delete'),
    path('ajax/load-subjects/',views.load_subjects,name='ajax_load_subjects'),
    path(
    'semester-result/<int:semester_id>/<str:roll_no>/',
    views.semester_result,
    name='semester_result'
),
    path(
    'download-result-pdf/<int:semester_id>/<str:roll_no>/',
    views.download_result_pdf,
    name='download_result_pdf'
),
]
# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
