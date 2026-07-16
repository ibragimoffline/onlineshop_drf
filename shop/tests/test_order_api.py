from decimal import Decimal
import pytest
from django.urls import reverse
from rest_framework import status

from shop.models import Cart, Order, OrderItem, Product
from shop.tests.factories import CartItemFactory, OrderFactory, OrderItemFactory, ProductFactory

pytestmark = [pytest.mark.django_db, pytest.mark.api]


ORDER_PAYLOAD = {
    "payment_method": Order.CARD,
    "full_name": "Ali Valiyev",
    "phone_number": "+998901234567",
    "city": "Toshkent",
    "address": "Chilonzor 5",
    "note": "Tezroq yetkazing",
}


@pytest.fixture
def list_url():
    return reverse("orders-list")


@pytest.fixture
def toldirilgan_savat(user):
    cart = Cart.objects.create(user=user)
    first = ProductFactory(price=Decimal("100.00"), stock=10)
    second = ProductFactory(price=Decimal("50.00"), stock=10)
    CartItemFactory(cart=cart, product=first, quantity=2)
    CartItemFactory(cart=cart, product=second, quantity=1)
    return cart


class TestOrderCreate:
    def test_savatdan_buyurtma_yaratish(self, auth_client, user, list_url, toldirilgan_savat):
        response = auth_client.post(list_url, ORDER_PAYLOAD)

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["total_price"] == "250.00"
        assert response.data["status"] == Order.PENDING
        assert len(response.data["items"]) == 2

        order = Order.objects.get(user=user)
        assert order.full_name == "Ali Valiyev"
        assert order.payment_method == Order.CARD

    def test_buyurtmadan_song_savat_tozalanadi(self, auth_client, list_url, toldirilgan_savat):
        auth_client.post(list_url, ORDER_PAYLOAD)

        assert toldirilgan_savat.items.count() == 0

    def test_ombor_qoldigi_kamayadi(self, auth_client, list_url, toldirilgan_savat):
        product = toldirilgan_savat.items.first().product
        eski_qoldiq = product.stock
        miqdor = toldirilgan_savat.items.first().quantity

        auth_client.post(list_url, ORDER_PAYLOAD)

        product.refresh_from_db()
        assert product.stock == eski_qoldiq - miqdor

    def test_qoldiq_tugasa_status_out_of_stock(self, auth_client, user, list_url):
        cart = Cart.objects.create(user=user)
        product = ProductFactory(stock=3)
        CartItemFactory(cart=cart, product=product, quantity=3)

        auth_client.post(list_url, ORDER_PAYLOAD)

        product.refresh_from_db()
        assert product.stock == 0
        assert product.status == Product.OUT_OF_STOCK

    def test_order_item_malumotlari_saqlanadi(self, auth_client, user, list_url):
        cart = Cart.objects.create(user=user)
        product = ProductFactory(
            title="Telefon",
            price=Decimal("500.00"),
            discount_price=Decimal("400.00"),
            stock=5,
        )
        CartItemFactory(cart=cart, product=product, quantity=2)

        auth_client.post(list_url, ORDER_PAYLOAD)

        item = OrderItem.objects.get(product=product)
        assert item.product_title == "Telefon"
        assert item.price == Decimal("400.00")
        assert item.seller == product.seller
        assert item.subtotal == Decimal("800.00")

    def test_bosh_savat_bilan_buyurtma_bermaydi(self, auth_client, user, list_url):
        Cart.objects.create(user=user)

        response = auth_client.post(list_url, ORDER_PAYLOAD)

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_savat_umuman_yoq_bolsa_xato(self, auth_client, list_url):
        response = auth_client.post(list_url, ORDER_PAYLOAD)

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_ombordagi_qoldiq_yetmasa_xato(self, auth_client, user, list_url):
        cart = Cart.objects.create(user=user)
        product = ProductFactory(stock=10)
        CartItemFactory(cart=cart, product=product, quantity=5)
        Product.objects.filter(pk=product.pk).update(stock=2)

        response = auth_client.post(list_url, ORDER_PAYLOAD)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert Order.objects.count() == 0
        assert cart.items.count() == 1

    def test_majburiy_maydonlar_tekshiriladi(self, auth_client, list_url, toldirilgan_savat):
        response = auth_client.post(list_url, {"payment_method": Order.CASH})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "full_name" in response.data

    def test_avtorizatsiyasiz_rad_etiladi(self, api_client, list_url):
        response = api_client.post(list_url, ORDER_PAYLOAD)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestOrderList:
    def test_faqat_oz_buyurtmalarini_koradi(self, auth_client, user, other_user, list_url):
        OrderFactory.create_batch(2, user=user)
        OrderFactory(user=other_user)

        response = auth_client.get(list_url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 2

    def test_detail_korish(self, auth_client, user):
        order = OrderFactory(user=user)
        OrderItemFactory(order=order)

        response = auth_client.get(reverse("orders-detail", kwargs={"pk": order.id}))

        assert response.status_code == status.HTTP_200_OK
        assert response.data["id"] == str(order.id)
        assert len(response.data["items"]) == 1

    def test_boshqa_userning_buyurtmasi_404(self, auth_client, other_user):
        order = OrderFactory(user=other_user)

        response = auth_client.get(reverse("orders-detail", kwargs={"pk": order.id}))

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_avtorizatsiyasiz_rad_etiladi(self, api_client, list_url):
        response = api_client.get(list_url)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestOrderCancel:
    def cancel_url(self, order):
        return reverse("orders-cancel", kwargs={"pk": order.id})

    def test_pending_buyurtmani_bekor_qilish(self, auth_client, user):
        order = OrderFactory(user=user, status=Order.PENDING)
        item = OrderItemFactory(order=order)

        response = auth_client.post(self.cancel_url(order))

        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == Order.CANCELLED

        order.refresh_from_db()
        item.refresh_from_db()
        assert order.status == Order.CANCELLED
        assert item.status == OrderItem.CANCELLED

    def test_paid_buyurtmani_bekor_qilish_mumkin(self, auth_client, user):
        order = OrderFactory(user=user, status=Order.PAID)

        response = auth_client.post(self.cancel_url(order))

        assert response.status_code == status.HTTP_200_OK

    @pytest.mark.parametrize(
        "holat",
        [Order.SHIPPED, Order.DELIVERED, Order.CANCELLED],
    )
    def test_bekor_qilib_bolmaydigan_holatlar(self, auth_client, user, holat):
        order = OrderFactory(user=user, status=holat)

        response = auth_client.post(self.cancel_url(order))

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "detail" in response.data

    def test_boshqa_userning_buyurtmasini_bekor_qila_olmaydi(self, auth_client, other_user):
        order = OrderFactory(user=other_user, status=Order.PENDING)

        response = auth_client.post(self.cancel_url(order))

        assert response.status_code == status.HTTP_404_NOT_FOUND

        order.refresh_from_db()
        assert order.status == Order.PENDING

    def test_avtorizatsiyasiz_rad_etiladi(self, api_client, order):
        response = api_client.post(self.cancel_url(order))

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
