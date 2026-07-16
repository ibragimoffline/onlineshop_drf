from decimal import Decimal

import pytest
from django.db import IntegrityError

from shop.models import Category, Order, Product
from shop.tests.factories import (
    BrandFactory,
    CartItemFactory,
    CategoryFactory,
    OrderFactory,
    OrderItemFactory,
    ProductFactory,
    ReviewFactory,
    SellerProfileFactory,
    WishlistItemFactory,
)

pytestmark = [pytest.mark.django_db, pytest.mark.unit]


class TestCategory:
    def test_str_metodi(self):
        category = CategoryFactory(name="Elektronika")

        assert str(category) == "Elektronika"

    def test_slug_avtomatik_yaratiladi(self):
        category = CategoryFactory(name="Maishiy Texnika")

        assert category.slug == "maishiy-texnika"

    def test_bir_xil_slug_hosil_qiluvchi_nomlar_farqlanadi(self):
        CategoryFactory(name="Telefon")
        second = CategoryFactory(name="Telefon!")

        assert second.slug == "telefon-2"

    def test_berilgan_slug_ozgarmaydi(self):
        category = CategoryFactory(name="Kitoblar", slug="maxsus-slug")

        assert category.slug == "maxsus-slug"

    def test_nom_unique(self):
        CategoryFactory(name="Unikal")

        with pytest.raises(IntegrityError):
            CategoryFactory(name="Unikal")

    def test_parent_bilan_ierarxiya(self):
        parent = CategoryFactory(name="Texnika")
        child = CategoryFactory(name="Noutbuk", parent=parent)

        assert child.parent == parent
        assert parent.children.count() == 1

    def test_parent_ochirilsa_child_qoladi(self):
        parent = CategoryFactory()
        child = CategoryFactory(parent=parent)

        parent.delete()
        child.refresh_from_db()

        assert child.parent is None

    def test_nom_boyicha_tartiblanadi(self):
        CategoryFactory(name="Zebra")
        CategoryFactory(name="Alfa")

        names = list(Category.objects.values_list("name", flat=True))

        assert names == sorted(names)


class TestBrand:
    def test_str_va_slug(self):
        brand = BrandFactory(name="Apple Inc")

        assert str(brand) == "Apple Inc"
        assert brand.slug == "apple-inc"

    def test_slug_takrorlanmaydi(self):
        BrandFactory(name="Samsung")
        second = BrandFactory(name="Samsung?")

        assert second.slug == "samsung-2"

    def test_nom_unique(self):
        BrandFactory(name="Nokia")

        with pytest.raises(IntegrityError):
            BrandFactory(name="Nokia")


class TestSellerProfile:
    def test_str_va_shop_slug(self):
        profile = SellerProfileFactory(shop_name="Mega Shop")

        assert str(profile) == "Mega Shop"
        assert profile.shop_slug == "mega-shop"

    def test_bir_xil_shop_name_uchun_slug_farqlanadi(self):
        SellerProfileFactory(shop_name="Baraka")
        second = SellerProfileFactory(shop_name="Baraka")

        assert second.shop_slug == "baraka-2"

    def test_user_bilan_one_to_one(self, seller):
        profile = SellerProfileFactory(user=seller)

        assert seller.seller_profile == profile

    def test_bitta_user_uchun_ikkita_profil_bolmaydi(self, seller):
        SellerProfileFactory(user=seller)

        with pytest.raises(IntegrityError):
            SellerProfileFactory(user=seller)


class TestProduct:
    def test_str_va_slug(self):
        product = ProductFactory(title="Iphone 15 Pro")

        assert str(product) == "Iphone 15 Pro"
        assert product.slug == "iphone-15-pro"

    def test_bir_xil_slug_hosil_qiluvchi_sarlavhalar_farqlanadi(self):
        ProductFactory(title="Telefon")
        second = ProductFactory(title="Telefon!")
        third = ProductFactory(title="Telefon?")

        assert second.slug == "telefon-2"
        assert third.slug == "telefon-3"

    def test_final_price_chegirmasiz(self):
        product = ProductFactory(price=Decimal("500.00"), discount_price=None)

        assert product.final_price == Decimal("500.00")

    def test_final_price_chegirma_bilan(self):
        product = ProductFactory(price=Decimal("500.00"), discount_price=Decimal("400.00"))

        assert product.final_price == Decimal("400.00")

    def test_stock_nol_bolsa_status_out_of_stock(self):
        product = ProductFactory(stock=0, status=Product.ACTIVE)

        assert product.status == Product.OUT_OF_STOCK

    def test_stock_nol_lekin_draft_bolsa_status_ozgarmaydi(self):
        product = ProductFactory(stock=0, status=Product.DRAFT)

        assert product.status == Product.DRAFT

    def test_stock_bor_bolsa_active_qoladi(self):
        product = ProductFactory(stock=5, status=Product.ACTIVE)

        assert product.status == Product.ACTIVE

    def test_average_rating_izohsiz_nol(self, product):
        assert product.average_rating == 0

    def test_average_rating_hisoblanadi(self, product):
        ReviewFactory(product=product, rating=5)
        ReviewFactory(product=product, rating=4)

        assert product.average_rating == 4.5

    def test_reviews_count(self, product):
        ReviewFactory(product=product)
        ReviewFactory(product=product)

        assert product.reviews_count == 2

    def test_sku_unique(self):
        ProductFactory(sku="SKU-UNIQ")

        with pytest.raises(IntegrityError):
            ProductFactory(sku="SKU-UNIQ")

    def test_yangidan_eskiga_tartiblanadi(self, seller):
        first = ProductFactory(seller=seller)
        second = ProductFactory(seller=seller)

        products = list(Product.objects.filter(seller=seller))

        assert products == [second, first]


class TestReview:
    def test_str_metodi(self, product):
        review = ReviewFactory(product=product, rating=4)

        assert str(review) == f"{product.title} - 4"

    def test_bir_user_bir_mahsulotga_bitta_izoh(self, product, user):
        ReviewFactory(product=product, user=user)

        with pytest.raises(IntegrityError):
            ReviewFactory(product=product, user=user)

    def test_har_xil_userlar_izoh_yoza_oladi(self, product, user, other_user):
        ReviewFactory(product=product, user=user)
        ReviewFactory(product=product, user=other_user)

        assert product.reviews.count() == 2


class TestWishlistItem:
    def test_str_metodi(self, user, product):
        item = WishlistItemFactory(user=user, product=product)

        assert str(item) == f"{user} -> {product}"

    def test_takrorlanmaydi(self, user, product):
        WishlistItemFactory(user=user, product=product)

        with pytest.raises(IntegrityError):
            WishlistItemFactory(user=user, product=product)


class TestCart:
    def test_str_metodi(self, cart, user):
        assert str(cart) == f"Cart of {user}"

    def test_bosh_savat_summasi_nol(self, cart):
        assert cart.total_price == 0
        assert cart.total_items == 0

    def test_total_price_hisoblanadi(self, cart, category):
        first = ProductFactory(price=Decimal("100.00"), category=category)
        second = ProductFactory(price=Decimal("50.00"), category=category)
        CartItemFactory(cart=cart, product=first, quantity=2)
        CartItemFactory(cart=cart, product=second, quantity=3)

        assert cart.total_price == Decimal("350.00")
        assert cart.total_items == 5

    def test_total_price_chegirmani_hisobga_oladi(self, cart):
        product = ProductFactory(price=Decimal("100.00"), discount_price=Decimal("80.00"))
        CartItemFactory(cart=cart, product=product, quantity=2)

        assert cart.total_price == Decimal("160.00")


class TestCartItem:
    def test_str_va_subtotal(self, cart):
        product = ProductFactory(title="Kitob", price=Decimal("25.00"))
        item = CartItemFactory(cart=cart, product=product, quantity=4)

        assert str(item) == "Kitob x 4"
        assert item.subtotal == Decimal("100.00")

    def test_bir_mahsulot_savatda_bir_marta(self, cart, product):
        CartItemFactory(cart=cart, product=product)

        with pytest.raises(IntegrityError):
            CartItemFactory(cart=cart, product=product)


class TestOrder:
    def test_str_metodi(self, user):
        order = OrderFactory(user=user)

        assert str(order) == f"Order {order.id} - {user}"

    def test_default_qiymatlar(self, user):
        order = OrderFactory(user=user)

        assert order.status == Order.PENDING
        assert order.payment_method == Order.CASH
        assert order.is_paid is False


class TestOrderItem:
    def test_str_va_subtotal(self, order):
        product = ProductFactory(title="Stul")
        item = OrderItemFactory(
            order=order,
            product=product,
            product_title="Stul",
            price=Decimal("150.00"),
            quantity=3,
        )

        assert str(item) == "Stul x 3"
        assert item.subtotal == Decimal("450.00")

    def test_seller_mahsulot_sotuvchisidan_olinadi(self, order, product):
        item = OrderItemFactory(order=order, product=product)

        assert item.seller == product.seller
