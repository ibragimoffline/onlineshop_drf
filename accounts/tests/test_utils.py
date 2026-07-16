"""accounts.utils uchun unit testlar."""

import pytest
from django.core import mail

from accounts.utils import send_email_code, send_phone_code

pytestmark = pytest.mark.unit


def test_send_email_code_xat_yuboradi():
    send_email_code("user@example.com", "5678")

    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["user@example.com"]
    assert "5678" in mail.outbox[0].body


def test_send_phone_code_kodni_chiqaradi(capsys):
    send_phone_code("+998901234567", "4321")

    chiqish = capsys.readouterr().out

    assert "+998901234567" in chiqish
    assert "4321" in chiqish
