from django.shortcuts import render
from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Brand, Cart, CartItem, Category, Order, OrderItem, Product, Review, SellerProfile, WishlistItem
from .permissions import IsOwnerOrReadOnly, IsProductSellerOrAdmin, IsSellerOrAdmin
from .serializers import AddCartItemSerializer, BrandSerializer, CartItemSerializer, CartSerializer, CategorySerializer, CreateOrderSerializer, OrderSerializer, ProductDetailSerializer, ProductListSerializer, ProductWriteSerializer, ReviewSerializer, SellerOrderItemSerializer, SellerProfileSerializer, UpdateCartItemSerializer, WishlistItemSerializer
# Create your views here.



class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.filter(is_active=True).select_related("parent")
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"


class BrandViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Brand.objects.filter(is_active=True)
    serializer_class = BrandSerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = (
        Product.objects.filter(status=Product.ACTIVE)
        .select_related("seller", "category", "brand")
        .prefetch_related("images", "attributes", "reviews")
    )
    permission_classes = [AllowAny]
    lookup_field = "slug"

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ProductDetailSerializer
        return ProductListSerializer

    def get_queryset(self):
        queryset = super().get_queryset()

        search = self.request.query_params.get("search")
        category = self.request.query_params.get("category")
        brand = self.request.query_params.get("brand")
        seller = self.request.query_params.get("seller")
        min_price = self.request.query_params.get("min_price")
        max_price = self.request.query_params.get("max_price")
        featured = self.request.query_params.get("featured")

        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(sku__icontains=search)
            )

        if category:
            queryset = queryset.filter(category__slug=category)

        if brand:
            queryset = queryset.filter(brand__slug=brand)

        if seller:
            queryset = queryset.filter(seller__seller_profile__shop_slug=seller)

        if min_price:
            queryset = queryset.filter(price__gte=min_price)

        if max_price:
            queryset = queryset.filter(price__lte=max_price)

        if featured in ["true", "1", "yes"]:
            queryset = queryset.filter(is_featured=True)

        return queryset

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()

        Product.objects.filter(pk=instance.pk).update(
            views_count=instance.views_count + 1
        )

        serializer = self.get_serializer(instance)
        return Response(serializer.data)


class SellerProfileViewSet(viewsets.ModelViewSet):
    serializer_class = SellerProfileSerializer
    permission_classes = [IsSellerOrAdmin]

    def get_queryset(self):
        if self.request.user.is_staff:
            return SellerProfile.objects.all().select_related("user")

        return SellerProfile.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class SellerProductViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSellerOrAdmin, IsProductSellerOrAdmin]
    lookup_field = "slug"

    def get_queryset(self):
        if self.request.user.is_staff:
            return Product.objects.all().select_related(
                "category",
                "brand",
                "seller",
            )

        return Product.objects.filter(seller=self.request.user).select_related(
            "category",
            "brand",
            "seller",
        )

    def get_serializer_class(self):
        if self.action in ["list", "retrieve"]:
            return ProductDetailSerializer

        return ProductWriteSerializer


class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticated, IsOwnerOrReadOnly]

    def get_queryset(self):
        queryset = Review.objects.filter(is_active=True).select_related(
            "user",
            "product",
        )

        product_slug = self.request.query_params.get("product")

        if product_slug:
            queryset = queryset.filter(product__slug=product_slug)

        if self.action in ["update", "partial_update", "destroy"]:
            queryset = queryset.filter(user=self.request.user)

        return queryset


class WishlistViewSet(viewsets.ModelViewSet):
    serializer_class = WishlistItemSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return WishlistItem.objects.filter(
            user=self.request.user
        ).select_related(
            "product",
            "product__category",
            "product__brand",
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class CartView(APIView):
    permission_classes = [IsAuthenticated]

    def get_cart(self, user):
        cart, created = Cart.objects.get_or_create(user=user)
        return cart

    def get(self, request):
        cart = self.get_cart(request.user)
        serializer = CartSerializer(cart)
        return Response(serializer.data)

    def post(self, request):
        serializer = AddCartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        cart = self.get_cart(request.user)
        product = serializer.validated_data["product"]
        quantity = serializer.validated_data["quantity"]

        item, created = CartItem.objects.get_or_create(
            cart=cart,
            product=product,
            defaults={"quantity": quantity},
        )

        if not created:
            new_quantity = item.quantity + quantity

            if new_quantity > product.stock:
                return Response(
                    {"quantity": "Omborda yetarli mahsulot yo'q!"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            item.quantity = new_quantity
            item.save(update_fields=["quantity", "updated_at"])

        return Response(
            CartItemSerializer(item).data,
            status=status.HTTP_201_CREATED,
        )

    def delete(self, request):
        cart = self.get_cart(request.user)
        cart.items.all().delete()

        return Response(
            {
                "success": True,
                "message": "Savat tozalandi",
            }
        )


class CartItemDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, user, item_id):
        return CartItem.objects.get(id=item_id, cart__user=user)

    def patch(self, request, item_id):
        serializer = UpdateCartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            item = self.get_object(request.user, item_id)
        except CartItem.DoesNotExist:
            return Response(
                {"detail": "Savatchada mahsulot topilmadi"},
                status=status.HTTP_404_NOT_FOUND,
            )

        quantity = serializer.validated_data["quantity"]

        if quantity > item.product.stock:
            return Response(
                {"quantity": "Omborda yetarli mahsulot yo'q!"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        item.quantity = quantity
        item.save(update_fields=["quantity", "updated_at"])

        return Response(CartItemSerializer(item).data)

    def delete(self, request, item_id):
        try:
            item = self.get_object(request.user, item_id)
        except CartItem.DoesNotExist:
            return Response(
                {"detail": "Cart item topilmadi."},
                status=status.HTTP_404_NOT_FOUND,
            )

        item.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


class OrderViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).prefetch_related(
            "items",
            "items__product",
        )

    def get_serializer_class(self):
        if self.action == "create":
            return CreateOrderSerializer

        return OrderSerializer

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        order = self.get_object()

        if order.status in [
            Order.SHIPPED,
            Order.DELIVERED,
            Order.CANCELLED,
        ]:
            return Response(
                {"detail": "Bu buyurtmani bekor qilib bo'lmaydi"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        order.status = Order.CANCELLED
        order.save(update_fields=["status", "updated_at"])

        order.items.update(status=OrderItem.CANCELLED)

        return Response(OrderSerializer(order).data)


class SellerOrderItemViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SellerOrderItemSerializer
    permission_classes = [IsSellerOrAdmin]

    def get_queryset(self):
        queryset = OrderItem.objects.select_related(
            "order",
            "order__user",
            "product",
            "seller",
        )

        if not self.request.user.is_staff:
            queryset = queryset.filter(seller=self.request.user)

        status_param = self.request.query_params.get("status")

        if status_param:
            queryset = queryset.filter(status=status_param)

        return queryset

    @action(detail=True, methods=["patch"])
    def status(self, request, pk=None):
        item = self.get_object()
        new_status = request.data.get("status")

        allowed = [choice[0] for choice in OrderItem.ITEM_STATUS_CHOICES]

        if new_status not in allowed:
            return Response(
                {
                    "status": f"Status quyidagilardan biri bo'lishi kerak: {allowed}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        item.status = new_status
        item.save(update_fields=["status", "updated_at"])

        return Response(SellerOrderItemSerializer(item).data)


class AdminCategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAdminUser]
    lookup_field = "slug"


class AdminBrandViewSet(viewsets.ModelViewSet):
    queryset = Brand.objects.all()
    serializer_class = BrandSerializer
    permission_classes = [IsAdminUser]
    lookup_field = "slug"