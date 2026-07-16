from datetime import timedelta
import pytest
from django.contrib.auth.hashers import identify_hasher
from django.test import TestCase
from django.utils import timezone

from accounts.models import (
    CODE_VERIFY,
    DONE,
    NEW,
    ORDINARY_USER,
    VIA_EMAIL,
    VIA_PHONE,
    CodeVerify,
    CustomUser,
)
from accounts.tests.factories import SellerFactory, UserFactory

pytestmark = pytest.mark.unit


class CustomUserModelTest(TestCase):
    def test_str_metodi_username_va_rolni_qaytaradi(self):
        user = UserFactory(username="ali", user_role=ORDINARY_USER)

        self.assertEqual(str(user), "ali | ordinary_user")

    def test_default_qiymatlar(self):
        user = CustomUser.objects.create(auth_type=VIA_EMAIL, email="a@b.com")

        self.assertEqual(user.auth_status, NEW)
        self.assertEqual(user.user_role, ORDINARY_USER)

    def test_username_bosh_bolsa_avtomatik_generatsiya_qilinadi(self):
        user = CustomUser.objects.create(auth_type=VIA_EMAIL, email="auto@b.com")

        self.assertTrue(user.username.startswith("user_"))

    def test_username_tuqnashsa_raqam_qoshiladi(self):
        import uuid as uuid_module

        from unittest import mock

        sobit = uuid_module.UUID("00000000-0000-0000-0000-00000000abcd")

        with mock.patch("accounts.models.uuid.uuid4", return_value=sobit):
            first = CustomUser.objects.create(auth_type=VIA_EMAIL, email="one@b.com")
            second = CustomUser.objects.create(auth_type=VIA_EMAIL, email="two@b.com")

        self.assertEqual(first.username, "user_00000000abcd")
        self.assertNotEqual(second.username, first.username)
        self.assertTrue(second.username.startswith("user_00000000abcd"))

    def test_email_kichik_harfga_otadi_va_trim_qilinadi(self):
        user = CustomUser.objects.create(auth_type=VIA_EMAIL, email="  ALI@Mail.COM ")

        self.assertEqual(user.email, "ali@mail.com")

    def test_parol_bosh_bolsa_generatsiya_va_hash_qilinadi(self):
        user = CustomUser.objects.create(auth_type=VIA_EMAIL, email="pwd@b.com")

        self.assertTrue(user.password)
        self.assertIsNotNone(identify_hasher(user.password))

    def test_ochiq_parol_hash_qilinadi(self):
        user = CustomUser(auth_type=VIA_EMAIL, email="raw@b.com", password="OpenPass123!")
        user.save()

        self.assertNotEqual(user.password, "OpenPass123!")
        self.assertTrue(user.check_password("OpenPass123!"))

    def test_allaqachon_hashlangan_parol_qayta_hash_qilinmaydi(self):
        user = UserFactory()
        hashed = user.password

        user.save()
        user.refresh_from_db()

        self.assertEqual(user.password, hashed)

    def test_token_access_va_refresh_qaytaradi(self):
        user = UserFactory()

        tokens = user.token()

        self.assertIn("access_token", tokens)
        self.assertIn("refresh", tokens)
        self.assertTrue(tokens["access_token"])

    def test_seller_factory_rolni_ozgartiradi(self):
        seller = SellerFactory()

        self.assertEqual(seller.user_role, "seller")


class CreateCodeTest(TestCase):
    def setUp(self):
        self.user = UserFactory()

    def test_email_uchun_kod_yaratiladi(self):
        code = self.user.create_code(VIA_EMAIL)

        self.assertEqual(len(code), 4)
        self.assertTrue(code.isdigit())

        obj = CodeVerify.objects.get(user=self.user, code=code)
        self.assertEqual(obj.verify_type, VIA_EMAIL)
        self.assertFalse(obj.is_used)

    def test_email_kodi_5_daqiqa_amal_qiladi(self):
        code = self.user.create_code(VIA_EMAIL)
        obj = CodeVerify.objects.get(code=code, user=self.user)

        delta = obj.expiration_time - timezone.now()

        self.assertLess(abs(delta - timedelta(minutes=5)), timedelta(seconds=10))

    def test_phone_kodi_3_daqiqa_amal_qiladi(self):
        code = self.user.create_code(VIA_PHONE)
        obj = CodeVerify.objects.get(code=code, user=self.user)

        delta = obj.expiration_time - timezone.now()

        self.assertLess(abs(delta - timedelta(minutes=3)), timedelta(seconds=10))

    def test_yangi_kod_eskisini_ishlatilgan_deb_belgilaydi(self):
        first = self.user.create_code(VIA_EMAIL)
        self.user.create_code(VIA_EMAIL)

        old = CodeVerify.objects.get(user=self.user, code=first)

        self.assertTrue(old.is_used)
        self.assertEqual(
            CodeVerify.objects.filter(user=self.user, is_used=False).count(), 1
        )

    def test_boshqa_turdagi_kod_bekor_qilinmaydi(self):
        phone_code = self.user.create_code(VIA_PHONE)
        self.user.create_code(VIA_EMAIL)

        obj = CodeVerify.objects.get(user=self.user, code=phone_code)

        self.assertFalse(obj.is_used)


class CodeVerifyModelTest(TestCase):
    def test_str_metodi(self):
        user = UserFactory(username="vali")
        code = CodeVerify.objects.create(
            code="1234",
            user=user,
            verify_type=VIA_EMAIL,
            expiration_time=timezone.now(),
        )

        self.assertEqual(str(code), "vali uchun kod: 1234")

    def test_auth_status_ozgarishi(self):
        user = UserFactory(auth_status=NEW)

        user.auth_status = CODE_VERIFY
        user.save()
        user.refresh_from_db()

        self.assertEqual(user.auth_status, CODE_VERIFY)
        self.assertNotEqual(user.auth_status, DONE)
