from rest_framework import permissions
from accounts.models import SELLER, ADMIN


class IsSellerOrAdmin(permissions.BasePermission):
    message = "Faqat sotuvchi yoki admin ushbu amalni bajara oladi"

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (
                request.user.user_role in [SELLER, ADMIN]
                or request.user.is_staff
            )
        )


class IsOwnerOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True

        return getattr(obj, "user", None) == request.user


class IsProductSellerOrAdmin(permissions.BasePermission):
    message = "Faqat o'zingizga tegishli mahsulotni o'zgartira olasiz!"

    def has_object_permission(self, request, view, obj):
        return bool(request.user.is_staff or obj.seller == request.user)