from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _
from .models import (
    CountryOfOrigin,
    Customer,
    DamageRecord,
    OriginBrandProduct,
    OriginEggGrade,
    OriginPackagingUnit,
    OriginStockAdjustment,
    OriginStockReceipt,
    OriginSupplier,
    PackagingUnit,
    Product,
    ProductPrice,
    ProductionBatch,
    ProductionConsumption,
    StockBatch,
    StockLocation,
    StockMovement,
    StockReturnRequest,
    Supplier,
    User,
    Warehouse,
    SalesOrder,
    SalesOrderItem,
    Delivery,
    DeliveryItem,
    Invoice,
    InvoiceItem,
    CashHandover,
    DailyClosing,
    DailyClosingStockItem,
    Expense,
    Payment,
    PaymentAllocation,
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


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ("name", "location", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "location")


@admin.register(StockLocation)
class StockLocationAdmin(admin.ModelAdmin):
    list_display = ("name", "location_type", "warehouse", "salesman", "is_active")
    list_filter = ("location_type", "is_active")
    search_fields = ("name",)


@admin.register(StockBatch)
class StockBatchAdmin(admin.ModelAdmin):
    list_display = ("batch_number", "product", "warehouse", "received_date", "expiry_date")
    list_filter = ("warehouse", "product", "received_date")
    search_fields = ("batch_number", "product__name", "warehouse__name")


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "movement_type",
        "product",
        "quantity",
        "packaging_unit",
        "base_quantity",
        "source_location",
        "destination_location",
        "created_by",
        "created_at",
    )
    list_filter = ("movement_type", "product", "created_at")
    search_fields = ("reference_number", "product__name", "notes")
    readonly_fields = [f.name for f in StockMovement._meta.fields]


@admin.register(StockReturnRequest)
class StockReturnRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "salesman", "warehouse", "product", "quantity", "status", "created_at")
    list_filter = ("status", "warehouse", "salesman")
    search_fields = ("reason", "salesman__email", "product__name")


@admin.register(DamageRecord)
class DamageRecordAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "location", "quantity", "base_quantity", "reason", "reported_by", "created_at")
    list_filter = ("product", "location", "created_at")
    search_fields = ("reason", "notes", "product__name")


class SalesOrderItemInline(admin.TabularInline):
    model = SalesOrderItem
    extra = 0
    readonly_fields = [f.name for f in SalesOrderItem._meta.fields]


@admin.register(SalesOrder)
class SalesOrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "customer", "salesman", "sales_type", "order_date", "status", "total_amount", "created_at")
    list_filter = ("status", "sales_type", "order_date")
    search_fields = ("order_number", "customer__name", "salesman__first_name", "salesman__last_name")
    inlines = [SalesOrderItemInline]


class DeliveryItemInline(admin.TabularInline):
    model = DeliveryItem
    extra = 0
    readonly_fields = [f.name for f in DeliveryItem._meta.fields]


@admin.register(Delivery)
class DeliveryAdmin(admin.ModelAdmin):
    list_display = ("delivery_number", "order", "salesman", "warehouse", "delivery_date", "status", "created_at")
    list_filter = ("status", "delivery_date", "warehouse")
    search_fields = ("delivery_number", "order__order_number", "salesman__first_name")
    inlines = [DeliveryItemInline]


class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0
    readonly_fields = [f.name for f in InvoiceItem._meta.fields]


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "customer", "sales_order", "invoice_date", "total_amount", "status", "created_at")
    list_filter = ("status", "invoice_date")
    search_fields = ("invoice_number", "customer__name", "sales_order__order_number")
    inlines = [InvoiceItemInline]


class PaymentAllocationInline(admin.TabularInline):
    model = PaymentAllocation
    extra = 0
    readonly_fields = [f.name for f in PaymentAllocation._meta.fields]


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("payment_number", "customer", "received_by", "amount", "payment_method", "payment_date", "status", "created_at")
    list_filter = ("status", "payment_method", "payment_date")
    search_fields = ("payment_number", "customer__name", "reference_number")
    inlines = [PaymentAllocationInline]


@admin.register(CashHandover)
class CashHandoverAdmin(admin.ModelAdmin):
    list_display = ("handover_number", "salesman", "received_by", "handover_date", "expected_cash", "actual_cash", "difference", "status", "created_at")
    list_filter = ("status", "handover_date")
    search_fields = ("handover_number", "salesman__first_name", "salesman__last_name")


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("expense_number", "category", "amount", "payment_method", "expense_date", "recorded_by", "approved_by", "status", "created_at")
    list_filter = ("category", "status", "payment_method", "expense_date")
    search_fields = ("expense_number", "description", "receipt_reference")


class DailyClosingStockItemInline(admin.TabularInline):
    model = DailyClosingStockItem
    extra = 0
    readonly_fields = [f.name for f in DailyClosingStockItem._meta.fields]


@admin.register(DailyClosing)
class DailyClosingAdmin(admin.ModelAdmin):
    list_display = (
        "closing_number",
        "salesman",
        "closing_date",
        "total_sales",
        "cash_collected",
        "expected_cash",
        "actual_cash_handed_over",
        "cash_difference",
        "stock_sold",
        "status",
        "submitted_at",
        "reviewed_by",
    )
    list_filter = ("status", "closing_date")
    search_fields = ("closing_number", "salesman__first_name", "salesman__last_name", "salesman__email")
    inlines = [DailyClosingStockItemInline]


@admin.register(CountryOfOrigin)
class CountryOfOriginAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "code")
    ordering = ("name",)


@admin.register(OriginSupplier)
class OriginSupplierAdmin(admin.ModelAdmin):
    list_display = ("supplier_code", "name", "country", "contact_person", "phone", "is_active")
    list_filter = ("is_active", "country")
    search_fields = ("supplier_code", "name", "country__name", "phone")
    ordering = ("country__name", "name")


@admin.register(OriginEggGrade)
class OriginEggGradeAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "sort_order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "code")
    ordering = ("sort_order", "name")


@admin.register(OriginBrandProduct)
class OriginBrandProductAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "brand", "catalog_product", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "code", "brand")
    ordering = ("name",)


@admin.register(OriginPackagingUnit)
class OriginPackagingUnitAdmin(admin.ModelAdmin):
    list_display = ("name", "eggs_per_unit", "sort_order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "description")
    ordering = ("sort_order", "eggs_per_unit")


@admin.register(OriginStockReceipt)
class OriginStockReceiptAdmin(admin.ModelAdmin):
    list_display = (
        "receipt_number",
        "warehouse",
        "country",
        "supplier",
        "brand_product",
        "egg_grade",
        "quantity",
        "unit_label",
        "base_quantity",
        "adjusted_eggs",
        "receipt_date",
        "expiry_date",
        "batch_reference",
        "is_reversed",
        "created_at",
    )
    list_filter = ("warehouse", "country", "supplier", "brand_product", "egg_grade", "is_reversed", "receipt_date")
    search_fields = ("receipt_number", "batch_reference", "po_invoice_reference", "country__name", "supplier__name")
    readonly_fields = [f.name for f in OriginStockReceipt._meta.fields]


@admin.register(OriginStockAdjustment)
class OriginStockAdjustmentAdmin(admin.ModelAdmin):
    list_display = (
        "receipt",
        "adjustment_type",
        "previous_quantity",
        "new_quantity",
        "delta_quantity",
        "adjusted_by",
        "created_at",
    )
    list_filter = ("adjustment_type", "created_at")
    search_fields = ("receipt__receipt_number", "reason")
    readonly_fields = [f.name for f in OriginStockAdjustment._meta.fields]


class ProductionConsumptionInline(admin.TabularInline):
    model = ProductionConsumption
    extra = 0
    readonly_fields = [f.name for f in ProductionConsumption._meta.fields]


@admin.register(ProductionBatch)
class ProductionBatchAdmin(admin.ModelAdmin):
    list_display = (
        "production_number",
        "warehouse",
        "product",
        "quantity_produced",
        "eggs_per_pack",
        "total_eggs_required",
        "production_date",
        "status",
        "created_by",
    )
    list_filter = ("status", "warehouse", "production_date")
    search_fields = ("production_number", "product__name", "notes")
    readonly_fields = [f.name for f in ProductionBatch._meta.fields]
    inlines = [ProductionConsumptionInline]


@admin.register(ProductionConsumption)
class ProductionConsumptionAdmin(admin.ModelAdmin):
    list_display = (
        "production_batch",
        "source_receipt",
        "origin_supplier",
        "country_of_origin",
        "raw_batch_reference",
        "eggs_consumed",
        "is_reversed",
        "created_at",
    )
    list_filter = ("is_reversed", "country_of_origin", "origin_supplier")
    search_fields = ("production_batch__production_number", "raw_batch_reference", "origin_supplier__name")
    readonly_fields = [f.name for f in ProductionConsumption._meta.fields]





