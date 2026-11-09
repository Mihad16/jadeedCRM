"""
API views for Jadeed Al Jazeera CRM — Day 1 & Day 2.

Includes:
  - health_check (Day 1)
  - CustomTokenObtainPairView (Login)
  - LogoutView
  - CurrentUserView (GET /api/v1/auth/me/)
  - UserViewSet (Owner & Manager User Management)
"""

import datetime
import django
from django.conf import settings
from django.db import connection, models
from rest_framework import status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import (
    Customer,
    PackagingUnit,
    Product,
    ProductPrice,
    Supplier,
    User,
    UserRole,
)
from .permissions import (
    IsCustomerPermission,
    IsPriceAdminOrReadOnly,
    IsProductCatalogAdminOrReadOnly,
    IsSupplierPermission,
    IsUserManagementAllowed,
)
from .throttling import LoginRateThrottle
from .serializers import (
    CustomTokenObtainPairSerializer,
    CustomerSerializer,
    PackagingUnitSerializer,
    ProductPriceSerializer,
    ProductSerializer,
    SupplierSerializer,
    UserAdminCreateSerializer,
    UserAdminUpdateSerializer,
    UserMeUpdateSerializer,
    UserPublicSerializer,
)


# ---------------------------------------------------------------------------
# Day 1: System Health Check
# ---------------------------------------------------------------------------
@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    """
    GET /api/v1/health/

    Returns HTTP 200 with system metadata when healthy.
    Returns HTTP 503 if database cannot be reached.
    """
    db_ok = False
    db_error = None
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        db_ok = True
    except Exception as exc:  # pragma: no cover
        db_error = str(exc)

    now_utc = datetime.datetime.now(tz=datetime.timezone.utc)

    payload = {
        "status": "ok" if db_ok else "degraded",
        "application": "Jadeed Al Jazeera CRM",
        "project": "Jadeed Al Jazeera Egg Trading LLC — CRM",
        "timestamp_utc": now_utc.isoformat(),
        "django_version": django.__version__,
        "debug": settings.DEBUG,
        "timezone": settings.TIME_ZONE,
        "database": {
            "engine": settings.DATABASES["default"]["ENGINE"],
            "connected": db_ok,
            "error": db_error,
        },
    }

    http_status = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
    return Response(payload, status=http_status)


# ---------------------------------------------------------------------------
# Day 2: Authentication Views
# ---------------------------------------------------------------------------
class CustomLoginView(TokenObtainPairView):
    """
    POST /api/v1/auth/login/

    Authenticates user with email and password.
    Returns JWT access + refresh tokens and user profile payload.
    """

    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]
    serializer_class = CustomTokenObtainPairSerializer


class CustomTokenRefreshView(TokenRefreshView):
    """
    POST /api/v1/auth/refresh/

    Takes a valid refresh token and returns a new access token
    (and rotated refresh token when token rotation is enabled).
    """

    permission_classes = [AllowAny]


class LogoutView(APIView):
    """
    POST /api/v1/auth/logout/

    Blacklists the provided refresh token so it can no longer be used.
    Requires authentication.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if not refresh_token:
            return Response(
                {"detail": "Refresh token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response(
                {"detail": "Successfully logged out."},
                status=status.HTTP_200_OK,
            )
        except Exception:
            return Response(
                {"detail": "Invalid or expired token."},
                status=status.HTTP_400_BAD_REQUEST,
            )


class CurrentUserView(APIView):
    """
    GET /api/v1/auth/me/
    PATCH /api/v1/auth/me/

    GET: Returns full profile of current authenticated user.
    PATCH: Allows updating own profile (first_name, last_name, phone_number only).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserPublicSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = UserMeUpdateSerializer(
            request.user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserPublicSerializer(request.user).data, status=status.HTTP_200_OK)


# ---------------------------------------------------------------------------
# Day 2: User Management (Owner & Manager)
# ---------------------------------------------------------------------------
class UserManagementViewSet(viewsets.ModelViewSet):
    """
    User management endpoint for administrative roles:
      - OWNER: Full control over all accounts
      - MANAGER: Can manage operational accounts (SALESMAN, WAREHOUSE, ACCOUNTANT)
      - Non-admin staff: 403 Forbidden
    """

    queryset = User.objects.all().order_by("-date_joined")
    permission_classes = [IsAuthenticated, IsUserManagementAllowed]

    def get_serializer_class(self):
        if self.action == "create":
            return UserAdminCreateSerializer
        elif self.action in ("update", "partial_update"):
            return UserAdminUpdateSerializer
        return UserPublicSerializer

    def get_queryset(self):
        user = self.request.user
        if not user or not user.is_authenticated:
            return User.objects.none()

        if user.role == UserRole.OWNER:
            return User.objects.all().order_by("-date_joined")

        if user.role == UserRole.MANAGER:
            # Manager can view all users or operational users + self
            return User.objects.all().order_by("-date_joined")

        return User.objects.none()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()

        # Prevent self-deletion
        if instance.id == request.user.id:
            return Response(
                {"detail": "You cannot delete your own account."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Manager cannot delete Owner or another Manager
        if request.user.role == UserRole.MANAGER:
            if instance.role in (UserRole.OWNER, UserRole.MANAGER):
                return Response(
                    {"detail": "Managers cannot delete Owner or Manager accounts."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Day 3: Customer Management ViewSet
# ---------------------------------------------------------------------------
class CustomerViewSet(viewsets.ModelViewSet):
    """
    CRUD API for customer accounts.
    Enforces that Salesmen can only access and view their assigned accounts.
    """

    serializer_class = CustomerSerializer
    permission_classes = [IsAuthenticated, IsCustomerPermission]

    def get_queryset(self):
        user = self.request.user
        if not user or not user.is_authenticated:
            return Customer.objects.none()

        if user.role == UserRole.SALESMAN:
            qs = Customer.objects.filter(assigned_salesman=user)
        else:
            qs = Customer.objects.all()

        # Query param filters
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(name__icontains=search)
                | models.Q(customer_code__icontains=search)
                | models.Q(phone__icontains=search)
                | models.Q(area__icontains=search)
                | models.Q(contact_person__icontains=search)
            )

        customer_type = self.request.query_params.get("customer_type")
        if customer_type:
            qs = qs.filter(customer_type=customer_type)

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            if is_active.lower() in ("true", "1"):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ("false", "0"):
                qs = qs.filter(is_active=False)

        salesman_id = self.request.query_params.get("salesman")
        if salesman_id and user.role != UserRole.SALESMAN:
            qs = qs.filter(assigned_salesman_id=salesman_id)

        return qs.select_related("assigned_salesman").order_by("name")

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.has_business_history:
            instance.is_active = False
            instance.save()
            return Response(
                {
                    "detail": "Customer has active business history; account deactivated rather than deleted."
                },
                status=status.HTTP_200_OK,
            )
        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Day 3: Supplier Management ViewSet
# ---------------------------------------------------------------------------
class SupplierViewSet(viewsets.ModelViewSet):
    """
    CRUD API for egg suppliers and poultry farms.
    """

    serializer_class = SupplierSerializer
    permission_classes = [IsAuthenticated, IsSupplierPermission]

    def get_queryset(self):
        user = self.request.user
        if not user or not user.is_authenticated:
            return Supplier.objects.none()

        qs = Supplier.objects.all()
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(name__icontains=search)
                | models.Q(supplier_code__icontains=search)
                | models.Q(phone__icontains=search)
                | models.Q(contact_person__icontains=search)
            )

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            if is_active.lower() in ("true", "1"):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ("false", "0"):
                qs = qs.filter(is_active=False)

        return qs.order_by("name")


# ---------------------------------------------------------------------------
# Day 3: Product, Packaging Units & Pricing ViewSets
# ---------------------------------------------------------------------------
class ProductViewSet(viewsets.ModelViewSet):
    """
    CRUD API for egg products.
    Read: All staff. Write: Owner and Manager only.
    """

    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated, IsProductCatalogAdminOrReadOnly]

    def get_queryset(self):
        qs = Product.objects.prefetch_related("prices__packaging_unit").all()
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(name__icontains=search)
                | models.Q(product_code__icontains=search)
                | models.Q(brand__icontains=search)
            )

        egg_type = self.request.query_params.get("egg_type")
        if egg_type:
            qs = qs.filter(egg_type=egg_type)

        size = self.request.query_params.get("size")
        if size:
            qs = qs.filter(size=size)

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            if is_active.lower() in ("true", "1"):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ("false", "0"):
                qs = qs.filter(is_active=False)

        return qs.order_by("name")


class PackagingUnitViewSet(viewsets.ModelViewSet):
    """
    CRUD API for Packaging Units.
    Read: All staff. Write: Owner and Manager only.
    """

    serializer_class = PackagingUnitSerializer
    permission_classes = [IsAuthenticated, IsProductCatalogAdminOrReadOnly]
    queryset = PackagingUnit.objects.all().order_by("eggs_per_unit")


class ProductPriceViewSet(viewsets.ModelViewSet):
    """
    CRUD API for Product Pricing Matrix.
    Read: All staff. Write: Owner, Manager, Accountant.
    """

    serializer_class = ProductPriceSerializer
    permission_classes = [IsAuthenticated, IsPriceAdminOrReadOnly]

    def get_queryset(self):
        qs = ProductPrice.objects.select_related("product", "packaging_unit").all()
        product_id = self.request.query_params.get("product")
        if product_id:
            qs = qs.filter(product_id=product_id)

        packaging_unit_id = self.request.query_params.get("packaging_unit")
        if packaging_unit_id:
            qs = qs.filter(packaging_unit_id=packaging_unit_id)

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            if is_active.lower() in ("true", "1"):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ("false", "0"):
                qs = qs.filter(is_active=False)

        return qs.order_by("-effective_from", "product__name")

