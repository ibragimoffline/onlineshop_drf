from decimal import Decimal
import pytest
from django.urls import reverse
from rest_framework import status

from shop.models import OrderItem, Product, SellerProfile
from shop.tests.factories import (
    BrandFactory,
    CategoryFactory,
    OrderItemFactory,
    ProductFactory,
    SellerProfileFactory,
)

pytestmark = [pytest.mark.django_db, pytest.mark.api]


class TestSellerProfileAPI:
    @pytest.fixture
    def list_url(self):
        return reverse("seller-profile-list")

    def test_profil_yaratish(self, seller_client, seller, list_url):
        response = seller_client.post(
            list_url,
            {
                "shop_name": "Yangi Dokon",
                "description": "Tavsif",
                "address": "Toshkent",
                "phone_number": "+998901234567",
            },
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["shop_slug"] == "yangi-dokon"

        profile = SellerProfile.objects.get(user=seller)
        assert profile.shop_name == "Yangi Dokon"

    def test_is_verified_readonly(self, seller_client, list_url):
        response = seller_client.post(
            list_url,
            {"shop_name": "Dokon", "is_verified": True},
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["is_verified"] is False

    def test_faqat_oz_profilini_koradi(self, seller_client, seller, other_seller, list_url):
        SellerProfileFactory(user=seller)
        SellerProfileFactory(user=other_seller)

        response = seller_client.get(list_url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1

    def test_admin_hamma_profilni_koradi(self, admin_client, seller, other_seller, list_url):
        SellerProfileFactory(user=seller)
        SellerProfileFactory(user=other_seller)

        response = admin_client.get(list_url)

        assert len(response.data) == 2

    def test_oddiy_user_rad_etiladi(self, auth_client, list_url):
        response = auth_client.get(list_url)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_avtorizatsiyasiz_rad_etiladi(self, api_client, list_url):
        response = api_client.get(list_url)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_profilni_yangilash(self, seller_client, seller):
        profile = SellerProfileFactory(user=seller)

        response = seller_client.patch(
            reverse("seller-profile-detail", kwargs={"pk": profile.id}),
            {"shop_name": "Ozgargan Dokon"},
        )

        assert response.status_code == status.HTTP_200_OK

        profile.refresh_from_db()
        assert profile.shop_name == "Ozgargan Dokon"

    def test_boshqaning_profilini_yangilay_olmaydi(self, seller_client, other_seller):
        profile = SellerProfileFactory(user=other_seller)

        response = seller_client.patch(
            reverse("seller-profile-detail", kwargs={"pk": profile.id}),
            {"shop_name": "Buzildi"},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestSellerProductAPI:
    @pytest.fixture
    def list_url(self):
        return reverse("seller-products-list")

    def detail_url(self, product):
        return reverse("seller-products-detail", kwargs={"slug": product.slug})

    @pytest.fixture
    def payload(self, category, brand):
        return {
            "category": str(category.id),
            "brand": str(brand.id),
            "title": "Yangi mahsulot",
            "description": "Tavsif",
            "sku": "SKU-NEW-1",
            "price": "250000.00",
            "stock": 7,
            "status": Product.ACTIVE,
        }

    def test_mahsulot_yaratish(self, seller_client, seller, list_url, payload):
        response = seller_client.post(list_url, payload, format="json")

        assert response.status_code == status.HTTP_201_CREATED

        product = Product.objects.get(sku="SKU-NEW-1")
        assert product.seller == seller
        assert product.slug == "yangi-mahsulot"
        assert product.price == Decimal("250000.00")

    def test_rasm_va_atributlar_bilan_yaratish(self, seller_client, list_url, payload):
        payload["attributes"] = [
            {"name": "Rang", "value": "Qora"},
            {"name": "Hajm", "value": "128GB"},
        ]

        response = seller_client.post(list_url, payload, format="json")

        assert response.status_code == status.HTTP_201_CREATED

        product = Product.objects.get(sku="SKU-NEW-1")
        assert product.attributes.count() == 2

    def test_seller_sorovdan_olinadi(self, seller_client, seller, other_seller, list_url, payload):
        payload["seller"] = str(other_seller.id)

        seller_client.post(list_url, payload, format="json")

        assert Product.objects.get(sku="SKU-NEW-1").seller == seller

    def test_sku_takrorlansa_xato(self, seller_client, list_url, payload):
        ProductFactory(sku="SKU-NEW-1")

        response = seller_client.post(list_url, payload, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "sku" in response.data

    def test_majburiy_maydonlar(self, seller_client, list_url):
        response = seller_client.post(list_url, {"title": "Faqat sarlavha"}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "category" in response.data

    def test_faqat_oz_mahsulotlarini_koradi(self, seller_client, seller, other_seller, list_url):
        ProductFactory(seller=seller)
        ProductFactory(seller=other_seller)

        response = seller_client.get(list_url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1

    def test_barcha_statusdagi_mahsulotlar_korinadi(self, seller_client, seller, list_url):
        ProductFactory(seller=seller, status=Product.DRAFT)
        ProductFactory(seller=seller, status=Product.ACTIVE)

        response = seller_client.get(list_url)

        assert len(response.data) == 2

    def test_admin_hamma_mahsulotni_koradi(self, admin_client, seller, other_seller, list_url):
        ProductFactory(seller=seller)
        ProductFactory(seller=other_seller)

        response = admin_client.get(list_url)

        assert len(response.data) == 2

    def test_oz_mahsulotini_yangilash(self, seller_client, seller):
        product = ProductFactory(seller=seller, stock=5)

        response = seller_client.patch(
            self.detail_url(product),
            {"stock": 20, "price": "999.99"},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK

        product.refresh_from_db()
        assert product.stock == 20
        assert product.price == Decimal("999.99")

    def test_atributlarni_yangilash_eskisini_almashtiradi(self, seller_client, seller):
        product = ProductFactory(seller=seller)

        seller_client.patch(
            self.detail_url(product),
            {"attributes": [{"name": "Yangi", "value": "Qiymat"}]},
            format="json",
        )

        assert product.attributes.count() == 1
        assert product.attributes.first().name == "Yangi"

    def test_boshqaning_mahsulotini_yangilay_olmaydi(self, seller_client, other_seller):
        product = ProductFactory(seller=other_seller, stock=5)

        response = seller_client.patch(
            self.detail_url(product),
            {"stock": 99},
            format="json",
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

        product.refresh_from_db()
        assert product.stock == 5

    def test_oz_mahsulotini_ochirish(self, seller_client, seller):
        product = ProductFactory(seller=seller)

        response = seller_client.delete(self.detail_url(product))

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not Product.objects.filter(id=product.id).exists()

    def test_admin_boshqaning_mahsulotini_yangilay_oladi(self, admin_client, seller):
        product = ProductFactory(seller=seller, stock=5)

        response = admin_client.patch(
            self.detail_url(product),
            {"stock": 50},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK

        product.refresh_from_db()
        assert product.stock == 50

    def test_oddiy_user_rad_etiladi(self, auth_client, list_url, payload):
        response = auth_client.post(list_url, payload, format="json")

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_avtorizatsiyasiz_rad_etiladi(self, api_client, list_url):
        response = api_client.get(list_url)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestSellerOrderItemAPI:
    @pytest.fixture
    def list_url(self):
        return reverse("seller-order-items-list")

    def status_url(self, item):
        return reverse("seller-order-items-status", kwargs={"pk": item.id})

    def test_faqat_oz_sotuvlarini_koradi(self, seller_client, seller, other_seller, list_url):
        OrderItemFactory(product=ProductFactory(seller=seller), seller=seller)
        OrderItemFactory(product=ProductFactory(seller=other_seller), seller=other_seller)

        response = seller_client.get(list_url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1

    def test_admin_hamma_sotuvni_koradi(self, admin_client, seller, other_seller, list_url):
        OrderItemFactory(seller=seller, product=ProductFactory(seller=seller))
        OrderItemFactory(seller=other_seller, product=ProductFactory(seller=other_seller))

        response = admin_client.get(list_url)

        assert len(response.data) == 2

    def test_status_boyicha_filtr(self, seller_client, seller, list_url):
        OrderItemFactory(seller=seller, status=OrderItem.PENDING)
        OrderItemFactory(seller=seller, status=OrderItem.SHIPPED)

        response = seller_client.get(list_url, {"status": OrderItem.SHIPPED})

        assert len(response.data) == 1
        assert response.data[0]["status"] == OrderItem.SHIPPED

    def test_yetkazish_malumotlari_korinadi(self, seller_client, seller, order):
        item = OrderItemFactory(order=order, seller=seller)

        response = seller_client.get(
            reverse("seller-order-items-detail", kwargs={"pk": item.id})
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["shipping"]["full_name"] == order.full_name
        assert response.data["shipping"]["city"] == order.city
        assert response.data["buyer"] == str(order.user)

    def test_statusni_ozgartirish(self, seller_client, seller):
        item = OrderItemFactory(seller=seller, status=OrderItem.PENDING)

        response = seller_client.patch(
            self.status_url(item),
            {"status": OrderItem.ACCEPTED},
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == OrderItem.ACCEPTED

        item.refresh_from_db()
        assert item.status == OrderItem.ACCEPTED

    def test_notogri_status_rad_etiladi(self, seller_client, seller):
        item = OrderItemFactory(seller=seller, status=OrderItem.PENDING)

        response = seller_client.patch(self.status_url(item), {"status": "notogri"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "status" in response.data

        item.refresh_from_db()
        assert item.status == OrderItem.PENDING

    def test_bosh_status_rad_etiladi(self, seller_client, seller):
        item = OrderItemFactory(seller=seller)

        response = seller_client.patch(self.status_url(item), {})

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_boshqaning_sotuvini_ozgartira_olmaydi(self, seller_client, other_seller):
        item = OrderItemFactory(seller=other_seller, status=OrderItem.PENDING)

        response = seller_client.patch(
            self.status_url(item),
            {"status": OrderItem.CANCELLED},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_oddiy_user_rad_etiladi(self, auth_client, list_url):
        response = auth_client.get(list_url)

        assert response.status_code == status.HTTP_403_FORBIDDEN


class TestAdminCatalogAPI:
    def test_admin_kategoriya_yaratadi(self, admin_client):
        response = admin_client.post(
            reverse("admin-categories-list"),
            {"name": "Yangi kategoriya"},
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["slug"] == "yangi-kategoriya"

    def test_admin_nofaol_kategoriyalarni_ham_koradi(self, admin_client):
        CategoryFactory(is_active=False)

        response = admin_client.get(reverse("admin-categories-list"))

        assert len(response.data) == 1

    def test_admin_kategoriyani_yangilaydi(self, admin_client, category):
        response = admin_client.patch(
            reverse("admin-categories-detail", kwargs={"slug": category.slug}),
            {"is_active": False},
        )

        assert response.status_code == status.HTTP_200_OK

        category.refresh_from_db()
        assert category.is_active is False

    def test_admin_kategoriyani_ochiradi(self, admin_client, category):
        response = admin_client.delete(
            reverse("admin-categories-detail", kwargs={"slug": category.slug})
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT

    def test_admin_brend_yaratadi(self, admin_client):
        response = admin_client.post(reverse("admin-brands-list"), {"name": "Yangi brend"})

        assert response.status_code == status.HTTP_201_CREATED

    def test_sotuvchi_admin_endpointga_kira_olmaydi(self, seller_client):
        response = seller_client.post(
            reverse("admin-categories-list"),
            {"name": "Ruxsatsiz"},
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_oddiy_user_rad_etiladi(self, auth_client):
        response = auth_client.get(reverse("admin-brands-list"))

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_avtorizatsiyasiz_rad_etiladi(self, api_client):
        response = api_client.get(reverse("admin-categories-list"))

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
