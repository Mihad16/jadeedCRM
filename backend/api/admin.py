from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _
from .models import (
    Customer,
    PackagingUnit,
    Product,
    ProductPrice,
    Supplier,
    User,
)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = (
        "customer_code",
        "name",
        "customer_type",
        "phone",
        "area",
        "credit_limit",
        "assigned_salesman",
        "is_active",
    )
    list_filter = ("customer_type", "is_active", "assigned_salesman")
    search_fields = ("customer_code", "name", "phone", "area", "contact_person")
    ordering = ("name",)


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = (
        "supplier_code",
        "name",
        "contact_person",
        "phone",
        "email",
        "is_active",
    )
    list_filter = ("is_active",)
    search_fields = ("supplier_code", "name", "phone", "contact_person")
    ordering = ("name",)


class ProductPriceInline(admin.TabularInline):
    model = ProductPrice
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "product_code",
        "name",
        "egg_type",
        "size",
        "brand",
        "is_active",
    )
    list_filter = ("egg_type", "size", "is_active")
    search_fields = ("product_code", "name", "brand")
    ordering = ("name",)
    inlines = [ProductPriceInline]


@admin.register(PackagingUnit)
class PackagingUnitAdmin(admin.ModelAdmin):
    list_display = ("name", "eggs_per_unit", "is_active")
    list_filter = ("is_active",)
    ordering = ("eggs_per_unit",)


@admin.register(ProductPrice)
class ProductPriceAdmin(admin.ModelAdmin):
    list_display = (
        "product",
        "packaging_unit",
        "selling_price",
        "purchase_price",
        "currency",
        "effective_from",
        "is_active",
    )
    list_filter = ("is_active", "packaging_unit", "currency")
    ordering = ("-effective_from", "product")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Admin configuration for custom User model."""

    list_display = (
        "email",
        "first_name",
        "last_name",
        "role",
        "is_active",
        "is_staff",
        "date_joined",
    )
    list_filter = ("role", "is_active", "is_staff")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            _("Personal info"),
            {"fields": ("first_name", "last_name", "phone_number")},
        ),
        (
            _("Role & Permissions"),
            {
                "fields": (
                    "role",
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        (_("Important dates"), {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "password1",
                    "password2",
                    "role",
                    "first_name",
                    "last_name",
                    "is_staff",
                    "is_active",
                ),
            },
        ),
    )
    search_fields = ("email", "first_name", "last_name")
    ordering = ("email",)

