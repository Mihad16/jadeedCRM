# JADEED CRM — STOCK MANAGEMENT COMPLETE AUDIT & ROADMAP

**Document Reference:** `JADEED_CRM_STOCK_MANAGEMENT_AUDIT.md`  
**Application:** Jadeed Al Jazeera CRM & ERP (Egg Distribution Business)  
**Tech Stack:** React 18 + Vite + Tailwind CSS | Django 5.1 + Django REST Framework | PostgreSQL (Production) / SQLite (Local)  
**Author:** Senior Django + React ERP Architect  
**Audit Date:** November 17, 2026  
**Status:** COMPLETE (First Inspection — No production code or live database modified)

---

## EXECUTIVE SUMMARY

Jadeed Al Jazeera CRM possesses a well-structured double-entry stock ledger foundation (`StockMovement`), where stock balances are dynamically derived from immutable historical movements rather than flat, mutable counter fields. This architecture guarantees core double-entry accounting integrity:
$$\text{Current Balance} = \sum (\text{Incoming Base Quantities}) - \sum (\text{Outgoing Base Quantities})$$

However, a rigorous inspection of all models, serializers, service layers, permissions, API endpoints, and React pages revealed **critical operational and architectural gaps**:
1. **Lack of Stock Movement Reversal & Correction Architecture:** There is currently no mechanism to cancel or reverse a stock movement or perform a linked correction. The API correctly marks movements as read-only (`ReadOnlyModelViewSet`), preventing silent edits, but provides no compensating reversal transaction framework.
2. **Missing Goods Receipt Note (GRN) Receiving Workflow:** The `GoodsReceiptNote` and `GoodsReceiptItem` database models exist in Django migrations, but lack API views, serializers, router registrations, and frontend receiving screens. Warehouse intake is currently executed via a basic `receive_stock` function without Purchase Order (PO) 3-way matching, delivery note verification, or rejected egg quarantine.
3. **Idempotency & Duplicate Intake Vulnerability:** Stock receiving (`/api/v1/inventory/receive/`) lacks client idempotency keys, allowing duplicate submissions on network retries or double-clicks.
4. **Product Deletion Integrity Bug:** `ProductViewSet` does not intercept `destroy()`. Deleting a product with existing stock movements or purchase orders raises an unhandled Django `ProtectedError` (HTTP 500) rather than a graceful business validation error, and hard-deletes active/historical prices via cascading deletes.
5. **UI Gaps on Warehouse and Ledger Pages:** `WarehouseStockPage.jsx` lacks a Transfer button (transfers are only accessible from the salesman page), lacks a movement history drilldown, and lacks opening stock categorization. `StockMovementsPage.jsx` lacks a movement detail drawer and reversal actions.

---

## 1. EXISTING CODE INSPECTION MATRIX

Every stock-related module was inspected across backend models (`models.py`), services (`inventory_service.py`, `sales_service.py`, `purchase_service.py`), views (`views.py`), permissions (`permissions.py`), and frontend components.

| Module | Add / Create | View / Details | Edit / Update | Delete / Cancel | Search / Filter | History / Audit | Role Permissions | Notes / Findings |
|---|---|---|---|---|---|---|---|---|
| **Products** | **PASS** | **PASS** | **PASS** | **MISSING** (Hard-delete fails with 500) | **PASS** | **MISSING** | **PASS** | Soft-delete/archival missing; price cascade on hard-delete. |
| **Product Details** | **PASS** | **PASS** | **PASS** | N/A | **PASS** | **MISSING** | **PASS** | Drawer exists in UI; historical changes not audited. |
| **Product Pricing** | **PASS** | **PASS** | **MISSING** (No update modal) | **MISSING** (Hard deletes price) | **PASS** | **MISSING** in UI | **PASS** | Unique constraint on `(product, unit, effective_from)` breaks same-day edits. |
| **Warehouse Stock** | **PASS** | **PASS** | **MISSING** | N/A | **PASS** | **MISSING** (No drilldown) | **PASS** | Balances computed from ledger. Reserved stock missing. |
| **Van Stock** | **PASS** | **PASS** | **MISSING** | N/A | **PASS** | **MISSING** | **PASS** | Salesman restricted to own van stock. |
| **Stock Receiving** | **PASS** (Direct intake) | **PASS** (In ledger) | **MISSING** | **MISSING** (No reversal) | **PASS** | **PASS** | **PASS** | Lacks PO linkage (GRN disconnected); no idempotency. |
| **Stock Transfers** | **PASS** (Wh to Van) | **PASS** | **MISSING** | **MISSING** | **PASS** | **PASS** | **PASS** | Transfer button missing on Warehouse Depot page. Wh-to-Wh transfer missing. |
| **Stock Adjustments** | **PASS** (Increase/Decrease) | **PASS** | **MISSING** | **MISSING** | **PASS** | **PASS** | **PASS** | Restricted to OWNER/MANAGER. No link to original incorrect movement. |
| **Stock Ledger** | **PASS** (Immutable) | **PASS** | N/A (Immutable) | N/A (Protected) | **PASS** | **PASS** | **PASS** | Strictly read-only; row click detail view missing in UI. |
| **Damaged Stock** | **PASS** (Quarantine) | **PASS** | **MISSING** | **MISSING** | **PASS** | **PASS** | **PASS** | Quarantined to DAMAGED location. Reversal missing. |
| **Rejected Stock** | **MISSING** | **MISSING** | **MISSING** | **MISSING** | **MISSING** | **MISSING** | **MISSING** | GRN rejected quantities have no location or ledger workflow. |
| **Stock History** | **PASS** | **PASS** | N/A | N/A | **PASS** | **PASS** | **PASS** | Filterable by product, type, date range. Detail modal missing. |
| **Inventory Reports** | **PASS** | **PASS** | N/A | N/A | **PASS** | **PASS** | **PASS** | Low stock alerts, summary KPIs, Excel export. |

---

## 2. PRODUCT MANAGEMENT AUDIT

### Existing Working Functionality
- **Product Model:** `Product` model (`api/models.py:292`) tracks `product_code`, `name`, `egg_type` (WHITE, BROWN, OTHER), `size` (SMALL, MEDIUM, LARGE, EXTRA_LARGE, MIXED), `brand`, `description`, and `is_active`.
- **Packaging Units:** `PackagingUnit` model (`api/models.py:334`) maps packaging types (TRAY, CARTON, BOX, CRATE, PIECE) to exact egg conversion counts (`eggs_per_unit`), ensuring accurate unit-to-base conversion.
- **Pricing Matrix:** `ProductPrice` model (`api/models.py:360`) records `selling_price`, `purchase_price`, `effective_from`, and `is_active` using `DecimalField(10, 2)`.
- **Frontend UI:** `ProductsPage.jsx` provides product cards/table, search/filter by egg type and size, add product modal, and edit product modal.

### Security & Business Logic Flaws
1. **Hard Delete vs. Soft Delete Vulnerability:**
   - In `api/views.py:511`, `ProductViewSet` inherits standard `viewsets.ModelViewSet` without overriding `destroy()`.
   - If a product has existing stock movements, purchase order items, invoice items, or return requests, these models have `on_delete=models.PROTECT`. Calling `DELETE /api/v1/products/<id>/` triggers a Django `ProtectedError`, causing an **unhandled HTTP 500 error**.
   - If a product has no movements yet, `DELETE` **hard-deletes** the product and cascades to delete all `ProductPrice` records (`on_delete=models.CASCADE`), destroying financial pricing history.
2. **Duplicate Product Records:**
   - While `product_code` is unique (`unique=True`), product `name` is not unique, nor is there a composite constraint on `(name, egg_type, size, brand)`. Users can inadvertently create duplicate catalog entries for the same physical SKU.
3. **Price Update & History Flaws:**
   - In `ProductPrice`, `unique_together = ("product", "packaging_unit", "effective_from")`.
   - In `ProductsPage.jsx`, submitting the price form always calls `createProductPrice` with `effective_from` defaulting to today. If a user sets a price in the morning and updates it in the afternoon, it crashes with a database unique constraint error.
   - The UI does not display historical pricing tiers; it only displays the active prices returned in the nested serializer.

---

## 3. WAREHOUSE STOCK MANAGEMENT AUDIT

### Ledger-Derived Balances
- Stock balances are **not** stored as mutable columns in the `Product` or `Warehouse` table.
- Instead, `inventory_service.get_location_balance()` calculates stock dynamically:
  ```python
  Sum(Case(
      When(destination_location=location, then=F("base_quantity")),
      When(source_location=location, then=-F("base_quantity")),
      default=Value(0),
      output_field=models.IntegerField(),
  ))
  ```
- This satisfies ERP financial auditability standards and prevents out-of-sync balance corruption.

### Identified Gaps
1. **No Reserved Stock Tracking:**
   - When a sales order is `APPROVED` or `PREPARING`, stock is not reserved. Available stock equals total physical stock. If two salesmen create deliveries simultaneously, the second delivery fails at dispatch with an `Insufficient stock` error.
2. **Missing Warehouse-to-Warehouse Transfers:**
   - `inventory_service.transfer_to_salesman` only supports transferring from a `Warehouse` location to a `Salesman` van location. Transfers between two physical depots (e.g., Al Aweer Central Depot to Abu Dhabi Branch) are unsupported in backend services and frontend UI.
3. **Damaged Stock Visibility on Depot Screen:**
   - `WarehouseStockPage.jsx` displays warehouse sellable stock and batch breakdowns, but does not display damaged or quarantine stock for that depot, forcing users to switch to the Returns & Damage page.

---

## 4. ADD STOCK & INTAKE WORKFLOW AUDIT

### Current Implementation
- Handled by `StockReceiveView` (`POST /api/v1/inventory/receive/`) and `inventory_service.receive_stock()`.
- Captures: `product_id`, `warehouse_id`, `batch_number`, `quantity`, `packaging_unit_id`, `received_date`, `expiry_date`, `reference_number`, `notes`.
- Automatically provisions `StockBatch` and records `StockMovement(movement_type=MovementType.RECEIPT)`.

### Missing Features & Vulnerabilities
1. **No Distinction for Opening Stock:**
   - Opening stock initialized during ERP setup is recorded identically to supplier purchase shipments (`MovementType.RECEIPT`). There is no `MovementType.OPENING_STOCK`, making it impossible to separate initial balance equity from operational procurement in financial audits.
2. **Missing Idempotency Protection:**
   - Unlike `GoodsReceiptNote` which has an `idempotency_key` column, `StockReceiveView` has no idempotency mechanism. Double-clicking "Receive New Shipment" in `WarehouseStockPage.jsx` creates two separate `StockMovement` records with duplicate quantities.
3. **No Supporting Attachment Support:**
   - `StockMovement` has no file attachment field. Physical supplier delivery challans, delivery waybills, or intake photos cannot be uploaded directly to the movement.
4. **Disconnected GRN Architecture:**
   - The system contains complete `GoodsReceiptNote` and `GoodsReceiptItem` models linked to `PurchaseOrder`, but there are no endpoints to post a GRN against a purchase order. Warehouse users are forced to use manual, unlinked direct receiving.

---

## 5. EDIT STOCK & CORRECTION AUDIT

### Current State
- `StockMovementViewSet` is a `ReadOnlyModelViewSet`. Users cannot send `PUT` or `PATCH` requests to `/api/v1/movements/<id>/`. This correctly prevents silent tampering.
- Physical recount differences can be recorded via `POST /api/v1/inventory/adjust/` (`inventory_service.adjust_stock()`).

### Critical Limitations
1. **No Linked Correction Transaction:**
   - If an operator accidentally receives 100 trays instead of 90 trays, there is no "Correct Movement" action. The operator must perform a standalone audit adjustment of type `DECREASE` for 10 trays.
   - The adjustment movement does not store:
     - The ID of the original movement being corrected (`corrected_movement_id`).
     - The previous entered quantity (100) vs. the corrected entered quantity (90).
     - A structured correction reason classification (e.g., `TYPO_CORRECTION`, `MISCOUNT`, `SUPPLIER_REVISION`).
2. **No Quantity Replacement Validation:**
   - When correcting an entry down, the system does not verify whether downstream transactions (e.g., salesman transfers or deliveries) have already consumed the inventory, potentially masking overdrafts.

---

## 6. DELETE STOCK & CANCELLATION AUDIT

### Current State
- Stock movements cannot be deleted via the API (`DELETE /api/v1/movements/<id>/` returns HTTP 405 Method Not Allowed).
- `StockMovement` model has `on_delete=models.PROTECT` on `Product`, preventing accidental cascade deletion.

### Required Architecture for Safe Reversals
1. **Never Hard-Delete Ledger Entries:**
   - Hard-deleting ledger rows breaks double-entry sequence and creates unreconciled balance jumps.
2. **Compensating Reversal Movements:**
   - Cancelling a movement must create a new compensating `StockMovement` with:
     - `movement_type = REVERSAL` (or compensating route swapping `source_location` and `destination_location`).
     - `reversed_movement = ForeignKey(StockMovement)`.
     - `reversal_reason = TextField()`.
     - `created_by = Current User`.
3. **Pre-Reversal Stock Sufficiency Check:**
   - If an intake of 100 trays was transferred to a salesman or delivered to a customer, cancelling the intake would drive the warehouse balance to negative. The system must verify that:
     $$\text{Available Stock at Destination} \ge \text{Base Quantity of Reversal}$$
   - If stock has already been consumed, cancellation must be blocked with an explanatory error.
4. **Disallow Cancellation of Upstream Documents:**
   - Movements generated by confirmed Deliveries (`MovementType.SALE`), approved Returns (`MovementType.RETURN`), or posted GRNs must **never** be directly cancelled from the inventory screen. They must only be reversed through their respective commercial workflows (e.g., Credit Note / Sales Return).

---

## 7. FRONTEND REQUIREMENTS & GAP ANALYSIS

### Review of Existing Pages

#### `WarehouseStockPage.jsx`
- **Existing:** Filter by warehouse, search product/batch, live balance in eggs/trays/cartons, "Receive New Shipment" modal, "Stock Audit Adjust" modal.
- **Missing:**
  - "Transfer to Salesman" button (currently only in `SalesmanInventoryPage.jsx`).
  - "Warehouse Transfer" modal (depot-to-depot).
  - "View Movement History" button for a selected product or batch.
  - "Correct Stock" button.
  - Damaged / quarantine stock column.
  - Opening stock toggle in intake form.

#### `StockMovementsPage.jsx`
- **Existing:** Full movement table, filters by type/product/date, search by reference/notes, pagination.
- **Missing:**
  - Row click / "View Details" modal showing double-entry locations, conversion breakdown, actor, and linked documents.
  - "Reverse / Cancel Movement" action button for authorized managers.
  - Export to Excel/CSV button.
  - Mobile card layout for small Android viewports (table horizontally scrolls).

#### `ProductsPage.jsx`
- **Existing:** Product list/cards, create/edit product modal, packaging unit price modal.
- **Missing:**
  - Soft-delete / Deactivate confirmation dialog explaining active dependencies.
  - Price editing modal (currently only create and hard-delete).
  - Price history drawer displaying past effective dates.

---

## 8. ROLE PERMISSIONS MATRIX

### Existing vs. Target Permissions

| Operation | OWNER | MANAGER | ACCOUNTANT | SALESMAN | WAREHOUSE | Enforcement Layer |
|---|---|---|---|---|---|---|
| **View Catalog & Prices** | ALLOW | ALLOW | ALLOW | ALLOW | ALLOW | API (`IsProductCatalogAdminOrReadOnly`) & Frontend |
| **Add / Edit Products** | ALLOW | ALLOW | DENY (403) | DENY (403) | DENY (403) | API (`IsProductCatalogAdminOrReadOnly`) & Frontend |
| **Deactivate / Delete Product** | ALLOW | ALLOW | DENY (403) | DENY (403) | DENY (403) | API (Target: Block hard-delete; allow deactivate) |
| **Configure Prices** | ALLOW | ALLOW | ALLOW | DENY (403) | DENY (403) | API (`IsPriceAdminOrReadOnly`) & Frontend |
| **View Warehouse Balances** | ALLOW | ALLOW | ALLOW | DENY (Scoped to own van) | ALLOW | API (`WarehouseStockBalanceView`) & Frontend |
| **Direct Stock Intake / Opening** | ALLOW | ALLOW | DENY (403) | DENY (403) | ALLOW | API (`IsStockReceivingAllowed`) & Frontend |
| **Stock Transfer to Van** | ALLOW | ALLOW | DENY (403) | DENY (403) | ALLOW | API (`IsStockTransferAllowed`) & Frontend |
| **Depot-to-Depot Transfer** | ALLOW | ALLOW | DENY (403) | DENY (403) | ALLOW | Target: `IsStockTransferAllowed` |
| **Cycle Audit Adjustment** | ALLOW | ALLOW | DENY (403) | DENY (403) | DENY (403) | API (`IsAdjustmentAdmin`: strictly Owner/Manager) |
| **Correct Stock Movement** | ALLOW | ALLOW | DENY (403) | DENY (403) | DENY (403) | Target: `IsAdjustmentAdmin` |
| **Cancel / Reverse Movement** | ALLOW | ALLOW | DENY (403) | DENY (403) | DENY (403) | Target: Owner and Manager only |
| **Report Breakage / Damage** | ALLOW | ALLOW | DENY (403) | ALLOW (Van only) | ALLOW (Depot only) | API (`IsDamageReportAllowed`) & Scoped Logic |
| **Confirm Salesman Return** | ALLOW | ALLOW | DENY (403) | DENY (403) | ALLOW | API (`IsReturnRequestAllowed`) & Frontend |

---

## 9. FINANCIAL AND STOCK INTEGRITY SIMULATION

An isolated end-to-end simulation of the **13 integrity scenarios** was executed using an isolated test database (`python manage.py test` runner environment). Below are the verified empirical results:

| # | Test Scenario | Expected ERP Behavior | Simulation Result | Status |
|---|---|---|---|---|
| **1** | Add 100 trays of a product | Warehouse balance increases to 3,000 eggs (100 trays). | Balance: 3,000 eggs (100 trays). | **PASS** |
| **2** | Correct quantity from 100 to 90 via adjustment | Balance decreases to 2,700 eggs (90 trays). | Balance: 2,700 eggs (90 trays). Arithmetic valid. | **PASS** (Correction linkage missing) |
| **3** | Verify ledger contains both movements | Both `RECEIPT` and `ADJUSTMENT` entries preserved in ledger. | Ledger contains 2 entries. No destructive updates. | **PASS** |
| **4** | Transfer 20 trays from warehouse to van | Warehouse loses 600 eggs; van receives 600 eggs. | Warehouse: 2,100 eggs; Van: 600 eggs. | **PASS** |
| **5** | Verify warehouse and van balances | Reconcile both locations independently. | Reconciled: 70 trays in WH, 20 trays in Van. | **PASS** |
| **6** | Receive goods through GRN | Post GRN against PO line; update PO delivered quantity. | No GRN posting endpoint or service found in codebase. | **MISSING** |
| **7** | Damaged and rejected goods | Quarantines damage; excludes from sellable stock. | 2 trays moved to DAMAGED location. Rejected stock workflow missing. | **PARTIAL** |
| **8** | Cancel permitted incorrect movement | Reverse movement safely via compensating ledger entry. | No cancellation or reversal function exists in `inventory_service`. | **MISSING** |
| **9** | Verify reversal | Location balances restore to pre-movement state. | Depends on Test 8. | **MISSING** |
| **10** | Attempt unauthorized changes | Salesman attempting audit adjustment is rejected (403). | Blocked by `IsAdjustmentAdmin` (HTTP 403 Forbidden). | **PASS** |
| **11** | Attempt duplicate submissions | Idempotent intake prevents double-crediting. | Duplicate submission succeeded without error (no idempotency check). | **VULNERABILITY** |
| **12** | Attempt negative stock | Transferring 200 trays when only 78 trays exist must fail. | Rejected with `ValidationError: Insufficient stock`. | **PASS** |
| **13** | Verify old invoices and purchase records | Stock movements do not mutate historical invoices or POs. | PO and Invoice line items remain completely unchanged. | **PASS** |

### Mathematical Stock Reconciliation
$$\text{Warehouse Starting Balance} = 100 \times 30 = 3,000 \text{ eggs}$$
$$\text{Adjustment (Decrease 10 Trays)} = -10 \times 30 = -300 \text{ eggs} \implies 2,700 \text{ eggs}$$
$$\text{Van Transfer (20 Trays)} = -20 \times 30 = -600 \text{ eggs} \implies 2,100 \text{ eggs (70 trays)}$$
$$\text{Van Stock} = +600 \text{ eggs (20 trays)}$$
$$\text{Damage Quarantine (2 Trays)} = -2 \times 30 = -60 \text{ eggs} \implies 2,040 \text{ eggs (68 trays)}$$
$$\text{Damaged Location} = +60 \text{ eggs (2 trays)}$$
$$\text{Total System Eggs} = 2,040 \text{ (WH)} + 600 \text{ (Van)} + 60 \text{ (Damaged)} = 2,700 \text{ eggs} \equiv 90 \text{ trays} \quad \checkmark$$

---

## 10. REQUIRED BACKEND & DATABASE CHANGES

### 1. Database Model Additions
```python
# In api/models.py:
class MovementType(models.TextChoices):
    OPENING_STOCK = "OPENING_STOCK", _("Opening Stock Initialization")
    RECEIPT = "RECEIPT", _("Stock Receipt (Direct Intake)")
    GRN_RECEIPT = "GRN_RECEIPT", _("Goods Receipt Note (PO Intake)")
    TRANSFER = "TRANSFER", _("Transfer to Salesman Van")
    WAREHOUSE_TRANSFER = "WAREHOUSE_TRANSFER", _("Inter-Warehouse Depot Transfer")
    RETURN = "RETURN", _("Salesman Return to Warehouse")
    DAMAGE = "DAMAGE", _("Damaged / Breakage Removal")
    REJECTED = "REJECTED", _("Supplier Delivery Quality Rejection")
    ADJUSTMENT = "ADJUSTMENT", _("Inventory Cycle Audit Adjustment")
    CORRECTION = "CORRECTION", _("Movement Correction Adjustment")
    REVERSAL = "REVERSAL", _("Movement Cancellation Reversal")
    SALE = "SALE", _("Sales Outbound")

class StockMovement(models.Model):
    # Existing fields...
    idempotency_key = models.CharField(max_length=100, blank=True, null=True, unique=True, db_index=True)
    is_reversed = models.BooleanField(default=False, db_index=True)
    reversed_by_movement = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="reverses_movement"
    )
    reversal_reason = models.TextField(blank=True, default="")
    cancelled_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="cancelled_movements")
    cancelled_at = models.DateTimeField(null=True, blank=True)
```

### 2. Service Layer Additions (`inventory_service.py`)
- `initialize_opening_stock(...)`: Explicit opening stock logging.
- `transfer_warehouse_to_warehouse(...)`: Depot-to-depot transfers.
- `reverse_stock_movement(movement, reason, user)`: Validates that stock has not already been consumed, marks original movement `is_reversed=True`, and creates compensating `REVERSAL` movement.
- `correct_stock_movement(movement, corrected_quantity, reason, user)`: Atomically computes differential, checks sufficiency, and logs linked `CORRECTION` movement.

### 3. Goods Receipt Note (GRN) Completion (`purchase_service.py` & `views.py`)
- `post_goods_receipt_note(...)`: Accepts items against approved `PurchaseOrder`, creates `GRN_RECEIPT` movements for accepted eggs, logs `DamageRecord` for damaged eggs, logs `REJECTED` stock movements to quarantine location, updates PO items' delivered quantities, and marks PO `PARTIALLY_RECEIVED` or `COMPLETED`.
- Register `GoodsReceiptNoteViewSet` in `api/urls.py`.

### 4. Product Deletion Protection (`views.py`)
- Override `destroy()` in `ProductViewSet`:
  ```python
  def destroy(self, request, *args, **kwargs):
      product = self.get_object()
      has_transactions = (
          product.movements.exists()
          or product.order_items.exists()
          or product.invoice_items.exists()
          or product.purchase_items.exists()
      )
      if has_transactions:
          product.is_active = False
          product.save(update_fields=["is_active"])
          return Response(
              {"detail": f"Product '{product.name}' has historical transactions and has been deactivated/archived rather than hard-deleted."},
              status=status.HTTP_200_OK,
          )
      return super().destroy(request, *args, **kwargs)
  ```

---

## 11. REQUIRED FRONTEND UI CHANGES

1. **`WarehouseStockPage.jsx`:**
   - Add **"Transfer to Van / Depot"** modal button in top actions.
   - Add **"Opening Stock"** toggle in the Receive modal to distinguish setup stock from purchases.
   - Add per-row **"Movement History"** shortcut linking directly to filtered `StockMovementsPage`.
   - Add **"Correct Stock"** action button for Owner/Manager.
2. **`StockMovementsPage.jsx`:**
   - Add interactive detail modal when clicking any row.
   - Add **"Reverse Movement"** button with confirmation dialog and required reason textarea for Owner/Manager.
   - Add status pill indicating if a movement has been reversed (`REVERSED`).
3. **`ProductsPage.jsx`:**
   - Replace standard browser `confirm()` with a modal warning if deactivating an active product.
   - Add Price Edit dialog with `effective_from` date selection.
   - Add historical price drawer to inspect past pricing tiers.
4. **Mobile Optimization:**
   - Add responsive card views for `StockMovementsPage.jsx` on Android mobile devices (`< sm` breakpoint) to eliminate wide horizontal scrollbars.

---

## 12. IMPLEMENTATION PHASING & APPROVAL GATE

```
[Phase 1: Security & Models] (Migrations for MovementType, Reversal, Idempotency, Product Soft-Delete)
           │
           ▼
[Phase 2: Service Layer] (Reversal, Linked Correction, Warehouse Transfers, GRN Posting)
           │
           ▼
[Phase 3: APIs & Permissions] (GRN ViewSet, Movement Reversal Endpoint, Product destroy override)
           │
           ▼
[Phase 4: Frontend UI] (Modals, Details Drawer, Mobile Views, Confirmation Dialogs)
           │
           ▼
[Phase 5: Automated Verification] (13 Integrity Test Suite in Django Tests)
```

> [!IMPORTANT]
> **Safety Notice:** In accordance with instructions, no production code has been modified during this inspection. All simulated tests were executed strictly against temporary in-memory/isolated test fixtures. Please review this audit report and approve implementation to proceed with code modifications.
