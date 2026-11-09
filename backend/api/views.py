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
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import (
    Customer,
    DamageRecord,
    MovementType,
    PackagingUnit,
    Product,
    ProductPrice,
    ReturnRequestStatus,
    StockBatch,
    StockLocation,
    StockLocationType,
    StockMovement,
    StockReturnRequest,
    Supplier,
    User,
    UserRole,
    Warehouse,
)
from .permissions import (
    IsAdjustmentAdmin,
    IsCustomerPermission,
    IsDamageReportAllowed,
    IsPriceAdminOrReadOnly,
    IsProductCatalogAdminOrReadOnly,
    IsReturnRequestAllowed,
    IsStockReceivingAllowed,
    IsStockTransferAllowed,
    IsSupplierPermission,
    IsUserManagementAllowed,
    IsWarehouseAdminOrReadOnly,
)
from .throttling import LoginRateThrottle
from .serializers import (
    CustomTokenObtainPairSerializer,
    CustomerSerializer,
    DamageRecordInputSerializer,
    DamageRecordSerializer,
    PackagingUnitSerializer,
    ProductPriceSerializer,
    ProductSerializer,
    StockAdjustmentInputSerializer,
    StockBatchSerializer,
    StockLocationSerializer,
    StockMovementSerializer,
    StockReceiveInputSerializer,
    StockReturnCreateInputSerializer,
    StockReturnRequestSerializer,
    StockTransferInputSerializer,
    SupplierSerializer,
    UserAdminCreateSerializer,
    UserAdminUpdateSerializer,
    UserMeUpdateSerializer,
    UserPublicSerializer,
    WarehouseSerializer,
)
from .inventory_service import (
    adjust_stock,
    calculate_base_quantity,
    confirm_return_request,
    create_return_request,
    get_available_stock,
    get_location_balance,
    receive_stock,
    record_damage,
    transfer_to_salesman,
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


# ===========================================================================
# Day 4: Inventory, Warehouses, Batches & Movements Views
# ===========================================================================
class WarehouseViewSet(viewsets.ModelViewSet):
    """
    CRUD API for Warehouses and Central Storage Depots.
    Read: All staff. Write: Owner and Manager only.
    """

    queryset = Warehouse.objects.all().order_by("name")
    serializer_class = WarehouseSerializer
    permission_classes = [IsAuthenticated, IsWarehouseAdminOrReadOnly]

    def get_queryset(self):
        qs = Warehouse.objects.all()
        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            if is_active.lower() in ("true", "1"):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ("false", "0"):
                qs = qs.filter(is_active=False)
        return qs.order_by("name")


class StockBatchViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only viewset for Stock Batches.
    Batches are created automatically during Stock Receiving.
    """

    serializer_class = StockBatchSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = StockBatch.objects.select_related("product", "warehouse").all()
        warehouse_id = self.request.query_params.get("warehouse")
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)

        product_id = self.request.query_params.get("product")
        if product_id:
            qs = qs.filter(product_id=product_id)

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(batch_number__icontains=search.strip())

        return qs.order_by("-received_date", "batch_number")


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 200


class StockMovementViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Immutable stock movement ledger API.
    Salesmen may only see movements involving their own mobile van stock.
    All other authorized staff see company-wide movements.
    """

    serializer_class = StockMovementSerializer
    pagination_class = StandardResultsSetPagination
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = StockMovement.objects.select_related(
            "product",
            "batch",
            "source_location",
            "destination_location",
            "packaging_unit",
            "created_by",
        ).all()

        # Salesmen strictly scoped to movements involving their own van location
        if user.role == UserRole.SALESMAN:
            salesman_loc = StockLocation.get_salesman_location(user)
            qs = qs.filter(
                models.Q(source_location=salesman_loc) | models.Q(destination_location=salesman_loc)
            )

        # Filters
        product_id = self.request.query_params.get("product")
        if product_id:
            qs = qs.filter(product_id=product_id)

        warehouse_id = self.request.query_params.get("warehouse")
        if warehouse_id:
            qs = qs.filter(
                models.Q(source_location__warehouse_id=warehouse_id)
                | models.Q(destination_location__warehouse_id=warehouse_id)
            )

        salesman_id = self.request.query_params.get("salesman")
        if salesman_id and user.role != UserRole.SALESMAN:
            qs = qs.filter(
                models.Q(source_location__salesman_id=salesman_id)
                | models.Q(destination_location__salesman_id=salesman_id)
            )

        batch_id = self.request.query_params.get("batch")
        if batch_id:
            qs = qs.filter(batch_id=batch_id)

        movement_type = self.request.query_params.get("movement_type")
        if movement_type:
            qs = qs.filter(movement_type=movement_type)

        date_from = self.request.query_params.get("date_from")
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)

        date_to = self.request.query_params.get("date_to")
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                models.Q(reference_number__icontains=search)
                | models.Q(notes__icontains=search)
                | models.Q(product__name__icontains=search)
                | models.Q(batch__batch_number__icontains=search)
            )

        return qs.order_by("-created_at")


class StockReturnRequestViewSet(viewsets.ModelViewSet):
    """
    Salesman unsold stock return requests.
    Salesmen can submit return requests for their own stock.
    Warehouse, Manager and Owner can confirm or reject.
    """

    serializer_class = StockReturnRequestSerializer
    permission_classes = [IsAuthenticated, IsReturnRequestAllowed]

    def get_queryset(self):
        user = self.request.user
        qs = StockReturnRequest.objects.select_related(
            "salesman",
            "warehouse",
            "product",
            "batch",
            "packaging_unit",
            "created_by",
            "confirmed_by",
        ).all()

        if user.role == UserRole.SALESMAN:
            qs = qs.filter(salesman=user)

        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)

        return qs.order_by("-created_at")

    def create(self, request, *args, **kwargs):
        input_serializer = StockReturnCreateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data

        salesman_user = request.user
        if request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.WAREHOUSE):
            # If manager/warehouse submits on behalf of a salesman:
            target_salesman_id = request.data.get("salesman_id")
            if target_salesman_id:
                try:
                    salesman_user = User.objects.get(id=target_salesman_id, role=UserRole.SALESMAN)
                except User.DoesNotExist:
                    return Response({"salesman_id": "Invalid salesman selected."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            warehouse = Warehouse.objects.get(id=data["warehouse_id"])
            product = Product.objects.get(id=data["product_id"])
            batch = StockBatch.objects.get(id=data["batch_id"]) if data.get("batch_id") else None
            packaging_unit = (
                PackagingUnit.objects.get(id=data["packaging_unit_id"])
                if data.get("packaging_unit_id")
                else None
            )
        except (Warehouse.DoesNotExist, Product.DoesNotExist, StockBatch.DoesNotExist, PackagingUnit.DoesNotExist) as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return_req = create_return_request(
            salesman_user=salesman_user,
            warehouse=warehouse,
            product=product,
            quantity=data["quantity"],
            packaging_unit=packaging_unit,
            batch=batch,
            reason=data.get("reason", ""),
            created_by=request.user,
        )

        output_serializer = StockReturnRequestSerializer(return_req)
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        if request.user.role == UserRole.SALESMAN:
            return Response({"detail": "Salesmen cannot confirm return requests."}, status=status.HTTP_403_FORBIDDEN)

        return_req = self.get_object()
        movement = confirm_return_request(return_req, confirmed_by=request.user)
        output_serializer = StockReturnRequestSerializer(return_req)
        return Response(output_serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        if request.user.role == UserRole.SALESMAN:
            return Response({"detail": "Salesmen cannot reject return requests."}, status=status.HTTP_403_FORBIDDEN)

        return_req = self.get_object()
        if return_req.status != ReturnRequestStatus.PENDING:
            return Response(
                {"detail": f"Return request is already {return_req.get_status_display()}."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return_req.status = ReturnRequestStatus.REJECTED
        return_req.confirmed_by = request.user
        return_req.confirmed_at = datetime.datetime.now(datetime.timezone.utc)
        return_req.save(update_fields=["status", "confirmed_by", "confirmed_at"])
        output_serializer = StockReturnRequestSerializer(return_req)
        return Response(output_serializer.data, status=status.HTTP_200_OK)


class DamageRecordViewSet(viewsets.ModelViewSet):
    """
    CRUD API for reporting egg damage and breakages.
    All reported damage moves stock immediately to quarantine (DAMAGED location).
    """

    serializer_class = DamageRecordSerializer
    permission_classes = [IsAuthenticated, IsDamageReportAllowed]

    def get_queryset(self):
        user = self.request.user
        qs = DamageRecord.objects.select_related(
            "product", "batch", "location", "packaging_unit", "reported_by"
        ).all()

        if user.role == UserRole.SALESMAN:
            salesman_loc = StockLocation.get_salesman_location(user)
            qs = qs.filter(models.Q(location=salesman_loc) | models.Q(reported_by=user))

        return qs.order_by("-created_at")

    def create(self, request, *args, **kwargs):
        input_serializer = DamageRecordInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data

        try:
            product = Product.objects.get(id=data["product_id"])
            batch = StockBatch.objects.get(id=data["batch_id"]) if data.get("batch_id") else None
            packaging_unit = (
                PackagingUnit.objects.get(id=data["packaging_unit_id"])
                if data.get("packaging_unit_id")
                else None
            )

            # Determine source location
            location_id = data.get("location_id")
            if location_id:
                location = StockLocation.objects.get(id=location_id)
                # If user is salesman, verify it is their own location
                if request.user.role == UserRole.SALESMAN and location.salesman_id != request.user.id:
                    return Response(
                        {"location_id": "Salesmen may only report damage for their own vehicle stock."},
                        status=status.HTTP_403_FORBIDDEN,
                    )
            else:
                if request.user.role == UserRole.SALESMAN:
                    location = StockLocation.get_salesman_location(request.user)
                else:
                    return Response({"location_id": "Location is required."}, status=status.HTTP_400_BAD_REQUEST)

        except (Product.DoesNotExist, StockBatch.DoesNotExist, PackagingUnit.DoesNotExist, StockLocation.DoesNotExist) as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        damage_record = record_damage(
            product=product,
            location=location,
            quantity=data["quantity"],
            packaging_unit=packaging_unit,
            reason=data["reason"],
            batch=batch,
            notes=data.get("notes", ""),
            reported_by=request.user,
        )

        output_serializer = DamageRecordSerializer(damage_record)
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# Direct Stock Action Endpoints
# ---------------------------------------------------------------------------
class StockReceiveView(APIView):
    """
    POST /api/v1/inventory/receive/
    Intake shipment from egg farm/supplier into warehouse.
    Allowed roles: OWNER, MANAGER, WAREHOUSE.
    """

    permission_classes = [IsAuthenticated, IsStockReceivingAllowed]

    def post(self, request):
        serializer = StockReceiveInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            product = Product.objects.get(id=data["product_id"])
            warehouse = Warehouse.objects.get(id=data["warehouse_id"])
            packaging_unit = (
                PackagingUnit.objects.get(id=data["packaging_unit_id"])
                if data.get("packaging_unit_id")
                else None
            )
        except (Product.DoesNotExist, Warehouse.DoesNotExist, PackagingUnit.DoesNotExist) as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        movement = receive_stock(
            product=product,
            warehouse=warehouse,
            batch_number=data["batch_number"],
            quantity=data["quantity"],
            packaging_unit=packaging_unit,
            received_date=data.get("received_date"),
            expiry_date=data.get("expiry_date"),
            reference_number=data.get("reference_number", ""),
            notes=data.get("notes", ""),
            created_by=request.user,
        )

        return Response(StockMovementSerializer(movement).data, status=status.HTTP_201_CREATED)


class StockTransferView(APIView):
    """
    POST /api/v1/inventory/issue/
    Issues/transfers stock from warehouse to salesman mobile van.
    Allowed roles: OWNER, MANAGER, WAREHOUSE.
    """

    permission_classes = [IsAuthenticated, IsStockTransferAllowed]

    def post(self, request):
        serializer = StockTransferInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            salesman_user = User.objects.get(id=data["salesman_id"], role=UserRole.SALESMAN)
            warehouse = Warehouse.objects.get(id=data["warehouse_id"])
            product = Product.objects.get(id=data["product_id"])
            batch = StockBatch.objects.get(id=data["batch_id"]) if data.get("batch_id") else None
            packaging_unit = (
                PackagingUnit.objects.get(id=data["packaging_unit_id"])
                if data.get("packaging_unit_id")
                else None
            )
        except (User.DoesNotExist, Warehouse.DoesNotExist, Product.DoesNotExist, StockBatch.DoesNotExist, PackagingUnit.DoesNotExist) as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        movement = transfer_to_salesman(
            salesman_user=salesman_user,
            warehouse=warehouse,
            product=product,
            quantity=data["quantity"],
            packaging_unit=packaging_unit,
            batch=batch,
            reference_number=data.get("reference_number", ""),
            notes=data.get("notes", ""),
            created_by=request.user,
        )

        return Response(StockMovementSerializer(movement).data, status=status.HTTP_201_CREATED)


class StockAdjustmentView(APIView):
    """
    POST /api/v1/inventory/adjust/
    Physical inventory cycle-count reconciliation.
    Allowed roles: OWNER and MANAGER only.
    """

    permission_classes = [IsAuthenticated, IsAdjustmentAdmin]

    def post(self, request):
        serializer = StockAdjustmentInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            warehouse = Warehouse.objects.get(id=data["warehouse_id"])
            product = Product.objects.get(id=data["product_id"])
            batch = StockBatch.objects.get(id=data["batch_id"]) if data.get("batch_id") else None
            packaging_unit = (
                PackagingUnit.objects.get(id=data["packaging_unit_id"])
                if data.get("packaging_unit_id")
                else None
            )
        except (Warehouse.DoesNotExist, Product.DoesNotExist, StockBatch.DoesNotExist, PackagingUnit.DoesNotExist) as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        movement = adjust_stock(
            product=product,
            warehouse=warehouse,
            quantity=data["quantity"],
            packaging_unit=packaging_unit,
            adjustment_type=data["adjustment_type"],
            reason=data["reason"],
            batch=batch,
            notes=data.get("notes", ""),
            created_by=request.user,
        )

        return Response(StockMovementSerializer(movement).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# Stock Balance and Summary Calculation Views
# ---------------------------------------------------------------------------
class WarehouseStockBalanceView(APIView):
    """
    GET /api/v1/inventory/balances/warehouse/
    Returns active product and batch balances for warehouses.
    Computed directly from the immutable StockMovement ledger.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        warehouse_id = request.query_params.get("warehouse_id")
        product_id = request.query_params.get("product_id")

        wh_filter = Warehouse.objects.filter(is_active=True)
        if warehouse_id:
            wh_filter = wh_filter.filter(id=warehouse_id)

        warehouses = list(wh_filter)
        results = []

        products = Product.objects.filter(is_active=True)
        if product_id:
            products = products.filter(id=product_id)

        for wh in warehouses:
            wh_loc = StockLocation.get_warehouse_location(wh)
            for prod in products:
                # Total balance for product at this warehouse
                total_base = get_location_balance(wh_loc, product=prod)
                if total_base > 0 or not warehouse_id:
                    # Collect batch breakdowns
                    batches = StockBatch.objects.filter(warehouse=wh, product=prod)
                    batch_breakdowns = []
                    for b in batches:
                        b_bal = get_location_balance(wh_loc, product=prod, batch=b)
                        if b_bal > 0:
                            batch_breakdowns.append({
                                "batch_id": str(b.id),
                                "batch_number": b.batch_number,
                                "received_date": b.received_date,
                                "expiry_date": b.expiry_date,
                                "balance_eggs": b_bal,
                                "trays": b_bal // 30,
                                "cartons": b_bal // 360,
                            })

                    results.append({
                        "warehouse_id": str(wh.id),
                        "warehouse_name": wh.name,
                        "product_id": str(prod.id),
                        "product_name": prod.name,
                        "product_code": prod.product_code,
                        "egg_type": prod.egg_type,
                        "egg_type_display": prod.get_egg_type_display(),
                        "size": prod.size,
                        "size_display": prod.get_size_display(),
                        "balance_eggs": total_base,
                        "trays": total_base // 30,
                        "cartons": total_base // 360,
                        "batches": batch_breakdowns,
                    })

        return Response(results, status=status.HTTP_200_OK)


class SalesmanStockBalanceView(APIView):
    """
    GET /api/v1/inventory/balances/salesman/
    Returns active product balances for salesman mobile van stock.
    Salesmen may only access their own stock balance.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        salesman_id = request.query_params.get("salesman_id")

        if user.role == UserRole.SALESMAN:
            # Salesman cannot view another salesman's stock
            target_salesmen = [user]
        else:
            if salesman_id:
                target_salesmen = list(User.objects.filter(id=salesman_id, role=UserRole.SALESMAN, is_active=True))
            else:
                target_salesmen = list(User.objects.filter(role=UserRole.SALESMAN, is_active=True))

        product_id = request.query_params.get("product_id")
        products = Product.objects.filter(is_active=True)
        if product_id:
            products = products.filter(id=product_id)

        results = []
        for salesman in target_salesmen:
            salesman_loc = StockLocation.get_salesman_location(salesman)
            for prod in products:
                bal = get_location_balance(salesman_loc, product=prod)
                if bal > 0 or salesman_id:
                    results.append({
                        "salesman_id": salesman.id,
                        "salesman_name": salesman.get_full_name(),
                        "salesman_email": salesman.email,
                        "product_id": str(prod.id),
                        "product_name": prod.name,
                        "product_code": prod.product_code,
                        "egg_type": prod.egg_type,
                        "egg_type_display": prod.get_egg_type_display(),
                        "size": prod.size,
                        "size_display": prod.get_size_display(),
                        "balance_eggs": bal,
                        "trays": bal // 30,
                        "cartons": bal // 360,
                    })

        return Response(results, status=status.HTTP_200_OK)


class InventorySummaryView(APIView):
    """
    GET /api/v1/inventory/summary/
    High-level inventory metrics:
      - Warehouse stock
      - Salesman stock
      - Damaged / quarantine stock
      - Total sellable stock
      - Low-stock alerts
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        LOW_STOCK_THRESHOLD_EGGS = 3600  # 10 cartons (3,600 eggs)

        wh_locations = StockLocation.objects.filter(location_type=StockLocationType.WAREHOUSE)
        salesman_locations = StockLocation.objects.filter(location_type=StockLocationType.SALESMAN)
        damaged_loc = StockLocation.get_damaged_location()

        total_warehouse_stock = 0
        total_salesman_stock = 0
        total_damaged_stock = 0

        # Damaged stock
        total_damaged_stock = get_location_balance(damaged_loc)

        products = Product.objects.filter(is_active=True)
        product_summaries = []
        low_stock_products = []

        for prod in products:
            prod_wh_stock = sum(get_location_balance(loc, product=prod) for loc in wh_locations)
            prod_sm_stock = sum(get_location_balance(loc, product=prod) for loc in salesman_locations)
            prod_dmg_stock = get_location_balance(damaged_loc, product=prod)

            prod_sellable = prod_wh_stock + prod_sm_stock
            prod_total = prod_sellable + prod_dmg_stock

            total_warehouse_stock += prod_wh_stock
            total_salesman_stock += prod_sm_stock

            is_low = prod_sellable < LOW_STOCK_THRESHOLD_EGGS

            summary_item = {
                "product_id": str(prod.id),
                "product_name": prod.name,
                "product_code": prod.product_code,
                "egg_type": prod.egg_type,
                "egg_type_display": prod.get_egg_type_display(),
                "size": prod.size,
                "size_display": prod.get_size_display(),
                "warehouse_stock_eggs": prod_wh_stock,
                "salesman_stock_eggs": prod_sm_stock,
                "sellable_stock_eggs": prod_sellable,
                "damaged_stock_eggs": prod_dmg_stock,
                "total_stock_eggs": prod_total,
                "sellable_trays": prod_sellable // 30,
                "sellable_cartons": prod_sellable // 360,
                "is_low_stock": is_low,
            }
            product_summaries.append(summary_item)

            if is_low:
                low_stock_products.append(summary_item)

        total_sellable = total_warehouse_stock + total_salesman_stock

        return Response(
            {
                "total_warehouse_stock_eggs": total_warehouse_stock,
                "total_salesman_stock_eggs": total_salesman_stock,
                "total_sellable_stock_eggs": total_sellable,
                "total_damaged_stock_eggs": total_damaged_stock,
                "total_system_stock_eggs": total_sellable + total_damaged_stock,
                "total_sellable_trays": total_sellable // 30,
                "total_sellable_cartons": total_sellable // 360,
                "low_stock_threshold_eggs": LOW_STOCK_THRESHOLD_EGGS,
                "low_stock_count": len(low_stock_products),
                "low_stock_products": low_stock_products,
                "product_summaries": product_summaries,
            },
            status=status.HTTP_200_OK,
        )


class LowStockAlertView(APIView):
    """
    GET /api/v1/inventory/low-stock/
    Returns products that are below the reorder threshold (3,600 eggs = 10 cartons).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        summary_view = InventorySummaryView()
        response = summary_view.get(request)
        return Response(response.data.get("low_stock_products", []), status=status.HTTP_200_OK)


