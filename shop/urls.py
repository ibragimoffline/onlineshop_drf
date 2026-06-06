from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AdminBrandViewSet, AdminCategoryViewSet, BrandViewSet, CartItemDetailView, CartView, CategoryViewSet, OrderViewSet, ProductViewSet, ReviewViewSet, SellerOrderItemViewSet, SellerProductViewSet, SellerProfileViewSet, WishlistViewSet


router = DefaultRouter()

router.register("categories", CategoryViewSet, basename="categories")
router.register("brands", BrandViewSet, basename="brands")
router.register("products", ProductViewSet, basename="products")
router.register("reviews", ReviewViewSet, basename="reviews")
router.register("wishlist", WishlistViewSet, basename="wishlist")
router.register("orders", OrderViewSet, basename="orders")

router.register("seller/profile", SellerProfileViewSet, basename="seller-profile")
router.register("seller/products", SellerProductViewSet, basename="seller-products")
router.register("seller/order-items", SellerOrderItemViewSet, basename="seller-order-items")

router.register("admin/categories", AdminCategoryViewSet, basename="admin-categories")
router.register("admin/brands", AdminBrandViewSet, basename="admin-brands")


urlpatterns = [
    path("", include(router.urls)),
    path("cart/", CartView.as_view(), name="cart"),
    path("cart/items/<uuid:item_id>/", CartItemDetailView.as_view(), name="cart-item-detail"),
]