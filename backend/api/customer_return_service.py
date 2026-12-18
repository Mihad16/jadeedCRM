"""
Customer Sales Return & Credit Note Service.

Separate from VanReturn (Van -> Warehouse unsold stock).
Handles:
  - Creating customer return requests with Invoice row-locking (P0) & prorated discount (P1)
  - Physical verification (OWNER or ACCOUNTANT)
  - Owner-only final approval:
      * Good returned stock -> MovementType.RETURN (Customer -> Warehouse)
      * Damaged returned stock -> MovementType.DAMAGE (Customer -> DAMAGED quarantine + DamageRecord)
      * Applies credit first to original invoice; excess becomes unapplied customer credit
  - Allocating unapplied customer credit to another invoice (OWNER or ACCOUNTANT)
  - Refund payout of unapplied customer credit (OWNER or ACCOUNTANT)
  - Owner-only audited reversal of approved customer returns (guarded by available stock & credit usage)
"""

from decimal import Decimal, ROUND_HALF_UP
import uuid
from django.db import IntegrityError, models, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .inventory_service import calculate_base_quantity, get_available_stock
from .models import (
    Customer,
    CustomerCreditAllocation,
    CustomerCreditRefund,
    CustomerReturn,
    CustomerReturnAuditLog,
    CustomerReturnItem,
    CustomerReturnStatus,
    DamageRecord,
    Invoice,
    InvoiceAuditAction,
    InvoiceAuditLog,
    InvoiceItem,
    InvoiceStatus,
    MovementType,
    PaymentMethod,
    StockLocation,
    StockMovement,
    User,
    UserRole,
    Warehouse,
)
from .reference_service import generate_reference_number
from .sales_service import calculate_line_amounts


def _log_cr_audit(cr: CustomerReturn, action: str, actor: User, notes: str = "", metadata: dict | None = None):
    CustomerReturnAuditLog.objects.create(
        customer_return=cr,
        action=action,
        actor=actor,
        notes=notes or "",
        metadata=metadata or {},
    )


def create_customer_return(
    *,
    customer: Customer,
    invoice: Invoice,
    warehouse: Warehouse,
    items_data: list[dict],
    reason: str,
    created_by: User,
    notes: str = "",
    idempotency_key: str | None = None,
) -> CustomerReturn:
    if created_by.role not in (UserRole.OWNER, UserRole.ACCOUNTANT):
        raise PermissionDenied("Only Owner or Accountant can create customer return requests.")

    if invoice.customer_id != customer.id:
        raise ValidationError({"invoice_id": "Selected invoice does not belong to this customer."})

    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"reason": "A return reason is required."})

    clean_key = idempotency_key.strip() if isinstance(idempotency_key, str) else None
    clean_key = clean_key or None
    if clean_key:
        existing = CustomerReturn.objects.filter(idempotency_key=clean_key).first()
        if existing:
            return existing

    if not items_data:
        raise ValidationError({"items": "At least one returned product line is required."})

    try:
        with transaction.atomic():
            # P0: Lock parent Invoice row to serialize concurrent return submissions
            locked_invoice = Invoice.objects.select_for_update().get(id=invoice.id)
            if locked_invoice.status not in (InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID):
                raise ValidationError(
                    {"invoice_id": f"Cannot create return for {locked_invoice.get_status_display()} invoice."}
                )

            inv_items_map = {
                str(it.id): it
                for it in locked_invoice.items.select_for_update(of=("self",))
                .select_related("product", "stock_batch", "packaging_unit")
                .all()
            }
            validated_lines = []
            total_sub = Decimal("0.00")
            total_tax = Decimal("0.00")
            total_amt = Decimal("0.00")
            demand_by_item = {}

            for idx, row in enumerate(items_data, start=1):
                inv_item_id = str(row.get("invoice_item_id") or "")
                inv_item = inv_items_map.get(inv_item_id)
                if not inv_item:
                    raise ValidationError(
                        {"items": f"Line {idx}: Invoice item not found on {locked_invoice.invoice_number}."}
                    )

                good_qty = int(row.get("good_quantity") or 0)
                dmg_qty = int(row.get("damaged_quantity") or 0)
                if good_qty < 0 or dmg_qty < 0:
                    raise ValidationError({"items": f"Line {idx}: Returned quantities cannot be negative."})
                ret_qty = good_qty + dmg_qty
                if ret_qty <= 0:
                    raise ValidationError({"items": f"Line {idx}: Enter at least 1 good or damaged unit to return."})

                # Cumulative demand across lines in this same request for the same invoice_item
                demand_by_item[inv_item_id] = demand_by_item.get(inv_item_id, 0) + ret_qty

                # Check already-returned quantities (pending or approved) on this locked InvoiceItem
                already_returned = CustomerReturnItem.objects.filter(
                    invoice_item=inv_item,
                    customer_return__status__in=[
                        CustomerReturnStatus.PENDING_VERIFICATION,
                        CustomerReturnStatus.PENDING_APPROVAL,
                        CustomerReturnStatus.APPROVED,
                    ],
                ).aggregate(
                    g=models.Sum("good_quantity"),
                    d=models.Sum("damaged_quantity"),
                    sub=models.Sum("line_credit_subtotal"),
                )
                used_qty = int(already_returned["g"] or 0) + int(already_returned["d"] or 0)
                remaining_qty = int(inv_item.quantity) - used_qty
                if demand_by_item[inv_item_id] > remaining_qty:
                    raise ValidationError(
                        {
                            "items": (
                                f"Line {idx} ({inv_item.product_name}): Return quantity ({demand_by_item[inv_item_id]}) "
                                f"exceeds remaining returnable quantity ({remaining_qty} of {inv_item.quantity})."
                            )
                        }
                    )

                good_base = calculate_base_quantity(good_qty, inv_item.packaging_unit) if good_qty > 0 else 0
                dmg_base = calculate_base_quantity(dmg_qty, inv_item.packaging_unit) if dmg_qty > 0 else 0

                # P1: Prorate line discount accurately across partial returns
                line_disc_total = Decimal(inv_item.discount or "0.00")
                if line_disc_total > Decimal("0.00"):
                    prev_sub = Decimal(already_returned["sub"] or "0.00")
                    prev_gross = (Decimal(used_qty) * Decimal(inv_item.unit_price)).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                    already_claimed_disc = max(Decimal("0.00"), prev_gross - prev_sub)
                    remaining_disc = max(Decimal("0.00"), line_disc_total - already_claimed_disc)
                    if ret_qty == remaining_qty:
                        prorated_disc = remaining_disc
                    else:
                        prorated_disc = min(
                            remaining_disc,
                            (line_disc_total * Decimal(ret_qty) / Decimal(inv_item.quantity)).quantize(
                                Decimal("0.01"), rounding=ROUND_HALF_UP
                            ),
                        )
                else:
                    prorated_disc = Decimal("0.00")

                _, _, taxable, tax, line_total = calculate_line_amounts(
                    ret_qty, inv_item.unit_price, prorated_disc, inv_item.tax_rate
                )
                total_sub += taxable
                total_tax += tax
                total_amt += line_total

                validated_lines.append({
                    "inv_item": inv_item,
                    "good_qty": good_qty,
                    "dmg_qty": dmg_qty,
                    "good_base": good_base,
                    "dmg_base": dmg_base,
                    "taxable": taxable,
                    "tax": tax,
                    "line_total": line_total,
                })

            cr = CustomerReturn.objects.create(
                customer=customer,
                invoice=locked_invoice,
                warehouse=warehouse,
                status=CustomerReturnStatus.PENDING_VERIFICATION,
                reason=clean_reason,
                notes=(notes or "").strip(),
                idempotency_key=clean_key,
                credit_subtotal=total_sub,
                credit_tax_amount=total_tax,
                credit_total_amount=total_amt,
                created_by=created_by,
            )

            for l in validated_lines:
                inv_it = l["inv_item"]
                CustomerReturnItem.objects.create(
                    customer_return=cr,
                    invoice_item=inv_it,
                    product=inv_it.product,
                    batch=inv_it.stock_batch,
                    packaging_unit=inv_it.packaging_unit,
                    good_quantity=l["good_qty"],
                    damaged_quantity=l["dmg_qty"],
                    good_base_quantity=l["good_base"],
                    damaged_base_quantity=l["dmg_base"],
                    unit_price=inv_it.unit_price,
                    tax_rate=inv_it.tax_rate,
                    line_credit_subtotal=l["taxable"],
                    line_credit_tax=l["tax"],
                    line_credit_total=l["line_total"],
                )

            _log_cr_audit(
                cr,
                action="CREATED",
                actor=created_by,
                notes=clean_reason,
                metadata={"credit_total_amount": str(total_amt)},
            )
            return cr
    except IntegrityError:
        if clean_key:
            existing = CustomerReturn.objects.filter(idempotency_key=clean_key).first()
            if existing:
                return existing
        raise


def verify_customer_return(*, customer_return: CustomerReturn, verified_by: User, notes: str = "") -> CustomerReturn:
    if verified_by.role not in (UserRole.OWNER, UserRole.ACCOUNTANT):
        raise PermissionDenied("Only Owner or Accountant can verify customer returns.")

    with transaction.atomic():
        cr = CustomerReturn.objects.select_for_update().get(id=customer_return.id)
        if cr.status != CustomerReturnStatus.PENDING_VERIFICATION:
            raise ValidationError({"status": f"Cannot verify return in status '{cr.get_status_display()}'."})

        cr.status = CustomerReturnStatus.PENDING_APPROVAL
        cr.verified_by = verified_by
        cr.verified_at = timezone.now()
        if notes:
            cr.notes = f"{cr.notes}\n{notes}".strip() if cr.notes else notes.strip()
        cr.save(update_fields=["status", "verified_by", "verified_at", "notes"])

        _log_cr_audit(cr, action="VERIFIED", actor=verified_by, notes=notes or "Physically verified.")
        return cr


def approve_customer_return(*, customer_return: CustomerReturn, approved_by: User, notes: str = "") -> CustomerReturn:
    if approved_by.role != UserRole.OWNER:
        raise PermissionDenied("Only OWNER can approve customer returns and issue credit notes.")

    with transaction.atomic():
        cr = CustomerReturn.objects.select_for_update().get(id=customer_return.id)
        if cr.status == CustomerReturnStatus.APPROVED:
            return cr
        if cr.status not in (CustomerReturnStatus.PENDING_VERIFICATION, CustomerReturnStatus.PENDING_APPROVAL):
            raise ValidationError({"status": f"Cannot approve return in status '{cr.get_status_display()}'."})

        invoice = Invoice.objects.select_for_update().get(id=cr.invoice_id)
        customer_loc = StockLocation.get_customer_location(cr.customer)
        wh_loc = StockLocation.get_warehouse_location(cr.warehouse)
        StockLocation.objects.select_for_update().get(id=wh_loc.id)
        damaged_loc = StockLocation.get_damaged_location()

        if not cr.credit_note_number:
            cr.credit_note_number = generate_reference_number("CN", CustomerReturn, "credit_note_number")

        for item in cr.items.select_related("product", "batch", "packaging_unit").all():
            if item.good_base_quantity > 0 and not item.good_movement_id:
                good_mv = StockMovement.objects.create(
                    product=item.product,
                    batch=item.batch,
                    source_location=customer_loc,
                    destination_location=wh_loc,
                    movement_type=MovementType.RETURN,
                    quantity=item.good_quantity,
                    packaging_unit=item.packaging_unit,
                    base_quantity=item.good_base_quantity,
                    reference_number=f"{cr.credit_note_number}-GRV",
                    notes=f"Customer Return ({cr.return_number} / {cr.credit_note_number}): {cr.reason}",
                    created_by=approved_by,
                )
                item.good_movement = good_mv

            if item.damaged_base_quantity > 0 and not item.damaged_movement_id:
                dmg_mv = StockMovement.objects.create(
                    product=item.product,
                    batch=item.batch,
                    source_location=customer_loc,
                    destination_location=damaged_loc,
                    movement_type=MovementType.DAMAGE,
                    quantity=item.damaged_quantity,
                    packaging_unit=item.packaging_unit,
                    base_quantity=item.damaged_base_quantity,
                    reference_number=f"{cr.credit_note_number}-DMG-{str(uuid.uuid4())[:6]}",
                    notes=f"Customer Damaged Return ({cr.return_number} / {cr.credit_note_number}): {cr.reason}",
                    created_by=approved_by,
                )
                dmg_rec = DamageRecord.objects.create(
                    product=item.product,
                    batch=item.batch,
                    location=customer_loc,
                    packaging_unit=item.packaging_unit,
                    quantity=item.damaged_quantity,
                    base_quantity=item.damaged_base_quantity,
                    reason=f"Customer Return {cr.credit_note_number}: {cr.reason}"[:255],
                    notes=notes or "",
                    reported_by=cr.verified_by or cr.created_by,
                    movement=dmg_mv,
                )
                item.damaged_movement = dmg_mv
                item.damage_record = dmg_rec

            item.save(update_fields=["good_movement", "damaged_movement", "damage_record"])

        if not cr.verified_by_id:
            cr.verified_by = approved_by
            cr.verified_at = timezone.now()

        # P2: Settle original invoice's unpaid balance first; any excess becomes unapplied customer credit
        inv_unpaid_before = invoice.outstanding_balance
        applied_to_inv = min(cr.credit_total_amount, inv_unpaid_before)
        excess_credit = max(Decimal("0.00"), cr.credit_total_amount - applied_to_inv)

        cr.applied_to_invoice_amount = applied_to_inv
        cr.excess_credit_amount = excess_credit
        cr.status = CustomerReturnStatus.APPROVED
        cr.approved_by = approved_by
        cr.approved_at = timezone.now()
        if notes:
            cr.notes = f"{cr.notes}\n{notes}".strip() if cr.notes else notes.strip()
        cr.save(
            update_fields=[
                "status",
                "credit_note_number",
                "applied_to_invoice_amount",
                "excess_credit_amount",
                "verified_by",
                "verified_at",
                "approved_by",
                "approved_at",
                "notes",
            ]
        )

        # Recalculate invoice status after credit note
        if invoice.outstanding_balance <= Decimal("0.00"):
            invoice.status = InvoiceStatus.PAID
        elif invoice.total_paid + invoice.total_credited > Decimal("0.00"):
            invoice.status = InvoiceStatus.PARTIALLY_PAID
        invoice.save(update_fields=["status", "updated_at"])

        InvoiceAuditLog.objects.create(
            invoice=invoice,
            action=InvoiceAuditAction.UPDATED,
            actor=approved_by,
            reason=f"Credit Note {cr.credit_note_number} approved for Customer Return {cr.return_number} ({cr.credit_total_amount} AED).",
            changes={
                "credit_note_number": cr.credit_note_number,
                "credit_total_amount": str(cr.credit_total_amount),
                "applied_to_invoice": str(applied_to_inv),
                "excess_customer_credit": str(excess_credit),
                "new_outstanding": str(invoice.outstanding_balance),
            },
        )
        _log_cr_audit(
            cr,
            action="APPROVED",
            actor=approved_by,
            notes=notes or f"Credit Note {cr.credit_note_number} issued.",
            metadata={"applied_to_invoice": str(applied_to_inv), "excess_credit": str(excess_credit)},
        )
        return cr


def reject_customer_return(*, customer_return: CustomerReturn, rejected_by: User, rejection_reason: str) -> CustomerReturn:
    if rejected_by.role != UserRole.OWNER:
        raise PermissionDenied("Only OWNER can reject customer returns.")
    clean_reason = (rejection_reason or "").strip()
    if not clean_reason:
        raise ValidationError({"rejection_reason": "A rejection reason is required."})

    with transaction.atomic():
        cr = CustomerReturn.objects.select_for_update().get(id=customer_return.id)
        if cr.status not in (CustomerReturnStatus.PENDING_VERIFICATION, CustomerReturnStatus.PENDING_APPROVAL):
            raise ValidationError({"status": f"Cannot reject return in status '{cr.get_status_display()}'."})

        cr.status = CustomerReturnStatus.REJECTED
        cr.rejected_by = rejected_by
        cr.rejected_at = timezone.now()
        cr.rejection_reason = clean_reason
        cr.save(update_fields=["status", "rejected_by", "rejected_at", "rejection_reason"])

        _log_cr_audit(cr, action="REJECTED", actor=rejected_by, notes=clean_reason)
        return cr


def allocate_customer_credit(
    *,
    customer_return: CustomerReturn,
    target_invoice: Invoice,
    amount: Decimal | str | float,
    allocated_by: User,
    notes: str = "",
    idempotency_key: str | None = None,
) -> CustomerCreditAllocation:
    if allocated_by.role not in (UserRole.OWNER, UserRole.ACCOUNTANT):
        raise PermissionDenied("Only Owner or Accountant can allocate customer credit.")

    clean_key = idempotency_key.strip() if isinstance(idempotency_key, str) else None
    clean_key = clean_key or None
    if clean_key:
        existing = CustomerCreditAllocation.objects.filter(idempotency_key=clean_key).first()
        if existing:
            return existing

    alloc_amt = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if alloc_amt <= Decimal("0.00"):
        raise ValidationError({"amount": "Allocation amount must be greater than zero."})

    try:
        with transaction.atomic():
            cr = CustomerReturn.objects.select_for_update().get(id=customer_return.id)
            if cr.status != CustomerReturnStatus.APPROVED:
                raise ValidationError({"customer_return": "Only APPROVED customer returns can have credit allocated."})

            inv = Invoice.objects.select_for_update().get(id=target_invoice.id)
            if inv.customer_id != cr.customer_id:
                raise ValidationError({"invoice_id": "Target invoice must belong to the same customer."})
            if inv.status in (InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED):
                raise ValidationError({"invoice_id": f"Cannot allocate credit to {inv.get_status_display()} invoice."})

            available_credit = cr.remaining_unapplied_credit
            if alloc_amt > available_credit:
                raise ValidationError(
                    {"amount": f"Allocation ({alloc_amt} AED) exceeds unapplied customer credit ({available_credit} AED)."}
                )

            inv_out = inv.outstanding_balance
            if alloc_amt > inv_out:
                raise ValidationError(
                    {"amount": f"Allocation ({alloc_amt} AED) exceeds invoice outstanding balance ({inv_out} AED)."}
                )

            alloc = CustomerCreditAllocation.objects.create(
                customer_return=cr,
                invoice=inv,
                amount=alloc_amt,
                notes=(notes or "").strip(),
                idempotency_key=clean_key,
                allocated_by=allocated_by,
            )

            if inv.outstanding_balance <= Decimal("0.00"):
                inv.status = InvoiceStatus.PAID
            elif inv.total_paid + inv.total_credited > Decimal("0.00"):
                inv.status = InvoiceStatus.PARTIALLY_PAID
            inv.save(update_fields=["status", "updated_at"])

            _log_cr_audit(
                cr,
                action="CREDIT_ALLOCATED",
                actor=allocated_by,
                notes=notes or f"Allocated {alloc_amt} AED to {inv.invoice_number}.",
                metadata={"invoice_id": str(inv.id), "invoice_number": inv.invoice_number, "amount": str(alloc_amt)},
            )
            InvoiceAuditLog.objects.create(
                invoice=inv,
                action=InvoiceAuditAction.UPDATED,
                actor=allocated_by,
                reason=f"Customer credit {cr.credit_note_number} allocated ({alloc_amt} AED).",
                changes={"credit_note_number": cr.credit_note_number, "allocated_amount": str(alloc_amt)},
            )
            return alloc
    except IntegrityError:
        if clean_key:
            existing = CustomerCreditAllocation.objects.filter(idempotency_key=clean_key).first()
            if existing:
                return existing
        raise


def refund_customer_credit(
    *,
    customer_return: CustomerReturn,
    amount: Decimal | str | float,
    payment_method: str,
    refunded_by: User,
    refund_date=None,
    reference_number: str = "",
    notes: str = "",
    idempotency_key: str | None = None,
) -> CustomerCreditRefund:
    if refunded_by.role not in (UserRole.OWNER, UserRole.ACCOUNTANT):
        raise PermissionDenied("Only Owner or Accountant can record customer credit refunds.")

    if payment_method not in PaymentMethod.values:
        raise ValidationError({"payment_method": f"Invalid payment method '{payment_method}'."})

    clean_key = idempotency_key.strip() if isinstance(idempotency_key, str) else None
    clean_key = clean_key or None
    if clean_key:
        existing = CustomerCreditRefund.objects.filter(idempotency_key=clean_key).first()
        if existing:
            return existing

    ref_amt = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if ref_amt <= Decimal("0.00"):
        raise ValidationError({"amount": "Refund amount must be greater than zero."})

    try:
        with transaction.atomic():
            cr = CustomerReturn.objects.select_for_update().get(id=customer_return.id)
            if cr.status != CustomerReturnStatus.APPROVED:
                raise ValidationError({"customer_return": "Only APPROVED customer returns can be refunded."})

            available_credit = cr.remaining_unapplied_credit
            if ref_amt > available_credit:
                raise ValidationError(
                    {"amount": f"Refund ({ref_amt} AED) exceeds unapplied customer credit ({available_credit} AED)."}
                )

            refund = CustomerCreditRefund.objects.create(
                customer_return=cr,
                customer=cr.customer,
                amount=ref_amt,
                payment_method=payment_method,
                refund_date=refund_date or timezone.localdate(),
                reference_number=(reference_number or "").strip(),
                notes=(notes or "").strip(),
                idempotency_key=clean_key,
                refunded_by=refunded_by,
            )

            _log_cr_audit(
                cr,
                action="CREDIT_REFUNDED",
                actor=refunded_by,
                notes=notes or f"Refunded {ref_amt} AED ({refund.refund_number}).",
                metadata={"refund_number": refund.refund_number, "amount": str(ref_amt), "method": payment_method},
            )
            return refund
    except IntegrityError:
        if clean_key:
            existing = CustomerCreditRefund.objects.filter(idempotency_key=clean_key).first()
            if existing:
                return existing
        raise


def reverse_customer_return(*, customer_return: CustomerReturn, reversed_by: User, reason: str) -> CustomerReturn:
    if reversed_by.role != UserRole.OWNER:
        raise PermissionDenied("Only OWNER can reverse an approved customer return.")
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"reason": "A reversal reason is required."})

    failed_payload = None

    with transaction.atomic():
        cr = CustomerReturn.objects.select_for_update().get(id=customer_return.id)
        if cr.status != CustomerReturnStatus.APPROVED:
            raise ValidationError({"status": f"Cannot reverse return in status '{cr.get_status_display()}'."})

        if cr.credit_allocations.exists() or cr.credit_refunds.exists():
            raise ValidationError(
                {
                    "status": (
                        "Cannot reverse this customer return because part of its credit has already been "
                        "allocated to another invoice or refunded."
                    )
                }
            )

        invoice = Invoice.objects.select_for_update().get(id=cr.invoice_id)
        items = list(cr.items.select_related("product", "batch", "good_movement", "damaged_movement").all())
        movements_to_reverse = []
        location_ids = set()

        for item in items:
            for mv in (item.good_movement, item.damaged_movement):
                if mv and not mv.is_reversed:
                    movements_to_reverse.append(mv)
                    location_ids.add(mv.source_location_id)
                    location_ids.add(mv.destination_location_id)

        if location_ids:
            list(StockLocation.objects.select_for_update().filter(id__in=location_ids).order_by("id"))

        # Pass 1: Verify sufficient stock at destination locations before creating ANY reversal movement
        demand_by_key = {}
        for mv in movements_to_reverse:
            key = (mv.destination_location_id, mv.product_id, mv.batch_id)
            demand_by_key[key] = demand_by_key.get(key, 0) + int(mv.base_quantity)

        for mv in movements_to_reverse:
            key = (mv.destination_location_id, mv.product_id, mv.batch_id)
            required = demand_by_key[key]
            available = get_available_stock(mv.destination_location, product=mv.product, batch=mv.batch)
            if available < required:
                failed_payload = {
                    "msg": (
                        f"Cannot reverse {cr.return_number}: insufficient stock at '{mv.destination_location.name}' "
                        f"for '{mv.product.name}'. Required: {required} eggs, Available: {available} eggs."
                    ),
                    "metadata": {"location": mv.destination_location.name, "required": required, "available": available},
                }
                break

        if not failed_payload:
            # Pass 2: Create compensating REVERSAL movements atomically
            for mv in movements_to_reverse:
                rev_mv = StockMovement.objects.create(
                    product=mv.product,
                    batch=mv.batch,
                    source_location=mv.destination_location,
                    destination_location=mv.source_location,
                    movement_type=MovementType.REVERSAL,
                    quantity=mv.quantity,
                    packaging_unit=mv.packaging_unit,
                    base_quantity=mv.base_quantity,
                    reference_number=f"REV-{mv.reference_number}",
                    notes=f"Customer Return Reversal ({cr.return_number}): {clean_reason}",
                    created_by=reversed_by,
                )
                mv.is_reversed = True
                mv.reversed_by_movement = rev_mv
                mv.save(update_fields=["is_reversed", "reversed_by_movement"])

            cr.status = CustomerReturnStatus.REVERSED
            cr.reversed_by = reversed_by
            cr.reversed_at = timezone.now()
            cr.reversal_reason = clean_reason
            cr.save(update_fields=["status", "reversed_by", "reversed_at", "reversal_reason"])

            # Recalculate invoice status after reversing the credit note
            if invoice.outstanding_balance <= Decimal("0.00"):
                invoice.status = InvoiceStatus.PAID
            elif invoice.total_paid + invoice.total_credited > Decimal("0.00"):
                invoice.status = InvoiceStatus.PARTIALLY_PAID
            else:
                invoice.status = InvoiceStatus.ISSUED
            invoice.save(update_fields=["status", "updated_at"])

            InvoiceAuditLog.objects.create(
                invoice=invoice,
                action=InvoiceAuditAction.UPDATED,
                actor=reversed_by,
                reason=f"Customer Return {cr.return_number} ({cr.credit_note_number}) reversed: {clean_reason}",
                changes={"reversed_credit_note": cr.credit_note_number, "new_outstanding": str(invoice.outstanding_balance)},
            )
            _log_cr_audit(cr, action="REVERSED", actor=reversed_by, notes=clean_reason)
            return cr

    _log_cr_audit(
        customer_return,
        action="REVERSAL_REJECTED",
        actor=reversed_by,
        notes=failed_payload["msg"],
        metadata=failed_payload["metadata"],
    )
    raise ValidationError({"non_field_errors": [failed_payload["msg"]]})
