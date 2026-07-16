import pytest
from rest_framework.test import APIRequestFactory

from accounts.models import ADMIN, ORDINARY_USER, SELLER
from shop.permissions import IsOwnerOrReadOnly, IsProductSellerOrAdmin, IsSellerOrAdmin
from shop.tests.factories import ProductFactory, ReviewFactory

pytestmark = [pytest.mark.django_db, pytest.mark.unit]


@pytest.fixture
def factory():
    return APIRequestFactory()


class TestIsSellerOrAdmin:
    def _tekshir(self, factory, user):
        request = factory.get("/")
        request.user = user
        return IsSellerOrAdmin().has_permission(request, None)

    def test_sotuvchiga_ruxsat(self, factory, seller):
        assert self._tekshir(factory, seller) is True

    def test_admin_rolga_ruxsat(self, factory, user):
        user.user_role = ADMIN

        assert self._tekshir(factory, user) is True

    def test_staff_userga_ruxsat(self, factory, user):
        user.user_role = ORDINARY_USER
        user.is_staff = True

        assert self._tekshir(factory, user) is True

    def test_oddiy_user_rad_etiladi(self, factory, user):
        assert self._tekshir(factory, user) is False

    def test_anonim_rad_etiladi(self, factory):
        from django.contrib.auth.models import AnonymousUser

        assert self._tekshir(factory, AnonymousUser()) is False


class TestIsOwnerOrReadOnly:
    def test_oqish_hammaga_ruxsat(self, factory, user, other_user, product):
        review = ReviewFactory(product=product, user=other_user)
        request = factory.get("/")
        request.user = user

        assert IsOwnerOrReadOnly().has_object_permission(request, None, review) is True

    def test_egasi_ozgartira_oladi(self, factory, user, product):
        review = ReviewFactory(product=product, user=user)
        request = factory.patch("/")
        request.user = user

        assert IsOwnerOrReadOnly().has_object_permission(request, None, review) is True

    def test_begona_ozgartira_olmaydi(self, factory, user, other_user, product):
        review = ReviewFactory(product=product, user=other_user)
        request = factory.patch("/")
        request.user = user

        assert IsOwnerOrReadOnly().has_object_permission(request, None, review) is False

    def test_user_maydoni_yoq_obyekt(self, factory, user, product):
        request = factory.delete("/")
        request.user = user

        assert IsOwnerOrReadOnly().has_object_permission(request, None, product) is False


class TestIsProductSellerOrAdmin:
    def test_mahsulot_egasiga_ruxsat(self, factory, seller):
        product = ProductFactory(seller=seller)
        request = factory.patch("/")
        request.user = seller

        assert IsProductSellerOrAdmin().has_object_permission(request, None, product) is True

    def test_begona_sotuvchi_rad_etiladi(self, factory, seller, other_seller):
        product = ProductFactory(seller=other_seller)
        request = factory.patch("/")
        request.user = seller

        assert IsProductSellerOrAdmin().has_object_permission(request, None, product) is False

    def test_staff_userga_ruxsat(self, factory, admin_user, seller):
        product = ProductFactory(seller=seller)
        request = factory.patch("/")
        request.user = admin_user

        assert IsProductSellerOrAdmin().has_object_permission(request, None, product) is True
