"""
Purchase Order Management Service — Phase 1.

Implements:
  - Atomic creation and updating of Purchase Orders with line items
  - Strict validation of quantities, prices, discounts, and VAT
  - Packaging unit conversion into base egg counts
  - Safe, audited state machine transitions:
      DRAFT -> SUBMITTED -> APPROVED -> PARTIALLY_RECEIVED -> COMPLETED
      (with support for REJECTED and CANCELLED)
  - Collision-safe unique PO number generation (e.g. PO-20261111-0001)
  - Audit trails for creation, submission, approval, rejection, and cancellation
"""

from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied

from .models import (
    PackagingUnit,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderStatus,
    Supplier,
    User,
    UserRole,
    Warehouse,
)
from .inventory_service import calculate_base_quantity
from .sales_service import generate_business_code

DEFAULT_PURCHASE_VAT_RATE = Decimal("5.00")
ZERO_DECIMAL = Decimal("0.00")
CENT_DECIMAL = Decimal("0.01")


def recalculate_purchase_order_totals(po: PurchaseOrder, save: bool = True) -> PurchaseOrder:
    """
    Recalculates line item and order-level financials:
      - Line Gross = Quantity * Unit Price
      - Line Subtotal = Line Gross - Line Discount
      - Line VAT = Line Subtotal * (Line VAT Rate / 100)
      - Line Total = Line Subtotal + Line VAT
      - PO Subtotal = Sum of Line Subtotals
      - Taxable Subtotal = PO Subtotal - PO Discount
      - PO VAT = Sum of per-item VATs computed after proportional allocation of PO Discount
      - PO Total = Taxable Subtotal + PO VAT
    """
    if Decimal(str(po.vat_rate or "0.00")) < ZERO_DECIMAL:
        raise ValidationError({"vat_rate": "VAT rate cannot be negative."})

    computed_items = []
    total_line_subtotal = ZERO_DECIMAL
    total_line_vat = ZERO_DECIMAL

    for item in po.items.all():
        qty = Decimal(str(item.quantity))
        price = Decimal(str(item.unit_price))
        disc = Decimal(str(item.discount or "0.00"))
        vat_r = Decimal(str(item.vat_rate if item.vat_rate is not None else po.vat_rate))

        if qty <= 0:
            raise ValidationError({"items": f"Item {item.product.name} quantity must be greater than zero."})
        if price < 0:
            raise ValidationError({"items": f"Item {item.product.name} unit price cannot be negative."})
        if disc < 0:
            raise ValidationError({"items": f"Line discount for {item.product.name} cannot be negative."})
        if vat_r < 0:
            raise ValidationError({"items": f"VAT rate for {item.product.name} cannot be negative."})

        gross = (qty * price).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)
        if disc > gross:
            raise ValidationError({"items": f"Line discount for {item.product.name} cannot exceed gross amount ({gross})."})

        item_subtotal = (gross - disc).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)
        item_vat = (item_subtotal * vat_r / Decimal("100.00")).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)
        item_total = (item_subtotal + item_vat).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)

        # Update base egg quantity using existing conversion logic
        item.base_quantity = calculate_base_quantity(item.quantity, item.packaging_unit)
        item.subtotal = item_subtotal
        item.vat_amount = item_vat
        item.total = item_total
        item.vat_rate = vat_r
        item.save(update_fields=["base_quantity", "subtotal", "vat_amount", "total", "vat_rate"])

        computed_items.append((item_subtotal, vat_r))
        total_line_subtotal += item_subtotal
        total_line_vat += item_vat

    po_subtotal = total_line_subtotal.quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)
    po_discount = Decimal(str(po.discount or "0.00")).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)

    if po_discount < 0:
        raise ValidationError({"discount": "Purchase order discount cannot be negative."})
    if po_discount > po_subtotal:
        raise ValidationError({"discount": f"Purchase order discount ({po_discount}) cannot exceed subtotal ({po_subtotal})."})

    taxable_subtotal = (po_subtotal - po_discount).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)

    # Allocate order-level discount proportionally across items so mixed VAT rates calculate accurately
    if po_discount > ZERO_DECIMAL and po_subtotal > ZERO_DECIMAL and computed_items:
        remaining_discount = po_discount
        po_vat = ZERO_DECIMAL
        last_idx = len(computed_items) - 1
        for idx, (item_sub, vat_r) in enumerate(computed_items):
            if idx == last_idx:
                allocated_disc = remaining_discount
            else:
                allocated_disc = (po_discount * item_sub / po_subtotal).quantize(
                    CENT_DECIMAL, rounding=ROUND_HALF_UP
                )
                allocated_disc = min(allocated_disc, item_sub, remaining_discount)
            remaining_discount -= allocated_disc
            taxable_line = (item_sub - allocated_disc).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)
            line_vat = (taxable_line * vat_r / Decimal("100.00")).quantize(
                CENT_DECIMAL, rounding=ROUND_HALF_UP
            )
            po_vat += line_vat
        po_vat = po_vat.quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)
    else:
        po_vat = total_line_vat.quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)

    po_total = (taxable_subtotal + po_vat).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)

    po.subtotal = po_subtotal
    po.vat_amount = po_vat
    po.total_amount = po_total

    if save:
        po.save(update_fields=["subtotal", "discount", "vat_amount", "total_amount", "updated_at"])

    return po


def _create_po_items(po: PurchaseOrder, items_data: list) -> None:
    """Validates and creates PurchaseOrderItem rows for a PurchaseOrder."""
    for line in items_data:
        product_id = line.get("product_id") or line.get("product")
        try:
            product = Product.objects.get(id=product_id)
        except (Product.DoesNotExist, ValueError):
            raise ValidationError({"items": f"Invalid product ID: {product_id}"})

        if not product.is_active:
            raise ValidationError({"items": f"Product '{product.name}' is inactive."})

        packaging_unit = None
        pkg_id = line.get("packaging_unit_id") or line.get("packaging_unit")
        if pkg_id:
            try:
                packaging_unit = PackagingUnit.objects.get(id=pkg_id)
            except (PackagingUnit.DoesNotExist, ValueError):
                raise ValidationError({"items": f"Invalid packaging unit ID: {pkg_id}"})

        qty = int(line.get("quantity", 0))
        if qty <= 0:
            raise ValidationError({"items": f"Quantity for product '{product.name}' must be a positive integer."})

        price = Decimal(str(line.get("unit_price", "0.00")))
        if price < 0:
            raise ValidationError({"items": f"Unit price for product '{product.name}' cannot be negative."})

        line_discount = Decimal(str(line.get("discount", "0.00")))
        if line_discount < 0:
            raise ValidationError({"items": f"Line discount for product '{product.name}' cannot be negative."})

        raw_vat = line.get("vat_rate")
        line_vat_rate = Decimal(str(raw_vat)) if raw_vat is not None else po.vat_rate
        if line_vat_rate < 0:
            raise ValidationError({"items": f"VAT rate for product '{product.name}' cannot be negative."})

        base_qty = calculate_base_quantity(qty, packaging_unit)

        PurchaseOrderItem.objects.create(
            purchase_order=po,
            product=product,
            description=line.get("description", ""),
            quantity=qty,
            base_quantity=base_qty,
            packaging_unit=packaging_unit,
            unit_price=price,
            discount=line_discount,
            vat_rate=line_vat_rate,
        )


def create_purchase_order(
    supplier_id,
    warehouse_id,
    items_data: list,
    created_by: User,
    purchase_date=None,
    expected_delivery_date=None,
    discount=ZERO_DECIMAL,
    vat_rate=DEFAULT_PURCHASE_VAT_RATE,
    notes: str = "",
) -> PurchaseOrder:
    """
    Creates a new Purchase Order in DRAFT status with validated items.
    """
    if not items_data or len(items_data) == 0:
        raise ValidationError({"items": "At least one product item is required to create a purchase order."})

    try:
        supplier = Supplier.objects.get(id=supplier_id)
    except (Supplier.DoesNotExist, ValueError):
        raise ValidationError({"supplier_id": "Specified supplier does not exist."})

    if not supplier.is_active:
        raise ValidationError({"supplier_id": f"Supplier '{supplier.name}' is inactive."})

    try:
        warehouse = Warehouse.objects.get(id=warehouse_id)
    except (Warehouse.DoesNotExist, ValueError):
        raise ValidationError({"warehouse_id": "Specified warehouse does not exist."})

    if not warehouse.is_active:
        raise ValidationError({"warehouse_id": f"Warehouse '{warehouse.name}' is inactive."})

    purchase_date = purchase_date or timezone.localdate()

    with transaction.atomic():
        po_number = generate_business_code("PO", PurchaseOrder, "po_number")

        po = PurchaseOrder.objects.create(
            po_number=po_number,
            supplier=supplier,
            warehouse=warehouse,
            purchase_date=purchase_date,
            expected_delivery_date=expected_delivery_date,
            status=PurchaseOrderStatus.DRAFT,
            discount=Decimal(str(discount or "0.00")),
            vat_rate=Decimal(str(vat_rate if vat_rate is not None else DEFAULT_PURCHASE_VAT_RATE)),
            notes=notes or "",
            created_by=created_by,
        )

        _create_po_items(po, items_data)

        recalculate_purchase_order_totals(po, save=True)

    return po


def update_purchase_order(po: PurchaseOrder, data: dict, user: User) -> PurchaseOrder:
    """
    Updates purchase order header and/or line items.
    Strict rule: Only orders in DRAFT status can be edited!
    """
    if po.status != PurchaseOrderStatus.DRAFT:
        raise ValidationError({
            "status": f"Cannot edit purchase order in '{po.get_status_display()}' status. Only DRAFT purchase orders can be modified."
        })

    with transaction.atomic():
        if "supplier_id" in data:
            try:
                supplier = Supplier.objects.get(id=data["supplier_id"])
                if not supplier.is_active:
                    raise ValidationError({"supplier_id": f"Supplier '{supplier.name}' is inactive."})
                po.supplier = supplier
            except (Supplier.DoesNotExist, ValueError):
                raise ValidationError({"supplier_id": "Specified supplier does not exist."})

        if "warehouse_id" in data:
            try:
                warehouse = Warehouse.objects.get(id=data["warehouse_id"])
                if not warehouse.is_active:
                    raise ValidationError({"warehouse_id": f"Warehouse '{warehouse.name}' is inactive."})
                po.warehouse = warehouse
            except (Warehouse.DoesNotExist, ValueError):
                raise ValidationError({"warehouse_id": "Specified warehouse does not exist."})

        if "purchase_date" in data and data["purchase_date"]:
            po.purchase_date = data["purchase_date"]

        if "expected_delivery_date" in data:
            po.expected_delivery_date = data["expected_delivery_date"]

        if "discount" in data:
            po.discount = Decimal(str(data["discount"] or "0.00"))

        if "vat_rate" in data and data["vat_rate"] is not None:
            po.vat_rate = Decimal(str(data["vat_rate"]))

        if "notes" in data:
            po.notes = data["notes"]

        if "items" in data:
            items_data = data["items"]
            if not items_data or len(items_data) == 0:
                raise ValidationError({"items": "A purchase order must contain at least one item."})

            # Replace line items cleanly
            po.items.all().delete()
            _create_po_items(po, items_data)

        po.save()
        recalculate_purchase_order_totals(po, save=True)

    return po


def submit_purchase_order(po: PurchaseOrder, user: User) -> PurchaseOrder:
    """
    Submits a DRAFT purchase order for managerial/owner review and approval.
    """
    if po.status != PurchaseOrderStatus.DRAFT:
        raise ValidationError({
            "status": f"Cannot submit purchase order in '{po.get_status_display()}' status. Only DRAFT orders can be submitted."
        })

    if not po.items.exists():
        raise ValidationError({"items": "Cannot submit a purchase order with zero line items."})

    recalculate_purchase_order_totals(po, save=True)

    po.status = PurchaseOrderStatus.SUBMITTED
    po.submitted_by = user
    po.submitted_at = timezone.now()
    po.save(update_fields=["status", "submitted_by", "submitted_at", "updated_at"])
    return po


def approve_purchase_order(po: PurchaseOrder, user: User) -> PurchaseOrder:
    """
    Authorizes an order. Only OWNER and MANAGER roles can approve.
    Orders in SUBMITTED (or DRAFT if fast-tracked by Owner/Manager) can be approved.
    """
    if user.role not in (UserRole.OWNER, UserRole.MANAGER):
        raise PermissionDenied("Only Managers and Owners are authorized to approve purchase orders.")

    if po.status not in (PurchaseOrderStatus.SUBMITTED, PurchaseOrderStatus.DRAFT):
        raise ValidationError({
            "status": f"Cannot approve purchase order in '{po.get_status_display()}' status. It must be SUBMITTED or DRAFT."
        })

    if not po.items.exists():
        raise ValidationError({"items": "Cannot approve a purchase order with zero line items."})

    recalculate_purchase_order_totals(po, save=True)

    po.status = PurchaseOrderStatus.APPROVED
    po.approved_by = user
    po.approval_date = timezone.now()
    po.save(update_fields=["status", "approved_by", "approval_date", "updated_at"])
    return po


def reject_purchase_order(po: PurchaseOrder, user: User, rejection_reason: str) -> PurchaseOrder:
    """
    Rejects a submitted purchase order with a mandatory reason.
    Only OWNER and MANAGER roles can reject.
    """
    if user.role not in (UserRole.OWNER, UserRole.MANAGER):
        raise PermissionDenied("Only Managers and Owners are authorized to reject purchase orders.")

    if po.status not in (PurchaseOrderStatus.SUBMITTED, PurchaseOrderStatus.DRAFT):
        raise ValidationError({
            "status": f"Cannot reject purchase order in '{po.get_status_display()}' status. Only SUBMITTED or DRAFT orders can be rejected."
        })

    reason = (rejection_reason or "").strip()
    if not reason:
        raise ValidationError({"rejection_reason": "A specific rejection reason is required."})

    po.status = PurchaseOrderStatus.REJECTED
    po.rejected_by = user
    po.rejected_at = timezone.now()
    po.rejection_reason = reason
    po.save(update_fields=["status", "rejected_by", "rejected_at", "rejection_reason", "updated_at"])
    return po


def cancel_purchase_order(po: PurchaseOrder, user: User, cancellation_reason: str) -> PurchaseOrder:
    """
    Cancels an order with a mandatory cancellation reason.
    Owner/Manager can cancel any non-completed order; Creator can cancel own DRAFT.
    Completed or already cancelled orders cannot be cancelled.
    """
    if po.status in (PurchaseOrderStatus.COMPLETED, PurchaseOrderStatus.CANCELLED):
        raise ValidationError({
            "status": f"Cannot cancel purchase order in '{po.get_status_display()}' status."
        })

    # Authorization check
    is_owner_or_manager = user.role in (UserRole.OWNER, UserRole.MANAGER)
    is_creator_draft = (po.created_by_id == user.id and po.status == PurchaseOrderStatus.DRAFT)
    if not (is_owner_or_manager or is_creator_draft):
        raise PermissionDenied("You do not have permission to cancel this purchase order.")

    reason = (cancellation_reason or "").strip()
    if not reason:
        raise ValidationError({"cancellation_reason": "A cancellation reason is required."})

    po.status = PurchaseOrderStatus.CANCELLED
    po.cancelled_by = user
    po.cancelled_at = timezone.now()
    po.cancellation_reason = reason
    po.save(update_fields=["status", "cancelled_by", "cancelled_at", "cancellation_reason", "updated_at"])
    return po
