from rest_framework.routers import DefaultRouter
from django.urls import path, include

from .views import (
    UserViewSet,
    ContactViewSet,
    ShopViewSet,
    CategoryViewSet,
    ProductViewSet,
    ParameterViewSet,
    ProductInfoViewSet,
    OrderViewSet,
    ping,
    partner_update,
    activate_get
)

router = DefaultRouter()
router.register("users", UserViewSet, basename="users")
router.register("contacts", ContactViewSet, basename="contacts")
router.register("shops", ShopViewSet)
router.register("categories", CategoryViewSet)
router.register("products", ProductViewSet)
router.register("parameters", ParameterViewSet)
router.register("product-info", ProductInfoViewSet, basename="product-info")
router.register("orders", OrderViewSet, basename="orders")
urlpatterns = [
    path("ping/", ping),
    path(
        "password_reset/",
        include("django_rest_passwordreset.urls", namespace="password_reset"),
    ),
    path("partner/update/", partner_update, name="partner-update"),
    path("auth/users/activate/", activate_get, name="activate-get"),
    path("auth/", include("djoser.urls")),
    path("auth/", include("djoser.urls.authtoken")),
] + router.urls
