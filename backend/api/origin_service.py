"""
Independent Country of Origin, Origin Supplier, Brand/Product Reference,
Egg Size/Grade, Packaging Unit, Shipment Receiving, Editing & Audit Service.

Completely independent of the existing sales Product stock balances,
StockMovement ledger, Salesman van inventory, and sales invoicing/pricing.
"""

from django.db import transaction
from django.db.models import Count, F, Max, Min, Q, Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import (
    CountryOfOrigin,
    OriginBrandProduct,
    OriginEggGrade,
    OriginPackagingUnit,
    OriginStockAdjustment,
    OriginStockAdjustmentType,
    OriginStockReceipt,
    OriginSupplier,
    Product,
    User,
    Warehouse,
    _normalize_name,
)


def sync_catalog_products_to_origin_brands() -> int:
    """
    Non-destructively registers active sales catalogue Products into OriginBrandProduct
    as descriptive references for origin shipments, if not already linked or named.
    Never modifies existing OriginBrandProduct rows (preserving edits/deactivations)
    and never mutates sales Product records.
    """
    created_count = 0
    existing_catalog_ids = set(
        OriginBrandProduct.objects.filter(catalog_product__isnull=False).values_list(
            "catalog_product_id", flat=True
        )
    )
    existing_names_lower = {
        n.lower() for n in OriginBrandProduct.objects.values_list("name", flat=True)
    }
    existing_codes_lower = {
        c.lower()
        for c in OriginBrandProduct.objects.exclude(code="").values_list("code", flat=True)
    }

    for product in Product.objects.filter(is_active=True).order_by("name"):
        if product.id in existing_catalog_ids:
            continue
        clean_name = _normalize_name(product.name)
        if clean_name.lower() in existing_names_lower:
            continue
        clean_code = _normalize_name(product.product_code).upper()
        if clean_code and clean_code.lower() in existing_codes_lower:
            clean_code = ""

        OriginBrandProduct.objects.create(
            name=clean_name,
            code=clean_code,
            brand=_normalize_name(product.brand),
            catalog_product=product,
            description=product.description or "",
            is_active=True,
        )
        existing_names_lower.add(clean_name.lower())
        if clean_code:
            existing_codes_lower.add(clean_code.lower())
        created_count += 1

    return created_count


def resolve_brand_product(brand_product_id=None, product_id=None) -> OriginBrandProduct:
    """
    Resolves an OriginBrandProduct by ID, or by an existing sales Product ID
    (linking it into OriginBrandProduct on demand if needed).
    """
    if brand_product_id:
        try:
            return OriginBrandProduct.objects.get(id=brand_product_id)
        except OriginBrandProduct.DoesNotExist:
            raise ValidationError({"brand_product_id": "Selected egg brand / product not found."})

    if product_id:
        existing = OriginBrandProduct.objects.filter(catalog_product_id=product_id).first()
        if existing:
            return existing
        try:
            product = Product.objects.get(id=product_id)
        except Product.DoesNotExist:
            raise ValidationError({"product_id": "Selected egg brand / product not found."})
        sync_catalog_products_to_origin_brands()
        resolved = OriginBrandProduct.objects.filter(
            Q(catalog_product_id=product.id) | Q(name__iexact=_normalize_name(product.name))
        ).first()
        if resolved:
            return resolved

    raise ValidationError({"brand_product_id": "Egg brand / product is required."})


def receive_origin_stock(
    *,
    warehouse: Warehouse,
    country: CountryOfOrigin,
    supplier: OriginSupplier,
    brand_product: OriginBrandProduct,
    egg_grade: OriginEggGrade,
    quantity: int,
    packaging_unit: OriginPackagingUnit | None = None,
    unit_label: str = "EGGS",
    eggs_per_unit: int = 1,
    receipt_date=None,
    expiry_date=None,
    batch_reference: str = "",
    po_invoice_reference: str = "",
    notes: str = "",
    created_by: User | None = None,
    idempotency_key: str | None = None,
) -> OriginStockReceipt:
    """
    Atomically records an origin stock shipment receipt.
    Completely independent of the sales Product stock ledger and salesman van inventory.
    """
    clean_batch = _normalize_name(batch_reference)
    if not clean_batch:
        raise ValidationError({"batch_reference": "Batch number is required."})

    if quantity is None or int(quantity) <= 0:
        raise ValidationError({"quantity": "Quantity received must be greater than zero."})

    if not warehouse.is_active:
        raise ValidationError(
            {"warehouse_id": f"Warehouse '{warehouse.name}' is inactive and cannot receive shipments."}
        )

    if not country.is_active:
        raise ValidationError(
            {"country_id": f"Country '{country.name}' is inactive and cannot receive new stock."}
        )

    if not supplier.is_active:
        raise ValidationError(
            {"supplier_id": f"Supplier '{supplier.name}' is inactive and cannot receive new stock."}
        )

    if supplier.country_id != country.id:
        raise ValidationError(
            {
                "supplier_id": (
                    f"Supplier '{supplier.name}' belongs to '{supplier.country.name}', "
                    f"not '{country.name}'."
                )
            }
        )

    if not brand_product.is_active:
        raise ValidationError(
            {"brand_product_id": f"Egg brand / product '{brand_product.name}' is inactive."}
        )

    if not egg_grade.is_active:
        raise ValidationError(
            {"egg_grade_id": f"Egg size / grade '{egg_grade.name}' is inactive."}
        )

    if packaging_unit is not None:
        if not packaging_unit.is_active:
            raise ValidationError(
                {"packaging_unit_id": f"Packaging unit '{packaging_unit.name}' is inactive."}
            )
        resolved_unit_label = packaging_unit.name
        resolved_epu = int(packaging_unit.eggs_per_unit)
    else:
        if eggs_per_unit is None or int(eggs_per_unit) <= 0:
            raise ValidationError({"eggs_per_unit": "Eggs per unit must be greater than zero."})
        resolved_unit_label = _normalize_name(unit_label or "EGGS").upper()
        resolved_epu = int(eggs_per_unit)

    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None

    with transaction.atomic():
        if clean_key:
            existing = OriginStockReceipt.objects.filter(idempotency_key=clean_key).first()
            if existing:
                return existing

        qty_int = int(quantity)
        base_qty = qty_int * resolved_epu

        receipt = OriginStockReceipt.objects.create(
            warehouse=warehouse,
            country=country,
            supplier=supplier,
            brand_product=brand_product,
            egg_grade=egg_grade,
            packaging_unit=packaging_unit,
            quantity=qty_int,
            unit_label=resolved_unit_label,
            eggs_per_unit=resolved_epu,
            base_quantity=base_qty,
            adjusted_eggs=0,
            current_unit_quantity=qty_int,
            current_unit_label=resolved_unit_label,
            current_eggs_per_unit=resolved_epu,
            receipt_date=receipt_date or timezone.localdate(),
            expiry_date=expiry_date,
            batch_reference=clean_batch,
            po_invoice_reference=_normalize_name(po_invoice_reference),
            notes=(notes or "").strip(),
            idempotency_key=clean_key,
            created_by=created_by,
        )
        return receipt


def edit_origin_shipment(
    *,
    receipt: OriginStockReceipt,
    reason: str,
    edited_by: User,
    warehouse: Warehouse | None = None,
    country: CountryOfOrigin | None = None,
    supplier: OriginSupplier | None = None,
    brand_product: OriginBrandProduct | None = None,
    egg_grade: OriginEggGrade | None = None,
    packaging_unit: OriginPackagingUnit | None = None,
    quantity: int | None = None,
    receipt_date=None,
    expiry_date=...,  # Sentinel: pass None explicitly to clear expiry_date
    batch_reference: str | None = None,
    po_invoice_reference: str | None = None,
    notes: str | None = None,
) -> tuple[OriginStockReceipt, OriginStockAdjustment]:
    """
    Edits an OriginStockReceipt with full validation and mandatory audit trail.
    Never silently overwrites original received quantities (`quantity`, `base_quantity`);
    instead computes the signed delta into `adjusted_eggs` and logs an OriginStockAdjustment.
    Restricted to OWNER and MANAGER.
    """
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"reason": "A reason is required for editing a shipment."})

    with transaction.atomic():
        locked = OriginStockReceipt.objects.select_for_update().select_related(
            "warehouse", "country", "supplier", "brand_product", "egg_grade", "packaging_unit"
        ).get(id=receipt.id)

        if locked.is_reversed:
            raise ValidationError({"detail": "Reversed shipments cannot be edited."})

        changes_summary = {}

        # Resolve target dimensions
        target_warehouse = warehouse if warehouse is not None else locked.warehouse
        if warehouse is not None and (not locked.warehouse_id or warehouse.id != locked.warehouse_id):
            if not warehouse.is_active:
                raise ValidationError({"warehouse_id": f"Warehouse '{warehouse.name}' is inactive."})
            changes_summary["warehouse"] = {
                "old": locked.warehouse.name if locked.warehouse else None,
                "new": warehouse.name,
            }

        target_country = country if country is not None else locked.country
        if country is not None and country.id != locked.country_id:
            if not country.is_active:
                raise ValidationError({"country_id": f"Country '{country.name}' is inactive."})
            changes_summary["country"] = {"old": locked.country.name, "new": country.name}

        target_supplier = supplier if supplier is not None else locked.supplier
        if supplier is not None and supplier.id != locked.supplier_id:
            if not supplier.is_active:
                raise ValidationError({"supplier_id": f"Supplier '{supplier.name}' is inactive."})
            changes_summary["supplier"] = {"old": locked.supplier.name, "new": supplier.name}

        if target_supplier.country_id != target_country.id:
            raise ValidationError(
                {
                    "supplier_id": (
                        f"Supplier '{target_supplier.name}' belongs to '{target_supplier.country.name}', "
                        f"not '{target_country.name}'."
                    )
                }
            )

        target_brand = brand_product if brand_product is not None else locked.brand_product
        if brand_product is not None and (
            not locked.brand_product_id or brand_product.id != locked.brand_product_id
        ):
            if not brand_product.is_active:
                raise ValidationError(
                    {"brand_product_id": f"Egg brand / product '{brand_product.name}' is inactive."}
                )
            changes_summary["brand_product"] = {
                "old": locked.brand_product.name if locked.brand_product else None,
                "new": brand_product.name,
            }

        target_grade = egg_grade if egg_grade is not None else locked.egg_grade
        if egg_grade is not None and egg_grade.id != locked.egg_grade_id:
            if not egg_grade.is_active:
                raise ValidationError({"egg_grade_id": f"Egg size / grade '{egg_grade.name}' is inactive."})
            changes_summary["egg_grade"] = {"old": locked.egg_grade.name, "new": egg_grade.name}

        target_pkg = packaging_unit if packaging_unit is not None else locked.packaging_unit
        if packaging_unit is not None and (
            not locked.packaging_unit_id or packaging_unit.id != locked.packaging_unit_id
        ):
            if not packaging_unit.is_active:
                raise ValidationError(
                    {"packaging_unit_id": f"Packaging unit '{packaging_unit.name}' is inactive."}
                )
            changes_summary["packaging_unit"] = {
                "old": locked.current_unit_label or locked.unit_label,
                "new": packaging_unit.name,
            }

        # Metadata fields
        target_batch = locked.batch_reference
        if batch_reference is not None:
            clean_batch = _normalize_name(batch_reference)
            if not clean_batch:
                raise ValidationError({"batch_reference": "Batch number cannot be blank."})
            if clean_batch != locked.batch_reference:
                changes_summary["batch_reference"] = {
                    "old": locked.batch_reference,
                    "new": clean_batch,
                }
                target_batch = clean_batch

        target_receipt_date = locked.receipt_date
        if receipt_date is not None and receipt_date != locked.receipt_date:
            changes_summary["receipt_date"] = {
                "old": str(locked.receipt_date),
                "new": str(receipt_date),
            }
            target_receipt_date = receipt_date

        target_expiry_date = locked.expiry_date
        if expiry_date is not ... and expiry_date != locked.expiry_date:
            changes_summary["expiry_date"] = {
                "old": str(locked.expiry_date) if locked.expiry_date else None,
                "new": str(expiry_date) if expiry_date else None,
            }
            target_expiry_date = expiry_date

        target_po_ref = locked.po_invoice_reference
        if po_invoice_reference is not None:
            clean_po = _normalize_name(po_invoice_reference)
            if clean_po != locked.po_invoice_reference:
                changes_summary["po_invoice_reference"] = {
                    "old": locked.po_invoice_reference,
                    "new": clean_po,
                }
                target_po_ref = clean_po

        target_notes = locked.notes
        if notes is not None:
            clean_notes = notes.strip()
            if clean_notes != locked.notes:
                changes_summary["notes"] = {"old": locked.notes, "new": clean_notes}
                target_notes = clean_notes

        # Quantity calculation (preserving original base_quantity / quantity!)
        previous_eggs = locked.current_eggs
        prev_unit_qty = locked.current_unit_quantity or locked.quantity
        prev_unit_label = locked.current_unit_label or locked.unit_label
        previous_display = f"{prev_unit_qty} {prev_unit_label} ({previous_eggs:,} eggs)"

        if quantity is not None:
            new_unit_qty = int(quantity)
            if new_unit_qty <= 0:
                raise ValidationError(
                    {"quantity": "Quantity must be greater than zero. Use Reversal to zero out a shipment."}
                )
        else:
            new_unit_qty = prev_unit_qty

        if packaging_unit is not None:
            new_unit_label = packaging_unit.name
            new_epu = int(packaging_unit.eggs_per_unit)
        else:
            new_unit_label = prev_unit_label
            new_epu = int(locked.current_eggs_per_unit or locked.eggs_per_unit or 1)

        new_eggs = new_unit_qty * new_epu
        if new_eggs < 0:
            raise ValidationError({"quantity": "Resulting stock balance cannot be negative."})

        delta_eggs = new_eggs - previous_eggs
        new_display = f"{new_unit_qty} {new_unit_label} ({new_eggs:,} eggs)"

        if delta_eggs == 0 and not changes_summary:
            raise ValidationError({"detail": "No changes were made to the shipment."})

        # Update receipt WITHOUT overwriting original `quantity`, `unit_label`, `eggs_per_unit`, `base_quantity`
        locked.warehouse = target_warehouse
        locked.country = target_country
        locked.supplier = target_supplier
        locked.brand_product = target_brand
        locked.egg_grade = target_grade
        locked.packaging_unit = target_pkg
        locked.batch_reference = target_batch
        locked.receipt_date = target_receipt_date
        locked.expiry_date = target_expiry_date
        locked.po_invoice_reference = target_po_ref
        locked.notes = target_notes
        locked.adjusted_eggs = new_eggs - int(locked.base_quantity)
        locked.current_unit_quantity = new_unit_qty
        locked.current_unit_label = new_unit_label
        locked.current_eggs_per_unit = new_epu
        locked.save()

        adj_type = (
            OriginStockAdjustmentType.CORRECTION
            if delta_eggs != 0
            else OriginStockAdjustmentType.METADATA_EDIT
        )
        adjustment = OriginStockAdjustment.objects.create(
            receipt=locked,
            adjustment_type=adj_type,
            previous_quantity=previous_eggs,
            new_quantity=new_eggs,
            delta_quantity=delta_eggs,
            previous_display=previous_display,
            new_display=new_display,
            reason=clean_reason,
            changes_summary=changes_summary,
            adjusted_by=edited_by,
        )
        return locked, adjustment


def reverse_origin_shipment(
    *,
    receipt: OriginStockReceipt,
    reason: str,
    reversed_by: User,
) -> tuple[OriginStockReceipt, OriginStockAdjustment]:
    """
    Reverses an OriginStockReceipt via an auditable REVERSAL adjustment without
    deleting the historical shipment record. Restricted to OWNER and MANAGER.
    """
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"reason": "A reason is required to reverse a shipment."})

    with transaction.atomic():
        locked = OriginStockReceipt.objects.select_for_update().get(id=receipt.id)
        if locked.is_reversed:
            raise ValidationError({"detail": "This shipment has already been reversed."})

        previous_eggs = locked.current_eggs
        prev_unit_qty = locked.current_unit_quantity or locked.quantity
        prev_unit_label = locked.current_unit_label or locked.unit_label
        previous_display = f"{prev_unit_qty} {prev_unit_label} ({previous_eggs:,} eggs)"

        adjustment = OriginStockAdjustment.objects.create(
            receipt=locked,
            adjustment_type=OriginStockAdjustmentType.REVERSAL,
            previous_quantity=previous_eggs,
            new_quantity=0,
            delta_quantity=-previous_eggs,
            previous_display=previous_display,
            new_display="0 (Reversed)",
            reason=clean_reason,
            changes_summary={"is_reversed": {"old": False, "new": True}},
            adjusted_by=reversed_by,
        )

        locked.adjusted_eggs = -int(locked.base_quantity)
        locked.current_unit_quantity = 0
        locked.is_reversed = True
        locked.reversed_by = reversed_by
        locked.reversed_at = timezone.now()
        locked.save()

        return locked, adjustment


def get_origin_stock_balances(
    *,
    warehouse_id=None,
    country_id=None,
    supplier_id=None,
    brand_product_id=None,
    egg_grade_id=None,
    batch_reference=None,
    expiry_date=None,
    expiry_from=None,
    expiry_to=None,
    include_inactive: bool = True,
) -> dict:
    """
    Dynamically computes origin stock balances grouped by
    (warehouse, country, supplier, brand_product, egg_grade), showing:
      - received_eggs (sum of original base_quantity)
      - adjusted_eggs (sum of auditable adjustments/reversals)
      - current_eggs (received_eggs + adjusted_eggs, never negative)
    Historical balances for deactivated configuration items remain intact.
    """
    qs = OriginStockReceipt.objects.select_related(
        "warehouse", "country", "supplier", "brand_product", "egg_grade"
    ).all()

    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    if country_id:
        qs = qs.filter(country_id=country_id)
    if supplier_id:
        qs = qs.filter(supplier_id=supplier_id)
    if brand_product_id:
        qs = qs.filter(brand_product_id=brand_product_id)
    if egg_grade_id:
        qs = qs.filter(egg_grade_id=egg_grade_id)
    if batch_reference and str(batch_reference).strip():
        qs = qs.filter(batch_reference__icontains=str(batch_reference).strip())
    if expiry_date:
        qs = qs.filter(expiry_date=expiry_date)
    if expiry_from:
        qs = qs.filter(expiry_date__gte=expiry_from)
    if expiry_to:
        qs = qs.filter(expiry_date__lte=expiry_to)

    if not include_inactive:
        qs = qs.filter(
            country__is_active=True,
            supplier__is_active=True,
            egg_grade__is_active=True,
        ).filter(Q(brand_product__isnull=True) | Q(brand_product__is_active=True))

    grouped_rows = (
        qs.values(
            "warehouse_id",
            "warehouse__name",
            "warehouse__is_active",
            "country_id",
            "country__name",
            "country__code",
            "country__is_active",
            "supplier_id",
            "supplier__name",
            "supplier__supplier_code",
            "supplier__is_active",
            "brand_product_id",
            "brand_product__name",
            "brand_product__code",
            "brand_product__brand",
            "brand_product__is_active",
            "egg_grade_id",
            "egg_grade__name",
            "egg_grade__code",
            "egg_grade__is_active",
        )
        .annotate(
            received_eggs=Sum("base_quantity"),
            adjusted_eggs=Sum("adjusted_eggs"),
            receipt_count=Count("id"),
            last_receipt_date=Max("receipt_date"),
            first_receipt_date=Min("receipt_date"),
            nearest_expiry_date=Min("expiry_date"),
        )
        .order_by(
            "warehouse__name",
            "country__name",
            "supplier__name",
            "brand_product__name",
            "egg_grade__sort_order",
            "egg_grade__name",
        )
    )

    # Collect per-group batch summaries cleanly
    batch_rows = (
        qs.values(
            "warehouse_id",
            "country_id",
            "supplier_id",
            "brand_product_id",
            "egg_grade_id",
            "batch_reference",
            "expiry_date",
        )
        .annotate(
            received_eggs=Sum("base_quantity"),
            adjusted_eggs=Sum("adjusted_eggs"),
        )
        .order_by("expiry_date", "batch_reference")
    )
    batches_by_key = {}
    for br in batch_rows:
        key = (
            str(br["warehouse_id"] or ""),
            str(br["country_id"]),
            str(br["supplier_id"]),
            str(br["brand_product_id"] or ""),
            str(br["egg_grade_id"]),
        )
        b_received = int(br["received_eggs"] or 0)
        b_adjusted = int(br["adjusted_eggs"] or 0)
        batches_by_key.setdefault(key, []).append(
            {
                "batch_reference": br["batch_reference"],
                "expiry_date": br["expiry_date"],
                "received_eggs": b_received,
                "adjusted_eggs": b_adjusted,
                "current_eggs": max(0, b_received + b_adjusted),
            }
        )

    balances = []
    warehouse_map = {}
    country_map = {}
    supplier_map = {}
    brand_map = {}
    grade_map = {}

    grand_received_eggs = 0
    grand_adjusted_eggs = 0
    grand_current_eggs = 0
    grand_total_receipts = 0

    for row in grouped_rows:
        received_eggs = int(row["received_eggs"] or 0)
        adjusted_eggs = int(row["adjusted_eggs"] or 0)
        current_eggs = max(0, received_eggs + adjusted_eggs)
        receipt_count = int(row["receipt_count"] or 0)

        grand_received_eggs += received_eggs
        grand_adjusted_eggs += adjusted_eggs
        grand_current_eggs += current_eggs
        grand_total_receipts += receipt_count

        w_id = str(row["warehouse_id"] or "")
        c_id = str(row["country_id"])
        s_id = str(row["supplier_id"])
        b_id = str(row["brand_product_id"] or "")
        g_id = str(row["egg_grade_id"])
        group_key = (w_id, c_id, s_id, b_id, g_id)

        balances.append(
            {
                "warehouse_id": w_id or None,
                "warehouse_name": row["warehouse__name"] or "Unassigned",
                "warehouse_is_active": row["warehouse__is_active"] if w_id else True,
                "country_id": c_id,
                "country_name": row["country__name"],
                "country_code": row["country__code"],
                "country_is_active": row["country__is_active"],
                "supplier_id": s_id,
                "supplier_name": row["supplier__name"],
                "supplier_code": row["supplier__supplier_code"],
                "supplier_is_active": row["supplier__is_active"],
                "brand_product_id": b_id or None,
                "brand_product_name": row["brand_product__name"] or "Unassigned",
                "brand_product_code": row["brand_product__code"] or "",
                "brand_product_brand": row["brand_product__brand"] or "",
                "brand_product_is_active": row["brand_product__is_active"] if b_id else True,
                "egg_grade_id": g_id,
                "egg_grade_name": row["egg_grade__name"],
                "egg_grade_code": row["egg_grade__code"],
                "egg_grade_is_active": row["egg_grade__is_active"],
                "received_eggs": received_eggs,
                "adjusted_eggs": adjusted_eggs,
                "current_eggs": current_eggs,
                "total_eggs": current_eggs,
                "total_trays": current_eggs // 30,
                "remainder_eggs": current_eggs % 30,
                "receipt_count": receipt_count,
                "first_receipt_date": row["first_receipt_date"],
                "last_receipt_date": row["last_receipt_date"],
                "nearest_expiry_date": row["nearest_expiry_date"],
                "batches": batches_by_key.get(group_key, []),
            }
        )

        # Warehouse rollup
        if w_id:
            if w_id not in warehouse_map:
                warehouse_map[w_id] = {
                    "warehouse_id": w_id,
                    "warehouse_name": row["warehouse__name"],
                    "warehouse_is_active": row["warehouse__is_active"],
                    "received_eggs": 0,
                    "adjusted_eggs": 0,
                    "current_eggs": 0,
                    "receipt_count": 0,
                }
            warehouse_map[w_id]["received_eggs"] += received_eggs
            warehouse_map[w_id]["adjusted_eggs"] += adjusted_eggs
            warehouse_map[w_id]["current_eggs"] += current_eggs
            warehouse_map[w_id]["receipt_count"] += receipt_count

        # Country rollup
        if c_id not in country_map:
            country_map[c_id] = {
                "country_id": c_id,
                "country_name": row["country__name"],
                "country_code": row["country__code"],
                "country_is_active": row["country__is_active"],
                "received_eggs": 0,
                "adjusted_eggs": 0,
                "current_eggs": 0,
                "receipt_count": 0,
                "suppliers": set(),
                "grades": set(),
            }
        country_map[c_id]["received_eggs"] += received_eggs
        country_map[c_id]["adjusted_eggs"] += adjusted_eggs
        country_map[c_id]["current_eggs"] += current_eggs
        country_map[c_id]["receipt_count"] += receipt_count
        country_map[c_id]["suppliers"].add(s_id)
        country_map[c_id]["grades"].add(g_id)

        # Supplier rollup
        if s_id not in supplier_map:
            supplier_map[s_id] = {
                "supplier_id": s_id,
                "supplier_name": row["supplier__name"],
                "supplier_code": row["supplier__supplier_code"],
                "supplier_is_active": row["supplier__is_active"],
                "country_id": c_id,
                "country_name": row["country__name"],
                "country_is_active": row["country__is_active"],
                "received_eggs": 0,
                "adjusted_eggs": 0,
                "current_eggs": 0,
                "receipt_count": 0,
                "grades": set(),
            }
        supplier_map[s_id]["received_eggs"] += received_eggs
        supplier_map[s_id]["adjusted_eggs"] += adjusted_eggs
        supplier_map[s_id]["current_eggs"] += current_eggs
        supplier_map[s_id]["receipt_count"] += receipt_count
        supplier_map[s_id]["grades"].add(g_id)

        # Brand rollup
        if b_id:
            if b_id not in brand_map:
                brand_map[b_id] = {
                    "brand_product_id": b_id,
                    "brand_product_name": row["brand_product__name"],
                    "brand_product_code": row["brand_product__code"],
                    "brand_product_is_active": row["brand_product__is_active"],
                    "received_eggs": 0,
                    "adjusted_eggs": 0,
                    "current_eggs": 0,
                    "receipt_count": 0,
                }
            brand_map[b_id]["received_eggs"] += received_eggs
            brand_map[b_id]["adjusted_eggs"] += adjusted_eggs
            brand_map[b_id]["current_eggs"] += current_eggs
            brand_map[b_id]["receipt_count"] += receipt_count

        # Grade rollup
        if g_id not in grade_map:
            grade_map[g_id] = {
                "egg_grade_id": g_id,
                "egg_grade_name": row["egg_grade__name"],
                "egg_grade_code": row["egg_grade__code"],
                "egg_grade_is_active": row["egg_grade__is_active"],
                "received_eggs": 0,
                "adjusted_eggs": 0,
                "current_eggs": 0,
                "receipt_count": 0,
            }
        grade_map[g_id]["received_eggs"] += received_eggs
        grade_map[g_id]["adjusted_eggs"] += adjusted_eggs
        grade_map[g_id]["current_eggs"] += current_eggs
        grade_map[g_id]["receipt_count"] += receipt_count

    by_warehouse = [
        {**v, "total_eggs": v["current_eggs"], "total_trays": v["current_eggs"] // 30}
        for v in sorted(warehouse_map.values(), key=lambda x: x["warehouse_name"].lower())
    ]
    by_country = [
        {
            "country_id": v["country_id"],
            "country_name": v["country_name"],
            "country_code": v["country_code"],
            "country_is_active": v["country_is_active"],
            "received_eggs": v["received_eggs"],
            "adjusted_eggs": v["adjusted_eggs"],
            "current_eggs": v["current_eggs"],
            "total_eggs": v["current_eggs"],
            "total_trays": v["current_eggs"] // 30,
            "receipt_count": v["receipt_count"],
            "supplier_count": len(v["suppliers"]),
            "grade_count": len(v["grades"]),
        }
        for v in sorted(country_map.values(), key=lambda x: x["country_name"].lower())
    ]
    by_supplier = [
        {
            "supplier_id": v["supplier_id"],
            "supplier_name": v["supplier_name"],
            "supplier_code": v["supplier_code"],
            "supplier_is_active": v["supplier_is_active"],
            "country_id": v["country_id"],
            "country_name": v["country_name"],
            "country_is_active": v["country_is_active"],
            "received_eggs": v["received_eggs"],
            "adjusted_eggs": v["adjusted_eggs"],
            "current_eggs": v["current_eggs"],
            "total_eggs": v["current_eggs"],
            "total_trays": v["current_eggs"] // 30,
            "receipt_count": v["receipt_count"],
            "grade_count": len(v["grades"]),
        }
        for v in sorted(supplier_map.values(), key=lambda x: (x["country_name"].lower(), x["supplier_name"].lower()))
    ]
    by_brand_product = [
        {**v, "total_eggs": v["current_eggs"], "total_trays": v["current_eggs"] // 30}
        for v in sorted(brand_map.values(), key=lambda x: x["brand_product_name"].lower())
    ]
    by_egg_grade = [
        {**v, "total_eggs": v["current_eggs"], "total_trays": v["current_eggs"] // 30}
        for v in sorted(grade_map.values(), key=lambda x: x["egg_grade_name"].lower())
    ]

    return {
        "summary": {
            "total_received_eggs": grand_received_eggs,
            "total_adjusted_eggs": grand_adjusted_eggs,
            "total_current_eggs": grand_current_eggs,
            "total_eggs": grand_current_eggs,
            "total_trays": grand_current_eggs // 30,
            "total_receipts": grand_total_receipts,
            "warehouses_with_stock": len(warehouse_map),
            "countries_with_stock": len(country_map),
            "suppliers_with_stock": len(supplier_map),
            "brands_with_stock": len(brand_map),
            "grades_with_stock": len(grade_map),
        },
        "balances": balances,
        "by_warehouse": by_warehouse,
        "by_country": by_country,
        "by_supplier": by_supplier,
        "by_brand_product": by_brand_product,
        "by_egg_grade": by_egg_grade,
    }
