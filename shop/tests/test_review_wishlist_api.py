import pytest
from django.urls import reverse
from rest_framework import status

from shop.models import Product, Review, WishlistItem
from shop.tests.factories import ProductFactory, ReviewFactory, WishlistItemFactory

pytestmark = [pytest.mark.django_db, pytest.mark.api]


class TestReviewAPI:
    @pytest.fixture
    def list_url(self):
        return reverse("reviews-list")

    def detail_url(self, review):
        return reverse("reviews-detail", kwargs={"pk": review.id})

    def test_izoh_yozish(self, auth_client, user, product, list_url):
        response = auth_client.post(
            list_url,
            {"product": str(product.id), "rating": 5, "comment": "Zo'r mahsulot"},
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["rating"] == 5

        review = Review.objects.get(product=product, user=user)
        assert review.comment == "Zo'r mahsulot"

    def test_bir_mahsulotga_ikkinchi_izoh_rad_etiladi(self, auth_client, user, product, list_url):
        ReviewFactory(product=product, user=user)

        response = auth_client.post(
            list_url,
            {"product": str(product.id), "rating": 4, "comment": "Yana bir izoh"},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_active_bolmagan_mahsulotga_izoh_yozilmaydi(self, auth_client, list_url):
        product = ProductFactory(status=Product.DRAFT)

        response = auth_client.post(
            list_url,
            {"product": str(product.id), "rating": 5, "comment": "Izoh"},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "product" in response.data

    @pytest.mark.parametrize("rating", [0, 6, -1])
    def test_notogri_reyting_rad_etiladi(self, auth_client, product, list_url, rating):
        response = auth_client.post(
            list_url,
            {"product": str(product.id), "rating": rating, "comment": "Izoh"},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "rating" in response.data

    def test_izohsiz_sorov_rad_etiladi(self, auth_client, product, list_url):
        response = auth_client.post(
            list_url,
            {"product": str(product.id), "rating": 5},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "comment" in response.data

    def test_royxat_faqat_faol_izohlar(self, auth_client, product, list_url):
        ReviewFactory(product=product, is_active=True)
        ReviewFactory(product=product, is_active=False)

        response = auth_client.get(list_url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1

    def test_mahsulot_boyicha_filtr(self, auth_client, list_url):
        target = ProductFactory()
        ReviewFactory(product=target)
        ReviewFactory(product=ProductFactory())

        response = auth_client.get(list_url, {"product": target.slug})

        assert len(response.data) == 1
        assert response.data[0]["product"] == target.id

    def test_oz_izohini_tahrirlash(self, auth_client, user, product):
        review = ReviewFactory(product=product, user=user, rating=3)

        response = auth_client.patch(self.detail_url(review), {"rating": 5})

        assert response.status_code == status.HTTP_200_OK

        review.refresh_from_db()
        assert review.rating == 5

    def test_boshqaning_izohini_tahrirlab_bolmaydi(self, auth_client, product, other_user):
        review = ReviewFactory(product=product, user=other_user, rating=3)

        response = auth_client.patch(self.detail_url(review), {"rating": 1})

        assert response.status_code == status.HTTP_404_NOT_FOUND

        review.refresh_from_db()
        assert review.rating == 3

    def test_oz_izohini_ochirish(self, auth_client, user, product):
        review = ReviewFactory(product=product, user=user)

        response = auth_client.delete(self.detail_url(review))

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not Review.objects.filter(id=review.id).exists()

    def test_boshqaning_izohini_ochirib_bolmaydi(self, auth_client, product, other_user):
        review = ReviewFactory(product=product, user=other_user)

        response = auth_client.delete(self.detail_url(review))

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert Review.objects.filter(id=review.id).exists()

    def test_user_avtomatik_biriktiriladi(self, auth_client, user, product, list_url):
        other = ProductFactory()

        auth_client.post(
            list_url,
            {"product": str(product.id), "rating": 5, "comment": "Izoh"},
        )

        assert Review.objects.get(product=product).user == user

    def test_avtorizatsiyasiz_rad_etiladi(self, api_client, list_url):
        response = api_client.get(list_url)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestWishlistAPI:
    @pytest.fixture
    def list_url(self):
        return reverse("wishlist-list")

    def detail_url(self, item):
        return reverse("wishlist-detail", kwargs={"pk": item.id})

    def test_sevimlilarga_qoshish(self, auth_client, user, product, list_url):
        response = auth_client.post(list_url, {"product": str(product.id)})

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["product_detail"]["title"] == product.title
        assert WishlistItem.objects.filter(user=user, product=product).exists()

    def test_takroran_qoshish_dublikat_yaratmaydi(self, auth_client, user, product, list_url):
        auth_client.post(list_url, {"product": str(product.id)})
        response = auth_client.post(list_url, {"product": str(product.id)})

        assert response.status_code == status.HTTP_201_CREATED
        assert WishlistItem.objects.filter(user=user, product=product).count() == 1

    def test_active_bolmagan_mahsulot_qoshilmaydi(self, auth_client, list_url):
        product = ProductFactory(status=Product.INACTIVE)

        response = auth_client.post(list_url, {"product": str(product.id)})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "product" in response.data

    def test_faqat_oz_sevimlilarini_koradi(self, auth_client, user, other_user, list_url):
        WishlistItemFactory(user=user)
        WishlistItemFactory(user=other_user)

        response = auth_client.get(list_url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1

    def test_sevimlilardan_ochirish(self, auth_client, user):
        item = WishlistItemFactory(user=user)

        response = auth_client.delete(self.detail_url(item))

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not WishlistItem.objects.filter(id=item.id).exists()

    def test_boshqaning_sevimlisini_ochirib_bolmaydi(self, auth_client, other_user):
        item = WishlistItemFactory(user=other_user)

        response = auth_client.delete(self.detail_url(item))

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_avtorizatsiyasiz_rad_etiladi(self, api_client, list_url):
        response = api_client.get(list_url)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
