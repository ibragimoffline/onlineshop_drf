from datetime import timedelta

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import (
    CHANGE_INFO,
    CODE_VERIFY,
    DONE,
    NEW,
    VIA_EMAIL,
    VIA_PHONE,
    CodeVerify,
    CustomUser,
)
from accounts.tests.factories import UserFactory

pytestmark = pytest.mark.api


class SignUpViewTest(APITestCase):
    def setUp(self):
        self.url = reverse("signup")

    def test_email_bilan_royxatdan_otish(self):
        response = self.client.post(self.url, {"email_or_phone": "yangi@example.com"})

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["auth_type"], VIA_EMAIL)
        self.assertEqual(response.data["auth_status"], NEW)
        self.assertIn("token", response.data)
        self.assertIn("access_token", response.data["token"])

        user = CustomUser.objects.get(email="yangi@example.com")
        self.assertEqual(user.verify_codes.count(), 1)

    def test_email_bilan_royxatdan_otganda_xat_yuboriladi(self):
        self.client.post(self.url, {"email_or_phone": "mail@example.com"})

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["mail@example.com"])

        code = CodeVerify.objects.get(user__email="mail@example.com").code
        self.assertIn(code, mail.outbox[0].body)

    def test_telefon_bilan_royxatdan_otish(self):
        response = self.client.post(self.url, {"email_or_phone": "901234567"})

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["auth_type"], VIA_PHONE)

        user = CustomUser.objects.get(phone_number="+998901234567")
        self.assertEqual(user.verify_codes.first().verify_type, VIA_PHONE)
        self.assertEqual(len(mail.outbox), 0)

    def test_email_takrorlansa_xato(self):
        UserFactory(email="band@example.com")

        response = self.client.post(self.url, {"email_or_phone": "band@example.com"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email_or_phone", response.data)

    def test_telefon_takrorlansa_xato(self):
        UserFactory(phone_number="+998901112233")

        response = self.client.post(self.url, {"email_or_phone": "+998901112233"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email_or_phone", response.data)

    def test_notogri_email_yoki_telefon(self):
        response = self.client.post(self.url, {"email_or_phone": "notvalid"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_bosh_sorov_xato(self):
        response = self.client.post(self.url, {})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email_or_phone", response.data)


class VerifyCodeViewTest(APITestCase):
    def setUp(self):
        self.url = reverse("verify-code")
        self.user = UserFactory(email="verify@example.com", auth_status=NEW)
        self.code = self.user.create_code(VIA_EMAIL)

    def test_togri_kod_bilan_tasdiqlash(self):
        response = self.client.post(
            self.url,
            {"email_or_phone": "verify@example.com", "code": self.code},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["auth_status"], CODE_VERIFY)
        self.assertIn("tokens", response.data)

        self.user.refresh_from_db()
        self.assertEqual(self.user.auth_status, CODE_VERIFY)

        code_obj = CodeVerify.objects.get(user=self.user, code=self.code)
        self.assertTrue(code_obj.is_used)

    def test_notogri_kod(self):
        response = self.client.post(
            self.url,
            {"email_or_phone": "verify@example.com", "code": "0000"},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("code", response.data)

    def test_ishlatilgan_kod_qayta_ishlamaydi(self):
        self.client.post(
            self.url,
            {"email_or_phone": "verify@example.com", "code": self.code},
        )

        response = self.client.post(
            self.url,
            {"email_or_phone": "verify@example.com", "code": self.code},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_muddati_otgan_kod(self):
        CodeVerify.objects.filter(user=self.user).update(
            expiration_time=timezone.now() - timedelta(minutes=1)
        )

        response = self.client.post(
            self.url,
            {"email_or_phone": "verify@example.com", "code": self.code},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("code", response.data)

    def test_mavjud_bolmagan_foydalanuvchi(self):
        response = self.client.post(
            self.url,
            {"email_or_phone": "yoq@example.com", "code": self.code},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("message", response.data)

    def test_telefon_raqam_bilan_tasdiqlash(self):
        user = UserFactory(
            email=None,
            phone_number="+998911234567",
            auth_type=VIA_PHONE,
            auth_status=NEW,
        )
        code = user.create_code(VIA_PHONE)

        response = self.client.post(
            self.url,
            {"email_or_phone": "911234567", "code": code},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        user.refresh_from_db()
        self.assertEqual(user.auth_status, CODE_VERIFY)


class ResendCodeViewTest(APITestCase):
    def setUp(self):
        self.url = reverse("resend-code")
        self.user = UserFactory(email="resend@example.com")

    def test_aktiv_kod_bolmasa_yangi_kod_yuboriladi(self):
        response = self.client.post(self.url, {"email_or_phone": "resend@example.com"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(self.user.verify_codes.filter(is_used=False).count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_aktiv_kod_mavjud_bolsa_xato(self):
        self.user.create_code(VIA_EMAIL)

        response = self.client.post(self.url, {"email_or_phone": "resend@example.com"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("message", response.data)

    def test_muddati_otgan_kod_bolsa_yangisi_yuboriladi(self):
        self.user.create_code(VIA_EMAIL)
        CodeVerify.objects.filter(user=self.user).update(
            expiration_time=timezone.now() - timedelta(minutes=1)
        )

        response = self.client.post(self.url, {"email_or_phone": "resend@example.com"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_telefon_orqali_kod_yuborish(self):
        user = UserFactory(
            email=None,
            phone_number="+998901234567",
            auth_type=VIA_PHONE,
        )

        response = self.client.post(self.url, {"email_or_phone": "+998901234567"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(user.verify_codes.filter(is_used=False).count(), 1)
        self.assertEqual(len(mail.outbox), 0)

    def test_mavjud_bolmagan_foydalanuvchi(self):
        response = self.client.post(self.url, {"email_or_phone": "yoq@example.com"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class LoginViewTest(APITestCase):
    def setUp(self):
        self.url = reverse("login")
        self.user = UserFactory(email="login@example.com", auth_status=DONE)

    def test_email_bilan_muvaffaqiyatli_login(self):
        response = self.client.post(
            self.url,
            {"email_or_phone": "login@example.com", "password": "StrongPass123!"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertIn("tokens", response.data)
        self.assertEqual(response.data["user"]["email"], "login@example.com")

    def test_telefon_bilan_login(self):
        UserFactory(
            email=None,
            phone_number="+998931234567",
            auth_type=VIA_PHONE,
            auth_status=DONE,
        )

        response = self.client.post(
            self.url,
            {"email_or_phone": "931234567", "password": "StrongPass123!"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_notogri_parol(self):
        response = self.client.post(
            self.url,
            {"email_or_phone": "login@example.com", "password": "NotogriParol1!"},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)

    def test_mavjud_bolmagan_foydalanuvchi(self):
        response = self.client.post(
            self.url,
            {"email_or_phone": "yoq@example.com", "password": "StrongPass123!"},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email_or_phone", response.data)

    def test_tasdiqlanmagan_account_login_qila_olmaydi(self):
        UserFactory(email="new@example.com", auth_status=CHANGE_INFO)

        response = self.client.post(
            self.url,
            {"email_or_phone": "new@example.com", "password": "StrongPass123!"},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("auth_status", response.data)

    def test_parolsiz_sorov(self):
        response = self.client.post(self.url, {"email_or_phone": "login@example.com"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)
