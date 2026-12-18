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
from decimal import Decimal
import mimetypes
from pathlib import Path
import django
from django.conf import settings
from django.db import connection, models
from django.db.models import Count, IntegerField, OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.http import FileResponse, HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import (
    CashHandover,
    CashHandoverStatus,
    Customer,
    CustomerReturn,
    DailyClosing,
    DailyClosingStatus,
    DailyClosingStockItem,
    DamageRecord,
    Delivery,
    DeliveryItem,
    DeliveryStatus,
    Expense,
    ExpenseCategory,
    ExpenseStatus,
    Invoice,
    InvoiceItem,
    InvoiceSource,
    InvoicePaymentMode,
    InvoiceStatus,
    ManualStockTreatment,
    MovementType,
    OrderStatus,
    PackagingUnit,
    Payment,
    PaymentAllocation,
    PaymentMethod,
    PaymentStatus,
    Product,
    ProductPrice,
    ProductionBatch,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderStatus,
    ReturnRequestStatus,
    SalesOrder,
    SalesOrderItem,
    SalesType,
    StockBatch,
    StockLocation,
    StockLocationType,
    StockMovement,
    StockReturnRequest,
    VanReturn,
    Supplier,
    Bill,
    BillCategory,
    BillPayment,
    BillStatus,
    CountryOfOrigin,
    OriginBrandProduct,
    OriginEggGrade,
    OriginPackagingUnit,
    OriginStockAdjustment,
    OriginStockReceipt,
    OriginSupplier,
    User,
    UserRole,
    Warehouse,
)
from .permissions import (
    IsAdjustmentAdmin,
    IsBillPermission,
    IsCashHandoverPermission,
    IsCustomerPermission,
    IsDailyClosingPermission,
    IsDamageReportAllowed,
    IsDeliveryPermission,
    IsExpensePermission,
    IsFinancialDashboardPermission,
    IsInvoicePermission,
    IsOriginBrandProductAdminOrReadOnly,
    IsOriginCountryAdminOrReadOnly,
    IsOriginEggGradeAdminOrReadOnly,
    IsOriginPackagingUnitAdminOrReadOnly,
    IsOriginStockBalanceViewAllowed,
    IsOriginStockReceiptPermission,
    IsOriginSupplierPermission,
    IsPaymentPermission,
    IsPriceAdminOrReadOnly,
    IsProductCatalogAdminOrReadOnly,
    IsPurchaseOrderPermission,
    IsReturnRequestAllowed,
    IsVanReturnAllowed,
    IsFinancialManagementPermission,
    IsSalesOrderPermission,
    IsStockReceivingAllowed,
    IsStockTransferAllowed,
    IsSupplierPermission,
    IsUserManagementAllowed,
    IsWarehouseAdminOrReadOnly,
    IsWarehouseStockViewAllowed,
)
from .throttling import LoginRateThrottle
from .serializers import (
    BillCreateInputSerializer,
    BillPaymentInputSerializer,
    BillPaymentSerializer,
    BillSerializer,
    CompanyTaxProfileUpdateSerializer,
    CountryOfOriginSerializer,
    CashHandoverConfirmInputSerializer,
    CashHandoverCreateInputSerializer,
    CashHandoverSerializer,
    CustomTokenObtainPairSerializer,
    CustomerSerializer,
    DailyClosingCreateInputSerializer,
    DailyClosingReopenInputSerializer,
    DailyClosingReviewInputSerializer,
    DailyClosingSerializer,
    DailyClosingStockItemSerializer,
    DamageRecordInputSerializer,
    DamageRecordSerializer,
    DeliveryCreateInputSerializer,
    DeliveryItemInputSerializer,
    DeliveryItemSerializer,
    DeliverySerializer,
    DirectSaleInputSerializer,
    ExpenseActionInputSerializer,
    ExpenseCreateInputSerializer,
    ExpenseSerializer,
    InvoiceItemSerializer,
    InvoiceSerializer,
    InvoiceVoidInputSerializer,
    ManualInvoiceCreateInputSerializer,
    ManualInvoiceUpdateInputSerializer,
    ManualReconcileInputSerializer,
    OrderLineInputSerializer,
    OriginBrandProductSerializer,
    OriginEggGradeSerializer,
    OriginPackagingUnitSerializer,
    OriginStockAdjustmentSerializer,
    OriginStockReceiptCreateSerializer,
    OriginStockReceiptEditSerializer,
    OriginStockReceiptReverseSerializer,
    OriginStockReceiptSerializer,
    OriginSupplierSerializer,
    PackagingUnitSerializer,
    PaymentAllocateInputSerializer,
    PaymentAllocationSerializer,
    PaymentCreateInputSerializer,
    PaymentReverseInputSerializer,
    PaymentSerializer,
    ProductPriceSerializer,
    ProductSerializer,
    ProductionBatchSerializer,
    ProductionCreateInputSerializer,
    ProductionReverseInputSerializer,
    PurchaseOrderCancelInputSerializer,
    PurchaseOrderCreateInputSerializer,
    PurchaseOrderItemSerializer,
    PurchaseOrderRejectInputSerializer,
    PurchaseOrderSerializer,
    PurchaseOrderUpdateInputSerializer,
    SalesOrderCreateInputSerializer,
    SalesOrderItemSerializer,
    SalesOrderSerializer,
    StockAdjustmentInputSerializer,
    StockBatchSerializer,
    StockLocationSerializer,
    StockMovementReverseInputSerializer,
    StockMovementSerializer,
    StockReceiveInputSerializer,
    StockReturnCreateInputSerializer,
    StockReturnRequestSerializer,
    VanReturnCreateInputSerializer,
    VanReturnSerializer,
    VanReturnVerifyInputSerializer,
    CustomerReturnSerializer,
    CustomerReturnCreateInputSerializer,
    StockTransferInputSerializer,
    SupplierSerializer,
    UserAdminCreateSerializer,
    UserAdminUpdateSerializer,
    UserMeUpdateSerializer,
    UserPublicSerializer,
    WarehouseSerializer,
)
from .payment_service import (
    allocate_payment,
    approve_expense,
    confirm_cash_handover,
    create_cash_handover,
    generate_payment_receipt_pdf,
    get_customer_account_balance,
    get_customer_statement,
    get_owner_dashboard_metrics,
    record_expense,
    record_payment,
    reject_expense,
    reverse_payment,
)
from .report_service import (
    export_collections_csv,
    export_daily_sales_csv,
    export_outstanding_receivables_csv,
    export_statement_csv,
    export_statement_pdf,
    export_statement_xlsx,
)
from .sales_service import (
    approve_sales_order,
    calculate_line_amounts,
    create_delivery,
    create_direct_sale,
    create_manual_invoice,
    create_sales_order,
    generate_invoice_for_delivery,
    generate_invoice_pdf,
    get_company_tax_profile,
    prepare_sales_order,
    reconcile_manual_reference,
    void_invoice,
    update_company_tax_profile,
    update_manual_invoice,
)
from .closing_service import (
    create_or_update_daily_closing,
    generate_daily_closing_preview,
    get_extended_owner_dashboard,
    reopen_daily_closing,
    review_daily_closing,
    submit_daily_closing,
)
from .finance_service import get_finance_overview_data
from .bill_service import create_bill, record_bill_payment
from .pdf_service import generate_bill_pdf, generate_purchase_order_pdf
from .purchase_service import (
    approve_purchase_order,
    cancel_purchase_order,
    create_purchase_order,
    reject_purchase_order,
    submit_purchase_order,
    update_purchase_order,
)
from .van_return_service import (
    approve_van_return,
    reject_van_return,
    reverse_van_return,
    submit_van_return,
    verify_van_return,
)
from .customer_return_service import (
    allocate_customer_credit,
    approve_customer_return,
    create_customer_return,
    refund_customer_credit,
    reject_customer_return,
    reverse_customer_return,
    verify_customer_return,
)
from .inventory_service import (
    adjust_stock,
    calculate_base_quantity,
    confirm_return_request,
    create_return_request,
    get_available_stock,
    get_location_balance,
    get_location_batch_breakdown,
    get_transfer_balance_snapshot,
    receive_stock,
    record_damage,
    reverse_stock_movement,
    transfer_batch_allocations_to_salesman,
    transfer_to_salesman,
)
from .production_service import (
    create_production_batch,
    reverse_production_batch,
)
from .inventory_report_service import (
    export_inventory_report_csv,
    get_connected_inventory_reports,
)
from .origin_service import (
    edit_origin_shipment,
    get_origin_stock_balances,
    receive_origin_stock,
    resolve_brand_product,
    reverse_origin_shipment,
    sync_catalog_products_to_origin_brands,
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

        valid_invoice_statuses = [InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID]
        zero_decimal = Value(Decimal("0.00"), output_field=models.DecimalField(max_digits=12, decimal_places=2))

        invoiced_subquery = (
            Invoice.objects.filter(
                customer=OuterRef("pk"),
                status__in=valid_invoice_statuses,
            )
            .values("customer")
            .annotate(total=Sum("total_amount"))
            .values("total")[:1]
        )
        credit_sales_subquery = (
            Invoice.objects.filter(
                customer=OuterRef("pk"),
                status__in=valid_invoice_statuses,
                payment_mode=InvoicePaymentMode.CREDIT,
            )
            .values("customer")
            .annotate(total=Sum("total_amount"))
            .values("total")[:1]
        )
        payments_subquery = (
            Payment.objects.filter(
                customer=OuterRef("pk"),
                status=PaymentStatus.CONFIRMED,
            )
            .values("customer")
            .annotate(total=Sum("amount"))
            .values("total")[:1]
        )

        return (
            qs.select_related("assigned_salesman")
            .annotate(
                annotated_total_invoiced=Coalesce(Subquery(invoiced_subquery), zero_decimal),
                annotated_total_credit_sales=Coalesce(Subquery(credit_sales_subquery), zero_decimal),
                annotated_total_payments=Coalesce(Subquery(payments_subquery), zero_decimal),
            )
            .order_by("name")
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.has_business_history:
            instance.is_active = False
            instance.save(update_fields=["is_active", "updated_at"])
            return Response(
                {
                    "detail": "Customer has active business history; account deactivated rather than deleted."
                },
                status=status.HTTP_200_OK,
            )
        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        customer = self.get_object()
        customer.is_active = True
        customer.save(update_fields=["is_active", "updated_at"])
        serializer = self.get_serializer(self.get_queryset().get(pk=customer.pk))
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        customer = self.get_object()
        customer.is_active = False
        customer.save(update_fields=["is_active", "updated_at"])
        serializer = self.get_serializer(self.get_queryset().get(pk=customer.pk))
        return Response(serializer.data, status=status.HTTP_200_OK)


# ---------------------------------------------------------------------------
# Day 3: Supplier Management ViewSet
# ---------------------------------------------------------------------------
class SupplierViewSet(viewsets.ModelViewSet):
    """
    CRUD API for centralized egg suppliers and poultry farms.
    Owner-only create, edit, activate, deactivate, and safe delete.
    """

    serializer_class = SupplierSerializer
    permission_classes = [IsAuthenticated, IsSupplierPermission]

    def get_queryset(self):
        user = self.request.user
        if not user or not user.is_authenticated or user.role == UserRole.SALESMAN:
            return Supplier.objects.none()

        qs = Supplier.objects.all()
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(name__icontains=search)
                | models.Q(supplier_code__icontains=search)
                | models.Q(phone__icontains=search)
                | models.Q(contact_person__icontains=search)
                | models.Q(city__icontains=search)
                | models.Q(country__icontains=search)
                | models.Q(trn__icontains=search)
            )

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            if is_active.lower() in ("true", "1"):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ("false", "0"):
                qs = qs.filter(is_active=False)

        return qs.order_by("name")

    def _sync_linked_origin_suppliers(self, supplier):
        for osup in supplier.linked_origin_suppliers.all():
            osup.name = supplier.name
            osup.contact_person = supplier.contact_person or ""
            osup.phone = supplier.phone or ""
            osup.email = supplier.email or ""
            osup.address = supplier.address or ""
            osup.is_active = supplier.is_active
            osup.save(
                update_fields=[
                    "name",
                    "contact_person",
                    "phone",
                    "email",
                    "address",
                    "is_active",
                    "updated_at",
                ]
            )

    def perform_update(self, serializer):
        supplier = serializer.save()
        self._sync_linked_origin_suppliers(supplier)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.has_business_history:
            instance.is_active = False
            instance.save(update_fields=["is_active", "updated_at"])
            self._sync_linked_origin_suppliers(instance)
            return Response(
                {
                    "detail": (
                        f"Supplier '{instance.name}' has historical transactions "
                        "and was deactivated instead of deleted."
                    )
                },
                status=status.HTTP_200_OK,
            )
        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        supplier = self.get_object()
        supplier.is_active = True
        supplier.save(update_fields=["is_active", "updated_at"])
        self._sync_linked_origin_suppliers(supplier)
        return Response(self.get_serializer(supplier).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        supplier = self.get_object()
        supplier.is_active = False
        supplier.save(update_fields=["is_active", "updated_at"])
        self._sync_linked_origin_suppliers(supplier)
        return Response(self.get_serializer(supplier).data, status=status.HTTP_200_OK)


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
    permission_classes = [IsAuthenticated, IsWarehouseStockViewAllowed]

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
            "batch__origin_supplier",
            "batch__country_of_origin",
            "batch__source_receipt",
            "source_location",
            "destination_location",
            "packaging_unit",
            "production_batch",
            "cancelled_by",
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

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsAdjustmentAdmin])
    def reverse(self, request, pk=None):
        movement = self.get_object()
        serializer = StockMovementReverseInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rev = reverse_stock_movement(
            movement=movement,
            reason=serializer.validated_data["reason"],
            reversed_by=request.user,
        )
        return Response(StockMovementSerializer(rev).data, status=status.HTTP_201_CREATED)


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

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(return_number__icontains=search)
                | models.Q(product__name__icontains=search)
                | models.Q(salesman__first_name__icontains=search)
                | models.Q(salesman__last_name__icontains=search)
                | models.Q(reason__icontains=search)
            )

        return qs.order_by("-created_at")

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsAdjustmentAdmin])
    def reverse(self, request, pk=None):
        movement = self.get_object()
        serializer = StockMovementReverseInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rev = reverse_stock_movement(
            movement=movement,
            reason=serializer.validated_data["reason"],
            reversed_by=request.user,
        )
        return Response(StockMovementSerializer(rev).data, status=status.HTTP_201_CREATED)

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


class VanReturnViewSet(viewsets.ModelViewSet):
    """
    Van GRV (Good Return) & Damaged Stock Return Verification and Approval workflow.
      - SALESMAN: submit & view own van returns
      - WAREHOUSE / ACCOUNTANT: view & record physical verification
      - OWNER: direct create, verify, approve, reject, reverse
      - MANAGER: view-only
    """

    serializer_class = VanReturnSerializer
    permission_classes = [IsAuthenticated, IsVanReturnAllowed]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        qs = (
            VanReturn.objects.select_related(
                "salesman",
                "warehouse",
                "submitted_by",
                "verified_by",
                "approved_by",
                "rejected_by",
                "reversed_by",
            )
            .prefetch_related(
                "items__product",
                "items__batch__country_of_origin",
                "items__batch__origin_supplier",
                "items__packaging_unit",
                "audit_logs__actor",
            )
            .all()
        )
        if user.role == UserRole.SALESMAN:
            qs = qs.filter(salesman=user)

        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)

        salesman_param = self.request.query_params.get("salesman")
        if salesman_param and user.role != UserRole.SALESMAN:
            qs = qs.filter(salesman_id=salesman_param)

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(return_number__icontains=search)
                | models.Q(salesman__first_name__icontains=search)
                | models.Q(salesman__last_name__icontains=search)
                | models.Q(notes__icontains=search)
            )
        return qs.order_by("-created_at")

    def create(self, request, *args, **kwargs):
        inp = VanReturnCreateInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = inp.validated_data

        is_direct = request.user.role == UserRole.OWNER and bool(data.get("salesman_id"))
        if request.user.role == UserRole.SALESMAN:
            salesman_user = request.user
        elif request.user.role == UserRole.OWNER:
            if not data.get("salesman_id"):
                return Response({"salesman_id": "Please select a salesman / van."}, status=status.HTTP_400_BAD_REQUEST)
            salesman_user = User.objects.filter(id=data["salesman_id"], role=UserRole.SALESMAN).first()
            if not salesman_user:
                return Response({"salesman_id": "Invalid salesman selected."}, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response(
                {"detail": "Only Salesmen or the Owner can submit van return entries."},
                status=status.HTTP_403_FORBIDDEN,
            )

        warehouse = Warehouse.objects.filter(id=data["warehouse_id"]).first()
        if not warehouse:
            return Response({"warehouse_id": "Warehouse not found."}, status=status.HTTP_400_BAD_REQUEST)

        van_return = submit_van_return(
            salesman=salesman_user,
            warehouse=warehouse,
            items_data=data["items"],
            submitted_by=request.user,
            notes=data.get("notes", ""),
            idempotency_key=data.get("idempotency_key"),
            is_direct_owner_entry=is_direct,
            auto_approve=bool(data.get("auto_approve", False)),
        )
        return Response(VanReturnSerializer(van_return).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        if request.user.role not in (UserRole.WAREHOUSE, UserRole.ACCOUNTANT, UserRole.OWNER):
            return Response(
                {"detail": "Only Warehouse, Accountant, or Owner can verify physical return quantities."},
                status=status.HTTP_403_FORBIDDEN,
            )
        vr = self.get_object()
        inp = VanReturnVerifyInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = inp.validated_data
        updated = verify_van_return(
            van_return=vr,
            verified_items_data=data["items"],
            verified_by=request.user,
            discrepancy_reason=data.get("discrepancy_reason", ""),
            notes=data.get("notes", ""),
        )
        return Response(VanReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can give final approval for van returns."},
                status=status.HTTP_403_FORBIDDEN,
            )
        vr = self.get_object()
        updated = approve_van_return(
            van_return=vr,
            approved_by=request.user,
            notes=request.data.get("notes", ""),
        )
        return Response(VanReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can reject van returns."},
                status=status.HTTP_403_FORBIDDEN,
            )
        vr = self.get_object()
        updated = reject_van_return(
            van_return=vr,
            rejected_by=request.user,
            rejection_reason=request.data.get("rejection_reason", ""),
        )
        return Response(VanReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def reverse(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can reverse an approved van return."},
                status=status.HTTP_403_FORBIDDEN,
            )
        vr = self.get_object()
        updated = reverse_van_return(
            van_return=vr,
            reversed_by=request.user,
            reason=request.data.get("reason", ""),
        )
        return Response(VanReturnSerializer(updated).data, status=status.HTTP_200_OK)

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


class VanReturnViewSet(viewsets.ModelViewSet):
    """
    Van GRV (Good Return) & Damaged Stock Return Verification and Approval workflow.
      - SALESMAN: submit & view own van returns
      - WAREHOUSE / ACCOUNTANT: view & record physical verification
      - OWNER: direct create, verify, approve, reject, reverse
      - MANAGER: view-only
    """

    serializer_class = VanReturnSerializer
    permission_classes = [IsAuthenticated, IsVanReturnAllowed]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        qs = (
            VanReturn.objects.select_related(
                "salesman",
                "warehouse",
                "submitted_by",
                "verified_by",
                "approved_by",
                "rejected_by",
                "reversed_by",
            )
            .prefetch_related(
                "items__product",
                "items__batch__country_of_origin",
                "items__batch__origin_supplier",
                "items__packaging_unit",
                "audit_logs__actor",
            )
            .all()
        )
        if user.role == UserRole.SALESMAN:
            qs = qs.filter(salesman=user)

        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)

        salesman_param = self.request.query_params.get("salesman")
        if salesman_param and user.role != UserRole.SALESMAN:
            qs = qs.filter(salesman_id=salesman_param)

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(return_number__icontains=search)
                | models.Q(salesman__first_name__icontains=search)
                | models.Q(salesman__last_name__icontains=search)
                | models.Q(notes__icontains=search)
            )
        return qs.order_by("-created_at")

    def create(self, request, *args, **kwargs):
        inp = VanReturnCreateInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = inp.validated_data

        is_direct = request.user.role == UserRole.OWNER and bool(data.get("salesman_id"))
        if request.user.role == UserRole.SALESMAN:
            salesman_user = request.user
        elif request.user.role == UserRole.OWNER:
            if not data.get("salesman_id"):
                return Response({"salesman_id": "Please select a salesman / van."}, status=status.HTTP_400_BAD_REQUEST)
            salesman_user = User.objects.filter(id=data["salesman_id"], role=UserRole.SALESMAN).first()
            if not salesman_user:
                return Response({"salesman_id": "Invalid salesman selected."}, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response(
                {"detail": "Only Salesmen or the Owner can submit van return entries."},
                status=status.HTTP_403_FORBIDDEN,
            )

        warehouse = Warehouse.objects.filter(id=data["warehouse_id"]).first()
        if not warehouse:
            return Response({"warehouse_id": "Warehouse not found."}, status=status.HTTP_400_BAD_REQUEST)

        van_return = submit_van_return(
            salesman=salesman_user,
            warehouse=warehouse,
            items_data=data["items"],
            submitted_by=request.user,
            notes=data.get("notes", ""),
            idempotency_key=data.get("idempotency_key"),
            is_direct_owner_entry=is_direct,
            auto_approve=bool(data.get("auto_approve", False)),
        )
        return Response(VanReturnSerializer(van_return).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        if request.user.role not in (UserRole.WAREHOUSE, UserRole.ACCOUNTANT, UserRole.OWNER):
            return Response(
                {"detail": "Only Warehouse, Accountant, or Owner can verify physical return quantities."},
                status=status.HTTP_403_FORBIDDEN,
            )
        vr = self.get_object()
        inp = VanReturnVerifyInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = inp.validated_data
        updated = verify_van_return(
            van_return=vr,
            verified_items_data=data["items"],
            verified_by=request.user,
            discrepancy_reason=data.get("discrepancy_reason", ""),
            notes=data.get("notes", ""),
        )
        return Response(VanReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can give final approval for van returns."},
                status=status.HTTP_403_FORBIDDEN,
            )
        vr = self.get_object()
        updated = approve_van_return(
            van_return=vr,
            approved_by=request.user,
            notes=request.data.get("notes", ""),
        )
        return Response(VanReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can reject van returns."},
                status=status.HTTP_403_FORBIDDEN,
            )
        vr = self.get_object()
        updated = reject_van_return(
            van_return=vr,
            rejected_by=request.user,
            rejection_reason=request.data.get("rejection_reason", ""),
        )
        return Response(VanReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def reverse(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can reverse an approved van return."},
                status=status.HTTP_403_FORBIDDEN,
            )
        vr = self.get_object()
        updated = reverse_van_return(
            van_return=vr,
            reversed_by=request.user,
            reason=request.data.get("reason", ""),
        )
        return Response(VanReturnSerializer(updated).data, status=status.HTTP_200_OK)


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

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(damage_number__icontains=search)
                | models.Q(product__name__icontains=search)
                | models.Q(reason__icontains=search)
                | models.Q(notes__icontains=search)
            )

        return qs.order_by("-created_at")

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsAdjustmentAdmin])
    def reverse(self, request, pk=None):
        movement = self.get_object()
        serializer = StockMovementReverseInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rev = reverse_stock_movement(
            movement=movement,
            reason=serializer.validated_data["reason"],
            reversed_by=request.user,
        )
        return Response(StockMovementSerializer(rev).data, status=status.HTTP_201_CREATED)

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
            idempotency_key=data.get("idempotency_key"),
        )

        return Response(StockMovementSerializer(movement).data, status=status.HTTP_201_CREATED)


class StockTransferView(APIView):
    """
    POST /api/v1/inventory/issue/
    Issues/transfers stock from warehouse to salesman mobile van.
    Supports single-line or multi-line `items` batch allocation.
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
        except (User.DoesNotExist, Warehouse.DoesNotExist) as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        if data.get("items"):
            movements = transfer_batch_allocations_to_salesman(
                salesman_user=salesman_user,
                warehouse=warehouse,
                items=data["items"],
                reference_number=data.get("reference_number", ""),
                notes=data.get("notes", ""),
                created_by=request.user,
                transfer_date=data.get("transfer_date"),
                idempotency_key=data.get("idempotency_key"),
            )
            return Response(
                {
                    "count": len(movements),
                    "movements": StockMovementSerializer(movements, many=True).data,
                },
                status=status.HTTP_201_CREATED,
            )

        try:
            product = Product.objects.get(id=data["product_id"])
            batch = StockBatch.objects.get(id=data["batch_id"]) if data.get("batch_id") else None
            packaging_unit = (
                PackagingUnit.objects.get(id=data["packaging_unit_id"])
                if data.get("packaging_unit_id")
                else None
            )
        except (Product.DoesNotExist, StockBatch.DoesNotExist, PackagingUnit.DoesNotExist) as e:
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
            transfer_date=data.get("transfer_date"),
            idempotency_key=data.get("idempotency_key"),
        )

        payload = StockMovementSerializer(movement).data
        payload.update(get_transfer_balance_snapshot(warehouse, salesman_user, product))
        return Response(payload, status=status.HTTP_201_CREATED)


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
            quantity=data.get("quantity"),
            packaging_unit=packaging_unit,
            adjustment_type=data.get("adjustment_type"),
            reason=data["reason"],
            batch=batch,
            notes=data.get("notes", ""),
            created_by=request.user,
            actual_quantity=data.get("actual_quantity"),
            idempotency_key=data.get("idempotency_key"),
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

    permission_classes = [IsAuthenticated, IsWarehouseStockViewAllowed]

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
                # Reconciled total + batch breakdown for product at this warehouse
                breakdown = get_location_batch_breakdown(wh_loc, product=prod)
                total_base = breakdown["total_eggs"]
                if total_base > 0 or not warehouse_id:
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
                        "eggs_per_pack": prod.resolved_eggs_per_pack,
                        "balance_eggs": total_base,
                        "trays": total_base // 30,
                        "cartons": total_base // 360,
                        "legacy_unbatched_eggs": breakdown["legacy_unbatched_eggs"],
                        "batches": breakdown["batches"],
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
        date_str = request.query_params.get("date")
        target_date = timezone.localdate()
        if date_str:
            try:
                target_date = timezone.datetime.strptime(date_str, "%Y-%m-%d").date()
            except ValueError:
                return Response({"detail": "Invalid date format. Use YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)

        products = Product.objects.filter(is_active=True)
        if product_id:
            products = products.filter(id=product_id)

        def _fmt_units(eggs: int, epp: int, epc: int) -> dict:
            cartons = eggs // epc if epc > 0 else 0
            rem_after_ctn = eggs % epc if epc > 0 else eggs
            pieces = eggs // epp if epp > 0 else eggs
            rem_pieces = rem_after_ctn // epp if epp > 0 else 0
            rem_eggs = rem_after_ctn % epp if epp > 0 else 0
            return {
                "eggs": eggs,
                "pieces": pieces,
                "cartons": cartons,
                "cartons_decimal": round(eggs / epc, 2) if epc > 0 else 0,
                "remainder_pieces": rem_pieces,
                "remainder_eggs": rem_eggs,
            }

        results = []
        for salesman in target_salesmen:
            salesman_loc = StockLocation.get_salesman_location(salesman)
            for prod in products:
                breakdown = get_location_batch_breakdown(salesman_loc, product=prod)
                bal = breakdown["total_eggs"]
                epp = prod.resolved_eggs_per_piece
                ppc = prod.resolved_pieces_per_carton
                epc = prod.resolved_eggs_per_carton

                # Compute opening & daily activity on salesman_loc for this product
                prior_in = (
                    StockMovement.objects.filter(
                        destination_location=salesman_loc,
                        product=prod,
                        movement_date__lt=target_date,
                    ).aggregate(total=models.Sum("base_quantity"))["total"]
                    or 0
                )
                prior_out = (
                    StockMovement.objects.filter(
                        source_location=salesman_loc,
                        product=prod,
                        movement_date__lt=target_date,
                    ).aggregate(total=models.Sum("base_quantity"))["total"]
                    or 0
                )
                opening_eggs = max(0, int(prior_in) - int(prior_out))

                today_in = StockMovement.objects.filter(
                    destination_location=salesman_loc,
                    product=prod,
                    movement_date=target_date,
                    is_reversed=False,
                )
                today_out = StockMovement.objects.filter(
                    source_location=salesman_loc,
                    product=prod,
                    movement_date=target_date,
                    is_reversed=False,
                )
                prod_in_eggs = (
                    today_in.filter(movement_type=MovementType.PRODUCTION_OUTPUT).aggregate(
                        total=models.Sum("base_quantity")
                    )["total"]
                    or 0
                )
                add_in_eggs = (
                    today_in.filter(movement_type__in=[MovementType.TRANSFER, MovementType.ADJUSTMENT]).aggregate(
                        total=models.Sum("base_quantity")
                    )["total"]
                    or 0
                )
                sold_eggs = (
                    today_out.filter(movement_type=MovementType.SALE).aggregate(
                        total=models.Sum("base_quantity")
                    )["total"]
                    or 0
                )
                good_ret_eggs = (
                    today_out.filter(movement_type=MovementType.RETURN).aggregate(
                        total=models.Sum("base_quantity")
                    )["total"]
                    or 0
                )
                damaged_eggs = (
                    today_out.filter(movement_type=MovementType.DAMAGE).aggregate(
                        total=models.Sum("base_quantity")
                    )["total"]
                    or 0
                )

                has_activity = any(
                    v > 0
                    for v in (
                        bal,
                        opening_eggs,
                        prod_in_eggs,
                        add_in_eggs,
                        sold_eggs,
                        good_ret_eggs,
                        damaged_eggs,
                    )
                )
                if has_activity or salesman_id:
                    results.append({
                        "salesman_id": salesman.id,
                        "salesman_name": salesman.get_full_name() or salesman.email,
                        "salesman_email": salesman.email,
                        "product_id": str(prod.id),
                        "product_name": prod.name,
                        "product_code": prod.product_code,
                        "egg_type": prod.egg_type,
                        "egg_type_display": prod.get_egg_type_display(),
                        "size": prod.size,
                        "size_display": prod.get_size_display(),
                        "eggs_per_piece": epp,
                        "pieces_per_carton": ppc,
                        "eggs_per_carton": epc,
                        "eggs_per_pack": epc,
                        "balance_eggs": bal,
                        "trays": bal // epp if epp > 0 else bal,
                        "cartons": bal // epc if epc > 0 else 0,
                        "pieces": bal // epp if epp > 0 else bal,
                        "cartons_decimal": round(bal / epc, 2) if epc > 0 else 0,
                        "opening_stock": _fmt_units(opening_eggs, epp, epc),
                        "received_from_production": _fmt_units(int(prod_in_eggs), epp, epc),
                        "additional_received": _fmt_units(int(add_in_eggs), epp, epc),
                        "sold_stock": _fmt_units(int(sold_eggs), epp, epc),
                        "good_returns": _fmt_units(int(good_ret_eggs), epp, epc),
                        "damaged_stock": _fmt_units(int(damaged_eggs), epp, epc),
                        "remaining_stock": _fmt_units(bal, epp, epc),
                        "legacy_unbatched_eggs": breakdown["legacy_unbatched_eggs"],
                        "batches": breakdown["batches"],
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

    permission_classes = [IsAuthenticated, IsWarehouseStockViewAllowed]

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

    permission_classes = [IsAuthenticated, IsWarehouseStockViewAllowed]

    def get(self, request):
        summary_view = InventorySummaryView()
        response = summary_view.get(request)
        return Response(response.data.get("low_stock_products", []), status=status.HTTP_200_OK)


# ===========================================================================
# Day 5: Sales Orders, Deliveries & Invoices Views
# ===========================================================================
class SalesOrderViewSet(viewsets.ModelViewSet):
    """
    CRUD and workflow management for Sales Orders.
    Roles:
      - Salesman: create, view assigned/own orders, cannot approve
      - Manager/Owner: full CRUD, approve, manage all orders
      - Warehouse: view orders, mark preparing
    """

    serializer_class = SalesOrderSerializer
    permission_classes = [IsSalesOrderPermission]

    def get_queryset(self):
        user = self.request.user
        qs = (
            SalesOrder.objects.select_related("customer", "salesman", "created_by", "approved_by")
            .prefetch_related("items__product", "items__packaging_unit")
            .order_by("-created_at")
        )
        if user.is_authenticated and user.role == UserRole.SALESMAN:
            qs = qs.filter(models.Q(salesman=user) | models.Q(customer__assigned_salesman=user))

        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.upper())

        sales_type_param = self.request.query_params.get("sales_type")
        if sales_type_param:
            qs = qs.filter(sales_type=sales_type_param.upper())

        customer_id = self.request.query_params.get("customer_id")
        if customer_id:
            qs = qs.filter(customer_id=customer_id)

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                models.Q(order_number__icontains=search)
                | models.Q(customer__name__icontains=search)
                | models.Q(customer__phone__icontains=search)
            )

        return qs

    def create(self, request, *args, **kwargs):
        serializer = SalesOrderCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        salesman_id = data.get("salesman_id")
        if request.user.role == UserRole.SALESMAN:
            salesman_id = request.user.id

        order = create_sales_order(
            customer_id=data["customer_id"],
            salesman_id=salesman_id,
            items_data=data["items"],
            created_by=request.user,
            notes=data.get("notes", ""),
            idempotency_key=data.get("idempotency_key"),
        )
        output_serializer = self.get_serializer(order)
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        """Manager or Owner approves a pending order."""
        if request.user.role not in [UserRole.OWNER, UserRole.MANAGER]:
            return Response(
                {"error": "Only Managers and Owners can approve sales orders."},
                status=status.HTTP_403_FORBIDDEN,
            )
        order = self.get_object()
        updated_order = approve_sales_order(order, approved_by=request.user)
        return Response(self.get_serializer(updated_order).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="prepare")
    def prepare(self, request, pk=None):
        """Warehouse or Manager marks order as preparing in warehouse."""
        if request.user.role not in [UserRole.OWNER, UserRole.MANAGER, UserRole.WAREHOUSE]:
            return Response(
                {"error": "Only Warehouse staff, Managers, or Owners can prepare orders."},
                status=status.HTTP_403_FORBIDDEN,
            )
        order = self.get_object()
        updated_order = prepare_sales_order(order, user=request.user)
        return Response(self.get_serializer(updated_order).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="deliver")
    def deliver(self, request, pk=None):
        """
        Record actual delivery (full or partial) against this sales order.
        Atomically creates a Delivery, deducts stock via StockMovement(movement_type='SALE'),
        updates remaining quantities, and generates a corresponding Tax Invoice.
        """
        order = self.get_object()
        serializer = DeliveryCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        warehouse_id = data.get("warehouse_id")
        delivery, invoice = create_delivery(
            order=order,
            items_delivered_data=data["items"],
            delivered_by=request.user,
            warehouse_id=warehouse_id,
            notes=data.get("notes", ""),
            payment_mode=data.get("payment_mode", "CREDIT"),
        )

        return Response(
            {
                "delivery": DeliverySerializer(delivery).data,
                "invoice": InvoiceSerializer(invoice).data,
                "order": SalesOrderSerializer(order).data,
            },
            status=status.HTTP_201_CREATED,
        )


class DeliveryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only audit view for Delivery slips.
    Deliveries are created through order execution or direct van sales.
    """

    serializer_class = DeliverySerializer
    permission_classes = [IsDeliveryPermission]

    def get_queryset(self):
        user = self.request.user
        qs = (
            Delivery.objects.select_related("order__customer", "salesman", "warehouse", "delivered_by")
            .prefetch_related("items__order_item__product", "items__order_item__packaging_unit")
            .order_by("-created_at")
        )
        if user.is_authenticated and user.role == UserRole.SALESMAN:
            qs = qs.filter(salesman=user)

        order_id = self.request.query_params.get("order_id")
        if order_id:
            qs = qs.filter(order_id=order_id)

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                models.Q(delivery_number__icontains=search)
                | models.Q(order__order_number__icontains=search)
                | models.Q(order__customer__name__icontains=search)
            )

        return qs


class InvoiceViewSet(viewsets.ModelViewSet):
    """
    Commercial Tax Invoices (Automatic & Manual).
    Supports listing, filtering, manual invoice creation, controlled manual invoice updates,
    Scenario C manual reference reconciliation, attachment viewing, and UAE VAT PDF generation.
    Finalized invoices cannot be deleted.
    """

    serializer_class = InvoiceSerializer
    permission_classes = [IsInvoicePermission]
    parser_classes = [JSONParser, FormParser, MultiPartParser]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        qs = (
            Invoice.objects.select_related(
                "customer",
                "customer__assigned_salesman",
                "sales_order",
                "sales_order__salesman",
                "delivery",
                "delivery__salesman",
                "stock_warehouse",
                "stock_salesman",
                "created_by",
                "updated_by",
                "cancelled_by",
            )
            .prefetch_related(
                "items__product",
                "items__packaging_unit",
                "items__country_of_origin",
                "audit_logs__actor",
                "allocations__payment",
                "allocations__payment__received_by",
            )
            .order_by("-invoice_date", "-created_at")
        )
        if user.is_authenticated and user.role == UserRole.SALESMAN:
            qs = qs.filter(
                models.Q(sales_order__salesman=user)
                | models.Q(stock_salesman=user)
                | models.Q(customer__assigned_salesman=user)
            )

        customer_id = self.request.query_params.get("customer_id") or self.request.query_params.get("customer")
        if customer_id:
            qs = qs.filter(customer_id=customer_id)

        status_param = self.request.query_params.get("status")
        if status_param:
            statuses = [s.strip().upper() for s in status_param.split(",") if s.strip()]
            if len(statuses) == 1:
                qs = qs.filter(status=statuses[0])
            elif len(statuses) > 1:
                qs = qs.filter(status__in=statuses)

        source_param = self.request.query_params.get("source")
        if source_param:
            qs = qs.filter(source=source_param.strip().upper())

        payment_mode_param = self.request.query_params.get("payment_mode")
        if payment_mode_param:
            modes = [m.strip().upper() for m in payment_mode_param.split(",") if m.strip()]
            if len(modes) == 1:
                qs = qs.filter(payment_mode=modes[0])
            elif len(modes) > 1:
                qs = qs.filter(payment_mode__in=modes)

        from_date = self.request.query_params.get("from_date")
        if from_date:
            qs = qs.filter(invoice_date__gte=from_date)

        to_date = self.request.query_params.get("to_date")
        if to_date:
            qs = qs.filter(invoice_date__lte=to_date)

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                models.Q(invoice_number__icontains=search)
                | models.Q(external_reference__icontains=search)
                | models.Q(customer__name__icontains=search)
                | models.Q(customer_name__icontains=search)
                | models.Q(sales_order__order_number__icontains=search)
            )

        return qs

    def create(self, request, *args, **kwargs):
        serializer = ManualInvoiceCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        attachment = request.FILES.get("attachment")

        invoice = create_manual_invoice(
            invoice_number=data["invoice_number"],
            invoice_date=data["invoice_date"],
            customer=data["customer_id"],
            items_data=data["items"],
            manual_entry_reason=data["manual_entry_reason"],
            stock_treatment=data["stock_treatment"],
            created_by=request.user,
            warehouse=data.get("warehouse_id"),
            salesman=data.get("salesman_id"),
            sales_order=data.get("sales_order_id"),
            delivery=data.get("delivery_id"),
            payment_mode=data.get("payment_mode", "CREDIT"),
            paid_amount=data.get("paid_amount"),
            payment_date=data.get("payment_date"),
            payment_reference=data.get("payment_reference", ""),
            existing_payment_id=data.get("existing_payment_id"),
            notes=data.get("notes", ""),
            attachment=attachment,
            idempotency_key=data.get("idempotency_key"),
            confirm_already_deducted=data.get("confirm_already_deducted", False),
        )
        return Response(self.get_serializer(invoice).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        invoice = self.get_object()
        serializer = ManualInvoiceUpdateInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        attachment = request.FILES.get("attachment")
        updated = update_manual_invoice(
            invoice=invoice,
            data=serializer.validated_data,
            updated_by=request.user,
            attachment=attachment,
        )
        return Response(self.get_serializer(updated).data, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        return Response(
            {"error": "Finalized tax invoices cannot be deleted."},
            status=status.HTTP_403_FORBIDDEN,
        )

    @action(detail=False, methods=["get"], url_path="check-number")
    def check_number(self, request):
        """Checks whether a manual invoice number is unique across all invoices."""
        raw_num = " ".join((request.query_params.get("invoice_number") or "").split())
        exclude_id = request.query_params.get("exclude_id")
        if not raw_num:
            return Response({"available": False, "message": "Enter an invoice number to verify."})

        qs = Invoice.objects.filter(
            models.Q(invoice_number__iexact=raw_num) | models.Q(external_reference__iexact=raw_num)
        )
        if exclude_id:
            qs = qs.exclude(id=exclude_id)
        existing = qs.first()
        if existing:
            return Response({
                "available": False,
                "existing_invoice_id": str(existing.id),
                "existing_invoice_number": existing.invoice_number,
                "message": (
                    f"Duplicate: '{raw_num}' already exists on {existing.invoice_number} "
                    f"({existing.get_source_display()}, {existing.invoice_date})."
                ),
            })
        return Response({"available": True, "message": f"'{raw_num}' is available."})

    @action(detail=True, methods=["post"], url_path="reconcile-manual")
    def reconcile_manual(self, request, pk=None):
        """
        Scenario C: Safely link a handwritten/manual reference & scan onto an existing
        CRM invoice without creating duplicate sales, stock movements, or payments.
        """
        invoice = self.get_object()
        serializer = ManualReconcileInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attachment = request.FILES.get("attachment")
        updated = reconcile_manual_reference(
            invoice=invoice,
            external_reference=serializer.validated_data["external_reference"],
            reason=serializer.validated_data["reason"],
            actor=request.user,
            attachment=attachment,
        )
        return Response(self.get_serializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["get"], url_path="attachment")
    def attachment(self, request, pk=None):
        """Download or view uploaded handwritten invoice photo/PDF."""
        invoice = self.get_object()
        if not invoice.attachment:
            return Response(
                {"error": "No handwritten invoice attachment uploaded for this invoice."},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            content_type, _ = mimetypes.guess_type(invoice.attachment.name)
            filename = Path(invoice.attachment.name).name
            response = FileResponse(
                invoice.attachment.open("rb"),
                content_type=content_type or "application/octet-stream",
            )
            response["Content-Disposition"] = f'inline; filename="{filename}"'
            return response
        except FileNotFoundError:
            return Response(
                {"error": "Attachment file could not be found on storage."},
                status=status.HTTP_404_NOT_FOUND,
            )

    @action(detail=True, methods=["post"], url_path="void")
    def void(self, request, pk=None):
        """
        Owner-only endpoint to void/cancel an invoice, reverse linked stock movements,
        and record a full audit trail without deleting the invoice.
        """
        if request.user.role != UserRole.OWNER:
            return Response(
                {"error": "Only the Owner is authorized to void or cancel invoices."},
                status=status.HTTP_403_FORBIDDEN,
            )
        invoice = self.get_object()
        serializer = InvoiceVoidInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        voided = void_invoice(
            invoice=invoice,
            actor=request.user,
            reason=serializer.validated_data["reason"],
        )
        return Response(self.get_serializer(voided).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["get"], url_path="pdf")
    def pdf(self, request, pk=None):
        """
        Generate and return a professional PDF tax invoice conforming to UAE VAT regulations.
        """
        invoice = self.get_object()
        pdf_bytes = generate_invoice_pdf(invoice)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{invoice.invoice_number}.pdf"'
        return response


class DirectSaleView(APIView):
    """
    POST /api/v1/sales/direct/
    Instant on-the-spot van sale by a Salesman (or Manager/Owner).
    Atomically:
      1. Validates available physical stock in the salesman van location.
      2. Creates a SalesOrder with status DELIVERED.
      3. Deducts stock from the salesman van location via StockMovement(movement_type='SALE').
      4. Creates a Delivery record.
      5. Generates an immutable Tax Invoice with 5% VAT.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.role not in [UserRole.OWNER, UserRole.MANAGER, UserRole.SALESMAN]:
            return Response(
                {"error": "You do not have permission to execute direct van sales."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = DirectSaleInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        salesman = request.user
        if request.user.role in [UserRole.OWNER, UserRole.MANAGER] and data.get("salesman_id"):
            salesman = User.objects.filter(id=data["salesman_id"]).first()
            if not salesman:
                return Response({"error": "Specified salesman not found."}, status=status.HTTP_400_BAD_REQUEST)

        order, delivery, invoice = create_direct_sale(
            customer_id=data["customer_id"],
            salesman=salesman,
            items_data=data["items"],
            created_by=request.user,
            notes=data.get("notes", ""),
            payment_mode=data.get("payment_mode", "CREDIT"),
            idempotency_key=data.get("idempotency_key"),
        )

        return Response(
            {
                "order": SalesOrderSerializer(order).data,
                "delivery": DeliverySerializer(delivery).data,
                "invoice": InvoiceSerializer(invoice).data,
            },
            status=status.HTTP_201_CREATED,
        )


class SalesConfigView(APIView):
    """
    GET /api/v1/sales/config/
    PATCH /api/v1/sales/config/ (Owner / Accountant only)
    Returns or updates company tax profile and defaults (TRN, Tax Rate, Currency, Address).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(get_company_tax_profile(), status=status.HTTP_200_OK)

    def patch(self, request):
        if request.user.role not in (UserRole.OWNER, UserRole.ACCOUNTANT):
            return Response(
                {"error": "Only Owners and Accountants can update company tax settings."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = CompanyTaxProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_company_tax_profile(serializer.validated_data, updated_by=request.user)
        return Response(updated, status=status.HTTP_200_OK)


class SalesDashboardSummaryView(APIView):
    """
    GET /api/v1/sales/summary/
    High-level metrics for sales operations.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if user.role == UserRole.WAREHOUSE:
            return Response(
                {"error": "Warehouse staff are not permitted to access sales revenue metrics."},
                status=status.HTTP_403_FORBIDDEN,
            )
        orders_qs = SalesOrder.objects.all()
        invoices_qs = Invoice.objects.exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])

        if user.role == UserRole.SALESMAN:
            orders_qs = orders_qs.filter(models.Q(salesman=user) | models.Q(customer__assigned_salesman=user))
            invoices_qs = invoices_qs.filter(
                models.Q(sales_order__salesman=user)
                | models.Q(stock_salesman=user)
                | models.Q(customer__assigned_salesman=user)
            )

        today = timezone.localdate()
        month_start = today.replace(day=1)

        total_orders = orders_qs.count()
        pending_orders = orders_qs.filter(status=OrderStatus.PENDING).count()
        approved_orders = orders_qs.filter(status=OrderStatus.APPROVED).count()
        preparing_orders = orders_qs.filter(status=OrderStatus.PREPARING).count()
        ready_orders = orders_qs.filter(status=OrderStatus.READY_FOR_DELIVERY).count()
        delivered_orders = orders_qs.filter(status=OrderStatus.DELIVERED).count()

        direct_sales_count = orders_qs.filter(sales_type=SalesType.DIRECT_SALE).count()
        order_based_count = orders_qs.filter(sales_type=SalesType.ORDER_BASED).count()

        sales_today = (
            invoices_qs.filter(invoice_date=today).aggregate(total=models.Sum("total_amount"))["total"]
            or 0
        )
        sales_this_month = (
            invoices_qs.filter(invoice_date__gte=month_start).aggregate(total=models.Sum("total_amount"))["total"]
            or 0
        )
        total_invoices_amount = (
            invoices_qs.aggregate(total=models.Sum("total_amount"))["total"]
            or 0
        )
        total_tax_collected = (
            invoices_qs.aggregate(total=models.Sum("tax_amount"))["total"]
            or 0
        )

        return Response(
            {
                "total_orders": total_orders,
                "pending_orders": pending_orders,
                "approved_orders": approved_orders,
                "preparing_orders": preparing_orders,
                "ready_orders": ready_orders,
                "delivered_orders": delivered_orders,
                "direct_sales_count": direct_sales_count,
                "order_based_count": order_based_count,
                "sales_today": float(sales_today),
                "sales_this_month": float(sales_this_month),
                "total_invoices_amount": float(total_invoices_amount),
                "total_tax_collected": float(total_tax_collected),
                "total_invoices_count": invoices_qs.count(),
            },
            status=status.HTTP_200_OK,
        )


# ===========================================================================
# Day 6: Payments, Allocations, Cash Handovers & Expenses Views
# ===========================================================================
class PaymentViewSet(viewsets.ModelViewSet):
    """
    Financial collection records received from customers.
    Roles:
      - Salesman: records collections for assigned customers, views own collections.
      - Owner, Manager, Accountant: view all, allocate, reverse.
      - Warehouse: Denied.
    """

    serializer_class = PaymentSerializer
    permission_classes = [IsPaymentPermission]

    def get_queryset(self):
        user = self.request.user
        qs = (
            Payment.objects.select_related("customer", "received_by", "handover")
            .prefetch_related("allocations__invoice")
            .order_by("-payment_date", "-created_at")
        )
        if user.is_authenticated and user.role == UserRole.SALESMAN:
            qs = qs.filter(models.Q(received_by=user) | models.Q(customer__assigned_salesman=user))

        customer_id = self.request.query_params.get("customer_id")
        if customer_id:
            qs = qs.filter(customer_id=customer_id)

        method = self.request.query_params.get("payment_method")
        if method:
            qs = qs.filter(payment_method=method.upper())

        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.upper())

        handover_id = self.request.query_params.get("handover_id")
        if handover_id:
            qs = qs.filter(handover_id=handover_id)

        unhanded = self.request.query_params.get("unhanded")
        if unhanded and unhanded.lower() in ["true", "1"]:
            qs = qs.filter(payment_method=PaymentMethod.CASH, handover__isnull=True, status=PaymentStatus.CONFIRMED)

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                models.Q(payment_number__icontains=search)
                | models.Q(customer__name__icontains=search)
                | models.Q(reference_number__icontains=search)
            )

        return qs

    def create(self, request, *args, **kwargs):
        serializer = PaymentCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        payment = record_payment(
            customer=data["customer_id"],
            amount=data["amount"],
            payment_method=data["payment_method"],
            received_by=request.user,
            payment_date=data.get("payment_date"),
            reference_number=data.get("reference_number", ""),
            notes=data.get("notes", ""),
            idempotency_key=data.get("idempotency_key"),
            invoice_allocations=data.get("allocations"),
            auto_allocate=data.get("auto_allocate", False),
        )
        output_serializer = self.get_serializer(payment)
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="allocate")
    def allocate(self, request, pk=None):
        """Allocate unallocated payment balance across customer invoices."""
        payment = self.get_object()
        serializer = PaymentAllocateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        allocate_payment(payment, serializer.validated_data["allocations"])
        payment.refresh_from_db()
        return Response(self.get_serializer(payment).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["get"], url_path="receipt-pdf")
    def receipt_pdf(self, request, pk=None):
        """Generates a distinct non-VAT Payment Receipt PDF."""
        payment = self.get_object()
        pdf_bytes = generate_payment_receipt_pdf(payment)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="Payment_Receipt_{payment.payment_number}.pdf"'
        return response

    @action(detail=True, methods=["post"], url_path="reverse")
    def reverse(self, request, pk=None):
        """Reverse a confirmed payment. Salesmen are prohibited from reversing."""
        if request.user.role not in [UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT]:
            return Response(
                {"error": "Only Managers, Owners, or Accountants can reverse confirmed payments."},
                status=status.HTTP_403_FORBIDDEN,
            )

        payment = self.get_object()
        serializer = PaymentReverseInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        reversed_payment = reverse_payment(
            payment=payment,
            reversed_by=request.user,
            reason=serializer.validated_data.get("reason", ""),
        )
        return Response(self.get_serializer(reversed_payment).data, status=status.HTTP_200_OK)


class CashHandoverViewSet(viewsets.ModelViewSet):
    """
    Custody transfer of collected physical cash from salesman to cashier/manager.
    """

    serializer_class = CashHandoverSerializer
    permission_classes = [IsCashHandoverPermission]

    def get_queryset(self):
        user = self.request.user
        qs = (
            CashHandover.objects.select_related("salesman", "received_by")
            .prefetch_related("cash_payments")
            .order_by("-handover_date", "-created_at")
        )
        if user.is_authenticated and user.role == UserRole.SALESMAN:
            qs = qs.filter(salesman=user)

        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.upper())

        salesman_id = self.request.query_params.get("salesman_id")
        if salesman_id:
            qs = qs.filter(salesman_id=salesman_id)

        return qs

    def create(self, request, *args, **kwargs):
        serializer = CashHandoverCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        salesman = request.user
        if request.user.role in [UserRole.OWNER, UserRole.MANAGER] and request.data.get("salesman_id"):
            salesman = User.objects.filter(id=request.data["salesman_id"]).first()
            if not salesman:
                return Response({"error": "Salesman not found."}, status=status.HTTP_400_BAD_REQUEST)

        handover = create_cash_handover(
            salesman=salesman,
            actual_cash=data["actual_cash"],
            handover_date=data.get("handover_date"),
            notes=data.get("notes", ""),
            payment_ids=data.get("payment_ids"),
        )
        return Response(self.get_serializer(handover).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="confirm")
    def confirm(self, request, pk=None):
        """Manager / Owner confirms receipt of cash handover."""
        if request.user.role not in [UserRole.OWNER, UserRole.MANAGER]:
            return Response(
                {"error": "Only Managers or Owners can confirm cash handovers."},
                status=status.HTTP_403_FORBIDDEN,
            )

        handover = self.get_object()
        serializer = CashHandoverConfirmInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        confirmed_handover = confirm_cash_handover(
            handover=handover,
            received_by=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(self.get_serializer(confirmed_handover).data, status=status.HTTP_200_OK)


class ExpenseViewSet(viewsets.ModelViewSet):
    """
    Company operational expenses with approval workflow.
    """

    serializer_class = ExpenseSerializer
    permission_classes = [IsExpensePermission]

    def get_queryset(self):
        user = self.request.user
        qs = (
            Expense.objects.select_related("recorded_by", "approved_by")
            .order_by("-expense_date", "-created_at")
        )
        if user.is_authenticated and user.role == UserRole.SALESMAN:
            qs = qs.filter(recorded_by=user)

        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category=category.upper())

        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.upper())

        payment_method = self.request.query_params.get("payment_method")
        if payment_method:
            qs = qs.filter(payment_method=payment_method.upper())

        return qs

    def create(self, request, *args, **kwargs):
        serializer = ExpenseCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        expense = record_expense(
            category=data["category"],
            description=data["description"],
            amount=data["amount"],
            payment_method=data.get("payment_method", "CASH"),
            recorded_by=request.user,
            expense_date=data.get("expense_date"),
            receipt_reference=data.get("receipt_reference", ""),
        )
        return Response(self.get_serializer(expense).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        """Owner or Manager approves operational expense."""
        if request.user.role not in [UserRole.OWNER, UserRole.MANAGER]:
            return Response(
                {"error": "Only Managers or Owners can approve expenses."},
                status=status.HTTP_403_FORBIDDEN,
            )
        expense = self.get_object()
        approved = approve_expense(expense, approved_by=request.user)
        return Response(self.get_serializer(approved).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        """Owner or Manager rejects operational expense."""
        if request.user.role not in [UserRole.OWNER, UserRole.MANAGER]:
            return Response(
                {"error": "Only Managers or Owners can reject expenses."},
                status=status.HTTP_403_FORBIDDEN,
            )
        expense = self.get_object()
        serializer = ExpenseActionInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        rejected = reject_expense(expense, approved_by=request.user, reason=serializer.validated_data.get("reason", ""))
        return Response(self.get_serializer(rejected).data, status=status.HTTP_200_OK)


class CustomerAccountBalanceView(APIView):
    """
    GET /api/v1/customers/{customer_id}/balance/
    Returns real-time ledger balance: total invoiced, total payments, receivables, and unallocated credits.
    """

    permission_classes = [IsAuthenticated]

    def perform_content_negotiation(self, request, force=False):
        return (JSONRenderer(), "application/json")

    def get(self, request, customer_id):
        if request.user.role == UserRole.WAREHOUSE:
            return Response(
                {"error": "Warehouse staff are not permitted to access customer financial records."},
                status=status.HTTP_403_FORBIDDEN,
            )

        customer = Customer.objects.filter(id=customer_id).first()
        if not customer:
            return Response({"error": "Customer not found."}, status=status.HTTP_404_NOT_FOUND)

        if request.user.role == UserRole.SALESMAN:
            if customer.assigned_salesman_id != request.user.id:
                return Response(
                    {"error": "You can only view balances for your assigned customers."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        balance_data = get_customer_account_balance(customer)
        return Response(balance_data, status=status.HTTP_200_OK)


class CustomerStatementView(APIView):
    """
    GET /api/v1/customers/{customer_id}/statement/
    Returns full running ledger statement of account.
    Formats supported: JSON (default), CSV (?format=csv), PDF (?format=pdf).
    """

    permission_classes = [IsAuthenticated]

    def perform_content_negotiation(self, request, force=False):
        return (JSONRenderer(), "application/json")

    def get(self, request, customer_id):
        if request.user.role == UserRole.WAREHOUSE:
            return Response(
                {"error": "Warehouse staff are not permitted to access customer financial records."},
                status=status.HTTP_403_FORBIDDEN,
            )

        customer = Customer.objects.filter(id=customer_id).first()
        if not customer:
            return Response({"error": "Customer not found."}, status=status.HTTP_404_NOT_FOUND)

        if request.user.role == UserRole.SALESMAN:
            if customer.assigned_salesman_id != request.user.id:
                return Response(
                    {"error": "You can only view statements for your assigned customers."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        transaction_type = request.query_params.get("transaction_type")
        statement_data = get_customer_statement(
            customer,
            start_date=start_date,
            end_date=end_date,
            transaction_type=transaction_type,
        )

        export_format = request.query_params.get("format", "json").lower()
        if export_format == "csv":
            csv_content = export_statement_csv(statement_data)
            response = HttpResponse(csv_content, content_type="text/csv")
            response["Content-Disposition"] = f'attachment; filename="Statement_{customer.customer_code}.csv"'
            return response
        elif export_format in ("xlsx", "excel"):
            xlsx_bytes = export_statement_xlsx(statement_data)
            response = HttpResponse(
                xlsx_bytes,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            response["Content-Disposition"] = f'attachment; filename="Statement_{customer.customer_code}.xlsx"'
            return response
        elif export_format == "pdf":
            pdf_bytes = export_statement_pdf(statement_data)
            response = HttpResponse(pdf_bytes, content_type="application/pdf")
            response["Content-Disposition"] = f'inline; filename="Statement_{customer.customer_code}.pdf"'
            return response

        return Response(statement_data, status=status.HTTP_200_OK)


class OwnerDashboardFinancialView(APIView):
    """
    GET /api/v1/dashboard/owner/
    Executive financial command dashboard for Owner, Manager, and Accountant.
    """

    permission_classes = [IsFinancialDashboardPermission]

    def get(self, request):
        period = request.query_params.get("period", "today").lower()
        today = timezone.localdate()
        start_date = None
        end_date = None

        if period == "today":
            start_date = today
            end_date = today
        elif period == "yesterday":
            start_date = today - datetime.timedelta(days=1)
            end_date = start_date
        elif period == "7days":
            start_date = today - datetime.timedelta(days=7)
            end_date = today
        elif period == "month":
            start_date = today.replace(day=1)
            end_date = today
        elif period == "custom":
            start_date = request.query_params.get("start_date")
            end_date = request.query_params.get("end_date")

        metrics = get_extended_owner_dashboard(start_date=start_date, end_date=end_date)
        return Response(metrics, status=status.HTTP_200_OK)


class FinanceOverviewView(APIView):
    """
    GET /api/v1/finance/overview/
    Comprehensive, audited Finance Overview dashboard for Accountant, Owner, and Manager.
    Provides all 14 financial metrics:
      - Total Sales (Gross, Discounts, Net Sales Revenue excluding VAT, Output VAT)
      - Actual Purchase Costs (Accepted stock intake from posted GRNs)
      - Total Operating Expenses (Categorized approved expenditures)
      - Gross Profit & Margin % (Net Sales - COGS)
      - Net Profit & Margin % (Gross Profit - Operating Expenses)
      - Output VAT (5% UAE VAT on sales)
      - Eligible Input VAT (5% UAE VAT on received stock)
      - Estimated Net VAT Payable to UAE FTA
      - Total Customer Collections (Cash, Card, Bank Transfer)
      - Total Supplier Payments (unavailable status)
      - Customer Outstanding Balances (Accounts Receivable & Unallocated Credits)
      - Supplier Outstanding Balances (unavailable status)
      - Operating Cash Balance (inflows minus outflows, route cash in-transit)
      - Operating Bank Balance (inflows minus outflows)
      - Monthly trends for the current year
      - Clear accounting explanations for every metric
    """

    permission_classes = [IsFinancialDashboardPermission]

    def get(self, request):
        period = request.query_params.get("period", "this_month").lower()
        start_date_str = request.query_params.get("start_date")
        end_date_str = request.query_params.get("end_date")

        data = get_finance_overview_data(
            period=period,
            start_date_str=start_date_str,
            end_date_str=end_date_str,
            requesting_user=request.user,
        )
        return Response(data, status=status.HTTP_200_OK)


# ===========================================================================
# Unified Financial Management & Customer Returns / Credit Notes (OWNER & ACCOUNTANT)
# ===========================================================================
class CustomerReturnViewSet(viewsets.ModelViewSet):
    """
    Customer Sales Returns & Credit Notes.
    Strictly accessible to OWNER and ACCOUNTANT (403 for SALESMAN, MANAGER, WAREHOUSE).
    Final approve & reject strictly OWNER only.
    """

    serializer_class = CustomerReturnSerializer
    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        qs = (
            CustomerReturn.objects.select_related(
                "customer",
                "invoice",
                "warehouse",
                "created_by",
                "verified_by",
                "approved_by",
                "rejected_by",
                "reversed_by",
            )
            .prefetch_related(
                "items__product",
                "items__batch",
                "items__packaging_unit",
                "audit_logs__actor",
                "credit_allocations__invoice",
                "credit_allocations__allocated_by",
                "credit_refunds__refunded_by",
            )
            .all()
        )
        customer_id = self.request.query_params.get("customer_id")
        if customer_id:
            qs = qs.filter(customer_id=customer_id)
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        return qs.order_by("-created_at")

    def create(self, request, *args, **kwargs):
        inp = CustomerReturnCreateInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = inp.validated_data

        customer = Customer.objects.filter(id=data["customer_id"]).first()
        if not customer:
            return Response({"customer_id": "Customer not found."}, status=status.HTTP_400_BAD_REQUEST)
        invoice = Invoice.objects.filter(id=data["invoice_id"]).first()
        if not invoice:
            return Response({"invoice_id": "Invoice not found."}, status=status.HTTP_400_BAD_REQUEST)
        warehouse = Warehouse.objects.filter(id=data["warehouse_id"]).first()
        if not warehouse:
            return Response({"warehouse_id": "Warehouse not found."}, status=status.HTTP_400_BAD_REQUEST)

        cr = create_customer_return(
            customer=customer,
            invoice=invoice,
            warehouse=warehouse,
            items_data=data["items"],
            reason=data["reason"],
            created_by=request.user,
            notes=data.get("notes", ""),
            idempotency_key=data.get("idempotency_key"),
        )
        return Response(CustomerReturnSerializer(cr).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        cr = self.get_object()
        updated = verify_customer_return(
            customer_return=cr,
            verified_by=request.user,
            notes=request.data.get("notes", ""),
        )
        return Response(CustomerReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can approve customer returns and issue credit notes."},
                status=status.HTTP_403_FORBIDDEN,
            )
        cr = self.get_object()
        updated = approve_customer_return(
            customer_return=cr,
            approved_by=request.user,
            notes=request.data.get("notes", ""),
        )
        return Response(CustomerReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can reject customer returns."},
                status=status.HTTP_403_FORBIDDEN,
            )
        cr = self.get_object()
        updated = reject_customer_return(
            customer_return=cr,
            rejected_by=request.user,
            rejection_reason=request.data.get("rejection_reason", ""),
        )
        return Response(CustomerReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="allocate-credit")
    def allocate_credit(self, request, pk=None):
        cr = self.get_object()
        target_invoice_id = request.data.get("invoice_id")
        if not target_invoice_id:
            return Response({"invoice_id": "Target invoice_id is required."}, status=status.HTTP_400_BAD_REQUEST)
        target_invoice = Invoice.objects.filter(id=target_invoice_id).first()
        if not target_invoice:
            return Response({"invoice_id": "Target invoice not found."}, status=status.HTTP_404_NOT_FOUND)
        allocate_customer_credit(
            customer_return=cr,
            target_invoice=target_invoice,
            amount=request.data.get("amount", "0"),
            allocated_by=request.user,
            notes=request.data.get("notes", ""),
            idempotency_key=request.data.get("idempotency_key"),
        )
        cr.refresh_from_db()
        return Response(CustomerReturnSerializer(cr).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="refund-credit")
    def refund_credit(self, request, pk=None):
        cr = self.get_object()
        refund_customer_credit(
            customer_return=cr,
            amount=request.data.get("amount", "0"),
            payment_method=request.data.get("payment_method", "CASH"),
            refunded_by=request.user,
            refund_date=request.data.get("refund_date"),
            reference_number=request.data.get("reference_number", ""),
            notes=request.data.get("notes", ""),
            idempotency_key=request.data.get("idempotency_key"),
        )
        cr.refresh_from_db()
        return Response(CustomerReturnSerializer(cr).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def reverse(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can reverse an approved customer return."},
                status=status.HTTP_403_FORBIDDEN,
            )
        cr = self.get_object()
        updated = reverse_customer_return(
            customer_return=cr,
            reversed_by=request.user,
            reason=request.data.get("reason", ""),
        )
        return Response(CustomerReturnSerializer(updated).data, status=status.HTTP_200_OK)


class FinancialManagementCustomerSearchView(APIView):
    """
    GET /api/v1/financial-management/customers/?search=...
    Search customers by name, phone, customer_code, or invoice number.
    Restricted to OWNER and ACCOUNTANT.
    """

    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]

    def get(self, request):
        search = (request.query_params.get("search") or "").strip()
        qs = Customer.objects.filter(is_active=True).order_by("name")
        if search:
            inv_customer_ids = Invoice.objects.filter(
                invoice_number__icontains=search
            ).values_list("customer_id", flat=True)
            qs = qs.filter(
                models.Q(name__icontains=search)
                | models.Q(phone__icontains=search)
                | models.Q(customer_code__icontains=search)
                | models.Q(id__in=inv_customer_ids)
            ).distinct()
        serializer = CustomerSerializer(qs[:50], many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class FinancialManagementCustomerOverviewView(APIView):
    """
    GET /api/v1/financial-management/customers/<customer_id>/overview/
    Aggregates trusted backend balance, statement, invoices, payments, and customer returns.
    Restricted to OWNER and ACCOUNTANT.
    """

    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]

    def get(self, request, customer_id):
        customer = Customer.objects.filter(id=customer_id).first()
        if not customer:
            return Response({"detail": "Customer not found."}, status=status.HTTP_404_NOT_FOUND)

        balance = get_customer_account_balance(customer)
        statement = get_customer_statement(customer)

        invoices_qs = (
            Invoice.objects.filter(customer=customer)
            .exclude(status=InvoiceStatus.DRAFT)
            .select_related("customer", "sales_order__salesman", "stock_salesman", "created_by")
            .prefetch_related("items__product", "items__packaging_unit", "allocations__payment__received_by", "audit_logs__actor")
            .order_by("-invoice_date", "-created_at")
        )
        payments_qs = (
            Payment.objects.filter(customer=customer)
            .select_related("customer", "received_by", "handover")
            .prefetch_related("allocations__invoice")
            .order_by("-payment_date", "-created_at")
        )
        returns_qs = (
            CustomerReturn.objects.filter(customer=customer)
            .select_related("customer", "invoice", "warehouse", "created_by", "verified_by", "approved_by", "rejected_by")
            .prefetch_related("items__product", "items__batch", "items__packaging_unit", "audit_logs__actor")
            .order_by("-created_at")
        )

        return Response(
            {
                "customer": CustomerSerializer(customer).data,
                "balance": balance,
                "statement": statement,
                "invoices": InvoiceSerializer(invoices_qs, many=True).data,
                "payments": PaymentSerializer(payments_qs, many=True).data,
                "customer_returns": CustomerReturnSerializer(returns_qs, many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class FinancialManagementInvoicesView(APIView):
    """
    GET /api/v1/financial-management/invoices/
    Search invoices by invoice_number, customer name, customer code, invoice_date, status, payment_mode.
    Restricted to OWNER and ACCOUNTANT.
    """

    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]

    def get(self, request):
        qs = (
            Invoice.objects.exclude(status=InvoiceStatus.DRAFT)
            .select_related("customer", "sales_order__salesman", "stock_salesman", "created_by", "updated_by")
            .prefetch_related("items__product", "items__packaging_unit", "allocations__payment__received_by", "audit_logs__actor")
            .order_by("-invoice_date", "-created_at")
        )
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                models.Q(invoice_number__icontains=search)
                | models.Q(customer__name__icontains=search)
                | models.Q(customer_name__icontains=search)
                | models.Q(customer__customer_code__icontains=search)
            )
        status_param = (request.query_params.get("status") or "").strip()
        if status_param:
            statuses = [s.strip().upper() for s in status_param.split(",") if s.strip()]
            qs = qs.filter(status__in=statuses)
        mode_param = (request.query_params.get("payment_mode") or "").strip().upper()
        if mode_param:
            qs = qs.filter(payment_mode=mode_param)
        inv_date = (request.query_params.get("invoice_date") or "").strip()
        if inv_date:
            qs = qs.filter(invoice_date=inv_date)

        return Response(InvoiceSerializer(qs[:100], many=True).data, status=status.HTTP_200_OK)


class FinancialManagementInvoiceCorrectView(APIView):
    """
    POST /api/v1/financial-management/invoices/<invoice_id>/correct/
    Audited invoice correction respecting UNPAID / PARTIALLY_PAID / PAID rules.
    Restricted to OWNER and ACCOUNTANT.
    """

    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]

    def post(self, request, invoice_id):
        invoice = Invoice.objects.filter(id=invoice_id).first()
        if not invoice:
            return Response({"detail": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = ManualInvoiceUpdateInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_manual_invoice(
            invoice=invoice,
            data=serializer.validated_data,
            updated_by=request.user,
            attachment=request.FILES.get("attachment"),
        )
        return Response(InvoiceSerializer(updated).data, status=status.HTTP_200_OK)


class ReportsExportView(APIView):
    """
    CSV and PDF financial reports export endpoint.
    """

    permission_classes = [IsFinancialDashboardPermission]

    def perform_content_negotiation(self, request, force=False):
        return (JSONRenderer(), "application/json")

    def get(self, request, report_type):
        if report_type == "collections":
            start_date = request.query_params.get("start_date")
            end_date = request.query_params.get("end_date")
            csv_data = export_collections_csv(start_date=start_date, end_date=end_date)
            response = HttpResponse(csv_data, content_type="text/csv")
            response["Content-Disposition"] = 'attachment; filename="Collections_Report.csv"'
            return response
        elif report_type == "receivables":
            csv_data = export_outstanding_receivables_csv()
            response = HttpResponse(csv_data, content_type="text/csv")
            response["Content-Disposition"] = 'attachment; filename="Outstanding_Receivables_Report.csv"'
            return response
        elif report_type in ("daily-sales", "daily_sales"):
            start_date = request.query_params.get("start_date")
            end_date = request.query_params.get("end_date")
            source = request.query_params.get("source")
            payment_mode = request.query_params.get("payment_mode")
            csv_data = export_daily_sales_csv(
                start_date=start_date,
                end_date=end_date,
                source=source,
                payment_mode=payment_mode,
            )
            response = HttpResponse(csv_data, content_type="text/csv")
            response["Content-Disposition"] = 'attachment; filename="Daily_Sales_Invoices_Report.csv"'
            return response
        else:
            return Response({"error": f"Unknown report type '{report_type}'."}, status=status.HTTP_400_BAD_REQUEST)


# ===========================================================================
# Day 7: Daily Closing ViewSet
# ===========================================================================
class DailyClosingViewSet(viewsets.ModelViewSet):
    """
    CRUD and review workflow viewset for Daily Closings.
    Endpoints:
      - GET /api/v1/daily-closings/
      - POST /api/v1/daily-closings/
      - GET /api/v1/daily-closings/{id}/
      - GET /api/v1/daily-closings/preview/?closing_date=YYYY-MM-DD
      - POST /api/v1/daily-closings/{id}/submit/
      - POST /api/v1/daily-closings/{id}/review/
      - POST /api/v1/daily-closings/{id}/reopen/
    """

    serializer_class = DailyClosingSerializer
    permission_classes = [IsDailyClosingPermission]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        qs = DailyClosing.objects.select_related("salesman", "reviewed_by").prefetch_related("stock_items__product")

        if user.role == UserRole.SALESMAN:
            qs = qs.filter(salesman=user)

        # Query filters
        salesman_id = self.request.query_params.get("salesman")
        if salesman_id and user.role in [UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT]:
            qs = qs.filter(salesman_id=salesman_id)

        closing_date = self.request.query_params.get("closing_date")
        if closing_date:
            qs = qs.filter(closing_date=closing_date)

        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.upper())

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                models.Q(closing_number__icontains=search)
                | models.Q(salesman__first_name__icontains=search)
                | models.Q(salesman__last_name__icontains=search)
            )

        return qs

    @action(detail=False, methods=["get"], url_path="preview")
    def preview(self, request):
        """
        Preview real-time sales, payment, and stock reconciliation before finalizing a closing report.
        """
        closing_date_str = request.query_params.get("closing_date")
        if closing_date_str:
            try:
                closing_date = datetime.date.fromisoformat(closing_date_str)
            except ValueError:
                return Response({"error": "Invalid date format. Use YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
        else:
            closing_date = timezone.localdate()

        salesman = request.user
        if request.user.role in [UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT]:
            target_salesman_id = request.query_params.get("salesman_id")
            if target_salesman_id:
                salesman = User.objects.filter(id=target_salesman_id, role=UserRole.SALESMAN).first()
                if not salesman:
                    return Response({"error": "Salesman not found."}, status=status.HTTP_404_NOT_FOUND)

        preview_data = generate_daily_closing_preview(salesman, closing_date)
        return Response(preview_data, status=status.HTTP_200_OK)

    def create(self, request, *args, **kwargs):
        """
        Generate or update a daily closing report from ledger calculations.
        """
        serializer = DailyClosingCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        salesman = request.user
        if request.user.role in [UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT]:
            target_salesman_id = data.get("salesman_id")
            if target_salesman_id:
                salesman = User.objects.filter(id=target_salesman_id, role=UserRole.SALESMAN).first()
                if not salesman:
                    return Response({"error": "Target salesman not found."}, status=status.HTTP_404_NOT_FOUND)

        closing = create_or_update_daily_closing(
            salesman=salesman,
            closing_date=data.get("closing_date"),
            actual_cash_handed_over=data.get("actual_cash_handed_over"),
            actual_stock_counts=data.get("actual_stock_counts"),
            closing_notes=data.get("closing_notes", ""),
        )

        if data.get("auto_submit"):
            closing = submit_daily_closing(closing, request.user)

        output_serializer = self.get_serializer(closing)
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="submit")
    def submit(self, request, pk=None):
        """
        Submit a draft closing report for review.
        """
        closing = self.get_object()
        if request.user.role == UserRole.SALESMAN and closing.salesman_id != request.user.id:
            return Response({"error": "You can only submit your own closing reports."}, status=status.HTTP_403_FORBIDDEN)

        closing = submit_daily_closing(closing, request.user)
        return Response(self.get_serializer(closing).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="review")
    def review(self, request, pk=None):
        """
        Manager/Owner review action (APPROVE, REJECT, or UNDER_REVIEW).
        """
        if request.user.role not in [UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT]:
            return Response(
                {"error": "Only Managers, Owners, or Accountants can review daily closings."},
                status=status.HTTP_403_FORBIDDEN,
            )

        closing = self.get_object()
        serializer = DailyClosingReviewInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        closing = review_daily_closing(
            closing=closing,
            manager_user=request.user,
            action=data["action"],
            review_notes=data.get("review_notes", ""),
        )
        return Response(self.get_serializer(closing).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="reopen")
    def reopen(self, request, pk=None):
        """
        Authorized reopening of a submitted or approved report for corrections.
        """
        if request.user.role not in [UserRole.OWNER, UserRole.MANAGER]:
            return Response(
                {"error": "Only Owners or Managers can reopen a closed daily report."},
                status=status.HTTP_403_FORBIDDEN,
            )

        closing = self.get_object()
        serializer = DailyClosingReopenInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        closing = reopen_daily_closing(
            closing=closing,
            manager_user=request.user,
            reason=data["reason"],
        )
        return Response(self.get_serializer(closing).data, status=status.HTTP_200_OK)


# ===========================================================================
# Phase 1: Purchase Order Views
# ===========================================================================
class PurchaseOrderViewSet(viewsets.ModelViewSet):
    """
    CRUD and approval workflow management for Purchase Orders.
    Roles:
      - OWNER: Full access (create, manage drafts, submit, approve, reject, cancel)
      - MANAGER: Full operational access (create, manage drafts, submit, approve, reject, cancel)
      - ACCOUNTANT: Create and view purchase orders, manage drafts (cannot approve or reject)
      - WAREHOUSE: View approved/active orders for depot receipt (cannot create, edit, approve)
      - SALESMAN: Forbidden (403)
    """

    serializer_class = PurchaseOrderSerializer
    permission_classes = [IsPurchaseOrderPermission]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated or user.role == UserRole.SALESMAN:
            return PurchaseOrder.objects.none()

        qs = (
            PurchaseOrder.objects.select_related(
                "supplier",
                "warehouse",
                "created_by",
                "submitted_by",
                "approved_by",
                "rejected_by",
                "cancelled_by",
            )
            .prefetch_related("items__product", "items__packaging_unit")
            .order_by("-purchase_date", "-created_at")
        )

        # Warehouse staff can only see approved, partially received, or completed orders
        if user.role == UserRole.WAREHOUSE:
            qs = qs.filter(
                status__in=[
                    PurchaseOrderStatus.APPROVED,
                    PurchaseOrderStatus.PARTIALLY_RECEIVED,
                    PurchaseOrderStatus.COMPLETED,
                ]
            )

        # Filters
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.upper())

        supplier_param = self.request.query_params.get("supplier") or self.request.query_params.get("supplier_id")
        if supplier_param:
            qs = qs.filter(supplier_id=supplier_param)

        warehouse_param = self.request.query_params.get("warehouse") or self.request.query_params.get("warehouse_id")
        if warehouse_param:
            qs = qs.filter(warehouse_id=warehouse_param)

        date_param = self.request.query_params.get("date") or self.request.query_params.get("purchase_date")
        if date_param:
            qs = qs.filter(purchase_date=date_param)

        from_date = self.request.query_params.get("from_date")
        if from_date:
            qs = qs.filter(purchase_date__gte=from_date)

        to_date = self.request.query_params.get("to_date")
        if to_date:
            qs = qs.filter(purchase_date__lte=to_date)

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                models.Q(po_number__icontains=search)
                | models.Q(supplier__name__icontains=search)
                | models.Q(notes__icontains=search)
            )

        return qs

    def create(self, request, *args, **kwargs):
        serializer = PurchaseOrderCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        po = create_purchase_order(
            supplier_id=data["supplier_id"],
            warehouse_id=data["warehouse_id"],
            items_data=data["items"],
            created_by=request.user,
            purchase_date=data.get("purchase_date"),
            expected_delivery_date=data.get("expected_delivery_date"),
            discount=data.get("discount", Decimal("0.00")),
            vat_rate=data.get("vat_rate", Decimal("5.00")),
            notes=data.get("notes", ""),
        )
        return Response(self.get_serializer(po).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        po = self.get_object()
        serializer = PurchaseOrderUpdateInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated_po = update_purchase_order(po, serializer.validated_data, user=request.user)
        return Response(self.get_serializer(updated_po).data, status=status.HTTP_200_OK)

    def update(self, request, *args, **kwargs):
        po = self.get_object()
        serializer = PurchaseOrderUpdateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated_po = update_purchase_order(po, serializer.validated_data, user=request.user)
        return Response(self.get_serializer(updated_po).data, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        po = self.get_object()
        if po.status != PurchaseOrderStatus.DRAFT:
            return Response(
                {"error": "Cannot delete non-draft purchase orders. Cancel with a reason instead."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        po.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="submit")
    def submit(self, request, pk=None):
        """Submit a DRAFT purchase order for approval."""
        po = self.get_object()
        submitted = submit_purchase_order(po, user=request.user)
        return Response(self.get_serializer(submitted).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        """Manager or Owner approves a submitted purchase order."""
        if request.user.role not in [UserRole.OWNER, UserRole.MANAGER]:
            return Response(
                {"error": "Only Managers and Owners can approve purchase orders."},
                status=status.HTTP_403_FORBIDDEN,
            )
        po = self.get_object()
        approved = approve_purchase_order(po, user=request.user)
        return Response(self.get_serializer(approved).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        """Manager or Owner rejects a submitted purchase order with reason."""
        if request.user.role not in [UserRole.OWNER, UserRole.MANAGER]:
            return Response(
                {"error": "Only Managers and Owners can reject purchase orders."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = PurchaseOrderRejectInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        po = self.get_object()
        rejected = reject_purchase_order(
            po,
            user=request.user,
            rejection_reason=serializer.validated_data["rejection_reason"],
        )
        return Response(self.get_serializer(rejected).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        """Cancels a purchase order with reason."""
        serializer = PurchaseOrderCancelInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        po = self.get_object()
        cancelled = cancel_purchase_order(
            po,
            user=request.user,
            cancellation_reason=serializer.validated_data["cancellation_reason"],
        )
        return Response(self.get_serializer(cancelled).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="void")
    def void(self, request, pk=None):
        """
        Owner-only endpoint to void/cancel an invoice, reverse linked stock movements,
        and record a full audit trail without deleting the invoice.
        """
        if request.user.role != UserRole.OWNER:
            return Response(
                {"error": "Only the Owner is authorized to void or cancel invoices."},
                status=status.HTTP_403_FORBIDDEN,
            )
        invoice = self.get_object()
        serializer = InvoiceVoidInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        voided = void_invoice(
            invoice=invoice,
            actor=request.user,
            reason=serializer.validated_data["reason"],
        )
        return Response(self.get_serializer(voided).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["get"], url_path="pdf")
    def pdf(self, request, pk=None):
        """
        Generate and download a professional A4 Purchase Order PDF with UAE VAT breakdown.
        """
        po = self.get_object()
        pdf_bytes = generate_purchase_order_pdf(po)
        filename = f"{po.po_number or 'PO'}.pdf"
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class BillViewSet(viewsets.ModelViewSet):
    """
    Vendor & Supplier Bills (Accounts Payable) Management.
    """

    serializer_class = BillSerializer
    permission_classes = [IsBillPermission]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def get_queryset(self):
        qs = (
            Bill.objects.select_related("supplier", "purchase_order", "goods_receipt", "created_by")
            .prefetch_related("payments", "payments__paid_by")
            .order_by("-bill_date", "-created_at")
        )

        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category=category.upper())

        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.upper())

        supplier_id = self.request.query_params.get("supplier")
        if supplier_id:
            qs = qs.filter(supplier_id=supplier_id)

        from_date = self.request.query_params.get("from_date")
        if from_date:
            qs = qs.filter(bill_date__gte=from_date)

        to_date = self.request.query_params.get("to_date")
        if to_date:
            qs = qs.filter(bill_date__lte=to_date)

        overdue = self.request.query_params.get("overdue")
        if overdue in ["true", "1", "True"]:
            today = timezone.localdate()
            qs = qs.filter(due_date__lt=today).exclude(status__in=[BillStatus.PAID, BillStatus.CANCELLED])

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                models.Q(bill_number__icontains=search)
                | models.Q(vendor_name__icontains=search)
                | models.Q(description__icontains=search)
                | models.Q(vendor_trn__icontains=search)
            )

        return qs

    def create(self, request, *args, **kwargs):
        serializer = BillCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        attachment = request.FILES.get("attachment")

        bill = create_bill(
            vendor_name=data.get("vendor_name", ""),
            category=data["category"],
            amount_before_vat=data["amount_before_vat"],
            created_by=request.user,
            supplier_id=data.get("supplier_id"),
            vendor_trn=data.get("vendor_trn", ""),
            bill_date=data.get("bill_date"),
            due_date=data.get("due_date"),
            description=data.get("description", ""),
            vat_rate=data.get("vat_rate", Decimal("5.00")),
            purchase_order_id=data.get("purchase_order_id"),
            goods_receipt_id=data.get("goods_receipt_id"),
            attachment=attachment,
            notes=data.get("notes", ""),
        )
        return Response(self.get_serializer(bill).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="pay")
    def pay(self, request, pk=None):
        """Record a partial or full payment against the bill."""
        if request.user.role not in [UserRole.OWNER, UserRole.ACCOUNTANT]:
            return Response(
                {"error": "Only Owners and Accountants can record bill payments."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = BillPaymentInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        bill = self.get_object()

        payment = record_bill_payment(
            bill=bill,
            amount=data["amount"],
            payment_method=data["payment_method"],
            paid_by=request.user,
            payment_date=data.get("payment_date"),
            reference_number=data.get("reference_number", ""),
            notes=data.get("notes", ""),
        )
        return Response(BillPaymentSerializer(payment).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="summary")
    def summary(self, request):
        """Aggregate summary KPIs for bills dashboard."""
        bills = self.get_queryset()

        total_count = bills.count()
        total_amount = sum((b.total_amount for b in bills), Decimal("0.00"))
        total_paid = sum((b.paid_amount for b in bills), Decimal("0.00"))
        total_outstanding = sum((b.outstanding_amount for b in bills), Decimal("0.00"))

        overdue_bills = [b for b in bills if b.is_overdue]
        overdue_count = len(overdue_bills)
        overdue_amount = sum((b.outstanding_amount for b in overdue_bills), Decimal("0.00"))

        unpaid_count = bills.filter(status=BillStatus.UNPAID).count()
        partially_paid_count = bills.filter(status=BillStatus.PARTIALLY_PAID).count()
        paid_count = bills.filter(status=BillStatus.PAID).count()

        return Response(
            {
                "total_count": total_count,
                "total_amount": str(total_amount),
                "total_paid": str(total_paid),
                "total_outstanding": str(total_outstanding),
                "overdue_count": overdue_count,
                "overdue_amount": str(overdue_amount),
                "unpaid_count": unpaid_count,
                "partially_paid_count": partially_paid_count,
                "paid_count": paid_count,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"], url_path="void")
    def void(self, request, pk=None):
        """
        Owner-only endpoint to void/cancel an invoice, reverse linked stock movements,
        and record a full audit trail without deleting the invoice.
        """
        if request.user.role != UserRole.OWNER:
            return Response(
                {"error": "Only the Owner is authorized to void or cancel invoices."},
                status=status.HTTP_403_FORBIDDEN,
            )
        invoice = self.get_object()
        serializer = InvoiceVoidInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        voided = void_invoice(
            invoice=invoice,
            actor=request.user,
            reason=serializer.validated_data["reason"],
        )
        return Response(self.get_serializer(voided).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["get"], url_path="pdf")
    def pdf(self, request, pk=None):
        """
        Generate and download a professional A4 Vendor Bill PDF.
        """
        bill = self.get_object()
        pdf_bytes = generate_bill_pdf(bill)
        filename = f"{bill.bill_number}.pdf"
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response

    @action(detail=True, methods=["get"], url_path="attachment")
    def attachment(self, request, pk=None):
        """
        Download the original physical supplier invoice or receipt attachment.
        """
        bill = self.get_object()
        if not bill.attachment:
            return Response(
                {"error": "No physical invoice attachment uploaded for this bill."},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            content_type, _ = mimetypes.guess_type(bill.attachment.name)
            filename = Path(bill.attachment.name).name
            response = FileResponse(
                bill.attachment.open("rb"),
                content_type=content_type or "application/octet-stream",
            )
            response["Content-Disposition"] = f'attachment; filename="{filename}"'
            return response
        except FileNotFoundError:
            return Response(
                {"error": "Attachment file could not be found on storage."},
                status=status.HTTP_404_NOT_FOUND,
            )


# ===========================================================================
# Dynamic Country of Origin, Origin Supplier & Origin Egg Stock Views
# (Completely independent of sales Product catalogue and Salesman inventory)
# ===========================================================================
class CountryOfOriginViewSet(viewsets.ModelViewSet):
    """
    CRUD + activate/deactivate API for dynamically managed Countries of Origin.
    Never hardcodes countries; prevents duplicate names and protects historical records.
    """

    serializer_class = CountryOfOriginSerializer
    permission_classes = [IsAuthenticated, IsOriginCountryAdminOrReadOnly]

    def get_queryset(self):
        user = self.request.user
        if not user or not user.is_authenticated or user.role == UserRole.SALESMAN:
            return CountryOfOrigin.objects.none()

        qs = CountryOfOrigin.objects.annotate(
            supplier_count=Coalesce(
                Subquery(
                    OriginSupplier.objects.filter(country=OuterRef("pk"))
                    .values("country")
                    .annotate(c=Count("id"))
                    .values("c")[:1],
                    output_field=IntegerField(),
                ),
                Value(0),
            ),
            active_supplier_count=Coalesce(
                Subquery(
                    OriginSupplier.objects.filter(country=OuterRef("pk"), is_active=True)
                    .values("country")
                    .annotate(c=Count("id"))
                    .values("c")[:1],
                    output_field=IntegerField(),
                ),
                Value(0),
            ),
            receipt_count=Coalesce(
                Subquery(
                    OriginStockReceipt.objects.filter(country=OuterRef("pk"))
                    .values("country")
                    .annotate(c=Count("id"))
                    .values("c")[:1],
                    output_field=IntegerField(),
                ),
                Value(0),
            ),
            total_eggs_received=Coalesce(
                Subquery(
                    OriginStockReceipt.objects.filter(country=OuterRef("pk"))
                    .values("country")
                    .annotate(s=Sum("base_quantity"))
                    .values("s")[:1],
                    output_field=IntegerField(),
                ),
                Value(0),
            ),
        )

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(name__icontains=search)
                | models.Q(code__icontains=search)
                | models.Q(notes__icontains=search)
            )

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            if is_active.lower() in ("true", "1"):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ("false", "0"):
                qs = qs.filter(is_active=False)

        return qs.order_by("name")

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def destroy(self, request, *args, **kwargs):
        country = self.get_object()
        if country.has_history:
            country.is_active = False
            country.save(update_fields=["is_active", "updated_at"])
            return Response(
                {
                    "detail": (
                        f"Country '{country.name}' has linked suppliers or historical stock records "
                        "and was deactivated instead of deleted."
                    )
                },
                status=status.HTTP_200_OK,
            )
        self.perform_destroy(country)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        country = self.get_object()
        country.is_active = True
        country.save(update_fields=["is_active", "updated_at"])
        serializer = self.get_serializer(self.get_queryset().get(pk=country.pk))
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        country = self.get_object()
        country.is_active = False
        country.save(update_fields=["is_active", "updated_at"])
        serializer = self.get_serializer(self.get_queryset().get(pk=country.pk))
        return Response(serializer.data, status=status.HTTP_200_OK)


class OriginSupplierViewSet(viewsets.ModelViewSet):
    """
    CRUD + activate/deactivate API for Origin Suppliers linked to Countries of Origin.
    Allows independent management and deactivation without deleting historical stock records.
    """

    serializer_class = OriginSupplierSerializer
    permission_classes = [IsAuthenticated, IsOriginSupplierPermission]

    def get_queryset(self):
        user = self.request.user
        if not user or not user.is_authenticated or user.role == UserRole.SALESMAN:
            return OriginSupplier.objects.none()

        qs = OriginSupplier.objects.select_related("country", "linked_supplier").annotate(
            receipt_count=Coalesce(
                Subquery(
                    OriginStockReceipt.objects.filter(supplier=OuterRef("pk"))
                    .values("supplier")
                    .annotate(c=Count("id"))
                    .values("c")[:1],
                    output_field=IntegerField(),
                ),
                Value(0),
            ),
            total_eggs_received=Coalesce(
                Subquery(
                    OriginStockReceipt.objects.filter(supplier=OuterRef("pk"))
                    .values("supplier")
                    .annotate(s=Sum("base_quantity"))
                    .values("s")[:1],
                    output_field=IntegerField(),
                ),
                Value(0),
            ),
        )

        country_id = self.request.query_params.get("country_id") or self.request.query_params.get("country")
        if country_id:
            qs = qs.filter(country_id=country_id)

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(name__icontains=search)
                | models.Q(supplier_code__icontains=search)
                | models.Q(country__name__icontains=search)
                | models.Q(contact_person__icontains=search)
                | models.Q(phone__icontains=search)
            )

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            if is_active.lower() in ("true", "1"):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ("false", "0"):
                qs = qs.filter(is_active=False)

        return qs.order_by("country__name", "name")

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def destroy(self, request, *args, **kwargs):
        supplier = self.get_object()
        if supplier.has_history:
            supplier.is_active = False
            supplier.save(update_fields=["is_active", "updated_at"])
            return Response(
                {
                    "detail": (
                        f"Supplier '{supplier.name}' has historical stock records "
                        "and was deactivated instead of deleted."
                    )
                },
                status=status.HTTP_200_OK,
            )
        self.perform_destroy(supplier)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        supplier = self.get_object()
        supplier.is_active = True
        supplier.save(update_fields=["is_active", "updated_at"])
        serializer = self.get_serializer(self.get_queryset().get(pk=supplier.pk))
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        supplier = self.get_object()
        supplier.is_active = False
        supplier.save(update_fields=["is_active", "updated_at"])
        serializer = self.get_serializer(self.get_queryset().get(pk=supplier.pk))
        return Response(serializer.data, status=status.HTTP_200_OK)


class OriginEggGradeViewSet(viewsets.ModelViewSet):
    """
    CRUD + activate/deactivate API for dynamically configurable Egg Sizes / Grades.
    """

    serializer_class = OriginEggGradeSerializer
    permission_classes = [IsAuthenticated, IsOriginEggGradeAdminOrReadOnly]

    def get_queryset(self):
        user = self.request.user
        if not user or not user.is_authenticated or user.role == UserRole.SALESMAN:
            return OriginEggGrade.objects.none()

        qs = OriginEggGrade.objects.annotate(
            receipt_count=Coalesce(
                Subquery(
                    OriginStockReceipt.objects.filter(egg_grade=OuterRef("pk"))
                    .values("egg_grade")
                    .annotate(c=Count("id"))
                    .values("c")[:1],
                    output_field=IntegerField(),
                ),
                Value(0),
            ),
            total_eggs_received=Coalesce(
                Subquery(
                    OriginStockReceipt.objects.filter(egg_grade=OuterRef("pk"))
                    .values("egg_grade")
                    .annotate(s=Sum("base_quantity"))
                    .values("s")[:1],
                    output_field=IntegerField(),
                ),
                Value(0),
            ),
        )

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(name__icontains=search)
                | models.Q(code__icontains=search)
                | models.Q(description__icontains=search)
            )

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            if is_active.lower() in ("true", "1"):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ("false", "0"):
                qs = qs.filter(is_active=False)

        return qs.order_by("sort_order", "name")

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def destroy(self, request, *args, **kwargs):
        grade = self.get_object()
        if grade.has_history:
            grade.is_active = False
            grade.save(update_fields=["is_active", "updated_at"])
            return Response(
                {
                    "detail": (
                        f"Egg size / grade '{grade.name}' has historical stock records "
                        "and was deactivated instead of deleted."
                    )
                },
                status=status.HTTP_200_OK,
            )
        self.perform_destroy(grade)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        grade = self.get_object()
        grade.is_active = True
        grade.save(update_fields=["is_active", "updated_at"])
        serializer = self.get_serializer(self.get_queryset().get(pk=grade.pk))
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        grade = self.get_object()
        grade.is_active = False
        grade.save(update_fields=["is_active", "updated_at"])
        serializer = self.get_serializer(self.get_queryset().get(pk=grade.pk))
        return Response(serializer.data, status=status.HTTP_200_OK)


class OriginBrandProductViewSet(viewsets.ModelViewSet):
    """
    CRUD + activate/deactivate API for Origin Egg Brands / Products.
    Non-destructively syncs active sales catalogue products as descriptive references
    on list, while allowing independent addition, editing, and deactivation.
    """

    serializer_class = OriginBrandProductSerializer
    permission_classes = [IsAuthenticated, IsOriginBrandProductAdminOrReadOnly]

    def get_queryset(self):
        user = self.request.user
        if not user or not user.is_authenticated or user.role == UserRole.SALESMAN:
            return OriginBrandProduct.objects.none()

        qs = OriginBrandProduct.objects.select_related("catalog_product").annotate(
            receipt_count=Coalesce(
                Subquery(
                    OriginStockReceipt.objects.filter(brand_product=OuterRef("pk"))
                    .values("brand_product")
                    .annotate(c=Count("id"))
                    .values("c")[:1],
                    output_field=IntegerField(),
                ),
                Value(0),
            ),
            total_eggs_received=Coalesce(
                Subquery(
                    OriginStockReceipt.objects.filter(brand_product=OuterRef("pk"))
                    .values("brand_product")
                    .annotate(s=Sum("base_quantity"))
                    .values("s")[:1],
                    output_field=IntegerField(),
                ),
                Value(0),
            ),
        )

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(name__icontains=search)
                | models.Q(code__icontains=search)
                | models.Q(brand__icontains=search)
            )

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            if is_active.lower() in ("true", "1"):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ("false", "0"):
                qs = qs.filter(is_active=False)

        return qs.order_by("name")

    def list(self, request, *args, **kwargs):
        if request.user.role != UserRole.SALESMAN:
            sync_catalog_products_to_origin_brands()
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def destroy(self, request, *args, **kwargs):
        brand_prod = self.get_object()
        if brand_prod.has_history:
            brand_prod.is_active = False
            brand_prod.save(update_fields=["is_active", "updated_at"])
            return Response(
                {
                    "detail": (
                        f"Egg brand / product '{brand_prod.name}' has historical shipment records "
                        "and was deactivated instead of deleted."
                    )
                },
                status=status.HTTP_200_OK,
            )
        self.perform_destroy(brand_prod)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        brand_prod = self.get_object()
        brand_prod.is_active = True
        brand_prod.save(update_fields=["is_active", "updated_at"])
        serializer = self.get_serializer(self.get_queryset().get(pk=brand_prod.pk))
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        brand_prod = self.get_object()
        brand_prod.is_active = False
        brand_prod.save(update_fields=["is_active", "updated_at"])
        serializer = self.get_serializer(self.get_queryset().get(pk=brand_prod.pk))
        return Response(serializer.data, status=status.HTTP_200_OK)


class OriginPackagingUnitViewSet(viewsets.ModelViewSet):
    """
    CRUD + activate/deactivate API for configurable Origin Packaging Units.
    """

    serializer_class = OriginPackagingUnitSerializer
    permission_classes = [IsAuthenticated, IsOriginPackagingUnitAdminOrReadOnly]

    def get_queryset(self):
        user = self.request.user
        if not user or not user.is_authenticated or user.role == UserRole.SALESMAN:
            return OriginPackagingUnit.objects.none()

        qs = OriginPackagingUnit.objects.annotate(
            receipt_count=Coalesce(
                Subquery(
                    OriginStockReceipt.objects.filter(packaging_unit=OuterRef("pk"))
                    .values("packaging_unit")
                    .annotate(c=Count("id"))
                    .values("c")[:1],
                    output_field=IntegerField(),
                ),
                Value(0),
            ),
        )

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(name__icontains=search) | models.Q(description__icontains=search)
            )

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            if is_active.lower() in ("true", "1"):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ("false", "0"):
                qs = qs.filter(is_active=False)

        return qs.order_by("sort_order", "eggs_per_unit", "name")

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def destroy(self, request, *args, **kwargs):
        unit = self.get_object()
        if unit.has_history:
            unit.is_active = False
            unit.save(update_fields=["is_active", "updated_at"])
            return Response(
                {
                    "detail": (
                        f"Packaging unit '{unit.name}' has historical shipment records "
                        "and was deactivated instead of deleted."
                    )
                },
                status=status.HTTP_200_OK,
            )
        self.perform_destroy(unit)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        unit = self.get_object()
        unit.is_active = True
        unit.save(update_fields=["is_active", "updated_at"])
        serializer = self.get_serializer(self.get_queryset().get(pk=unit.pk))
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        unit = self.get_object()
        unit.is_active = False
        unit.save(update_fields=["is_active", "updated_at"])
        serializer = self.get_serializer(self.get_queryset().get(pk=unit.pk))
        return Response(serializer.data, status=status.HTTP_200_OK)


class OriginStockReceiptViewSet(viewsets.ModelViewSet):
    """
    Origin Stock Shipment Ledger:
      - OWNER / MANAGER: list, retrieve, receive, edit (with auditable OriginStockAdjustment), and reverse.
      - WAREHOUSE: list, retrieve, and receive shipments.
      - ACCOUNTANT: list and retrieve only.
      - SALESMAN: 403 denied.
    Hard-deletion (DELETE) is strictly disabled; use /reverse/ for auditable reversals.
    """

    permission_classes = [IsAuthenticated, IsOriginStockReceiptPermission]
    http_method_names = ["get", "post", "patch", "put", "head", "options"]

    def get_serializer_class(self):
        if self.action == "create":
            return OriginStockReceiptCreateSerializer
        if self.action in ("update", "partial_update"):
            return OriginStockReceiptEditSerializer
        if self.action == "reverse":
            return OriginStockReceiptReverseSerializer
        return OriginStockReceiptSerializer

    def get_queryset(self):
        user = self.request.user
        if not user or not user.is_authenticated or user.role == UserRole.SALESMAN:
            return OriginStockReceipt.objects.none()

        qs = (
            OriginStockReceipt.objects.select_related(
                "warehouse",
                "country",
                "supplier",
                "brand_product",
                "egg_grade",
                "packaging_unit",
                "created_by",
                "reversed_by",
            )
            .prefetch_related("adjustments__adjusted_by")
            .all()
        )

        warehouse_id = self.request.query_params.get("warehouse_id")
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)

        country_id = self.request.query_params.get("country_id")
        if country_id:
            qs = qs.filter(country_id=country_id)

        supplier_id = self.request.query_params.get("supplier_id")
        if supplier_id:
            qs = qs.filter(supplier_id=supplier_id)

        brand_product_id = self.request.query_params.get("brand_product_id")
        if brand_product_id:
            qs = qs.filter(brand_product_id=brand_product_id)

        egg_grade_id = self.request.query_params.get("egg_grade_id")
        if egg_grade_id:
            qs = qs.filter(egg_grade_id=egg_grade_id)

        batch_reference = self.request.query_params.get("batch_reference", "").strip()
        if batch_reference:
            qs = qs.filter(batch_reference__icontains=batch_reference)

        expiry_date = self.request.query_params.get("expiry_date")
        if expiry_date:
            qs = qs.filter(expiry_date=expiry_date)

        expiry_from = self.request.query_params.get("expiry_from")
        if expiry_from:
            qs = qs.filter(expiry_date__gte=expiry_from)

        expiry_to = self.request.query_params.get("expiry_to")
        if expiry_to:
            qs = qs.filter(expiry_date__lte=expiry_to)

        date_from = self.request.query_params.get("date_from")
        if date_from:
            qs = qs.filter(receipt_date__gte=date_from)

        date_to = self.request.query_params.get("date_to")
        if date_to:
            qs = qs.filter(receipt_date__lte=date_to)

        is_reversed = self.request.query_params.get("is_reversed")
        if is_reversed is not None:
            if is_reversed.lower() in ("true", "1"):
                qs = qs.filter(is_reversed=True)
            elif is_reversed.lower() in ("false", "0"):
                qs = qs.filter(is_reversed=False)

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(receipt_number__icontains=search)
                | models.Q(batch_reference__icontains=search)
                | models.Q(po_invoice_reference__icontains=search)
                | models.Q(warehouse__name__icontains=search)
                | models.Q(country__name__icontains=search)
                | models.Q(supplier__name__icontains=search)
                | models.Q(brand_product__name__icontains=search)
                | models.Q(egg_grade__name__icontains=search)
                | models.Q(notes__icontains=search)
            )

        return qs.order_by("-receipt_date", "-created_at")

    def _resolve_origin_supplier(self, supplier_id, country, user, require_active=True):
        """
        Resolve an OriginSupplier from either an OriginSupplier ID or a central Supplier ID.
        When a central Supplier ID is provided, finds or creates the linked OriginSupplier
        for traceability without duplicating supplier master data.
        """
        osup = OriginSupplier.objects.select_related("country", "linked_supplier").filter(id=supplier_id).first()
        if osup is not None:
            return osup

        central_sup = Supplier.objects.filter(id=supplier_id).first()
        if central_sup is None:
            raise OriginSupplier.DoesNotExist()

        if require_active and not central_sup.is_active:
            raise ValidationError(
                {"supplier_id": f"Supplier '{central_sup.name}' is inactive and cannot receive new stock."}
            )

        linked = (
            OriginSupplier.objects.select_related("country")
            .filter(models.Q(linked_supplier=central_sup) | models.Q(name__iexact=central_sup.name))
            .first()
        )
        if linked is not None:
            if linked.linked_supplier_id != central_sup.id:
                linked.linked_supplier = central_sup
            if country and linked.country_id != country.id and not linked.has_history:
                linked.country = country
            linked.is_active = central_sup.is_active
            linked.save()
            return linked

        if country is None:
            raise ValidationError({"country_id": "Country of origin is required for this supplier."})

        return OriginSupplier.objects.create(
            country=country,
            linked_supplier=central_sup,
            name=central_sup.name,
            contact_person=central_sup.contact_person or "",
            phone=central_sup.phone or "",
            email=central_sup.email or "",
            address=central_sup.address or "",
            notes=central_sup.notes or "",
            is_active=central_sup.is_active,
            created_by=user,
        )

    def create(self, request, *args, **kwargs):
        input_serializer = OriginStockReceiptCreateSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data

        try:
            warehouse = Warehouse.objects.get(id=data["warehouse_id"])
            country = CountryOfOrigin.objects.get(id=data["country_id"])
            supplier = self._resolve_origin_supplier(data["supplier_id"], country, request.user, require_active=True)
            egg_grade = (
                OriginEggGrade.objects.get(id=data["egg_grade_id"])
                if data.get("egg_grade_id")
                else None
            )
            packaging_unit = (
                OriginPackagingUnit.objects.get(id=data["packaging_unit_id"])
                if data.get("packaging_unit_id")
                else None
            )
        except Warehouse.DoesNotExist:
            return Response({"warehouse_id": "Selected target warehouse not found."}, status=status.HTTP_400_BAD_REQUEST)
        except CountryOfOrigin.DoesNotExist:
            return Response({"country_id": "Selected country of origin not found."}, status=status.HTTP_400_BAD_REQUEST)
        except OriginSupplier.DoesNotExist:
            return Response({"supplier_id": "Selected supplier not found."}, status=status.HTTP_400_BAD_REQUEST)
        except OriginEggGrade.DoesNotExist:
            return Response({"egg_grade_id": "Selected egg size / grade not found."}, status=status.HTTP_400_BAD_REQUEST)
        except OriginPackagingUnit.DoesNotExist:
            return Response({"packaging_unit_id": "Selected packaging unit not found."}, status=status.HTTP_400_BAD_REQUEST)

        brand_product = None
        if data.get("brand_product_id") or data.get("product_id"):
            brand_product = resolve_brand_product(
                brand_product_id=data.get("brand_product_id"),
                product_id=data.get("product_id"),
            )

        receipt = receive_origin_stock(
            warehouse=warehouse,
            country=country,
            supplier=supplier,
            brand_product=brand_product,
            egg_grade=egg_grade,
            packaging_unit=packaging_unit,
            quantity=data["quantity"],
            unit_label=data.get("unit_label", "CARTON"),
            eggs_per_unit=data.get("eggs_per_unit", 1),
            receipt_date=data.get("receipt_date"),
            expiry_date=data.get("expiry_date"),
            batch_reference=data["batch_reference"],
            po_invoice_reference=data.get("po_invoice_reference", ""),
            notes=data.get("notes", ""),
            created_by=request.user,
            idempotency_key=data.get("idempotency_key"),
        )

        refreshed = self.get_queryset().get(pk=receipt.pk)
        return Response(
            OriginStockReceiptSerializer(refreshed).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        return self.partial_update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        receipt = self.get_object()
        edit_serializer = OriginStockReceiptEditSerializer(data=request.data)
        edit_serializer.is_valid(raise_exception=True)
        data = edit_serializer.validated_data

        try:
            warehouse = Warehouse.objects.get(id=data["warehouse_id"]) if "warehouse_id" in data else None
            country = CountryOfOrigin.objects.get(id=data["country_id"]) if "country_id" in data else None
            supplier = (
                self._resolve_origin_supplier(
                    data["supplier_id"],
                    country or receipt.country,
                    request.user,
                    require_active=False,
                )
                if "supplier_id" in data
                else None
            )
            egg_grade = (
                OriginEggGrade.objects.get(id=data["egg_grade_id"])
                if data.get("egg_grade_id")
                else None
            )
            packaging_unit = (
                OriginPackagingUnit.objects.get(id=data["packaging_unit_id"])
                if data.get("packaging_unit_id")
                else None
            )
        except Warehouse.DoesNotExist:
            return Response({"warehouse_id": "Selected warehouse not found."}, status=status.HTTP_400_BAD_REQUEST)
        except CountryOfOrigin.DoesNotExist:
            return Response({"country_id": "Selected country not found."}, status=status.HTTP_400_BAD_REQUEST)
        except OriginSupplier.DoesNotExist:
            return Response({"supplier_id": "Selected supplier not found."}, status=status.HTTP_400_BAD_REQUEST)
        except OriginEggGrade.DoesNotExist:
            return Response({"egg_grade_id": "Selected egg grade not found."}, status=status.HTTP_400_BAD_REQUEST)
        except OriginPackagingUnit.DoesNotExist:
            return Response({"packaging_unit_id": "Selected packaging unit not found."}, status=status.HTTP_400_BAD_REQUEST)

        brand_product = None
        if data.get("brand_product_id") or data.get("product_id"):
            brand_product = resolve_brand_product(
                brand_product_id=data.get("brand_product_id"),
                product_id=data.get("product_id"),
            )

        expiry_arg = data["expiry_date"] if "expiry_date" in data else ...

        updated_receipt, _adjustment = edit_origin_shipment(
            receipt=receipt,
            reason=data["reason"],
            edited_by=request.user,
            warehouse=warehouse,
            country=country,
            supplier=supplier,
            brand_product=brand_product,
            egg_grade=egg_grade,
            packaging_unit=packaging_unit,
            quantity=data.get("quantity"),
            receipt_date=data.get("receipt_date"),
            expiry_date=expiry_arg,
            batch_reference=data.get("batch_reference"),
            po_invoice_reference=data.get("po_invoice_reference"),
            notes=data.get("notes"),
        )

        refreshed = self.get_queryset().get(pk=updated_receipt.pk)
        return Response(OriginStockReceiptSerializer(refreshed).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def reverse(self, request, pk=None):
        receipt = self.get_object()
        rev_serializer = OriginStockReceiptReverseSerializer(data=request.data)
        rev_serializer.is_valid(raise_exception=True)

        updated_receipt, _adjustment = reverse_origin_shipment(
            receipt=receipt,
            reason=rev_serializer.validated_data["reason"],
            reversed_by=request.user,
        )
        refreshed = self.get_queryset().get(pk=updated_receipt.pk)
        return Response(OriginStockReceiptSerializer(refreshed).data, status=status.HTTP_200_OK)


class OriginStockAdjustmentViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only audit trail of all Origin Stock shipment edits, quantity corrections, and reversals.
    """

    serializer_class = OriginStockAdjustmentSerializer
    permission_classes = [IsAuthenticated, IsOriginStockBalanceViewAllowed]

    def get_queryset(self):
        user = self.request.user
        if not user or not user.is_authenticated or user.role == UserRole.SALESMAN:
            return OriginStockAdjustment.objects.none()

        qs = OriginStockAdjustment.objects.select_related("receipt", "adjusted_by").all()

        receipt_id = self.request.query_params.get("receipt_id")
        if receipt_id:
            qs = qs.filter(receipt_id=receipt_id)

        adj_type = self.request.query_params.get("adjustment_type")
        if adj_type:
            qs = qs.filter(adjustment_type=adj_type)

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(receipt__receipt_number__icontains=search)
                | models.Q(reason__icontains=search)
                | models.Q(receipt__batch_reference__icontains=search)
            )

        return qs.order_by("-created_at")

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsAdjustmentAdmin])
    def reverse(self, request, pk=None):
        movement = self.get_object()
        serializer = StockMovementReverseInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rev = reverse_stock_movement(
            movement=movement,
            reason=serializer.validated_data["reason"],
            reversed_by=request.user,
        )
        return Response(StockMovementSerializer(rev).data, status=status.HTTP_201_CREATED)


class OriginStockBalanceView(APIView):
    """
    GET /api/v1/origin/balances/
    Returns origin stock balances grouped by Warehouse, Country, Supplier, Brand/Product, and Egg Size/Grade,
    showing received quantity, adjusted quantity, and current origin balance.
    Supports filtering by warehouse_id, country_id, supplier_id, brand_product_id,
    egg_grade_id, batch_reference, expiry_date, expiry_from, expiry_to, and include_inactive.
    """

    permission_classes = [IsAuthenticated, IsOriginStockBalanceViewAllowed]

    def get(self, request):
        warehouse_id = request.query_params.get("warehouse_id") or None
        country_id = request.query_params.get("country_id") or None
        supplier_id = request.query_params.get("supplier_id") or None
        brand_product_id = request.query_params.get("brand_product_id") or None
        egg_grade_id = request.query_params.get("egg_grade_id") or None
        batch_reference = request.query_params.get("batch_reference") or None
        expiry_date = request.query_params.get("expiry_date") or None
        expiry_from = request.query_params.get("expiry_from") or None
        expiry_to = request.query_params.get("expiry_to") or None
        include_inactive_param = request.query_params.get("include_inactive", "true").lower()
        include_inactive = include_inactive_param not in ("false", "0")

        data = get_origin_stock_balances(
            warehouse_id=warehouse_id,
            country_id=country_id,
            supplier_id=supplier_id,
            brand_product_id=brand_product_id,
            egg_grade_id=egg_grade_id,
            batch_reference=batch_reference,
            expiry_date=expiry_date,
            expiry_from=expiry_from,
            expiry_to=expiry_to,
            include_inactive=include_inactive,
        )
        return Response(data, status=status.HTTP_200_OK)


# ===========================================================================
# Unified Financial Management & Customer Returns / Credit Notes (OWNER & ACCOUNTANT)
# ===========================================================================
class CustomerReturnViewSet(viewsets.ModelViewSet):
    """
    Customer Sales Returns & Credit Notes.
    Strictly accessible to OWNER and ACCOUNTANT (403 for SALESMAN, MANAGER, WAREHOUSE).
    Final approve & reject strictly OWNER only.
    """

    serializer_class = CustomerReturnSerializer
    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        qs = (
            CustomerReturn.objects.select_related(
                "customer",
                "invoice",
                "warehouse",
                "created_by",
                "verified_by",
                "approved_by",
                "rejected_by",
                "reversed_by",
            )
            .prefetch_related(
                "items__product",
                "items__batch",
                "items__packaging_unit",
                "audit_logs__actor",
                "credit_allocations__invoice",
                "credit_allocations__allocated_by",
                "credit_refunds__refunded_by",
            )
            .all()
        )
        customer_id = self.request.query_params.get("customer_id")
        if customer_id:
            qs = qs.filter(customer_id=customer_id)
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        return qs.order_by("-created_at")

    def create(self, request, *args, **kwargs):
        inp = CustomerReturnCreateInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = inp.validated_data

        customer = Customer.objects.filter(id=data["customer_id"]).first()
        if not customer:
            return Response({"customer_id": "Customer not found."}, status=status.HTTP_400_BAD_REQUEST)
        invoice = Invoice.objects.filter(id=data["invoice_id"]).first()
        if not invoice:
            return Response({"invoice_id": "Invoice not found."}, status=status.HTTP_400_BAD_REQUEST)
        warehouse = Warehouse.objects.filter(id=data["warehouse_id"]).first()
        if not warehouse:
            return Response({"warehouse_id": "Warehouse not found."}, status=status.HTTP_400_BAD_REQUEST)

        cr = create_customer_return(
            customer=customer,
            invoice=invoice,
            warehouse=warehouse,
            items_data=data["items"],
            reason=data["reason"],
            created_by=request.user,
            notes=data.get("notes", ""),
            idempotency_key=data.get("idempotency_key"),
        )
        return Response(CustomerReturnSerializer(cr).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        cr = self.get_object()
        updated = verify_customer_return(
            customer_return=cr,
            verified_by=request.user,
            notes=request.data.get("notes", ""),
        )
        return Response(CustomerReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can approve customer returns and issue credit notes."},
                status=status.HTTP_403_FORBIDDEN,
            )
        cr = self.get_object()
        updated = approve_customer_return(
            customer_return=cr,
            approved_by=request.user,
            notes=request.data.get("notes", ""),
        )
        return Response(CustomerReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can reject customer returns."},
                status=status.HTTP_403_FORBIDDEN,
            )
        cr = self.get_object()
        updated = reject_customer_return(
            customer_return=cr,
            rejected_by=request.user,
            rejection_reason=request.data.get("rejection_reason", ""),
        )
        return Response(CustomerReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="allocate-credit")
    def allocate_credit(self, request, pk=None):
        cr = self.get_object()
        target_invoice_id = request.data.get("invoice_id")
        if not target_invoice_id:
            return Response({"invoice_id": "Target invoice_id is required."}, status=status.HTTP_400_BAD_REQUEST)
        target_invoice = Invoice.objects.filter(id=target_invoice_id).first()
        if not target_invoice:
            return Response({"invoice_id": "Target invoice not found."}, status=status.HTTP_404_NOT_FOUND)
        allocate_customer_credit(
            customer_return=cr,
            target_invoice=target_invoice,
            amount=request.data.get("amount", "0"),
            allocated_by=request.user,
            notes=request.data.get("notes", ""),
            idempotency_key=request.data.get("idempotency_key"),
        )
        cr.refresh_from_db()
        return Response(CustomerReturnSerializer(cr).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="refund-credit")
    def refund_credit(self, request, pk=None):
        cr = self.get_object()
        refund_customer_credit(
            customer_return=cr,
            amount=request.data.get("amount", "0"),
            payment_method=request.data.get("payment_method", "CASH"),
            refunded_by=request.user,
            refund_date=request.data.get("refund_date"),
            reference_number=request.data.get("reference_number", ""),
            notes=request.data.get("notes", ""),
            idempotency_key=request.data.get("idempotency_key"),
        )
        cr.refresh_from_db()
        return Response(CustomerReturnSerializer(cr).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def reverse(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can reverse an approved customer return."},
                status=status.HTTP_403_FORBIDDEN,
            )
        cr = self.get_object()
        updated = reverse_customer_return(
            customer_return=cr,
            reversed_by=request.user,
            reason=request.data.get("reason", ""),
        )
        return Response(CustomerReturnSerializer(updated).data, status=status.HTTP_200_OK)


class FinancialManagementCustomerSearchView(APIView):
    """
    GET /api/v1/financial-management/customers/?search=...
    Search customers by name, phone, customer_code, or invoice number.
    Restricted to OWNER and ACCOUNTANT.
    """

    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]

    def get(self, request):
        search = (request.query_params.get("search") or "").strip()
        qs = Customer.objects.filter(is_active=True).order_by("name")
        if search:
            inv_customer_ids = Invoice.objects.filter(
                invoice_number__icontains=search
            ).values_list("customer_id", flat=True)
            qs = qs.filter(
                models.Q(name__icontains=search)
                | models.Q(phone__icontains=search)
                | models.Q(customer_code__icontains=search)
                | models.Q(id__in=inv_customer_ids)
            ).distinct()
        serializer = CustomerSerializer(qs[:50], many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class FinancialManagementCustomerOverviewView(APIView):
    """
    GET /api/v1/financial-management/customers/<customer_id>/overview/
    Aggregates trusted backend balance, statement, invoices, payments, and customer returns.
    Restricted to OWNER and ACCOUNTANT.
    """

    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]

    def get(self, request, customer_id):
        customer = Customer.objects.filter(id=customer_id).first()
        if not customer:
            return Response({"detail": "Customer not found."}, status=status.HTTP_404_NOT_FOUND)

        balance = get_customer_account_balance(customer)
        statement = get_customer_statement(customer)

        invoices_qs = (
            Invoice.objects.filter(customer=customer)
            .exclude(status=InvoiceStatus.DRAFT)
            .select_related("customer", "sales_order__salesman", "stock_salesman", "created_by")
            .prefetch_related("items__product", "items__packaging_unit", "allocations__payment__received_by", "audit_logs__actor")
            .order_by("-invoice_date", "-created_at")
        )
        payments_qs = (
            Payment.objects.filter(customer=customer)
            .select_related("customer", "received_by", "handover")
            .prefetch_related("allocations__invoice")
            .order_by("-payment_date", "-created_at")
        )
        returns_qs = (
            CustomerReturn.objects.filter(customer=customer)
            .select_related("customer", "invoice", "warehouse", "created_by", "verified_by", "approved_by", "rejected_by")
            .prefetch_related("items__product", "items__batch", "items__packaging_unit", "audit_logs__actor")
            .order_by("-created_at")
        )

        return Response(
            {
                "customer": CustomerSerializer(customer).data,
                "balance": balance,
                "statement": statement,
                "invoices": InvoiceSerializer(invoices_qs, many=True).data,
                "payments": PaymentSerializer(payments_qs, many=True).data,
                "customer_returns": CustomerReturnSerializer(returns_qs, many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class FinancialManagementInvoicesView(APIView):
    """
    GET /api/v1/financial-management/invoices/
    Search invoices by invoice_number, customer name, customer code, invoice_date, status, payment_mode.
    Restricted to OWNER and ACCOUNTANT.
    """

    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]

    def get(self, request):
        qs = (
            Invoice.objects.exclude(status=InvoiceStatus.DRAFT)
            .select_related("customer", "sales_order__salesman", "stock_salesman", "created_by", "updated_by")
            .prefetch_related("items__product", "items__packaging_unit", "allocations__payment__received_by", "audit_logs__actor")
            .order_by("-invoice_date", "-created_at")
        )
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                models.Q(invoice_number__icontains=search)
                | models.Q(customer__name__icontains=search)
                | models.Q(customer_name__icontains=search)
                | models.Q(customer__customer_code__icontains=search)
            )
        status_param = (request.query_params.get("status") or "").strip()
        if status_param:
            statuses = [s.strip().upper() for s in status_param.split(",") if s.strip()]
            qs = qs.filter(status__in=statuses)
        mode_param = (request.query_params.get("payment_mode") or "").strip().upper()
        if mode_param:
            qs = qs.filter(payment_mode=mode_param)
        inv_date = (request.query_params.get("invoice_date") or "").strip()
        if inv_date:
            qs = qs.filter(invoice_date=inv_date)

        return Response(InvoiceSerializer(qs[:100], many=True).data, status=status.HTTP_200_OK)


class FinancialManagementInvoiceCorrectView(APIView):
    """
    POST /api/v1/financial-management/invoices/<invoice_id>/correct/
    Audited invoice correction respecting UNPAID / PARTIALLY_PAID / PAID rules.
    Restricted to OWNER and ACCOUNTANT.
    """

    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]

    def post(self, request, invoice_id):
        invoice = Invoice.objects.filter(id=invoice_id).first()
        if not invoice:
            return Response({"detail": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = ManualInvoiceUpdateInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_manual_invoice(
            invoice=invoice,
            data=serializer.validated_data,
            updated_by=request.user,
            attachment=request.FILES.get("attachment"),
        )
        return Response(InvoiceSerializer(updated).data, status=status.HTTP_200_OK)


class ProductionBatchViewSet(viewsets.ModelViewSet):
    """
    Production runs converting raw supplier egg batches into traceable finished products.
      - List / Retrieve: OWNER, MANAGER, WAREHOUSE, ACCOUNTANT
      - Create: OWNER, MANAGER, WAREHOUSE
      - Reverse: OWNER, MANAGER only
    """

    serializer_class = ProductionBatchSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated(), IsStockReceivingAllowed()]
        if self.action == "reverse":
            return [IsAuthenticated(), IsAdjustmentAdmin()]
        return [IsAuthenticated(), IsWarehouseStockViewAllowed()]

    def get_queryset(self):
        qs = (
            ProductionBatch.objects.select_related(
                "warehouse", "product", "packaging_unit", "destination_salesman", "created_by", "reversed_by"
            )
            .prefetch_related(
                "consumptions__source_receipt",
                "consumptions__country_of_origin",
                "consumptions__origin_supplier",
                "finished_stock_batches__origin_supplier",
                "finished_stock_batches__country_of_origin",
                "finished_stock_batches__source_receipt",
            )
            .all()
        )
        warehouse_id = self.request.query_params.get("warehouse_id")
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)
        product_id = self.request.query_params.get("product_id")
        if product_id:
            qs = qs.filter(product_id=product_id)
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                models.Q(production_number__icontains=search)
                | models.Q(product__name__icontains=search)
                | models.Q(consumptions__raw_batch_reference__icontains=search)
                | models.Q(consumptions__origin_supplier__name__icontains=search)
            ).distinct()
        return qs.order_by("-production_date", "-created_at")

    def create(self, request, *args, **kwargs):
        input_ser = ProductionCreateInputSerializer(data=request.data)
        input_ser.is_valid(raise_exception=True)
        data = input_ser.validated_data

        try:
            warehouse = Warehouse.objects.get(id=data["warehouse_id"])
            product = Product.objects.get(id=data["product_id"])
            packaging_unit = (
                PackagingUnit.objects.get(id=data["packaging_unit_id"])
                if data.get("packaging_unit_id")
                else None
            )
            destination_salesman = (
                User.objects.get(id=data["destination_salesman_id"])
                if data.get("destination_salesman_id")
                else None
            )
        except (Warehouse.DoesNotExist, Product.DoesNotExist, PackagingUnit.DoesNotExist, User.DoesNotExist) as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        pb = create_production_batch(
            warehouse=warehouse,
            product=product,
            quantity_produced=data["quantity_produced"],
            allocations=data["allocations"],
            packaging_unit=packaging_unit,
            eggs_per_pack=data.get("eggs_per_pack"),
            destination_type=data.get("destination_type", "WAREHOUSE"),
            destination_salesman=destination_salesman,
            production_date=data.get("production_date"),
            expiry_date=data.get("expiry_date"),
            notes=data.get("notes", ""),
            idempotency_key=data.get("idempotency_key"),
            created_by=request.user,
        )
        refreshed = self.get_queryset().get(pk=pb.pk)
        return Response(ProductionBatchSerializer(refreshed).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def reverse(self, request, pk=None):
        pb = self.get_object()
        rev_ser = ProductionReverseInputSerializer(data=request.data)
        rev_ser.is_valid(raise_exception=True)
        updated = reverse_production_batch(
            production_batch=pb,
            reason=rev_ser.validated_data["reason"],
            reversed_by=request.user,
        )
        refreshed = self.get_queryset().get(pk=updated.pk)
        return Response(ProductionBatchSerializer(refreshed).data, status=status.HTTP_200_OK)


class ConnectedInventoryReportsView(APIView):
    """
    GET /api/v1/inventory/reports/
    Returns all 8 connected inventory reports (JSON) or CSV export (?export=csv&report_type=...).
    """

    permission_classes = [IsAuthenticated, IsWarehouseStockViewAllowed]

    def get(self, request):
        data = get_connected_inventory_reports(
            warehouse_id=request.query_params.get("warehouse_id") or None,
            country_id=request.query_params.get("country_id") or None,
            supplier_id=request.query_params.get("supplier_id") or None,
            product_id=request.query_params.get("product_id") or None,
            salesman_id=request.query_params.get("salesman_id") or None,
            batch_query=request.query_params.get("batch") or None,
            date_from=request.query_params.get("date_from") or None,
            date_to=request.query_params.get("date_to") or None,
        )

        if request.query_params.get("export", "").lower() == "csv":
            report_type = request.query_params.get("report_type", "batch-history")
            csv_content = export_inventory_report_csv(report_type, data)
            resp = HttpResponse(csv_content, content_type="text/csv")
            resp["Content-Disposition"] = f'attachment; filename="inventory_{report_type}.csv"'
            return resp

        return Response(data, status=status.HTTP_200_OK)


# ===========================================================================
# Unified Financial Management & Customer Returns / Credit Notes (OWNER & ACCOUNTANT)
# ===========================================================================
class CustomerReturnViewSet(viewsets.ModelViewSet):
    """
    Customer Sales Returns & Credit Notes.
    Strictly accessible to OWNER and ACCOUNTANT (403 for SALESMAN, MANAGER, WAREHOUSE).
    Final approve & reject strictly OWNER only.
    """

    serializer_class = CustomerReturnSerializer
    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        qs = (
            CustomerReturn.objects.select_related(
                "customer",
                "invoice",
                "warehouse",
                "created_by",
                "verified_by",
                "approved_by",
                "rejected_by",
                "reversed_by",
            )
            .prefetch_related(
                "items__product",
                "items__batch",
                "items__packaging_unit",
                "audit_logs__actor",
                "credit_allocations__invoice",
                "credit_allocations__allocated_by",
                "credit_refunds__refunded_by",
            )
            .all()
        )
        customer_id = self.request.query_params.get("customer_id")
        if customer_id:
            qs = qs.filter(customer_id=customer_id)
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        return qs.order_by("-created_at")

    def create(self, request, *args, **kwargs):
        inp = CustomerReturnCreateInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = inp.validated_data

        customer = Customer.objects.filter(id=data["customer_id"]).first()
        if not customer:
            return Response({"customer_id": "Customer not found."}, status=status.HTTP_400_BAD_REQUEST)
        invoice = Invoice.objects.filter(id=data["invoice_id"]).first()
        if not invoice:
            return Response({"invoice_id": "Invoice not found."}, status=status.HTTP_400_BAD_REQUEST)
        warehouse = Warehouse.objects.filter(id=data["warehouse_id"]).first()
        if not warehouse:
            return Response({"warehouse_id": "Warehouse not found."}, status=status.HTTP_400_BAD_REQUEST)

        cr = create_customer_return(
            customer=customer,
            invoice=invoice,
            warehouse=warehouse,
            items_data=data["items"],
            reason=data["reason"],
            created_by=request.user,
            notes=data.get("notes", ""),
            idempotency_key=data.get("idempotency_key"),
        )
        return Response(CustomerReturnSerializer(cr).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        cr = self.get_object()
        updated = verify_customer_return(
            customer_return=cr,
            verified_by=request.user,
            notes=request.data.get("notes", ""),
        )
        return Response(CustomerReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can approve customer returns and issue credit notes."},
                status=status.HTTP_403_FORBIDDEN,
            )
        cr = self.get_object()
        updated = approve_customer_return(
            customer_return=cr,
            approved_by=request.user,
            notes=request.data.get("notes", ""),
        )
        return Response(CustomerReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can reject customer returns."},
                status=status.HTTP_403_FORBIDDEN,
            )
        cr = self.get_object()
        updated = reject_customer_return(
            customer_return=cr,
            rejected_by=request.user,
            rejection_reason=request.data.get("rejection_reason", ""),
        )
        return Response(CustomerReturnSerializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="allocate-credit")
    def allocate_credit(self, request, pk=None):
        cr = self.get_object()
        target_invoice_id = request.data.get("invoice_id")
        if not target_invoice_id:
            return Response({"invoice_id": "Target invoice_id is required."}, status=status.HTTP_400_BAD_REQUEST)
        target_invoice = Invoice.objects.filter(id=target_invoice_id).first()
        if not target_invoice:
            return Response({"invoice_id": "Target invoice not found."}, status=status.HTTP_404_NOT_FOUND)
        allocate_customer_credit(
            customer_return=cr,
            target_invoice=target_invoice,
            amount=request.data.get("amount", "0"),
            allocated_by=request.user,
            notes=request.data.get("notes", ""),
            idempotency_key=request.data.get("idempotency_key"),
        )
        cr.refresh_from_db()
        return Response(CustomerReturnSerializer(cr).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="refund-credit")
    def refund_credit(self, request, pk=None):
        cr = self.get_object()
        refund_customer_credit(
            customer_return=cr,
            amount=request.data.get("amount", "0"),
            payment_method=request.data.get("payment_method", "CASH"),
            refunded_by=request.user,
            refund_date=request.data.get("refund_date"),
            reference_number=request.data.get("reference_number", ""),
            notes=request.data.get("notes", ""),
            idempotency_key=request.data.get("idempotency_key"),
        )
        cr.refresh_from_db()
        return Response(CustomerReturnSerializer(cr).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def reverse(self, request, pk=None):
        if request.user.role != UserRole.OWNER:
            return Response(
                {"detail": "Only OWNER can reverse an approved customer return."},
                status=status.HTTP_403_FORBIDDEN,
            )
        cr = self.get_object()
        updated = reverse_customer_return(
            customer_return=cr,
            reversed_by=request.user,
            reason=request.data.get("reason", ""),
        )
        return Response(CustomerReturnSerializer(updated).data, status=status.HTTP_200_OK)


class FinancialManagementCustomerSearchView(APIView):
    """
    GET /api/v1/financial-management/customers/?search=...
    Search customers by name, phone, customer_code, or invoice number.
    Restricted to OWNER and ACCOUNTANT.
    """

    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]

    def get(self, request):
        search = (request.query_params.get("search") or "").strip()
        qs = Customer.objects.filter(is_active=True).order_by("name")
        if search:
            inv_customer_ids = Invoice.objects.filter(
                invoice_number__icontains=search
            ).values_list("customer_id", flat=True)
            qs = qs.filter(
                models.Q(name__icontains=search)
                | models.Q(phone__icontains=search)
                | models.Q(customer_code__icontains=search)
                | models.Q(id__in=inv_customer_ids)
            ).distinct()
        serializer = CustomerSerializer(qs[:50], many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class FinancialManagementCustomerOverviewView(APIView):
    """
    GET /api/v1/financial-management/customers/<customer_id>/overview/
    Aggregates trusted backend balance, statement, invoices, payments, and customer returns.
    Restricted to OWNER and ACCOUNTANT.
    """

    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]

    def get(self, request, customer_id):
        customer = Customer.objects.filter(id=customer_id).first()
        if not customer:
            return Response({"detail": "Customer not found."}, status=status.HTTP_404_NOT_FOUND)

        balance = get_customer_account_balance(customer)
        statement = get_customer_statement(customer)

        invoices_qs = (
            Invoice.objects.filter(customer=customer)
            .exclude(status=InvoiceStatus.DRAFT)
            .select_related("customer", "sales_order__salesman", "stock_salesman", "created_by")
            .prefetch_related("items__product", "items__packaging_unit", "allocations__payment__received_by", "audit_logs__actor")
            .order_by("-invoice_date", "-created_at")
        )
        payments_qs = (
            Payment.objects.filter(customer=customer)
            .select_related("customer", "received_by", "handover")
            .prefetch_related("allocations__invoice")
            .order_by("-payment_date", "-created_at")
        )
        returns_qs = (
            CustomerReturn.objects.filter(customer=customer)
            .select_related("customer", "invoice", "warehouse", "created_by", "verified_by", "approved_by", "rejected_by")
            .prefetch_related("items__product", "items__batch", "items__packaging_unit", "audit_logs__actor")
            .order_by("-created_at")
        )

        return Response(
            {
                "customer": CustomerSerializer(customer).data,
                "balance": balance,
                "statement": statement,
                "invoices": InvoiceSerializer(invoices_qs, many=True).data,
                "payments": PaymentSerializer(payments_qs, many=True).data,
                "customer_returns": CustomerReturnSerializer(returns_qs, many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class FinancialManagementInvoicesView(APIView):
    """
    GET /api/v1/financial-management/invoices/
    Search invoices by invoice_number, customer name, customer code, invoice_date, status, payment_mode.
    Restricted to OWNER and ACCOUNTANT.
    """

    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]

    def get(self, request):
        qs = (
            Invoice.objects.exclude(status=InvoiceStatus.DRAFT)
            .select_related("customer", "sales_order__salesman", "stock_salesman", "created_by", "updated_by")
            .prefetch_related("items__product", "items__packaging_unit", "allocations__payment__received_by", "audit_logs__actor")
            .order_by("-invoice_date", "-created_at")
        )
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                models.Q(invoice_number__icontains=search)
                | models.Q(customer__name__icontains=search)
                | models.Q(customer_name__icontains=search)
                | models.Q(customer__customer_code__icontains=search)
            )
        status_param = (request.query_params.get("status") or "").strip()
        if status_param:
            statuses = [s.strip().upper() for s in status_param.split(",") if s.strip()]
            qs = qs.filter(status__in=statuses)
        mode_param = (request.query_params.get("payment_mode") or "").strip().upper()
        if mode_param:
            qs = qs.filter(payment_mode=mode_param)
        inv_date = (request.query_params.get("invoice_date") or "").strip()
        if inv_date:
            qs = qs.filter(invoice_date=inv_date)

        return Response(InvoiceSerializer(qs[:100], many=True).data, status=status.HTTP_200_OK)


class FinancialManagementInvoiceCorrectView(APIView):
    """
    POST /api/v1/financial-management/invoices/<invoice_id>/correct/
    Audited invoice correction respecting UNPAID / PARTIALLY_PAID / PAID rules.
    Restricted to OWNER and ACCOUNTANT.
    """

    permission_classes = [IsAuthenticated, IsFinancialManagementPermission]

    def post(self, request, invoice_id):
        invoice = Invoice.objects.filter(id=invoice_id).first()
        if not invoice:
            return Response({"detail": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = ManualInvoiceUpdateInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_manual_invoice(
            invoice=invoice,
            data=serializer.validated_data,
            updated_by=request.user,
            attachment=request.FILES.get("attachment"),
        )
        return Response(InvoiceSerializer(updated).data, status=status.HTTP_200_OK)







