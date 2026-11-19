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
import io
import uuid
from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import (
    Customer,
    DailyClosing,
    DailyClosingStatus,
    Delivery,
    DeliveryItem,
    DeliveryStatus,
    Invoice,
    InvoiceItem,
    InvoiceStatus,
    MovementType,
    OrderStatus,
    PackagingUnit,
    Product,
    ProductPrice,
    SalesOrder,
    SalesOrderItem,
    SalesType,
    StockLocation,
    StockMovement,
    User,
    UserRole,
    Warehouse,
)
from .inventory_service import calculate_base_quantity, get_available_stock, get_location_balance

# Default UAE VAT rate
DEFAULT_VAT_RATE = Decimal(getattr(settings, "DEFAULT_TAX_RATE", "5.00"))


def generate_business_code(prefix: str, model_class, field_name: str) -> str:
    """
    Generates unique human-readable business identifiers:
    e.g. SO-20261109-0001, DEL-20261109-0001, INV-20261109-0001
    """
    date_str = timezone.localdate().strftime("%Y%m%d")
    count = model_class.objects.filter(**{f"{field_name}__startswith": f"{prefix}-{date_str}"}).count() + 1
    code = f"{prefix}-{date_str}-{count:04d}"
    while model_class.objects.filter(**{field_name: code}).exists():
        count += 1
        code = f"{prefix}-{date_str}-{count:04d}"
    return code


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

                base_quantity = calculate_base_quantity(quantity, packaging_unit)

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

            base_qty_delivered = calculate_base_quantity(qty_delivered, order_item.packaging_unit)

            # Concurrency & sufficiency check on source stock
            available_stock = get_available_stock(source_loc, order_item.product)
            if available_stock < base_qty_delivered:
                unit_name = order_item.packaging_unit.name if order_item.packaging_unit else "eggs"
                raise ValidationError(
                    {
                        "detail": (
                            f"Insufficient stock at '{source_loc.name}' for delivery. "
                            f"Required: {base_qty_delivered} eggs ({qty_delivered} {unit_name}), "
                            f"Available: {available_stock} eggs."
                        )
                    }
                )

            # Deduct stock through the immutable ledger
            movement = StockMovement.objects.create(
                product=order_item.product,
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

            delivered_order_items.append((order_item, qty_delivered, base_qty_delivered))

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
        invoice = generate_invoice_for_delivery(delivery, delivered_order_items, created_by=delivered_by or order.salesman)

        return delivery, invoice


def generate_invoice_for_delivery(
    delivery: Delivery,
    delivered_items_tuples: list,
    created_by: User = None,
) -> Invoice:
    """
    Generates an immutable tax invoice snapshot for a completed delivery.
    """
    customer = delivery.order.customer
    invoice_number = generate_business_code("INV", Invoice, "invoice_number")

    invoice = Invoice.objects.create(
        invoice_number=invoice_number,
        customer=customer,
        sales_order=delivery.order,
        delivery=delivery,
        invoice_date=delivery.delivery_date,
        status=InvoiceStatus.ISSUED,
        created_by=created_by or delivery.salesman,
    )

    subtotal = Decimal("0.00")
    total_discount = Decimal("0.00")
    total_taxable = Decimal("0.00")
    total_tax = Decimal("0.00")
    total_amount = Decimal("0.00")

    for order_item, qty_delivered, base_qty_delivered in delivered_items_tuples:
        # Proportionate discount if line was partially delivered
        proportion = Decimal(qty_delivered) / Decimal(order_item.quantity)
        line_discount = (order_item.discount * proportion).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        gross, disc, taxable, tax, line_total = calculate_line_amounts(
            qty_delivered, order_item.unit_price, line_discount, order_item.tax_rate
        )

        pkg_name = order_item.packaging_unit.get_name_display() if order_item.packaging_unit else "Pieces"
        cost_price, is_est = resolve_current_unit_cost(order_item.product, order_item.packaging_unit, invoice.invoice_date)

        InvoiceItem.objects.create(
            invoice=invoice,
            product=order_item.product,
            product_name=order_item.product.name,
            product_code=order_item.product.product_code,
            packaging_unit=order_item.packaging_unit,
            packaging_unit_name=pkg_name,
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
    **kwargs,
) -> tuple[SalesOrder, Delivery, Invoice]:
    """
    Executes an instant Over-The-Counter or direct van sale.
    Atomically:
      1. Validates salesman van stock on hand
      2. Creates SalesOrder (status=DELIVERED, type=DIRECT_SALE)
      3. Creates Delivery & DeliveryItems
      4. Creates StockMovement deducting directly from salesman van stock
      5. Creates finalized Tax Invoice with line item snapshots
    """
    if "customer_id" in kwargs and customer is None:
        customer = kwargs["customer_id"]
    if "salesman_id" in kwargs and salesman is None:
        salesman = kwargs["salesman_id"]
    if not idempotency_key and "idempotency_key" in kwargs:
        idempotency_key = kwargs["idempotency_key"]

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

            # 1. First Pass: Validate and calculate stock sufficiency
            validated_lines = []
            for line in items_data:
                product = Product.objects.get(id=line["product_id"])
                packaging_unit = None
                if line.get("packaging_unit_id"):
                    packaging_unit = PackagingUnit.objects.get(id=line["packaging_unit_id"])

                quantity = int(line["quantity"])
                if quantity <= 0:
                    raise ValidationError({"items": "Quantity must be greater than zero."})

                base_quantity = calculate_base_quantity(quantity, packaging_unit)

                # Check salesman van stock
                available = get_available_stock(salesman_loc, product)
                if available < base_quantity:
                    unit_str = packaging_unit.name if packaging_unit else "eggs"
                    raise ValidationError(
                        {
                            "items": (
                                f"Insufficient stock on van for '{product.name}'. "
                                f"Required: {base_quantity} eggs ({quantity} {unit_str}), "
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
            invoice = Invoice.objects.create(
                invoice_number=invoice_number,
                customer=customer,
                sales_order=order,
                delivery=delivery,
                invoice_date=timezone.localdate(),
                subtotal=subtotal,
                discount_amount=total_discount,
                taxable_amount=subtotal - total_discount,
                tax_amount=total_tax,
                total_amount=total_amount,
                status=InvoiceStatus.ISSUED,
                notes=notes.strip(),
                created_by=created_by or salesman,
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
                    source_location=salesman_loc,
                    destination_location=customer_loc,
                    movement_type=MovementType.SALE,
                    quantity=line["quantity"],
                    packaging_unit=line["packaging_unit"],
                    base_quantity=line["base_quantity"],
                    reference_number=f"DIR-{order_number}",
                    notes=f"Direct Sale to {customer.name}",
                    created_by=created_by or salesman,
                )

                DeliveryItem.objects.create(
                    delivery=delivery,
                    order_item=order_item,
                    quantity_delivered=line["quantity"],
                    base_quantity_delivered=line["base_quantity"],
                    movement=movement,
                )

                pkg_name = line["packaging_unit"].get_name_display() if line["packaging_unit"] else "Pieces"
                cost_price, is_est = resolve_current_unit_cost(line["product"], line["packaging_unit"], invoice.invoice_date)

                InvoiceItem.objects.create(
                    invoice=invoice,
                    product=line["product"],
                    product_name=line["product"].name,
                    product_code=line["product"].product_code,
                    packaging_unit=line["packaging_unit"],
                    packaging_unit_name=pkg_name,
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
# Professional ReportLab PDF Invoice Generator
# ---------------------------------------------------------------------------
def generate_invoice_pdf(invoice: Invoice) -> bytes:
    """
    Renders a compliant, high-resolution commercial Tax Invoice PDF
    using ReportLab.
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
        bottomMargin=12 * mm,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    company_title_style = ParagraphStyle(
        "CompanyTitle",
        parent=styles["Normal"],
        fontSize=15,
        leading=18,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#1e293b"),
    )
    invoice_header_style = ParagraphStyle(
        "InvoiceHeader",
        parent=styles["Normal"],
        fontSize=18,
        leading=22,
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
        fontSize=8,
        leading=10,
        fontName="Helvetica-Bold",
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

    # 1. Header: Company Info + Invoice Label
    company_name = getattr(settings, "COMPANY_NAME", "JADEED AL JAZEERA EGG TRADING LLC")
    company_address = getattr(settings, "COMPANY_ADDRESS", "Al Aweer Fruit & Vegetable Market Zone C, Dubai, UAE")
    company_phone = getattr(settings, "COMPANY_PHONE", "+971 4 333 4567")
    company_email = getattr(settings, "COMPANY_EMAIL", "sales@jadeedaljazeera.ae")
    company_trn = getattr(settings, "COMPANY_TRN", "100234567800003")

    header_data = [
        [
            Paragraph(f"<b>{company_name}</b><br/>{company_address}<br/>Phone: {company_phone} • Email: {company_email}<br/><b>TRN:</b> {company_trn}", meta_style),
            Paragraph("<b>TAX INVOICE</b><br/><font size=10 color='#475569'>فاتورة ضريبية</font>", invoice_header_style),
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
    story.append(Spacer(1, 4 * mm))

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
    bill_to_text = f"""<b>BILL TO:</b><br/>
<b>{cust.name}</b><br/>
Contact: {cust.contact_person or cust.name}<br/>
Phone: {cust.phone}<br/>
Area / Address: {cust.area}, {cust.address}
"""
    order_num_str = invoice.sales_order.order_number if invoice.sales_order else "N/A"
    del_num_str = invoice.delivery.delivery_number if invoice.delivery else "N/A"

    invoice_meta_text = f"""<b>Invoice No:</b> {invoice.invoice_number}<br/>
<b>Invoice Date:</b> {invoice.invoice_date}<br/>
<b>Sales Order Ref:</b> {order_num_str}<br/>
<b>Delivery Ref:</b> {del_num_str}<br/>
<b>Payment Status:</b> {invoice.get_status_display().upper()}
"""

    info_data = [
        [
            Paragraph(bill_to_text, meta_style),
            Paragraph(invoice_meta_text, meta_style),
        ]
    ]
    info_table = Table(info_data, colWidths=[110 * mm, 72 * mm])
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

    # 3. Itemized Products Table
    items_header = [
        Paragraph("#", table_header_style),
        Paragraph("Product Description", table_header_style),
        Paragraph("Unit", table_header_style),
        Paragraph("Qty", table_num_style),
        Paragraph("Unit Price", table_num_style),
        Paragraph("Discount", table_num_style),
        Paragraph("Taxable", table_num_style),
        Paragraph("VAT 5%", table_num_style),
        Paragraph("Total (AED)", table_num_style),
    ]
    table_rows = [items_header]

    for idx, itm in enumerate(invoice.items.all(), start=1):
        table_rows.append([
            Paragraph(str(idx), table_body_style),
            Paragraph(f"<b>{itm.product_name}</b><br/><font size=6.5 color='#64748b'>{itm.product_code}</font>", table_body_style),
            Paragraph(itm.packaging_unit_name, table_body_style),
            Paragraph(str(itm.quantity), table_num_style),
            Paragraph(f"{itm.unit_price:.2f}", table_num_style),
            Paragraph(f"{itm.discount:.2f}", table_num_style),
            Paragraph(f"{itm.taxable_amount:.2f}", table_num_style),
            Paragraph(f"{itm.tax_amount:.2f}", table_num_style),
            Paragraph(f"<b>{itm.line_total:.2f}</b>", table_num_style),
        ])

    items_table = Table(
        table_rows,
        colWidths=[
            8 * mm,    # #
            56 * mm,   # Desc
            20 * mm,   # Unit
            12 * mm,   # Qty
            20 * mm,   # Price
            16 * mm,   # Disc
            22 * mm,   # Taxable
            14 * mm,   # VAT
            24 * mm,   # Total
        ],
    )
    items_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#166534")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
    ]))
    story.append(items_table)
    story.append(Spacer(1, 4 * mm))

    # 4. Financial Totals Table
    totals_data = [
        [Paragraph("Subtotal (Gross):", meta_style), Paragraph(f"{invoice.subtotal:.2f} AED", table_num_style)],
        [Paragraph("Discounts Allowed:", meta_style), Paragraph(f"- {invoice.discount_amount:.2f} AED", table_num_style)],
        [Paragraph("Total Taxable Value:", meta_style), Paragraph(f"{invoice.taxable_amount:.2f} AED", table_num_style)],
        [Paragraph("UAE VAT (5.00%):", meta_style), Paragraph(f"{invoice.tax_amount:.2f} AED", table_num_style)],
        [
            Paragraph("<b>NET PAYABLE TOTAL:</b>", table_body_style),
            Paragraph(f"<b><font size=10 color='#166534'>{invoice.total_amount:.2f} AED</font></b>", table_num_style),
        ],
    ]
    totals_table = Table(totals_data, colWidths=[40 * mm, 35 * mm])
    totals_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("LINEBELOW", (0, -1), (-1, -1), 1.5, colors.HexColor("#166534")),
        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.HexColor("#cbd5e1")),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#f0fdf4")),
        ("PADDING", (0, 0), (-1, -1), 3),
    ]))

    totals_wrapper = Table(
        [[Paragraph("<b>Terms:</b> Payment due as per credit agreement. Eggs inspected and accepted in good cold-chain condition upon delivery.", meta_style), totals_table]],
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
    sig_data = [
        [
            Paragraph("____________________________<br/>Customer Authorized Signature & Stamp", meta_style),
            Paragraph("____________________________<br/>Delivered by Sales Representative", meta_style),
        ]
    ]
    sig_table = Table(sig_data, colWidths=[91 * mm, 91 * mm])
    sig_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(KeepTogether(sig_table))

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
