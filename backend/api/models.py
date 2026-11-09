"""
Database models for Jadeed Al Jazeera CRM — Day 2.

Defines the custom User model with Role-Based Access Control (RBAC).
"""

from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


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
