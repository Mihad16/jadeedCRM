"""
Van GRV (Good Return) & Damaged Stock Return Service.

Implements:
  - Salesman submission of good GRV and damaged quantities (status: PENDING_VERIFICATION)
  - Direct Owner creation (and optional immediate verification + approval)
  - Warehouse / Accountant physical verification with discrepancy detection & required reason
  - Owner-only final approval:
      * Good GRV -> MovementType.RETURN from Van to Warehouse (available stock)
      * Damaged  -> MovementType.DAMAGE from Van to DAMAGED quarantine + DamageRecord
  - Owner-only rejection and audited reversal (never deleting original records)
"""

import uuid
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .inventory_service import calculate_base_quantity, get_available_stock
from .models import (
    DamageRecord,
    MovementType,
    PackagingUnit,
    Product,
    StockBatch,
    StockLocation,
    StockMovement,
    User,
    UserRole,
    VanReturn,
    VanReturnAuditLog,
    VanReturnItem,
    VanReturnStatus,
    Warehouse,
)


def _log_audit(van_return: VanReturn, action: str, actor: User, notes: str = "", metadata: dict | None = None):
    VanReturnAuditLog.objects.create(
        van_return=van_return,
        action=action,
        actor=actor,
        notes=notes or "",
        metadata=metadata or {},
    )


def submit_van_return(
    *,
    salesman: User,
    warehouse: Warehouse,
    items_data: list[dict],
    submitted_by: User,
    notes: str = "",
    idempotency_key: str | None = None,
    is_direct_owner_entry: bool = False,
    auto_approve: bool = False,
) -> VanReturn:
    if is_direct_owner_entry or auto_approve:
        if submitted_by.role != UserRole.OWNER:
            raise PermissionDenied("Only OWNER can create or approve direct van returns.")

    if submitted_by.role == UserRole.SALESMAN and salesman.id != submitted_by.id:
        raise PermissionDenied("Salesmen can only submit returns for their own van.")

    clean_key = idempotency_key.strip() if isinstance(idempotency_key, str) else None
    clean_key = clean_key or None
    if clean_key:
        existing = VanReturn.objects.filter(idempotency_key=clean_key).first()
        if existing:
            return existing

    if not items_data:
        raise ValidationError({"items": "At least one product line is required."})

    try:
        with transaction.atomic():
            salesman_loc = StockLocation.get_salesman_location(salesman)
            StockLocation.objects.select_for_update().get(id=salesman_loc.id)

            validated_lines = []
            demand_by_key = {}

            for idx, line in enumerate(items_data):
                product = Product.objects.filter(id=line.get("product_id")).first()
                if not product:
                    raise ValidationError({"items": f"Row {idx + 1}: Product not found."})

                pkg = None
                if line.get("packaging_unit_id"):
                    pkg = PackagingUnit.objects.filter(id=line["packaging_unit_id"]).first()
                    if not pkg:
                        raise ValidationError({"items": f"Row {idx + 1}: Packaging unit not found."})

                batch = None
                if line.get("batch_id"):
                    batch = StockBatch.objects.filter(id=line["batch_id"], product=product).first()
                    if not batch:
                        raise ValidationError({"items": f"Row {idx + 1}: Selected batch does not belong to {product.name}."})

                good_qty = int(line.get("reported_good_qty") or 0)
                dmg_qty = int(line.get("reported_damaged_qty") or 0)
                if good_qty < 0 or dmg_qty < 0:
                    raise ValidationError({"items": f"Row {idx + 1}: Quantities cannot be negative."})
                if good_qty + dmg_qty <= 0:
                    raise ValidationError({"items": f"Row {idx + 1}: Enter at least 1 good GRV or damaged unit."})

                good_base = calculate_base_quantity(good_qty, pkg) if good_qty > 0 else 0
                dmg_base = calculate_base_quantity(dmg_qty, pkg) if dmg_qty > 0 else 0
                total_base = good_base + dmg_base

                d_key = (product.id, batch.id if batch else None)
                demand_by_key[d_key] = demand_by_key.get(d_key, 0) + total_base

                available = get_available_stock(salesman_loc, product=product, batch=batch)
                if available < demand_by_key[d_key]:
                    raise ValidationError(
                        {
                            "items": (
                                f"Insufficient van stock for '{product.name}'"
                                f"{f' (Batch {batch.batch_number})' if batch else ''}. "
                                f"Requested: {demand_by_key[d_key]} eggs, Available on van: {available} eggs."
                            )
                        }
                    )

                validated_lines.append({
                    "product": product,
                    "batch": batch,
                    "packaging_unit": pkg,
                    "good_qty": good_qty,
                    "dmg_qty": dmg_qty,
                    "good_base": good_base,
                    "dmg_base": dmg_base,
                })

            van_return = VanReturn.objects.create(
                salesman=salesman,
                warehouse=warehouse,
                status=VanReturnStatus.PENDING_VERIFICATION,
                is_direct_owner_entry=bool(is_direct_owner_entry),
                idempotency_key=clean_key,
                notes=(notes or "").strip(),
                submitted_by=submitted_by,
            )

            for line in validated_lines:
                VanReturnItem.objects.create(
                    van_return=van_return,
                    product=line["product"],
                    batch=line["batch"],
                    packaging_unit=line["packaging_unit"],
                    reported_good_qty=line["good_qty"],
                    reported_damaged_qty=line["dmg_qty"],
                    reported_good_base_qty=line["good_base"],
                    reported_damaged_base_qty=line["dmg_base"],
                )

            _log_audit(
                van_return,
                action="SUBMITTED_DIRECT" if is_direct_owner_entry else "SUBMITTED",
                actor=submitted_by,
                notes=notes or "Van return submitted for physical verification.",
                metadata={"item_count": len(validated_lines)},
            )

            if auto_approve:
                # Owner direct entry: verify with matching quantities and approve atomically
                now = timezone.now()
                for item in van_return.items.all():
                    item.verified_good_qty = item.reported_good_qty
                    item.verified_damaged_qty = item.reported_damaged_qty
                    item.verified_good_base_qty = item.reported_good_base_qty
                    item.verified_damaged_base_qty = item.reported_damaged_base_qty
                    item.save(update_fields=[
                        "verified_good_qty",
                        "verified_damaged_qty",
                        "verified_good_base_qty",
                        "verified_damaged_base_qty",
                    ])
                van_return.verified_by = submitted_by
                van_return.verified_at = now
                van_return.status = VanReturnStatus.PENDING_APPROVAL
                van_return.save(update_fields=["verified_by", "verified_at", "status"])
                _log_audit(van_return, action="VERIFIED_DIRECT", actor=submitted_by, notes="Verified directly by Owner.")
                return approve_van_return(van_return=van_return, approved_by=submitted_by, notes="")

            return van_return
    except IntegrityError:
        if clean_key:
            existing = VanReturn.objects.filter(idempotency_key=clean_key).first()
            if existing:
                return existing
        raise


def verify_van_return(
    *,
    van_return: VanReturn,
    verified_items_data: list[dict],
    verified_by: User,
    discrepancy_reason: str = "",
    notes: str = "",
) -> VanReturn:
    if verified_by.role not in (UserRole.WAREHOUSE, UserRole.ACCOUNTANT, UserRole.OWNER):
        raise PermissionDenied("Only Warehouse, Accountant, or Owner can verify physical return quantities.")

    with transaction.atomic():
        vr = VanReturn.objects.select_for_update().get(id=van_return.id)
        if vr.status != VanReturnStatus.PENDING_VERIFICATION:
            raise ValidationError({"status": f"Cannot verify return in status '{vr.get_status_display()}'."})

        salesman_loc = StockLocation.get_salesman_location(vr.salesman)
        StockLocation.objects.select_for_update().get(id=salesman_loc.id)

        items_by_id = {str(it.id): it for it in vr.items.select_related("product", "batch", "packaging_unit").all()}
        if not verified_items_data:
            raise ValidationError({"items": "Verified quantities are required for all items."})

        has_discrepancy = False
        demand_by_key = {}

        for row in verified_items_data:
            item_id = str(row.get("item_id") or row.get("id") or "")
            item = items_by_id.get(item_id)
            if not item:
                raise ValidationError({"items": f"Return item '{item_id}' not found on this return."})

            v_good = int(row.get("verified_good_qty") if row.get("verified_good_qty") is not None else item.reported_good_qty)
            v_dmg = int(row.get("verified_damaged_qty") if row.get("verified_damaged_qty") is not None else item.reported_damaged_qty)
            if v_good < 0 or v_dmg < 0:
                raise ValidationError({"items": f"{item.product.name}: Verified quantities cannot be negative."})

            v_good_base = calculate_base_quantity(v_good, item.packaging_unit) if v_good > 0 else 0
            v_dmg_base = calculate_base_quantity(v_dmg, item.packaging_unit) if v_dmg > 0 else 0

            d_key = (item.product_id, item.batch_id)
            demand_by_key[d_key] = demand_by_key.get(d_key, 0) + v_good_base + v_dmg_base
            available = get_available_stock(salesman_loc, product=item.product, batch=item.batch)
            if available < demand_by_key[d_key]:
                raise ValidationError(
                    {
                        "items": (
                            f"Verified return ({demand_by_key[d_key]} eggs) exceeds available van stock "
                            f"({available} eggs) for '{item.product.name}'."
                        )
                    }
                )

            if v_good != item.reported_good_qty or v_dmg != item.reported_damaged_qty:
                has_discrepancy = True

            item.verified_good_qty = v_good
            item.verified_damaged_qty = v_dmg
            item.verified_good_base_qty = v_good_base
            item.verified_damaged_base_qty = v_dmg_base
            item.item_discrepancy_reason = (row.get("discrepancy_reason") or "").strip()
            item.save(update_fields=[
                "verified_good_qty",
                "verified_damaged_qty",
                "verified_good_base_qty",
                "verified_damaged_base_qty",
                "item_discrepancy_reason",
            ])

        clean_reason = (discrepancy_reason or "").strip()
        if has_discrepancy and not clean_reason:
            raise ValidationError(
                {"discrepancy_reason": "A discrepancy reason is required when verified quantities differ from reported quantities."}
            )

        vr.discrepancy_reason = clean_reason
        if notes:
            vr.notes = f"{vr.notes}\n{notes}".strip() if vr.notes else notes.strip()
        vr.verified_by = verified_by
        vr.verified_at = timezone.now()
        vr.status = VanReturnStatus.PENDING_APPROVAL
        vr.save(update_fields=["discrepancy_reason", "notes", "verified_by", "verified_at", "status"])

        _log_audit(
            vr,
            action="VERIFIED_WITH_DISCREPANCY" if has_discrepancy else "VERIFIED",
            actor=verified_by,
            notes=clean_reason or notes or "Physical quantities verified.",
            metadata={"has_discrepancy": has_discrepancy},
        )
        return vr


def approve_van_return(
    *,
    van_return: VanReturn,
    approved_by: User,
    notes: str = "",
) -> VanReturn:
    if approved_by.role != UserRole.OWNER:
        raise PermissionDenied("Only OWNER can give final approval for van returns.")

    with transaction.atomic():
        vr = VanReturn.objects.select_for_update().get(id=van_return.id)

        # Idempotent repeat approval guard
        if vr.status == VanReturnStatus.APPROVED:
            return vr

        if vr.status not in (VanReturnStatus.PENDING_APPROVAL, VanReturnStatus.PENDING_VERIFICATION):
            raise ValidationError({"status": f"Cannot approve return in status '{vr.get_status_display()}'."})

        salesman_loc = StockLocation.get_salesman_location(vr.salesman)
        StockLocation.objects.select_for_update().get(id=salesman_loc.id)
        wh_loc = StockLocation.get_warehouse_location(vr.warehouse)
        StockLocation.objects.select_for_update().get(id=wh_loc.id)
        damaged_loc = StockLocation.get_damaged_location()

        items = list(vr.items.select_related("product", "batch", "packaging_unit").all())

        # If owner approves directly from PENDING_VERIFICATION without prior verification step, default verified=reported
        if vr.status == VanReturnStatus.PENDING_VERIFICATION:
            for item in items:
                if item.verified_good_qty is None:
                    item.verified_good_qty = item.reported_good_qty
                    item.verified_damaged_qty = item.reported_damaged_qty
                    item.verified_good_base_qty = item.reported_good_base_qty
                    item.verified_damaged_base_qty = item.reported_damaged_base_qty
                    item.save(update_fields=[
                        "verified_good_qty",
                        "verified_damaged_qty",
                        "verified_good_base_qty",
                        "verified_damaged_base_qty",
                    ])
            vr.verified_by = vr.verified_by or approved_by
            vr.verified_at = vr.verified_at or timezone.now()

        # Pass 1: Validate van stock sufficiency across all lines before writing any movement
        demand_by_key = {}
        for item in items:
            g_base = int(item.verified_good_base_qty or 0)
            d_base = int(item.verified_damaged_base_qty or 0)
            d_key = (item.product_id, item.batch_id)
            demand_by_key[d_key] = demand_by_key.get(d_key, 0) + g_base + d_base

            available = get_available_stock(salesman_loc, product=item.product, batch=item.batch)
            if available < demand_by_key[d_key]:
                raise ValidationError(
                    {
                        "items": (
                            f"Insufficient van stock to approve '{item.product.name}'. "
                            f"Required: {demand_by_key[d_key]} eggs, Available: {available} eggs."
                        )
                    }
                )

        # Pass 2: Execute atomic StockMovements (Good GRV -> Warehouse, Damaged -> Quarantine)
        for item in items:
            g_qty = int(item.verified_good_qty or 0)
            g_base = int(item.verified_good_base_qty or 0)
            d_qty = int(item.verified_damaged_qty or 0)
            d_base = int(item.verified_damaged_base_qty or 0)

            if g_base > 0 and not item.good_movement_id:
                good_mv = StockMovement.objects.create(
                    product=item.product,
                    batch=item.batch,
                    source_location=salesman_loc,
                    destination_location=wh_loc,
                    movement_type=MovementType.RETURN,
                    quantity=g_qty,
                    packaging_unit=item.packaging_unit,
                    base_quantity=g_base,
                    reference_number=f"{vr.return_number}-GRV",
                    notes=f"Owner-approved Van Good GRV ({vr.return_number}). {vr.discrepancy_reason}".strip(),
                    created_by=approved_by,
                )
                item.good_movement = good_mv

            if d_base > 0 and not item.damaged_movement_id:
                dmg_reason = item.item_discrepancy_reason or vr.discrepancy_reason or f"Van damaged stock return ({vr.return_number})"
                dmg_mv = StockMovement.objects.create(
                    product=item.product,
                    batch=item.batch,
                    source_location=salesman_loc,
                    destination_location=damaged_loc,
                    movement_type=MovementType.DAMAGE,
                    quantity=d_qty,
                    packaging_unit=item.packaging_unit,
                    base_quantity=d_base,
                    reference_number=f"{vr.return_number}-DMG-{str(uuid.uuid4())[:6]}",
                    notes=f"Owner-approved Van Damaged Return ({vr.return_number}): {dmg_reason}",
                    created_by=approved_by,
                )
                dmg_rec = DamageRecord.objects.create(
                    product=item.product,
                    batch=item.batch,
                    location=salesman_loc,
                    packaging_unit=item.packaging_unit,
                    quantity=d_qty,
                    base_quantity=d_base,
                    reason=dmg_reason[:255],
                    notes=f"Linked to Van Return {vr.return_number}. {notes}".strip(),
                    reported_by=vr.verified_by or vr.submitted_by,
                    movement=dmg_mv,
                )
                item.damaged_movement = dmg_mv
                item.damage_record = dmg_rec

            item.save(update_fields=["good_movement", "damaged_movement", "damage_record"])

        vr.status = VanReturnStatus.APPROVED
        vr.approved_by = approved_by
        vr.approved_at = timezone.now()
        if notes:
            vr.notes = f"{vr.notes}\n{notes}".strip() if vr.notes else notes.strip()
        vr.save(update_fields=["status", "approved_by", "approved_at", "verified_by", "verified_at", "notes"])

        _log_audit(
            vr,
            action="APPROVED",
            actor=approved_by,
            notes=notes or "Owner approved van return and posted stock movements.",
        )
        return vr


def reject_van_return(
    *,
    van_return: VanReturn,
    rejected_by: User,
    rejection_reason: str,
) -> VanReturn:
    if rejected_by.role != UserRole.OWNER:
        raise PermissionDenied("Only OWNER can reject van returns.")
    clean_reason = (rejection_reason or "").strip()
    if not clean_reason:
        raise ValidationError({"rejection_reason": "A rejection reason is required."})

    with transaction.atomic():
        vr = VanReturn.objects.select_for_update().get(id=van_return.id)
        if vr.status not in (VanReturnStatus.PENDING_VERIFICATION, VanReturnStatus.PENDING_APPROVAL):
            raise ValidationError({"status": f"Cannot reject return in status '{vr.get_status_display()}'."})

        vr.status = VanReturnStatus.REJECTED
        vr.rejected_by = rejected_by
        vr.rejected_at = timezone.now()
        vr.rejection_reason = clean_reason
        vr.save(update_fields=["status", "rejected_by", "rejected_at", "rejection_reason"])

        _log_audit(vr, action="REJECTED", actor=rejected_by, notes=clean_reason)
        return vr


def reverse_van_return(
    *,
    van_return: VanReturn,
    reversed_by: User,
    reason: str,
) -> VanReturn:
    if reversed_by.role != UserRole.OWNER:
        raise PermissionDenied("Only OWNER can reverse an approved van return.")
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"reason": "A correction/reversal reason is required."})

    failed_audit_payload = None

    with transaction.atomic():
        vr = VanReturn.objects.select_for_update().get(id=van_return.id)
        if vr.status != VanReturnStatus.APPROVED:
            raise ValidationError({"status": "Only APPROVED van returns can be reversed."})

        items = list(vr.items.select_related("product", "batch", "good_movement", "damaged_movement").all())
        movements_to_reverse = []
        location_ids = set()

        for item in items:
            for mv in (item.good_movement, item.damaged_movement):
                if mv and not mv.is_reversed:
                    movements_to_reverse.append((item, mv))
                    location_ids.add(mv.source_location_id)
                    location_ids.add(mv.destination_location_id)

        # Lock all relevant source and destination stock locations in deterministic order
        if location_ids:
            list(StockLocation.objects.select_for_update().filter(id__in=location_ids).order_by("id"))

        # Pass 1: Validate that full required quantities are still available at each destination location
        demand_by_key = {}
        for _, mv in movements_to_reverse:
            key = (mv.destination_location_id, mv.product_id, mv.batch_id)
            demand_by_key[key] = demand_by_key.get(key, 0) + int(mv.base_quantity)

        for _, mv in movements_to_reverse:
            key = (mv.destination_location_id, mv.product_id, mv.batch_id)
            required = demand_by_key[key]
            available = get_available_stock(mv.destination_location, product=mv.product, batch=mv.batch)
            if available < required:
                loc_label = mv.destination_location.name
                batch_label = f" (Batch {mv.batch.batch_number})" if mv.batch else ""
                failed_audit_payload = {
                    "msg": (
                        f"Cannot reverse {vr.return_number}: insufficient stock at '{loc_label}' "
                        f"for '{mv.product.name}'{batch_label}. "
                        f"Required to reverse: {required} eggs, Currently available: {available} eggs."
                    ),
                    "metadata": {
                        "location": loc_label,
                        "product_id": str(mv.product_id),
                        "batch_id": str(mv.batch_id) if mv.batch_id else None,
                        "required_eggs": required,
                        "available_eggs": available,
                    },
                }
                break

        if not failed_audit_payload:
            # Pass 2: All checks passed; create compensating REVERSAL movements atomically
            for _, mv in movements_to_reverse:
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
                    notes=f"Van Return Reversal ({vr.return_number}): {clean_reason}",
                    created_by=reversed_by,
                )
                mv.is_reversed = True
                mv.reversed_by_movement = rev_mv
                mv.save(update_fields=["is_reversed", "reversed_by_movement"])

            vr.status = VanReturnStatus.REVERSED
            vr.reversed_by = reversed_by
            vr.reversed_at = timezone.now()
            vr.reversal_reason = clean_reason
            vr.save(update_fields=["status", "reversed_by", "reversed_at", "reversal_reason"])

            _log_audit(vr, action="REVERSED", actor=reversed_by, notes=clean_reason)
            return vr

    # Transaction exited cleanly with no movements created; log failed attempt and raise ValidationError
    _log_audit(
        van_return,
        action="REVERSAL_REJECTED",
        actor=reversed_by,
        notes=failed_audit_payload["msg"],
        metadata=failed_audit_payload["metadata"],
    )
    raise ValidationError({"non_field_errors": [failed_audit_payload["msg"]]})
