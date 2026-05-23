from django.core.mail import send_mail
from django.conf import settings


def send_email_code(email, code):
    send_mail(
        subject="OnlineShop tasdiqlash kodi",
        message=f"Sizning tasdiqlash kodingiz: {code}",
        from_email=settings.EMAIL_HOST_USER,
        recipient_list=[email],
        fail_silently=False,
    )


def send_phone_code(phone_number, code):
    """
    Real projectda bu yerga SMS servis ulanadi.
    Masalan: Eskiz, PlayMobile, Twilio.
    Hozircha test uchun terminalga chiqaramiz.
    """
    print(f"{phone_number} raqamiga yuborilgan kod: {code}")