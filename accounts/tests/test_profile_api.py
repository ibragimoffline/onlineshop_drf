import shutil
import tempfile
from datetime import timedelta

import pytest
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import (
    CHANGE_INFO,
    CODE_VERIFY,
    DONE,
    NEW,
    SELLER,
    VIA_EMAIL,
    CodeVerify,
)
from accounts.tests.factories import UserFactory
from conftest import make_image

pytestmark = pytest.mark.api

MEDIA_ROOT = tempfile.mkdtemp()


class AuthenticatedAPITestCase(APITestCase):
    def authenticate(self, user):
        token = user.token()["access_token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")


class ChangeProfileInfoViewTest(AuthenticatedAPITestCase):
    def setUp(self):
        self.url = reverse("change-profile-info")
        self.user = UserFactory(auth_status=CODE_VERIFY)
        self.authenticate(self.user)
        self.payload = {
            "first_name": "Ali",
            "last_name": "Valiyev",
            "user_role": SELLER,
            "password": "YangiParol123!",
            "confirm_password": "YangiParol123!",
        }

    def test_malumotlarni_saqlash_va_statusni_ozgartirish(self):
        response = self.client.put(self.url, self.payload)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])

        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Ali")
        self.assertEqual(self.user.last_name, "Valiyev")
        self.assertEqual(self.user.user_role, SELLER)
        self.assertEqual(self.user.auth_status, CHANGE_INFO)
        self.assertTrue(self.user.check_password("YangiParol123!"))

    def test_parollar_mos_kelmasa_xato(self):
        self.payload["confirm_password"] = "BoshqaParol123!"

        response = self.client.put(self.url, self.payload)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)

    def test_kuchsiz_parol_rad_etiladi(self):
        self.payload["password"] = "123"
        self.payload["confirm_password"] = "123"

        response = self.client.put(self.url, self.payload)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)

    @pytest.mark.xfail(strict=True, reason="BUG: view partial=True ishlatadi, required=True ishlamaydi va validate() attrs['password'] da KeyError beradi (500)")
    def test_majburiy_maydonlar_yoq(self):
        response = self.client.put(self.url, {"first_name": "Ali"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("last_name", response.data)

    def test_faqat_parol_yuborilsa_ismlar_talab_qilinmaydi(self):
        """partial=True sababli ism/familiya majburiy emas (mavjud xatti-harakat)."""
        response = self.client.put(
            self.url,
            {
                "password": "YangiParol123!",
                "confirm_password": "YangiParol123!",
                "user_role": SELLER,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_kod_tasdiqlanmagan_bolsa_rad_etiladi(self):
        user = UserFactory(auth_status=NEW)
        self.authenticate(user)

        response = self.client.put(self.url, self.payload)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("message", response.data)

    def test_avtorizatsiyasiz_rad_etiladi(self):
        self.client.credentials()

        response = self.client.put(self.url, self.payload)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class UploadProfilePhotoViewTest(AuthenticatedAPITestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.url = reverse("upload-photo")
        self.user = UserFactory(auth_status=CHANGE_INFO)
        self.authenticate(self.user)

    def test_rasm_yuklash_royxatdan_otishni_yakunlaydi(self):
        response = self.client.put(
            self.url,
            {"photo": make_image()},
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["auth_status"], DONE)

        self.user.refresh_from_db()
        self.assertEqual(self.user.auth_status, DONE)
        self.assertTrue(self.user.photo.name)

    def test_rasmsiz_sorov_xato(self):
        response = self.client.put(self.url, {}, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("photo", response.data)

    def test_notogri_status_bilan_rad_etiladi(self):
        user = UserFactory(auth_status=CODE_VERIFY)
        self.authenticate(user)

        response = self.client.put(
            self.url,
            {"photo": make_image()},
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("message", response.data)

    def test_avtorizatsiyasiz_rad_etiladi(self):
        self.client.credentials()

        response = self.client.put(self.url, {}, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class ProfileViewTest(AuthenticatedAPITestCase):
    def setUp(self):
        self.url = reverse("profile")
        self.user = UserFactory(email="profile@example.com", first_name="Ali")
        self.authenticate(self.user)

    def test_oz_profilini_korish(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["user"]["email"], "profile@example.com")
        self.assertEqual(response.data["user"]["first_name"], "Ali")

    def test_avtorizatsiyasiz_rad_etiladi(self):
        self.client.credentials()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_notogri_token_bilan_rad_etiladi(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer notogri.token.qiymat")

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class ProfileUpdateViewTest(AuthenticatedAPITestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.url = reverse("profile-update")
        self.user = UserFactory(username="asliy", auth_status=DONE)
        self.authenticate(self.user)

    def test_patch_bilan_qisman_yangilash(self):
        response = self.client.patch(self.url, {"first_name": "Yangi"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Yangi")
        self.assertEqual(self.user.username, "asliy")

    def test_put_bilan_yangilash(self):
        response = self.client.put(
            self.url,
            {"username": "yangi_user", "first_name": "Ali", "last_name": "Valiyev"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "yangi_user")

    def test_rasm_yangilash(self):
        response = self.client.patch(
            self.url,
            {"photo": make_image("new.jpg")},
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.user.refresh_from_db()
        self.assertTrue(self.user.photo.name)

    def test_band_username_rad_etiladi(self):
        UserFactory(username="band_user")

        response = self.client.patch(self.url, {"username": "band_user"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_oz_usernameni_saqlash_mumkin(self):
        response = self.client.patch(self.url, {"username": "asliy"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_change_info_statusi_done_ga_otadi(self):
        user = UserFactory(auth_status=CHANGE_INFO)
        self.authenticate(user)

        response = self.client.patch(self.url, {"first_name": "Ali"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        user.refresh_from_db()
        self.assertEqual(user.auth_status, DONE)

    def test_avtorizatsiyasiz_rad_etiladi(self):
        self.client.credentials()

        response = self.client.patch(self.url, {"first_name": "Ali"})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class ChangePasswordViewTest(AuthenticatedAPITestCase):
    def setUp(self):
        self.url = reverse("change-password")
        self.user = UserFactory()
        self.authenticate(self.user)

    def test_parolni_muvaffaqiyatli_ozgartirish(self):
        response = self.client.post(
            self.url,
            {
                "old_password": "StrongPass123!",
                "new_password": "YangiParol456!",
                "confirm_password": "YangiParol456!",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("YangiParol456!"))

    def test_eski_parol_notogri(self):
        response = self.client.post(
            self.url,
            {
                "old_password": "NotogriParol1!",
                "new_password": "YangiParol456!",
                "confirm_password": "YangiParol456!",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("old_password", response.data)

    def test_yangi_parollar_mos_emas(self):
        response = self.client.post(
            self.url,
            {
                "old_password": "StrongPass123!",
                "new_password": "YangiParol456!",
                "confirm_password": "BoshqaParol789!",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("confirm_password", response.data)

    def test_yangi_parol_eskisi_bilan_bir_xil(self):
        response = self.client.post(
            self.url,
            {
                "old_password": "StrongPass123!",
                "new_password": "StrongPass123!",
                "confirm_password": "StrongPass123!",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("new_password", response.data)

    def test_kuchsiz_yangi_parol(self):
        response = self.client.post(
            self.url,
            {
                "old_password": "StrongPass123!",
                "new_password": "123",
                "confirm_password": "123",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("new_password", response.data)

    def test_avtorizatsiyasiz_rad_etiladi(self):
        self.client.credentials()

        response = self.client.post(self.url, {})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class ForgotPasswordViewTest(APITestCase):
    def setUp(self):
        self.url = reverse("forgot-password")
        self.user = UserFactory(email="forgot@example.com")

    def test_email_orqali_tiklash_kodi_yuboriladi(self):
        response = self.client.post(self.url, {"email_or_phone": "forgot@example.com"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(self.user.verify_codes.filter(is_used=False).count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_telefon_orqali_tiklash_kodi(self):
        user = UserFactory(email=None, phone_number="+998941234567")

        response = self.client.post(self.url, {"email_or_phone": "+998941234567"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(user.verify_codes.filter(is_used=False).count(), 1)
        self.assertEqual(len(mail.outbox), 0)

    def test_mavjud_bolmagan_foydalanuvchi(self):
        response = self.client.post(self.url, {"email_or_phone": "yoq@example.com"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email_or_phone", response.data)

    def test_notogri_format(self):
        response = self.client.post(self.url, {"email_or_phone": "notvalid"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ResetPasswordViewTest(APITestCase):
    def setUp(self):
        self.url = reverse("reset-password")
        self.user = UserFactory(email="reset@example.com")
        self.code = self.user.create_code(VIA_EMAIL)

    def payload(self, **overrides):
        data = {
            "email_or_phone": "reset@example.com",
            "code": self.code,
            "new_password": "TiklanganParol1!",
            "confirm_password": "TiklanganParol1!",
        }
        data.update(overrides)
        return data

    def test_parolni_muvaffaqiyatli_tiklash(self):
        response = self.client.post(self.url, self.payload())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("TiklanganParol1!"))

        code_obj = CodeVerify.objects.get(user=self.user, code=self.code)
        self.assertTrue(code_obj.is_used)

    def test_notogri_kod(self):
        response = self.client.post(self.url, self.payload(code="0000"))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("code", response.data)

    def test_muddati_otgan_kod(self):
        CodeVerify.objects.filter(user=self.user).update(
            expiration_time=timezone.now() - timedelta(minutes=1)
        )

        response = self.client.post(self.url, self.payload())

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("code", response.data)

    def test_parollar_mos_emas(self):
        response = self.client.post(
            self.url,
            self.payload(confirm_password="BoshqaParol1!"),
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("confirm_password", response.data)

    def test_kod_bir_marta_ishlatiladi(self):
        self.client.post(self.url, self.payload())

        response = self.client.post(self.url, self.payload())

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_mavjud_bolmagan_foydalanuvchi(self):
        response = self.client.post(
            self.url,
            self.payload(email_or_phone="yoq@example.com"),
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_telefon_orqali_parolni_tiklash(self):
        from accounts.models import VIA_PHONE

        user = UserFactory(email=None, phone_number="+998951234567", auth_type=VIA_PHONE)
        code = user.create_code(VIA_PHONE)

        response = self.client.post(
            self.url,
            {
                "email_or_phone": "951234567",
                "code": code,
                "new_password": "TiklanganParol1!",
                "confirm_password": "TiklanganParol1!",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        user.refresh_from_db()
        self.assertTrue(user.check_password("TiklanganParol1!"))


class LogoutViewTest(AuthenticatedAPITestCase):
    def setUp(self):
        self.url = reverse("logout")
        self.user = UserFactory()
        self.authenticate(self.user)

    def test_avtorizatsiyasiz_rad_etiladi(self):
        self.client.credentials()

        response = self.client.post(self.url, {"refresh": "token"})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_token_majburiy(self):
        response = self.client.post(self.url, {})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("refresh", response.data)

    @pytest.mark.xfail(strict=True, reason="BUG: token_blacklist app INSTALLED_APPS da yo'q, RefreshToken.blacklist() mavjud emas")
    def test_togri_refresh_token_bilan_logout(self):
        refresh = self.user.token()["refresh"]

        response = self.client.post(self.url, {"refresh": refresh})

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    @pytest.mark.xfail(strict=True, reason="BUG: 'from tokenize import TokenError' xato import, simplejwt TokenError ushlanmaydi")
    def test_notogri_refresh_token_400_qaytaradi(self):
        response = self.client.post(self.url, {"refresh": "notogri-token"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
