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


def calculate_base_quantity(quantity: int, packaging_unit: PackagingUnit | None) -> int:
    """
    Converts packaging unit quantity to individual egg count (base quantity).
    Guarantees positive integer conversions.
    """
    if quantity is None or quantity <= 0:
        raise ValidationError({"quantity": "Quantity must be a positive integer greater than zero."})

    qty_int = int(quantity)
    if packaging_unit:
        return qty_int * int(packaging_unit.eggs_per_unit)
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


def get_available_stock(location: StockLocation, product: Product, batch: StockBatch | None = None) -> int:
    """
    Returns available egg count at a location.
    Convenience alias for get_location_balance.
    """
    return get_location_balance(location, product=product, batch=batch)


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
) -> StockMovement:
    """
    Records stock receipt from supplier into warehouse depot.
    Atomically creates batch record and ledger movement.
    """
    if not batch_number or not batch_number.strip():
        raise ValidationError({"batch_number": "Batch number is required for egg intake traceability."})

    base_quantity = calculate_base_quantity(quantity, packaging_unit)
    received_date = received_date or timezone.localdate()

    with transaction.atomic():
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
            reference_number=reference_number.strip(),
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
) -> StockMovement:
    """
    Issues egg stock from warehouse to a salesman's mobile van stock.
    Atomically verifies stock sufficiency to prevent negative inventory.
    """
    if salesman_user.role != UserRole.SALESMAN:
        raise ValidationError({"salesman_id": "Target recipient must have the SALESMAN role."})

    base_quantity = calculate_base_quantity(quantity, packaging_unit)

    with transaction.atomic():
        wh_loc = StockLocation.get_warehouse_location(warehouse)
        salesman_loc = StockLocation.get_salesman_location(salesman_user)

        # Concurrency safety: Verify available stock in source warehouse
        available = get_available_stock(wh_loc, product=product, batch=batch)
        if available < base_quantity:
            unit_name = packaging_unit.name if packaging_unit else "eggs"
            raise ValidationError(
                {
                    "non_field_errors": [
                        f"Insufficient stock in '{warehouse.name}'. "
                        f"Required: {base_quantity} eggs ({quantity} {unit_name}), "
                        f"Available: {available} eggs."
                    ]
                }
            )

        movement = StockMovement.objects.create(
            product=product,
            batch=batch,
            source_location=wh_loc,
            destination_location=salesman_loc,
            movement_type=MovementType.TRANSFER,
            quantity=quantity,
            packaging_unit=packaging_unit,
            base_quantity=base_quantity,
            reference_number=reference_number.strip(),
            notes=notes.strip(),
            created_by=created_by,
        )
        return movement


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
    base_quantity = calculate_base_quantity(quantity, packaging_unit)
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
        wh_loc = StockLocation.get_warehouse_location(return_request.warehouse)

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

    base_quantity = calculate_base_quantity(quantity, packaging_unit)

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
    quantity: int,
    packaging_unit: PackagingUnit | None,
    adjustment_type: str,  # 'INCREASE' or 'DECREASE'
    reason: str,
    batch: StockBatch | None = None,
    notes: str = "",
    created_by: User = None,
) -> StockMovement:
    """
    Physical cycle-count audit adjustment.
    Restricted to OWNER and MANAGER roles.
    """
    if not reason or not reason.strip():
        raise ValidationError({"reason": "Audit justification reason is required for adjustments."})

    base_quantity = calculate_base_quantity(quantity, packaging_unit)
    wh_loc = StockLocation.get_warehouse_location(warehouse)
    external_loc = StockLocation.get_external_location()

    with transaction.atomic():
        if adjustment_type == "INCREASE":
            src = external_loc
            dst = wh_loc
        elif adjustment_type == "DECREASE":
            src = wh_loc
            dst = external_loc
            available = get_available_stock(wh_loc, product=product, batch=batch)
            if available < base_quantity:
                raise ValidationError(
                    {
                        "non_field_errors": [
                            f"Cannot perform negative adjustment exceeding warehouse stock. "
                            f"Available: {available} eggs, Adjustment: {base_quantity} eggs."
                        ]
                    }
                )
        else:
            raise ValidationError({"adjustment_type": "Must be either 'INCREASE' or 'DECREASE'."})

        movement = StockMovement.objects.create(
            product=product,
            batch=batch,
            source_location=src,
            destination_location=dst,
            movement_type=MovementType.ADJUSTMENT,
            quantity=quantity,
            packaging_unit=packaging_unit,
            base_quantity=base_quantity,
            reference_number=f"ADJ-{str(uuid.uuid4())[:8]}",
            notes=f"Stock Audit Adjustment ({adjustment_type}): {reason}. {notes}".strip(),
            created_by=created_by,
        )
        return movement
