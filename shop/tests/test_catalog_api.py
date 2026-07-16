from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework import status

from shop.models import Product
from shop.tests.factories import (
    BrandFactory,
    CategoryFactory,
    ProductAttributeFactory,
    ProductFactory,
    ReviewFactory,
    SellerProfileFactory,
)

pytestmark = [pytest.mark.django_db, pytest.mark.api]


class TestCategoryAPI:
    def test_royxatni_hamma_kora_oladi(self, api_client):
        CategoryFactory.create_batch(3)

        response = api_client.get(reverse("categories-list"))

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 3

    def test_faqat_faol_kategoriyalar_korinadi(self, api_client):
        CategoryFactory(name="Faol", is_active=True)
        CategoryFactory(name="Nofaol", is_active=False)

        response = api_client.get(reverse("categories-list"))

        names = [item["name"] for item in response.data]
        assert names == ["Faol"]

    def test_slug_boyicha_bitta_kategoriya(self, api_client, category):
        response = api_client.get(
            reverse("categories-detail", kwargs={"slug": category.slug})
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["name"] == category.name

    def test_nofaol_kategoriya_404(self, api_client):
        category = CategoryFactory(is_active=False)

        response = api_client.get(
            reverse("categories-detail", kwargs={"slug": category.slug})
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_ochiq_endpoint_yaratishga_ruxsat_bermaydi(self, admin_client):
        response = admin_client.post(reverse("categories-list"), {"name": "Yangi"})

        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


class TestBrandAPI:
    def test_royxat_va_faol_filtri(self, api_client):
        BrandFactory(name="Faol brend", is_active=True)
        BrandFactory(name="Nofaol brend", is_active=False)

        response = api_client.get(reverse("brands-list"))

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1

    def test_slug_boyicha_detail(self, api_client, brand):
        response = api_client.get(reverse("brands-detail", kwargs={"slug": brand.slug}))

        assert response.status_code == status.HTTP_200_OK
        assert response.data["slug"] == brand.slug


class TestProductListAPI:
    def test_faqat_active_mahsulotlar(self, api_client, category):
        ProductFactory(status=Product.ACTIVE, category=category)
        ProductFactory(status=Product.DRAFT, category=category)
        ProductFactory(status=Product.INACTIVE, category=category)

        response = api_client.get(reverse("products-list"))

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1

    def test_avtorizatsiyasiz_korish_mumkin(self, api_client, product):
        response = api_client.get(reverse("products-list"))

        assert response.status_code == status.HTTP_200_OK

    def test_serializer_maydonlari(self, api_client, product):
        response = api_client.get(reverse("products-list"))
        data = response.data[0]

        assert data["title"] == product.title
        assert data["final_price"] == "100000.00"
        assert data["category"]["name"] == product.category.name
        assert data["brand"]["name"] == product.brand.name
        assert "description" not in data

    @pytest.mark.parametrize(
        "search_term, topiladi",
        [
            ("Maxsus", True),
            ("maxsus", True),
            ("tavsif", True),
            ("SKU-SEARCH", True),
            ("umuman-yoq", False),
        ],
    )
    def test_search_filtri(self, api_client, search_term, topiladi):
        ProductFactory(
            title="Maxsus mahsulot",
            description="Bu maxsus tavsif",
            sku="SKU-SEARCH",
        )

        response = api_client.get(reverse("products-list"), {"search": search_term})

        assert len(response.data) == (1 if topiladi else 0)

    def test_category_filtri(self, api_client):
        target = CategoryFactory(name="Telefonlar")
        ProductFactory(category=target)
        ProductFactory(category=CategoryFactory(name="Kitoblar"))

        response = api_client.get(reverse("products-list"), {"category": target.slug})

        assert len(response.data) == 1
        assert response.data[0]["category"]["slug"] == target.slug

    def test_brand_filtri(self, api_client):
        target = BrandFactory(name="Sony")
        ProductFactory(brand=target)
        ProductFactory(brand=BrandFactory(name="LG"))

        response = api_client.get(reverse("products-list"), {"brand": target.slug})

        assert len(response.data) == 1

    def test_seller_filtri(self, api_client, seller, other_seller):
        profile = SellerProfileFactory(user=seller, shop_name="Mening Dokonim")
        SellerProfileFactory(user=other_seller)
        ProductFactory(seller=seller)
        ProductFactory(seller=other_seller)

        response = api_client.get(
            reverse("products-list"),
            {"seller": profile.shop_slug},
        )

        assert len(response.data) == 1

    def test_narx_oraligi_filtri(self, api_client):
        ProductFactory(price=Decimal("50.00"))
        ProductFactory(price=Decimal("150.00"))
        ProductFactory(price=Decimal("250.00"))

        response = api_client.get(
            reverse("products-list"),
            {"min_price": "100", "max_price": "200"},
        )

        assert len(response.data) == 1
        assert response.data[0]["price"] == "150.00"

    @pytest.mark.parametrize("qiymat", ["true", "1", "yes"])
    def test_featured_filtri(self, api_client, qiymat):
        ProductFactory(is_featured=True)
        ProductFactory(is_featured=False)

        response = api_client.get(reverse("products-list"), {"featured": qiymat})

        assert len(response.data) == 1

    def test_featured_false_bolsa_hammasi_qaytadi(self, api_client):
        ProductFactory(is_featured=True)
        ProductFactory(is_featured=False)

        response = api_client.get(reverse("products-list"), {"featured": "false"})

        assert len(response.data) == 2

    def test_filtrlar_birgalikda_ishlaydi(self, api_client):
        category = CategoryFactory(name="Maqsad")
        ProductFactory(category=category, price=Decimal("100.00"), title="Kerakli")
        ProductFactory(category=category, price=Decimal("900.00"))
        ProductFactory(price=Decimal("100.00"))

        response = api_client.get(
            reverse("products-list"),
            {"category": category.slug, "max_price": "500"},
        )

        assert len(response.data) == 1
        assert response.data[0]["title"] == "Kerakli"


class TestProductDetailAPI:
    def test_slug_boyicha_detail(self, api_client, product):
        ProductAttributeFactory(product=product, name="Rang", value="Qora")

        response = api_client.get(
            reverse("products-detail", kwargs={"slug": product.slug})
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["description"] == product.description
        assert response.data["attributes"][0]["name"] == "Rang"
        assert "views_count" in response.data

    def test_korishlar_soni_oshadi(self, api_client, product):
        assert product.views_count == 0

        api_client.get(reverse("products-detail", kwargs={"slug": product.slug}))
        api_client.get(reverse("products-detail", kwargs={"slug": product.slug}))

        product.refresh_from_db()
        assert product.views_count == 2

    def test_reyting_va_izohlar_soni(self, api_client, product):
        ReviewFactory(product=product, rating=5)
        ReviewFactory(product=product, rating=3)

        response = api_client.get(
            reverse("products-detail", kwargs={"slug": product.slug})
        )

        assert response.data["average_rating"] == 4.0
        assert response.data["reviews_count"] == 2

    def test_active_bolmagan_mahsulot_404(self, api_client):
        product = ProductFactory(status=Product.DRAFT)

        response = api_client.get(
            reverse("products-detail", kwargs={"slug": product.slug})
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_mavjud_bolmagan_slug_404(self, api_client):
        response = api_client.get(
            reverse("products-detail", kwargs={"slug": "yoq-mahsulot"})
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
