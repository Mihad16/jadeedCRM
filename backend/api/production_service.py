"""
Production & Raw-to-Finished Traceability Service for Jadeed Al Jazeera CRM.

Implements:
  - Calculating raw eggs required from configured product packaging capacity
  - Atomic single-batch and multi-batch raw egg consumption from OriginStockReceipt
  - Creating separate traceable StockBatch + StockMovement(PRODUCTION_OUTPUT) per source batch
    so different suppliers and countries of origin are NEVER merged
  - Idempotency protection & negative-stock prevention via row-level locking
  - Safe auditable production reversal via compensating movements
"""

import uuid
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .inventory_service import get_available_stock
from .models import (
    MovementType,
    OriginStockReceipt,
    PackagingUnit,
    PackagingUnitType,
    Product,
    ProductionBatch,
    ProductionConsumption,
    ProductionDestinationType,
    ProductionStatus,
    StockBatch,
    StockLocation,
    StockMovement,
    User,
    UserRole,
    Warehouse,
)


def resolve_production_capacity(
    *,
    product: Product,
    quantity_produced: int,
    packaging_unit: PackagingUnit | None = None,
    eggs_per_pack: int | None = None,
) -> tuple[int, PackagingUnit | None, int]:
    """
    Resolves exact eggs per pack and total raw eggs required for a production run.
    Priority:
      1. Explicit `eggs_per_pack` if provided
      2. Explicit `packaging_unit.eggs_per_unit` if provided
      3. Configured `product.eggs_per_pack`
      4. Configured `product.default_packaging_unit.eggs_per_unit`
    """
    if quantity_produced is None or int(quantity_produced) <= 0:
        raise ValidationError({"quantity_produced": "Production quantity must be greater than zero."})

    qty = int(quantity_produced)
    resolved_unit = packaging_unit or product.default_packaging_unit

    if eggs_per_pack is not None:
        epu = int(eggs_per_pack)
        if epu <= 0:
            raise ValidationError({"eggs_per_pack": "Eggs per pack must be greater than zero."})
    elif (
        product.eggs_per_piece
        and product.pieces_per_carton
        and (packaging_unit is None or packaging_unit.name == PackagingUnitType.CARTON)
    ):
        if packaging_unit is not None and not packaging_unit.is_active:
            raise ValidationError({"packaging_unit_id": f"Packaging unit '{packaging_unit.name}' is inactive."})
        epu = int(product.resolved_eggs_per_carton)
    elif (
        product.eggs_per_piece
        and packaging_unit is not None
        and packaging_unit.name == PackagingUnitType.PIECE
    ):
        if not packaging_unit.is_active:
            raise ValidationError({"packaging_unit_id": f"Packaging unit '{packaging_unit.name}' is inactive."})
        epu = int(product.resolved_eggs_per_piece)
    elif packaging_unit is not None:
        if not packaging_unit.is_active:
            raise ValidationError({"packaging_unit_id": f"Packaging unit '{packaging_unit.name}' is inactive."})
        epu = int(packaging_unit.eggs_per_unit)
    elif product.eggs_per_pack and int(product.eggs_per_pack) > 0:
        epu = int(product.eggs_per_pack)
    elif product.default_packaging_unit_id and product.default_packaging_unit:
        epu = int(product.default_packaging_unit.eggs_per_unit)
    else:
        raise ValidationError(
            {
                "product_id": (
                    f"Product '{product.name}' has no configured packaging capacity (eggs per pack). "
                    "Please configure eggs per pack on the product or select a packaging unit."
                )
            }
        )

    return epu, resolved_unit, qty * epu


def create_production_batch(
    *,
    warehouse: Warehouse,
    product: Product,
    quantity_produced: int,
    allocations: list[dict],
    packaging_unit: PackagingUnit | None = None,
    eggs_per_pack: int | None = None,
    destination_type: str = ProductionDestinationType.WAREHOUSE,
    destination_salesman: User | None = None,
    production_date=None,
    expiry_date=None,
    notes: str = "",
    idempotency_key: str | None = None,
    created_by: User,
) -> ProductionBatch:
    """
    Atomically converts raw supplier eggs from 1 or more exact OriginStockReceipt batches
    into traceable finished StockBatch + StockMovement(PRODUCTION_OUTPUT) entries.
    Supports routing finished stock to:
      - WAREHOUSE (Sales Warehouse, default)
      - SALESMAN (Directly to a Salesman / Van without double-adding to Warehouse)
    Each source supplier/batch produces its own StockBatch so origins/suppliers never mix.
    """
    if not warehouse.is_active:
        raise ValidationError({"warehouse_id": f"Warehouse '{warehouse.name}' is inactive."})
    if not product.is_active:
        raise ValidationError({"product_id": f"Product '{product.name}' is inactive."})
    if created_by is None:
        raise ValidationError({"created_by": "Authenticated staff user is required for production."})

    dest_type = (destination_type or ProductionDestinationType.WAREHOUSE).strip().upper()
    if dest_type not in (ProductionDestinationType.WAREHOUSE, ProductionDestinationType.SALESMAN):
        raise ValidationError({"destination_type": "Invalid destination type. Choose WAREHOUSE or SALESMAN."})

    if dest_type == ProductionDestinationType.SALESMAN:
        if destination_salesman is None:
            raise ValidationError(
                {"destination_salesman_id": "Please select a salesman / van for direct allocation."}
            )
        if not destination_salesman.is_active or destination_salesman.role != UserRole.SALESMAN:
            raise ValidationError(
                {"destination_salesman_id": "Target recipient must be an active SALESMAN user."}
            )
    else:
        destination_salesman = None

    resolved_epu, resolved_unit, total_required = resolve_production_capacity(
        product=product,
        quantity_produced=quantity_produced,
        packaging_unit=packaging_unit,
        eggs_per_pack=eggs_per_pack,
    )

    if not allocations or len(allocations) == 0:
        raise ValidationError({"allocations": "At least one source raw egg batch is required."})

    normalized_allocations = []
    seen_receipt_ids = set()
    allocated_sum = 0
    for idx, alloc in enumerate(allocations, start=1):
        rid = str(alloc.get("source_receipt_id") or "").strip()
        if not rid:
            raise ValidationError({"allocations": f"Row {idx}: Source raw stock batch is required."})
        if rid in seen_receipt_ids:
            raise ValidationError(
                {"allocations": f"Duplicate source batch selected in row {idx}. Combine quantities per source batch."}
            )
        seen_receipt_ids.add(rid)

        try:
            eggs_val = int(alloc.get("eggs_consumed", 0))
        except (TypeError, ValueError):
            eggs_val = 0
        if eggs_val <= 0:
            raise ValidationError({"allocations": f"Row {idx}: Eggs consumed must be greater than zero."})

        allocated_sum += eggs_val
        normalized_allocations.append((rid, eggs_val))

    if allocated_sum != total_required:
        raise ValidationError(
            {
                "allocations": (
                    f"Total allocated raw eggs ({allocated_sum:,}) must exactly equal "
                    f"required eggs ({total_required:,} = {int(quantity_produced)} x {resolved_epu})."
                )
            }
        )

    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    eff_date = production_date or timezone.localdate()

    try:
        with transaction.atomic():
            if clean_key:
                existing = ProductionBatch.objects.filter(idempotency_key=clean_key).first()
                if existing:
                    return existing

            wh_loc = StockLocation.get_warehouse_location(warehouse)
            ext_loc = StockLocation.get_external_location()
            target_loc = wh_loc
            lock_loc_ids = [wh_loc.id]
            if dest_type == ProductionDestinationType.SALESMAN:
                salesman_loc = StockLocation.get_salesman_location(destination_salesman)
                target_loc = salesman_loc
                if salesman_loc.id not in lock_loc_ids:
                    lock_loc_ids.append(salesman_loc.id)
            for loc_id in sorted(lock_loc_ids):
                StockLocation.objects.select_for_update().get(id=loc_id)

            # Lock source raw receipts in deterministic UUID order to prevent race conditions & deadlocks
            sorted_ids = sorted(rid for rid, _ in normalized_allocations)
            locked_receipts = {}
            for r_id in sorted_ids:
                try:
                    rec = OriginStockReceipt.objects.select_for_update().get(id=r_id)
                except OriginStockReceipt.DoesNotExist:
                    raise ValidationError({"allocations": f"Source raw stock batch '{r_id}' not found."})
                locked_receipts[str(rec.id)] = rec

            if clean_key:
                existing = ProductionBatch.objects.filter(idempotency_key=clean_key).first()
                if existing:
                    return existing

            # Validate remaining raw eggs for each locked receipt
            for rid, eggs_needed in normalized_allocations:
                rec = locked_receipts[rid]
                if rec.is_reversed:
                    raise ValidationError(
                        {"allocations": f"Raw batch '{rec.batch_reference}' ({rec.receipt_number}) is reversed."}
                    )
                if rec.warehouse_id and rec.warehouse_id != warehouse.id:
                    raise ValidationError(
                        {
                            "allocations": (
                                f"Raw batch '{rec.batch_reference}' belongs to warehouse "
                                f"'{rec.warehouse.name}', not '{warehouse.name}'."
                            )
                        }
                    )
                available_raw = rec.remaining_eggs
                if available_raw < eggs_needed:
                    raise ValidationError(
                        {
                            "allocations": (
                                f"Insufficient raw eggs in batch '{rec.batch_reference}' "
                                f"({rec.supplier.name} / {rec.country.name}). "
                                f"Required: {eggs_needed:,} eggs, Remaining: {available_raw:,} eggs."
                            )
                        }
                    )

            pb = ProductionBatch(
                warehouse=warehouse,
                product=product,
                packaging_unit=resolved_unit,
                quantity_produced=int(quantity_produced),
                eggs_per_pack=resolved_epu,
                total_eggs_required=total_required,
                production_date=eff_date,
                expiry_date=expiry_date,
                status=ProductionStatus.COMPLETED,
                destination_type=dest_type,
                destination_salesman=destination_salesman,
                notes=(notes or "").strip(),
                idempotency_key=clean_key,
                created_by=created_by,
            )
            pb.full_clean()
            pb.save()

            multi_source = len(normalized_allocations) > 1
            for idx, (rid, eggs_needed) in enumerate(normalized_allocations, start=1):
                rec = locked_receipts[rid]
                ProductionConsumption.objects.create(
                    production_batch=pb,
                    source_receipt=rec,
                    country_of_origin=rec.country,
                    origin_supplier=rec.supplier,
                    raw_batch_reference=rec.batch_reference,
                    eggs_consumed=eggs_needed,
                )

                # Separate traceable StockBatch per source batch — never mix origins or suppliers
                batch_num = f"{pb.production_number}-{idx:02d}" if multi_source else pb.production_number
                sb = StockBatch(
                    product=product,
                    warehouse=warehouse,
                    batch_number=batch_num,
                    origin_supplier=rec.supplier,
                    country_of_origin=rec.country,
                    source_receipt=rec,
                    production_batch=pb,
                    eggs_per_pack=resolved_epu,
                    received_date=eff_date,
                    expiry_date=expiry_date or rec.expiry_date,
                    notes=(
                        f"Produced in {pb.production_number} from {rec.supplier.name} "
                        f"({rec.country.name}) raw batch {rec.batch_reference}"
                    ),
                )
                sb.full_clean()
                sb.save()

                # Express movement quantity in unit if exact multiple, otherwise in eggs (pieces)
                if resolved_unit and eggs_needed % resolved_epu == 0:
                    mov_qty = eggs_needed // resolved_epu
                    mov_unit = resolved_unit
                else:
                    mov_qty = eggs_needed
                    mov_unit = None

                dest_note = (
                    f" -> Direct to {destination_salesman.get_full_name() or destination_salesman.email}"
                    if dest_type == ProductionDestinationType.SALESMAN
                    else ""
                )
                mov = StockMovement(
                    product=product,
                    batch=sb,
                    source_location=ext_loc,
                    destination_location=target_loc,
                    movement_type=MovementType.PRODUCTION_OUTPUT,
                    quantity=mov_qty,
                    packaging_unit=mov_unit,
                    base_quantity=eggs_needed,
                    movement_date=eff_date,
                    reference_number=pb.production_number,
                    production_batch=pb,
                    notes=(
                        f"Production {pb.production_number}{dest_note}: {eggs_needed:,} eggs from "
                        f"{rec.supplier.name} ({rec.country.name}, raw batch {rec.batch_reference})"
                    ),
                    created_by=created_by,
                )
                mov.full_clean()
                mov.save()

            return pb
    except IntegrityError:
        if clean_key:
            existing = ProductionBatch.objects.filter(idempotency_key=clean_key).first()
            if existing:
                return existing
        raise


def reverse_production_batch(
    *,
    production_batch: ProductionBatch,
    reason: str,
    reversed_by: User,
) -> ProductionBatch:
    """
    Safely reverses a ProductionBatch via compensating REVERSAL StockMovements
    and restores consumed raw egg stock on the source OriginStockReceipts.
    Blocked if any finished stock produced by this batch has already left the warehouse
    (e.g. transferred to a van, adjusted, or damaged).
    """
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"reason": "A documented reason is required to reverse production."})

    with transaction.atomic():
        pb = ProductionBatch.objects.select_for_update().get(id=production_batch.id)
        if pb.status == ProductionStatus.REVERSED:
            raise ValidationError({"detail": f"Production batch '{pb.production_number}' is already reversed."})

        wh_loc = StockLocation.get_warehouse_location(pb.warehouse)
        ext_loc = StockLocation.get_external_location()
        lock_loc_ids = [wh_loc.id]
        if pb.destination_salesman_id:
            salesman_loc = StockLocation.get_salesman_location(pb.destination_salesman)
            if salesman_loc.id not in lock_loc_ids:
                lock_loc_ids.append(salesman_loc.id)
        for loc_id in sorted(lock_loc_ids):
            StockLocation.objects.select_for_update().get(id=loc_id)

        consumptions = list(
            pb.consumptions.select_for_update().filter(is_reversed=False).order_by("source_receipt_id")
        )
        # Lock source receipts in deterministic order
        for c in sorted(consumptions, key=lambda x: str(x.source_receipt_id)):
            OriginStockReceipt.objects.select_for_update().get(id=c.source_receipt_id)

        output_movements = list(
            StockMovement.objects.select_for_update().filter(
                production_batch=pb,
                movement_type=MovementType.PRODUCTION_OUTPUT,
                is_reversed=False,
            )
        )

        # Verify no produced finished batch stock has been transferred/consumed out of its destination
        for mov in output_movements:
            dest_loc = mov.destination_location
            avail = get_available_stock(dest_loc, product=pb.product, batch=mov.batch)
            if avail < mov.base_quantity:
                batch_label = mov.batch.batch_number if mov.batch else pb.production_number
                raise ValidationError(
                    {
                        "detail": (
                            f"Cannot reverse production '{pb.production_number}' because finished batch "
                            f"'{batch_label}' only has {avail:,} of {mov.base_quantity:,} eggs remaining at "
                            f"'{dest_loc.name}'. Reverse downstream transfers/sales first."
                        )
                    }
                )

        now = timezone.now()
        for mov in output_movements:
            rev_mov = StockMovement(
                product=mov.product,
                batch=mov.batch,
                source_location=mov.destination_location,
                destination_location=ext_loc,
                movement_type=MovementType.REVERSAL,
                quantity=mov.quantity,
                packaging_unit=mov.packaging_unit,
                base_quantity=mov.base_quantity,
                movement_date=timezone.localdate(),
                reference_number=f"REV-{pb.production_number}",
                production_batch=pb,
                reversal_reason=clean_reason,
                notes=f"Reversal of production {pb.production_number}: {clean_reason}",
                created_by=reversed_by,
            )
            rev_mov.full_clean()
            rev_mov.save()

            mov.is_reversed = True
            mov.reversed_by_movement = rev_mov
            mov.reversal_reason = clean_reason
            mov.cancelled_by = reversed_by
            mov.cancelled_at = now
            mov.save(
                update_fields=[
                    "is_reversed",
                    "reversed_by_movement",
                    "reversal_reason",
                    "cancelled_by",
                    "cancelled_at",
                ]
            )

        for c in consumptions:
            c.is_reversed = True
            c.reversed_at = now
            c.save(update_fields=["is_reversed", "reversed_at"])

        pb.status = ProductionStatus.REVERSED
        pb.reversed_by = reversed_by
        pb.reversed_at = now
        pb.reversal_reason = clean_reason
        pb.save(
            update_fields=[
                "status",
                "reversed_by",
                "reversed_at",
                "reversal_reason",
                "updated_at",
            ]
        )
        return pb
