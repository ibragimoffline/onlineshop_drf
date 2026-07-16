import factory
from django.contrib.auth import get_user_model

from accounts.models import (
    ORDINARY_USER,
    SELLER,
    VIA_EMAIL,
    DONE,
)

User = get_user_model()

TEST_PASSWORD = "StrongPass123!"


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    username = factory.Sequence(lambda number: f"user_{number}")
    email = factory.Sequence(lambda number: f"user{number}@example.com")
    auth_type = VIA_EMAIL
    auth_status = DONE
    user_role = ORDINARY_USER
    password = factory.django.Password(TEST_PASSWORD)


class SellerFactory(UserFactory):
    user_role = SELLER
