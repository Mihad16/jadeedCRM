"""
Traceable Stock Ledger and Inventory Service for Jadeed Al Jazeera CRM — Day 4.

Provides exact, atomic operations for:
  - Stock Receiving (External -> Warehouse)
  - Salesman Stock Allocation / Transfers (Warehouse -> Salesman Van)
  - Salesman Returns (Salesman Van -> Warehouse upon confirmation)
  - Damage & Breakage Quarantine (Warehouse/Van -> Damaged Location)
  - Physical Inventory Adjustments (Cycle count reconciliations)
  - Double-entry stock balance calculations from immutable StockMovement ledger
"""

from decimal import Decimal
import uuid
from django.db import transaction, models
from django.db.models import Case, F, Q, Sum, Value, When
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import (
    DamageRecord,
    MovementType,
    PackagingUnit,
    PackagingUnitType,
    Product,
    ReturnRequestStatus,
    StockBatch,
    StockLocation,
    StockLocationType,
    StockMovement,
    StockReturnRequest,
    User,
    UserRole,
    Warehouse,
)


def resolve_unit_eggs_for_product(
    product: Product | None,
    packaging_unit: PackagingUnit | None,
) -> int:
    """
    Resolves eggs per unit for a given (product, packaging_unit) pair.
    If the product has dynamic packaging configured (eggs_per_piece + pieces_per_carton):
      - CARTON -> product.resolved_eggs_per_carton
      - PIECE  -> product.resolved_eggs_per_piece
    Otherwise falls back to packaging_unit.eggs_per_unit (or 1 when unit is None).
    """
    if packaging_unit is None:
        return 1
    if product is not None and product.eggs_per_piece and product.pieces_per_carton:
        if packaging_unit.name == PackagingUnitType.CARTON:
            return int(product.resolved_eggs_per_carton)
        if packaging_unit.name == PackagingUnitType.PIECE:
            return int(product.resolved_eggs_per_piece)
    return int(packaging_unit.eggs_per_unit)


def calculate_base_quantity(
    quantity: int,
    packaging_unit: PackagingUnit | None,
    product: Product | None = None,
) -> int:
    """
    Converts packaging unit quantity to individual egg count (base quantity).
    Guarantees positive integer conversions and respects dynamic product packaging.
    """
    if quantity is None or quantity <= 0:
        raise ValidationError({"quantity": "Quantity must be a positive integer greater than zero."})

    qty_int = int(quantity)
    if packaging_unit:
        return qty_int * resolve_unit_eggs_for_product(product, packaging_unit)
    # Default: pieces (1 egg per unit)
    return qty_int


def get_location_balance(location: StockLocation, product: Product | None = None, batch: StockBatch | None = None) -> int:
    """
    Computes current stock balance at a specific StockLocation directly
    from the immutable StockMovement ledger.

    Balance = Sum(Incoming base_quantity) - Sum(Outgoing base_quantity)
    """
    filters = Q(destination_location=location) | Q(source_location=location)
    qs = StockMovement.objects.filter(filters)

    if product:
        qs = qs.filter(product=product)
    if batch:
        qs = qs.filter(batch=batch)

    result = qs.aggregate(
        balance=Coalesce(
            Sum(
                Case(
                    When(destination_location=location, then=F("base_quantity")),
                    When(source_location=location, then=-F("base_quantity")),
                    default=Value(0),
                    output_field=models.IntegerField(),
                )
            ),
            Value(0),
        )
    )
    return result["balance"] or 0


def get_location_batch_breakdown(location: StockLocation, product: Product) -> dict:
    """
    Computes reconciled per-batch and legacy unbatched balances at a StockLocation
    for a given Product, ensuring:
      - Historical unbatched deductions (batch=None) offset legacy non-production batches
        first so batch balances never overstate actual physical stock at the location.
      - Positive legacy unbatched balances (e.g. pre-migration van inventory) are preserved
        under `legacy_unbatched_eggs` without mutating historical StockMovement rows.
      - Sum(batch balances) + legacy_unbatched_eggs == max(0, total_eggs).
    """
    total_eggs = get_location_balance(location, product=product)
    if total_eggs <= 0:
        return {
            "total_eggs": total_eggs,
            "batches": [],
            "batch_map": {},
            "legacy_unbatched_eggs": 0,
        }

    rows = (
        StockMovement.objects.filter(
            Q(destination_location=location) | Q(source_location=location),
            product=product,
        )
        .values("batch_id")
        .annotate(
            net_eggs=Coalesce(
                Sum(
                    Case(
                        When(destination_location=location, then=F("base_quantity")),
                        When(source_location=location, then=-F("base_quantity")),
                        default=Value(0),
                        output_field=models.IntegerField(),
                    )
                ),
                Value(0),
            )
        )
    )

    unbatched_net = 0
    raw_batch_map = {}
    for row in rows:
        b_id = row["batch_id"]
        net = int(row["net_eggs"] or 0)
        if b_id is None:
            unbatched_net += net
        else:
            raw_batch_map[b_id] = net

    deficit = max(0, -unbatched_net)
    for val in raw_batch_map.values():
        if val < 0:
            deficit += abs(val)

    batch_objs = {}
    if raw_batch_map:
        for b in (
            StockBatch.objects.filter(id__in=raw_batch_map.keys())
            .select_related(
                "origin_supplier",
                "country_of_origin",
                "source_receipt",
                "production_batch",
            )
            .order_by("received_date", "created_at", "id")
        ):
            batch_objs[b.id] = b

    legacy_batches = []
    production_batches = []
    for b_id, b in batch_objs.items():
        net = raw_batch_map.get(b_id, 0)
        if net <= 0:
            continue
        if b.production_batch_id is None:
            legacy_batches.append([b, net])
        else:
            production_batches.append([b, net])

    # Offset legacy unbatched deductions against legacy non-production batches first
    for entry in legacy_batches:
        if deficit <= 0:
            break
        deduct = min(entry[1], deficit)
        entry[1] -= deduct
        deficit -= deduct

    for entry in production_batches:
        if deficit <= 0:
            break
        deduct = min(entry[1], deficit)
        entry[1] -= deduct
        deficit -= deduct

    reconciled_batches = []
    batch_map = {}
    allocated_sum = 0
    for b, bal in legacy_batches + production_batches:
        if bal <= 0:
            continue
        # Ensure cumulative batch sum never exceeds total_eggs
        if allocated_sum + bal > total_eggs:
            bal = max(0, total_eggs - allocated_sum)
        if bal <= 0:
            continue
        allocated_sum += bal
        batch_map[b.id] = bal
        reconciled_batches.append({
            "batch_id": str(b.id),
            "batch_number": b.batch_number,
            "received_date": b.received_date,
            "expiry_date": b.expiry_date,
            "origin_supplier_id": str(b.origin_supplier_id) if b.origin_supplier_id else None,
            "origin_supplier_name": b.origin_supplier.name if b.origin_supplier else "",
            "country_of_origin_id": str(b.country_of_origin_id) if b.country_of_origin_id else None,
            "country_of_origin_name": b.country_of_origin.name if b.country_of_origin else "",
            "source_receipt_id": str(b.source_receipt_id) if b.source_receipt_id else None,
            "source_receipt_number": b.source_receipt.receipt_number if b.source_receipt else "",
            "raw_batch_reference": b.source_receipt.batch_reference if b.source_receipt else "",
            "production_batch_id": str(b.production_batch_id) if b.production_batch_id else None,
            "production_number": b.production_batch.production_number if b.production_batch else "",
            "eggs_per_pack": b.eggs_per_pack,
            "is_legacy": b.production_batch_id is None,
            "balance_eggs": bal,
            "trays": bal // 30,
            "cartons": bal // 360,
        })

    legacy_unbatched_eggs = max(0, total_eggs - allocated_sum)
    return {
        "total_eggs": total_eggs,
        "batches": reconciled_batches,
        "batch_map": batch_map,
        "legacy_unbatched_eggs": legacy_unbatched_eggs,
    }


def get_available_stock(location: StockLocation, product: Product, batch: StockBatch | None = None) -> int:
    """
    Returns available egg count at a location (or specific batch at that location).
    Uses reconciled batch breakdown when `batch` is provided so legacy unbatched
    deductions never overstate available batch stock.
    """
    if batch is None:
        return get_location_balance(location, product=product)
    breakdown = get_location_batch_breakdown(location, product=product)
    return breakdown["batch_map"].get(batch.id, 0)


def receive_stock(
    product: Product,
    warehouse: Warehouse,
    batch_number: str,
    quantity: int,
    packaging_unit: PackagingUnit | None,
    received_date=None,
    expiry_date=None,
    reference_number: str = "",
    notes: str = "",
    created_by: User = None,
    idempotency_key: str | None = None,
) -> StockMovement:
    """
    Records stock receipt from supplier/opening into warehouse depot.
    Atomically creates batch record and ledger movement with optional idempotency protection.
    """
    if not batch_number or not batch_number.strip():
        raise ValidationError({"batch_number": "Batch number is required for egg intake traceability."})

    base_quantity = calculate_base_quantity(quantity, packaging_unit, product=product)
    received_date = received_date or timezone.localdate()
    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None

    with transaction.atomic():
        if clean_key:
            existing = StockMovement.objects.filter(idempotency_key=clean_key).first()
            if existing:
                return existing

        batch, _ = StockBatch.objects.get_or_create(
            warehouse=warehouse,
            product=product,
            batch_number=batch_number.strip(),
            defaults={
                "received_date": received_date,
                "expiry_date": expiry_date,
                "notes": notes,
            },
        )

        external_loc = StockLocation.get_external_location()
        wh_loc = StockLocation.get_warehouse_location(warehouse)

        movement = StockMovement.objects.create(
            product=product,
            batch=batch,
            source_location=external_loc,
            destination_location=wh_loc,
            movement_type=MovementType.RECEIPT,
            quantity=quantity,
            packaging_unit=packaging_unit,
            base_quantity=base_quantity,
            movement_date=received_date,
            reference_number=reference_number.strip(),
            idempotency_key=clean_key,
            notes=notes.strip(),
            created_by=created_by,
        )
        return movement


def transfer_to_salesman(
    salesman_user: User,
    warehouse: Warehouse,
    product: Product,
    quantity: int,
    packaging_unit: PackagingUnit | None,
    batch: StockBatch | None = None,
    reference_number: str = "",
    notes: str = "",
    created_by: User = None,
    transfer_date=None,
    idempotency_key: str | None = None,
) -> StockMovement:
    """
    Issues egg stock from warehouse to a salesman's mobile van stock.
    Atomically validates active entities, locks source & destination StockLocations,
    verifies sufficient warehouse (and optional batch) stock to prevent negative inventory,
    enforces idempotency, and records an immutable double-entry StockMovement.
    """
    if salesman_user.role != UserRole.SALESMAN or not salesman_user.is_active:
        raise ValidationError({"salesman_id": "Target recipient must be an active SALESMAN user."})

    if not warehouse.is_active:
        raise ValidationError({"warehouse_id": f"Warehouse '{warehouse.name}' is inactive."})

    if not product.is_active:
        raise ValidationError({"product_id": f"Product '{product.name}' is inactive."})

    if packaging_unit is not None and not packaging_unit.is_active:
        raise ValidationError({"packaging_unit_id": f"Packaging unit '{packaging_unit.name}' is inactive."})

    if batch is not None:
        if batch.warehouse_id != warehouse.id:
            raise ValidationError(
                {"batch_id": f"Batch '{batch.batch_number}' does not belong to warehouse '{warehouse.name}'."}
            )
        if batch.product_id != product.id:
            raise ValidationError(
                {"batch_id": f"Batch '{batch.batch_number}' does not match product '{product.name}'."}
            )

    if created_by is None:
        raise ValidationError({"created_by": "Authenticated staff user is required for stock transfers."})

    base_quantity = calculate_base_quantity(quantity, packaging_unit, product=product)
    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    effective_date = transfer_date or timezone.localdate()

    with transaction.atomic():
        if clean_key:
            existing = StockMovement.objects.filter(idempotency_key=clean_key).first()
            if existing:
                return existing

        wh_loc = StockLocation.get_warehouse_location(warehouse)
        salesman_loc = StockLocation.get_salesman_location(salesman_user)

        # Lock both locations in deterministic UUID order to prevent race conditions & deadlocks
        for loc_id in sorted([wh_loc.id, salesman_loc.id]):
            StockLocation.objects.select_for_update().get(id=loc_id)

        if clean_key:
            existing = StockMovement.objects.filter(idempotency_key=clean_key).first()
            if existing:
                return existing

        # Concurrency safety: Verify available stock in source warehouse (and batch if specified)
        available_wh = get_available_stock(wh_loc, product=product)
        if available_wh < base_quantity:
            unit_name = packaging_unit.name if packaging_unit else "eggs"
            raise ValidationError(
                {
                    "non_field_errors": [
                        f"Insufficient stock in '{warehouse.name}'. "
                        f"Required: {base_quantity} eggs ({quantity} {unit_name}), "
                        f"Available: {available_wh} eggs."
                    ]
                }
            )

        if batch is None:
            breakdown = get_location_batch_breakdown(wh_loc, product=product)
            traced_batches = [b for b in breakdown["batches"] if not b["is_legacy"]]
            if traced_batches:
                raise ValidationError(
                    {
                        "batch_id": (
                            f"Please select the exact warehouse production batch for '{product.name}' "
                            "to preserve supplier and country traceability."
                        )
                    }
                )
        else:
            available_batch = get_available_stock(wh_loc, product=product, batch=batch)
            if available_batch < base_quantity:
                unit_name = packaging_unit.name if packaging_unit else "eggs"
                raise ValidationError(
                    {
                        "batch_id": (
                            f"Insufficient stock in batch '{batch.batch_number}'. "
                            f"Required: {base_quantity} eggs ({quantity} {unit_name}), "
                            f"Available in batch: {available_batch} eggs."
                        )
                    }
                )

        clean_ref = (reference_number or "").strip()
        if not clean_ref:
            clean_ref = f"TRF-{effective_date.strftime('%Y%m%d')}-{str(uuid.uuid4())[:6].upper()}"

        movement = StockMovement(
            product=product,
            batch=batch,
            source_location=wh_loc,
            destination_location=salesman_loc,
            movement_type=MovementType.TRANSFER,
            quantity=quantity,
            packaging_unit=packaging_unit,
            base_quantity=base_quantity,
            movement_date=effective_date,
            reference_number=clean_ref,
            idempotency_key=clean_key,
            notes=(notes or "").strip(),
            created_by=created_by,
        )
        movement.full_clean()
        movement.save()
        return movement


def get_transfer_balance_snapshot(warehouse: Warehouse, salesman_user: User, product: Product) -> dict:
    """
    Returns live warehouse and salesman van balances for a product,
    computed directly from the StockMovement ledger.
    """
    wh_loc = StockLocation.get_warehouse_location(warehouse)
    sm_loc = StockLocation.get_salesman_location(salesman_user)
    wh_bal = get_location_balance(wh_loc, product=product)
    van_bal = get_location_balance(sm_loc, product=product)
    return {
        "warehouse_balance": {
            "warehouse_id": str(warehouse.id),
            "warehouse_name": warehouse.name,
            "product_id": str(product.id),
            "product_name": product.name,
            "balance_eggs": wh_bal,
            "trays": wh_bal // 30,
            "cartons": wh_bal // 360,
        },
        "van_balance": {
            "salesman_id": salesman_user.id,
            "salesman_name": salesman_user.get_full_name() or salesman_user.email,
            "product_id": str(product.id),
            "product_name": product.name,
            "balance_eggs": van_bal,
            "trays": van_bal // 30,
            "cartons": van_bal // 360,
        },
    }


def create_return_request(
    salesman_user: User,
    warehouse: Warehouse,
    product: Product,
    quantity: int,
    packaging_unit: PackagingUnit | None,
    batch: StockBatch | None = None,
    reason: str = "",
    created_by: User = None,
) -> StockReturnRequest:
    """
    Initiates a return request for unsold stock from a salesman van.
    Status starts as PENDING and does NOT increase warehouse stock until confirmed.
    """
    base_quantity = calculate_base_quantity(quantity, packaging_unit, product=product)
    salesman_loc = StockLocation.get_salesman_location(salesman_user)

    available = get_available_stock(salesman_loc, product=product, batch=batch)
    if available < base_quantity:
        raise ValidationError(
            {
                "quantity": (
                    f"Salesman does not have enough stock on hand to return. "
                    f"Required: {base_quantity} eggs, Available: {available} eggs."
                )
            }
        )

    return StockReturnRequest.objects.create(
        salesman=salesman_user,
        warehouse=warehouse,
        product=product,
        batch=batch,
        packaging_unit=packaging_unit,
        quantity=quantity,
        base_quantity=base_quantity,
        reason=reason.strip(),
        created_by=created_by or salesman_user,
        status=ReturnRequestStatus.PENDING,
    )


def confirm_return_request(
    return_request: StockReturnRequest,
    confirmed_by: User,
) -> StockMovement:
    """
    Confirms an unsold stock return.
    Atomically verifies salesman stock, moves stock into the warehouse,
    and marks the return request CONFIRMED.
    """
    if return_request.status != ReturnRequestStatus.PENDING:
        raise ValidationError({"status": f"Return request is already {return_request.get_status_display()}."})

    with transaction.atomic():
        salesman_loc = StockLocation.get_salesman_location(return_request.salesman)
        StockLocation.objects.select_for_update().get(id=salesman_loc.id)
        wh_loc = StockLocation.get_warehouse_location(return_request.warehouse)
        StockLocation.objects.select_for_update().get(id=wh_loc.id)

        available = get_available_stock(
            salesman_loc,
            product=return_request.product,
            batch=return_request.batch,
        )
        if available < return_request.base_quantity:
            raise ValidationError(
                {
                    "non_field_errors": [
                        f"Insufficient stock on salesman van to complete return. "
                        f"Required: {return_request.base_quantity} eggs, Available: {available} eggs."
                    ]
                }
            )

        movement = StockMovement.objects.create(
            product=return_request.product,
            batch=return_request.batch,
            source_location=salesman_loc,
            destination_location=wh_loc,
            movement_type=MovementType.RETURN,
            quantity=return_request.quantity,
            packaging_unit=return_request.packaging_unit,
            base_quantity=return_request.base_quantity,
            reference_number=f"RET-{str(return_request.id)[:8]}",
            notes=f"Return confirmed: {return_request.reason}",
            created_by=confirmed_by,
        )

        return_request.status = ReturnRequestStatus.CONFIRMED
        return_request.confirmed_by = confirmed_by
        return_request.confirmed_at = timezone.now()
        return_request.movement = movement
        return_request.save(update_fields=["status", "confirmed_by", "confirmed_at", "movement"])

        return movement


def record_damage(
    product: Product,
    location: StockLocation,
    quantity: int,
    packaging_unit: PackagingUnit | None,
    reason: str,
    batch: StockBatch | None = None,
    notes: str = "",
    reported_by: User = None,
) -> DamageRecord:
    """
    Quarantines broken or damaged eggs from sellable stock.
    Atomically creates a DAMAGE movement to DAMAGED location and saves DamageRecord.
    """
    if not reason or not reason.strip():
        raise ValidationError({"reason": "A specific reason for damage/breakage is required."})

    base_quantity = calculate_base_quantity(quantity, packaging_unit, product=product)

    with transaction.atomic():
        available = get_available_stock(location, product=product, batch=batch)
        if available < base_quantity:
            raise ValidationError(
                {
                    "non_field_errors": [
                        f"Cannot record damage exceeding available stock at '{location.name}'. "
                        f"Required: {base_quantity} eggs, Available: {available} eggs."
                    ]
                }
            )

        damaged_loc = StockLocation.get_damaged_location()

        movement = StockMovement.objects.create(
            product=product,
            batch=batch,
            source_location=location,
            destination_location=damaged_loc,
            movement_type=MovementType.DAMAGE,
            quantity=quantity,
            packaging_unit=packaging_unit,
            base_quantity=base_quantity,
            reference_number=f"DMG-{str(uuid.uuid4())[:8]}",
            notes=f"Damage write-off: {reason}. {notes}".strip(),
            created_by=reported_by,
        )

        damage_record = DamageRecord.objects.create(
            product=product,
            batch=batch,
            location=location,
            packaging_unit=packaging_unit,
            quantity=quantity,
            base_quantity=base_quantity,
            reason=reason.strip(),
            notes=notes.strip(),
            reported_by=reported_by,
            movement=movement,
        )
        return damage_record


def adjust_stock(
    product: Product,
    warehouse: Warehouse,
    quantity: int | None = None,
    packaging_unit: PackagingUnit | None = None,
    adjustment_type: str | None = None,  # 'INCREASE' or 'DECREASE'
    reason: str = "",
    batch: StockBatch | None = None,
    notes: str = "",
    created_by: User = None,
    actual_quantity: int | None = None,
    idempotency_key: str | None = None,
) -> StockMovement:
    """
    Physical cycle-count audit adjustment & reconciliation.
    Restricted to OWNER and MANAGER roles.
    Supports two operating modes:
      1. Physical Count Reconciliation (actual_quantity provided):
         Calculates current system stock dynamically, locks the location,
         determines the exact delta, records previous, actual, and difference
         counts, and prevents duplicate submissions.
      2. Direct Differential Adjustment (quantity & adjustment_type provided):
         Classic cycle count increase/decrease.
    """
    if not reason or not reason.strip():
        raise ValidationError({"reason": "Audit justification reason is required for adjustments."})

    wh_loc = StockLocation.get_warehouse_location(warehouse)
    external_loc = StockLocation.get_external_location()

    with transaction.atomic():
        # Row-level lock on warehouse location to prevent race conditions during recount
        locked_loc = StockLocation.objects.select_for_update().get(id=wh_loc.id)

        # Idempotency duplicate check: if key is provided, return recent existing movement
        if idempotency_key and idempotency_key.strip():
            key_tag = f"[Key: {idempotency_key.strip()}]"
            existing = (
                StockMovement.objects.filter(
                    destination_location__in=[locked_loc, external_loc],
                    source_location__in=[locked_loc, external_loc],
                    product=product,
                    movement_type=MovementType.ADJUSTMENT,
                    notes__contains=key_tag,
                )
                .order_by("-created_at")
                .first()
            )
            if existing:
                return existing

        current_balance_eggs = get_available_stock(locked_loc, product=product, batch=batch)

        # -------------------------------------------------------------------
        # Mode 1: Physical Stock Reconciliation
        # -------------------------------------------------------------------
        if actual_quantity is not None:
            actual_qty_int = int(actual_quantity)
            if actual_qty_int < 0:
                raise ValidationError({"actual_quantity": "Actual physical quantity cannot be negative."})

            eggs_per_unit = packaging_unit.eggs_per_unit if packaging_unit else 1
            unit_display = packaging_unit.get_name_display() if packaging_unit else "Pieces"
            target_eggs = actual_qty_int * eggs_per_unit
            diff_eggs = target_eggs - current_balance_eggs

            if diff_eggs == 0:
                raise ValidationError(
                    {
                        "actual_quantity": (
                            f"Actual physical quantity ({actual_qty_int} {unit_display}) matches current system stock "
                            f"({current_balance_eggs // eggs_per_unit} {unit_display} / {current_balance_eggs} eggs). "
                            f"No adjustment needed."
                        )
                    }
                )

            if diff_eggs > 0:
                calc_adj_type = "INCREASE"
                src = external_loc
                dst = locked_loc
                delta_eggs = diff_eggs
            else:
                calc_adj_type = "DECREASE"
                src = locked_loc
                dst = external_loc
                delta_eggs = abs(diff_eggs)

                if current_balance_eggs < delta_eggs:
                    raise ValidationError(
                        {
                            "actual_quantity": (
                                f"Adjustment would result in negative stock. "
                                f"Current warehouse stock is {current_balance_eggs} eggs."
                            )
                        }
                    )

            # Determine unit representation for movement record
            if delta_eggs % eggs_per_unit == 0:
                adj_unit_qty = delta_eggs // eggs_per_unit
                adj_packaging_unit = packaging_unit
            else:
                adj_unit_qty = delta_eggs
                adj_packaging_unit = None

            # Structured audit note
            prev_units = current_balance_eggs // eggs_per_unit
            prev_rem = current_balance_eggs % eggs_per_unit
            prev_str = f"{prev_units} {unit_display}" + (f" + {prev_rem} eggs" if prev_rem else "")

            diff_units = diff_eggs // eggs_per_unit
            diff_rem = abs(diff_eggs) % eggs_per_unit
            diff_sign = "+" if diff_eggs > 0 else "-"
            diff_str = f"{diff_sign}{abs(diff_units)} {unit_display}" + (f" {diff_sign}{diff_rem} eggs" if diff_rem else "")

            clean_key = idempotency_key.strip() if idempotency_key else ""
            ref_num = f"ADJ-{clean_key[:12].upper()}" if clean_key else f"ADJ-{str(uuid.uuid4())[:8].upper()}"

            audit_notes = (
                f"[Physical Count Reconciliation] "
                f"System: {prev_str} ({current_balance_eggs} eggs) -> "
                f"Actual: {actual_qty_int} {unit_display} ({target_eggs} eggs) | "
                f"Diff: {diff_str} ({diff_eggs:+d} eggs) | "
                f"Reason: {reason.strip()}."
            )
            if notes and notes.strip():
                audit_notes += f" Notes: {notes.strip()}."
            if clean_key:
                audit_notes += f" [Key: {clean_key}]"

            movement = StockMovement.objects.create(
                product=product,
                batch=batch,
                source_location=src,
                destination_location=dst,
                movement_type=MovementType.ADJUSTMENT,
                quantity=adj_unit_qty,
                packaging_unit=adj_packaging_unit,
                base_quantity=delta_eggs,
                reference_number=ref_num,
                notes=audit_notes,
                created_by=created_by,
            )
            return movement

        # -------------------------------------------------------------------
        # Mode 2: Direct Differential Adjustment
        # -------------------------------------------------------------------
        if quantity is None or quantity <= 0:
            raise ValidationError({"quantity": "Quantity must be greater than zero for differential adjustments."})

        base_quantity = calculate_base_quantity(quantity, packaging_unit, product=product)

        if adjustment_type == "INCREASE":
            src = external_loc
            dst = locked_loc
        elif adjustment_type == "DECREASE":
            src = locked_loc
            dst = external_loc
            if current_balance_eggs < base_quantity:
                raise ValidationError(
                    {
                        "non_field_errors": [
                            f"Cannot perform negative adjustment exceeding warehouse stock. "
                            f"Available: {current_balance_eggs} eggs, Adjustment: {base_quantity} eggs."
                        ]
                    }
                )
        else:
            raise ValidationError({"adjustment_type": "Must be either 'INCREASE' or 'DECREASE'."})

        clean_key = idempotency_key.strip() if idempotency_key else ""
        ref_num = f"ADJ-{clean_key[:12].upper()}" if clean_key else f"ADJ-{str(uuid.uuid4())[:8].upper()}"
        audit_notes = f"Stock Audit Adjustment ({adjustment_type}): {reason.strip()}."
        if notes and notes.strip():
            audit_notes += f" {notes.strip()}."
        if clean_key:
            audit_notes += f" [Key: {clean_key}]"

        movement = StockMovement.objects.create(
            product=product,
            batch=batch,
            source_location=src,
            destination_location=dst,
            movement_type=MovementType.ADJUSTMENT,
            quantity=quantity,
            packaging_unit=packaging_unit,
            base_quantity=base_quantity,
            reference_number=ref_num,
            notes=audit_notes,
            created_by=created_by,
        )
        return movement


def transfer_batch_allocations_to_salesman(
    *,
    salesman_user: User,
    warehouse: Warehouse,
    items: list[dict],
    reference_number: str = "",
    notes: str = "",
    created_by: User,
    transfer_date=None,
    idempotency_key: str | None = None,
) -> list[StockMovement]:
    """
    Atomically allocates one or more finished product batches from warehouse to a salesman van.
    Each line creates a batch-tracked TRANSFER movement preserving supplier & country traceability.
    """
    if not items:
        raise ValidationError({"items": "At least one product batch line is required for van allocation."})

    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    with transaction.atomic():
        if clean_key:
            existing_list = list(
                StockMovement.objects.filter(idempotency_key__startswith=f"{clean_key}::").order_by("created_at")
            )
            if existing_list:
                return existing_list

        movements = []
        for idx, item in enumerate(items, start=1):
            product = Product.objects.get(id=item["product_id"])
            batch = StockBatch.objects.get(id=item["batch_id"]) if item.get("batch_id") else None
            pkg_unit = (
                PackagingUnit.objects.get(id=item["packaging_unit_id"])
                if item.get("packaging_unit_id")
                else None
            )
            scoped_key = f"{clean_key}::{idx}" if clean_key else None
            mov = transfer_to_salesman(
                salesman_user=salesman_user,
                warehouse=warehouse,
                product=product,
                quantity=int(item["quantity"]),
                packaging_unit=pkg_unit,
                batch=batch,
                reference_number=reference_number,
                notes=notes,
                created_by=created_by,
                transfer_date=transfer_date,
                idempotency_key=scoped_key,
            )
            movements.append(mov)
        return movements


def reverse_stock_movement(
    *,
    movement: StockMovement,
    reason: str,
    reversed_by: User,
) -> StockMovement:
    """
    Safely reverses an eligible StockMovement via a compensating REVERSAL ledger entry.
    Restricted to OWNER and MANAGER.
    Blocks reversing SALE/RETURN/PRODUCTION_OUTPUT/REVERSAL movements or any movement
    whose destination stock has already been consumed.
    """
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"reason": "A documented reason is required to reverse a stock movement."})

    disallowed = {
        MovementType.SALE,
        MovementType.RETURN,
        MovementType.PRODUCTION_OUTPUT,
        MovementType.REVERSAL,
    }

    with transaction.atomic():
        orig = StockMovement.objects.select_for_update().get(id=movement.id)
        if orig.is_reversed:
            raise ValidationError({"detail": "This stock movement has already been reversed."})
        if orig.movement_type in disallowed:
            raise ValidationError(
                {
                    "detail": (
                        f"Movements of type '{orig.get_movement_type_display()}' cannot be reversed directly here. "
                        "Use the linked Production Batch or Sales/Return workflow."
                    )
                }
            )

        if not orig.source_location_id or not orig.destination_location_id:
            raise ValidationError({"detail": "Movement is missing source or destination location."})

        loc_ids = sorted([orig.source_location_id, orig.destination_location_id])
        for loc_id in loc_ids:
            StockLocation.objects.select_for_update().get(id=loc_id)

        dst_loc = orig.destination_location
        src_loc = orig.source_location

        # If destination is a real internal inventory node (WAREHOUSE or SALESMAN), ensure stock wasn't consumed
        if dst_loc.location_type in (StockLocationType.WAREHOUSE, StockLocationType.SALESMAN):
            avail = get_available_stock(dst_loc, product=orig.product, batch=orig.batch)
            if avail < orig.base_quantity:
                raise ValidationError(
                    {
                        "detail": (
                            f"Cannot reverse movement because '{dst_loc.name}' only has {avail:,} eggs "
                            f"remaining (reversal requires {orig.base_quantity:,} eggs)."
                        )
                    }
                )

        rev_mov = StockMovement(
            product=orig.product,
            batch=orig.batch,
            source_location=dst_loc,
            destination_location=src_loc,
            movement_type=MovementType.REVERSAL,
            quantity=orig.quantity,
            packaging_unit=orig.packaging_unit,
            base_quantity=orig.base_quantity,
            movement_date=timezone.localdate(),
            reference_number=f"REV-{orig.reference_number or str(orig.id)[:8].upper()}",
            reversal_reason=clean_reason,
            notes=f"Reversal of {orig.movement_type} ({orig.reference_number or str(orig.id)[:8]}): {clean_reason}",
            created_by=reversed_by,
        )
        rev_mov.full_clean()
        rev_mov.save()

        orig.is_reversed = True
        orig.reversed_by_movement = rev_mov
        orig.reversal_reason = clean_reason
        orig.cancelled_by = reversed_by
        orig.cancelled_at = timezone.now()
        orig.save(
            update_fields=[
                "is_reversed",
                "reversed_by_movement",
                "reversal_reason",
                "cancelled_by",
                "cancelled_at",
            ]
        )
        return rev_mov
