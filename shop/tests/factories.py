from decimal import Decimal

import factory

from accounts.tests.factories import SellerFactory, UserFactory
from shop.models import (
    Brand,
    Cart,
    CartItem,
    Category,
    Order,
    OrderItem,
    Product,
    ProductAttribute,
    ProductImage,
    Review,
    SellerProfile,
    WishlistItem,
)


class CategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Category

    name = factory.Sequence(lambda number: f"Category {number}")


class BrandFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Brand

    name = factory.Sequence(lambda number: f"Brand {number}")


class SellerProfileFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = SellerProfile

    user = factory.SubFactory(SellerFactory)
    shop_name = factory.Sequence(lambda number: f"Shop {number}")
    description = "Test seller shop"
    address = "Tashkent"
    phone_number = "+998901234567"
    is_verified = True


class ProductFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Product

    seller = factory.SubFactory(SellerFactory)
    category = factory.SubFactory(CategoryFactory)
    brand = factory.SubFactory(BrandFactory)
    title = factory.Sequence(lambda number: f"Product {number}")
    description = "Test product description"
    sku = factory.Sequence(lambda number: f"SKU-{number:05d}")
    price = Decimal("100000.00")
    discount_price = None
    stock = 10
    status = Product.ACTIVE


class ProductImageFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ProductImage

    product = factory.SubFactory(ProductFactory)
    image = factory.django.ImageField(filename="gallery.jpg")
    alt_text = "Product image"
    sort_order = 0


class ProductAttributeFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ProductAttribute

    product = factory.SubFactory(ProductFactory)
    name = factory.Sequence(lambda number: f"Attribute {number}")
    value = "Test value"


class WishlistItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = WishlistItem

    user = factory.SubFactory(UserFactory)
    product = factory.SubFactory(ProductFactory)


class ReviewFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Review

    product = factory.SubFactory(ProductFactory)
    user = factory.SubFactory(UserFactory)
    rating = 5
    comment = "Excellent product"


class CartFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Cart

    user = factory.SubFactory(UserFactory)


class CartItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = CartItem

    cart = factory.SubFactory(CartFactory)
    product = factory.SubFactory(ProductFactory)
    quantity = 2


class OrderFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Order

    user = factory.SubFactory(UserFactory)
    status = Order.PENDING
    payment_method = Order.CASH
    is_paid = False
    full_name = "Ali Valiyev"
    phone_number = "+998901234567"
    city = "Tashkent"
    address = "Chilonzor tumani"
    note = ""
    total_price = Decimal("200000.00")


class OrderItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = OrderItem

    order = factory.SubFactory(OrderFactory)
    product = factory.SubFactory(ProductFactory)
    seller = factory.LazyAttribute(lambda obj: obj.product.seller)
    product_title = factory.LazyAttribute(lambda obj: obj.product.title)
    price = Decimal("100000.00")
    quantity = 2
    status = OrderItem.PENDING