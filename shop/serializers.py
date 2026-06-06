from django.db import transaction
from rest_framework import serializers

from .models import Brand, Cart, CartItem, Category, Order, OrderItem, Product, ProductAttribute, ProductImage, Review, SellerProfile, WishlistItem


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "parent", "image", "is_active"]
        read_only_fields = ["id", "slug"]


class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "name", "slug", "logo", "is_active"]
        read_only_fields = ["id", "slug"]


class SellerProfileSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = SellerProfile
        fields = [
            "id",
            "user",
            "shop_name",
            "shop_slug",
            "description",
            "address",
            "phone_number",
            "is_verified",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "user", "shop_slug", "is_verified", "created_at"]


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ["id", "image", "alt_text", "sort_order"]
        read_only_fields = ["id"]


class ProductAttributeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductAttribute
        fields = ["id", "name", "value"]
        read_only_fields = ["id"]


class ProductListSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    brand = BrandSerializer(read_only=True)
    seller = serializers.StringRelatedField(read_only=True)
    final_price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    average_rating = serializers.FloatField(read_only=True)
    reviews_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "seller",
            "category",
            "brand",
            "title",
            "slug",
            "sku",
            "price",
            "discount_price",
            "final_price",
            "stock",
            "status",
            "main_image",
            "is_featured",
            "average_rating",
            "reviews_count",
            "created_at",
        ]


class ProductDetailSerializer(ProductListSerializer):
    images = ProductImageSerializer(many=True, read_only=True)
    attributes = ProductAttributeSerializer(many=True, read_only=True)

    class Meta(ProductListSerializer.Meta):
        fields = ProductListSerializer.Meta.fields + [
            "description",
            "images",
            "attributes",
            "views_count",
        ]


class ProductWriteSerializer(serializers.ModelSerializer):
    images = ProductImageSerializer(many=True, required=False)
    attributes = ProductAttributeSerializer(many=True, required=False)

    class Meta:
        model = Product
        fields = [
            "id",
            "category",
            "brand",
            "title",
            "slug",
            "description",
            "sku",
            "price",
            "discount_price",
            "stock",
            "status",
            "main_image",
            "is_featured",
            "images",
            "attributes",
        ]
        read_only_fields = ["id", "slug"]

    @transaction.atomic
    def create(self, validated_data):
        images_data = validated_data.pop("images", [])
        attributes_data = validated_data.pop("attributes", [])

        product = Product.objects.create(
            seller=self.context["request"].user,
            **validated_data,
        )

        for image in images_data:
            ProductImage.objects.create(product=product, **image)

        for attr in attributes_data:
            ProductAttribute.objects.create(product=product, **attr)

        return product

    @transaction.atomic
    def update(self, instance, validated_data):
        images_data = validated_data.pop("images", None)
        attributes_data = validated_data.pop("attributes", None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        instance.save()

        if images_data is not None:
            instance.images.all().delete()
            for image in images_data:
                ProductImage.objects.create(product=instance, **image)

        if attributes_data is not None:
            instance.attributes.all().delete()
            for attr in attributes_data:
                ProductAttribute.objects.create(product=instance, **attr)

        return instance


class ReviewSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = Review
        fields = ["id", "product", "user", "rating", "comment", "is_active", "created_at"]
        read_only_fields = ["id", "user", "is_active", "created_at"]

    def validate_product(self, product):
        if product.status != Product.ACTIVE:
            raise serializers.ValidationError("Faqat mavjud mahsulotga izoh yozish mumkin!")
        return product

    def validate(self, attrs):
        request = self.context["request"]
        product = attrs.get("product") or getattr(self.instance, "product", None)

        if self.instance is None and Review.objects.filter(
            user=request.user,
            product=product,
        ).exists():
            raise serializers.ValidationError("Siz bu mahsulotga allaqachon izoh yozgansiz!")

        return attrs

    def create(self, validated_data):
        return Review.objects.create(
            user=self.context["request"].user,
            **validated_data,
        )


class WishlistItemSerializer(serializers.ModelSerializer):
    product_detail = ProductListSerializer(source="product", read_only=True)

    class Meta:
        model = WishlistItem
        fields = ["id", "product", "product_detail", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_product(self, product):
        if product.status != Product.ACTIVE:
            raise serializers.ValidationError("Faqat faol mahsulot sevimlilarga qo'shiladi!")
        return product

    def create(self, validated_data):
        item, created = WishlistItem.objects.get_or_create(
            user=self.context["request"].user,
            product=validated_data["product"],
        )
        return item


class CartItemSerializer(serializers.ModelSerializer):
    product_detail = ProductListSerializer(source="product", read_only=True)
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = CartItem
        fields = ["id", "product", "product_detail", "quantity", "subtotal"]
        read_only_fields = ["id", "subtotal"]

    def validate(self, attrs):
        product = attrs.get("product") or getattr(self.instance, "product", None)
        quantity = attrs.get("quantity", getattr(self.instance, "quantity", 1))

        if product.status != Product.ACTIVE:
            raise serializers.ValidationError("Bu product faol emas.")

        if quantity > product.stock:
            raise serializers.ValidationError(
                {"quantity": "Omborda yetarli mahsulot mavjud emas!"}
            )

        return attrs


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    total_items = serializers.IntegerField(read_only=True)

    class Meta:
        model = Cart
        fields = ["id", "items", "total_items", "total_price", "updated_at"]


class AddCartItemSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.filter(status=Product.ACTIVE)
    )
    quantity = serializers.IntegerField(min_value=1, default=1)

    def validate(self, attrs):
        if attrs["quantity"] > attrs["product"].stock:
            raise serializers.ValidationError(
                {"quantity": "Omborda yetarli mahsulot yo'q!"}
            )
        return attrs


class UpdateCartItemSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1)


class OrderItemSerializer(serializers.ModelSerializer):
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "product",
            "seller",
            "product_title",
            "price",
            "quantity",
            "subtotal",
            "status",
            "created_at",
        ]
        read_only_fields = fields


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "status",
            "payment_method",
            "is_paid",
            "full_name",
            "phone_number",
            "city",
            "address",
            "note",
            "total_price",
            "items",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "is_paid",
            "total_price",
            "items",
            "created_at",
        ]


class CreateOrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = [
            "id",
            "payment_method",
            "full_name",
            "phone_number",
            "city",
            "address",
            "note",
        ]
        read_only_fields = ["id"]

    @transaction.atomic
    def create(self, validated_data):
        user = self.context["request"].user

        cart = (
            Cart.objects.filter(user=user)
            .prefetch_related("items__product")
            .first()
        )

        if not cart or not cart.items.exists():
            raise serializers.ValidationError("Savat bo'sh. Avval mahsulot qo'shing.")

        total_price = 0

        for item in cart.items.all():
            if item.quantity > item.product.stock:
                raise serializers.ValidationError(
                    f"{item.product.title} uchun omborda yetarli mahsulot yo'q!"
                )
            total_price += item.subtotal

        order = Order.objects.create(
            user=user,
            total_price=total_price,
            **validated_data,
        )

        for item in cart.items.all():
            product = item.product

            OrderItem.objects.create(
                order=order,
                product=product,
                seller=product.seller,
                product_title=product.title,
                price=product.final_price,
                quantity=item.quantity,
            )

            product.stock -= item.quantity

            if product.stock == 0:
                product.status = Product.OUT_OF_STOCK

            product.save(update_fields=["stock", "status", "updated_at"])

        cart.items.all().delete()

        return order

    def to_representation(self, instance):
        return OrderSerializer(instance, context=self.context).data


class SellerOrderItemSerializer(serializers.ModelSerializer):
    order_id = serializers.UUIDField(source="order.id", read_only=True)
    buyer = serializers.StringRelatedField(source="order.user", read_only=True)
    shipping = serializers.SerializerMethodField()
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "order_id",
            "buyer",
            "product",
            "product_title",
            "price",
            "quantity",
            "subtotal",
            "status",
            "shipping",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "order_id",
            "buyer",
            "product",
            "product_title",
            "price",
            "quantity",
            "subtotal",
            "shipping",
            "created_at",
        ]

    def get_shipping(self, obj):
        order = obj.order
        return {
            "full_name": order.full_name,
            "phone_number": order.phone_number,
            "city": order.city,
            "address": order.address,
            "note": order.note,
        }