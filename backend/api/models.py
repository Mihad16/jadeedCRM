"""
Database models for Jadeed Al Jazeera CRM — Day 1, Day 2 & Day 3.

Defines:
  - Custom User model with RBAC (Day 2)
  - Customer & Supplier models (Day 3)
  - Product, PackagingUnit & ProductPrice models (Day 3)
"""

import uuid
from decimal import Decimal
from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.db import models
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
    address = models.TextField(blank=True, default="")
    area = models.CharField(
        max_length=150,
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
        return False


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
    address = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("Supplier")
        verbose_name_plural = _("Suppliers")

    def __str__(self):
        return f"{self.supplier_code} - {self.name}"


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
