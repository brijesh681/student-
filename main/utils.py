# utils.py

import random

from django.conf import settings
from django.core.mail import send_mail

from .models import OTPVerification


def generate_otp():
    otp = random.randint(1000, 9999)  # Generate 4-digit OTP
    return otp


def send_otp_email(student):
    otp = generate_otp()
    otp_entry = OTPVerification.objects.create(student=student, otp=otp)
    otp_entry.generate_expiration()  # Set expiration time
    print(settings.DEFAULT_FROM_EMAIL)
    # Send OTP to email
    subject = "Your OTP for Student Portal"
    message = f"Your OTP is: {otp}. It will expire in 5 minutes."
    send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [student.email])
