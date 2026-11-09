"""
API app URL patterns — Day 1 & Day 2.
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"users", views.UserManagementViewSet, basename="user")
router.register(r"customers", views.CustomerViewSet, basename="customer")
router.register(r"suppliers", views.SupplierViewSet, basename="supplier")
router.register(r"products", views.ProductViewSet, basename="product")
router.register(r"packaging-units", views.PackagingUnitViewSet, basename="packaging-unit")
router.register(r"product-prices", views.ProductPriceViewSet, basename="product-price")

urlpatterns = [
    # Day 1: Health check
    path("health/", views.health_check, name="health-check"),
    # Day 2: Authentication
    path("auth/login/", views.CustomLoginView.as_view(), name="auth-login"),
    path("auth/refresh/", views.CustomTokenRefreshView.as_view(), name="auth-refresh"),
    path("auth/logout/", views.LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", views.CurrentUserView.as_view(), name="auth-me"),
    # Day 2: User management (Owner & Manager)
    path("", include(router.urls)),
]
