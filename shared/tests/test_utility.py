import pytest
from django.core import mail
from rest_framework.exceptions import ValidationError

from shared.utility import check_email_or_phone
from shared.utils import send_to_mail

pytestmark = pytest.mark.unit


class TestCheckEmailOrPhone:
    @pytest.mark.parametrize(
        "user_input, expected",
        [
            ("test@example.com", "test@example.com"),
            ("  TEST@Example.COM  ", "test@example.com"),
            ("User.Name+tag@mail.co.uk", "user.name+tag@mail.co.uk"),
        ],
    )
    def test_email_qaytaradi_va_normalize_qiladi(self, user_input, expected):
        field_type, cleaned = check_email_or_phone(user_input)

        assert field_type == "email"
        assert cleaned == expected

    @pytest.mark.parametrize(
        "user_input, expected",
        [
            ("+998901234567", "+998901234567"),
            ("998901234567", "+998901234567"),
            ("901234567", "+998901234567"),
            ("  931234567 ", "+998931234567"),
        ],
    )
    def test_phone_qaytaradi_va_prefiks_qoshadi(self, user_input, expected):
        field_type, cleaned = check_email_or_phone(user_input)

        assert field_type == "phone"
        assert cleaned == expected

    @pytest.mark.parametrize(
        "user_input",
        [
            "notanemail",
            "test@",
            "@example.com",
            "+998001234567",
            "12345",
            "+9989012345678",
            "",
        ],
    )
    def test_notogri_qiymatda_validation_error(self, user_input):
        with pytest.raises(ValidationError):
            check_email_or_phone(user_input)


class TestSendToMail:
    def test_email_yuboriladi(self):
        send_to_mail("user@example.com", "1234")

        assert len(mail.outbox) == 1
        assert mail.outbox[0].to == ["user@example.com"]
        assert "1234" in mail.outbox[0].body
        assert mail.outbox[0].subject == "Tasdiqlash kodi"
