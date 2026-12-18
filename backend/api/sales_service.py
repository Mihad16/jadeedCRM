"""
Sales, Order Execution, Delivery & Commercial Invoice Service for Jadeed Al Jazeera CRM — Day 5.

Implements:
  - Exact Decimal arithmetic for UAE VAT (5%) and discounts
  - Order-based sales workflow with manager approvals & warehouse prep
  - Atomic deliveries with double-entry stock deduction
  - Direct mobile van sales deducting exclusively from salesman stock
  - Frozen historical snapshots on invoices and lines
  - ReportLab professional PDF tax invoice generator
"""

from decimal import Decimal, ROUND_HALF_UP
import datetime
import hashlib
import io
from pathlib import Path
import uuid
from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import (
    CompanyTaxProfile,
    CountryOfOrigin,
    Customer,
    DailyClosing,
    DailyClosingStatus,
    Delivery,
    DeliveryItem,
    DeliveryStatus,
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
    SalesOrder,
    SalesOrderItem,
    SalesType,
    StockBatch,
    StockLocation,
    StockMovement,
    User,
    UserRole,
    Warehouse,
)
from .inventory_service import (
    calculate_base_quantity,
    get_available_stock,
    get_location_balance,
    get_location_batch_breakdown,
    resolve_unit_eggs_for_product,
)
from .pdf_service import NumberedCanvas, get_company_logo_flowable

# Default UAE VAT rate
DEFAULT_VAT_RATE = Decimal(getattr(settings, "DEFAULT_TAX_RATE", "5.00"))
ALLOWED_INVOICE_ATTACHMENT_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".webp"}
MAX_INVOICE_ATTACHMENT_BYTES = 10 * 1024 * 1024  # 10 MB


def get_company_tax_profile() -> dict:
    """
    Returns active company profile and TRN configuration.
    Prefers persisted CompanyTaxProfile when present, falling back to Django settings/.env.
    """
    profile = CompanyTaxProfile.objects.order_by("-updated_at").first()
    env_trn = getattr(settings, "COMPANY_TRN", "100234567800003")
    if profile:
        return {
            "company_name": profile.company_name or getattr(settings, "COMPANY_NAME", "Jadeed Al Jazeera Egg Trading LLC"),
            "company_address": profile.company_address or getattr(settings, "COMPANY_ADDRESS", "Al Aweer Fruit & Vegetable Market Zone C, Dubai, UAE"),
            "company_phone": profile.company_phone or getattr(settings, "COMPANY_PHONE", "+971 4 333 4567"),
            "company_email": profile.company_email or getattr(settings, "COMPANY_EMAIL", "sales@jadeedaljazeera.ae"),
            "company_trn": profile.company_trn or env_trn,
            "is_trn_verified": bool(profile.is_trn_verified),
            "default_tax_rate": getattr(settings, "DEFAULT_TAX_RATE", "5.00"),
            "currency": getattr(settings, "DEFAULT_CURRENCY", "AED"),
        }
    return {
        "company_name": getattr(settings, "COMPANY_NAME", "Jadeed Al Jazeera Egg Trading LLC"),
        "company_address": getattr(settings, "COMPANY_ADDRESS", "Al Aweer Fruit & Vegetable Market Zone C, Dubai, UAE"),
        "company_phone": getattr(settings, "COMPANY_PHONE", "+971 4 333 4567"),
        "company_email": getattr(settings, "COMPANY_EMAIL", "sales@jadeedaljazeera.ae"),
        "company_trn": env_trn,
        "is_trn_verified": False,
        "default_tax_rate": getattr(settings, "DEFAULT_TAX_RATE", "5.00"),
        "currency": getattr(settings, "DEFAULT_CURRENCY", "AED"),
    }


def update_company_tax_profile(data: dict, updated_by: User) -> dict:
    """Updates or creates the persisted CompanyTaxProfile for verified TRN & company info."""
    profile = CompanyTaxProfile.objects.order_by("-updated_at").first()
    defaults = get_company_tax_profile()
    if not profile:
        profile = CompanyTaxProfile(
            company_name=defaults["company_name"],
            company_address=defaults["company_address"],
            company_phone=defaults["company_phone"],
            company_email=defaults["company_email"],
            company_trn=defaults["company_trn"],
        )

    for field in ("company_name", "company_address", "company_phone", "company_email", "company_trn"):
        if field in data and data[field] is not None:
            setattr(profile, field, str(data[field]).strip())

    if "is_trn_verified" in data:
        profile.is_trn_verified = bool(data["is_trn_verified"])
    elif "company_trn" in data and str(data["company_trn"]).strip():
        profile.is_trn_verified = True

    profile.updated_by = updated_by
    profile.save()
    return get_company_tax_profile()


def validate_invoice_attachment(attachment) -> None:
    """Validates optional handwritten invoice photo/PDF attachment."""
    if not attachment:
        return
    ext = Path(getattr(attachment, "name", "") or "").suffix.lower()
    if ext not in ALLOWED_INVOICE_ATTACHMENT_EXTENSIONS:
        raise ValidationError(
            {
                "attachment": (
                    f"Unsupported file type '{ext or 'unknown'}'. "
                    "Allowed formats: PDF, JPG, JPEG, PNG, WEBP."
                )
            }
        )
    size = getattr(attachment, "size", 0) or 0
    if size > MAX_INVOICE_ATTACHMENT_BYTES:
        raise ValidationError(
            {"attachment": "Attachment file size cannot exceed 10 MB."}
        )


def _resolve_sale_batch(
    *,
    source_loc: StockLocation,
    product: Product,
    batch_id=None,
) -> StockBatch | None:
    """
    Resolves the exact StockBatch for a sale/delivery deduction:
      - If `batch_id` is explicitly provided, validates it belongs to `product`.
      - If omitted and multiple traced batches (or traced + legacy stock) exist at `source_loc`,
        raises ValidationError so different suppliers/origins are never mixed blindly.
      - If exactly one traced batch exists (with no unbatched legacy stock), auto-selects it.
      - If only legacy unbatched stock exists, returns None without inventing fake traceability.
    """
    if batch_id:
        batch = (
            StockBatch.objects.select_related("origin_supplier", "country_of_origin", "production_batch")
            .filter(id=batch_id)
            .first()
        )
        if not batch or batch.product_id != product.id:
            raise ValidationError(
                {"items": f"Selected stock batch is invalid for product '{product.name}'."}
            )
        return batch

    breakdown = get_location_batch_breakdown(source_loc, product)
    traced_batches = [b for b in breakdown["batches"] if not b["is_legacy"]]
    if len(traced_batches) > 1 or (len(traced_batches) == 1 and breakdown["legacy_unbatched_eggs"] > 0):
        raise ValidationError(
            {
                "items": (
                    f"Multiple stock batches exist at '{source_loc.name}' for '{product.name}'. "
                    "Please select the exact batch to sell so supplier and country traceability is preserved."
                )
            }
        )
    if len(traced_batches) == 1 and breakdown["legacy_unbatched_eggs"] == 0:
        return StockBatch.objects.select_related(
            "origin_supplier", "country_of_origin", "production_batch"
        ).get(id=traced_batches[0]["batch_id"])
    return None


def generate_business_code(prefix: str, model_class, field_name: str) -> str:
    """
    Generates unique human-readable business identifiers using centralized
    atomic UAE-timezone sequence generation:
    e.g. SO-20261207-0001, DEL-20261207-0001, INV-20261207-0001
    """
    from .reference_service import generate_reference_number
    return generate_reference_number(prefix, model_class, field_name)


def _make_scoped_idempotency_key(prefix: str, clean_key: str | None) -> str | None:
    """Derives a deterministic idempotency key that always fits within max_length=100."""
    if not clean_key:
        return None
    candidate = f"{prefix}-{clean_key}"
    if len(candidate) <= 100:
        return candidate
    digest = hashlib.sha256(clean_key.encode("utf-8")).hexdigest()[:40]
    return f"{prefix}-{digest}"


def _record_immediate_cash_payment(
    *,
    invoice: Invoice,
    actor: User,
    idempotency_key: str | None,
    notes: str,
) -> Payment:
    """
    Records an immediate full CASH payment against an automatic invoice using the
    existing payment_service.record_payment workflow and refreshes the invoice status.
    """
    from .payment_service import record_payment

    pay_obj = record_payment(
        customer=invoice.customer,
        amount=invoice.total_amount,
        payment_method=PaymentMethod.CASH,
        received_by=actor,
        payment_date=invoice.invoice_date,
        reference_number=invoice.invoice_number,
        notes=notes,
        idempotency_key=idempotency_key,
        invoice_allocations=[{"invoice_id": str(invoice.id), "amount": str(invoice.total_amount)}],
    )
    invoice.refresh_from_db()
    return pay_obj


def calculate_line_amounts(
    quantity: int,
    unit_price: Decimal,
    discount: Decimal = Decimal("0.00"),
    tax_rate: Decimal = DEFAULT_VAT_RATE,
):
    """
    Computes financial breakdown for a line item using exact Decimal arithmetic:
      Gross = quantity * unit_price
      Taxable = max(0, Gross - discount)
      Tax = round(Taxable * (tax_rate / 100), 2)
      Line Total = Taxable + Tax
    """
    gross = (Decimal(quantity) * Decimal(str(unit_price))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    disc = Decimal(str(discount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if disc > gross:
        raise ValidationError({"discount": f"Discount ({disc}) cannot exceed the line amount ({gross})."})
    taxable = max(Decimal("0.00"), gross - disc)
    rate = Decimal(str(tax_rate))
    tax = (taxable * (rate / Decimal("100.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total = taxable + tax
    return gross, disc, taxable, tax, total


def resolve_current_unit_cost(product, packaging_unit, transaction_date=None):
    """
    Finds procurement unit cost active at transaction_date to freeze historical COGS on invoice line.
    """
    t_date = transaction_date or timezone.localdate()
    if product and packaging_unit:
        price = ProductPrice.objects.filter(
            product=product,
            packaging_unit=packaging_unit,
            is_active=True,
            effective_from__lte=t_date,
            purchase_price__isnull=False,
            purchase_price__gt=0,
        ).order_by("-effective_from").first()
        if price and price.purchase_price:
            return price.purchase_price, False

    from .models import PurchaseOrderItem, GoodsReceiptStatus
    po_item = PurchaseOrderItem.objects.filter(
        product=product,
        packaging_unit=packaging_unit,
        purchase_order__purchase_date__lte=t_date,
        purchase_order__goods_receipts__status=GoodsReceiptStatus.POSTED,
    ).order_by("-purchase_order__purchase_date").first()
    if po_item and po_item.unit_price > 0:
        return po_item.unit_price, False

    return None, True


def get_current_unit_price(product: Product, packaging_unit: PackagingUnit | None) -> Decimal:
    """
    Retrieves current active selling price for product & packaging unit.
    """
    price_obj = (
        ProductPrice.objects.filter(
            product=product,
            packaging_unit=packaging_unit,
            is_active=True,
            effective_from__lte=timezone.localdate(),
        )
        .order_by("-effective_from")
        .first()
    )
    if price_obj:
        return price_obj.selling_price
    return Decimal("0.00")


# ---------------------------------------------------------------------------
# Order-Based Sales Workflow
# ---------------------------------------------------------------------------
def create_sales_order(
    customer: Customer | str | None = None,
    salesman: User | int | None = None,
    items_data: list = None,
    sales_type: str = SalesType.ORDER_BASED,
    status: str = OrderStatus.PENDING,
    notes: str = "",
    created_by: User = None,
    idempotency_key: str | None = None,
    **kwargs,
) -> SalesOrder:
    """
    Creates a new sales order with frozen unit prices, packaging conversions and tax snapshots.
    NOTE: Does NOT deduct stock (draft/pending orders never touch physical inventory).
    """
    if "customer_id" in kwargs and customer is None:
        customer = kwargs["customer_id"]
    if "salesman_id" in kwargs and salesman is None:
        salesman = kwargs["salesman_id"]
    if not idempotency_key and "idempotency_key" in kwargs:
        idempotency_key = kwargs["idempotency_key"]

    clean_key = idempotency_key.strip() if idempotency_key and isinstance(idempotency_key, str) else None
    if clean_key:
        existing = SalesOrder.objects.filter(idempotency_key=clean_key).first()
        if existing:
            return existing

    if not isinstance(customer, Customer):
        customer = Customer.objects.filter(id=customer).first()
        if not customer:
            raise ValidationError({"customer": "Customer not found."})

    if salesman is not None and not isinstance(salesman, User):
        salesman = User.objects.filter(id=salesman).first()

    if salesman is None:
        salesman = customer.assigned_salesman or created_by

    if not customer.is_active:
        raise ValidationError({"customer": "Cannot place orders for deactivated customers."})

    # Salesman scoping check: Salesmen can only create orders for their assigned customers
    if created_by and created_by.role == UserRole.SALESMAN:
        if customer.assigned_salesman_id != created_by.id:
            raise ValidationError({"customer": "Salesmen can only place orders for their assigned accounts."})
        salesman = created_by

    if not items_data or len(items_data) == 0:
        raise ValidationError({"items": "At least one product line item is required."})

    today_date = timezone.localdate()
    if salesman and DailyClosing.objects.filter(salesman=salesman, closing_date=today_date, status=DailyClosingStatus.APPROVED).exists():
        raise ValidationError(
            {"non_field_errors": [f"Cannot create orders for {today_date} because Daily Closing for salesman {salesman.get_full_name() or salesman.email} is already APPROVED. Authorized reopening is required."]}
        )

    try:
        with transaction.atomic():
            order_number = generate_business_code("SO", SalesOrder, "order_number")

            order = SalesOrder.objects.create(
                order_number=order_number,
                customer=customer,
                salesman=salesman,
                sales_type=sales_type,
                status=status,
                order_date=timezone.localdate(),
                notes=notes.strip(),
                created_by=created_by or salesman,
                idempotency_key=clean_key,
            )

            subtotal = Decimal("0.00")
            total_discount = Decimal("0.00")
            total_tax = Decimal("0.00")
            final_total = Decimal("0.00")

            for item_data in items_data:
                product = Product.objects.get(id=item_data["product_id"])
                if not product.is_active:
                    raise ValidationError({"items": f"Product '{product.name}' is inactive."})

                packaging_unit = None
                if item_data.get("packaging_unit_id"):
                    packaging_unit = PackagingUnit.objects.get(id=item_data["packaging_unit_id"])

                quantity = int(item_data["quantity"])
                if quantity <= 0:
                    raise ValidationError({"items": "Item quantity must be greater than zero."})

                base_quantity = calculate_base_quantity(quantity, packaging_unit, product=product)

                # Determine unit price (from payload if authorized or from current catalog price)
                unit_price_val = item_data.get("unit_price")
                if unit_price_val is not None:
                    unit_price = Decimal(str(unit_price_val)).quantize(Decimal("0.01"))
                else:
                    unit_price = get_current_unit_price(product, packaging_unit)
                    if unit_price <= Decimal("0.00"):
                        raise ValidationError(
                            {"items": f"No active price configured for {product.name} ({packaging_unit.name if packaging_unit else 'pieces'})."}
                        )

                discount_val = Decimal(str(item_data.get("discount", "0.00"))).quantize(Decimal("0.01"))
                # Enforce discount boundary for salesman role (max 10% line discount)
                if created_by and created_by.role == UserRole.SALESMAN:
                    gross_line = Decimal(quantity) * unit_price
                    max_allowed_disc = (gross_line * Decimal("0.10")).quantize(Decimal("0.01"))
                    if discount_val > max_allowed_disc:
                        raise ValidationError(
                            {"items": f"Discount exceeds salesman threshold (max 10% = {max_allowed_disc} AED)."}
                        )

                tax_rate_val = Decimal(str(item_data.get("tax_rate", str(DEFAULT_VAT_RATE))))
                gross, disc, taxable, tax, total = calculate_line_amounts(
                    quantity, unit_price, discount_val, tax_rate_val
                )

                SalesOrderItem.objects.create(
                    order=order,
                    product=product,
                    packaging_unit=packaging_unit,
                    quantity=quantity,
                    base_quantity=base_quantity,
                    unit_price=unit_price,
                    discount=disc,
                    tax_rate=tax_rate_val,
                    tax_amount=tax,
                    line_total=total,
                )

                subtotal += gross
                total_discount += disc
                total_tax += tax
                final_total += total

            order.subtotal = subtotal
            order.discount_amount = total_discount
            order.tax_amount = total_tax
            order.total_amount = final_total
            order.save(update_fields=["subtotal", "discount_amount", "tax_amount", "total_amount"])

            return order
    except IntegrityError:
        if clean_key:
            existing = SalesOrder.objects.filter(idempotency_key=clean_key).first()
            if existing:
                return existing
        raise


def approve_sales_order(order: SalesOrder, approved_by: User) -> SalesOrder:
    """
    Manager / Owner approval for a pending sales order.
    """
    if order.status not in (OrderStatus.PENDING, OrderStatus.DRAFT):
        raise ValidationError({"detail": f"Order in status '{order.get_status_display()}' cannot be approved."})

    order.status = OrderStatus.APPROVED
    order.approved_by = approved_by
    order.approved_at = timezone.now()
    order.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])
    return order


def prepare_sales_order(order: SalesOrder, warehouse: Warehouse = None, user: User = None, **kwargs) -> SalesOrder:
    """
    Warehouse prepares the approved order for distribution.
    """
    if order.status != OrderStatus.APPROVED:
        raise ValidationError({"detail": "Only approved orders can be prepared in the warehouse."})

    order.status = OrderStatus.PREPARING
    order.save(update_fields=["status", "updated_at"])
    return order


# ---------------------------------------------------------------------------
# Delivery & Stock Deduction Workflow
# ---------------------------------------------------------------------------
def create_delivery(
    order: SalesOrder,
    items_delivered_data: list = None,
    warehouse: Warehouse | str | None = None,
    delivered_by: User = None,
    notes: str = "",
    payment_mode: str | None = None,
    **kwargs,
) -> tuple[Delivery, Invoice]:
    """
    Records physical delivery of ordered goods and atomically deducts stock.
    Supports partial deliveries. Generates matching commercial tax invoice.
    """
    if items_delivered_data is None:
        items_delivered_data = kwargs.get("items_data") or kwargs.get("items")

    if warehouse is None and "warehouse_id" in kwargs:
        warehouse = kwargs["warehouse_id"]

    if warehouse is not None and not isinstance(warehouse, Warehouse):
        warehouse = Warehouse.objects.filter(id=warehouse).first()

    raw_mode = payment_mode if payment_mode is not None else kwargs.get("payment_mode")
    payment_mode_clean = (raw_mode or InvoicePaymentMode.CREDIT).strip().upper()
    if payment_mode_clean not in (InvoicePaymentMode.CASH, InvoicePaymentMode.CREDIT):
        raise ValidationError({"payment_mode": "Delivery invoices only support CASH or CREDIT payment mode."})

    if order.status not in (
        OrderStatus.APPROVED,
        OrderStatus.PREPARING,
        OrderStatus.READY_FOR_DELIVERY,
        OrderStatus.PARTIALLY_DELIVERED,
    ):
        raise ValidationError(
            {"detail": f"Order status '{order.get_status_display()}' is not valid for delivery dispatch."}
        )

    if not items_delivered_data:
        raise ValidationError({"items": "At least one delivered item quantity is required."})

    with transaction.atomic():
        # Source location
        if warehouse:
            source_loc = StockLocation.get_warehouse_location(warehouse)
        else:
            source_loc = StockLocation.get_salesman_location(order.salesman)

        # Lock source location row to serialize concurrent delivery deductions
        StockLocation.objects.select_for_update().get(id=source_loc.id)
        customer_loc = StockLocation.get_customer_location(order.customer)
        delivery_number = generate_business_code("DEL", Delivery, "delivery_number")

        delivery = Delivery.objects.create(
            delivery_number=delivery_number,
            order=order,
            salesman=order.salesman,
            delivery_date=timezone.localdate(),
            status=DeliveryStatus.DELIVERED,
            warehouse=warehouse,
            notes=notes.strip(),
            delivered_by=delivered_by or order.salesman,
        )

        delivered_order_items = []

        for d_item in items_delivered_data:
            order_item = SalesOrderItem.objects.select_for_update().get(
                id=d_item["order_item_id"], order=order
            )
            qty_delivered = int(d_item["quantity_delivered"])
            if qty_delivered <= 0:
                continue

            rem_qty = order_item.remaining_quantity
            if qty_delivered > rem_qty:
                raise ValidationError(
                    {
                        "items": (
                            f"Delivered quantity ({qty_delivered}) exceeds remaining order quantity "
                            f"({rem_qty}) for '{order_item.product.name}'."
                        )
                    }
                )

            base_qty_delivered = calculate_base_quantity(qty_delivered, order_item.packaging_unit, product=order_item.product)
            batch = _resolve_sale_batch(
                source_loc=source_loc,
                product=order_item.product,
                batch_id=d_item.get("batch_id") or d_item.get("stock_batch_id"),
            )

            # Concurrency & sufficiency check on source stock (batch-specific when batch resolved)
            available_stock = get_available_stock(source_loc, order_item.product, batch=batch)
            if available_stock < base_qty_delivered:
                unit_name = order_item.packaging_unit.name if order_item.packaging_unit else "eggs"
                batch_label = f" (Batch {batch.batch_number})" if batch else ""
                raise ValidationError(
                    {
                        "detail": (
                            f"Insufficient stock at '{source_loc.name}'{batch_label} for delivery. "
                            f"Required: {base_qty_delivered} eggs ({qty_delivered} {unit_name}), "
                            f"Available: {available_stock} eggs."
                        )
                    }
                )

            # Deduct stock through the immutable ledger
            movement = StockMovement.objects.create(
                product=order_item.product,
                batch=batch,
                source_location=source_loc,
                destination_location=customer_loc,
                movement_type=MovementType.SALE,
                quantity=qty_delivered,
                packaging_unit=order_item.packaging_unit,
                base_quantity=base_qty_delivered,
                reference_number=f"DEL-{delivery.delivery_number}",
                notes=f"Delivery for Order {order.order_number}",
                created_by=delivered_by or order.salesman,
            )

            DeliveryItem.objects.create(
                delivery=delivery,
                order_item=order_item,
                quantity_delivered=qty_delivered,
                base_quantity_delivered=base_qty_delivered,
                movement=movement,
            )

            delivered_order_items.append((order_item, qty_delivered, base_qty_delivered, batch))

        if not delivered_order_items:
            raise ValidationError({"items": "No valid delivered quantities provided."})

        # Update order status based on remaining quantities across all lines
        all_fulfilled = True
        for line in order.items.all():
            if line.remaining_quantity > 0:
                all_fulfilled = False
                break

        if all_fulfilled:
            order.status = OrderStatus.DELIVERED
        else:
            order.status = OrderStatus.PARTIALLY_DELIVERED
        order.save(update_fields=["status", "updated_at"])

        # Generate commercial tax invoice for the delivered goods
        invoice = generate_invoice_for_delivery(
            delivery,
            delivered_order_items,
            created_by=delivered_by or order.salesman,
            payment_mode=payment_mode_clean,
        )

        return delivery, invoice


def generate_invoice_for_delivery(
    delivery: Delivery,
    delivered_items_tuples: list,
    created_by: User = None,
    payment_mode: str = InvoicePaymentMode.CREDIT,
) -> Invoice:
    """
    Generates an immutable tax invoice snapshot for a completed delivery.
    """
    customer = delivery.order.customer
    invoice_number = generate_business_code("INV", Invoice, "invoice_number")
    company_profile = get_company_tax_profile()
    actor = created_by or delivery.salesman
    payment_mode_clean = (payment_mode or InvoicePaymentMode.CREDIT).strip().upper()
    if payment_mode_clean not in (InvoicePaymentMode.CASH, InvoicePaymentMode.CREDIT):
        raise ValidationError({"payment_mode": "Delivery invoices only support CASH or CREDIT payment mode."})

    invoice = Invoice.objects.create(
        invoice_number=invoice_number,
        source=InvoiceSource.AUTOMATIC,
        payment_mode=payment_mode_clean,
        stock_treatment=ManualStockTreatment.NOT_APPLICABLE,
        customer=customer,
        sales_order=delivery.order,
        delivery=delivery,
        invoice_date=delivery.delivery_date,
        company_name=company_profile["company_name"],
        company_address=company_profile["company_address"],
        company_phone=company_profile["company_phone"],
        company_email=company_profile["company_email"],
        company_trn=company_profile["company_trn"],
        customer_name=customer.name,
        customer_phone=customer.phone,
        customer_address=f"{customer.area}, {customer.address}".strip(", "),
        customer_trn=customer.trn or "",
        status=InvoiceStatus.ISSUED,
        created_by=actor,
    )

    subtotal = Decimal("0.00")
    total_discount = Decimal("0.00")
    total_taxable = Decimal("0.00")
    total_tax = Decimal("0.00")
    total_amount = Decimal("0.00")

    for item_tuple in delivered_items_tuples:
        if len(item_tuple) == 4:
            order_item, qty_delivered, base_qty_delivered, batch = item_tuple
        else:
            order_item, qty_delivered, base_qty_delivered = item_tuple
            batch = None
        # Proportionate discount if line was partially delivered
        proportion = Decimal(qty_delivered) / Decimal(order_item.quantity)
        line_discount = (order_item.discount * proportion).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        gross, disc, taxable, tax, line_total = calculate_line_amounts(
            qty_delivered, order_item.unit_price, line_discount, order_item.tax_rate
        )

        pkg_name = order_item.packaging_unit.get_name_display() if order_item.packaging_unit else "Pieces"
        eggs_per_unit = resolve_unit_eggs_for_product(order_item.product, order_item.packaging_unit)
        cost_price, is_est = resolve_current_unit_cost(order_item.product, order_item.packaging_unit, invoice.invoice_date)

        batch_country = batch.country_of_origin if batch and batch.country_of_origin_id else None
        batch_supplier = batch.origin_supplier if batch and batch.origin_supplier_id else None
        prod_batch_num = (
            batch.production_batch.production_number
            if batch and batch.production_batch_id
            else (batch.batch_number if batch else "")
        )

        InvoiceItem.objects.create(
            invoice=invoice,
            product=order_item.product,
            product_name=order_item.product.name,
            product_code=order_item.product.product_code,
            egg_type=order_item.product.get_egg_type_display(),
            size=order_item.product.get_size_display(),
            country_of_origin=batch_country,
            country_of_origin_name=batch_country.name if batch_country else "",
            stock_batch=batch,
            production_batch_number=prod_batch_num,
            source_supplier=batch_supplier,
            source_supplier_name=batch_supplier.name if batch_supplier else "",
            packaging_unit=order_item.packaging_unit,
            packaging_unit_name=pkg_name,
            eggs_per_unit=eggs_per_unit,
            quantity=qty_delivered,
            base_quantity=base_qty_delivered,
            unit_price=order_item.unit_price,
            discount=disc,
            taxable_amount=taxable,
            tax_rate=order_item.tax_rate,
            tax_amount=tax,
            line_total=line_total,
            cost_price=cost_price,
            is_cost_estimated=is_est,
        )

        subtotal += gross
        total_discount += disc
        total_taxable += taxable
        total_tax += tax
        total_amount += line_total

    invoice.subtotal = subtotal
    invoice.discount_amount = total_discount
    invoice.taxable_amount = total_taxable
    invoice.tax_amount = total_tax
    invoice.total_amount = total_amount
    invoice.save(
        update_fields=[
            "subtotal",
            "discount_amount",
            "taxable_amount",
            "tax_amount",
            "total_amount",
        ]
    )

    payment_created_num = None
    if payment_mode_clean == InvoicePaymentMode.CASH and actor:
        pay_obj = _record_immediate_cash_payment(
            invoice=invoice,
            actor=delivery.salesman or actor,
            idempotency_key=None,
            notes=f"Immediate cash collection for Delivery {delivery.delivery_number} ({invoice.invoice_number})",
        )
        payment_created_num = pay_obj.payment_number

    if actor:
        InvoiceAuditLog.objects.create(
            invoice=invoice,
            action=InvoiceAuditAction.CREATED,
            actor=actor,
            reason=f"Automatic tax invoice generated from delivery {delivery.delivery_number}.",
            changes={
                "source": InvoiceSource.AUTOMATIC,
                "delivery_number": delivery.delivery_number,
                "payment_mode": payment_mode_clean,
                "payment_number": payment_created_num,
            },
        )

    return invoice


# ---------------------------------------------------------------------------
# Direct Van Sales Workflow
# ---------------------------------------------------------------------------
def create_direct_sale(
    customer: Customer | str | None = None,
    salesman: User | int | None = None,
    items_data: list = None,
    notes: str = "",
    created_by: User = None,
    idempotency_key: str | None = None,
    payment_mode: str | None = None,
    **kwargs,
) -> tuple[SalesOrder, Delivery, Invoice]:
    """
    Executes an instant Over-The-Counter or direct van sale.
    Atomically:
      1. Validates salesman van stock on hand & payment mode (CASH or CREDIT)
      2. Creates SalesOrder (status=DELIVERED, type=DIRECT_SALE)
      3. Creates Delivery & DeliveryItems
      4. Creates StockMovement deducting directly from salesman van stock
      5. Creates finalized Tax Invoice with line item snapshots
      6. If CASH, immediately records confirmed CASH Payment + PaymentAllocation via payment_service
    """
    if "customer_id" in kwargs and customer is None:
        customer = kwargs["customer_id"]
    if "salesman_id" in kwargs and salesman is None:
        salesman = kwargs["salesman_id"]
    if not idempotency_key and "idempotency_key" in kwargs:
        idempotency_key = kwargs["idempotency_key"]

    raw_mode = payment_mode if payment_mode is not None else kwargs.get("payment_mode")
    payment_mode_clean = (raw_mode or InvoicePaymentMode.CREDIT).strip().upper()
    if payment_mode_clean not in (InvoicePaymentMode.CASH, InvoicePaymentMode.CREDIT):
        raise ValidationError({"payment_mode": "Direct sales only support CASH or CREDIT payment mode."})

    clean_key = idempotency_key.strip() if idempotency_key and isinstance(idempotency_key, str) else None
    if clean_key:
        existing_order = SalesOrder.objects.filter(idempotency_key=clean_key).first()
        if existing_order:
            delivery = Delivery.objects.filter(order=existing_order).first()
            invoice = Invoice.objects.filter(sales_order=existing_order).first()
            return existing_order, delivery, invoice

    if not isinstance(customer, Customer):
        customer = Customer.objects.filter(id=customer).first()
        if not customer:
            raise ValidationError({"customer": "Customer not found."})

    if salesman is not None and not isinstance(salesman, User):
        salesman = User.objects.filter(id=salesman).first()

    if salesman is None:
        salesman = customer.assigned_salesman or created_by

    if not customer.is_active:
        raise ValidationError({"customer": "Cannot make sales to inactive customers."})

    # Salesman scoping
    if created_by and created_by.role == UserRole.SALESMAN:
        if customer.assigned_salesman_id != created_by.id:
            raise ValidationError({"customer": "Salesmen can only sell to their assigned accounts."})
        salesman = created_by

    if not items_data:
        raise ValidationError({"items": "At least one item is required for direct sale."})

    today_date = timezone.localdate()
    if salesman and DailyClosing.objects.filter(salesman=salesman, closing_date=today_date, status=DailyClosingStatus.APPROVED).exists():
        raise ValidationError(
            {"non_field_errors": [f"Cannot execute direct sales for {today_date} because Daily Closing for salesman {salesman.get_full_name() or salesman.email} is already APPROVED. Authorized reopening is required."]}
        )

    try:
        with transaction.atomic():
            salesman_loc = StockLocation.get_salesman_location(salesman)
            # PostgreSQL row locking on salesman location to serialize concurrent sales
            StockLocation.objects.select_for_update().get(id=salesman_loc.id)
            customer_loc = StockLocation.get_customer_location(customer)

            # 1. First Pass: Validate and calculate stock sufficiency (per product + batch)
            validated_lines = []
            demand_by_key = {}
            for line in items_data:
                product = Product.objects.get(id=line["product_id"])
                packaging_unit = None
                if line.get("packaging_unit_id"):
                    packaging_unit = PackagingUnit.objects.get(id=line["packaging_unit_id"])

                quantity = int(line["quantity"])
                if quantity <= 0:
                    raise ValidationError({"items": "Quantity must be greater than zero."})

                base_quantity = calculate_base_quantity(quantity, packaging_unit, product=product)
                batch = _resolve_sale_batch(
                    source_loc=salesman_loc,
                    product=product,
                    batch_id=line.get("batch_id") or line.get("stock_batch_id"),
                )

                demand_key = (product.id, batch.id if batch else None)
                demand_by_key[demand_key] = demand_by_key.get(demand_key, 0) + base_quantity

                # Check salesman van stock (cumulative across lines for same product+batch)
                available = get_available_stock(salesman_loc, product, batch=batch)
                if available < demand_by_key[demand_key]:
                    unit_str = packaging_unit.name if packaging_unit else "eggs"
                    batch_label = f" (Batch {batch.batch_number})" if batch else ""
                    raise ValidationError(
                        {
                            "items": (
                                f"Insufficient stock on van for '{product.name}'{batch_label}. "
                                f"Required: {demand_by_key[demand_key]} eggs ({quantity} {unit_str}), "
                                f"Available on van: {available} eggs."
                            )
                        }
                    )

                # Determine unit price
                unit_price_val = line.get("unit_price")
                if unit_price_val is not None:
                    unit_price = Decimal(str(unit_price_val)).quantize(Decimal("0.01"))
                else:
                    unit_price = get_current_unit_price(product, packaging_unit)
                    if unit_price <= Decimal("0.00"):
                        raise ValidationError(
                            {"items": f"No active selling price configured for {product.name}."}
                        )

                discount_val = Decimal(str(line.get("discount", "0.00"))).quantize(Decimal("0.01"))
                tax_rate_val = Decimal(str(line.get("tax_rate", str(DEFAULT_VAT_RATE))))
                gross, disc, taxable, tax, total = calculate_line_amounts(
                    quantity, unit_price, discount_val, tax_rate_val
                )

                validated_lines.append({
                    "product": product,
                    "batch": batch,
                    "packaging_unit": packaging_unit,
                    "quantity": quantity,
                    "base_quantity": base_quantity,
                    "unit_price": unit_price,
                    "discount": disc,
                    "taxable": taxable,
                    "tax_rate": tax_rate_val,
                    "tax_amount": tax,
                    "line_total": total,
                    "gross": gross,
                })

            # 2. Create Order
            order_number = generate_business_code("SO", SalesOrder, "order_number")
            order = SalesOrder.objects.create(
                order_number=order_number,
                customer=customer,
                salesman=salesman,
                sales_type=SalesType.DIRECT_SALE,
                status=OrderStatus.DELIVERED,
                order_date=timezone.localdate(),
                notes=notes.strip(),
                created_by=created_by or salesman,
                approved_by=created_by or salesman,
                approved_at=timezone.now(),
                idempotency_key=clean_key,
            )

            subtotal = sum(item["gross"] for item in validated_lines)
            total_discount = sum(item["discount"] for item in validated_lines)
            total_tax = sum(item["tax_amount"] for item in validated_lines)
            total_amount = sum(item["line_total"] for item in validated_lines)

            order.subtotal = subtotal
            order.discount_amount = total_discount
            order.tax_amount = total_tax
            order.total_amount = total_amount
            order.save(update_fields=["subtotal", "discount_amount", "tax_amount", "total_amount"])

            # 3. Create Delivery
            delivery_number = generate_business_code("DEL", Delivery, "delivery_number")
            delivery = Delivery.objects.create(
                delivery_number=delivery_number,
                order=order,
                salesman=salesman,
                delivery_date=timezone.localdate(),
                status=DeliveryStatus.DELIVERED,
                notes=f"Instant Direct Sale: {order_number}",
                delivered_by=created_by or salesman,
            )

            # 4. Create Invoice
            invoice_number = generate_business_code("INV", Invoice, "invoice_number")
            company_profile = get_company_tax_profile()
            actor = created_by or salesman
            invoice = Invoice.objects.create(
                invoice_number=invoice_number,
                source=InvoiceSource.AUTOMATIC,
                payment_mode=payment_mode_clean,
                idempotency_key=_make_scoped_idempotency_key("DSINV", clean_key),
                stock_treatment=ManualStockTreatment.NOT_APPLICABLE,
                customer=customer,
                sales_order=order,
                delivery=delivery,
                invoice_date=timezone.localdate(),
                company_name=company_profile["company_name"],
                company_address=company_profile["company_address"],
                company_phone=company_profile["company_phone"],
                company_email=company_profile["company_email"],
                company_trn=company_profile["company_trn"],
                customer_name=customer.name,
                customer_phone=customer.phone,
                customer_address=f"{customer.area}, {customer.address}".strip(", "),
                customer_trn=customer.trn or "",
                subtotal=subtotal,
                discount_amount=total_discount,
                taxable_amount=subtotal - total_discount,
                tax_amount=total_tax,
                total_amount=total_amount,
                status=InvoiceStatus.ISSUED,
                notes=notes.strip(),
                created_by=actor,
            )

            # 5. Create Order Items, Stock Movement, Delivery Items & Invoice Items
            for line in validated_lines:
                order_item = SalesOrderItem.objects.create(
                    order=order,
                    product=line["product"],
                    packaging_unit=line["packaging_unit"],
                    quantity=line["quantity"],
                    base_quantity=line["base_quantity"],
                    unit_price=line["unit_price"],
                    discount=line["discount"],
                    tax_rate=line["tax_rate"],
                    tax_amount=line["tax_amount"],
                    line_total=line["line_total"],
                )

                movement = StockMovement.objects.create(
                    product=line["product"],
                    batch=line["batch"],
                    source_location=salesman_loc,
                    destination_location=customer_loc,
                    movement_type=MovementType.SALE,
                    quantity=line["quantity"],
                    packaging_unit=line["packaging_unit"],
                    base_quantity=line["base_quantity"],
                    reference_number=f"DIR-{order_number}",
                    notes=f"Direct Sale to {customer.name}",
                    created_by=actor,
                )

                DeliveryItem.objects.create(
                    delivery=delivery,
                    order_item=order_item,
                    quantity_delivered=line["quantity"],
                    base_quantity_delivered=line["base_quantity"],
                    movement=movement,
                )

                pkg_name = line["packaging_unit"].get_name_display() if line["packaging_unit"] else "Pieces"
                eggs_per_unit = resolve_unit_eggs_for_product(line["product"], line["packaging_unit"])
                cost_price, is_est = resolve_current_unit_cost(line["product"], line["packaging_unit"], invoice.invoice_date)

                batch = line["batch"]
                batch_country = batch.country_of_origin if batch and batch.country_of_origin_id else None
                batch_supplier = batch.origin_supplier if batch and batch.origin_supplier_id else None
                prod_batch_num = (
                    batch.production_batch.production_number
                    if batch and batch.production_batch_id
                    else (batch.batch_number if batch else "")
                )

                InvoiceItem.objects.create(
                    invoice=invoice,
                    product=line["product"],
                    product_name=line["product"].name,
                    product_code=line["product"].product_code,
                    egg_type=line["product"].get_egg_type_display(),
                    size=line["product"].get_size_display(),
                    country_of_origin=batch_country,
                    country_of_origin_name=batch_country.name if batch_country else "",
                    stock_batch=batch,
                    production_batch_number=prod_batch_num,
                    source_supplier=batch_supplier,
                    source_supplier_name=batch_supplier.name if batch_supplier else "",
                    packaging_unit=line["packaging_unit"],
                    packaging_unit_name=pkg_name,
                    eggs_per_unit=eggs_per_unit,
                    quantity=line["quantity"],
                    base_quantity=line["base_quantity"],
                    unit_price=line["unit_price"],
                    discount=line["discount"],
                    taxable_amount=line["taxable"],
                    tax_rate=line["tax_rate"],
                    tax_amount=line["tax_amount"],
                    line_total=line["line_total"],
                    cost_price=cost_price,
                    is_cost_estimated=is_est,
                )

            # 6. Post-deduction check: strictly prevent negative inventory
            for line in validated_lines:
                remaining_bal = get_location_balance(salesman_loc, product=line["product"])
                if remaining_bal < 0:
                    raise ValidationError(
                        {"items": f"Concurrent stock conflict: sale would result in negative stock for '{line['product'].name}'."}
                    )

            # 7. If CASH payment mode, record confirmed CASH payment & allocation atomically
            payment_created_num = None
            if payment_mode_clean == InvoicePaymentMode.CASH:
                pay_obj = _record_immediate_cash_payment(
                    invoice=invoice,
                    actor=salesman or actor,
                    idempotency_key=_make_scoped_idempotency_key("DSPAY", clean_key),
                    notes=f"Immediate cash collection for Direct Sale {invoice.invoice_number} ({order_number})",
                )
                payment_created_num = pay_obj.payment_number

            if actor:
                InvoiceAuditLog.objects.create(
                    invoice=invoice,
                    action=InvoiceAuditAction.CREATED,
                    actor=actor,
                    reason=f"Automatic tax invoice generated from direct van sale {order_number}.",
                    changes={
                        "source": InvoiceSource.AUTOMATIC,
                        "order_number": order_number,
                        "payment_mode": payment_mode_clean,
                        "payment_number": payment_created_num,
                    },
                )

            return order, delivery, invoice
    except IntegrityError:
        if clean_key:
            existing_order = SalesOrder.objects.filter(idempotency_key=clean_key).first()
            if existing_order:
                delivery = Delivery.objects.filter(order=existing_order).first()
                invoice = Invoice.objects.filter(sales_order=existing_order).first()
                return existing_order, delivery, invoice
        raise


# ---------------------------------------------------------------------------
# Manual Sales Invoice Workflow (Handwritten / Offline / Reconciled)
# ---------------------------------------------------------------------------
def _parse_invoice_date(value) -> datetime.date:
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return datetime.date.fromisoformat(value.strip())
        except ValueError:
            raise ValidationError({"invoice_date": "Invalid invoice date format. Expected YYYY-MM-DD."})
    raise ValidationError({"invoice_date": "Original invoice date is required."})


def _check_duplicate_invoice_number(invoice_number: str, exclude_id=None) -> str:
    clean_num = " ".join((invoice_number or "").split())
    if not clean_num:
        raise ValidationError({"invoice_number": "Manual invoice number is required."})
    if len(clean_num) > 50:
        raise ValidationError({"invoice_number": "Invoice number cannot exceed 50 characters."})

    inv_qs = Invoice.objects.filter(
        models.Q(invoice_number__iexact=clean_num) | models.Q(external_reference__iexact=clean_num)
    )
    if exclude_id:
        inv_qs = inv_qs.exclude(id=exclude_id)
    existing = inv_qs.first()
    if existing:
        raise ValidationError(
            {
                "invoice_number": (
                    f"Invoice number '{clean_num}' already exists on invoice "
                    f"{existing.invoice_number} ({existing.get_source_display()}, {existing.invoice_date}). "
                    "Duplicate invoice numbers are not permitted."
                )
            }
        )
    return clean_num


def create_manual_invoice(
    *,
    invoice_number: str,
    invoice_date,
    customer: Customer | str | uuid.UUID,
    items_data: list,
    manual_entry_reason: str,
    stock_treatment: str,
    created_by: User,
    warehouse: Warehouse | str | uuid.UUID | None = None,
    salesman: User | int | None = None,
    sales_order: SalesOrder | str | uuid.UUID | None = None,
    delivery: Delivery | str | uuid.UUID | None = None,
    payment_mode: str = "CREDIT",
    paid_amount=None,
    payment_date=None,
    payment_reference: str = "",
    existing_payment_id: str | uuid.UUID | None = None,
    notes: str = "",
    attachment=None,
    idempotency_key: str | None = None,
    confirm_already_deducted: bool = False,
) -> Invoice:
    """
    Creates a Manual Sales Invoice integrated with existing CRM invoices, inventory, and payments.
    Enforces:
      - Role authorization (OWNER / MANAGER / ACCOUNTANT)
      - Strict duplicate invoice number rejection across Automatic & Manual invoices
      - Explicit stock treatment: DEDUCT_NOW (posts StockMovement once) or ALREADY_DEDUCTED (no duplicate movement)
      - Optional linkage to an existing SalesOrder/Delivery without duplicating existing active invoices
      - Exact 5% UAE VAT Decimal arithmetic (ROUND_HALF_UP)
      - Optional single atomic Payment + PaymentAllocation creation or existing payment linkage
      - Immutable InvoiceAuditLog entry
    """
    if not created_by or created_by.role not in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT):
        raise ValidationError({"detail": "Only Owners, Managers, or Accountants can create manual invoices."})

    clean_key = idempotency_key.strip() if idempotency_key and isinstance(idempotency_key, str) else None
    if clean_key:
        existing_by_key = Invoice.objects.filter(idempotency_key=clean_key).first()
        if existing_by_key:
            return existing_by_key

    clean_num = _check_duplicate_invoice_number(invoice_number)
    parsed_date = _parse_invoice_date(invoice_date)

    reason_text = (manual_entry_reason or "").strip()
    if not reason_text:
        raise ValidationError({"manual_entry_reason": "Please provide a reason for manual invoice entry."})

    validate_invoice_attachment(attachment)

    if not isinstance(customer, Customer):
        customer = Customer.objects.filter(id=customer).first()
        if not customer:
            raise ValidationError({"customer_id": "Selected customer was not found."})
    if not customer.is_active:
        raise ValidationError({"customer_id": "Cannot issue manual invoices for deactivated customers."})

    if not items_data or len(items_data) == 0:
        raise ValidationError({"items": "At least one egg product line item is required."})

    if stock_treatment not in (ManualStockTreatment.DEDUCT_NOW, ManualStockTreatment.ALREADY_DEDUCTED):
        raise ValidationError(
            {
                "stock_treatment": (
                    "Please explicitly confirm whether stock should be deducted now (DEDUCT_NOW) "
                    "or was already recorded/deducted (ALREADY_DEDUCTED)."
                )
            }
        )

    if warehouse and not isinstance(warehouse, Warehouse):
        warehouse = Warehouse.objects.filter(id=warehouse, is_active=True).first()
        if not warehouse:
            raise ValidationError({"warehouse_id": "Selected warehouse was not found or is inactive."})

    if salesman and not isinstance(salesman, User):
        salesman = User.objects.filter(id=salesman, is_active=True).first()
        if not salesman:
            raise ValidationError({"salesman_id": "Selected salesman was not found or is inactive."})

    if sales_order and not isinstance(sales_order, SalesOrder):
        sales_order = SalesOrder.objects.filter(id=sales_order).first()
        if not sales_order:
            raise ValidationError({"sales_order_id": "Linked sales order was not found."})

    if delivery and not isinstance(delivery, Delivery):
        delivery = Delivery.objects.filter(id=delivery).first()
        if not delivery:
            raise ValidationError({"delivery_id": "Linked delivery was not found."})

    if delivery and not sales_order:
        sales_order = delivery.order

    if sales_order and sales_order.customer_id != customer.id:
        raise ValidationError({"sales_order_id": "Linked sales order belongs to a different customer."})
    if delivery and delivery.order.customer_id != customer.id:
        raise ValidationError({"delivery_id": "Linked delivery belongs to a different customer."})

    # Validate stock treatment rules
    if stock_treatment == ManualStockTreatment.DEDUCT_NOW:
        if sales_order or delivery:
            raise ValidationError(
                {
                    "stock_treatment": (
                        "Cannot deduct stock again when linking an existing Sales Order or Delivery. "
                        "Use ALREADY_DEDUCTED or reconcile onto the existing sale."
                    )
                }
            )
        if not warehouse and not salesman:
            raise ValidationError(
                {
                    "stock_treatment": (
                        "Please select a Warehouse or Salesman Van from which to deduct egg stock."
                    )
                }
            )
        if warehouse and salesman:
            raise ValidationError(
                {"stock_treatment": "Choose either a Warehouse OR a Salesman Van for stock deduction, not both."}
            )
        if salesman and DailyClosing.objects.filter(
            salesman=salesman, closing_date=parsed_date, status=DailyClosingStatus.APPROVED
        ).exists():
            raise ValidationError(
                {
                    "non_field_errors": [
                        f"Cannot deduct van stock for {parsed_date} because Daily Closing for "
                        f"{salesman.get_full_name() or salesman.email} is already APPROVED."
                    ]
                }
            )
    else:
        # ALREADY_DEDUCTED: Prevent silent ambiguity and duplicate invoicing of existing sales
        if not sales_order and not delivery and not confirm_already_deducted:
            raise ValidationError(
                {
                    "confirm_already_deducted": (
                        "Please confirm that stock was already deducted elsewhere or link the existing sale "
                        "before saving without a stock movement."
                    )
                }
            )
        if sales_order:
            existing_order_inv = (
                Invoice.objects.filter(sales_order=sales_order)
                .exclude(status=InvoiceStatus.CANCELLED)
                .first()
            )
            if existing_order_inv:
                raise ValidationError(
                    {
                        "sales_order_id": (
                            f"Sales Order {sales_order.order_number} already has active invoice "
                            f"{existing_order_inv.invoice_number}. To avoid duplicate sales, VAT, and receivables, "
                            f"use 'Reconcile Handwritten Reference' on {existing_order_inv.invoice_number} instead."
                        )
                    }
                )
        if delivery:
            existing_del_inv = (
                Invoice.objects.filter(delivery=delivery)
                .exclude(status=InvoiceStatus.CANCELLED)
                .first()
            )
            if existing_del_inv:
                raise ValidationError(
                    {
                        "delivery_id": (
                            f"Delivery {delivery.delivery_number} already has active invoice "
                            f"{existing_del_inv.invoice_number}. Reconcile on the existing invoice instead."
                        )
                    }
                )

    payment_mode_clean = (payment_mode or "CREDIT").upper()
    if payment_mode_clean not in ("CREDIT", "UNPAID", "CASH", "CARD", "BANK_TRANSFER", "ALREADY_RECORDED"):
        raise ValidationError({"payment_mode": f"Invalid payment mode '{payment_mode}'."})
    stored_payment_mode = (
        payment_mode_clean
        if payment_mode_clean in (InvoicePaymentMode.CASH, InvoicePaymentMode.CARD, InvoicePaymentMode.BANK_TRANSFER)
        else InvoicePaymentMode.CREDIT
    )

    try:
        with transaction.atomic():
            source_loc = None
            if stock_treatment == ManualStockTreatment.DEDUCT_NOW:
                if warehouse:
                    source_loc = StockLocation.get_warehouse_location(warehouse)
                else:
                    source_loc = StockLocation.get_salesman_location(salesman)
                StockLocation.objects.select_for_update().get(id=source_loc.id)

            customer_loc = StockLocation.get_customer_location(customer)

            validated_lines = []
            required_eggs_by_product = {}
            required_eggs_by_key = {}

            for idx, line in enumerate(items_data, start=1):
                product = Product.objects.filter(id=line["product_id"]).first()
                if not product:
                    raise ValidationError({"items": f"Line {idx}: Product not found."})
                if not product.is_active:
                    raise ValidationError({"items": f"Line {idx}: Product '{product.name}' is inactive."})

                packaging_unit = None
                if line.get("packaging_unit_id"):
                    packaging_unit = PackagingUnit.objects.filter(id=line["packaging_unit_id"]).first()
                    if not packaging_unit:
                        raise ValidationError({"items": f"Line {idx}: Packaging unit not found."})

                origin_country = None
                if line.get("country_of_origin_id"):
                    origin_country = CountryOfOrigin.objects.filter(id=line["country_of_origin_id"]).first()
                    if not origin_country:
                        raise ValidationError({"items": f"Line {idx}: Selected country of origin not found."})

                line_batch = None
                raw_batch_id = line.get("batch_id") or line.get("stock_batch_id")
                if stock_treatment == ManualStockTreatment.DEDUCT_NOW:
                    line_batch = _resolve_sale_batch(
                        source_loc=source_loc,
                        product=product,
                        batch_id=raw_batch_id,
                    )
                elif raw_batch_id:
                    line_batch = StockBatch.objects.select_related(
                        "origin_supplier", "country_of_origin", "production_batch"
                    ).filter(id=raw_batch_id, product=product).first()

                quantity = int(line["quantity"])
                if quantity <= 0:
                    raise ValidationError({"items": f"Line {idx}: Quantity must be greater than zero."})

                base_quantity = calculate_base_quantity(quantity, packaging_unit, product=product)
                required_eggs_by_product[product.id] = (
                    required_eggs_by_product.get(product.id, 0) + base_quantity
                )
                req_key = (product.id, line_batch.id if line_batch else None)
                required_eggs_by_key[req_key] = required_eggs_by_key.get(req_key, 0) + base_quantity

                unit_price_val = line.get("unit_price")
                if unit_price_val is not None and str(unit_price_val).strip() != "":
                    unit_price = Decimal(str(unit_price_val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                else:
                    unit_price = get_current_unit_price(product, packaging_unit)
                if unit_price <= Decimal("0.00"):
                    raise ValidationError(
                        {"items": f"Line {idx}: Selling price must be greater than zero for '{product.name}'."}
                    )

                discount_val = Decimal(str(line.get("discount") or "0.00")).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                if discount_val < Decimal("0.00"):
                    raise ValidationError({"items": f"Line {idx}: Discount cannot be negative."})

                tax_rate_val = Decimal(str(line.get("tax_rate", str(DEFAULT_VAT_RATE)))).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                gross, disc, taxable, tax, line_total = calculate_line_amounts(
                    quantity, unit_price, discount_val, tax_rate_val
                )

                validated_lines.append({
                    "product": product,
                    "batch": line_batch,
                    "packaging_unit": packaging_unit,
                    "country_of_origin": origin_country,
                    "quantity": quantity,
                    "base_quantity": base_quantity,
                    "unit_price": unit_price,
                    "discount": disc,
                    "taxable": taxable,
                    "tax_rate": tax_rate_val,
                    "tax_amount": tax,
                    "line_total": line_total,
                    "gross": gross,
                })

            # Combined stock sufficiency check before posting any StockMovement
            if stock_treatment == ManualStockTreatment.DEDUCT_NOW:
                for (prod_id, b_id), needed_eggs in required_eggs_by_key.items():
                    prod_obj = Product.objects.get(id=prod_id)
                    b_obj = StockBatch.objects.get(id=b_id) if b_id else None
                    available_eggs = get_available_stock(source_loc, prod_obj, batch=b_obj)
                    if available_eggs < needed_eggs:
                        batch_label = f" (Batch {b_obj.batch_number})" if b_obj else ""
                        raise ValidationError(
                            {
                                "items": (
                                    f"Insufficient stock at '{source_loc.name}'{batch_label} for '{prod_obj.name}'. "
                                    f"Required: {needed_eggs} eggs, Available: {available_eggs} eggs."
                                )
                            }
                        )

            subtotal = sum((l["gross"] for l in validated_lines), Decimal("0.00"))
            total_discount = sum((l["discount"] for l in validated_lines), Decimal("0.00"))
            total_taxable = sum((l["taxable"] for l in validated_lines), Decimal("0.00"))
            total_tax = sum((l["tax_amount"] for l in validated_lines), Decimal("0.00"))
            total_amount = sum((l["line_total"] for l in validated_lines), Decimal("0.00"))

            company_profile = get_company_tax_profile()

            invoice = Invoice.objects.create(
                invoice_number=clean_num,
                source=InvoiceSource.MANUAL,
                payment_mode=stored_payment_mode,
                manual_entry_reason=reason_text,
                attachment=attachment,
                stock_treatment=stock_treatment,
                stock_warehouse=warehouse,
                stock_salesman=salesman,
                idempotency_key=clean_key,
                customer=customer,
                sales_order=sales_order,
                delivery=delivery,
                invoice_date=parsed_date,
                company_name=company_profile["company_name"],
                company_address=company_profile["company_address"],
                company_phone=company_profile["company_phone"],
                company_email=company_profile["company_email"],
                company_trn=company_profile["company_trn"],
                customer_name=customer.name,
                customer_phone=customer.phone,
                customer_address=f"{customer.area}, {customer.address}".strip(", "),
                customer_trn=customer.trn or "",
                subtotal=subtotal,
                discount_amount=total_discount,
                taxable_amount=total_taxable,
                tax_amount=total_tax,
                total_amount=total_amount,
                status=InvoiceStatus.ISSUED,
                notes=(notes or "").strip(),
                created_by=created_by,
                updated_by=created_by,
            )

            for l in validated_lines:
                pkg_name = l["packaging_unit"].get_name_display() if l["packaging_unit"] else "Pieces"
                eggs_per_unit = resolve_unit_eggs_for_product(l["product"], l["packaging_unit"])
                cost_price, is_est = resolve_current_unit_cost(l["product"], l["packaging_unit"], parsed_date)
                batch = l["batch"]
                resolved_country = (
                    (batch.country_of_origin if batch and batch.country_of_origin_id else None)
                    or l["country_of_origin"]
                )
                resolved_supplier = batch.origin_supplier if batch and batch.origin_supplier_id else None
                prod_batch_num = (
                    batch.production_batch.production_number
                    if batch and batch.production_batch_id
                    else (batch.batch_number if batch else "")
                )

                InvoiceItem.objects.create(
                    invoice=invoice,
                    product=l["product"],
                    product_name=l["product"].name,
                    product_code=l["product"].product_code,
                    egg_type=l["product"].get_egg_type_display(),
                    size=l["product"].get_size_display(),
                    country_of_origin=resolved_country,
                    country_of_origin_name=resolved_country.name if resolved_country else "",
                    stock_batch=batch,
                    production_batch_number=prod_batch_num,
                    source_supplier=resolved_supplier,
                    source_supplier_name=resolved_supplier.name if resolved_supplier else "",
                    packaging_unit=l["packaging_unit"],
                    packaging_unit_name=pkg_name,
                    eggs_per_unit=eggs_per_unit,
                    quantity=l["quantity"],
                    base_quantity=l["base_quantity"],
                    unit_price=l["unit_price"],
                    discount=l["discount"],
                    taxable_amount=l["taxable"],
                    tax_rate=l["tax_rate"],
                    tax_amount=l["tax_amount"],
                    line_total=l["line_total"],
                    cost_price=cost_price,
                    is_cost_estimated=is_est,
                )

                if stock_treatment == ManualStockTreatment.DEDUCT_NOW:
                    StockMovement.objects.create(
                        product=l["product"],
                        batch=batch,
                        source_location=source_loc,
                        destination_location=customer_loc,
                        movement_type=MovementType.SALE,
                        quantity=l["quantity"],
                        packaging_unit=l["packaging_unit"],
                        base_quantity=l["base_quantity"],
                        reference_number=f"MINV-{clean_num}",
                        notes=f"Manual Invoice {clean_num} ({reason_text[:120]})",
                        created_by=created_by,
                    )

            if stock_treatment == ManualStockTreatment.DEDUCT_NOW:
                for prod_id in required_eggs_by_product:
                    prod_obj = Product.objects.get(id=prod_id)
                    if get_location_balance(source_loc, product=prod_obj) < 0:
                        raise ValidationError(
                            {"items": f"Concurrent stock conflict for '{prod_obj.name}'."}
                        )

            # Payment integration (reuse existing payment_service, never duplicate)
            payment_created_num = None
            if payment_mode_clean in (PaymentMethod.CASH, PaymentMethod.CARD, PaymentMethod.BANK_TRANSFER):
                from .payment_service import record_payment

                if paid_amount is None or str(paid_amount).strip() == "":
                    pay_amt = total_amount
                else:
                    pay_amt = Decimal(str(paid_amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

                if pay_amt <= Decimal("0.00"):
                    raise ValidationError({"paid_amount": "Paid amount must be greater than zero for cash/card/bank payments."})
                if pay_amt > total_amount:
                    raise ValidationError(
                        {"paid_amount": f"Paid amount ({pay_amt} AED) cannot exceed invoice total ({total_amount} AED)."}
                    )

                tx_pay_date = payment_date or parsed_date
                if isinstance(tx_pay_date, str):
                    try:
                        tx_pay_date = datetime.date.fromisoformat(tx_pay_date.strip())
                    except ValueError:
                        raise ValidationError({"payment_date": "Invalid payment date format. Expected YYYY-MM-DD."})

                pay_obj = record_payment(
                    customer=customer,
                    amount=pay_amt,
                    payment_method=payment_mode_clean,
                    received_by=created_by,
                    payment_date=tx_pay_date,
                    reference_number=(payment_reference or clean_num).strip(),
                    notes=f"Collection recorded with Manual Invoice {clean_num}",
                    idempotency_key=_make_scoped_idempotency_key("MINV-PAY", clean_key),
                    invoice_allocations=[{"invoice_id": str(invoice.id), "amount": str(pay_amt)}],
                )
                payment_created_num = pay_obj.payment_number
                invoice.refresh_from_db()

            elif payment_mode_clean == "ALREADY_RECORDED" and existing_payment_id:
                from .payment_service import allocate_payment

                existing_pay = Payment.objects.filter(id=existing_payment_id, customer=customer).first()
                if not existing_pay:
                    raise ValidationError({"existing_payment_id": "Selected existing payment was not found for this customer."})
                alloc_amt = min(existing_pay.unallocated_amount, total_amount)
                if alloc_amt <= Decimal("0.00"):
                    raise ValidationError({"existing_payment_id": "Selected payment has no remaining unallocated balance."})
                allocate_payment(existing_pay, [{"invoice_id": str(invoice.id), "amount": str(alloc_amt)}])
                payment_created_num = existing_pay.payment_number
                if existing_pay.payment_method in InvoicePaymentMode.values:
                    invoice.payment_mode = existing_pay.payment_method
                    invoice.save(update_fields=["payment_mode", "updated_at"])
                invoice.refresh_from_db()

            InvoiceAuditLog.objects.create(
                invoice=invoice,
                action=InvoiceAuditAction.CREATED,
                actor=created_by,
                reason=reason_text,
                changes={
                    "source": InvoiceSource.MANUAL,
                    "invoice_number": clean_num,
                    "invoice_date": str(parsed_date),
                    "stock_treatment": stock_treatment,
                    "payment_mode": payment_mode_clean,
                    "payment_number": payment_created_num,
                    "total_amount": str(total_amount),
                },
            )
            return invoice
    except IntegrityError:
        if clean_key:
            existing_by_key = Invoice.objects.filter(idempotency_key=clean_key).first()
            if existing_by_key:
                return existing_by_key
        raise ValidationError(
            {"invoice_number": f"Invoice number '{clean_num}' already exists. Please use a unique invoice number."}
        )


def update_manual_invoice(
    invoice: Invoice,
    data: dict,
    updated_by: User,
    attachment=None,
) -> Invoice:
    """
    Controlled edit of a Manual Sales Invoice by authorized roles (Owner/Manager/Accountant).
    Automatic invoices cannot be edited. Every change is logged in InvoiceAuditLog.
    """
    if not updated_by or updated_by.role not in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT):
        raise ValidationError({"detail": "Only Owners, Managers, or Accountants can edit manual invoices."})
    if invoice.source != InvoiceSource.MANUAL:
        raise ValidationError({"detail": "Automatic system invoices are immutable and cannot be edited."})
    if invoice.status == InvoiceStatus.CANCELLED:
        raise ValidationError({"detail": "Cancelled invoices cannot be edited."})
    if invoice.status == InvoiceStatus.PAID:
        raise ValidationError({"detail": "Fully paid invoices cannot be edited. Use a Credit Note / Customer Return or Owner-approved reversal."})
    if (
        invoice.status == InvoiceStatus.PARTIALLY_PAID
        and "items" in data
        and data["items"] is not None
        and updated_by.role != UserRole.OWNER
    ):
        raise PermissionDenied("Only OWNER can approve item/amount corrections on partially paid invoices.")

    edit_reason = (data.get("edit_reason") or "").strip()
    if not edit_reason:
        raise ValidationError({"edit_reason": "A documented reason is required when editing a manual invoice."})

    validate_invoice_attachment(attachment)

    with transaction.atomic():
        locked_inv = Invoice.objects.select_for_update().get(id=invoice.id)
        diffs = {}

        if "invoice_number" in data and data["invoice_number"] is not None:
            new_num = _check_duplicate_invoice_number(data["invoice_number"], exclude_id=locked_inv.id)
            if new_num != locked_inv.invoice_number:
                diffs["invoice_number"] = {"from": locked_inv.invoice_number, "to": new_num}
                locked_inv.invoice_number = new_num

        if "invoice_date" in data and data["invoice_date"] is not None:
            new_date = _parse_invoice_date(data["invoice_date"])
            if new_date != locked_inv.invoice_date:
                diffs["invoice_date"] = {"from": str(locked_inv.invoice_date), "to": str(new_date)}
                locked_inv.invoice_date = new_date

        if "notes" in data and data["notes"] is not None:
            new_notes = str(data["notes"]).strip()
            if new_notes != locked_inv.notes:
                diffs["notes"] = {"from": locked_inv.notes, "to": new_notes}
                locked_inv.notes = new_notes

        if "manual_entry_reason" in data and data["manual_entry_reason"] is not None:
            new_reason = str(data["manual_entry_reason"]).strip()
            if new_reason and new_reason != locked_inv.manual_entry_reason:
                diffs["manual_entry_reason"] = {"from": locked_inv.manual_entry_reason, "to": new_reason}
                locked_inv.manual_entry_reason = new_reason

        if "customer_trn" in data and data["customer_trn"] is not None:
            new_trn = str(data["customer_trn"]).strip()
            if new_trn != locked_inv.customer_trn:
                diffs["customer_trn"] = {"from": locked_inv.customer_trn, "to": new_trn}
                locked_inv.customer_trn = new_trn

        if attachment:
            diffs["attachment"] = {"from": locked_inv.attachment.name if locked_inv.attachment else "", "to": attachment.name}
            locked_inv.attachment = attachment

        if "items" in data and data["items"] is not None:
            if locked_inv.stock_treatment == ManualStockTreatment.DEDUCT_NOW:
                raise ValidationError(
                    {
                        "items": (
                            "Line items cannot be edited after stock has already been deducted by this manual invoice."
                        )
                    }
                )
            items_data = data["items"]
            if not items_data:
                raise ValidationError({"items": "Invoice must contain at least one item."})

            new_lines = []
            for idx, line in enumerate(items_data, start=1):
                product = Product.objects.filter(id=line["product_id"]).first()
                if not product:
                    raise ValidationError({"items": f"Line {idx}: Product not found."})
                packaging_unit = None
                if line.get("packaging_unit_id"):
                    packaging_unit = PackagingUnit.objects.filter(id=line["packaging_unit_id"]).first()
                origin_country = None
                if line.get("country_of_origin_id"):
                    origin_country = CountryOfOrigin.objects.filter(id=line["country_of_origin_id"]).first()
                quantity = int(line["quantity"])
                if quantity <= 0:
                    raise ValidationError({"items": f"Line {idx}: Quantity must be greater than zero."})
                unit_price = Decimal(str(line["unit_price"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                if unit_price <= Decimal("0.00"):
                    raise ValidationError({"items": f"Line {idx}: Unit price must be greater than zero."})
                discount_val = Decimal(str(line.get("discount") or "0.00")).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                tax_rate_val = Decimal(str(line.get("tax_rate", str(DEFAULT_VAT_RATE)))).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                gross, disc, taxable, tax, line_total = calculate_line_amounts(
                    quantity, unit_price, discount_val, tax_rate_val
                )
                new_lines.append({
                    "product": product,
                    "packaging_unit": packaging_unit,
                    "country_of_origin": origin_country,
                    "quantity": quantity,
                    "base_quantity": calculate_base_quantity(quantity, packaging_unit, product=product),
                    "unit_price": unit_price,
                    "discount": disc,
                    "taxable": taxable,
                    "tax_rate": tax_rate_val,
                    "tax_amount": tax,
                    "line_total": line_total,
                    "gross": gross,
                })

            new_subtotal = sum((l["gross"] for l in new_lines), Decimal("0.00"))
            new_discount = sum((l["discount"] for l in new_lines), Decimal("0.00"))
            new_taxable = sum((l["taxable"] for l in new_lines), Decimal("0.00"))
            new_tax = sum((l["tax_amount"] for l in new_lines), Decimal("0.00"))
            new_total = sum((l["line_total"] for l in new_lines), Decimal("0.00"))

            min_allowed = locked_inv.total_paid + locked_inv.total_credited
            if new_total < min_allowed:
                raise ValidationError(
                    {
                        "items": (
                            f"Updated invoice total ({new_total} AED) cannot be less than "
                            f"already confirmed payments + credit notes ({min_allowed} AED)."
                        )
                    }
                )

            diffs["total_amount"] = {"from": str(locked_inv.total_amount), "to": str(new_total)}
            locked_inv.items.all().delete()
            for l in new_lines:
                pkg_name = l["packaging_unit"].get_name_display() if l["packaging_unit"] else "Pieces"
                eggs_per_unit = resolve_unit_eggs_for_product(l["product"], l["packaging_unit"])
                cost_price, is_est = resolve_current_unit_cost(l["product"], l["packaging_unit"], locked_inv.invoice_date)
                InvoiceItem.objects.create(
                    invoice=locked_inv,
                    product=l["product"],
                    product_name=l["product"].name,
                    product_code=l["product"].product_code,
                    egg_type=l["product"].get_egg_type_display(),
                    size=l["product"].get_size_display(),
                    country_of_origin=l["country_of_origin"],
                    country_of_origin_name=l["country_of_origin"].name if l["country_of_origin"] else "",
                    packaging_unit=l["packaging_unit"],
                    packaging_unit_name=pkg_name,
                    eggs_per_unit=eggs_per_unit,
                    quantity=l["quantity"],
                    base_quantity=l["base_quantity"],
                    unit_price=l["unit_price"],
                    discount=l["discount"],
                    taxable_amount=l["taxable"],
                    tax_rate=l["tax_rate"],
                    tax_amount=l["tax_amount"],
                    line_total=l["line_total"],
                    cost_price=cost_price,
                    is_cost_estimated=is_est,
                )

            locked_inv.subtotal = new_subtotal
            locked_inv.discount_amount = new_discount
            locked_inv.taxable_amount = new_taxable
            locked_inv.tax_amount = new_tax
            locked_inv.total_amount = new_total
            settled_amt = locked_inv.total_paid + locked_inv.total_credited
            if settled_amt >= new_total and new_total > Decimal("0.00"):
                locked_inv.status = InvoiceStatus.PAID
            elif settled_amt > Decimal("0.00"):
                locked_inv.status = InvoiceStatus.PARTIALLY_PAID
            else:
                locked_inv.status = InvoiceStatus.ISSUED

        locked_inv.updated_by = updated_by
        locked_inv.save()

        InvoiceAuditLog.objects.create(
            invoice=locked_inv,
            action=InvoiceAuditAction.UPDATED,
            actor=updated_by,
            reason=edit_reason,
            changes=diffs,
        )
        return locked_inv


def reconcile_manual_reference(
    invoice: Invoice,
    external_reference: str,
    reason: str,
    actor: User,
    attachment=None,
) -> Invoice:
    """
    Scenario C: Safely reconciles a handwritten/paper invoice reference & scan onto
    an existing CRM invoice without creating duplicate sales, stock movements, or payments.
    """
    if not actor or actor.role not in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT):
        raise ValidationError({"detail": "Only Owners, Managers, or Accountants can reconcile invoices."})
    if invoice.status == InvoiceStatus.CANCELLED:
        raise ValidationError({"detail": "Cannot reconcile a cancelled invoice."})

    clean_ref = _check_duplicate_invoice_number(external_reference, exclude_id=invoice.id)
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"reason": "A reconciliation reason is required."})

    validate_invoice_attachment(attachment)

    with transaction.atomic():
        locked_inv = Invoice.objects.select_for_update().get(id=invoice.id)
        prev_ref = locked_inv.external_reference
        locked_inv.external_reference = clean_ref
        locked_inv.manual_entry_reason = clean_reason
        if attachment:
            locked_inv.attachment = attachment
        locked_inv.updated_by = actor
        locked_inv.save()

        InvoiceAuditLog.objects.create(
            invoice=locked_inv,
            action=InvoiceAuditAction.RECONCILED,
            actor=actor,
            reason=clean_reason,
            changes={
                "external_reference": {"from": prev_ref, "to": clean_ref},
                "attachment": attachment.name if attachment else None,
            },
        )
        return locked_inv


def void_invoice(
    *,
    invoice: Invoice,
    actor: User,
    reason: str,
) -> Invoice:
    """
    Owner-only invoice void / cancellation workflow.
    Preserves the original invoice and audit trail, blocks double cancellation,
    requires reversing any confirmed payments first (never silently deletes payments
    or allocations), and creates compensating REVERSAL stock movements for any
    SALE movements deducted by this invoice.
    """
    if not actor or actor.role != UserRole.OWNER:
        raise ValidationError({"error": "Only the Owner is authorized to void or cancel invoices."})

    clean_reason = (reason or "").strip()
    if len(clean_reason) < 3:
        raise ValidationError({"reason": "A cancellation reason (at least 3 characters) is required."})

    with transaction.atomic():
        locked_inv = Invoice.objects.select_for_update().get(id=invoice.id)

        if locked_inv.status == InvoiceStatus.CANCELLED:
            raise ValidationError({"detail": f"Invoice {locked_inv.invoice_number} is already voided/cancelled."})

        # Check confirmed payment allocations — require proper payment reversal first
        confirmed_allocs = list(
            PaymentAllocation.objects.filter(
                invoice=locked_inv,
                payment__status=PaymentStatus.CONFIRMED,
            ).select_related("payment")
        )
        if confirmed_allocs:
            pay_nums = sorted({a.payment.payment_number for a in confirmed_allocs})
            raise ValidationError(
                {
                    "detail": (
                        f"Cannot void invoice {locked_inv.invoice_number} because it has confirmed payment(s) "
                        f"({', '.join(pay_nums)}). Reverse the linked payment(s) first via Payments & Collections."
                    )
                }
            )

        # Collect linked SALE stock movements (via DeliveryItem and/or manual DEDUCT_NOW)
        sale_movements_by_id = {}
        if locked_inv.delivery_id:
            for d_item in DeliveryItem.objects.filter(
                delivery_id=locked_inv.delivery_id,
                movement__isnull=False,
            ).select_related("movement", "movement__source_location", "movement__destination_location"):
                mov = d_item.movement
                if mov.movement_type == MovementType.SALE and not mov.is_reversed:
                    sale_movements_by_id[mov.id] = mov

        for mov in StockMovement.objects.filter(
            reference_number=locked_inv.invoice_number,
            movement_type=MovementType.SALE,
            is_reversed=False,
        ).select_related("source_location", "destination_location"):
            sale_movements_by_id[mov.id] = mov

        reversed_movement_refs = []
        for orig_id, orig_mov in sale_movements_by_id.items():
            orig = StockMovement.objects.select_for_update().get(id=orig_id)
            if orig.is_reversed:
                continue
            if orig.source_location_id and orig.destination_location_id:
                for loc_id in sorted([orig.source_location_id, orig.destination_location_id]):
                    StockLocation.objects.select_for_update().get(id=loc_id)

            rev_mov = StockMovement.objects.create(
                product=orig.product,
                batch=orig.batch,
                source_location=orig.destination_location,
                destination_location=orig.source_location,
                movement_type=MovementType.REVERSAL,
                quantity=orig.quantity,
                packaging_unit=orig.packaging_unit,
                base_quantity=orig.base_quantity,
                movement_date=timezone.localdate(),
                reference_number=f"VOID-{locked_inv.invoice_number}",
                reversal_reason=clean_reason,
                notes=f"Stock reversal for voided invoice {locked_inv.invoice_number}: {clean_reason}",
                created_by=actor,
            )
            orig.is_reversed = True
            orig.reversed_by_movement = rev_mov
            orig.reversal_reason = clean_reason
            orig.save(update_fields=["is_reversed", "reversed_by_movement", "reversal_reason"])
            reversed_movement_refs.append(rev_mov.reference_number)

        prev_status = locked_inv.status
        now_ts = timezone.now()
        locked_inv.status = InvoiceStatus.CANCELLED
        locked_inv.cancelled_by = actor
        locked_inv.cancelled_at = now_ts
        locked_inv.cancellation_reason = clean_reason
        locked_inv.updated_by = actor
        locked_inv.save(
            update_fields=[
                "status",
                "cancelled_by",
                "cancelled_at",
                "cancellation_reason",
                "updated_by",
                "updated_at",
            ]
        )

        InvoiceAuditLog.objects.create(
            invoice=locked_inv,
            action=InvoiceAuditAction.CANCELLED,
            actor=actor,
            reason=clean_reason,
            changes={
                "previous_status": prev_status,
                "new_status": InvoiceStatus.CANCELLED,
                "cancelled_at": now_ts.isoformat(),
                "reversed_stock_movements": len(reversed_movement_refs),
            },
        )
        return locked_inv


# ---------------------------------------------------------------------------
# Professional ReportLab PDF Invoice Generator
# ---------------------------------------------------------------------------
def generate_invoice_pdf(invoice: Invoice) -> bytes:
    """
    Renders a UAE VAT compliant, high-resolution commercial Tax Invoice PDF
    using ReportLab. Supports both Automatic and Manual Tax Invoices.
    """
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
        KeepTogether,
    )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=14 * mm,
    )

    styles = getSampleStyleSheet()

    invoice_header_style = ParagraphStyle(
        "InvoiceHeader",
        parent=styles["Normal"],
        fontSize=17,
        leading=20,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#166534"),
        alignment=2,  # Right aligned
    )
    meta_style = ParagraphStyle(
        "MetaText",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#475569"),
    )
    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9.5,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )
    table_header_right_style = ParagraphStyle(
        "TableHeaderRight",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9.5,
        fontName="Helvetica-Bold",
        alignment=2,
        textColor=colors.white,
    )
    table_body_style = ParagraphStyle(
        "TableBody",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#1e293b"),
    )
    table_num_style = ParagraphStyle(
        "TableNum",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        alignment=2,
        textColor=colors.HexColor("#1e293b"),
    )

    story = []

    # 1. Header: Company Logo + Configured/Verified Company Info + Invoice Label
    company_profile = get_company_tax_profile()
    company_name = company_profile["company_name"]
    company_address = company_profile["company_address"]
    company_phone = company_profile["company_phone"]
    company_email = company_profile["company_email"]
    company_trn = company_profile["company_trn"]

    logo = get_company_logo_flowable(width_mm=15, height_mm=15)
    company_info_html = (
        f"<b>{company_name}</b><br/>{company_address}<br/>"
        f"Phone: {company_phone} • Email: {company_email}<br/>"
        f"<b>TRN:</b> {company_trn}"
    )
    if logo:
        brand_col = Table([[logo, Paragraph(company_info_html, meta_style)]], colWidths=[18 * mm, 92 * mm])
        brand_col.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
    else:
        brand_col = Paragraph(company_info_html, meta_style)

    source_badge = "MANUAL TAX INVOICE" if invoice.source == InvoiceSource.MANUAL else "TAX INVOICE"
    header_data = [
        [
            brand_col,
            Paragraph(
                f"<b>{source_badge}</b><br/><font size=8.5 color='#475569'>UAE VAT (5%) Standard Supply</font>",
                invoice_header_style,
            ),
        ]
    ]
    header_table = Table(header_data, colWidths=[110 * mm, 72 * mm])
    header_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 3.5 * mm))

    # Divider bar
    divider = Table([[""]], colWidths=[182 * mm], rowHeights=[2])
    divider.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#166534")),
        ("PADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(divider)
    story.append(Spacer(1, 4 * mm))

    # 2. Bill To & Invoice Meta
    cust = invoice.customer
    cust_name = invoice.customer_name or cust.name
    cust_phone = invoice.customer_phone or cust.phone
    cust_address = invoice.customer_address or f"{cust.area}, {cust.address}".strip(", ")
    cust_trn = invoice.customer_trn or cust.trn or ""

    bill_to_lines = [
        "<b>BILL TO:</b>",
        f"<b>{cust_name}</b>",
        f"Contact: {cust.contact_person or cust_name}",
        f"Phone: {cust_phone}",
        f"Area / Address: {cust_address}",
    ]
    if cust_trn:
        bill_to_lines.append(f"<b>Customer TRN:</b> {cust_trn}")
    bill_to_text = "<br/>".join(bill_to_lines)

    order_num_str = invoice.sales_order.order_number if invoice.sales_order else "N/A"
    del_num_str = invoice.delivery.delivery_number if invoice.delivery else "N/A"
    meta_lines = [
        f"<b>Invoice No:</b> {invoice.invoice_number}",
        f"<b>Invoice Date:</b> {invoice.invoice_date}",
        f"<b>Entry Source:</b> {invoice.get_source_display()}",
    ]
    if invoice.external_reference:
        meta_lines.append(f"<b>Paper / Manual Ref:</b> {invoice.external_reference}")
    if invoice.sales_order:
        meta_lines.append(f"<b>Sales Order Ref:</b> {order_num_str}")
    if invoice.delivery:
        meta_lines.append(f"<b>Delivery Ref:</b> {del_num_str}")
    meta_lines.append(f"<b>Payment Method:</b> {invoice.get_payment_mode_display().upper()}")
    meta_lines.append(f"<b>Payment Status:</b> {invoice.get_status_display().upper()}")
    invoice_meta_text = "<br/>".join(meta_lines)

    info_data = [
        [
            Paragraph(bill_to_text, meta_style),
            Paragraph(invoice_meta_text, meta_style),
        ]
    ]
    info_table = Table(info_data, colWidths=[106 * mm, 76 * mm])
    info_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#f8fafc")),
        ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#f8fafc")),
        ("BOX", (0, 0), (0, 0), 0.5, colors.HexColor("#e2e8f0")),
        ("BOX", (1, 0), (1, 0), 0.5, colors.HexColor("#e2e8f0")),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 5 * mm))

    # 3. Itemized Products Table (colWidths sum exactly to 182 mm)
    items_header = [
        Paragraph("#", table_header_style),
        Paragraph("Product & Origin", table_header_style),
        Paragraph("Unit", table_header_style),
        Paragraph("Qty", table_header_right_style),
        Paragraph("Price", table_header_right_style),
        Paragraph("Disc", table_header_right_style),
        Paragraph("Taxable", table_header_right_style),
        Paragraph("VAT (5%)", table_header_right_style),
        Paragraph("Total (AED)", table_header_right_style),
    ]
    table_rows = [items_header]

    for idx, itm in enumerate(invoice.items.all(), start=1):
        sub_details = [itm.product_code]
        if itm.egg_type or itm.size:
            sub_details.append(" / ".join(p for p in [itm.egg_type, itm.size] if p))
        if itm.country_of_origin_name:
            sub_details.append(f"Origin: {itm.country_of_origin_name}")
        sub_line = " • ".join(p for p in sub_details if p)

        qty_display = str(itm.quantity)
        if itm.base_quantity and itm.base_quantity != itm.quantity:
            qty_display += f"<br/><font size=6 color='#64748b'>{itm.base_quantity:,} eggs</font>"

        table_rows.append([
            Paragraph(str(idx), table_body_style),
            Paragraph(f"<b>{itm.product_name}</b><br/><font size=6.5 color='#64748b'>{sub_line}</font>", table_body_style),
            Paragraph(itm.packaging_unit_name, table_body_style),
            Paragraph(qty_display, table_num_style),
            Paragraph(f"{itm.unit_price:.2f}", table_num_style),
            Paragraph(f"{itm.discount:.2f}", table_num_style),
            Paragraph(f"{itm.taxable_amount:.2f}", table_num_style),
            Paragraph(f"{itm.tax_amount:.2f}<br/><font size=6 color='#64748b'>({itm.tax_rate:.0f}%)</font>", table_num_style),
            Paragraph(f"<b>{itm.line_total:.2f}</b>", table_num_style),
        ])

    items_table = Table(
        table_rows,
        colWidths=[
            7 * mm,    # #
            48 * mm,   # Product & Origin
            18 * mm,   # Unit
            15 * mm,   # Qty
            18 * mm,   # Price
            13 * mm,   # Disc
            20 * mm,   # Taxable
            18 * mm,   # VAT
            25 * mm,   # Total (sum = 182 mm)
        ],
        repeatRows=1,
    )
    items_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#166534")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
    ]))
    story.append(items_table)
    story.append(Spacer(1, 4 * mm))

    # 4. Financial Totals & Payment Summary Table
    total_paid = invoice.total_paid
    outstanding = invoice.outstanding_balance
    totals_data = [
        [Paragraph("Subtotal (Gross):", meta_style), Paragraph(f"{invoice.subtotal:.2f} AED", table_num_style)],
        [Paragraph("Discounts Allowed:", meta_style), Paragraph(f"- {invoice.discount_amount:.2f} AED", table_num_style)],
        [Paragraph("Total Taxable Value:", meta_style), Paragraph(f"{invoice.taxable_amount:.2f} AED", table_num_style)],
        [Paragraph("UAE VAT (5.00%):", meta_style), Paragraph(f"{invoice.tax_amount:.2f} AED", table_num_style)],
        [
            Paragraph("<b>NET PAYABLE TOTAL:</b>", table_body_style),
            Paragraph(f"<b><font size=10 color='#166534'>{invoice.total_amount:.2f} AED</font></b>", table_num_style),
        ],
        [Paragraph("Amount Paid:", meta_style), Paragraph(f"{total_paid:.2f} AED", table_num_style)],
        [Paragraph("<b>Balance Due:</b>", table_body_style), Paragraph(f"<b>{outstanding:.2f} AED</b>", table_num_style)],
    ]
    totals_table = Table(totals_data, colWidths=[40 * mm, 35 * mm])
    totals_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("LINEBELOW", (0, 4), (-1, 4), 1.5, colors.HexColor("#166534")),
        ("LINEABOVE", (0, 4), (-1, 4), 1, colors.HexColor("#cbd5e1")),
        ("BACKGROUND", (0, 4), (-1, 4), colors.HexColor("#f0fdf4")),
        ("PADDING", (0, 0), (-1, -1), 3),
    ]))

    confirmed_allocs = list(
        invoice.allocations.filter(payment__status="CONFIRMED").select_related("payment")
    )
    if invoice.status == InvoiceStatus.PAID and outstanding == Decimal("0.00"):
        terms_text = (
            f"<b>Terms:</b> Paid in full ({invoice.get_payment_mode_display()}). "
            "Eggs inspected and accepted in good cold-chain condition upon delivery."
        )
    else:
        terms_text = (
            "<b>Terms:</b> Payment due as per credit agreement. "
            "Eggs inspected and accepted in good cold-chain condition upon delivery."
        )
    terms_parts = [terms_text]
    if confirmed_allocs:
        alloc_summary = ", ".join(
            f"{al.payment.payment_number} ({al.payment.get_payment_method_display()}: {al.allocated_amount:.2f} AED)"
            for al in confirmed_allocs
        )
        terms_parts.append(f"<b>Confirmed Payment(s):</b> {alloc_summary}")
    if invoice.notes:
        terms_parts.append(f"<b>Notes:</b> {invoice.notes}")
    if invoice.source == InvoiceSource.MANUAL and invoice.manual_entry_reason:
        terms_parts.append(f"<b>Manual Entry Note:</b> {invoice.manual_entry_reason}")

    totals_wrapper = Table(
        [[Paragraph("<br/><br/>".join(terms_parts), meta_style), totals_table]],
        colWidths=[107 * mm, 75 * mm],
    )
    totals_wrapper.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(KeepTogether(totals_wrapper))
    story.append(Spacer(1, 8 * mm))

    # 5. Signatures Footer
    issued_by_name = invoice.created_by.get_full_name() or invoice.created_by.email if invoice.created_by else "Authorized Staff"
    sig_data = [
        [
            Paragraph("____________________________<br/>Customer Authorized Signature & Stamp", meta_style),
            Paragraph(f"____________________________<br/>Issued By: {issued_by_name}", meta_style),
        ]
    ]
    sig_table = Table(sig_data, colWidths=[91 * mm, 91 * mm])
    sig_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(KeepTogether(sig_table))

    doc.build(story, canvasmaker=NumberedCanvas)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
