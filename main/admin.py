from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    Batch,
    EmailList,
    OTPVerification,
    Student,
    StudentSubject,
    SubjectMaster,
    User,
)

admin.site.register(User, UserAdmin)
admin.site.register(Student)
admin.site.register(SubjectMaster)
admin.site.register(StudentSubject)
admin.site.register(OTPVerification)
admin.site.register(Batch)


@admin.register(EmailList)
class EmailListAdmin(admin.ModelAdmin):
    list_display = ["email", "created_at"]
    search_fields = ["email"]
