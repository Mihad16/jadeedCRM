"""
Database models for Jadeed Al Jazeera CRM — Day 1, Day 2 & Day 3.

Defines:
  - Custom User model with RBAC (Day 2)
  - Customer & Supplier models (Day 3)
  - Product, PackagingUnit & ProductPrice models (Day 3)
"""

import uuid
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


# ===========================================================================
# Day 2: User & Role Models
# ===========================================================================
class UserRole(models.TextChoices):
    OWNER = "OWNER", _("Owner")
    MANAGER = "MANAGER", _("Manager")
    SALESMAN = "SALESMAN", _("Salesman")
    WAREHOUSE = "WAREHOUSE", _("Warehouse")
    ACCOUNTANT = "ACCOUNTANT", _("Accountant")


class UserManager(BaseUserManager):
    """
    Custom user manager where email is the unique identifier for auth
    instead of usernames.
    """

    def normalize_email(self, email):
        """
        Normalize the email address by lowercasing the entire email (local-part and domain)
        and stripping whitespace.
        """
        email = email or ""
        return email.strip().lower()

    def get_by_natural_key(self, username):
        if not username:
            raise self.model.DoesNotExist
        normalized = username.strip().lower()
        return self.get(email__iexact=normalized)

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError(_("An email address is required."))
        email = self.normalize_email(email)
        extra_fields.setdefault("is_active", True)
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", UserRole.OWNER)

        if extra_fields.get("is_staff") is not True:
            raise ValueError(_("Superuser must have is_staff=True."))
        if extra_fields.get("is_superuser") is not True:
            raise ValueError(_("Superuser must have is_superuser=True."))

        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """
    Custom CRM user model.

    Five operational roles:
      - OWNER: Full access to everything, financial reports, user management
      - MANAGER: Day-to-day operations, salesman/warehouse management, view reports
      - SALESMAN: Sales orders, van/stock on hand, direct sales, deliveries
      - WAREHOUSE: Stock intake, movements, warehouse inventory counts
      - ACCOUNTANT: Invoices, payments, expenses, customer ledger, financial audits
    """

    Role = UserRole

    email = models.EmailField(_("email address"), unique=True)
    first_name = models.CharField(_("first name"), max_length=150, blank=True)
    last_name = models.CharField(_("last name"), max_length=150, blank=True)
    role = models.CharField(
        _("role"),
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.SALESMAN,
        help_text=_("Operational CRM role designating access permissions."),
    )
    phone_number = models.CharField(_("phone number"), max_length=30, blank=True)
    is_staff = models.BooleanField(
        _("staff status"),
        default=False,
        help_text=_("Designates whether the user can log into the Django admin site."),
    )
    is_active = models.BooleanField(
        _("active"),
        default=True,
        help_text=_("Designates whether this user should be treated as active."),
    )
    date_joined = models.DateTimeField(_("date joined"), default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")
        ordering = ["-date_joined"]

    def clean(self):
        super().clean()
        if self.email:
            self.email = self.email.strip().lower()
            qs = User.objects.filter(email__iexact=self.email)
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                raise ValidationError({"email": _("A user with this email address already exists.")})

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.email} ({self.get_role_display()})"

    @property
    def full_name(self):
        name = f"{self.first_name} {self.last_name}".strip()
        return name if name else self.email

    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.first_name or self.email.split("@")[0]

    @property
    def is_owner(self):
        return self.role == UserRole.OWNER

    @property
    def is_manager(self):
        return self.role == UserRole.MANAGER

    @property
    def is_salesman(self):
        return self.role == UserRole.SALESMAN

    @property
    def is_warehouse(self):
        return self.role == UserRole.WAREHOUSE

    @property
    def is_accountant(self):
        return self.role == UserRole.ACCOUNTANT


# ===========================================================================
# Day 3: Customer & Supplier Management
# ===========================================================================
class CustomerType(models.TextChoices):
    SHOP = "SHOP", _("Shop / Grocery")
    SUPERMARKET = "SUPERMARKET", _("Supermarket")
    RESTAURANT = "RESTAURANT", _("Restaurant / Cafeteria")
    WHOLESALER = "WHOLESALER", _("Wholesaler")
    OTHER = "OTHER", _("Other")


class Customer(models.Model):
    """
    Customer entity representing grocery shops, supermarkets, restaurants,
    and wholesale clients buying eggs.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer_code = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    name = models.CharField(max_length=255, db_index=True)
    contact_person = models.CharField(max_length=255, blank=True, default="")
    phone = models.CharField(max_length=50)
    email = models.EmailField(blank=True, default="")
    trn = models.CharField(
        max_length=50,
        blank=True,
        default="",
        help_text=_("Customer Tax Registration Number (TRN) for UAE VAT"),
    )
    address = models.TextField(blank=True, default="")
    area = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text=_("Neighborhood, commercial zone, or delivery route (e.g. Deira, Al Barsha, Sharjah Industrial)"),
    )
    customer_type = models.CharField(
        max_length=30,
        choices=CustomerType.choices,
        default=CustomerType.SHOP,
    )
    credit_limit = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Maximum allowed credit balance in AED"),
    )
    payment_terms = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text=_("Agreed payment terms (e.g. Cash on Delivery, Net 15, Net 30)"),
    )
    notes = models.TextField(
        blank=True,
        default="",
        help_text=_("Internal notes about this customer"),
    )
    assigned_salesman = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_customers",
        help_text=_("Salesman responsible for this account"),
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("Customer")
        verbose_name_plural = _("Customers")

    def __str__(self):
        return f"{self.customer_code} - {self.name}"

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs and not self.customer_code:
            from .reference_service import generate_reference_number
            self.customer_code = generate_reference_number("CUS", Customer, "customer_code")
        super().save(*args, **kwargs)

    @property
    def has_business_history(self):
        """
        Returns True if the customer has completed transactions, orders or invoices.
        When business history exists, deletion is safely converted to deactivation.
        """
        # When Day 4/5 Sales and Invoices exist, this inspects related records
        if hasattr(self, "orders") and self.orders.exists():
            return True
        if hasattr(self, "invoices") and self.invoices.exists():
            return True
        if hasattr(self, "payments") and self.payments.exists():
            return True
        return False


class SupplierType(models.TextChoices):
    CASH = "CASH", _("Cash Supplier")
    CREDIT = "CREDIT", _("Credit Supplier")


class Supplier(models.Model):
    """
    Poultry farms and egg suppliers providing bulk inventory shipments.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    supplier_code = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    name = models.CharField(max_length=255, db_index=True)
    contact_person = models.CharField(max_length=255, blank=True, default="")
    phone = models.CharField(max_length=50)
    email = models.EmailField(blank=True, default="")
    trn = models.CharField(
        max_length=50,
        blank=True,
        default="",
        help_text=_("Tax Registration Number (TRN) for UAE VAT"),
    )
    address = models.TextField(blank=True, default="")
    city = models.CharField(
        max_length=100,
        help_text=_("City or Area (e.g. Al Ain, Dhaid, Dubai)"),
    )
    state = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text=_("Emirate or State (e.g. Dubai, Abu Dhabi, Sharjah)"),
    )
    country = models.CharField(
        max_length=100,
        blank=True,
        default="United Arab Emirates",
        help_text=_("Supplier Country"),
    )
    postcode = models.CharField(
        max_length=50,
        blank=True,
        default="",
        help_text=_("Postal Code or P.O. Box"),
    )
    supplier_type = models.CharField(
        max_length=20,
        choices=SupplierType.choices,
        default=SupplierType.CREDIT,
        db_index=True,
        help_text=_("Cash Supplier (immediate settlement) or Credit Supplier (credit terms)"),
    )
    credit_limit = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Maximum allowed credit limit in AED"),
    )
    opening_balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Opening payable balance in AED"),
    )
    notes = models.TextField(
        blank=True,
        default="",
        help_text=_("Internal notes about this supplier"),
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("Supplier")
        verbose_name_plural = _("Suppliers")

    def __str__(self):
        return f"{self.supplier_code} - {self.name}"

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs and not self.supplier_code:
            from .reference_service import generate_reference_number
            self.supplier_code = generate_reference_number("SUP", Supplier, "supplier_code")
        super().save(*args, **kwargs)

    @property
    def has_business_history(self):
        """
        Returns True if the supplier has POs, GRNs, bills, or linked origin stock receipts.
        When business history exists, deletion is safely converted to deactivation.
        """
        if hasattr(self, "purchase_orders") and self.purchase_orders.exists():
            return True
        if hasattr(self, "goods_receipts") and self.goods_receipts.exists():
            return True
        if hasattr(self, "bills") and self.bills.exists():
            return True
        if hasattr(self, "linked_origin_suppliers"):
            for osup in self.linked_origin_suppliers.all():
                if osup.has_history:
                    return True
        return False


# ===========================================================================
# Day 3: Product, Packaging Units & Pricing
# ===========================================================================
class EggType(models.TextChoices):
    WHITE = "WHITE", _("White Eggs")
    BROWN = "BROWN", _("Brown Eggs")
    OTHER = "OTHER", _("Other / Specialty")


class EggSize(models.TextChoices):
    SMALL = "SMALL", _("Small")
    MEDIUM = "MEDIUM", _("Medium")
    LARGE = "LARGE", _("Large")
    EXTRA_LARGE = "EXTRA_LARGE", _("Extra Large")
    MIXED = "MIXED", _("Mixed / Unsorted")


class Product(models.Model):
    """
    Egg product definition combining egg color, grade/size, and optional brand.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product_code = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    name = models.CharField(max_length=255, db_index=True)
    egg_type = models.CharField(
        max_length=20,
        choices=EggType.choices,
        default=EggType.WHITE,
    )
    size = models.CharField(
        max_length=20,
        choices=EggSize.choices,
        default=EggSize.MEDIUM,
    )
    brand = models.CharField(max_length=150, blank=True, default="")
    default_packaging_unit = models.ForeignKey(
        "PackagingUnit",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="default_for_products",
        help_text=_("Default packaging unit for finished product production and sales"),
    )
    eggs_per_pack = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text=_("Configured eggs per finished pack (e.g. 90 for 3 Tray, 360 for Carton)"),
    )
    eggs_per_piece = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text=_("Configured eggs per piece/tray (e.g. 15, 20, 30, 6)"),
    )
    pieces_per_carton = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text=_("Configured pieces/trays per carton (e.g. 24, 10, 12, 60)"),
    )
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("Product")
        verbose_name_plural = _("Products")

    def __str__(self):
        return f"{self.product_code} - {self.name}"

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs and not self.product_code:
            from .reference_service import generate_reference_number
            self.product_code = generate_reference_number("PROD", Product, "product_code")
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.eggs_per_piece is not None and int(self.eggs_per_piece) <= 0:
            raise ValidationError({"eggs_per_piece": _("Eggs per piece must be greater than zero.")})
        if self.pieces_per_carton is not None and int(self.pieces_per_carton) <= 0:
            raise ValidationError({"pieces_per_carton": _("Pieces per carton must be greater than zero.")})
        if (self.eggs_per_piece is None) != (self.pieces_per_carton is None):
            raise ValidationError(
                {"eggs_per_piece": _("Both eggs per piece and pieces per carton must be provided together.")}
            )
        if self.eggs_per_piece and self.pieces_per_carton:
            self.eggs_per_pack = int(self.eggs_per_piece) * int(self.pieces_per_carton)
        if self.eggs_per_pack is not None and int(self.eggs_per_pack) <= 0:
            raise ValidationError({"eggs_per_pack": _("Eggs per pack must be greater than zero.")})

    @property
    def resolved_eggs_per_pack(self) -> int:
        """
        Returns configured packaging capacity in eggs per carton/pack for this product,
        preferring `eggs_per_piece * pieces_per_carton`, then explicit `eggs_per_pack`,
        then `default_packaging_unit.eggs_per_unit`.
        """
        if self.eggs_per_piece and self.pieces_per_carton:
            return int(self.eggs_per_piece) * int(self.pieces_per_carton)
        if self.eggs_per_pack and int(self.eggs_per_pack) > 0:
            return int(self.eggs_per_pack)
        if self.default_packaging_unit_id and self.default_packaging_unit:
            return int(self.default_packaging_unit.eggs_per_unit)
        return 1

    @property
    def resolved_eggs_per_piece(self) -> int:
        """Returns configured eggs per piece/tray (fallback to 30 if divisible, else 1)."""
        if self.eggs_per_piece and int(self.eggs_per_piece) > 0:
            return int(self.eggs_per_piece)
        pack = self.resolved_eggs_per_pack
        if pack >= 30 and pack % 30 == 0:
            return 30
        return 1

    @property
    def resolved_pieces_per_carton(self) -> int:
        """Returns configured pieces per carton (fallback to resolved_eggs_per_pack // resolved_eggs_per_piece)."""
        if self.pieces_per_carton and int(self.pieces_per_carton) > 0:
            return int(self.pieces_per_carton)
        ep = self.resolved_eggs_per_piece
        pack = self.resolved_eggs_per_pack
        return max(1, pack // ep) if ep > 0 else pack

    @property
    def resolved_eggs_per_carton(self) -> int:
        """Alias of resolved_eggs_per_pack for carton-level calculations."""
        return self.resolved_eggs_per_pack


class PackagingUnitType(models.TextChoices):
    TRAY = "TRAY", _("Tray")
    CARTON = "CARTON", _("Carton")
    BOX = "BOX", _("Box")
    CRATE = "CRATE", _("Crate")
    PIECE = "PIECE", _("Piece")
    OTHER = "OTHER", _("Other")


class PackagingUnit(models.Model):
    """
    Standard packaging configurations for egg distribution.
    Includes egg count per unit for exact inventory conversions.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(
        max_length=30,
        choices=PackagingUnitType.choices,
        unique=True,
    )
    eggs_per_unit = models.PositiveIntegerField(
        help_text=_("Number of individual eggs contained in one unit (e.g. 30 per Tray, 360 per Carton)"),
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["eggs_per_unit"]
        verbose_name = _("Packaging Unit")
        verbose_name_plural = _("Packaging Units")

    def __str__(self):
        return f"{self.get_name_display()} ({self.eggs_per_unit} eggs)"


class ProductPrice(models.Model):
    """
    Price matrix associating a product with a packaging unit.
    All monetary fields use DecimalField to guarantee exact financial calculations.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="prices",
    )
    packaging_unit = models.ForeignKey(
        PackagingUnit,
        on_delete=models.CASCADE,
        related_name="prices",
    )
    selling_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text=_("Standard selling price in AED"),
    )
    purchase_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Procurement / Cost price in AED (optional)"),
    )
    currency = models.CharField(max_length=10, default="AED")
    effective_from = models.DateField(default=timezone.localdate)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-effective_from", "product", "packaging_unit"]
        unique_together = ("product", "packaging_unit", "effective_from")
        verbose_name = _("Product Price")
        verbose_name_plural = _("Product Prices")

    def __str__(self):
        return f"{self.product.name} ({self.packaging_unit.get_name_display()}): {self.selling_price} {self.currency}"


# ===========================================================================
# Day 4: Inventory, Warehouses, Batches & Traceable Stock Movements
# ===========================================================================
class Warehouse(models.Model):
    """
    Central storage depot or cold storage facility holding bulk egg inventory.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150, unique=True, db_index=True)
    location = models.CharField(
        max_length=255,
        help_text=_("Physical address or emirate/area (e.g. Al Aweer Central Depot, Dubai)"),
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("Warehouse")
        verbose_name_plural = _("Warehouses")

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Ensure a matching StockLocation exists for this warehouse
        StockLocation.objects.get_or_create(
            warehouse=self,
            defaults={
                "name": f"Warehouse: {self.name}",
                "location_type": StockLocationType.WAREHOUSE,
            },
        )


class StockLocationType(models.TextChoices):
    WAREHOUSE = "WAREHOUSE", _("Warehouse")
    SALESMAN = "SALESMAN", _("Salesman Van / Stock")
    DAMAGED = "DAMAGED", _("Damaged / Quarantine")
    EXTERNAL = "EXTERNAL", _("External / Supplier / Adjustment")
    CUSTOMER = "CUSTOMER", _("Customer")


class StockLocation(models.Model):
    """
    Location node representing physical places where egg inventory resides.
    Used as source/destination in double-entry stock movement ledgers.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150, db_index=True)
    location_type = models.CharField(
        max_length=30,
        choices=StockLocationType.choices,
        default=StockLocationType.WAREHOUSE,
    )
    warehouse = models.OneToOneField(
        Warehouse,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="stock_location",
    )
    salesman = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="salesman_location",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("Stock Location")
        verbose_name_plural = _("Stock Locations")

    def __str__(self):
        return f"{self.name} ({self.get_location_type_display()})"

    @classmethod
    def get_warehouse_location(cls, warehouse):
        loc, _ = cls.objects.get_or_create(
            warehouse=warehouse,
            defaults={
                "name": f"Warehouse: {warehouse.name}",
                "location_type": StockLocationType.WAREHOUSE,
            },
        )
        return loc

    @classmethod
    def get_salesman_location(cls, salesman_user):
        name = salesman_user.get_full_name() or salesman_user.email
        loc, _ = cls.objects.get_or_create(
            salesman=salesman_user,
            defaults={
                "name": f"Van: {name}",
                "location_type": StockLocationType.SALESMAN,
            },
        )
        return loc

    @classmethod
    def get_damaged_location(cls):
        loc, _ = cls.objects.get_or_create(
            location_type=StockLocationType.DAMAGED,
            warehouse=None,
            salesman=None,
            defaults={"name": "Damaged / Quarantine Stock"},
        )
        return loc

    @classmethod
    def get_external_location(cls):
        loc, _ = cls.objects.get_or_create(
            location_type=StockLocationType.EXTERNAL,
            warehouse=None,
            salesman=None,
            defaults={"name": "External Suppliers / Adjustments"},
        )
        return loc

    @classmethod
    def get_customer_location(cls, customer):
        loc, _ = cls.objects.get_or_create(
            name=f"Customer: {customer.name}",
            location_type=StockLocationType.CUSTOMER,
            defaults={
                "name": f"Customer: {customer.name}",
                "location_type": StockLocationType.CUSTOMER,
            },
        )
        return loc


class StockBatch(models.Model):
    """
    Egg intake batch for traceability, tracking received date, expiry date,
    and farm/supplier batch markings.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="batches",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.CASCADE,
        related_name="batches",
    )
    batch_number = models.CharField(max_length=100, db_index=True)
    origin_supplier = models.ForeignKey(
        "OriginSupplier",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_batches",
        help_text=_("Source raw-egg supplier for supplier-wise traceability"),
    )
    country_of_origin = models.ForeignKey(
        "CountryOfOrigin",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_batches",
        help_text=_("Country of origin preserved from raw-egg receipt"),
    )
    source_receipt = models.ForeignKey(
        "OriginStockReceipt",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="finished_stock_batches",
        help_text=_("Exact raw-egg receipt batch consumed to produce this finished batch"),
    )
    production_batch = models.ForeignKey(
        "ProductionBatch",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="finished_stock_batches",
        help_text=_("Production batch that created this finished warehouse batch"),
    )
    eggs_per_pack = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text=_("Configured eggs per finished pack snapshot at production time"),
    )
    received_date = models.DateField(default=timezone.localdate)
    expiry_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-received_date", "batch_number"]
        unique_together = ("warehouse", "product", "batch_number")
        verbose_name = _("Stock Batch")
        verbose_name_plural = _("Stock Batches")

    def __str__(self):
        return f"{self.product.name} - Batch {self.batch_number} ({self.warehouse.name})"

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs and not self.batch_number:
            from .reference_service import generate_reference_number
            self.batch_number = generate_reference_number("BAT", StockBatch, "batch_number", tx_date=self.received_date)
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.origin_supplier_id and self.country_of_origin_id:
            if self.origin_supplier.country_id != self.country_of_origin_id:
                raise ValidationError(
                    {"origin_supplier": _("Selected supplier does not belong to the selected country of origin.")}
                )
        if self.source_receipt_id:
            if self.origin_supplier_id and self.source_receipt.supplier_id != self.origin_supplier_id:
                raise ValidationError(
                    {"source_receipt": _("Source receipt supplier does not match batch origin supplier.")}
                )
            if self.country_of_origin_id and self.source_receipt.country_id != self.country_of_origin_id:
                raise ValidationError(
                    {"source_receipt": _("Source receipt country does not match batch country of origin.")}
                )


class MovementType(models.TextChoices):
    RECEIPT = "RECEIPT", _("Stock Receipt (Intake)")
    PRODUCTION_OUTPUT = "PRODUCTION_OUTPUT", _("Production Output")
    TRANSFER = "TRANSFER", _("Transfer to Salesman")
    RETURN = "RETURN", _("Salesman Return to Warehouse")
    DAMAGE = "DAMAGE", _("Damaged / Breakage Removal")
    ADJUSTMENT = "ADJUSTMENT", _("Inventory Cycle Audit Adjustment")
    REVERSAL = "REVERSAL", _("Movement Cancellation Reversal")
    SALE = "SALE", _("Sales Outbound")


class StockMovement(models.Model):
    """
    Immutable ledger of every single stock change in the company.
    Source of truth for all current and historical stock balances.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="movements",
    )
    batch = models.ForeignKey(
        StockBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="movements",
    )
    source_location = models.ForeignKey(
        StockLocation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="outgoing_movements",
    )
    destination_location = models.ForeignKey(
        StockLocation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="incoming_movements",
    )
    movement_type = models.CharField(
        max_length=20,
        choices=MovementType.choices,
    )
    quantity = models.PositiveIntegerField(
        help_text=_("Entered count in packaging units or pieces"),
    )
    packaging_unit = models.ForeignKey(
        PackagingUnit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="movements",
    )
    base_quantity = models.PositiveIntegerField(
        help_text=_("Frozen base quantity in individual eggs"),
    )
    movement_date = models.DateField(
        default=timezone.localdate,
        db_index=True,
        help_text=_("Operational date of the stock movement / transfer"),
    )
    reference_number = models.CharField(
        max_length=100,
        blank=True,
        default="",
        db_index=True,
    )
    idempotency_key = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        unique=True,
        db_index=True,
        help_text=_("Client idempotency key to prevent duplicate submissions"),
    )
    notes = models.TextField(blank=True, default="")
    production_batch = models.ForeignKey(
        "ProductionBatch",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_movements",
        help_text=_("Linked production batch for PRODUCTION_OUTPUT / reversal movements"),
    )
    is_reversed = models.BooleanField(default=False, db_index=True)
    reversed_by_movement = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reverses_movements",
    )
    reversal_reason = models.TextField(blank=True, default="")
    cancelled_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cancelled_stock_movements",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="created_movements",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Stock Movement")
        verbose_name_plural = _("Stock Movements")

    def __str__(self):
        src = self.source_location.name if self.source_location else "N/A"
        dst = self.destination_location.name if self.destination_location else "N/A"
        return f"[{self.movement_type}] {self.base_quantity} eggs: {src} -> {dst}"

    def clean(self):
        if self.quantity is None or self.quantity <= 0:
            raise ValidationError({"quantity": _("Quantity must be greater than zero.")})
        if self.base_quantity is None or self.base_quantity <= 0:
            raise ValidationError({"base_quantity": _("Base quantity must be greater than zero.")})
        if self.movement_type == MovementType.TRANSFER:
            if not self.source_location or self.source_location.location_type != StockLocationType.WAREHOUSE:
                raise ValidationError({"source_location": _("Transfer source must be a warehouse location.")})
            if not self.destination_location or self.destination_location.location_type != StockLocationType.SALESMAN:
                raise ValidationError({"destination_location": _("Transfer destination must be a salesman van location.")})
            if self.source_location_id == self.destination_location_id:
                raise ValidationError({"destination_location": _("Source and destination locations must differ.")})

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs and not self.reference_number:
            from .reference_service import generate_reference_number
            self.reference_number = generate_reference_number("ST", StockMovement, "reference_number", tx_date=self.movement_date)
        super().save(*args, **kwargs)


class ReturnRequestStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending Approval")
    CONFIRMED = "CONFIRMED", _("Confirmed")
    REJECTED = "REJECTED", _("Rejected")


class StockReturnRequest(models.Model):
    """
    Salesman request to return unsold eggs from van stock back to warehouse.
    Stock increases in warehouse only after confirmation by authorized staff.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    return_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    salesman = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="return_requests",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.CASCADE,
        related_name="return_requests",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="return_requests",
    )
    batch = models.ForeignKey(
        StockBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="return_requests",
    )
    packaging_unit = models.ForeignKey(
        PackagingUnit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    quantity = models.PositiveIntegerField()
    base_quantity = models.PositiveIntegerField()
    reason = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=ReturnRequestStatus.choices,
        default=ReturnRequestStatus.PENDING,
        db_index=True,
    )
    movement = models.ForeignKey(
        StockMovement,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="return_request",
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="created_return_requests",
    )
    confirmed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="confirmed_return_requests",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Stock Return Request")
        verbose_name_plural = _("Stock Return Requests")

    def __str__(self):
        return f"{self.return_number or f'Return #{str(self.id)[:8]}'} ({self.get_status_display()}) - {self.base_quantity} eggs"

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs and not self.return_number:
            from .reference_service import generate_reference_number
            self.return_number = generate_reference_number("RET", StockReturnRequest, "return_number")
        super().save(*args, **kwargs)


class DamageRecord(models.Model):
    """
    Separate audit record for damaged or broken eggs.
    Damaged eggs are moved to quarantine and permanently excluded from sellable stock.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    damage_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="damage_records",
    )
    batch = models.ForeignKey(
        StockBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="damage_records",
    )
    location = models.ForeignKey(
        StockLocation,
        on_delete=models.PROTECT,
        related_name="damage_records",
        help_text=_("Location where damage occurred (warehouse or salesman van)"),
    )
    packaging_unit = models.ForeignKey(
        PackagingUnit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    quantity = models.PositiveIntegerField()
    base_quantity = models.PositiveIntegerField()
    reason = models.CharField(max_length=255)
    notes = models.TextField(blank=True, default="")
    reported_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="reported_damages",
    )
    movement = models.ForeignKey(
        StockMovement,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="damage_record",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Damage Record")
        verbose_name_plural = _("Damage Records")

    def __str__(self):
        return f"{self.damage_number or f'Damage #{str(self.id)[:8]}'} - {self.base_quantity} eggs ({self.reason})"

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs and not self.damage_number:
            from .reference_service import generate_reference_number
            self.damage_number = generate_reference_number("DMG", DamageRecord, "damage_number")
        super().save(*args, **kwargs)


class VanReturnStatus(models.TextChoices):
    PENDING_VERIFICATION = "PENDING_VERIFICATION", _("Pending Physical Verification")
    PENDING_APPROVAL = "PENDING_APPROVAL", _("Waiting for Owner Approval")
    APPROVED = "APPROVED", _("Approved")
    REJECTED = "REJECTED", _("Rejected")
    REVERSED = "REVERSED", _("Reversed / Corrected")


class VanReturn(models.Model):
    """
    Multi-item Van GRV (Good Return) & Damaged Stock Return with
    2-stage Warehouse Verification and Owner Final Approval.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    return_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    salesman = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="van_returns",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="van_returns",
    )
    status = models.CharField(
        max_length=24,
        choices=VanReturnStatus.choices,
        default=VanReturnStatus.PENDING_VERIFICATION,
        db_index=True,
    )
    is_direct_owner_entry = models.BooleanField(default=False)
    idempotency_key = models.CharField(max_length=120, unique=True, null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    discrepancy_reason = models.TextField(blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")
    reversal_reason = models.TextField(blank=True, default="")

    submitted_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="submitted_van_returns",
    )
    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_van_returns",
    )
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_van_returns",
    )
    rejected_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="rejected_van_returns",
    )
    reversed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reversed_van_returns",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    rejected_at = models.DateTimeField(null=True, blank=True)
    reversed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Van Return")
        verbose_name_plural = _("Van Returns")

    def __str__(self):
        return f"{self.return_number or str(self.id)[:8]} ({self.get_status_display()})"

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs and not self.return_number:
            from .reference_service import generate_reference_number
            self.return_number = generate_reference_number("VRET", VanReturn, "return_number")
        super().save(*args, **kwargs)


class VanReturnItem(models.Model):
    """Line item for VanReturn tracking Good GRV and Damaged quantities separately."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    van_return = models.ForeignKey(
        VanReturn,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="van_return_items",
    )
    batch = models.ForeignKey(
        StockBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="van_return_items",
    )
    packaging_unit = models.ForeignKey(
        PackagingUnit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    # Salesman-reported (or initial owner-entered) quantities
    reported_good_qty = models.PositiveIntegerField(default=0)
    reported_damaged_qty = models.PositiveIntegerField(default=0)
    reported_good_base_qty = models.PositiveIntegerField(default=0)
    reported_damaged_base_qty = models.PositiveIntegerField(default=0)

    # Physically verified quantities (set during Warehouse/Accountant verification or Owner direct)
    verified_good_qty = models.PositiveIntegerField(null=True, blank=True)
    verified_damaged_qty = models.PositiveIntegerField(null=True, blank=True)
    verified_good_base_qty = models.PositiveIntegerField(null=True, blank=True)
    verified_damaged_base_qty = models.PositiveIntegerField(null=True, blank=True)

    item_discrepancy_reason = models.CharField(max_length=255, blank=True, default="")

    # Resulting ledger links created ONLY upon Owner Approval
    good_movement = models.ForeignKey(
        StockMovement,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="van_return_good_items",
    )
    damaged_movement = models.ForeignKey(
        StockMovement,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="van_return_damaged_items",
    )
    damage_record = models.ForeignKey(
        DamageRecord,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="van_return_items",
    )

    class Meta:
        ordering = ["id"]

    @property
    def good_diff_qty(self) -> int:
        if self.verified_good_qty is None:
            return 0
        return int(self.verified_good_qty) - int(self.reported_good_qty)

    @property
    def damaged_diff_qty(self) -> int:
        if self.verified_damaged_qty is None:
            return 0
        return int(self.verified_damaged_qty) - int(self.reported_damaged_qty)


class VanReturnAuditLog(models.Model):
    """Immutable audit log for every action on a VanReturn."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    van_return = models.ForeignKey(
        VanReturn,
        on_delete=models.CASCADE,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=40)
    actor = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="van_return_audit_logs",
    )
    notes = models.TextField(blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


# ===========================================================================
# Day 5: Sales Orders, Deliveries, Invoices & Commercial Ledger
# ===========================================================================
class SalesType(models.TextChoices):
    ORDER_BASED = "ORDER_BASED", _("Order Based")
    DIRECT_SALE = "DIRECT_SALE", _("Direct Van Sale")


class OrderStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    PENDING = "PENDING", _("Pending Approval")
    APPROVED = "APPROVED", _("Approved")
    PREPARING = "PREPARING", _("Preparing in Warehouse")
    READY_FOR_DELIVERY = "READY_FOR_DELIVERY", _("Ready for Delivery")
    PARTIALLY_DELIVERED = "PARTIALLY_DELIVERED", _("Partially Delivered")
    DELIVERED = "DELIVERED", _("Delivered")
    CANCELLED = "CANCELLED", _("Cancelled")


class SalesOrder(models.Model):
    """
    Sales order placed for egg distribution.
    Can be order-based with warehouse prep and delivery or instant direct van sale.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    salesman = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="sales_orders",
        help_text=_("Salesman booking the order"),
    )
    sales_type = models.CharField(
        max_length=20,
        choices=SalesType.choices,
        default=SalesType.ORDER_BASED,
    )
    order_date = models.DateField(default=timezone.localdate)
    status = models.CharField(
        max_length=30,
        choices=OrderStatus.choices,
        default=OrderStatus.PENDING,
        db_index=True,
    )
    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Sum of lines before tax and discounts"),
    )
    discount_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    tax_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Standard UAE VAT total (typically 5%)"),
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Net final payable amount in AED"),
    )
    notes = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="created_sales_orders",
    )
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_sales_orders",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    idempotency_key = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Client idempotency key to prevent duplicate orders and direct sales"),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-order_date", "-created_at"]
        verbose_name = _("Sales Order")
        verbose_name_plural = _("Sales Orders")

    def __str__(self):
        return f"{self.order_number} - {self.customer.name} ({self.get_status_display()})"


class SalesOrderItem(models.Model):
    """
    Line item for a sales order.
    Saves unit price, packaging conversion, and tax rate at transaction time.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(
        SalesOrder,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="order_items",
    )
    packaging_unit = models.ForeignKey(
        PackagingUnit,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="order_items",
    )
    quantity = models.PositiveIntegerField(
        help_text=_("Count in specified packaging unit"),
    )
    base_quantity = models.PositiveIntegerField(
        help_text=_("Exact egg count calculated at order creation"),
    )
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text=_("Locked selling price per unit in AED"),
    )
    discount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    tax_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("5.00"),
        help_text=_("Applicable VAT percentage rate (e.g. 5.00)"),
    )
    tax_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    line_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        help_text=_("Total including tax after line discount"),
    )

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("Sales Order Item")
        verbose_name_plural = _("Sales Order Items")

    def __str__(self):
        unit_str = self.packaging_unit.name if self.packaging_unit else "pcs"
        return f"{self.quantity} {unit_str} of {self.product.name}"

    @property
    def delivered_quantity(self):
        """Sum of quantity delivered across all completed deliveries."""
        from django.db.models import Sum
        delivered = self.delivery_items.filter(
            delivery__status=DeliveryStatus.DELIVERED
        ).aggregate(total=Sum("quantity_delivered"))["total"]
        return delivered or 0

    @property
    def remaining_quantity(self):
        """Remaining undelivered quantity on this order item."""
        return max(0, self.quantity - self.delivered_quantity)


class DeliveryStatus(models.TextChoices):
    PREPARED = "PREPARED", _("Prepared")
    IN_TRANSIT = "IN_TRANSIT", _("In Transit")
    DELIVERED = "DELIVERED", _("Delivered")
    CANCELLED = "CANCELLED", _("Cancelled")


class Delivery(models.Model):
    """
    Physical distribution delivery of ordered eggs to customer premises.
    Can be full or partial delivery.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    delivery_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    order = models.ForeignKey(
        SalesOrder,
        on_delete=models.PROTECT,
        related_name="deliveries",
    )
    salesman = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="assigned_deliveries",
    )
    delivery_date = models.DateField(default=timezone.localdate)
    status = models.CharField(
        max_length=20,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.DELIVERED,
        db_index=True,
    )
    warehouse = models.ForeignKey(
        Warehouse,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="deliveries",
        help_text=_("Dispatch depot warehouse (if dispatched from warehouse)"),
    )
    notes = models.TextField(blank=True, default="")
    delivered_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="completed_deliveries",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-delivery_date", "-created_at"]
        verbose_name = _("Delivery")
        verbose_name_plural = _("Deliveries")

    def __str__(self):
        return f"{self.delivery_number} - {self.order.customer.name} ({self.get_status_display()})"


class DeliveryItem(models.Model):
    """
    Item delivered in a delivery run.
    Links directly to the stock movement deducting inventory.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    delivery = models.ForeignKey(
        Delivery,
        on_delete=models.CASCADE,
        related_name="items",
    )
    order_item = models.ForeignKey(
        SalesOrderItem,
        on_delete=models.PROTECT,
        related_name="delivery_items",
    )
    quantity_delivered = models.PositiveIntegerField()
    base_quantity_delivered = models.PositiveIntegerField()
    movement = models.ForeignKey(
        StockMovement,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="delivery_item",
    )

    class Meta:
        verbose_name = _("Delivery Item")
        verbose_name_plural = _("Delivery Items")

    def __str__(self):
        return f"Delivered {self.quantity_delivered} of {self.order_item.product.name}"


class InvoiceStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    ISSUED = "ISSUED", _("Issued")
    PARTIALLY_PAID = "PARTIALLY_PAID", _("Partially Paid")
    PAID = "PAID", _("Paid")
    CANCELLED = "CANCELLED", _("Cancelled")


class InvoiceSource(models.TextChoices):
    AUTOMATIC = "AUTOMATIC", _("Automatic")
    MANUAL = "MANUAL", _("Manual")


class ManualStockTreatment(models.TextChoices):
    NOT_APPLICABLE = "NOT_APPLICABLE", _("Automatic / Standard")
    DEDUCT_NOW = "DEDUCT_NOW", _("New Sale – Deduct Stock Now")
    ALREADY_DEDUCTED = "ALREADY_DEDUCTED", _("Already Recorded / Deducted – Do Not Deduct Again")


class InvoicePaymentMode(models.TextChoices):
    CASH = "CASH", _("Cash")
    CREDIT = "CREDIT", _("Credit")
    CARD = "CARD", _("Card / POS Terminal")
    BANK_TRANSFER = "BANK_TRANSFER", _("Bank Transfer")


class Invoice(models.Model):
    """
    Commercial Tax Invoice issued to customer for egg supplies.
    Supports both automatic (order delivery / direct van sale) and manual entry.
    Contains immutable totals and lines for audit and FTA record compliance.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    source = models.CharField(
        max_length=20,
        choices=InvoiceSource.choices,
        default=InvoiceSource.AUTOMATIC,
        db_index=True,
    )
    payment_mode = models.CharField(
        max_length=20,
        choices=InvoicePaymentMode.choices,
        default=InvoicePaymentMode.CREDIT,
        db_index=True,
        help_text=_("Payment mode selected at invoice creation (Cash, Credit, Card, Bank Transfer)"),
    )
    external_reference = models.CharField(
        max_length=100,
        blank=True,
        default="",
        db_index=True,
        help_text=_("Optional handwritten/paper invoice reference reconciled onto an existing sale"),
    )
    manual_entry_reason = models.TextField(
        blank=True,
        default="",
        help_text=_("Reason or audit justification for manual invoice entry or reconciliation"),
    )
    attachment = models.FileField(
        upload_to="invoices/",
        null=True,
        blank=True,
        help_text=_("Optional handwritten invoice photo or PDF scan"),
    )
    stock_treatment = models.CharField(
        max_length=30,
        choices=ManualStockTreatment.choices,
        default=ManualStockTreatment.NOT_APPLICABLE,
    )
    stock_warehouse = models.ForeignKey(
        Warehouse,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="manual_invoices",
        help_text=_("Source warehouse when manual invoice deducts warehouse stock"),
    )
    stock_salesman = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="manual_stock_invoices",
        help_text=_("Salesman van when manual invoice deducts van stock or attributes route sale"),
    )
    idempotency_key = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Client idempotency key to prevent duplicate manual invoice submissions"),
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    sales_order = models.ForeignKey(
        SalesOrder,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    delivery = models.ForeignKey(
        Delivery,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    invoice_date = models.DateField(default=timezone.localdate)
    # Historical seller & customer snapshots
    company_name = models.CharField(max_length=255, blank=True, default="")
    company_address = models.TextField(blank=True, default="")
    company_phone = models.CharField(max_length=50, blank=True, default="")
    company_email = models.CharField(max_length=255, blank=True, default="")
    company_trn = models.CharField(max_length=50, blank=True, default="")
    customer_name = models.CharField(max_length=255, blank=True, default="")
    customer_phone = models.CharField(max_length=50, blank=True, default="")
    customer_address = models.TextField(blank=True, default="")
    customer_trn = models.CharField(max_length=50, blank=True, default="")
    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    discount_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    taxable_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    tax_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    status = models.CharField(
        max_length=20,
        choices=InvoiceStatus.choices,
        default=InvoiceStatus.ISSUED,
        db_index=True,
    )
    notes = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="created_invoices",
    )
    updated_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="updated_invoices",
    )
    cancelled_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cancelled_invoices",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-invoice_date", "-created_at"]
        verbose_name = _("Invoice")
        verbose_name_plural = _("Invoices")

    def __str__(self):
        return f"{self.invoice_number} - {self.customer.name} ({self.total_amount} AED)"

    @property
    def total_paid(self) -> Decimal:
        """
        Calculates total confirmed payment allocations against this invoice.
        Excludes reversed or pending payments.
        """
        paid = (
            self.allocations.filter(payment__status="CONFIRMED").aggregate(
                models.Sum("allocated_amount")
            )["allocated_amount__sum"]
        )
        return paid or Decimal("0.00")

    @property
    def total_credited(self) -> Decimal:
        """
        Sum of approved Customer Return credit applied directly to this invoice
        plus any CustomerCreditAllocation amounts allocated to this invoice.
        """
        from django.db.models import Sum
        direct = (
            self.customer_returns.filter(status="APPROVED").aggregate(
                total=Sum("applied_to_invoice_amount")
            )["total"]
            or Decimal("0.00")
        )
        allocated = (
            self.credit_allocations.filter(customer_return__status="APPROVED").aggregate(
                total=Sum("amount")
            )["total"]
            or Decimal("0.00")
        )
        return direct + allocated

    @property
    def outstanding_balance(self) -> Decimal:
        """
        Remaining unpaid receivable balance on this invoice.
        """
        if self.status in [InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED]:
            return Decimal("0.00")
        return max(Decimal("0.00"), self.total_amount - self.total_paid - self.total_credited)


class InvoiceItem(models.Model):
    """
    Immutable snapshot of an invoice line item.
    Does NOT depend on live catalog or pricing models for historical rendering.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invoice_items",
    )
    product_name = models.CharField(max_length=255)
    product_code = models.CharField(max_length=50)
    egg_type = models.CharField(max_length=30, blank=True, default="")
    size = models.CharField(max_length=30, blank=True, default="")
    country_of_origin = models.ForeignKey(
        "CountryOfOrigin",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invoice_items",
    )
    country_of_origin_name = models.CharField(max_length=120, blank=True, default="")
    stock_batch = models.ForeignKey(
        StockBatch,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invoice_items",
        help_text=_("Exact warehouse/van production batch sold on this line"),
    )
    production_batch_number = models.CharField(max_length=100, blank=True, default="")
    source_supplier = models.ForeignKey(
        "OriginSupplier",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invoice_items",
    )
    source_supplier_name = models.CharField(max_length=255, blank=True, default="")
    packaging_unit = models.ForeignKey(
        PackagingUnit,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    packaging_unit_name = models.CharField(max_length=50)
    eggs_per_unit = models.PositiveIntegerField(null=True, blank=True)
    quantity = models.PositiveIntegerField()
    base_quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    taxable_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("5.00"))
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    line_total = models.DecimalField(max_digits=12, decimal_places=2)
    cost_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Locked procurement unit cost at time of sale for immutable historical COGS"),
    )
    is_cost_estimated = models.BooleanField(
        default=False,
        help_text=_("True if unit cost was estimated/fallback rather than direct batch intake pricing"),
    )

    class Meta:
        verbose_name = _("Invoice Item")
        verbose_name_plural = _("Invoice Items")

    def __str__(self):
        return f"{self.quantity} {self.packaging_unit_name} of {self.product_name} ({self.line_total} AED)"


class InvoiceAuditAction(models.TextChoices):
    CREATED = "CREATED", _("Created")
    UPDATED = "UPDATED", _("Updated")
    RECONCILED = "RECONCILED", _("Reconciled Manual Reference")
    CANCELLED = "CANCELLED", _("Voided / Cancelled")


class InvoiceAuditLog(models.Model):
    """
    Immutable audit history for invoice creation, manual edits, and reconciliation actions.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name="audit_logs",
    )
    action = models.CharField(
        max_length=30,
        choices=InvoiceAuditAction.choices,
        default=InvoiceAuditAction.CREATED,
    )
    actor = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="invoice_audit_logs",
    )
    reason = models.TextField(blank=True, default="")
    changes = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Invoice Audit Log")
        verbose_name_plural = _("Invoice Audit Logs")

    def __str__(self):
        return f"[{self.action}] {self.invoice.invoice_number} by {self.actor.email}"


class CompanyTaxProfile(models.Model):
    """
    Configurable company identity and verified UAE VAT TRN profile.
    Falls back to Django settings when no explicit record exists.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company_name = models.CharField(max_length=255)
    company_address = models.TextField(blank=True, default="")
    company_phone = models.CharField(max_length=50, blank=True, default="")
    company_email = models.EmailField(blank=True, default="")
    company_trn = models.CharField(
        max_length=50,
        blank=True,
        default="",
        help_text=_("Verified UAE FTA Tax Registration Number (15 digits)"),
    )
    is_trn_verified = models.BooleanField(
        default=False,
        help_text=_("Indicates an authorized Owner/Accountant verified the company TRN"),
    )
    updated_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="updated_company_tax_profiles",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("Company Tax Profile")
        verbose_name_plural = _("Company Tax Profiles")

    def __str__(self):
        return f"{self.company_name} (TRN: {self.company_trn or 'UNSET'})"


# ===========================================================================
# Day 6: Payments, Allocations, Cash Handovers & Expenses Models
# ===========================================================================
class PaymentMethod(models.TextChoices):
    CASH = "CASH", _("Cash")
    CARD = "CARD", _("Card / POS Terminal")
    BANK_TRANSFER = "BANK_TRANSFER", _("Bank Transfer")


class PaymentStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending Verification")
    CONFIRMED = "CONFIRMED", _("Confirmed")
    REVERSED = "REVERSED", _("Reversed")


class CashHandoverStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending Verification")
    CONFIRMED = "CONFIRMED", _("Confirmed & Reconciled")
    DISCREPANCY = "DISCREPANCY", _("Discrepancy Flagged")
    REJECTED = "REJECTED", _("Rejected")


class CashHandover(models.Model):
    """
    Formal custody transfer record of collected cash from salesman van to manager/cashier.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    handover_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    salesman = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="cash_handovers",
    )
    received_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="received_handovers",
    )
    handover_date = models.DateField(default=timezone.localdate)
    expected_cash = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Calculated sum of un-handed over cash collections"),
    )
    actual_cash = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Physical currency handed over to receiver"),
    )
    difference = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("actual_cash - expected_cash (negative indicates a shortage)"),
    )
    notes = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=CashHandoverStatus.choices,
        default=CashHandoverStatus.PENDING,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-handover_date", "-created_at"]
        verbose_name = _("Cash Handover")
        verbose_name_plural = _("Cash Handovers")

    def __str__(self):
        return f"{self.handover_number} - {self.salesman.get_full_name()} ({self.actual_cash} AED)"


class Payment(models.Model):
    """
    Financial collection record received from customer.
    Credit is the unpaid balance on an invoice, not a payment method.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payment_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    received_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="received_payments",
    )
    payment_date = models.DateField(default=timezone.localdate)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH,
    )
    reference_number = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text=_("External POS terminal auth code, cheque, or bank transfer reference"),
    )
    notes = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.CONFIRMED,
        db_index=True,
    )
    idempotency_key = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Client-supplied token preventing accidental duplicate payment submissions"),
    )
    handover = models.ForeignKey(
        CashHandover,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cash_payments",
        help_text=_("Linked cash handover to prevent double handover"),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-payment_date", "-created_at"]
        verbose_name = _("Payment")
        verbose_name_plural = _("Payments")

    def __str__(self):
        return f"{self.payment_number} - {self.customer.name} ({self.amount} AED via {self.payment_method})"

    @property
    def total_allocated(self) -> Decimal:
        alloc = self.allocations.aggregate(models.Sum("allocated_amount"))["allocated_amount__sum"]
        return alloc or Decimal("0.00")

    @property
    def allocated_amount(self) -> Decimal:
        return self.total_allocated

    @property
    def unallocated_amount(self) -> Decimal:
        return max(Decimal("0.00"), self.amount - self.total_allocated)


class PaymentAllocation(models.Model):
    """
    Mapping table linking payments to specific commercial tax invoices.
    One payment can cover multiple invoices; one invoice can receive multiple payments.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payment = models.ForeignKey(
        Payment,
        on_delete=models.CASCADE,
        related_name="allocations",
    )
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="allocations",
    )
    allocated_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["payment", "invoice"],
                name="unique_payment_invoice_allocation",
            )
        ]
        verbose_name = _("Payment Allocation")
        verbose_name_plural = _("Payment Allocations")

    def __str__(self):
        return f"{self.payment.payment_number} -> {self.invoice.invoice_number}: {self.allocated_amount} AED"


class ExpenseCategory(models.TextChoices):
    TRANSPORT = "TRANSPORT", _("Transport")
    FUEL = "FUEL", _("Fuel")
    SALARY = "SALARY", _("Salary")
    WAREHOUSE = "WAREHOUSE", _("Warehouse")
    PACKAGING = "PACKAGING", _("Packaging")
    MAINTENANCE = "MAINTENANCE", _("Maintenance")
    OTHER = "OTHER", _("Other")


class ExpenseStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending Approval")
    APPROVED = "APPROVED", _("Approved")
    REJECTED = "REJECTED", _("Rejected")


class Expense(models.Model):
    """
    Company operational expense record with multi-tier approval workflow.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expense_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    category = models.CharField(
        max_length=20,
        choices=ExpenseCategory.choices,
    )
    description = models.TextField()
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH,
    )
    expense_date = models.DateField(default=timezone.localdate)
    recorded_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="recorded_expenses",
    )
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_expenses",
    )
    status = models.CharField(
        max_length=20,
        choices=ExpenseStatus.choices,
        default=ExpenseStatus.PENDING,
        db_index=True,
    )
    receipt_reference = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text=_("Receipt voucher or tax invoice number for audit trail"),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-expense_date", "-created_at"]
        verbose_name = _("Expense")
        verbose_name_plural = _("Expenses")

    def __str__(self):
        return f"{self.expense_number} - {self.get_category_display()}: {self.amount} AED ({self.status})"


# ===========================================================================
# Day 7: Daily Closing & End-of-Day Reconciliation
# ===========================================================================
class DailyClosingStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    SUBMITTED = "SUBMITTED", _("Submitted")
    UNDER_REVIEW = "UNDER_REVIEW", _("Under Review")
    APPROVED = "APPROVED", _("Approved")
    REJECTED = "REJECTED", _("Rejected")


class DailyClosing(models.Model):
    """
    End-of-day reconciliation report submitted by salesmen and reviewed by managers.
    Reconciles daily sales, payment collections, cash handovers, and physical egg inventory.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    closing_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    salesman = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="daily_closings",
    )
    closing_date = models.DateField(default=timezone.localdate, db_index=True)

    # Sales & Invoicing Reconciliation
    total_sales = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Total completed & issued sales in AED for this date"),
    )
    credit_sales = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Total unpaid/credit balance on today's issued invoices in AED"),
    )

    # Collections Reconciliation
    cash_collected = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Total confirmed cash collections received today in AED"),
    )
    card_collected = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Total confirmed card/POS collections received today in AED"),
    )
    bank_transfer_collected = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Total confirmed bank transfer collections received today in AED"),
    )

    # Expenses & Cash Handover Balancing
    approved_cash_expenses = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Approved cash expenses paid out from daily collections in AED"),
    )
    expected_cash = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Expected physical cash = Cash collected - Approved cash expenses - Cash previously handed over"),
    )
    actual_cash_handed_over = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Physical cash handed over at the closing desk in AED"),
    )
    cash_difference = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Discrepancy: actual cash handed over - expected cash"),
    )

    # Aggregate Stock Tally (Base unit: pieces/individual eggs)
    stock_issued = models.IntegerField(
        default=0,
        help_text=_("Total eggs received from warehouse today"),
    )
    stock_sold = models.IntegerField(
        default=0,
        help_text=_("Total eggs delivered / sold today"),
    )
    stock_returned = models.IntegerField(
        default=0,
        help_text=_("Total eggs returned to warehouse today"),
    )
    stock_damaged = models.IntegerField(
        default=0,
        help_text=_("Total eggs damaged / written off today"),
    )

    closing_notes = models.TextField(blank=True, default="")
    review_notes = models.TextField(blank=True, default="")

    status = models.CharField(
        max_length=20,
        choices=DailyClosingStatus.choices,
        default=DailyClosingStatus.DRAFT,
        db_index=True,
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_daily_closings",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-closing_date", "-created_at"]
        unique_together = ("salesman", "closing_date")
        verbose_name = _("Daily Closing")
        verbose_name_plural = _("Daily Closings")

    def __str__(self):
        return f"{self.closing_number or 'DRAFT'} - {self.salesman.get_full_name()} ({self.closing_date}) [{self.status}]"


class DailyClosingStockItem(models.Model):
    """
    Product-wise stock reconciliation item for a salesman's daily closing.
    Tracks opening, received, sold, returned, damaged, and remaining stock in base egg units.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    daily_closing = models.ForeignKey(
        DailyClosing,
        on_delete=models.CASCADE,
        related_name="stock_items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="daily_closing_items",
    )
    opening_stock = models.IntegerField(
        default=0,
        help_text=_("Base egg count at beginning of the business date"),
    )
    received_stock = models.IntegerField(
        default=0,
        help_text=_("Base eggs received/transferred from warehouse today"),
    )
    sold_stock = models.IntegerField(
        default=0,
        help_text=_("Base eggs delivered to orders or sold via van direct sales today"),
    )
    returned_stock = models.IntegerField(
        default=0,
        help_text=_("Base eggs returned back to central warehouse today"),
    )
    damaged_stock = models.IntegerField(
        default=0,
        help_text=_("Base eggs recorded as breakage / damaged today"),
    )
    closing_stock = models.IntegerField(
        default=0,
        help_text=_("Expected closing stock = Opening + Received - Sold - Returned - Damaged"),
    )
    actual_stock = models.IntegerField(
        default=0,
        help_text=_("Actual physical count in salesman van at end of day"),
    )
    difference = models.IntegerField(
        default=0,
        help_text=_("Stock mismatch: actual_stock - closing_stock"),
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["product__name"]
        unique_together = ("daily_closing", "product")
        verbose_name = _("Daily Closing Stock Item")
        verbose_name_plural = _("Daily Closing Stock Items")

    def __str__(self):
        return f"{self.product.name}: Expected {self.closing_stock}, Actual {self.actual_stock} (Diff: {self.difference})"


# ===========================================================================
# Day 8 / Phase 1: Purchase Orders & Procurement Workflow
# ===========================================================================
class PurchaseOrderStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    SUBMITTED = "SUBMITTED", _("Submitted")
    APPROVED = "APPROVED", _("Approved")
    PARTIALLY_RECEIVED = "PARTIALLY_RECEIVED", _("Partially Received")
    COMPLETED = "COMPLETED", _("Completed")
    REJECTED = "REJECTED", _("Rejected")
    CANCELLED = "CANCELLED", _("Cancelled")


class PurchaseOrder(models.Model):
    """
    Purchase Order for procurement from egg farms, hatcheries, packaging and feed suppliers.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    po_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="purchase_orders",
        help_text=_("Supplier or egg farm"),
    )
    purchase_date = models.DateField(
        default=timezone.localdate,
        help_text=_("Date of PO creation or issuance"),
    )
    expected_delivery_date = models.DateField(
        null=True,
        blank=True,
        help_text=_("Target delivery date"),
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="purchase_orders",
        help_text=_("Destination warehouse depot"),
    )
    status = models.CharField(
        max_length=30,
        choices=PurchaseOrderStatus.choices,
        default=PurchaseOrderStatus.DRAFT,
        db_index=True,
    )
    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Sum of line items before tax and PO discount"),
    )
    discount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Overall PO discount amount"),
    )
    vat_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("5.00"),
        help_text=_("Configurable PO VAT percentage rate (e.g. 5.00%)"),
    )
    vat_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Calculated VAT total"),
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Net final PO payable amount"),
    )
    notes = models.TextField(blank=True, default="")

    # Audit & Lifecycle Tracking
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="created_purchase_orders",
    )
    submitted_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="submitted_purchase_orders",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_purchase_orders",
    )
    approval_date = models.DateTimeField(null=True, blank=True)
    rejected_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="rejected_purchase_orders",
    )
    rejected_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")
    cancelled_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cancelled_purchase_orders",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-purchase_date", "-created_at"]
        verbose_name = _("Purchase Order")
        verbose_name_plural = _("Purchase Orders")

    def __str__(self):
        return f"{self.po_number or 'PO-DRAFT'} - {self.supplier.name} ({self.get_status_display()})"

    @property
    def total_grns_count(self):
        """Total count of Goods Receipt Notes created for this PO."""
        return self.goods_receipts.count()

    @property
    def posted_grns_count(self):
        """Count of posted Goods Receipt Notes for this PO."""
        return self.goods_receipts.filter(status="POSTED").count()

    @property
    def is_fully_received(self):
        """Returns True if every line item on this PO has zero remaining quantity."""
        items = list(self.items.all())
        if not items:
            return False
        return all(item.remaining_quantity == 0 for item in items)


class PurchaseOrderItem(models.Model):
    """
    Line item for a purchase order.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="purchase_order_items",
    )
    description = models.CharField(max_length=255, blank=True, default="")
    quantity = models.PositiveIntegerField(
        help_text=_("Count in specified packaging unit"),
    )
    base_quantity = models.PositiveIntegerField(
        default=0,
        help_text=_("Total eggs/units converted to base unit"),
    )
    packaging_unit = models.ForeignKey(
        PackagingUnit,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="purchase_order_items",
    )
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text=_("Purchase price per packaging unit"),
    )
    discount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Line discount amount"),
    )
    vat_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("5.00"),
        help_text=_("Applicable input VAT rate"),
    )
    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Quantity * unit_price - discount"),
    )
    vat_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Calculated line VAT amount"),
    )
    total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Line subtotal + line VAT"),
    )

    class Meta:
        ordering = ["purchase_order", "id"]
        verbose_name = _("Purchase Order Item")
        verbose_name_plural = _("Purchase Order Items")

    def __str__(self):
        unit_str = self.packaging_unit.name if self.packaging_unit else "pcs"
        return f"{self.quantity} {unit_str} of {self.product.name} (PO: {self.purchase_order.po_number})"

    @property
    def total_delivered_quantity(self):
        """Sum of delivery quantity across all posted GRNs."""
        from django.db.models import Sum
        val = self.receipt_items.filter(
            goods_receipt__status=GoodsReceiptStatus.POSTED
        ).aggregate(total=Sum("current_delivery_quantity"))["total"]
        return val or 0

    @property
    def total_accepted_quantity(self):
        """Sum of accepted quantity across all posted GRNs."""
        from django.db.models import Sum
        val = self.receipt_items.filter(
            goods_receipt__status=GoodsReceiptStatus.POSTED
        ).aggregate(total=Sum("accepted_quantity"))["total"]
        return val or 0

    @property
    def total_damaged_quantity(self):
        """Sum of damaged quantity across all posted GRNs."""
        from django.db.models import Sum
        val = self.receipt_items.filter(
            goods_receipt__status=GoodsReceiptStatus.POSTED
        ).aggregate(total=Sum("damaged_quantity"))["total"]
        return val or 0

    @property
    def total_rejected_quantity(self):
        """Sum of rejected quantity across all posted GRNs."""
        from django.db.models import Sum
        val = self.receipt_items.filter(
            goods_receipt__status=GoodsReceiptStatus.POSTED
        ).aggregate(total=Sum("rejected_quantity"))["total"]
        return val or 0

    @property
    def remaining_quantity(self):
        """Remaining undelivered quantity on this PO line item."""
        return max(0, self.quantity - self.total_delivered_quantity)


# ===========================================================================
# Phase 2: Goods Receipt Note (GRN) & PO Receiving Workflow
# ===========================================================================
class GoodsReceiptStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    POSTED = "POSTED", _("Posted / Received")
    CANCELLED = "CANCELLED", _("Cancelled")


class GoodsReceiptNote(models.Model):
    """
    Goods Receipt Note (GRN) for stock delivery from egg suppliers/farms
    against an approved Purchase Order.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    grn_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.PROTECT,
        related_name="goods_receipts",
        help_text=_("Associated approved purchase order"),
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="goods_receipts",
        help_text=_("Supplier fulfilling the order"),
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="goods_receipts",
        help_text=_("Receiving warehouse depot"),
    )
    received_date = models.DateField(
        default=timezone.localdate,
        help_text=_("Physical receipt date"),
    )
    received_at = models.DateTimeField(
        default=timezone.now,
        help_text=_("Timestamp when goods receipt was confirmed"),
    )
    received_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="received_grns",
        help_text=_("Warehouse user who verified and received the delivery"),
    )
    delivery_note_number = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text=_("Supplier's physical delivery challan / waybill / note reference"),
    )
    status = models.CharField(
        max_length=20,
        choices=GoodsReceiptStatus.choices,
        default=GoodsReceiptStatus.POSTED,
        db_index=True,
    )
    notes = models.TextField(blank=True, default="")
    idempotency_key = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        unique=True,
        db_index=True,
        help_text=_("Client idempotency key to prevent duplicate receipt submissions"),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-received_date", "-created_at"]
        verbose_name = _("Goods Receipt Note")
        verbose_name_plural = _("Goods Receipt Notes")

    def __str__(self):
        return f"{self.grn_number or 'GRN-DRAFT'} - PO: {self.purchase_order.po_number} ({self.get_status_display()})"

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs and not self.grn_number:
            from .reference_service import generate_reference_number
            self.grn_number = generate_reference_number("GRN", GoodsReceiptNote, "grn_number", tx_date=self.received_date)
        super().save(*args, **kwargs)


class GoodsReceiptItem(models.Model):
    """
    Line item for a Goods Receipt Note.
    Records delivered, accepted, damaged, rejected, and missing counts.
    Links accepted inventory directly to its StockMovement ledger entry.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    goods_receipt = models.ForeignKey(
        GoodsReceiptNote,
        on_delete=models.CASCADE,
        related_name="items",
    )
    purchase_order_item = models.ForeignKey(
        PurchaseOrderItem,
        on_delete=models.PROTECT,
        related_name="receipt_items",
        help_text=_("Origin purchase order line item"),
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="goods_receipt_items",
    )
    packaging_unit = models.ForeignKey(
        PackagingUnit,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="goods_receipt_items",
    )
    ordered_quantity = models.PositiveIntegerField(
        help_text=_("Snapshot of total quantity ordered on PO item"),
    )
    previously_accepted_quantity = models.PositiveIntegerField(
        default=0,
        help_text=_("Quantity accepted across prior GRNs at time of receipt"),
    )
    current_delivery_quantity = models.PositiveIntegerField(
        help_text=_("Total physical count delivered in this shipment"),
    )
    accepted_quantity = models.PositiveIntegerField(
        default=0,
        help_text=_("Good condition quantity accepted into warehouse stock"),
    )
    damaged_quantity = models.PositiveIntegerField(
        default=0,
        help_text=_("Damaged/broken count excluded from available warehouse stock"),
    )
    rejected_quantity = models.PositiveIntegerField(
        default=0,
        help_text=_("Rejected count (quality failure, spoiled) excluded from stock"),
    )
    missing_quantity = models.PositiveIntegerField(
        default=0,
        help_text=_("Shortage between delivery count and accepted+damaged+rejected"),
    )
    base_quantity = models.PositiveIntegerField(
        default=0,
        help_text=_("Converted base egg count for accepted quantity"),
    )
    batch_number = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text=_("Intake batch identifier for egg traceability"),
    )
    expiry_date = models.DateField(
        null=True,
        blank=True,
        help_text=_("Batch expiry date for perishable stock"),
    )
    stock_movement = models.ForeignKey(
        StockMovement,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="grn_items",
        help_text=_("StockMovement ledger record crediting warehouse stock"),
    )
    notes = models.TextField(blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["goods_receipt", "id"]
        verbose_name = _("Goods Receipt Item")
        verbose_name_plural = _("Goods Receipt Items")

    def __str__(self):
        unit_str = self.packaging_unit.name if self.packaging_unit else "pcs"
        return f"{self.accepted_quantity}/{self.current_delivery_quantity} {unit_str} of {self.product.name} (GRN: {self.goods_receipt.grn_number})"


# ===========================================================================
# Basic ERP Finance: Bills Management & Supplier Accounts Payable
# ===========================================================================
class BillCategory(models.TextChoices):
    SUPPLIER_PURCHASE = "SUPPLIER_PURCHASE", _("Supplier Purchase Bill")
    RENT = "RENT", _("Warehouse Rent")
    UTILITIES = "UTILITIES", _("Electricity & Water")
    INTERNET_PHONE = "INTERNET_PHONE", _("Internet & Telephone")
    FUEL = "FUEL", _("Fuel")
    MAINTENANCE = "MAINTENANCE", _("Vehicle Maintenance")
    SALARY = "SALARY", _("Staff Salary")
    PACKAGING = "PACKAGING", _("Packaging Materials")
    OTHER = "OTHER", _("Other Expenses")


class BillStatus(models.TextChoices):
    UNPAID = "UNPAID", _("Unpaid")
    PARTIALLY_PAID = "PARTIALLY_PAID", _("Partially Paid")
    PAID = "PAID", _("Paid")
    CANCELLED = "CANCELLED", _("Cancelled")


class Bill(models.Model):
    """
    Vendor or supplier invoice payable by the company.
    Supports supplier purchase bills (linked to PO/GRN) and operational expenditure bills.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bill_number = models.CharField(max_length=50, unique=True, db_index=True)
    supplier = models.ForeignKey(
        Supplier,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="bills",
        help_text=_("Associated egg supplier/farm (for supplier purchase bills)"),
    )
    vendor_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text=_("Vendor/payee name (e.g. DEWA, Du, Landlord, Fuel Station)"),
    )
    vendor_trn = models.CharField(
        max_length=50,
        blank=True,
        default="",
        help_text=_("Supplier or Vendor Tax Registration Number (TRN) for UAE VAT"),
    )
    category = models.CharField(
        max_length=30,
        choices=BillCategory.choices,
        default=BillCategory.OTHER,
        db_index=True,
    )
    bill_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField(null=True, blank=True)
    description = models.TextField(blank=True, default="")

    purchase_order = models.ForeignKey(
        PurchaseOrder,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="bills",
        help_text=_("Optional link to Purchase Order"),
    )
    goods_receipt = models.ForeignKey(
        GoodsReceiptNote,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="bills",
        help_text=_("Optional link to Goods Receipt Note"),
    )

    amount_before_vat = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Net bill amount before VAT"),
    )
    vat_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("5.00"),
        help_text=_("Applicable input VAT rate (default 5.00%)"),
    )
    vat_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Calculated input VAT amount"),
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text=_("Total payable bill amount in AED"),
    )

    status = models.CharField(
        max_length=20,
        choices=BillStatus.choices,
        default=BillStatus.UNPAID,
        db_index=True,
    )
    attachment = models.FileField(
        upload_to="bills/",
        null=True,
        blank=True,
        help_text=_("Upload of physical supplier tax invoice or bill receipt"),
    )
    notes = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="created_bills",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-bill_date", "-created_at"]
        verbose_name = _("Bill")
        verbose_name_plural = _("Bills")

    def __str__(self):
        vendor = self.supplier.name if self.supplier else self.vendor_name
        return f"{self.bill_number} - {vendor}: {self.total_amount} AED ({self.get_status_display()})"

    @property
    def paid_amount(self) -> Decimal:
        """Total confirmed payments made against this bill."""
        val = self.payments.filter(
            status=PaymentStatus.CONFIRMED
        ).aggregate(total=models.Sum("amount"))["total"]
        return val or Decimal("0.00")

    @property
    def outstanding_amount(self) -> Decimal:
        """Remaining unpaid balance on this bill."""
        if self.status == BillStatus.CANCELLED:
            return Decimal("0.00")
        return max(Decimal("0.00"), self.total_amount - self.paid_amount)

    @property
    def is_overdue(self) -> bool:
        """Returns True if bill is unpaid/partially paid and past due date."""
        if self.status in [BillStatus.PAID, BillStatus.CANCELLED]:
            return False
        if self.due_date and self.due_date < timezone.localdate():
            return True
        return False


class BillPayment(models.Model):
    """
    Payment made against a vendor bill (full or partial payment).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payment_number = models.CharField(max_length=50, unique=True, db_index=True)
    bill = models.ForeignKey(
        Bill,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    payment_date = models.DateField(default=timezone.localdate)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        help_text=_("Amount paid in AED"),
    )
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.BANK_TRANSFER,
    )
    reference_number = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text=_("Cheque number, bank transfer reference, or transaction slip"),
    )
    notes = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.CONFIRMED,
        db_index=True,
    )
    paid_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="bill_payments",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-payment_date", "-created_at"]
        verbose_name = _("Bill Payment")
        verbose_name_plural = _("Bill Payments")

    def __str__(self):
        return f"{self.payment_number} -> {self.bill.bill_number}: {self.amount} AED ({self.get_payment_method_display()})"


# ===========================================================================
# Dynamic Country of Origin, Origin Supplier & Origin Egg Stock Module
# (Completely independent of sales Product catalogue and Salesman inventory)
# ===========================================================================
def _normalize_name(value: str) -> str:
    """Collapse internal whitespace and strip outer spaces for consistent name checks."""
    return " ".join((value or "").split())


class CountryOfOrigin(models.Model):
    """
    Dynamically managed Country of Origin (e.g., Turkey, India, etc.).
    No countries are hardcoded; authorized users can add, edit, activate, or deactivate countries.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120, db_index=True)
    code = models.CharField(max_length=16, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="created_origin_countries",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("Country of Origin")
        verbose_name_plural = _("Countries of Origin")
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="uniq_origin_country_name_ci",
            ),
            models.UniqueConstraint(
                Lower("code"),
                condition=~models.Q(code=""),
                name="uniq_origin_country_code_ci",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.code})" if self.code else self.name

    @property
    def has_history(self):
        return self.suppliers.exists() or self.stock_receipts.exists()

    def clean(self):
        self.name = _normalize_name(self.name)
        self.code = _normalize_name(self.code).upper()
        if not self.name:
            raise ValidationError({"name": _("Country name is required.")})

        dup_name = CountryOfOrigin.objects.filter(name__iexact=self.name)
        if self.pk:
            dup_name = dup_name.exclude(pk=self.pk)
        if dup_name.exists():
            raise ValidationError({"name": _(f"Country '{self.name}' already exists.")})

        if self.code:
            dup_code = CountryOfOrigin.objects.filter(code__iexact=self.code)
            if self.pk:
                dup_code = dup_code.exclude(pk=self.pk)
            if dup_code.exists():
                raise ValidationError({"code": _(f"Country code '{self.code}' already exists.")})

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs:
            self.name = _normalize_name(self.name)
            self.code = _normalize_name(self.code).upper()
        super().save(*args, **kwargs)


class OriginSupplier(models.Model):
    """
    Supplier linked to a Country of Origin.
    Each country can have multiple suppliers, managed and deactivated independently.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    country = models.ForeignKey(
        CountryOfOrigin,
        on_delete=models.PROTECT,
        related_name="suppliers",
    )
    linked_supplier = models.ForeignKey(
        Supplier,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="linked_origin_suppliers",
        help_text=_("Optional link to an existing procurement/AP Supplier record"),
    )
    supplier_code = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    name = models.CharField(max_length=255, db_index=True)
    contact_person = models.CharField(max_length=255, blank=True, default="")
    phone = models.CharField(max_length=50, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    address = models.TextField(blank=True, default="")
    notes = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="created_origin_suppliers",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["country__name", "name"]
        verbose_name = _("Origin Supplier")
        verbose_name_plural = _("Origin Suppliers")
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="uniq_origin_supplier_name_ci",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.country.name})"

    @property
    def has_history(self):
        return self.stock_receipts.exists()

    def clean(self):
        self.name = _normalize_name(self.name)
        if not self.name:
            raise ValidationError({"name": _("Supplier name is required.")})

        dup_name = OriginSupplier.objects.filter(name__iexact=self.name)
        if self.pk:
            dup_name = dup_name.exclude(pk=self.pk)
        if dup_name.exists():
            raise ValidationError({"name": _(f"Supplier '{self.name}' already exists.")})

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs:
            self.name = _normalize_name(self.name)
            if not self.supplier_code:
                prefix = "OSUP-"
                existing_nums = []
                for code in OriginSupplier.objects.filter(supplier_code__startswith=prefix).values_list(
                    "supplier_code", flat=True
                ):
                    tail = code[len(prefix):]
                    if tail.isdigit():
                        existing_nums.append(int(tail))
                next_num = (max(existing_nums) + 1) if existing_nums else 1
                self.supplier_code = f"{prefix}{next_num:04d}"
        super().save(*args, **kwargs)


class OriginEggGrade(models.Model):
    """
    Dynamically configurable Egg Size / Grade for Country of Origin intake.
    Allows future sizes or grades to be configured without hardcoding them.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, db_index=True)
    code = models.CharField(max_length=30, blank=True, default="")
    description = models.TextField(blank=True, default="")
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="created_origin_egg_grades",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name = _("Origin Egg Size / Grade")
        verbose_name_plural = _("Origin Egg Sizes / Grades")
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="uniq_origin_egg_grade_name_ci",
            ),
            models.UniqueConstraint(
                Lower("code"),
                condition=~models.Q(code=""),
                name="uniq_origin_egg_grade_code_ci",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.code})" if self.code else self.name

    @property
    def has_history(self):
        return self.stock_receipts.exists()

    def clean(self):
        self.name = _normalize_name(self.name)
        self.code = _normalize_name(self.code).upper()
        if not self.name:
            raise ValidationError({"name": _("Egg size / grade name is required.")})

        dup_name = OriginEggGrade.objects.filter(name__iexact=self.name)
        if self.pk:
            dup_name = dup_name.exclude(pk=self.pk)
        if dup_name.exists():
            raise ValidationError({"name": _(f"Egg size / grade '{self.name}' already exists.")})

        if self.code:
            dup_code = OriginEggGrade.objects.filter(code__iexact=self.code)
            if self.pk:
                dup_code = dup_code.exclude(pk=self.pk)
            if dup_code.exists():
                raise ValidationError({"code": _(f"Egg size / grade code '{self.code}' already exists.")})

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs:
            self.name = _normalize_name(self.name)
            self.code = _normalize_name(self.code).upper()
        super().save(*args, **kwargs)


class OriginBrandProduct(models.Model):
    """
    Configurable Egg Brand / Product references available for Origin Shipment records.
    Optionally links to a sales Product as a descriptive reference, while remaining
    completely independent from sales inventory, StockMovement, and pricing.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, db_index=True)
    code = models.CharField(max_length=50, blank=True, default="")
    brand = models.CharField(max_length=150, blank=True, default="")
    catalog_product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="origin_brand_references",
        help_text=_("Optional descriptive link to an existing sales catalogue product (no stock coupling)"),
    )
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="created_origin_brand_products",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("Origin Brand / Product")
        verbose_name_plural = _("Origin Brands / Products")
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="uniq_origin_brand_product_name_ci",
            ),
            models.UniqueConstraint(
                Lower("code"),
                condition=~models.Q(code=""),
                name="uniq_origin_brand_product_code_ci",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.code})" if self.code else self.name

    @property
    def has_history(self):
        return self.stock_receipts.exists()

    def clean(self):
        self.name = _normalize_name(self.name)
        self.code = _normalize_name(self.code).upper()
        self.brand = _normalize_name(self.brand)
        if not self.name:
            raise ValidationError({"name": _("Brand / product name is required.")})

        dup_name = OriginBrandProduct.objects.filter(name__iexact=self.name)
        if self.pk:
            dup_name = dup_name.exclude(pk=self.pk)
        if dup_name.exists():
            raise ValidationError({"name": _(f"Egg brand / product '{self.name}' already exists.")})

        if self.code:
            dup_code = OriginBrandProduct.objects.filter(code__iexact=self.code)
            if self.pk:
                dup_code = dup_code.exclude(pk=self.pk)
            if dup_code.exists():
                raise ValidationError({"code": _(f"Brand / product code '{self.code}' already exists.")})

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs:
            self.name = _normalize_name(self.name)
            self.code = _normalize_name(self.code).upper()
            self.brand = _normalize_name(self.brand)
        super().save(*args, **kwargs)


class OriginPackagingUnit(models.Model):
    """
    Configurable packaging units for Origin Stock intake (initially PIECE=1, BOX=12, TRAY=30, CARTON=360).
    Independent of the sales PackagingUnit enum so future units can be added/edited/deactivated.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=60, db_index=True)
    eggs_per_unit = models.PositiveIntegerField(
        help_text=_("Number of individual eggs contained in one unit"),
    )
    description = models.CharField(max_length=255, blank=True, default="")
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="created_origin_packaging_units",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "eggs_per_unit", "name"]
        verbose_name = _("Origin Packaging Unit")
        verbose_name_plural = _("Origin Packaging Units")
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="uniq_origin_packaging_unit_name_ci",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.eggs_per_unit} eggs)"

    @property
    def has_history(self):
        return self.stock_receipts.exists()

    def clean(self):
        self.name = _normalize_name(self.name).upper()
        if not self.name:
            raise ValidationError({"name": _("Packaging unit name is required.")})
        if self.eggs_per_unit is None or int(self.eggs_per_unit) <= 0:
            raise ValidationError({"eggs_per_unit": _("Eggs per unit must be greater than zero.")})

        dup_name = OriginPackagingUnit.objects.filter(name__iexact=self.name)
        if self.pk:
            dup_name = dup_name.exclude(pk=self.pk)
        if dup_name.exists():
            raise ValidationError({"name": _(f"Packaging unit '{self.name}' already exists.")})

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs:
            self.name = _normalize_name(self.name).upper()
        super().save(*args, **kwargs)


class OriginStockReceipt(models.Model):
    """
    Origin stock shipment receipt record by Warehouse, Country, Supplier, Brand/Product, and Egg Size/Grade.
    Original received quantities (`quantity`, `base_quantity`) are never silently overwritten;
    edits and reversals update `adjusted_eggs` and log auditable entries in OriginStockAdjustment.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    receipt_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="origin_stock_receipts",
        help_text=_("Target warehouse reference for this origin stock record"),
    )
    country = models.ForeignKey(
        CountryOfOrigin,
        on_delete=models.PROTECT,
        related_name="stock_receipts",
    )
    supplier = models.ForeignKey(
        OriginSupplier,
        on_delete=models.PROTECT,
        related_name="stock_receipts",
    )
    brand_product = models.ForeignKey(
        OriginBrandProduct,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_receipts",
        help_text=_("Descriptive egg brand / product reference"),
    )
    egg_grade = models.ForeignKey(
        OriginEggGrade,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_receipts",
    )
    packaging_unit = models.ForeignKey(
        OriginPackagingUnit,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_receipts",
    )
    quantity = models.PositiveIntegerField(
        help_text=_("Originally entered quantity in the chosen intake unit"),
    )
    unit_label = models.CharField(
        max_length=30,
        default="EGGS",
        help_text=_("Original intake unit label (e.g. PIECE, BOX, TRAY, CARTON)"),
    )
    eggs_per_unit = models.PositiveIntegerField(
        default=1,
        help_text=_("Individual eggs per unit at original receipt"),
    )
    base_quantity = models.PositiveIntegerField(
        help_text=_("Original received quantity in individual eggs (never silently overwritten)"),
    )
    adjusted_eggs = models.IntegerField(
        default=0,
        help_text=_("Net adjustment delta in individual eggs from auditable edits/reversals"),
    )
    current_unit_quantity = models.PositiveIntegerField(
        default=0,
        help_text=_("Current unit quantity after edits/reversals"),
    )
    current_unit_label = models.CharField(
        max_length=30,
        blank=True,
        default="",
        help_text=_("Current packaging unit label after edits"),
    )
    current_eggs_per_unit = models.PositiveIntegerField(
        default=1,
        help_text=_("Current eggs per unit after edits"),
    )
    receipt_date = models.DateField(default=timezone.localdate, db_index=True)
    expiry_date = models.DateField(null=True, blank=True, db_index=True)
    batch_reference = models.CharField(
        max_length=120,
        db_index=True,
        help_text=_("Batch number or supplier delivery reference"),
    )
    po_invoice_reference = models.CharField(
        max_length=120,
        blank=True,
        default="",
        db_index=True,
        help_text=_("Optional supplier PO or invoice reference"),
    )
    notes = models.TextField(blank=True, default="")
    is_reversed = models.BooleanField(default=False, db_index=True)
    reversed_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reversed_origin_receipts",
    )
    reversed_at = models.DateTimeField(null=True, blank=True)
    idempotency_key = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        unique=True,
        db_index=True,
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="created_origin_receipts",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-receipt_date", "-created_at"]
        verbose_name = _("Origin Stock Receipt")
        verbose_name_plural = _("Origin Stock Receipts")
        constraints = [
            models.UniqueConstraint(
                fields=["supplier", "batch_reference"],
                condition=models.Q(is_reversed=False),
                name="uniq_active_origin_receipt_supplier_batch",
            ),
        ]

    def __str__(self):
        grade_name = self.egg_grade.name if self.egg_grade_id else "Raw Bulk"
        return (
            f"{self.receipt_number} | {self.country.name} / {self.supplier.name} / "
            f"{grade_name}: {self.remaining_eggs} eggs"
        )

    @property
    def current_eggs(self) -> int:
        return max(0, int(self.base_quantity) + int(self.adjusted_eggs))

    @property
    def consumed_eggs(self) -> int:
        """Total raw eggs consumed across non-reversed production batches."""
        val = self.production_consumptions.filter(is_reversed=False).aggregate(
            total=models.Sum("eggs_consumed")
        )["total"]
        return int(val or 0)

    @property
    def remaining_eggs(self) -> int:
        """Remaining raw eggs available for production (never negative)."""
        if self.is_reversed:
            return 0
        return max(0, int(self.base_quantity) + int(self.adjusted_eggs) - self.consumed_eggs)

    def clean(self):
        self.batch_reference = _normalize_name(self.batch_reference)
        self.po_invoice_reference = _normalize_name(self.po_invoice_reference)
        if not self.batch_reference:
            raise ValidationError({"batch_reference": _("Batch number is required.")})
        if self.quantity is None or self.quantity <= 0:
            raise ValidationError({"quantity": _("Quantity must be greater than zero.")})
        if self.eggs_per_unit is None or self.eggs_per_unit <= 0:
            raise ValidationError({"eggs_per_unit": _("Eggs per unit must be greater than zero.")})
        if self.supplier_id and self.country_id and self.supplier.country_id != self.country_id:
            raise ValidationError(
                {"supplier": _("Selected supplier does not belong to the selected country of origin.")}
            )
        if self._state.adding:
            self.base_quantity = int(self.quantity) * int(self.eggs_per_unit)

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs:
            self.batch_reference = _normalize_name(self.batch_reference)
            self.po_invoice_reference = _normalize_name(self.po_invoice_reference)
            self.unit_label = _normalize_name(self.unit_label or "EGGS").upper()
            if self._state.adding:
                self.base_quantity = int(self.quantity) * int(self.eggs_per_unit or 1)
                if not self.current_unit_label:
                    self.current_unit_label = self.unit_label
                if not self.current_eggs_per_unit:
                    self.current_eggs_per_unit = int(self.eggs_per_unit or 1)
                if not self.current_unit_quantity:
                    self.current_unit_quantity = int(self.quantity)
        if not self.receipt_number:
            from .reference_service import generate_reference_number
            self.receipt_number = generate_reference_number("OREC", OriginStockReceipt, "receipt_number", tx_date=self.receipt_date)
        super().save(*args, **kwargs)


class OriginStockAdjustmentType(models.TextChoices):
    CORRECTION = "CORRECTION", _("Shipment Edit / Quantity Correction")
    REVERSAL = "REVERSAL", _("Shipment Reversal")
    METADATA_EDIT = "METADATA_EDIT", _("Shipment Metadata Correction")


class OriginStockAdjustment(models.Model):
    """
    Immutable audit trail entry for every edit, quantity correction, or reversal
    on an OriginStockReceipt. Never silently overwrites stock balances.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    receipt = models.ForeignKey(
        OriginStockReceipt,
        on_delete=models.PROTECT,
        related_name="adjustments",
    )
    adjustment_type = models.CharField(
        max_length=20,
        choices=OriginStockAdjustmentType.choices,
        default=OriginStockAdjustmentType.CORRECTION,
    )
    previous_quantity = models.IntegerField(
        help_text=_("Previous effective quantity in individual eggs"),
    )
    new_quantity = models.IntegerField(
        help_text=_("New effective quantity in individual eggs"),
    )
    delta_quantity = models.IntegerField(
        help_text=_("Signed change in individual eggs (new_quantity - previous_quantity)"),
    )
    previous_display = models.CharField(max_length=120, blank=True, default="")
    new_display = models.CharField(max_length=120, blank=True, default="")
    reason = models.TextField(help_text=_("Mandatory audit reason for the edit/correction/reversal"))
    changes_summary = models.JSONField(default=dict, blank=True)
    adjusted_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="origin_stock_adjustments",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Origin Stock Adjustment")
        verbose_name_plural = _("Origin Stock Adjustments")

    def __str__(self):
        return (
            f"[{self.adjustment_type}] {self.receipt.receipt_number}: "
            f"{self.previous_quantity} -> {self.new_quantity} eggs ({self.delta_quantity:+d})"
        )


# ===========================================================================
# Stage 1: Connected Inventory Production & Raw-to-Finished Traceability
# ===========================================================================
class ProductionStatus(models.TextChoices):
    COMPLETED = "COMPLETED", _("Completed")
    REVERSED = "REVERSED", _("Reversed")


class ProductionDestinationType(models.TextChoices):
    WAREHOUSE = "WAREHOUSE", _("Sales Warehouse")
    SALESMAN = "SALESMAN", _("Directly to Salesman / Van")


class ProductionBatch(models.Model):
    """
    Production / packing run converting raw supplier egg batches into
    traceable finished catalogue products in warehouse inventory.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    production_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="production_batches",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="production_batches",
    )
    packaging_unit = models.ForeignKey(
        PackagingUnit,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="production_batches",
    )
    quantity_produced = models.PositiveIntegerField(
        help_text=_("Finished product quantity produced in packs/units"),
    )
    eggs_per_pack = models.PositiveIntegerField(
        help_text=_("Configured eggs per finished pack used to calculate required raw eggs"),
    )
    total_eggs_required = models.PositiveIntegerField(
        help_text=_("Total raw eggs required and consumed (quantity_produced * eggs_per_pack)"),
    )
    production_date = models.DateField(default=timezone.localdate, db_index=True)
    expiry_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=ProductionStatus.choices,
        default=ProductionStatus.COMPLETED,
        db_index=True,
    )
    destination_type = models.CharField(
        max_length=20,
        choices=ProductionDestinationType.choices,
        default=ProductionDestinationType.WAREHOUSE,
        db_index=True,
    )
    destination_salesman = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="direct_production_batches",
        help_text=_("Target salesman when production is allocated directly to a van"),
    )
    notes = models.TextField(blank=True, default="")
    idempotency_key = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Client idempotency key to prevent duplicate production runs"),
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="created_production_batches",
    )
    reversed_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reversed_production_batches",
    )
    reversed_at = models.DateTimeField(null=True, blank=True)
    reversal_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-production_date", "-created_at"]
        verbose_name = _("Production Batch")
        verbose_name_plural = _("Production Batches")

    def __str__(self):
        return f"{self.production_number or 'PRD-NEW'} - {self.product.name} ({self.quantity_produced} x {self.eggs_per_pack} eggs)"

    def clean(self):
        super().clean()
        if self.quantity_produced is None or int(self.quantity_produced) <= 0:
            raise ValidationError({"quantity_produced": _("Production quantity must be greater than zero.")})
        if self.eggs_per_pack is None or int(self.eggs_per_pack) <= 0:
            raise ValidationError({"eggs_per_pack": _("Eggs per pack must be greater than zero.")})
        expected_total = int(self.quantity_produced) * int(self.eggs_per_pack)
        if self.total_eggs_required is None or int(self.total_eggs_required) != expected_total:
            raise ValidationError(
                {"total_eggs_required": _(f"Total eggs required must equal {expected_total}.")}
            )

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs and not self.production_number:
            from .reference_service import generate_reference_number
            self.production_number = generate_reference_number("PRD", ProductionBatch, "production_number", tx_date=self.production_date)
        super().save(*args, **kwargs)


class ProductionConsumption(models.Model):
    """
    Links a ProductionBatch to the exact raw-egg supplier batch(es) consumed,
    preserving each supplier and country of origin separately.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    production_batch = models.ForeignKey(
        ProductionBatch,
        on_delete=models.CASCADE,
        related_name="consumptions",
    )
    source_receipt = models.ForeignKey(
        OriginStockReceipt,
        on_delete=models.PROTECT,
        related_name="production_consumptions",
    )
    country_of_origin = models.ForeignKey(
        CountryOfOrigin,
        on_delete=models.PROTECT,
        related_name="production_consumptions",
    )
    origin_supplier = models.ForeignKey(
        OriginSupplier,
        on_delete=models.PROTECT,
        related_name="production_consumptions",
    )
    raw_batch_reference = models.CharField(max_length=120, db_index=True)
    eggs_consumed = models.PositiveIntegerField(
        help_text=_("Exact number of raw eggs consumed from this supplier batch"),
    )
    is_reversed = models.BooleanField(default=False, db_index=True)
    reversed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        unique_together = ("production_batch", "source_receipt")
        verbose_name = _("Production Consumption")
        verbose_name_plural = _("Production Consumptions")

    def __str__(self):
        return (
            f"{self.production_batch.production_number} <- "
            f"{self.origin_supplier.name} [{self.raw_batch_reference}]: {self.eggs_consumed} eggs"
        )

    def clean(self):
        super().clean()
        if self.eggs_consumed is None or int(self.eggs_consumed) <= 0:
            raise ValidationError({"eggs_consumed": _("Eggs consumed must be greater than zero.")})
        if self.source_receipt_id:
            if self.origin_supplier_id and self.source_receipt.supplier_id != self.origin_supplier_id:
                raise ValidationError({"origin_supplier": _("Supplier must match source receipt supplier.")})
            if self.country_of_origin_id and self.source_receipt.country_id != self.country_of_origin_id:
                raise ValidationError({"country_of_origin": _("Country must match source receipt country.")})


class ReferenceSequence(models.Model):
    """
    Atomic sequence counter per (prefix, YYYYMMDD) in Asia/Dubai timezone.
    Guarantees unique reference numbers under concurrency and prevents reuse
    after deletions or cancellations.
    """

    id = models.BigAutoField(primary_key=True)
    prefix = models.CharField(max_length=20)
    date_key = models.CharField(max_length=8)
    last_number = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["prefix", "date_key"],
                name="unique_reference_sequence_prefix_date",
            )
        ]
        verbose_name = _("Reference Sequence")
        verbose_name_plural = _("Reference Sequences")

    def __str__(self):
        return f"{self.prefix}-{self.date_key}: {self.last_number}"


class CustomerReturnStatus(models.TextChoices):
    PENDING_VERIFICATION = "PENDING_VERIFICATION", _("Pending Physical Verification")
    PENDING_APPROVAL = "PENDING_APPROVAL", _("Waiting for Owner Approval")
    APPROVED = "APPROVED", _("Approved & Credited")
    REJECTED = "REJECTED", _("Rejected")
    REVERSED = "REVERSED", _("Reversed")


class CustomerReturn(models.Model):
    """
    Customer Sales Return & Credit Note linked to an original Invoice and Customer.
    Separate from VanReturn (Van -> Warehouse unsold stock).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    return_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    credit_note_number = models.CharField(max_length=50, unique=True, null=True, blank=True)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="customer_returns",
    )
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="customer_returns",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="customer_returns",
    )
    status = models.CharField(
        max_length=24,
        choices=CustomerReturnStatus.choices,
        default=CustomerReturnStatus.PENDING_VERIFICATION,
        db_index=True,
    )
    reason = models.TextField()
    notes = models.TextField(blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")
    reversal_reason = models.TextField(blank=True, default="")
    idempotency_key = models.CharField(max_length=120, unique=True, null=True, blank=True)

    credit_subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    credit_tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    credit_total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    applied_to_invoice_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    excess_credit_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="created_customer_returns",
    )
    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_customer_returns",
    )
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_customer_returns",
    )
    rejected_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="rejected_customer_returns",
    )
    reversed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reversed_customer_returns",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    rejected_at = models.DateTimeField(null=True, blank=True)
    reversed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Customer Return")
        verbose_name_plural = _("Customer Returns")

    @property
    def remaining_unapplied_credit(self) -> Decimal:
        if self.status != CustomerReturnStatus.APPROVED:
            return Decimal("0.00")
        from django.db.models import Sum
        allocated = self.credit_allocations.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        refunded = self.credit_refunds.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        return max(Decimal("0.00"), self.excess_credit_amount - allocated - refunded)

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs and not self.return_number:
            from .reference_service import generate_reference_number
            self.return_number = generate_reference_number("CRET", CustomerReturn, "return_number")
        super().save(*args, **kwargs)


class CustomerReturnItem(models.Model):
    """Line item for CustomerReturn linking back to InvoiceItem."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer_return = models.ForeignKey(
        CustomerReturn,
        on_delete=models.CASCADE,
        related_name="items",
    )
    invoice_item = models.ForeignKey(
        InvoiceItem,
        on_delete=models.PROTECT,
        related_name="customer_return_items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="customer_return_items",
    )
    batch = models.ForeignKey(
        StockBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    packaging_unit = models.ForeignKey(
        PackagingUnit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    good_quantity = models.PositiveIntegerField(default=0)
    damaged_quantity = models.PositiveIntegerField(default=0)
    good_base_quantity = models.PositiveIntegerField(default=0)
    damaged_base_quantity = models.PositiveIntegerField(default=0)

    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("5.00"))
    line_credit_subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    line_credit_tax = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    line_credit_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    good_movement = models.ForeignKey(
        StockMovement,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customer_return_good_items",
    )
    damaged_movement = models.ForeignKey(
        StockMovement,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customer_return_damaged_items",
    )
    damage_record = models.ForeignKey(
        DamageRecord,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customer_return_items",
    )


class CustomerReturnAuditLog(models.Model):
    """Immutable audit log for CustomerReturn & CreditNote actions."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer_return = models.ForeignKey(
        CustomerReturn,
        on_delete=models.CASCADE,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=40)
    actor = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="customer_return_audit_logs",
    )
    notes = models.TextField(blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class CustomerCreditAllocation(models.Model):
    """Allocates unapplied excess customer credit from a CustomerReturn to another Invoice."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer_return = models.ForeignKey(
        CustomerReturn,
        on_delete=models.PROTECT,
        related_name="credit_allocations",
    )
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="credit_allocations",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    notes = models.TextField(blank=True, default="")
    idempotency_key = models.CharField(max_length=120, unique=True, null=True, blank=True)
    allocated_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="customer_credit_allocations",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class CustomerCreditRefund(models.Model):
    """Records an authorised refund payout of unapplied customer credit."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    refund_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True)
    customer_return = models.ForeignKey(
        CustomerReturn,
        on_delete=models.PROTECT,
        related_name="credit_refunds",
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="credit_refunds",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH,
    )
    refund_date = models.DateField(default=timezone.localdate)
    reference_number = models.CharField(max_length=100, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    idempotency_key = models.CharField(max_length=120, unique=True, null=True, blank=True)
    refunded_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="customer_credit_refunds",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if "update_fields" not in kwargs and not self.refund_number:
            from .reference_service import generate_reference_number
            self.refund_number = generate_reference_number("REF", CustomerCreditRefund, "refund_number")
        super().save(*args, **kwargs)







