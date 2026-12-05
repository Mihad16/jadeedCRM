"""
Connected Inventory Reporting & Complete Batch Movement History Service.

Provides:
  1. Supplier-wise raw egg purchases
  2. Country-wise raw stock
  3. Raw eggs consumed in production
  4. Finished products available
  5. Warehouse stock (batch-wise with supplier & country)
  6. Van-wise stock (batch-wise with supplier & country)
  7. Sales and remaining quantities
  8. Complete batch movement history (end-to-end traceability chain)
  9. CSV exports for all inventory reports
"""

import csv
import io
from django.db.models import Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from .inventory_service import get_location_balance, get_location_batch_breakdown
from .models import (
    InvoiceItem,
    InvoiceStatus,
    MovementType,
    OriginStockAdjustment,
    OriginStockReceipt,
    Product,
    ProductionBatch,
    ProductionConsumption,
    ProductionStatus,
    StockLocation,
    StockLocationType,
    StockMovement,
    User,
    UserRole,
    Warehouse,
)
from .origin_service import get_origin_stock_balances


def _pack_qty(eggs: int, eggs_per_pack: int | None) -> dict:
    epu = int(eggs_per_pack or 1)
    if epu <= 0:
        epu = 1
    return {
        "packs": eggs // epu,
        "remainder_eggs": eggs % epu,
        "eggs_per_pack": epu,
    }


def get_connected_inventory_reports(
    *,
    warehouse_id=None,
    country_id=None,
    supplier_id=None,
    product_id=None,
    salesman_id=None,
    batch_query=None,
    date_from=None,
    date_to=None,
) -> dict:
    """
    Computes all 8 connected inventory reports from immutable ledgers without
    merging batches of different suppliers or countries of origin.
    """
    # ------------------------------------------------------------------
    # 1 & 2. Supplier-wise Purchases & Country-wise Raw Stock
    # ------------------------------------------------------------------
    origin_data = get_origin_stock_balances(
        warehouse_id=warehouse_id,
        country_id=country_id,
        supplier_id=supplier_id,
        batch_reference=batch_query,
    )

    raw_batches = origin_data.get("raw_batches", [])
    if date_from:
        raw_batches = [r for r in raw_batches if str(r["receipt_date"]) >= str(date_from)]
    if date_to:
        raw_batches = [r for r in raw_batches if str(r["receipt_date"]) <= str(date_to)]

    supplier_purchases = origin_data.get("by_supplier", [])
    country_raw_stock = origin_data.get("by_country", [])

    # If date range was provided, recompute supplier & country rollups from filtered raw_batches
    if date_from or date_to:
        sup_map = {}
        ctry_map = {}
        for rb in raw_batches:
            sid = rb["supplier_id"]
            cid = rb["country_id"]
            if sid not in sup_map:
                sup_map[sid] = {
                    "supplier_id": sid,
                    "supplier_name": rb["supplier_name"],
                    "supplier_code": rb["supplier_code"],
                    "country_id": cid,
                    "country_name": rb["country_name"],
                    "received_eggs": 0,
                    "adjusted_eggs": 0,
                    "consumed_eggs": 0,
                    "remaining_eggs": 0,
                    "receipt_count": 0,
                }
            sup_map[sid]["received_eggs"] += rb["received_eggs"]
            sup_map[sid]["adjusted_eggs"] += rb["adjusted_eggs"]
            sup_map[sid]["consumed_eggs"] += rb["consumed_eggs"]
            sup_map[sid]["remaining_eggs"] += rb["remaining_eggs"]
            sup_map[sid]["receipt_count"] += 1

            if cid not in ctry_map:
                ctry_map[cid] = {
                    "country_id": cid,
                    "country_name": rb["country_name"],
                    "country_code": rb["country_code"],
                    "received_eggs": 0,
                    "adjusted_eggs": 0,
                    "consumed_eggs": 0,
                    "remaining_eggs": 0,
                    "receipt_count": 0,
                    "suppliers": set(),
                }
            ctry_map[cid]["received_eggs"] += rb["received_eggs"]
            ctry_map[cid]["adjusted_eggs"] += rb["adjusted_eggs"]
            ctry_map[cid]["consumed_eggs"] += rb["consumed_eggs"]
            ctry_map[cid]["remaining_eggs"] += rb["remaining_eggs"]
            ctry_map[cid]["receipt_count"] += 1
            ctry_map[cid]["suppliers"].add(sid)

        supplier_purchases = sorted(
            sup_map.values(),
            key=lambda x: (x["country_name"].lower(), x["supplier_name"].lower()),
        )
        country_raw_stock = [
            {
                **{k: v for k, v in c.items() if k != "suppliers"},
                "supplier_count": len(c["suppliers"]),
            }
            for c in sorted(ctry_map.values(), key=lambda x: x["country_name"].lower())
        ]

    # ------------------------------------------------------------------
    # 3. Raw Eggs Consumed in Production
    # ------------------------------------------------------------------
    prod_qs = ProductionBatch.objects.select_related(
        "warehouse", "product", "packaging_unit", "created_by"
    ).prefetch_related("consumptions__origin_supplier", "consumptions__country_of_origin", "consumptions__source_receipt")
    if warehouse_id:
        prod_qs = prod_qs.filter(warehouse_id=warehouse_id)
    if product_id:
        prod_qs = prod_qs.filter(product_id=product_id)
    if date_from:
        prod_qs = prod_qs.filter(production_date__gte=date_from)
    if date_to:
        prod_qs = prod_qs.filter(production_date__lte=date_to)
    if country_id:
        prod_qs = prod_qs.filter(consumptions__country_of_origin_id=country_id).distinct()
    if supplier_id:
        prod_qs = prod_qs.filter(consumptions__origin_supplier_id=supplier_id).distinct()
    if batch_query and str(batch_query).strip():
        bq = str(batch_query).strip()
        prod_qs = prod_qs.filter(
            Q(production_number__icontains=bq) | Q(consumptions__raw_batch_reference__icontains=bq)
        ).distinct()

    production_consumption = []
    for pb in prod_qs.order_by("-production_date", "-created_at"):
        sources = []
        for c in pb.consumptions.all():
            sources.append({
                "source_receipt_id": str(c.source_receipt_id),
                "source_receipt_number": c.source_receipt.receipt_number,
                "raw_batch_reference": c.raw_batch_reference,
                "supplier_id": str(c.origin_supplier_id),
                "supplier_name": c.origin_supplier.name,
                "country_id": str(c.country_of_origin_id),
                "country_name": c.country_of_origin.name,
                "eggs_consumed": c.eggs_consumed,
                "is_reversed": c.is_reversed,
            })
        production_consumption.append({
            "production_id": str(pb.id),
            "production_number": pb.production_number,
            "production_date": pb.production_date,
            "warehouse_id": str(pb.warehouse_id),
            "warehouse_name": pb.warehouse.name,
            "product_id": str(pb.product_id),
            "product_name": pb.product.name,
            "product_code": pb.product.product_code,
            "quantity_produced": pb.quantity_produced,
            "eggs_per_pack": pb.eggs_per_pack,
            "total_eggs_required": pb.total_eggs_required,
            "status": pb.status,
            "status_display": pb.get_status_display(),
            "created_by_name": pb.created_by.get_full_name() or pb.created_by.email,
            "sources": sources,
        })

    # ------------------------------------------------------------------
    # 4, 5, 6. Warehouse Stock, Van-wise Stock & Finished Products Available
    # ------------------------------------------------------------------
    warehouses = Warehouse.objects.filter(is_active=True)
    if warehouse_id:
        warehouses = warehouses.filter(id=warehouse_id)
    products = Product.objects.filter(is_active=True).select_related("default_packaging_unit")
    if product_id:
        products = products.filter(id=product_id)

    salesmen = User.objects.filter(role=UserRole.SALESMAN, is_active=True)
    if salesman_id:
        salesmen = salesmen.filter(id=salesman_id)

    damaged_loc = StockLocation.get_damaged_location()

    warehouse_stock_rows = []
    van_stock_rows = []
    wh_eggs_by_prod = {}
    van_eggs_by_prod = {}
    damaged_eggs_by_prod = {}

    bq_lower = str(batch_query).strip().lower() if batch_query and str(batch_query).strip() else ""

    for wh in warehouses:
        wh_loc = StockLocation.get_warehouse_location(wh)
        for prod in products:
            bd = get_location_batch_breakdown(wh_loc, prod)
            wh_eggs_by_prod[prod.id] = wh_eggs_by_prod.get(prod.id, 0) + bd["total_eggs"]

            for b in bd["batches"]:
                if country_id and b["country_of_origin_id"] != str(country_id):
                    continue
                if supplier_id and b["origin_supplier_id"] != str(supplier_id):
                    continue
                if bq_lower and bq_lower not in (b["batch_number"] or "").lower() and bq_lower not in (b["production_number"] or "").lower() and bq_lower not in (b["raw_batch_reference"] or "").lower():
                    continue
                epu = b["eggs_per_pack"] or prod.resolved_eggs_per_pack
                pack_info = _pack_qty(b["balance_eggs"], epu)
                warehouse_stock_rows.append({
                    "warehouse_id": str(wh.id),
                    "warehouse_name": wh.name,
                    "product_id": str(prod.id),
                    "product_name": prod.name,
                    "product_code": prod.product_code,
                    "country_of_origin_id": b["country_of_origin_id"],
                    "country_of_origin_name": b["country_of_origin_name"] or "Legacy / Unassigned",
                    "origin_supplier_id": b["origin_supplier_id"],
                    "origin_supplier_name": b["origin_supplier_name"] or "Legacy / Unassigned",
                    "batch_id": b["batch_id"],
                    "batch_number": b["batch_number"],
                    "production_number": b["production_number"] or b["batch_number"],
                    "raw_batch_reference": b["raw_batch_reference"],
                    "quantity_available": pack_info["packs"],
                    "remainder_eggs": pack_info["remainder_eggs"],
                    "eggs_per_pack": pack_info["eggs_per_pack"],
                    "egg_equivalent": b["balance_eggs"],
                    "trays": b["trays"],
                    "cartons": b["cartons"],
                    "is_legacy": b["is_legacy"],
                })

            if bd["legacy_unbatched_eggs"] > 0 and not country_id and not supplier_id and not bq_lower:
                pack_info = _pack_qty(bd["legacy_unbatched_eggs"], prod.resolved_eggs_per_pack)
                warehouse_stock_rows.append({
                    "warehouse_id": str(wh.id),
                    "warehouse_name": wh.name,
                    "product_id": str(prod.id),
                    "product_name": prod.name,
                    "product_code": prod.product_code,
                    "country_of_origin_id": None,
                    "country_of_origin_name": "Legacy / Unbatched",
                    "origin_supplier_id": None,
                    "origin_supplier_name": "Legacy / Unbatched",
                    "batch_id": None,
                    "batch_number": "LEGACY-UNBATCHED",
                    "production_number": "LEGACY-UNBATCHED",
                    "raw_batch_reference": "",
                    "quantity_available": pack_info["packs"],
                    "remainder_eggs": pack_info["remainder_eggs"],
                    "eggs_per_pack": pack_info["eggs_per_pack"],
                    "egg_equivalent": bd["legacy_unbatched_eggs"],
                    "trays": bd["legacy_unbatched_eggs"] // 30,
                    "cartons": bd["legacy_unbatched_eggs"] // 360,
                    "is_legacy": True,
                })

    for sm in salesmen:
        sm_loc = StockLocation.get_salesman_location(sm)
        sm_name = sm.get_full_name() or sm.email
        for prod in products:
            bd = get_location_batch_breakdown(sm_loc, prod)
            van_eggs_by_prod[prod.id] = van_eggs_by_prod.get(prod.id, 0) + bd["total_eggs"]

            for b in bd["batches"]:
                if country_id and b["country_of_origin_id"] != str(country_id):
                    continue
                if supplier_id and b["origin_supplier_id"] != str(supplier_id):
                    continue
                if bq_lower and bq_lower not in (b["batch_number"] or "").lower() and bq_lower not in (b["production_number"] or "").lower() and bq_lower not in (b["raw_batch_reference"] or "").lower():
                    continue
                epu = b["eggs_per_pack"] or prod.resolved_eggs_per_pack
                pack_info = _pack_qty(b["balance_eggs"], epu)
                van_stock_rows.append({
                    "salesman_id": sm.id,
                    "salesman_name": sm_name,
                    "product_id": str(prod.id),
                    "product_name": prod.name,
                    "product_code": prod.product_code,
                    "country_of_origin_id": b["country_of_origin_id"],
                    "country_of_origin_name": b["country_of_origin_name"] or "Legacy / Unassigned",
                    "origin_supplier_id": b["origin_supplier_id"],
                    "origin_supplier_name": b["origin_supplier_name"] or "Legacy / Unassigned",
                    "batch_id": b["batch_id"],
                    "batch_number": b["batch_number"],
                    "production_number": b["production_number"] or b["batch_number"],
                    "raw_batch_reference": b["raw_batch_reference"],
                    "quantity_available": pack_info["packs"],
                    "remainder_eggs": pack_info["remainder_eggs"],
                    "eggs_per_pack": pack_info["eggs_per_pack"],
                    "egg_equivalent": b["balance_eggs"],
                    "trays": b["trays"],
                    "cartons": b["cartons"],
                    "is_legacy": b["is_legacy"],
                })

            if bd["legacy_unbatched_eggs"] > 0 and not country_id and not supplier_id and not bq_lower:
                pack_info = _pack_qty(bd["legacy_unbatched_eggs"], prod.resolved_eggs_per_pack)
                van_stock_rows.append({
                    "salesman_id": sm.id,
                    "salesman_name": sm_name,
                    "product_id": str(prod.id),
                    "product_name": prod.name,
                    "product_code": prod.product_code,
                    "country_of_origin_id": None,
                    "country_of_origin_name": "Legacy / Unbatched",
                    "origin_supplier_id": None,
                    "origin_supplier_name": "Legacy / Unbatched",
                    "batch_id": None,
                    "batch_number": "LEGACY-UNBATCHED",
                    "production_number": "LEGACY-UNBATCHED",
                    "raw_batch_reference": "",
                    "quantity_available": pack_info["packs"],
                    "remainder_eggs": pack_info["remainder_eggs"],
                    "eggs_per_pack": pack_info["eggs_per_pack"],
                    "egg_equivalent": bd["legacy_unbatched_eggs"],
                    "trays": bd["legacy_unbatched_eggs"] // 30,
                    "cartons": bd["legacy_unbatched_eggs"] // 360,
                    "is_legacy": True,
                })

    finished_products_available = []
    for prod in products:
        wh_e = wh_eggs_by_prod.get(prod.id, 0)
        van_e = van_eggs_by_prod.get(prod.id, 0)
        dmg_e = get_location_balance(damaged_loc, product=prod)
        damaged_eggs_by_prod[prod.id] = dmg_e
        sell_e = wh_e + van_e
        epu = prod.resolved_eggs_per_pack
        finished_products_available.append({
            "product_id": str(prod.id),
            "product_name": prod.name,
            "product_code": prod.product_code,
            "eggs_per_pack": epu,
            "warehouse_eggs": wh_e,
            "warehouse_packs": wh_e // epu if epu > 0 else wh_e,
            "van_eggs": van_e,
            "van_packs": van_e // epu if epu > 0 else van_e,
            "damaged_eggs": dmg_e,
            "total_sellable_eggs": sell_e,
            "total_sellable_packs": sell_e // epu if epu > 0 else sell_e,
            "total_trays": sell_e // 30,
            "total_cartons": sell_e // 360,
        })

    # ------------------------------------------------------------------
    # 7. Sales and Remaining Quantities (Product + Origin + Supplier + Batch)
    # ------------------------------------------------------------------
    inv_items_qs = (
        InvoiceItem.objects.select_related(
            "invoice", "product", "country_of_origin", "source_supplier", "stock_batch"
        )
        .exclude(invoice__status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])
    )
    if product_id:
        inv_items_qs = inv_items_qs.filter(product_id=product_id)
    if country_id:
        inv_items_qs = inv_items_qs.filter(country_of_origin_id=country_id)
    if supplier_id:
        inv_items_qs = inv_items_qs.filter(source_supplier_id=supplier_id)
    if salesman_id:
        inv_items_qs = inv_items_qs.filter(
            Q(invoice__sales_order__salesman_id=salesman_id)
            | Q(invoice__stock_salesman_id=salesman_id)
        )
    if date_from:
        inv_items_qs = inv_items_qs.filter(invoice__invoice_date__gte=date_from)
    if date_to:
        inv_items_qs = inv_items_qs.filter(invoice__invoice_date__lte=date_to)
    if bq_lower:
        inv_items_qs = inv_items_qs.filter(
            Q(production_batch_number__icontains=bq_lower)
            | Q(stock_batch__batch_number__icontains=bq_lower)
        )

    sales_by_key = {}
    for it in inv_items_qs:
        key = (
            str(it.product_id or ""),
            str(it.country_of_origin_id or ""),
            str(it.source_supplier_id or ""),
            str(it.stock_batch_id or ""),
        )
        if key not in sales_by_key:
            sales_by_key[key] = {
                "product_id": str(it.product_id or ""),
                "product_name": it.product_name,
                "product_code": it.product_code,
                "country_of_origin_name": it.country_of_origin_name or "Legacy / Unassigned",
                "source_supplier_name": it.source_supplier_name or "Legacy / Unassigned",
                "batch_id": str(it.stock_batch_id) if it.stock_batch_id else None,
                "batch_number": (
                    it.stock_batch.batch_number
                    if it.stock_batch_id
                    else (it.production_batch_number or "LEGACY-UNBATCHED")
                ),
                "production_batch_number": it.production_batch_number or "LEGACY-UNBATCHED",
                "sold_eggs": 0,
                "sold_amount": 0.0,
                "warehouse_remaining_eggs": 0,
                "van_remaining_eggs": 0,
                "total_remaining_eggs": 0,
            }
        sales_by_key[key]["sold_eggs"] += int(it.base_quantity or 0)
        sales_by_key[key]["sold_amount"] += float(it.line_total or 0)

    # Merge remaining warehouse & van eggs per (product, country, supplier, batch)
    for row in warehouse_stock_rows:
        key = (
            str(row["product_id"]),
            str(row["country_of_origin_id"] or ""),
            str(row["origin_supplier_id"] or ""),
            str(row["batch_id"] or ""),
        )
        if key not in sales_by_key:
            sales_by_key[key] = {
                "product_id": row["product_id"],
                "product_name": row["product_name"],
                "product_code": row["product_code"],
                "country_of_origin_name": row["country_of_origin_name"],
                "source_supplier_name": row["origin_supplier_name"],
                "batch_id": row["batch_id"],
                "batch_number": row["batch_number"],
                "production_batch_number": row["production_number"],
                "sold_eggs": 0,
                "sold_amount": 0.0,
                "warehouse_remaining_eggs": 0,
                "van_remaining_eggs": 0,
                "total_remaining_eggs": 0,
            }
        sales_by_key[key]["warehouse_remaining_eggs"] += row["egg_equivalent"]
        sales_by_key[key]["total_remaining_eggs"] += row["egg_equivalent"]

    for row in van_stock_rows:
        key = (
            str(row["product_id"]),
            str(row["country_of_origin_id"] or ""),
            str(row["origin_supplier_id"] or ""),
            str(row["batch_id"] or ""),
        )
        if key not in sales_by_key:
            sales_by_key[key] = {
                "product_id": row["product_id"],
                "product_name": row["product_name"],
                "product_code": row["product_code"],
                "country_of_origin_name": row["country_of_origin_name"],
                "source_supplier_name": row["origin_supplier_name"],
                "batch_id": row["batch_id"],
                "batch_number": row["batch_number"],
                "production_batch_number": row["production_number"],
                "sold_eggs": 0,
                "sold_amount": 0.0,
                "warehouse_remaining_eggs": 0,
                "van_remaining_eggs": 0,
                "total_remaining_eggs": 0,
            }
        sales_by_key[key]["van_remaining_eggs"] += row["egg_equivalent"]
        sales_by_key[key]["total_remaining_eggs"] += row["egg_equivalent"]

    sales_and_remaining = sorted(
        [
            {
                **v,
                "sold_amount": round(v["sold_amount"], 2),
                "sold_trays": v["sold_eggs"] // 30,
                "total_remaining_trays": v["total_remaining_eggs"] // 30,
            }
            for v in sales_by_key.values()
        ],
        key=lambda x: (x["product_name"].lower(), x["country_of_origin_name"].lower(), x["batch_number"]),
    )

    # ------------------------------------------------------------------
    # 8. Complete Batch Movement History (Raw + Production + Warehouse/Van/Sales)
    # ------------------------------------------------------------------
    history_events = []

    for rb in raw_batches:
        history_events.append({
            "timestamp": str(rb["receipt_date"]),
            "stage": "RAW_RECEIPT",
            "stage_label": "Raw Egg Receipt",
            "reference": rb["receipt_number"],
            "batch_number": rb["batch_reference"],
            "product_name": rb["egg_grade_name"] or "Raw Eggs",
            "country_name": rb["country_name"],
            "supplier_name": rb["supplier_name"],
            "source_location": "Supplier",
            "destination_location": rb["warehouse_name"],
            "eggs": rb["received_eggs"],
            "is_reversed": rb["is_reversed"],
            "notes": f"{rb['quantity']} {rb['unit_label']} ({rb['eggs_per_unit']} eggs/unit)",
        })

    for pc in production_consumption:
        for src in pc["sources"]:
            history_events.append({
                "timestamp": str(pc["production_date"]),
                "stage": "PRODUCTION_CONSUME",
                "stage_label": "Production Consumption",
                "reference": pc["production_number"],
                "batch_number": src["raw_batch_reference"],
                "product_name": pc["product_name"],
                "country_name": src["country_name"],
                "supplier_name": src["supplier_name"],
                "source_location": f"Raw Batch {src['raw_batch_reference']}",
                "destination_location": f"{pc['warehouse_name']} ({pc['product_name']})",
                "eggs": src["eggs_consumed"],
                "is_reversed": src["is_reversed"] or pc["status"] == ProductionStatus.REVERSED,
                "notes": f"Produced {pc['quantity_produced']} packs ({pc['eggs_per_pack']} eggs/pack)",
            })

    mov_qs = StockMovement.objects.select_related(
        "product",
        "batch",
        "batch__origin_supplier",
        "batch__country_of_origin",
        "batch__source_receipt",
        "source_location",
        "destination_location",
        "packaging_unit",
        "created_by",
    ).all()
    if warehouse_id:
        mov_qs = mov_qs.filter(
            Q(source_location__warehouse_id=warehouse_id) | Q(destination_location__warehouse_id=warehouse_id)
        )
    if product_id:
        mov_qs = mov_qs.filter(product_id=product_id)
    if country_id:
        mov_qs = mov_qs.filter(batch__country_of_origin_id=country_id)
    if supplier_id:
        mov_qs = mov_qs.filter(batch__origin_supplier_id=supplier_id)
    if salesman_id:
        mov_qs = mov_qs.filter(
            Q(source_location__salesman_id=salesman_id) | Q(destination_location__salesman_id=salesman_id)
        )
    if date_from:
        mov_qs = mov_qs.filter(movement_date__gte=date_from)
    if date_to:
        mov_qs = mov_qs.filter(movement_date__lte=date_to)
    if bq_lower:
        mov_qs = mov_qs.filter(
            Q(batch__batch_number__icontains=bq_lower)
            | Q(reference_number__icontains=bq_lower)
            | Q(batch__source_receipt__batch_reference__icontains=bq_lower)
        )

    for m in mov_qs.order_by("-movement_date", "-created_at")[:500]:
        history_events.append({
            "timestamp": m.created_at.isoformat(),
            "stage": m.movement_type,
            "stage_label": m.get_movement_type_display(),
            "reference": m.reference_number or str(m.id)[:8],
            "batch_number": m.batch.batch_number if m.batch_id else "LEGACY-UNBATCHED",
            "product_name": m.product.name,
            "country_name": m.batch.country_of_origin.name if (m.batch_id and m.batch.country_of_origin_id) else "",
            "supplier_name": m.batch.origin_supplier.name if (m.batch_id and m.batch.origin_supplier_id) else "",
            "source_location": m.source_location.name if m.source_location_id else "",
            "destination_location": m.destination_location.name if m.destination_location_id else "",
            "eggs": m.base_quantity,
            "is_reversed": m.is_reversed,
            "notes": m.notes,
        })

    history_events.sort(key=lambda e: e["timestamp"], reverse=True)

    return {
        "generated_at": timezone.now().isoformat(),
        "raw_summary": origin_data.get("summary", {}),
        "raw_stock_batches": raw_batches,
        "supplier_purchases": supplier_purchases,
        "country_raw_stock": country_raw_stock,
        "production_consumption": production_consumption,
        "finished_products_available": finished_products_available,
        "warehouse_stock": warehouse_stock_rows,
        "van_stock": van_stock_rows,
        "sales_and_remaining": sales_and_remaining,
        "batch_history": history_events,
    }


def export_inventory_report_csv(report_key: str, report_data: dict) -> str:
    """Exports any of the 8 inventory report sections as CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([f"Jadeed Al Jazeera Egg Trading LLC - Inventory Report: {report_key}"])
    writer.writerow(["Generated At", timezone.now().strftime("%Y-%m-%d %H:%M:%S")])
    writer.writerow([])

    if report_key == "supplier-purchases":
        writer.writerow(["Supplier Code", "Supplier Name", "Country", "Shipments", "Purchased Eggs", "Adjustments", "Consumed in Production", "Remaining Eggs"])
        for r in report_data["supplier_purchases"]:
            writer.writerow([r.get("supplier_code", ""), r["supplier_name"], r["country_name"], r["receipt_count"], r["received_eggs"], r["adjusted_eggs"], r["consumed_eggs"], r["remaining_eggs"]])
    elif report_key == "country-raw-stock":
        writer.writerow(["Country", "Code", "Suppliers", "Shipments", "Purchased Eggs", "Adjustments", "Consumed Eggs", "Remaining Eggs"])
        for r in report_data["country_raw_stock"]:
            writer.writerow([r["country_name"], r.get("country_code", ""), r.get("supplier_count", 0), r["receipt_count"], r["received_eggs"], r["adjusted_eggs"], r["consumed_eggs"], r["remaining_eggs"]])
    elif report_key == "production-consumption":
        writer.writerow(["Production #", "Date", "Warehouse", "Product", "Qty Produced", "Eggs/Pack", "Total Eggs", "Status", "Source Batches"])
        for r in report_data["production_consumption"]:
            src_str = " | ".join(
                f"{s['supplier_name']} ({s['country_name']}) [{s['raw_batch_reference']}]: {s['eggs_consumed']} eggs"
                for s in r["sources"]
            )
            writer.writerow([r["production_number"], r["production_date"], r["warehouse_name"], r["product_name"], r["quantity_produced"], r["eggs_per_pack"], r["total_eggs_required"], r["status"], src_str])
    elif report_key == "finished-products":
        writer.writerow(["Product Code", "Product Name", "Eggs/Pack", "Warehouse Eggs", "Warehouse Packs", "Van Eggs", "Van Packs", "Damaged Eggs", "Total Sellable Eggs"])
        for r in report_data["finished_products_available"]:
            writer.writerow([r["product_code"], r["product_name"], r["eggs_per_pack"], r["warehouse_eggs"], r["warehouse_packs"], r["van_eggs"], r["van_packs"], r["damaged_eggs"], r["total_sellable_eggs"]])
    elif report_key == "warehouse-stock":
        writer.writerow(["Warehouse", "Product", "Country", "Source Supplier", "Production Batch", "Qty Available (Packs)", "Eggs/Pack", "Egg Equivalent"])
        for r in report_data["warehouse_stock"]:
            writer.writerow([r["warehouse_name"], r["product_name"], r["country_of_origin_name"], r["origin_supplier_name"], r["production_number"], r["quantity_available"], r["eggs_per_pack"], r["egg_equivalent"]])
    elif report_key == "van-stock":
        writer.writerow(["Salesman / Van", "Product", "Country", "Source Supplier", "Production Batch", "Qty Available (Packs)", "Eggs/Pack", "Egg Equivalent"])
        for r in report_data["van_stock"]:
            writer.writerow([r["salesman_name"], r["product_name"], r["country_of_origin_name"], r["origin_supplier_name"], r["production_number"], r["quantity_available"], r["eggs_per_pack"], r["egg_equivalent"]])
    elif report_key == "sales-and-remaining":
        writer.writerow(["Product", "Country", "Source Supplier", "Batch", "Sold Eggs", "Sold Amount (AED)", "Warehouse Remaining Eggs", "Van Remaining Eggs", "Total Remaining Eggs"])
        for r in report_data["sales_and_remaining"]:
            writer.writerow([r["product_name"], r["country_of_origin_name"], r["source_supplier_name"], r["batch_number"], r["sold_eggs"], f"{r['sold_amount']:.2f}", r["warehouse_remaining_eggs"], r["van_remaining_eggs"], r["total_remaining_eggs"]])
    else:  # batch-history
        writer.writerow(["Timestamp", "Stage", "Reference", "Batch", "Product/Grade", "Country", "Supplier", "From", "To", "Eggs", "Reversed", "Notes"])
        for r in report_data["batch_history"]:
            writer.writerow([r["timestamp"], r["stage_label"], r["reference"], r["batch_number"], r["product_name"], r["country_name"], r["supplier_name"], r["source_location"], r["destination_location"], r["eggs"], "YES" if r["is_reversed"] else "NO", r["notes"]])

    return output.getvalue()
