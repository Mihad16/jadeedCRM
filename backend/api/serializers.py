"""
Serializers for Jadeed Al Jazeera CRM authentication & user management.
"""

import json
from decimal import Decimal
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.db.models import Sum
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    CashHandover,
    CashHandoverStatus,
    Customer,
    CustomerCreditAllocation,
    CustomerCreditRefund,
    CustomerReturn,
    CustomerReturnAuditLog,
    CustomerReturnItem,
    CustomerReturnStatus,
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
    InvoiceAuditAction,
    InvoiceAuditLog,
    InvoiceItem,
    InvoicePaymentMode,
    InvoiceSource,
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
    ProductionConsumption,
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
    VanReturn,
    VanReturnAuditLog,
    VanReturnItem,
    VanReturnStatus,
    Warehouse,
    _normalize_name,
)


class UserPublicSerializer(serializers.ModelSerializer):
    """
    Safe serializer for current user profile and user listings.
    Never exposes passwords or sensitive internals.
    """

    role_display = serializers.CharField(source="get_role_display", read_only=True)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "role_display",
            "phone_number",
            "is_active",
            "date_joined",
            "last_login",
        ]
        read_only_fields = [
            "id",
            "email",
            "role",
            "role_display",
            "full_name",
            "is_active",
            "date_joined",
            "last_login",
        ]


class UserMeUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer for the /auth/me/ endpoint (PATCH / PUT).
    Strictly permits only safe profile fields.
    Role, email, and permissions CANNOT be modified here.
    """

    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone_number"]


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Custom SimpleJWT token serializer.
    Authenticates with email + password, embeds role and full_name in token claims,
    and returns user profile metadata alongside access and refresh tokens.
    """

    username_field = "email"

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        # Custom claims embedded in the JWT payload
        token["email"] = user.email
        token["role"] = user.role
        token["full_name"] = user.full_name
        return token

    def validate(self, attrs):
        email = attrs.get("email", "").strip().lower()
        password = attrs.get("password", "")

        if not email or not password:
            raise serializers.ValidationError(
                {"detail": "Both email and password are required."}
            )

        # Authenticate using Django's authentication system (case-insensitive email lookup)
        user = authenticate(
            request=self.context.get("request"),
            username=email,
            password=password,
        )

        if not user or not user.is_active:
            raise serializers.ValidationError(
                {"detail": "No active account found with the given credentials."}
            )

        self.user = user
        refresh = self.get_token(user)

        data = {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
            "user": UserPublicSerializer(user).data,
        }

        return data


class UserAdminCreateSerializer(serializers.ModelSerializer):
    """
    Serializer used by OWNER and MANAGER to create new staff accounts.
    Strictly checks that MANAGER cannot create OWNER or MANAGER accounts.
    Hashes password using Django's password hashing system.
    """

    password = serializers.CharField(
        write_only=True,
        required=True,
        style={"input_type": "password"},
    )
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "role_display",
            "phone_number",
            "is_active",
            "password",
            "date_joined",
        ]
        read_only_fields = ["id", "full_name", "role_display", "date_joined"]

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        target_role = attrs.get("role", UserRole.SALESMAN)

        # Permission gate for Manager:
        if request and request.user.role == UserRole.MANAGER:
            if target_role in (UserRole.OWNER, UserRole.MANAGER):
                raise serializers.ValidationError(
                    {"role": "Managers can only create SALESMAN, WAREHOUSE, or ACCOUNTANT users."}
                )

        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        # create_user properly normalizes and hashes the password via set_password
        user = User.objects.create_user(password=password, **validated_data)
        return user


class UserAdminUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer for updating users.
    Enforces role hierarchy:
      - Managers cannot edit Owners or Managers.
      - Managers cannot promote anyone to Owner or Manager.
      - Users cannot change their own role.
    """

    password = serializers.CharField(
        write_only=True,
        required=False,
        style={"input_type": "password"},
    )
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "role_display",
            "phone_number",
            "is_active",
            "password",
            "date_joined",
        ]
        read_only_fields = ["id", "full_name", "role_display", "date_joined"]

    def validate_email(self, value):
        normalized = value.strip().lower()
        instance = getattr(self, "instance", None)
        qs = User.objects.filter(email__iexact=normalized)
        if instance:
            qs = qs.exclude(pk=instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def validate_password(self, value):
        if value:
            validate_password(value)
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        instance = self.instance
        acting_user = request.user if request else None

        if acting_user and instance:
            # Users cannot change their own role or active status
            if acting_user.id == instance.id:
                if "role" in attrs and attrs["role"] != instance.role:
                    raise serializers.ValidationError(
                        {"role": "You cannot change your own role."}
                    )
                if "is_active" in attrs and attrs["is_active"] != instance.is_active:
                    raise serializers.ValidationError(
                        {"is_active": "You cannot alter your own active status."}
                    )

            # Manager restrictions
            if acting_user.role == UserRole.MANAGER:
                # Manager cannot modify Owner or another Manager
                if instance.role in (UserRole.OWNER, UserRole.MANAGER) and instance.id != acting_user.id:
                    raise serializers.ValidationError(
                        {"detail": "Managers cannot edit Owner or Manager accounts."}
                    )
                # Manager cannot promote anyone to Owner or Manager
                if "role" in attrs and attrs["role"] in (UserRole.OWNER, UserRole.MANAGER):
                    raise serializers.ValidationError(
                        {"role": "Managers cannot promote users to Owner or Manager."}
                    )

        return attrs

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


# ===========================================================================
# Day 3: Helper Code Generator
# ===========================================================================
def generate_code(prefix, model_class, field_name):
    """Delegates to centralized atomic UAE-timezone reference number generator."""
    from .reference_service import generate_reference_number
    return generate_reference_number(prefix, model_class, field_name)


# ===========================================================================
# Day 3: Customer & Supplier Serializers
# ===========================================================================
class CustomerSerializer(serializers.ModelSerializer):
    """
    Serializer for Customer entities.
    Enforces that Salesmen cannot modify credit limits or reassign salesmen.
    """

    customer_code = serializers.CharField(required=False, allow_blank=True)
    customer_type_display = serializers.CharField(
        source="get_customer_type_display", read_only=True
    )
    assigned_salesman_detail = UserPublicSerializer(
        source="assigned_salesman", read_only=True
    )
    total_credit_sales = serializers.SerializerMethodField()
    total_invoiced = serializers.SerializerMethodField()
    total_payments = serializers.SerializerMethodField()
    outstanding_balance = serializers.SerializerMethodField()
    has_business_history = serializers.BooleanField(read_only=True)

    class Meta:
        model = Customer
        fields = [
            "id",
            "customer_code",
            "name",
            "contact_person",
            "phone",
            "email",
            "trn",
            "address",
            "area",
            "customer_type",
            "customer_type_display",
            "credit_limit",
            "payment_terms",
            "notes",
            "has_business_history",
            "total_credit_sales",
            "total_invoiced",
            "total_payments",
            "outstanding_balance",
            "assigned_salesman",
            "assigned_salesman_detail",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "has_business_history",
            "total_credit_sales",
            "total_invoiced",
            "total_payments",
            "outstanding_balance",
            "created_at",
            "updated_at",
        ]

    def _get_invoiced_total(self, obj) -> Decimal:
        if hasattr(obj, "annotated_total_invoiced") and obj.annotated_total_invoiced is not None:
            return obj.annotated_total_invoiced
        return (
            Invoice.objects.filter(
                customer=obj,
                status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID],
            ).aggregate(Sum("total_amount"))["total_amount__sum"]
            or Decimal("0.00")
        )

    def _get_payments_total(self, obj) -> Decimal:
        if hasattr(obj, "annotated_total_payments") and obj.annotated_total_payments is not None:
            return obj.annotated_total_payments
        return (
            Payment.objects.filter(
                customer=obj,
                status=PaymentStatus.CONFIRMED,
            ).aggregate(Sum("amount"))["amount__sum"]
            or Decimal("0.00")
        )

    def get_total_credit_sales(self, obj) -> str:
        if hasattr(obj, "annotated_total_credit_sales") and obj.annotated_total_credit_sales is not None:
            val = obj.annotated_total_credit_sales
        else:
            val = (
                Invoice.objects.filter(
                    customer=obj,
                    status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID],
                    payment_mode=InvoicePaymentMode.CREDIT,
                ).aggregate(Sum("total_amount"))["total_amount__sum"]
                or Decimal("0.00")
            )
        return f"{val:.2f}"

    def get_total_invoiced(self, obj) -> str:
        return f"{self._get_invoiced_total(obj):.2f}"

    def get_total_payments(self, obj) -> str:
        return f"{self._get_payments_total(obj):.2f}"

    def get_outstanding_balance(self, obj) -> str:
        outstanding = max(Decimal("0.00"), self._get_invoiced_total(obj) - self._get_payments_total(obj))
        return f"{outstanding:.2f}"

    def validate_credit_limit(self, value):
        if value < 0:
            raise serializers.ValidationError("Credit limit cannot be negative.")
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        user = request.user if request else None

        # Auto-assign customer_code if omitted
        if not attrs.get("customer_code") and not self.instance:
            attrs["customer_code"] = generate_code("CUS", Customer, "customer_code")

        # Security: Salesman role restrictions
        if user and user.role == UserRole.SALESMAN:
            if not self.instance:
                # Salesman creating customer always assigns to himself
                attrs["assigned_salesman"] = user
            else:
                # Salesman cannot change assigned salesman
                if (
                    "assigned_salesman" in attrs
                    and attrs["assigned_salesman"] != self.instance.assigned_salesman
                ):
                    raise serializers.ValidationError(
                        {"assigned_salesman": "Salesmen cannot reassign customer accounts."}
                    )
                # Salesman cannot modify credit limit
                if (
                    "credit_limit" in attrs
                    and attrs["credit_limit"] != self.instance.credit_limit
                ):
                    raise serializers.ValidationError(
                        {"credit_limit": "Salesmen cannot modify customer credit limits."}
                    )

        return attrs


class SupplierSerializer(serializers.ModelSerializer):
    """Serializer for Supplier records."""

    supplier_code = serializers.CharField(required=False, allow_blank=True, max_length=50)
    name = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=255,
        error_messages={
            "required": "Supplier name is required.",
            "blank": "Supplier name cannot be blank.",
            "null": "Supplier name is required.",
        },
    )
    phone = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=50,
        error_messages={
            "required": "Phone number is required.",
            "blank": "Phone number cannot be blank.",
            "null": "Phone number is required.",
        },
    )
    city = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=100,
        error_messages={
            "required": "City is required.",
            "blank": "City cannot be blank.",
            "null": "City is required.",
        },
    )
    supplier_type_display = serializers.CharField(
        source="get_supplier_type_display", read_only=True
    )
    has_business_history = serializers.BooleanField(read_only=True)

    class Meta:
        model = Supplier
        fields = [
            "id",
            "supplier_code",
            "name",
            "contact_person",
            "phone",
            "email",
            "trn",
            "address",
            "city",
            "state",
            "country",
            "postcode",
            "supplier_type",
            "supplier_type_display",
            "credit_limit",
            "opening_balance",
            "notes",
            "has_business_history",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "has_business_history", "created_at", "updated_at"]

    _OPTIONAL_STRING_FIELDS = (
        "contact_person",
        "email",
        "trn",
        "address",
        "state",
        "postcode",
        "notes",
    )

    def to_internal_value(self, data):
        if isinstance(data, dict):
            normalized = data.copy()
            for field in self._OPTIONAL_STRING_FIELDS:
                if field in normalized and normalized[field] is None:
                    normalized[field] = ""
            if "country" in normalized and (
                normalized["country"] is None or str(normalized["country"]).strip() == ""
            ):
                normalized["country"] = "United Arab Emirates"
            if "supplier_code" in normalized and normalized["supplier_code"] is None:
                normalized["supplier_code"] = ""
            data = normalized
        return super().to_internal_value(data)

    def validate_name(self, value):
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("Supplier name cannot be blank.")
        qs = Supplier.objects.filter(name__iexact=clean)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(f"A supplier named '{clean}' already exists.")
        return clean

    def validate_phone(self, value):
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("Phone number cannot be blank.")
        return clean

    def validate_city(self, value):
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("City cannot be blank.")
        return clean

    def validate_supplier_code(self, value):
        clean = value.strip()
        if not clean:
            if self.instance:
                raise serializers.ValidationError("Supplier code cannot be blank.")
            return ""
        qs = Supplier.objects.filter(supplier_code__iexact=clean)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(f"Supplier code '{clean}' already exists.")
        return clean

    def validate_trn(self, value):
        return value.strip()

    def validate_credit_limit(self, value):
        if value < 0:
            raise serializers.ValidationError("Credit limit cannot be negative.")
        return value

    def validate_opening_balance(self, value):
        if value < 0:
            raise serializers.ValidationError("Opening balance cannot be negative.")
        return value

    def validate(self, attrs):
        if not attrs.get("supplier_code") and not self.instance:
            attrs["supplier_code"] = generate_code("SUP", Supplier, "supplier_code")
        return attrs


# ===========================================================================
# Day 3: Product, Packaging Units & Pricing Serializers
# ===========================================================================
class PackagingUnitSerializer(serializers.ModelSerializer):
    """Serializer for Packaging Units."""

    name_display = serializers.CharField(source="get_name_display", read_only=True)

    class Meta:
        model = PackagingUnit
        fields = [
            "id",
            "name",
            "name_display",
            "eggs_per_unit",
            "is_active",
        ]
        read_only_fields = ["id"]

    def validate_eggs_per_unit(self, value):
        if value <= 0:
            raise serializers.ValidationError("Eggs per unit must be greater than zero.")
        return value


class ProductPriceSerializer(serializers.ModelSerializer):
    """
    Serializer for Product Pricing.
    Ensures exact decimal accuracy for all monetary values.
    """

    product_name = serializers.CharField(source="product.name", read_only=True)
    product_code = serializers.CharField(source="product.product_code", read_only=True)
    packaging_unit_name = serializers.CharField(
        source="packaging_unit.get_name_display", read_only=True
    )
    eggs_per_unit = serializers.IntegerField(
        source="packaging_unit.eggs_per_unit", read_only=True
    )

    class Meta:
        model = ProductPrice
        fields = [
            "id",
            "product",
            "product_name",
            "product_code",
            "packaging_unit",
            "packaging_unit_name",
            "eggs_per_unit",
            "selling_price",
            "purchase_price",
            "currency",
            "effective_from",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_selling_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Selling price must be greater than zero.")
        return value

    def validate_purchase_price(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Purchase price cannot be negative.")
        return value

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if request and hasattr(request, "user") and request.user.is_authenticated:
            if getattr(request.user, "role", None) == UserRole.SALESMAN:
                data.pop("purchase_price", None)
                data.pop("default_purchase_price", None)
        return data


class ProductSerializer(serializers.ModelSerializer):
    """Serializer for Egg Products with nested active price matrix."""

    product_code = serializers.CharField(required=False, allow_blank=True)
    egg_type_display = serializers.CharField(source="get_egg_type_display", read_only=True)
    size_display = serializers.CharField(source="get_size_display", read_only=True)
    default_packaging_unit_name = serializers.CharField(
        source="default_packaging_unit.get_name_display", read_only=True, default=""
    )
    resolved_eggs_per_pack = serializers.IntegerField(read_only=True)
    resolved_eggs_per_piece = serializers.IntegerField(read_only=True)
    resolved_pieces_per_carton = serializers.IntegerField(read_only=True)
    resolved_eggs_per_carton = serializers.IntegerField(read_only=True)
    prices = ProductPriceSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "product_code",
            "name",
            "egg_type",
            "egg_type_display",
            "size",
            "size_display",
            "brand",
            "default_packaging_unit",
            "default_packaging_unit_name",
            "eggs_per_pack",
            "eggs_per_piece",
            "pieces_per_carton",
            "resolved_eggs_per_pack",
            "resolved_eggs_per_piece",
            "resolved_pieces_per_carton",
            "resolved_eggs_per_carton",
            "description",
            "is_active",
            "prices",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        if not attrs.get("product_code") and not self.instance:
            attrs["product_code"] = generate_code("PROD", Product, "product_code")

        epp = attrs.get("eggs_per_piece", self.instance.eggs_per_piece if self.instance else None)
        ppc = attrs.get("pieces_per_carton", self.instance.pieces_per_carton if self.instance else None)
        if epp is not None and int(epp) <= 0:
            raise serializers.ValidationError({"eggs_per_piece": "Eggs per piece must be a positive integer."})
        if ppc is not None and int(ppc) <= 0:
            raise serializers.ValidationError({"pieces_per_carton": "Pieces per carton must be a positive integer."})
        if (epp is None) != (ppc is None):
            raise serializers.ValidationError(
                {"eggs_per_piece": "Both eggs per piece and pieces per carton must be provided together."}
            )
        if epp is not None and ppc is not None:
            attrs["eggs_per_pack"] = int(epp) * int(ppc)
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if request and hasattr(request, "user") and request.user.is_authenticated:
            if getattr(request.user, "role", None) == UserRole.SALESMAN:
                data.pop("purchase_price", None)
                data.pop("default_purchase_price", None)
                if "prices" in data and isinstance(data["prices"], list):
                    for p in data["prices"]:
                        if isinstance(p, dict):
                            p.pop("purchase_price", None)
                            p.pop("default_purchase_price", None)
        return data


# ===========================================================================
# Day 4: Inventory, Warehouses, Batches & Movements Serializers
# ===========================================================================
class WarehouseSerializer(serializers.ModelSerializer):
    """Warehouse facility serializer."""

    class Meta:
        model = Warehouse
        fields = [
            "id",
            "name",
            "location",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class StockLocationSerializer(serializers.ModelSerializer):
    """Physical or logical stock location serializer."""

    location_type_display = serializers.CharField(source="get_location_type_display", read_only=True)

    class Meta:
        model = StockLocation
        fields = [
            "id",
            "name",
            "location_type",
            "location_type_display",
            "warehouse",
            "salesman",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class StockBatchSerializer(serializers.ModelSerializer):
    """Intake batch tracking serializer."""

    product_name = serializers.CharField(source="product.name", read_only=True)
    product_code = serializers.CharField(source="product.product_code", read_only=True)
    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True)
    origin_supplier_name = serializers.CharField(source="origin_supplier.name", read_only=True, default="")
    country_of_origin_name = serializers.CharField(source="country_of_origin.name", read_only=True, default="")
    source_receipt_number = serializers.CharField(source="source_receipt.receipt_number", read_only=True, default="")
    production_number = serializers.CharField(source="production_batch.production_number", read_only=True, default="")

    class Meta:
        model = StockBatch
        fields = [
            "id",
            "product",
            "product_name",
            "product_code",
            "warehouse",
            "warehouse_name",
            "batch_number",
            "origin_supplier",
            "origin_supplier_name",
            "country_of_origin",
            "country_of_origin_name",
            "source_receipt",
            "source_receipt_number",
            "production_batch",
            "production_number",
            "eggs_per_pack",
            "received_date",
            "expiry_date",
            "notes",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class StockMovementSerializer(serializers.ModelSerializer):
    """
    Immutable ledger stock movement record.
    Provides complete traceability for egg inventory changes.
    """

    product_name = serializers.CharField(source="product.name", read_only=True)
    product_code = serializers.CharField(source="product.product_code", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)
    source_location_name = serializers.CharField(source="source_location.name", read_only=True)
    destination_location_name = serializers.CharField(source="destination_location.name", read_only=True)
    movement_type_display = serializers.CharField(source="get_movement_type_display", read_only=True)
    packaging_unit_name = serializers.CharField(source="packaging_unit.get_name_display", read_only=True)
    origin_supplier_name = serializers.CharField(source="batch.origin_supplier.name", read_only=True, default="")
    country_of_origin_name = serializers.CharField(source="batch.country_of_origin.name", read_only=True, default="")
    source_receipt_number = serializers.CharField(source="batch.source_receipt.receipt_number", read_only=True, default="")
    raw_batch_reference = serializers.CharField(source="batch.source_receipt.batch_reference", read_only=True, default="")
    production_number = serializers.CharField(source="production_batch.production_number", read_only=True, default="")
    cancelled_by_name = serializers.CharField(source="cancelled_by.get_full_name", read_only=True, default="")
    created_by_name = serializers.CharField(source="created_by.get_full_name", read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            "id",
            "product",
            "product_name",
            "product_code",
            "batch",
            "batch_number",
            "origin_supplier_name",
            "country_of_origin_name",
            "source_receipt_number",
            "raw_batch_reference",
            "source_location",
            "source_location_name",
            "destination_location",
            "destination_location_name",
            "movement_type",
            "movement_type_display",
            "quantity",
            "packaging_unit",
            "packaging_unit_name",
            "base_quantity",
            "movement_date",
            "reference_number",
            "idempotency_key",
            "production_batch",
            "production_number",
            "is_reversed",
            "reversed_by_movement",
            "reversal_reason",
            "cancelled_by",
            "cancelled_by_name",
            "cancelled_at",
            "notes",
            "created_by",
            "created_by_name",
            "created_at",
        ]
        read_only_fields = fields


class StockReturnRequestSerializer(serializers.ModelSerializer):
    """Salesman return request serializer."""

    salesman_name = serializers.CharField(source="salesman.get_full_name", read_only=True)
    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)
    packaging_unit_name = serializers.CharField(source="packaging_unit.get_name_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    created_by_name = serializers.CharField(source="created_by.get_full_name", read_only=True)
    confirmed_by_name = serializers.CharField(source="confirmed_by.get_full_name", read_only=True)

    class Meta:
        model = StockReturnRequest
        fields = [
            "id",
            "return_number",
            "salesman",
            "salesman_name",
            "warehouse",
            "warehouse_name",
            "product",
            "product_name",
            "batch",
            "batch_number",
            "packaging_unit",
            "packaging_unit_name",
            "quantity",
            "base_quantity",
            "reason",
            "status",
            "status_display",
            "movement",
            "created_by",
            "created_by_name",
            "confirmed_by",
            "confirmed_by_name",
            "created_at",
            "confirmed_at",
        ]
        read_only_fields = [
            "id",
            "return_number",
            "base_quantity",
            "status",
            "movement",
            "created_by",
            "confirmed_by",
            "created_at",
            "confirmed_at",
        ]


class DamageRecordSerializer(serializers.ModelSerializer):
    """Damage audit record serializer."""

    product_name = serializers.CharField(source="product.name", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    packaging_unit_name = serializers.CharField(source="packaging_unit.get_name_display", read_only=True)
    reported_by_name = serializers.CharField(source="reported_by.get_full_name", read_only=True)

    class Meta:
        model = DamageRecord
        fields = [
            "id",
            "damage_number",
            "product",
            "product_name",
            "batch",
            "batch_number",
            "location",
            "location_name",
            "packaging_unit",
            "packaging_unit_name",
            "quantity",
            "base_quantity",
            "reason",
            "notes",
            "reported_by",
            "reported_by_name",
            "movement",
            "created_at",
        ]
        read_only_fields = ["id", "damage_number", "base_quantity", "movement", "reported_by", "created_at"]


# ---------------------------------------------------------------------------
# Action Input Serializers
# ---------------------------------------------------------------------------
class StockReceiveInputSerializer(serializers.Serializer):
    """Input validation for legacy/opening stock intake into warehouse."""

    product_id = serializers.UUIDField()
    warehouse_id = serializers.UUIDField()
    batch_number = serializers.CharField(max_length=100)
    quantity = serializers.IntegerField(min_value=1)
    packaging_unit_id = serializers.UUIDField(required=False, allow_null=True)
    received_date = serializers.DateField(required=False)
    expiry_date = serializers.DateField(required=False, allow_null=True)
    reference_number = serializers.CharField(max_length=100, required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    idempotency_key = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)


class StockTransferLineInputSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    batch_id = serializers.UUIDField(required=False, allow_null=True)
    quantity = serializers.IntegerField(min_value=1)
    packaging_unit_id = serializers.UUIDField(required=False, allow_null=True)


class StockTransferInputSerializer(serializers.Serializer):
    """Input validation for issuing stock from warehouse to salesman van (single or multi-line)."""

    salesman_id = serializers.IntegerField()
    warehouse_id = serializers.UUIDField()
    product_id = serializers.UUIDField(required=False, allow_null=True)
    batch_id = serializers.UUIDField(required=False, allow_null=True)
    quantity = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    packaging_unit_id = serializers.UUIDField(required=False, allow_null=True)
    items = StockTransferLineInputSerializer(many=True, required=False)
    transfer_date = serializers.DateField(required=False)
    reference_number = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    idempotency_key = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)

    def validate(self, attrs):
        items = attrs.get("items")
        if items:
            if len(items) == 0:
                raise serializers.ValidationError({"items": "At least one product batch line is required."})
            return attrs
        if not attrs.get("product_id"):
            raise serializers.ValidationError({"product_id": "Product is required."})
        if not attrs.get("quantity"):
            raise serializers.ValidationError({"quantity": "Quantity is required."})
        return attrs
    idempotency_key = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)

    def to_internal_value(self, data):
        if isinstance(data, dict):
            data = dict(data)
            if "date" in data and "transfer_date" not in data:
                data["transfer_date"] = data["date"]
            for nullable in ("batch_id", "packaging_unit_id", "idempotency_key", "transfer_date"):
                if nullable in data and data[nullable] == "":
                    data[nullable] = None
        return super().to_internal_value(data)



class StockReturnCreateInputSerializer(serializers.Serializer):
    """Input validation for salesman unsold return request."""

    warehouse_id = serializers.UUIDField()
    product_id = serializers.UUIDField()
    batch_id = serializers.UUIDField(required=False, allow_null=True)
    quantity = serializers.IntegerField(min_value=1)
    packaging_unit_id = serializers.UUIDField(required=False, allow_null=True)
    reason = serializers.CharField(required=False, allow_blank=True)


class DamageRecordInputSerializer(serializers.Serializer):
    """Input validation for reporting damaged/broken eggs."""

    product_id = serializers.UUIDField()
    location_id = serializers.UUIDField(required=False, allow_null=True)
    batch_id = serializers.UUIDField(required=False, allow_null=True)
    quantity = serializers.IntegerField(min_value=1)
    packaging_unit_id = serializers.UUIDField(required=False, allow_null=True)
    reason = serializers.CharField(max_length=255)
    notes = serializers.CharField(required=False, allow_blank=True)


class StockAdjustmentInputSerializer(serializers.Serializer):
    """Input validation for audit cycle count adjustments and physical count reconciliation."""

    warehouse_id = serializers.UUIDField()
    product_id = serializers.UUIDField()
    batch_id = serializers.UUIDField(required=False, allow_null=True)
    quantity = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    actual_quantity = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    packaging_unit_id = serializers.UUIDField(required=False, allow_null=True)
    adjustment_type = serializers.ChoiceField(choices=['INCREASE', 'DECREASE'], required=False, allow_null=True)
    reason = serializers.CharField(max_length=255)
    notes = serializers.CharField(required=False, allow_blank=True)
    idempotency_key = serializers.CharField(max_length=100, required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs.get("actual_quantity") is None and attrs.get("quantity") is None:
            raise serializers.ValidationError(
                "Either 'actual_quantity' (for physical count reconciliation) or 'quantity' (for differential adjustment) is required."
            )
        if attrs.get("actual_quantity") is None and not attrs.get("adjustment_type"):
            raise serializers.ValidationError(
                {"adjustment_type": "Adjustment type ('INCREASE' or 'DECREASE') is required when entering differential quantity."}
            )
        return attrs


# ===========================================================================
# Day 5: Sales Orders, Deliveries & Invoices Serializers
# ===========================================================================
class SalesOrderItemSerializer(serializers.ModelSerializer):
    """Line item serializer with packaging conversion and remaining quantity."""

    product_name = serializers.CharField(source='product.name', read_only=True)
    product_code = serializers.CharField(source='product.product_code', read_only=True)
    packaging_unit_name = serializers.CharField(source='packaging_unit.get_name_display', read_only=True)
    delivered_quantity = serializers.IntegerField(read_only=True)
    remaining_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = SalesOrderItem
        fields = [
            'id',
            'product',
            'product_name',
            'product_code',
            'packaging_unit',
            'packaging_unit_name',
            'quantity',
            'base_quantity',
            'unit_price',
            'discount',
            'tax_rate',
            'tax_amount',
            'line_total',
            'delivered_quantity',
            'remaining_quantity',
        ]
        read_only_fields = fields


class SalesOrderSerializer(serializers.ModelSerializer):
    """Full sales order serializer including lines and customer metadata."""

    customer_name = serializers.CharField(source='customer.name', read_only=True)
    customer_phone = serializers.CharField(source='customer.phone', read_only=True)
    customer_area = serializers.CharField(source='customer.area', read_only=True)
    salesman_name = serializers.CharField(source='salesman.get_full_name', read_only=True)
    salesman_email = serializers.CharField(source='salesman.email', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    sales_type_display = serializers.CharField(source='get_sales_type_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.get_full_name', read_only=True)
    items = SalesOrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = SalesOrder
        fields = [
            'id',
            'order_number',
            'customer',
            'customer_name',
            'customer_phone',
            'customer_area',
            'salesman',
            'salesman_name',
            'salesman_email',
            'sales_type',
            'sales_type_display',
            'order_date',
            'status',
            'status_display',
            'subtotal',
            'discount_amount',
            'tax_amount',
            'total_amount',
            'notes',
            'created_by',
            'created_by_name',
            'approved_by',
            'approved_by_name',
            'approved_at',
            'idempotency_key',
            'items',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields


class DeliveryItemSerializer(serializers.ModelSerializer):
    """Delivery item line serializer."""

    product_name = serializers.CharField(source='order_item.product.name', read_only=True)
    packaging_unit_name = serializers.CharField(source='order_item.packaging_unit.get_name_display', read_only=True)
    movement_id = serializers.UUIDField(source='movement.id', read_only=True)

    class Meta:
        model = DeliveryItem
        fields = [
            'id',
            'order_item',
            'product_name',
            'packaging_unit_name',
            'quantity_delivered',
            'base_quantity_delivered',
            'movement_id',
        ]
        read_only_fields = fields


class DeliverySerializer(serializers.ModelSerializer):
    """Delivery record serializer."""

    customer_name = serializers.CharField(source='order.customer.name', read_only=True)
    order_number = serializers.CharField(source='order.order_number', read_only=True)
    salesman_name = serializers.CharField(source='salesman.get_full_name', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    delivered_by_name = serializers.CharField(source='delivered_by.get_full_name', read_only=True)
    items = DeliveryItemSerializer(many=True, read_only=True)

    class Meta:
        model = Delivery
        fields = [
            'id',
            'delivery_number',
            'order',
            'order_number',
            'customer_name',
            'salesman',
            'salesman_name',
            'delivery_date',
            'status',
            'status_display',
            'warehouse',
            'warehouse_name',
            'notes',
            'delivered_by',
            'delivered_by_name',
            'items',
            'created_at',
        ]
        read_only_fields = fields


class InvoiceItemSerializer(serializers.ModelSerializer):
    """Immutable snapshot invoice line serializer."""

    class Meta:
        model = InvoiceItem
        fields = [
            'id',
            'product',
            'product_name',
            'product_code',
            'egg_type',
            'size',
            'country_of_origin',
            'country_of_origin_name',
            'stock_batch',
            'production_batch_number',
            'source_supplier',
            'source_supplier_name',
            'packaging_unit',
            'packaging_unit_name',
            'eggs_per_unit',
            'quantity',
            'base_quantity',
            'unit_price',
            'discount',
            'taxable_amount',
            'tax_rate',
            'tax_amount',
            'line_total',
        ]
        read_only_fields = fields


class InvoiceAuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()
    action_display = serializers.CharField(source='get_action_display', read_only=True)

    class Meta:
        model = InvoiceAuditLog
        fields = ['id', 'action', 'action_display', 'actor', 'actor_name', 'reason', 'changes', 'created_at']
        read_only_fields = fields

    def get_actor_name(self, obj) -> str:
        if obj.actor:
            return obj.actor.get_full_name() or obj.actor.email
        return ''


class InvoicePaymentAllocationSummarySerializer(serializers.ModelSerializer):
    payment_number = serializers.CharField(source='payment.payment_number', read_only=True)
    payment_date = serializers.DateField(source='payment.payment_date', read_only=True)
    payment_method = serializers.CharField(source='payment.payment_method', read_only=True)
    payment_method_display = serializers.CharField(source='payment.get_payment_method_display', read_only=True)
    payment_status = serializers.CharField(source='payment.status', read_only=True)
    reference_number = serializers.CharField(source='payment.reference_number', read_only=True)
    received_by_name = serializers.CharField(source='payment.received_by.get_full_name', read_only=True)
    previously_paid = serializers.SerializerMethodField()
    remaining_balance_after = serializers.SerializerMethodField()

    class Meta:
        model = PaymentAllocation
        fields = [
            'id',
            'payment',
            'payment_number',
            'payment_date',
            'payment_method',
            'payment_method_display',
            'payment_status',
            'reference_number',
            'received_by_name',
            'allocated_amount',
            'previously_paid',
            'remaining_balance_after',
            'created_at',
        ]

    def get_previously_paid(self, obj) -> str:
        prior = (
            PaymentAllocation.objects.filter(
                invoice=obj.invoice,
                payment__status=PaymentStatus.CONFIRMED,
                created_at__lt=obj.created_at,
            ).aggregate(Sum("allocated_amount"))["allocated_amount__sum"]
            or Decimal("0.00")
        )
        return f"{prior:.2f}"

    def get_remaining_balance_after(self, obj) -> str:
        prior = Decimal(self.get_previously_paid(obj))
        rem = max(
            Decimal("0.00"),
            obj.invoice.total_amount - prior - obj.allocated_amount - obj.invoice.total_credited,
        )
        return f"{rem:.2f}"
        read_only_fields = fields


class InvoiceSerializer(serializers.ModelSerializer):
    """Commercial tax invoice serializer (Automatic & Manual)."""

    customer_name = serializers.SerializerMethodField()
    customer_phone = serializers.SerializerMethodField()
    customer_area = serializers.CharField(source='customer.area', read_only=True)
    customer_address = serializers.SerializerMethodField()
    customer_trn = serializers.SerializerMethodField()
    company_name = serializers.SerializerMethodField()
    company_address = serializers.SerializerMethodField()
    company_phone = serializers.SerializerMethodField()
    company_email = serializers.SerializerMethodField()
    company_trn = serializers.SerializerMethodField()
    order_number = serializers.CharField(source='sales_order.order_number', read_only=True)
    delivery_number = serializers.CharField(source='delivery.delivery_number', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    source_display = serializers.CharField(source='get_source_display', read_only=True)
    payment_mode_display = serializers.CharField(source='get_payment_mode_display', read_only=True)
    stock_treatment_display = serializers.CharField(source='get_stock_treatment_display', read_only=True)
    stock_warehouse_name = serializers.CharField(source='stock_warehouse.name', read_only=True)
    stock_salesman_name = serializers.SerializerMethodField()
    salesman_name = serializers.SerializerMethodField()
    salesman_phone = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()
    updated_by_name = serializers.SerializerMethodField()
    cancelled_by_name = serializers.SerializerMethodField()
    total_paid = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    total_credited = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    outstanding_balance = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    items = InvoiceItemSerializer(many=True, read_only=True)
    audit_logs = InvoiceAuditLogSerializer(many=True, read_only=True)
    payment_allocations = InvoicePaymentAllocationSummarySerializer(source='allocations', many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = [
            'id',
            'invoice_number',
            'source',
            'source_display',
            'payment_mode',
            'payment_mode_display',
            'external_reference',
            'manual_entry_reason',
            'attachment',
            'stock_treatment',
            'stock_treatment_display',
            'stock_warehouse',
            'stock_warehouse_name',
            'stock_salesman',
            'stock_salesman_name',
            'salesman_name',
            'salesman_phone',
            'customer',
            'customer_name',
            'customer_phone',
            'customer_area',
            'customer_address',
            'customer_trn',
            'company_name',
            'company_address',
            'company_phone',
            'company_email',
            'company_trn',
            'sales_order',
            'order_number',
            'delivery',
            'delivery_number',
            'invoice_date',
            'subtotal',
            'discount_amount',
            'taxable_amount',
            'tax_amount',
            'total_amount',
            'total_paid',
            'total_credited',
            'outstanding_balance',
            'status',
            'status_display',
            'notes',
            'created_by',
            'created_by_name',
            'updated_by',
            'updated_by_name',
            'cancelled_by',
            'cancelled_by_name',
            'cancelled_at',
            'cancellation_reason',
            'items',
            'audit_logs',
            'payment_allocations',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields

    def get_customer_name(self, obj) -> str:
        return obj.customer_name or (obj.customer.name if obj.customer else '')

    def get_customer_phone(self, obj) -> str:
        return obj.customer_phone or (obj.customer.phone if obj.customer else '')

    def get_customer_address(self, obj) -> str:
        if obj.customer_address:
            return obj.customer_address
        if obj.customer:
            return f"{obj.customer.area}, {obj.customer.address}".strip(', ')
        return ''

    def get_customer_trn(self, obj) -> str:
        return obj.customer_trn or (obj.customer.trn if obj.customer else '')

    def _company_profile(self):
        if not hasattr(self, '_cached_company_profile'):
            from .sales_service import get_company_tax_profile
            self._cached_company_profile = get_company_tax_profile()
        return self._cached_company_profile

    def get_company_name(self, obj) -> str:
        return obj.company_name or self._company_profile().get('company_name', '')

    def get_company_address(self, obj) -> str:
        return obj.company_address or self._company_profile().get('company_address', '')

    def get_company_phone(self, obj) -> str:
        return obj.company_phone or self._company_profile().get('company_phone', '')

    def get_company_email(self, obj) -> str:
        return obj.company_email or self._company_profile().get('company_email', '')

    def get_company_trn(self, obj) -> str:
        return obj.company_trn or self._company_profile().get('company_trn', '')

    def _resolve_salesman(self, obj):
        if obj.sales_order_id and obj.sales_order and obj.sales_order.salesman_id:
            return obj.sales_order.salesman
        if obj.delivery_id and obj.delivery and obj.delivery.salesman_id:
            return obj.delivery.salesman
        if obj.stock_salesman_id and obj.stock_salesman:
            return obj.stock_salesman
        if obj.customer_id and obj.customer and obj.customer.assigned_salesman_id:
            return obj.customer.assigned_salesman
        return obj.created_by

    def get_salesman_name(self, obj) -> str:
        salesman = self._resolve_salesman(obj)
        if salesman:
            return salesman.get_full_name() or salesman.email
        return ''

    def get_salesman_phone(self, obj) -> str:
        salesman = self._resolve_salesman(obj)
        if salesman:
            return getattr(salesman, 'phone_number', '') or ''
        return ''

    def get_stock_salesman_name(self, obj) -> str:
        if obj.stock_salesman:
            return obj.stock_salesman.get_full_name() or obj.stock_salesman.email
        return ''

    def get_destination_salesman_name(self, obj) -> str:
        if obj.destination_salesman:
            return obj.destination_salesman.get_full_name() or obj.destination_salesman.email
        return ""

    def get_created_by_name(self, obj) -> str:
        if obj.created_by:
            return obj.created_by.get_full_name() or obj.created_by.email
        return ''

    def get_updated_by_name(self, obj) -> str:
        if obj.updated_by:
            return obj.updated_by.get_full_name() or obj.updated_by.email
        return ''

    def get_cancelled_by_name(self, obj) -> str:
        if obj.cancelled_by:
            return obj.cancelled_by.get_full_name() or obj.cancelled_by.email
        return ''


class InvoiceVoidInputSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=3, max_length=1000)


# ---------------------------------------------------------------------------
# Input Validation Serializers
# ---------------------------------------------------------------------------
class OrderLineInputSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    batch_id = serializers.UUIDField(required=False, allow_null=True)
    packaging_unit_id = serializers.UUIDField(required=False, allow_null=True)
    quantity = serializers.IntegerField(min_value=1)
    unit_price = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    discount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=Decimal('0.00'))
    tax_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, default=Decimal('5.00'))


class SalesOrderCreateInputSerializer(serializers.Serializer):
    customer_id = serializers.UUIDField()
    salesman_id = serializers.IntegerField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    idempotency_key = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
    items = OrderLineInputSerializer(many=True)


class DeliveryItemInputSerializer(serializers.Serializer):
    order_item_id = serializers.UUIDField()
    batch_id = serializers.UUIDField(required=False, allow_null=True)
    quantity_delivered = serializers.IntegerField(min_value=1)


class DeliveryCreateInputSerializer(serializers.Serializer):
    warehouse_id = serializers.UUIDField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    payment_mode = serializers.ChoiceField(
        choices=[InvoicePaymentMode.CASH, InvoicePaymentMode.CREDIT],
        required=False,
        default=InvoicePaymentMode.CREDIT,
    )
    items = DeliveryItemInputSerializer(many=True)

    def to_internal_value(self, data):
        raw = dict(data) if isinstance(data, dict) else data
        if isinstance(raw, dict) and isinstance(raw.get('payment_mode'), str) and raw['payment_mode'].strip():
            raw['payment_mode'] = raw['payment_mode'].strip().upper()
        return super().to_internal_value(raw)


class DirectSaleInputSerializer(serializers.Serializer):
    customer_id = serializers.UUIDField()
    salesman_id = serializers.IntegerField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    payment_mode = serializers.ChoiceField(
        choices=[InvoicePaymentMode.CASH, InvoicePaymentMode.CREDIT],
        required=False,
        default=InvoicePaymentMode.CREDIT,
    )
    idempotency_key = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
    items = OrderLineInputSerializer(many=True)

    def to_internal_value(self, data):
        raw = dict(data) if isinstance(data, dict) else data
        if isinstance(raw, dict) and isinstance(raw.get('payment_mode'), str) and raw['payment_mode'].strip():
            raw['payment_mode'] = raw['payment_mode'].strip().upper()
        return super().to_internal_value(raw)


class ManualInvoiceLineInputSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    batch_id = serializers.UUIDField(required=False, allow_null=True)
    country_of_origin_id = serializers.UUIDField(required=False, allow_null=True)
    packaging_unit_id = serializers.UUIDField(required=False, allow_null=True)
    quantity = serializers.IntegerField(min_value=1)
    unit_price = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    discount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=Decimal('0.00'))
    tax_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, default=Decimal('5.00'))


class ManualInvoiceCreateInputSerializer(serializers.Serializer):
    invoice_number = serializers.CharField(max_length=50)
    invoice_date = serializers.DateField()
    customer_id = serializers.UUIDField()
    manual_entry_reason = serializers.CharField()
    stock_treatment = serializers.ChoiceField(
        choices=[ManualStockTreatment.DEDUCT_NOW, ManualStockTreatment.ALREADY_DEDUCTED]
    )
    warehouse_id = serializers.UUIDField(required=False, allow_null=True)
    salesman_id = serializers.IntegerField(required=False, allow_null=True)
    sales_order_id = serializers.UUIDField(required=False, allow_null=True)
    delivery_id = serializers.UUIDField(required=False, allow_null=True)
    confirm_already_deducted = serializers.BooleanField(required=False, default=False)
    payment_mode = serializers.ChoiceField(
        choices=['CREDIT', 'UNPAID', 'CASH', 'CARD', 'BANK_TRANSFER', 'ALREADY_RECORDED'],
        required=False,
        default='CREDIT',
    )
    paid_amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    payment_date = serializers.DateField(required=False, allow_null=True)
    payment_reference = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    existing_payment_id = serializers.UUIDField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default='')
    idempotency_key = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
    items = ManualInvoiceLineInputSerializer(many=True)

    def to_internal_value(self, data):
        # Support multipart/form-data where items may be JSON-encoded and empty strings represent nulls
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        # Handle QueryDict single-value extraction cleanly
        if hasattr(mutable, 'dict'):
            raw = mutable.dict()
        else:
            raw = dict(mutable)

        if isinstance(raw.get('items'), str):
            try:
                raw['items'] = json.loads(raw['items'])
            except (ValueError, TypeError):
                raise serializers.ValidationError({'items': 'Invalid JSON payload for invoice items.'})

        for nullable_field in (
            'warehouse_id',
            'salesman_id',
            'sales_order_id',
            'delivery_id',
            'paid_amount',
            'payment_date',
            'existing_payment_id',
            'idempotency_key',
        ):
            if nullable_field in raw and raw[nullable_field] == '':
                raw[nullable_field] = None

        return super().to_internal_value(raw)


class ManualInvoiceUpdateInputSerializer(serializers.Serializer):
    invoice_number = serializers.CharField(max_length=50, required=False)
    invoice_date = serializers.DateField(required=False)
    manual_entry_reason = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    customer_trn = serializers.CharField(max_length=50, required=False, allow_blank=True)
    edit_reason = serializers.CharField()
    items = ManualInvoiceLineInputSerializer(many=True, required=False)

    def to_internal_value(self, data):
        raw = data.dict() if hasattr(data, 'dict') else dict(data)
        if isinstance(raw.get('items'), str):
            try:
                raw['items'] = json.loads(raw['items'])
            except (ValueError, TypeError):
                raise serializers.ValidationError({'items': 'Invalid JSON payload for invoice items.'})
        return super().to_internal_value(raw)


class ManualReconcileInputSerializer(serializers.Serializer):
    external_reference = serializers.CharField(max_length=100)
    reason = serializers.CharField()


class CompanyTaxProfileUpdateSerializer(serializers.Serializer):
    company_name = serializers.CharField(max_length=255, required=False)
    company_address = serializers.CharField(required=False, allow_blank=True)
    company_phone = serializers.CharField(max_length=50, required=False, allow_blank=True)
    company_email = serializers.EmailField(required=False, allow_blank=True)
    company_trn = serializers.CharField(max_length=50, required=False, allow_blank=True)
    is_trn_verified = serializers.BooleanField(required=False)


# ===========================================================================
# Day 6: Payments, Allocations, Cash Handovers & Expenses Serializers
# ===========================================================================
class PaymentAllocationSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    invoice_total = serializers.DecimalField(source="invoice.total_amount", max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = PaymentAllocation
        fields = [
            "id",
            "invoice",
            "invoice_number",
            "invoice_total",
            "allocated_amount",
            "created_at",
        ]
        read_only_fields = fields


class PaymentSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True)
    customer_phone = serializers.CharField(source="customer.phone", read_only=True)
    received_by_name = serializers.CharField(source="received_by.get_full_name", read_only=True)
    payment_method_display = serializers.CharField(source="get_payment_method_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    total_allocated = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    unallocated_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    allocations = PaymentAllocationSerializer(many=True, read_only=True)
    handover_number = serializers.CharField(source="handover.handover_number", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "payment_number",
            "customer",
            "customer_name",
            "customer_code",
            "customer_phone",
            "received_by",
            "received_by_name",
            "payment_date",
            "amount",
            "payment_method",
            "payment_method_display",
            "reference_number",
            "notes",
            "status",
            "status_display",
            "idempotency_key",
            "handover",
            "handover_number",
            "total_allocated",
            "unallocated_amount",
            "allocations",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class InvoiceAllocationInputSerializer(serializers.Serializer):
    invoice_id = serializers.UUIDField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))


class PaymentCreateInputSerializer(serializers.Serializer):
    customer_id = serializers.UUIDField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices)
    payment_date = serializers.DateField(required=False)
    reference_number = serializers.CharField(max_length=100, required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    idempotency_key = serializers.CharField(max_length=100, required=False, allow_blank=True)
    auto_allocate = serializers.BooleanField(required=False, default=False)
    allocations = InvoiceAllocationInputSerializer(many=True, required=False)


class PaymentAllocateInputSerializer(serializers.Serializer):
    allocations = InvoiceAllocationInputSerializer(many=True)


class PaymentReverseInputSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True)


class CashHandoverSerializer(serializers.ModelSerializer):
    salesman_name = serializers.CharField(source="salesman.get_full_name", read_only=True)
    salesman_email = serializers.CharField(source="salesman.email", read_only=True)
    received_by_name = serializers.CharField(source="received_by.get_full_name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    payments_count = serializers.IntegerField(source="cash_payments.count", read_only=True)

    class Meta:
        model = CashHandover
        fields = [
            "id",
            "handover_number",
            "salesman",
            "salesman_name",
            "salesman_email",
            "received_by",
            "received_by_name",
            "handover_date",
            "expected_cash",
            "actual_cash",
            "difference",
            "notes",
            "status",
            "status_display",
            "payments_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class CashHandoverCreateInputSerializer(serializers.Serializer):
    actual_cash = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.00"))
    handover_date = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)
    payment_ids = serializers.ListField(child=serializers.UUIDField(), required=False)


class CashHandoverConfirmInputSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)


class ExpenseSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    payment_method_display = serializers.CharField(source="get_payment_method_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    recorded_by_name = serializers.CharField(source="recorded_by.get_full_name", read_only=True)
    approved_by_name = serializers.CharField(source="approved_by.get_full_name", read_only=True)

    class Meta:
        model = Expense
        fields = [
            "id",
            "expense_number",
            "category",
            "category_display",
            "description",
            "amount",
            "payment_method",
            "payment_method_display",
            "expense_date",
            "recorded_by",
            "recorded_by_name",
            "approved_by",
            "approved_by_name",
            "status",
            "status_display",
            "receipt_reference",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ExpenseCreateInputSerializer(serializers.Serializer):
    category = serializers.ChoiceField(choices=ExpenseCategory.choices)
    description = serializers.CharField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices, default=PaymentMethod.CASH)
    expense_date = serializers.DateField(required=False)
    receipt_reference = serializers.CharField(max_length=100, required=False, allow_blank=True)


class ExpenseActionInputSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True)


# ===========================================================================
# Day 7: Daily Closing Serializers
# ===========================================================================
class DailyClosingStockItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_code = serializers.CharField(source="product.product_code", read_only=True)
    egg_type = serializers.CharField(source="product.egg_type", read_only=True)
    size = serializers.CharField(source="product.size", read_only=True)

    class Meta:
        model = DailyClosingStockItem
        fields = [
            "id",
            "product",
            "product_name",
            "product_code",
            "egg_type",
            "size",
            "opening_stock",
            "received_stock",
            "sold_stock",
            "returned_stock",
            "damaged_stock",
            "closing_stock",
            "actual_stock",
            "difference",
            "created_at",
        ]
        read_only_fields = fields


class DailyClosingSerializer(serializers.ModelSerializer):
    salesman_name = serializers.CharField(source="salesman.get_full_name", read_only=True)
    salesman_email = serializers.CharField(source="salesman.email", read_only=True)
    reviewed_by_name = serializers.CharField(source="reviewed_by.get_full_name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    stock_items = DailyClosingStockItemSerializer(many=True, read_only=True)

    class Meta:
        model = DailyClosing
        fields = [
            "id",
            "closing_number",
            "salesman",
            "salesman_name",
            "salesman_email",
            "closing_date",
            "total_sales",
            "credit_sales",
            "cash_collected",
            "card_collected",
            "bank_transfer_collected",
            "approved_cash_expenses",
            "expected_cash",
            "actual_cash_handed_over",
            "cash_difference",
            "stock_issued",
            "stock_sold",
            "stock_returned",
            "stock_damaged",
            "closing_notes",
            "review_notes",
            "status",
            "status_display",
            "submitted_at",
            "reviewed_by",
            "reviewed_by_name",
            "reviewed_at",
            "created_at",
            "updated_at",
            "stock_items",
        ]
        read_only_fields = fields


class DailyClosingCreateInputSerializer(serializers.Serializer):
    closing_date = serializers.DateField(required=False)
    salesman_id = serializers.UUIDField(required=False)
    actual_cash_handed_over = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        allow_null=True,
    )
    actual_stock_counts = serializers.DictField(
        child=serializers.IntegerField(),
        required=False,
    )
    closing_notes = serializers.CharField(required=False, allow_blank=True)
    auto_submit = serializers.BooleanField(default=False)


class DailyClosingReviewInputSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["APPROVE", "REJECT", "UNDER_REVIEW"])
    review_notes = serializers.CharField(required=False, allow_blank=True)


class DailyClosingReopenInputSerializer(serializers.Serializer):
    reason = serializers.CharField(required=True)


# ===========================================================================
# Phase 1: Purchase Order Serializers
# ===========================================================================
class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    """Line item representation for purchase orders."""

    product_name = serializers.CharField(source='product.name', read_only=True)
    product_code = serializers.CharField(source='product.product_code', read_only=True)
    packaging_unit_name = serializers.CharField(source='packaging_unit.name', read_only=True)
    packaging_unit_display = serializers.CharField(source='packaging_unit.get_name_display', read_only=True)
    eggs_per_unit = serializers.IntegerField(source='packaging_unit.eggs_per_unit', read_only=True)

    class Meta:
        model = PurchaseOrderItem
        fields = [
            'id',
            'product',
            'product_name',
            'product_code',
            'description',
            'quantity',
            'base_quantity',
            'packaging_unit',
            'packaging_unit_name',
            'packaging_unit_display',
            'eggs_per_unit',
            'unit_price',
            'discount',
            'vat_rate',
            'subtotal',
            'vat_amount',
            'total',
        ]
        read_only_fields = fields


class PurchaseOrderSerializer(serializers.ModelSerializer):
    """Full Purchase Order representation with supplier, warehouse, audit, and item details."""

    supplier_name = serializers.CharField(source='supplier.name', read_only=True)
    supplier_code = serializers.CharField(source='supplier.supplier_code', read_only=True)
    supplier_phone = serializers.CharField(source='supplier.phone', read_only=True)
    supplier_email = serializers.CharField(source='supplier.email', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    submitted_by_name = serializers.CharField(source='submitted_by.get_full_name', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.get_full_name', read_only=True)
    rejected_by_name = serializers.CharField(source='rejected_by.get_full_name', read_only=True)
    cancelled_by_name = serializers.CharField(source='cancelled_by.get_full_name', read_only=True)
    items = PurchaseOrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = [
            'id',
            'po_number',
            'supplier',
            'supplier_name',
            'supplier_code',
            'supplier_phone',
            'supplier_email',
            'warehouse',
            'warehouse_name',
            'purchase_date',
            'expected_delivery_date',
            'status',
            'status_display',
            'subtotal',
            'discount',
            'vat_rate',
            'vat_amount',
            'total_amount',
            'notes',
            'created_by',
            'created_by_name',
            'submitted_by',
            'submitted_by_name',
            'submitted_at',
            'approved_by',
            'approved_by_name',
            'approval_date',
            'rejected_by',
            'rejected_by_name',
            'rejected_at',
            'rejection_reason',
            'cancelled_by',
            'cancelled_by_name',
            'cancelled_at',
            'cancellation_reason',
            'items',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields


class PurchaseOrderItemInputSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    packaging_unit_id = serializers.UUIDField(required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True, default='')
    quantity = serializers.IntegerField(min_value=1)
    unit_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'))
    discount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=Decimal('0.00'))
    vat_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, allow_null=True)


class PurchaseOrderCreateInputSerializer(serializers.Serializer):
    supplier_id = serializers.UUIDField()
    warehouse_id = serializers.UUIDField()
    purchase_date = serializers.DateField(required=False)
    expected_delivery_date = serializers.DateField(required=False, allow_null=True)
    discount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, default=Decimal('0.00'))
    vat_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, default=Decimal('5.00'))
    notes = serializers.CharField(required=False, allow_blank=True, default='')
    items = PurchaseOrderItemInputSerializer(many=True)

    def validate_items(self, value):
        if not value or len(value) == 0:
            raise serializers.ValidationError("At least one purchase item is required.")
        return value


class PurchaseOrderUpdateInputSerializer(serializers.Serializer):
    supplier_id = serializers.UUIDField(required=False)
    warehouse_id = serializers.UUIDField(required=False)
    purchase_date = serializers.DateField(required=False)
    expected_delivery_date = serializers.DateField(required=False, allow_null=True)
    discount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    vat_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False)
    notes = serializers.CharField(required=False, allow_blank=True)
    items = PurchaseOrderItemInputSerializer(many=True, required=False)


class PurchaseOrderRejectInputSerializer(serializers.Serializer):
    rejection_reason = serializers.CharField(min_length=3, max_length=1000)


class PurchaseOrderCancelInputSerializer(serializers.Serializer):
    cancellation_reason = serializers.CharField(min_length=3, max_length=1000)


# ===========================================================================
# Basic ERP Finance: Bill and Bill Payment Serializers
# ===========================================================================
class BillPaymentSerializer(serializers.ModelSerializer):
    paid_by_name = serializers.SerializerMethodField()
    payment_method_display = serializers.CharField(source="get_payment_method_display", read_only=True)

    class Meta:
        model = BillPayment
        fields = [
            "id",
            "payment_number",
            "bill",
            "payment_date",
            "amount",
            "payment_method",
            "payment_method_display",
            "reference_number",
            "notes",
            "status",
            "paid_by",
            "paid_by_name",
            "created_at",
        ]
        read_only_fields = ["id", "payment_number", "created_at"]

    def get_paid_by_name(self, obj) -> str:
        if obj.paid_by:
            return obj.paid_by.get_full_name() or obj.paid_by.email
        return ""


class BillPaymentInputSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices, default=PaymentMethod.BANK_TRANSFER)
    payment_date = serializers.DateField(required=False)
    reference_number = serializers.CharField(required=False, allow_blank=True, max_length=100)
    notes = serializers.CharField(required=False, allow_blank=True)


class BillSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True, default="")
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    purchase_order_number = serializers.CharField(source="purchase_order.po_number", read_only=True, default="")
    goods_receipt_number = serializers.CharField(source="goods_receipt.grn_number", read_only=True, default="")
    created_by_name = serializers.SerializerMethodField()
    paid_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    outstanding_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    payments = BillPaymentSerializer(many=True, read_only=True)

    class Meta:
        model = Bill
        fields = [
            "id",
            "bill_number",
            "supplier",
            "supplier_name",
            "vendor_name",
            "vendor_trn",
            "category",
            "category_display",
            "bill_date",
            "due_date",
            "description",
            "purchase_order",
            "purchase_order_number",
            "goods_receipt",
            "goods_receipt_number",
            "amount_before_vat",
            "vat_rate",
            "vat_amount",
            "total_amount",
            "paid_amount",
            "outstanding_amount",
            "status",
            "status_display",
            "is_overdue",
            "attachment",
            "notes",
            "created_by",
            "created_by_name",
            "payments",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "bill_number",
            "vat_amount",
            "total_amount",
            "paid_amount",
            "outstanding_amount",
            "status",
            "is_overdue",
            "created_at",
            "updated_at",
        ]

    def get_destination_salesman_name(self, obj) -> str:
        if obj.destination_salesman:
            return obj.destination_salesman.get_full_name() or obj.destination_salesman.email
        return ""

    def get_created_by_name(self, obj) -> str:
        if obj.created_by:
            return obj.created_by.get_full_name() or obj.created_by.email
        return ""


class BillCreateInputSerializer(serializers.Serializer):
    vendor_name = serializers.CharField(required=False, allow_blank=True, max_length=255)
    supplier_id = serializers.UUIDField(required=False, allow_null=True)
    vendor_trn = serializers.CharField(required=False, allow_blank=True, max_length=50)
    category = serializers.ChoiceField(choices=BillCategory.choices, default=BillCategory.OTHER)
    bill_date = serializers.DateField(required=False)
    due_date = serializers.DateField(required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True)
    amount_before_vat = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.00"))
    vat_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, default=Decimal("5.00"))
    purchase_order_id = serializers.UUIDField(required=False, allow_null=True)
    goods_receipt_id = serializers.UUIDField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)

    def to_internal_value(self, data):
        # Convert empty strings for optional/nullable fields to None (common in FormData/multipart)
        if hasattr(data, "copy"):
            data = data.copy()
        elif isinstance(data, dict):
            data = dict(data)

        for field in ["supplier_id", "due_date", "purchase_order_id", "goods_receipt_id", "bill_date"]:
            if field in data and data[field] == "":
                data[field] = None
        return super().to_internal_value(data)


# ===========================================================================
# Dynamic Country of Origin, Origin Supplier & Origin Egg Stock Serializers
# ===========================================================================
class CountryOfOriginSerializer(serializers.ModelSerializer):
    """Serializer for dynamically managed Countries of Origin."""

    code = serializers.CharField(required=False, allow_blank=True, max_length=16)
    supplier_count = serializers.IntegerField(read_only=True, default=0)
    active_supplier_count = serializers.IntegerField(read_only=True, default=0)
    receipt_count = serializers.IntegerField(read_only=True, default=0)
    total_eggs_received = serializers.IntegerField(read_only=True, default=0)
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = CountryOfOrigin
        fields = [
            "id",
            "name",
            "code",
            "notes",
            "is_active",
            "supplier_count",
            "active_supplier_count",
            "receipt_count",
            "total_eggs_received",
            "created_by_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_destination_salesman_name(self, obj) -> str:
        if obj.destination_salesman:
            return obj.destination_salesman.get_full_name() or obj.destination_salesman.email
        return ""

    def get_created_by_name(self, obj) -> str:
        if obj.created_by:
            return obj.created_by.get_full_name() or obj.created_by.email
        return ""

    def validate_name(self, value):
        clean = _normalize_name(value)
        if not clean:
            raise serializers.ValidationError("Country name is required.")
        qs = CountryOfOrigin.objects.filter(name__iexact=clean)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        existing = qs.first()
        if existing:
            if not existing.is_active:
                raise serializers.ValidationError(
                    f"Country '{existing.name}' already exists (currently inactive). Please reactivate it instead."
                )
            raise serializers.ValidationError(f"Country '{existing.name}' already exists.")
        return clean

    def validate_code(self, value):
        clean = _normalize_name(value).upper()
        if not clean:
            return ""
        qs = CountryOfOrigin.objects.filter(code__iexact=clean)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        existing = qs.first()
        if existing:
            raise serializers.ValidationError(
                f"Country code '{existing.code}' is already assigned to '{existing.name}'."
            )
        return clean


class OriginSupplierSerializer(serializers.ModelSerializer):
    """Serializer for Origin Suppliers linked to a Country of Origin."""

    supplier_code = serializers.CharField(required=False, allow_blank=True, max_length=50)
    country_name = serializers.CharField(source="country.name", read_only=True)
    country_code = serializers.CharField(source="country.code", read_only=True)
    country_is_active = serializers.BooleanField(source="country.is_active", read_only=True)
    linked_supplier_name = serializers.CharField(source="linked_supplier.name", read_only=True, default="")
    receipt_count = serializers.IntegerField(read_only=True, default=0)
    total_eggs_received = serializers.IntegerField(read_only=True, default=0)
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = OriginSupplier
        fields = [
            "id",
            "country",
            "country_name",
            "country_code",
            "country_is_active",
            "linked_supplier",
            "linked_supplier_name",
            "supplier_code",
            "name",
            "contact_person",
            "phone",
            "email",
            "address",
            "notes",
            "is_active",
            "receipt_count",
            "total_eggs_received",
            "created_by_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_destination_salesman_name(self, obj) -> str:
        if obj.destination_salesman:
            return obj.destination_salesman.get_full_name() or obj.destination_salesman.email
        return ""

    def get_created_by_name(self, obj) -> str:
        if obj.created_by:
            return obj.created_by.get_full_name() or obj.created_by.email
        return ""

    def to_internal_value(self, data):
        if isinstance(data, dict) and "country_id" in data and "country" not in data:
            data = dict(data)
            data["country"] = data.get("country_id")
        return super().to_internal_value(data)

    def validate_name(self, value):
        clean = _normalize_name(value)
        if not clean:
            raise serializers.ValidationError("Supplier name is required.")
        qs = OriginSupplier.objects.filter(name__iexact=clean)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        existing = qs.first()
        if existing:
            if not existing.is_active:
                raise serializers.ValidationError(
                    f"Supplier '{existing.name}' already exists under {existing.country.name} "
                    f"(currently inactive). Please reactivate it instead."
                )
            raise serializers.ValidationError(
                f"Supplier '{existing.name}' already exists under {existing.country.name}."
            )
        return clean

    def validate_supplier_code(self, value):
        clean = _normalize_name(value).upper()
        if not clean:
            return ""
        qs = OriginSupplier.objects.filter(supplier_code__iexact=clean)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(f"Supplier code '{clean}' already exists.")
        return clean

    def validate_country(self, value):
        # Allow keeping existing country when editing an already-linked supplier,
        # but require an active country when creating or reassigning.
        if (not self.instance or self.instance.country_id != value.id) and not value.is_active:
            raise serializers.ValidationError(
                f"Country '{value.name}' is inactive. Activate the country before linking new suppliers."
            )
        return value


class OriginEggGradeSerializer(serializers.ModelSerializer):
    """Serializer for dynamically configurable Egg Sizes / Grades."""

    code = serializers.CharField(required=False, allow_blank=True, max_length=30)
    receipt_count = serializers.IntegerField(read_only=True, default=0)
    total_eggs_received = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = OriginEggGrade
        fields = [
            "id",
            "name",
            "code",
            "description",
            "sort_order",
            "is_active",
            "receipt_count",
            "total_eggs_received",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value):
        clean = _normalize_name(value)
        if not clean:
            raise serializers.ValidationError("Egg size / grade name is required.")
        qs = OriginEggGrade.objects.filter(name__iexact=clean)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        existing = qs.first()
        if existing:
            if not existing.is_active:
                raise serializers.ValidationError(
                    f"Egg size / grade '{existing.name}' already exists (currently inactive)."
                )
            raise serializers.ValidationError(f"Egg size / grade '{existing.name}' already exists.")
        return clean

    def validate_code(self, value):
        clean = _normalize_name(value).upper()
        if not clean:
            return ""
        qs = OriginEggGrade.objects.filter(code__iexact=clean)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        existing = qs.first()
        if existing:
            raise serializers.ValidationError(
                f"Egg size / grade code '{existing.code}' already exists."
            )
        return clean


class OriginBrandProductSerializer(serializers.ModelSerializer):
    """Serializer for configurable Egg Brands / Products available for Origin Shipments."""

    code = serializers.CharField(required=False, allow_blank=True, max_length=50)
    catalog_product_name = serializers.CharField(source="catalog_product.name", read_only=True, default="")
    receipt_count = serializers.IntegerField(read_only=True, default=0)
    total_eggs_received = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = OriginBrandProduct
        fields = [
            "id",
            "name",
            "code",
            "brand",
            "catalog_product",
            "catalog_product_name",
            "description",
            "is_active",
            "receipt_count",
            "total_eggs_received",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value):
        clean = _normalize_name(value)
        if not clean:
            raise serializers.ValidationError("Egg brand / product name is required.")
        qs = OriginBrandProduct.objects.filter(name__iexact=clean)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        existing = qs.first()
        if existing:
            if not existing.is_active:
                raise serializers.ValidationError(
                    f"Egg brand / product '{existing.name}' already exists (currently inactive)."
                )
            raise serializers.ValidationError(
                f"Egg brand / product '{existing.name}' already exists."
            )
        return clean

    def validate_code(self, value):
        clean = _normalize_name(value).upper()
        if not clean:
            return ""
        qs = OriginBrandProduct.objects.filter(code__iexact=clean)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        existing = qs.first()
        if existing:
            raise serializers.ValidationError(
                f"Brand / product code '{existing.code}' already exists."
            )
        return clean


class OriginPackagingUnitSerializer(serializers.ModelSerializer):
    """Serializer for configurable Origin Packaging Units (PIECE, BOX, TRAY, CARTON, etc.)."""

    receipt_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = OriginPackagingUnit
        fields = [
            "id",
            "name",
            "eggs_per_unit",
            "description",
            "sort_order",
            "is_active",
            "receipt_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value):
        clean = _normalize_name(value).upper()
        if not clean:
            raise serializers.ValidationError("Packaging unit name is required.")
        qs = OriginPackagingUnit.objects.filter(name__iexact=clean)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        existing = qs.first()
        if existing:
            if not existing.is_active:
                raise serializers.ValidationError(
                    f"Packaging unit '{existing.name}' already exists (currently inactive)."
                )
            raise serializers.ValidationError(f"Packaging unit '{existing.name}' already exists.")
        return clean

    def validate_eggs_per_unit(self, value):
        if value is None or int(value) <= 0:
            raise serializers.ValidationError("Eggs per unit must be greater than zero.")
        return int(value)


class OriginStockAdjustmentSerializer(serializers.ModelSerializer):
    """Read serializer for auditable shipment edit, correction & reversal entries."""

    receipt_number = serializers.CharField(source="receipt.receipt_number", read_only=True)
    adjustment_type_display = serializers.CharField(
        source="get_adjustment_type_display", read_only=True
    )
    adjusted_by_name = serializers.SerializerMethodField()

    class Meta:
        model = OriginStockAdjustment
        fields = [
            "id",
            "receipt",
            "receipt_number",
            "adjustment_type",
            "adjustment_type_display",
            "previous_quantity",
            "new_quantity",
            "delta_quantity",
            "previous_display",
            "new_display",
            "reason",
            "changes_summary",
            "adjusted_by",
            "adjusted_by_name",
            "created_at",
        ]
        read_only_fields = fields

    def get_adjusted_by_name(self, obj) -> str:
        if obj.adjusted_by:
            return obj.adjusted_by.get_full_name() or obj.adjusted_by.email
        return ""


class OriginStockReceiptSerializer(serializers.ModelSerializer):
    """Read serializer for Origin Stock Shipments (preserving received, adjusted & current balances)."""

    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True, default="")
    warehouse_is_active = serializers.BooleanField(
        source="warehouse.is_active", read_only=True, default=True
    )
    country_name = serializers.CharField(source="country.name", read_only=True)
    country_code = serializers.CharField(source="country.code", read_only=True)
    country_is_active = serializers.BooleanField(source="country.is_active", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    supplier_code = serializers.CharField(source="supplier.supplier_code", read_only=True)
    supplier_is_active = serializers.BooleanField(source="supplier.is_active", read_only=True)
    brand_product_name = serializers.CharField(
        source="brand_product.name", read_only=True, default=""
    )
    brand_product_code = serializers.CharField(
        source="brand_product.code", read_only=True, default=""
    )
    brand_product_brand = serializers.CharField(
        source="brand_product.brand", read_only=True, default=""
    )
    brand_product_is_active = serializers.BooleanField(
        source="brand_product.is_active", read_only=True, default=True
    )
    egg_grade_name = serializers.CharField(source="egg_grade.name", read_only=True, default="Raw Bulk")
    egg_grade_code = serializers.CharField(source="egg_grade.code", read_only=True, default="")
    egg_grade_is_active = serializers.BooleanField(source="egg_grade.is_active", read_only=True, default=True)
    packaging_unit_name = serializers.CharField(
        source="packaging_unit.name", read_only=True, default=""
    )
    current_eggs = serializers.IntegerField(read_only=True)
    consumed_eggs = serializers.IntegerField(read_only=True)
    remaining_eggs = serializers.IntegerField(read_only=True)
    created_by_name = serializers.SerializerMethodField()
    reversed_by_name = serializers.SerializerMethodField()
    adjustments = OriginStockAdjustmentSerializer(many=True, read_only=True)

    class Meta:
        model = OriginStockReceipt
        fields = [
            "id",
            "receipt_number",
            "warehouse",
            "warehouse_name",
            "warehouse_is_active",
            "country",
            "country_name",
            "country_code",
            "country_is_active",
            "supplier",
            "supplier_name",
            "supplier_code",
            "supplier_is_active",
            "brand_product",
            "brand_product_name",
            "brand_product_code",
            "brand_product_brand",
            "brand_product_is_active",
            "egg_grade",
            "egg_grade_name",
            "egg_grade_code",
            "egg_grade_is_active",
            "packaging_unit",
            "packaging_unit_name",
            "quantity",
            "unit_label",
            "eggs_per_unit",
            "base_quantity",
            "adjusted_eggs",
            "current_eggs",
            "consumed_eggs",
            "remaining_eggs",
            "current_unit_quantity",
            "current_unit_label",
            "current_eggs_per_unit",
            "receipt_date",
            "expiry_date",
            "batch_reference",
            "po_invoice_reference",
            "notes",
            "is_reversed",
            "reversed_by",
            "reversed_by_name",
            "reversed_at",
            "created_by",
            "created_by_name",
            "created_at",
            "updated_at",
            "adjustments",
        ]
        read_only_fields = fields

    def get_destination_salesman_name(self, obj) -> str:
        if obj.destination_salesman:
            return obj.destination_salesman.get_full_name() or obj.destination_salesman.email
        return ""

    def get_created_by_name(self, obj) -> str:
        if obj.created_by:
            return obj.created_by.get_full_name() or obj.created_by.email
        return ""

    def get_reversed_by_name(self, obj) -> str:
        if obj.reversed_by:
            return obj.reversed_by.get_full_name() or obj.reversed_by.email
        return ""


class OriginStockReceiptCreateSerializer(serializers.Serializer):
    """Input serializer for recording a new Origin Stock Shipment."""

    warehouse_id = serializers.UUIDField()
    country_id = serializers.UUIDField()
    supplier_id = serializers.UUIDField()
    brand_product_id = serializers.UUIDField(required=False, allow_null=True)
    product_id = serializers.UUIDField(required=False, allow_null=True)
    egg_grade_id = serializers.UUIDField(required=False, allow_null=True)
    packaging_unit_id = serializers.UUIDField(required=False, allow_null=True)
    quantity = serializers.IntegerField(min_value=1)
    unit_label = serializers.CharField(required=False, default="CARTON", max_length=30)
    eggs_per_unit = serializers.IntegerField(required=False, default=1, min_value=1)
    receipt_date = serializers.DateField(required=False)
    expiry_date = serializers.DateField(required=False, allow_null=True)
    batch_reference = serializers.CharField(max_length=120)
    po_invoice_reference = serializers.CharField(required=False, allow_blank=True, default="", max_length=120)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    idempotency_key = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=100)

    def to_internal_value(self, data):
        if isinstance(data, dict):
            data = dict(data)
            if "warehouse" in data and "warehouse_id" not in data:
                data["warehouse_id"] = data["warehouse"]
            if "country" in data and "country_id" not in data:
                data["country_id"] = data["country"]
            if "supplier" in data and "supplier_id" not in data:
                data["supplier_id"] = data["supplier"]
            if "brand_product" in data and "brand_product_id" not in data:
                data["brand_product_id"] = data["brand_product"]
            if "egg_grade" in data and "egg_grade_id" not in data:
                data["egg_grade_id"] = data["egg_grade"]
            if "egg_size_id" in data and "egg_grade_id" not in data:
                data["egg_grade_id"] = data["egg_size_id"]
            if "packaging_unit" in data and "packaging_unit_id" not in data:
                data["packaging_unit_id"] = data["packaging_unit"]
            if "carton_quantity" in data and "quantity" not in data:
                data["quantity"] = data["carton_quantity"]
            if "eggs_per_carton" in data and "eggs_per_unit" not in data:
                data["eggs_per_unit"] = data["eggs_per_carton"]
                data.setdefault("unit_label", "CARTON")
            if "received_date" in data and "receipt_date" not in data:
                data["receipt_date"] = data["received_date"]
            if "date" in data and "receipt_date" not in data:
                data["receipt_date"] = data["date"]
            if "batch_number" in data and "batch_reference" not in data:
                data["batch_reference"] = data["batch_number"]
            if "reference_number" in data and "po_invoice_reference" not in data:
                data["po_invoice_reference"] = data["reference_number"]
            for nullable_field in ("expiry_date", "brand_product_id", "product_id", "egg_grade_id", "packaging_unit_id", "idempotency_key"):
                if nullable_field in data and data[nullable_field] == "":
                    data[nullable_field] = None
        return super().to_internal_value(data)

    def validate_batch_reference(self, value):
        clean = _normalize_name(value)
        if not clean:
            raise serializers.ValidationError("Batch number is required.")
        return clean


class OriginStockReceiptEditSerializer(serializers.Serializer):
    """Input serializer for OWNER/MANAGER auditable shipment editing."""

    warehouse_id = serializers.UUIDField(required=False)
    country_id = serializers.UUIDField(required=False)
    supplier_id = serializers.UUIDField(required=False)
    brand_product_id = serializers.UUIDField(required=False)
    product_id = serializers.UUIDField(required=False)
    egg_grade_id = serializers.UUIDField(required=False)
    packaging_unit_id = serializers.UUIDField(required=False)
    quantity = serializers.IntegerField(required=False, min_value=1)
    receipt_date = serializers.DateField(required=False)
    expiry_date = serializers.DateField(required=False, allow_null=True)
    batch_reference = serializers.CharField(required=False, max_length=120)
    po_invoice_reference = serializers.CharField(required=False, allow_blank=True, max_length=120)
    notes = serializers.CharField(required=False, allow_blank=True)
    reason = serializers.CharField(required=True, allow_blank=False)

    def to_internal_value(self, data):
        if isinstance(data, dict):
            data = dict(data)
            if "warehouse" in data and "warehouse_id" not in data:
                data["warehouse_id"] = data["warehouse"]
            if "country" in data and "country_id" not in data:
                data["country_id"] = data["country"]
            if "supplier" in data and "supplier_id" not in data:
                data["supplier_id"] = data["supplier"]
            if "brand_product" in data and "brand_product_id" not in data:
                data["brand_product_id"] = data["brand_product"]
            if "egg_grade" in data and "egg_grade_id" not in data:
                data["egg_grade_id"] = data["egg_grade"]
            if "packaging_unit" in data and "packaging_unit_id" not in data:
                data["packaging_unit_id"] = data["packaging_unit"]
            if "received_date" in data and "receipt_date" not in data:
                data["receipt_date"] = data["received_date"]
            if "batch_number" in data and "batch_reference" not in data:
                data["batch_reference"] = data["batch_number"]
            if "reference_number" in data and "po_invoice_reference" not in data:
                data["po_invoice_reference"] = data["reference_number"]
            if "expiry_date" in data and data["expiry_date"] == "":
                data["expiry_date"] = None
        return super().to_internal_value(data)

    def validate_reason(self, value):
        clean = (value or "").strip()
        if not clean:
            raise serializers.ValidationError("A reason is required for editing a shipment.")
        return clean

    def validate_batch_reference(self, value):
        clean = _normalize_name(value)
        if not clean:
            raise serializers.ValidationError("Batch number cannot be blank.")
        return clean


class OriginStockReceiptReverseSerializer(serializers.Serializer):
    """Input serializer for OWNER/MANAGER shipment reversal."""

    reason = serializers.CharField(required=True, allow_blank=False)

    def validate_reason(self, value):
        clean = (value or "").strip()
        if not clean:
            raise serializers.ValidationError("A reason is required to reverse a shipment.")
        return clean


class ProductionConsumptionSerializer(serializers.ModelSerializer):
    """Source raw-egg batch consumption slice for a ProductionBatch."""

    source_receipt_number = serializers.CharField(source="source_receipt.receipt_number", read_only=True)
    country_name = serializers.CharField(source="country_of_origin.name", read_only=True)
    supplier_name = serializers.CharField(source="origin_supplier.name", read_only=True)
    supplier_code = serializers.CharField(source="origin_supplier.supplier_code", read_only=True)

    class Meta:
        model = ProductionConsumption
        fields = [
            "id",
            "source_receipt",
            "source_receipt_number",
            "country_of_origin",
            "country_name",
            "origin_supplier",
            "supplier_name",
            "supplier_code",
            "raw_batch_reference",
            "eggs_consumed",
            "is_reversed",
            "reversed_at",
            "created_at",
        ]
        read_only_fields = fields


class ProductionBatchSerializer(serializers.ModelSerializer):
    """Finished-product production batch with raw source consumptions and output StockBatches."""

    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_code = serializers.CharField(source="product.product_code", read_only=True)
    packaging_unit_name = serializers.CharField(
        source="packaging_unit.get_name_display", read_only=True, default=""
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    destination_type_display = serializers.CharField(source="get_destination_type_display", read_only=True)
    destination_salesman_name = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()
    reversed_by_name = serializers.SerializerMethodField()
    consumptions = ProductionConsumptionSerializer(many=True, read_only=True)
    finished_batches = StockBatchSerializer(source="finished_stock_batches", many=True, read_only=True)

    class Meta:
        model = ProductionBatch
        fields = [
            "id",
            "production_number",
            "warehouse",
            "warehouse_name",
            "product",
            "product_name",
            "product_code",
            "packaging_unit",
            "packaging_unit_name",
            "quantity_produced",
            "eggs_per_pack",
            "total_eggs_required",
            "production_date",
            "expiry_date",
            "status",
            "status_display",
            "destination_type",
            "destination_type_display",
            "destination_salesman",
            "destination_salesman_name",
            "notes",
            "idempotency_key",
            "created_by",
            "created_by_name",
            "reversed_by",
            "reversed_by_name",
            "reversed_at",
            "reversal_reason",
            "consumptions",
            "finished_batches",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_destination_salesman_name(self, obj) -> str:
        if obj.destination_salesman:
            return obj.destination_salesman.get_full_name() or obj.destination_salesman.email
        return ""

    def get_created_by_name(self, obj) -> str:
        if obj.created_by:
            return obj.created_by.get_full_name() or obj.created_by.email
        return ""

    def get_reversed_by_name(self, obj) -> str:
        if obj.reversed_by:
            return obj.reversed_by.get_full_name() or obj.reversed_by.email
        return ""


class ProductionAllocationInputSerializer(serializers.Serializer):
    source_receipt_id = serializers.UUIDField()
    eggs_consumed = serializers.IntegerField(min_value=1)


class ProductionCreateInputSerializer(serializers.Serializer):
    warehouse_id = serializers.UUIDField()
    product_id = serializers.UUIDField()
    packaging_unit_id = serializers.UUIDField(required=False, allow_null=True)
    eggs_per_pack = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    quantity_produced = serializers.IntegerField(min_value=1)
    destination_type = serializers.ChoiceField(
        choices=["WAREHOUSE", "SALESMAN"],
        required=False,
        default="WAREHOUSE",
    )
    destination_salesman_id = serializers.IntegerField(required=False, allow_null=True)
    production_date = serializers.DateField(required=False)
    expiry_date = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    idempotency_key = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=100)
    allocations = ProductionAllocationInputSerializer(many=True)

    def to_internal_value(self, data):
        if isinstance(data, dict):
            data = dict(data)
            for nullable in ("packaging_unit_id", "eggs_per_pack", "destination_salesman_id", "expiry_date", "idempotency_key"):
                if nullable in data and data[nullable] == "":
                    data[nullable] = None
        return super().to_internal_value(data)


class ProductionReverseInputSerializer(serializers.Serializer):
    reason = serializers.CharField(required=True, allow_blank=False)

    def validate_reason(self, value):
        clean = (value or "").strip()
        if not clean:
            raise serializers.ValidationError("A reason is required to reverse production.")
        return clean


class StockMovementReverseInputSerializer(serializers.Serializer):
    reason = serializers.CharField(required=True, allow_blank=False)

    def validate_reason(self, value):
        clean = (value or "").strip()
        if not clean:
            raise serializers.ValidationError("A reason is required to reverse a stock movement.")
        return clean


class VanReturnAuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.get_full_name", read_only=True)
    actor_role = serializers.CharField(source="actor.role", read_only=True)

    class Meta:
        model = VanReturnAuditLog
        fields = ["id", "action", "actor", "actor_name", "actor_role", "notes", "metadata", "created_at"]


class VanReturnItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_code = serializers.CharField(source="product.product_code", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)
    origin_country_name = serializers.CharField(source="batch.country_of_origin.name", read_only=True)
    origin_supplier_name = serializers.CharField(source="batch.origin_supplier.name", read_only=True)
    packaging_unit_name = serializers.CharField(source="packaging_unit.get_name_display", read_only=True)
    eggs_per_unit = serializers.SerializerMethodField()
    good_diff_qty = serializers.IntegerField(read_only=True)
    damaged_diff_qty = serializers.IntegerField(read_only=True)

    class Meta:
        model = VanReturnItem
        fields = [
            "id",
            "product",
            "product_name",
            "product_code",
            "batch",
            "batch_number",
            "origin_country_name",
            "origin_supplier_name",
            "packaging_unit",
            "packaging_unit_name",
            "eggs_per_unit",
            "reported_good_qty",
            "reported_damaged_qty",
            "reported_good_base_qty",
            "reported_damaged_base_qty",
            "verified_good_qty",
            "verified_damaged_qty",
            "verified_good_base_qty",
            "verified_damaged_base_qty",
            "good_diff_qty",
            "damaged_diff_qty",
            "item_discrepancy_reason",
            "good_movement",
            "damaged_movement",
            "damage_record",
        ]

    def get_eggs_per_unit(self, obj):
        return obj.packaging_unit.eggs_per_unit if obj.packaging_unit else 1


class VanReturnSerializer(serializers.ModelSerializer):
    salesman_name = serializers.CharField(source="salesman.get_full_name", read_only=True)
    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    submitted_by_name = serializers.CharField(source="submitted_by.get_full_name", read_only=True)
    verified_by_name = serializers.CharField(source="verified_by.get_full_name", read_only=True)
    approved_by_name = serializers.CharField(source="approved_by.get_full_name", read_only=True)
    rejected_by_name = serializers.CharField(source="rejected_by.get_full_name", read_only=True)
    reversed_by_name = serializers.CharField(source="reversed_by.get_full_name", read_only=True)
    items = VanReturnItemSerializer(many=True, read_only=True)
    audit_logs = VanReturnAuditLogSerializer(many=True, read_only=True)
    has_discrepancy = serializers.SerializerMethodField()

    class Meta:
        model = VanReturn
        fields = [
            "id",
            "return_number",
            "salesman",
            "salesman_name",
            "warehouse",
            "warehouse_name",
            "status",
            "status_display",
            "is_direct_owner_entry",
            "notes",
            "discrepancy_reason",
            "rejection_reason",
            "reversal_reason",
            "submitted_by",
            "submitted_by_name",
            "verified_by",
            "verified_by_name",
            "approved_by",
            "approved_by_name",
            "rejected_by",
            "rejected_by_name",
            "reversed_by",
            "reversed_by_name",
            "created_at",
            "verified_at",
            "approved_at",
            "rejected_at",
            "reversed_at",
            "has_discrepancy",
            "items",
            "audit_logs",
        ]

    def get_has_discrepancy(self, obj):
        return any(it.good_diff_qty != 0 or it.damaged_diff_qty != 0 for it in obj.items.all())


class VanReturnItemInputSerializer(serializers.Serializer):
    product_id = serializers.UUIDField(required=True)
    batch_id = serializers.UUIDField(required=False, allow_null=True)
    packaging_unit_id = serializers.UUIDField(required=False, allow_null=True)
    reported_good_qty = serializers.IntegerField(min_value=0, default=0)
    reported_damaged_qty = serializers.IntegerField(min_value=0, default=0)

    def to_internal_value(self, data):
        if isinstance(data, dict):
            data = dict(data)
            for k in ("batch_id", "packaging_unit_id"):
                if k in data and data[k] == "":
                    data[k] = None
        return super().to_internal_value(data)


class VanReturnCreateInputSerializer(serializers.Serializer):
    salesman_id = serializers.IntegerField(required=False, allow_null=True)
    warehouse_id = serializers.UUIDField(required=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    idempotency_key = serializers.CharField(required=False, allow_blank=True, allow_null=True, default=None)
    auto_approve = serializers.BooleanField(required=False, default=False)
    items = VanReturnItemInputSerializer(many=True)

    def to_internal_value(self, data):
        if isinstance(data, dict):
            data = dict(data)
            for k in ("salesman_id", "idempotency_key"):
                if k in data and data[k] == "":
                    data[k] = None
        return super().to_internal_value(data)


class VanReturnVerifyItemInputSerializer(serializers.Serializer):
    item_id = serializers.UUIDField(required=True)
    verified_good_qty = serializers.IntegerField(min_value=0, required=True)
    verified_damaged_qty = serializers.IntegerField(min_value=0, required=True)
    discrepancy_reason = serializers.CharField(required=False, allow_blank=True, default="")


class VanReturnVerifyInputSerializer(serializers.Serializer):
    discrepancy_reason = serializers.CharField(required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    items = VanReturnVerifyItemInputSerializer(many=True)


class CustomerReturnAuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.get_full_name", read_only=True)
    actor_role = serializers.CharField(source="actor.role", read_only=True)

    class Meta:
        model = CustomerReturnAuditLog
        fields = ["id", "action", "actor", "actor_name", "actor_role", "notes", "metadata", "created_at"]


class CustomerReturnItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_code = serializers.CharField(source="product.product_code", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)
    packaging_unit_name = serializers.CharField(source="packaging_unit.get_name_display", read_only=True)

    class Meta:
        model = CustomerReturnItem
        fields = [
            "id",
            "invoice_item",
            "product",
            "product_name",
            "product_code",
            "batch",
            "batch_number",
            "packaging_unit",
            "packaging_unit_name",
            "good_quantity",
            "damaged_quantity",
            "good_base_quantity",
            "damaged_base_quantity",
            "unit_price",
            "tax_rate",
            "line_credit_subtotal",
            "line_credit_tax",
            "line_credit_total",
            "good_movement",
            "damaged_movement",
            "damage_record",
        ]


class CustomerCreditAllocationSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    allocated_by_name = serializers.CharField(source="allocated_by.get_full_name", read_only=True)

    class Meta:
        model = CustomerCreditAllocation
        fields = ["id", "invoice", "invoice_number", "amount", "notes", "allocated_by", "allocated_by_name", "created_at"]


class CustomerCreditRefundSerializer(serializers.ModelSerializer):
    payment_method_display = serializers.CharField(source="get_payment_method_display", read_only=True)
    refunded_by_name = serializers.CharField(source="refunded_by.get_full_name", read_only=True)

    class Meta:
        model = CustomerCreditRefund
        fields = [
            "id",
            "refund_number",
            "amount",
            "payment_method",
            "payment_method_display",
            "refund_date",
            "reference_number",
            "notes",
            "refunded_by",
            "refunded_by_name",
            "created_at",
        ]


class CustomerReturnSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True)
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    created_by_name = serializers.CharField(source="created_by.get_full_name", read_only=True)
    verified_by_name = serializers.CharField(source="verified_by.get_full_name", read_only=True)
    approved_by_name = serializers.CharField(source="approved_by.get_full_name", read_only=True)
    rejected_by_name = serializers.CharField(source="rejected_by.get_full_name", read_only=True)
    reversed_by_name = serializers.CharField(source="reversed_by.get_full_name", read_only=True)
    remaining_unapplied_credit = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    items = CustomerReturnItemSerializer(many=True, read_only=True)
    audit_logs = CustomerReturnAuditLogSerializer(many=True, read_only=True)
    credit_allocations = CustomerCreditAllocationSerializer(many=True, read_only=True)
    credit_refunds = CustomerCreditRefundSerializer(many=True, read_only=True)

    class Meta:
        model = CustomerReturn
        fields = [
            "id",
            "return_number",
            "credit_note_number",
            "customer",
            "customer_name",
            "customer_code",
            "invoice",
            "invoice_number",
            "warehouse",
            "warehouse_name",
            "status",
            "status_display",
            "reason",
            "notes",
            "rejection_reason",
            "reversal_reason",
            "credit_subtotal",
            "credit_tax_amount",
            "credit_total_amount",
            "applied_to_invoice_amount",
            "excess_credit_amount",
            "remaining_unapplied_credit",
            "created_by",
            "created_by_name",
            "verified_by",
            "verified_by_name",
            "approved_by",
            "approved_by_name",
            "rejected_by",
            "rejected_by_name",
            "reversed_by",
            "reversed_by_name",
            "created_at",
            "verified_at",
            "approved_at",
            "rejected_at",
            "reversed_at",
            "items",
            "audit_logs",
            "credit_allocations",
            "credit_refunds",
        ]


class CustomerReturnItemInputSerializer(serializers.Serializer):
    invoice_item_id = serializers.UUIDField(required=True)
    good_quantity = serializers.IntegerField(min_value=0, default=0)
    damaged_quantity = serializers.IntegerField(min_value=0, default=0)


class CustomerReturnCreateInputSerializer(serializers.Serializer):
    customer_id = serializers.UUIDField(required=True)
    invoice_id = serializers.UUIDField(required=True)
    warehouse_id = serializers.UUIDField(required=True)
    reason = serializers.CharField(required=True, allow_blank=False)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    idempotency_key = serializers.CharField(required=False, allow_blank=True, allow_null=True, default=None)
    items = CustomerReturnItemInputSerializer(many=True)

    def to_internal_value(self, data):
        if isinstance(data, dict):
            data = dict(data)
            if "idempotency_key" in data and data["idempotency_key"] == "":
                data["idempotency_key"] = None
        return super().to_internal_value(data)






