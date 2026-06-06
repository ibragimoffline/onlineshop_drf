from django.contrib import admin
from .models import Brand, Cart, CartItem, Category, Order, OrderItem, Product, ProductAttribute, ProductImage, Review, SellerProfile, WishlistItem
# Register your models here.


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


class ProductAttributeInline(admin.TabularInline):
    model = ProductAttribute
    extra = 1


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "parent", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(SellerProfile)
class SellerProfileAdmin(admin.ModelAdmin):
    list_display = ("shop_name", "user", "is_verified", "is_active")
    list_filter = ("is_verified", "is_active")
    search_fields = ("shop_name", "user__username", "user__email")
    prepopulated_fields = {"shop_slug": ("shop_name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "seller",
        "category",
        "price",
        "discount_price",
        "stock",
        "status",
        "is_featured",
    )
    list_filter = ("status", "is_featured", "category", "brand")
    search_fields = ("title", "sku", "description")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [ProductImageInline, ProductAttributeInline]


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("product", "user", "rating", "is_active", "created_at")
    list_filter = ("rating", "is_active")
    search_fields = ("product__title", "user__username", "comment")


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = (
        "product",
        "seller",
        "product_title",
        "price",
        "quantity",
    )


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "status",
        "payment_method",
        "is_paid",
        "total_price",
        "created_at",
    )
    list_filter = ("status", "payment_method", "is_paid")
    search_fields = ("id", "user__username", "phone_number", "full_name")
    inlines = [OrderItemInline]


admin.site.register(Cart)
admin.site.register(CartItem)
admin.site.register(WishlistItem)