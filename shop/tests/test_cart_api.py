"""Savat (cart) API testlari."""

import uuid
from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework import status

from shop.models import Cart, CartItem, Product
from shop.tests.factories import CartItemFactory, ProductFactory

pytestmark = [pytest.mark.django_db, pytest.mark.api]


@pytest.fixture
def cart_url():
    return reverse("cart")


def item_url(item_id):
    return reverse("cart-item-detail", kwargs={"item_id": item_id})


class TestCartGet:
    def test_avtorizatsiyasiz_rad_etiladi(self, api_client, cart_url):
        response = api_client.get(cart_url)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_savat_yoq_bolsa_avtomatik_yaratiladi(self, auth_client, user, cart_url):
        assert not Cart.objects.filter(user=user).exists()

        response = auth_client.get(cart_url)

        assert response.status_code == status.HTTP_200_OK
        assert Cart.objects.filter(user=user).exists()
        assert response.data["items"] == []
        assert response.data["total_items"] == 0

    def test_savat_tarkibi_va_summasi(self, auth_client, user, cart_url):
        product = ProductFactory(price=Decimal("100.00"), stock=10)
        cart = Cart.objects.create(user=user)
        CartItemFactory(cart=cart, product=product, quantity=3)

        response = auth_client.get(cart_url)

        assert len(response.data["items"]) == 1
        assert response.data["total_items"] == 3
        assert response.data["total_price"] == "300.00"
        assert response.data["items"][0]["subtotal"] == "300.00"

    def test_faqat_oz_savatini_koradi(self, auth_client, other_user, cart_url):
        boshqa_savat = Cart.objects.create(user=other_user)
        CartItemFactory(cart=boshqa_savat)

        response = auth_client.get(cart_url)

        assert response.data["items"] == []


class TestCartAdd:
    def test_mahsulot_qoshish(self, auth_client, user, cart_url):
        product = ProductFactory(stock=10)

        response = auth_client.post(
            cart_url,
            {"product": str(product.id), "quantity": 2},
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["quantity"] == 2

        item = CartItem.objects.get(cart__user=user, product=product)
        assert item.quantity == 2

    def test_quantity_default_1(self, auth_client, cart_url):
        product = ProductFactory(stock=10)

        response = auth_client.post(cart_url, {"product": str(product.id)})

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["quantity"] == 1

    def test_takroran_qoshilsa_miqdor_qoshiladi(self, auth_client, user, cart_url):
        product = ProductFactory(stock=10)

        auth_client.post(cart_url, {"product": str(product.id), "quantity": 2})
        response = auth_client.post(cart_url, {"product": str(product.id), "quantity": 3})

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["quantity"] == 5
        assert CartItem.objects.filter(cart__user=user, product=product).count() == 1

    def test_ombordagidan_kop_miqdor_rad_etiladi(self, auth_client, cart_url):
        product = ProductFactory(stock=3)

        response = auth_client.post(
            cart_url,
            {"product": str(product.id), "quantity": 5},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "quantity" in response.data

    def test_takrorlashda_umumiy_miqdor_ombordan_oshsa_rad_etiladi(
        self, auth_client, cart_url
    ):
        product = ProductFactory(stock=5)
        auth_client.post(cart_url, {"product": str(product.id), "quantity": 3})

        response = auth_client.post(cart_url, {"product": str(product.id), "quantity": 3})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "quantity" in response.data

    def test_active_bolmagan_mahsulot_rad_etiladi(self, auth_client, cart_url):
        product = ProductFactory(status=Product.DRAFT, stock=10)

        response = auth_client.post(
            cart_url,
            {"product": str(product.id), "quantity": 1},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "product" in response.data

    def test_nol_miqdor_rad_etiladi(self, auth_client, cart_url):
        product = ProductFactory(stock=10)

        response = auth_client.post(
            cart_url,
            {"product": str(product.id), "quantity": 0},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_mavjud_bolmagan_mahsulot(self, auth_client, cart_url):
        response = auth_client.post(
            cart_url,
            {"product": str(uuid.uuid4()), "quantity": 1},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_avtorizatsiyasiz_rad_etiladi(self, api_client, cart_url, product):
        response = api_client.post(cart_url, {"product": str(product.id)})

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestCartClear:
    def test_savatni_tozalash(self, auth_client, user, cart_url):
        cart = Cart.objects.create(user=user)
        CartItemFactory.create_batch(3, cart=cart)

        response = auth_client.delete(cart_url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["success"] is True
        assert cart.items.count() == 0

    def test_boshqa_savatga_tegmaydi(self, auth_client, user, other_user, cart_url):
        cart = Cart.objects.create(user=user)
        CartItemFactory(cart=cart)
        boshqa_savat = Cart.objects.create(user=other_user)
        CartItemFactory(cart=boshqa_savat)

        auth_client.delete(cart_url)

        assert boshqa_savat.items.count() == 1

    def test_avtorizatsiyasiz_rad_etiladi(self, api_client, cart_url):
        response = api_client.delete(cart_url)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestCartItemUpdate:
    def test_miqdorni_ozgartirish(self, auth_client, user):
        cart = Cart.objects.create(user=user)
        item = CartItemFactory(cart=cart, product=ProductFactory(stock=10), quantity=1)

        response = auth_client.patch(item_url(item.id), {"quantity": 4})

        assert response.status_code == status.HTTP_200_OK
        assert response.data["quantity"] == 4

        item.refresh_from_db()
        assert item.quantity == 4

    def test_ombordan_kop_miqdor_rad_etiladi(self, auth_client, user):
        cart = Cart.objects.create(user=user)
        item = CartItemFactory(cart=cart, product=ProductFactory(stock=2), quantity=1)

        response = auth_client.patch(item_url(item.id), {"quantity": 5})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "quantity" in response.data

        item.refresh_from_db()
        assert item.quantity == 1

    def test_nol_miqdor_rad_etiladi(self, auth_client, user):
        cart = Cart.objects.create(user=user)
        item = CartItemFactory(cart=cart, quantity=1)

        response = auth_client.patch(item_url(item.id), {"quantity": 0})

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_boshqa_userning_itemi_404(self, auth_client, other_user):
        boshqa_savat = Cart.objects.create(user=other_user)
        item = CartItemFactory(cart=boshqa_savat, product=ProductFactory(stock=10))

        response = auth_client.patch(item_url(item.id), {"quantity": 2})

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_mavjud_bolmagan_item_404(self, auth_client):
        response = auth_client.patch(item_url(uuid.uuid4()), {"quantity": 2})

        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestCartItemDelete:
    def test_itemni_ochirish(self, auth_client, user):
        cart = Cart.objects.create(user=user)
        item = CartItemFactory(cart=cart)

        response = auth_client.delete(item_url(item.id))

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not CartItem.objects.filter(id=item.id).exists()

    def test_boshqa_userning_itemini_ochira_olmaydi(self, auth_client, other_user):
        boshqa_savat = Cart.objects.create(user=other_user)
        item = CartItemFactory(cart=boshqa_savat)

        response = auth_client.delete(item_url(item.id))

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert CartItem.objects.filter(id=item.id).exists()

    def test_mavjud_bolmagan_item_404(self, auth_client):
        response = auth_client.delete(item_url(uuid.uuid4()))

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_avtorizatsiyasiz_rad_etiladi(self, api_client, cart_item):
        response = api_client.delete(item_url(cart_item.id))

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
