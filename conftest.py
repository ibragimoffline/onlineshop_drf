"""Butun loyiha uchun umumiy pytest fixture'lari."""

import io

import pytest
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from accounts.tests.factories import SellerFactory, UserFactory
from shop.tests.factories import (
    BrandFactory,
    CartFactory,
    CartItemFactory,
    CategoryFactory,
    OrderFactory,
    OrderItemFactory,
    ProductFactory,
    ReviewFactory,
    SellerProfileFactory,
)


@pytest.fixture(autouse=True, scope="session")
def fast_password_hashing():
    """Testlarni tezlashtirish uchun sekin PBKDF2 o'rniga MD5 hasher."""
    from django.test import override_settings

    with override_settings(
        PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"]
    ):
        yield


def make_image(name="test.jpg", size=(50, 50), color="red"):
    """Testlar uchun xotirada rasm fayl yaratadi."""
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format="JPEG")
    buffer.seek(0)
    return SimpleUploadedFile(name, buffer.read(), content_type="image/jpeg")


def authenticate(client, user):
    """Berilgan user nomidan JWT access token bilan clientni sozlaydi."""
    token = user.token()["access_token"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


# --- Client fixture'lari -------------------------------------------------


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user(db):
    return UserFactory()


@pytest.fixture
def other_user(db):
    return UserFactory()


@pytest.fixture
def seller(db):
    return SellerFactory()


@pytest.fixture
def other_seller(db):
    return SellerFactory()


@pytest.fixture
def admin_user(db):
    return UserFactory(is_staff=True, is_superuser=True, user_role="admin")


@pytest.fixture
def auth_client(api_client, user):
    return authenticate(api_client, user)


@pytest.fixture
def seller_client(api_client, seller):
    return authenticate(api_client, seller)


@pytest.fixture
def admin_client(api_client, admin_user):
    return authenticate(api_client, admin_user)


# --- Shop model fixture'lari ---------------------------------------------


@pytest.fixture
def category(db):
    return CategoryFactory()


@pytest.fixture
def brand(db):
    return BrandFactory()


@pytest.fixture
def seller_profile(db, seller):
    return SellerProfileFactory(user=seller)


@pytest.fixture
def product(db, seller, category, brand):
    return ProductFactory(seller=seller, category=category, brand=brand)


@pytest.fixture
def cart(db, user):
    return CartFactory(user=user)


@pytest.fixture
def cart_item(db, cart, product):
    return CartItemFactory(cart=cart, product=product)


@pytest.fixture
def review(db, product, user):
    return ReviewFactory(product=product, user=user)


@pytest.fixture
def order(db, user):
    return OrderFactory(user=user)


@pytest.fixture
def order_item(db, order, product):
    return OrderItemFactory(order=order, product=product, seller=product.seller)
