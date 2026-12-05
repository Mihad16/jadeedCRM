"""
End-to-End Automated Tests for Connected Warehouse Inventory Workflow:
  1. Receive Raw Eggs (no product/price required, duplicate batch & idempotency protection)
  2. Raw Egg Stock tracking (original, consumed, adjustments, remaining)
  3. Single-batch & Multi-batch Production (configurable packaging capacity, origin separation)
  4. Finished Warehouse Stock traceability
  5. Exact-batch & multi-line Van Allocation (negative stock & unbatched ambiguity prevention)
  6. Sales (Direct Sale, Order->Delivery->Invoice, Manual Invoice) preserving InvoiceItem traceability & DailyClosing compatibility
  7. Immutable history & Safe Reversals (movement reversal, production reversal, raw receipt lock when consumed)
  8. Connected Inventory Reports + all 8 CSV exports + RBAC enforcement
"""

from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .inventory_service import get_available_stock, get_location_balance
from .models import (
    CountryOfOrigin,
    Customer,
    Delivery,
    Invoice,
    InvoiceItem,
    InvoicePaymentMode,
    MovementType,
    OriginPackagingUnit,
    OriginStockReceipt,
    OriginSupplier,
    PackagingUnit,
    PackagingUnitType,
    Product,
    ProductPrice,
    ProductionBatch,
    ProductionConsumption,
    ProductionStatus,
    StockBatch,
    StockLocation,
    StockMovement,
    Supplier,
    SupplierType,
    User,
    UserRole,
    Warehouse,
)


class ConnectedInventoryWorkflowTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner_wf@jadeed.test",
            password="Password123!",
            first_name="Owner",
            last_name="WF",
            role=UserRole.OWNER,
        )
        self.manager = User.objects.create_user(
            email="manager_wf@jadeed.test",
            password="Password123!",
            first_name="Manager",
            last_name="WF",
            role=UserRole.MANAGER,
        )
        self.wh_user = User.objects.create_user(
            email="wh_wf@jadeed.test",
            password="Password123!",
            first_name="Warehouse",
            last_name="Staff",
            role=UserRole.WAREHOUSE,
        )
        self.salesman = User.objects.create_user(
            email="sales_wf@jadeed.test",
            password="Password123!",
            first_name="Ali",
            last_name="Van",
            role=UserRole.SALESMAN,
        )

        self.warehouse = Warehouse.objects.create(name="Jadeed Central Depot", location="Al Aweer")
        self.tray_unit = PackagingUnit.objects.create(name=PackagingUnitType.TRAY, eggs_per_unit=30)
        self.carton_unit = PackagingUnit.objects.create(name=PackagingUnitType.CARTON, eggs_per_unit=360)

        self.orig_carton, _ = OriginPackagingUnit.objects.get_or_create(
            name="CARTON", defaults={"eggs_per_unit": 360, "sort_order": 1}
        )
        self.orig_tray, _ = OriginPackagingUnit.objects.get_or_create(
            name="TRAY", defaults={"eggs_per_unit": 30, "sort_order": 2}
        )

        self.country_in = CountryOfOrigin.objects.create(name="India", code="IN", created_by=self.owner)
        self.country_tr = CountryOfOrigin.objects.create(name="Turkey", code="TR", created_by=self.owner)

        self.ap_sup = Supplier.objects.create(
            supplier_code="SUP-WF-01",
            name="Deccan Poultry Exports",
            phone="+97150000111",
            supplier_type=SupplierType.CREDIT,
        )
        self.sup_in = OriginSupplier.objects.create(
            country=self.country_in,
            linked_supplier=self.ap_sup,
            name="Deccan Layer Farms",
            created_by=self.owner,
        )
        self.sup_tr = OriginSupplier.objects.create(
            country=self.country_tr,
            name="Anatolia Eggs Co",
            created_by=self.owner,
        )

        # Catalogue Products with configurable packaging capacity (3-Tray packs = 90 eggs)
        self.prod_chicken_3tray = Product.objects.create(
            product_code="CHK-3T",
            name="Chicken 3 Tray",
            egg_type="WHITE",
            size="MEDIUM",
            brand="Al Jazeera",
            default_packaging_unit=self.tray_unit,
            eggs_per_pack=90,
        )
        self.prod_jazeera_3tray = Product.objects.create(
            product_code="JAZ-3T",
            name="Jazeera 3 Tray",
            egg_type="BROWN",
            size="LARGE",
            brand="Jazeera",
            default_packaging_unit=self.carton_unit,
            eggs_per_pack=90,
        )
        ProductPrice.objects.create(
            product=self.prod_chicken_3tray,
            packaging_unit=self.tray_unit,
            selling_price=Decimal("15.00"),
        )
        ProductPrice.objects.create(
            product=self.prod_jazeera_3tray,
            packaging_unit=self.tray_unit,
            selling_price=Decimal("18.00"),
        )

        self.customer = Customer.objects.create(
            customer_code="CUST-WF-01",
            name="Sunrise Mart LLC",
            phone="+971501112233",
            area="Deira",
            assigned_salesman=self.salesman,
        )

    def _auth_client(self, user):
        client = APIClient()
        token = str(RefreshToken.for_user(user).access_token)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return client

    def _receive_raw(self, client, *, supplier, country, quantity, eggs_per_unit, batch_reference, idempotency_key=None):
        payload = {
            "warehouse_id": str(self.warehouse.id),
            "country_id": str(country.id),
            "supplier_id": str(supplier.id),
            "packaging_unit_id": str(self.orig_carton.id),
            "carton_quantity": quantity,
            "eggs_per_carton": eggs_per_unit,
            "batch_reference": batch_reference,
            "receipt_date": str(timezone.localdate()),
        }
        if idempotency_key:
            payload["idempotency_key"] = idempotency_key
        return client.post("/api/v1/origin/receipts/", payload, format="json")

    def test_01_raw_receive_optional_grade_duplicate_and_idempotency(self):
        wh_client = self._auth_client(self.wh_user)
        sales_client = self._auth_client(self.salesman)

        # Salesman forbidden to receive raw stock
        res_forbidden = self._receive_raw(
            sales_client,
            supplier=self.sup_in,
            country=self.country_in,
            quantity=10,
            eggs_per_unit=360,
            batch_reference="IN-DENY-01",
        )
        self.assertEqual(res_forbidden.status_code, status.HTTP_403_FORBIDDEN)

        # Warehouse manager receives 5 cartons x 360 eggs = 1800 eggs without egg_grade/brand_product
        res1 = self._receive_raw(
            wh_client,
            supplier=self.sup_in,
            country=self.country_in,
            quantity=5,
            eggs_per_unit=360,
            batch_reference="RAW-IN-001",
            idempotency_key="idem-raw-001",
        )
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED, res1.data)
        self.assertEqual(res1.data["base_quantity"], 1800)
        self.assertEqual(res1.data["remaining_eggs"], 1800)
        self.assertEqual(res1.data["consumed_eggs"], 0)
        self.assertIsNone(res1.data["egg_grade"])

        # Same idempotency_key returns existing receipt without double-counting
        res_dup_idem = self._receive_raw(
            wh_client,
            supplier=self.sup_in,
            country=self.country_in,
            quantity=5,
            eggs_per_unit=360,
            batch_reference="RAW-IN-001",
            idempotency_key="idem-raw-001",
        )
        self.assertEqual(res_dup_idem.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_dup_idem.data["id"], res1.data["id"])
        self.assertEqual(OriginStockReceipt.objects.count(), 1)

        # Different idempotency_key with same supplier + batch_reference is blocked
        res_dup_batch = self._receive_raw(
            wh_client,
            supplier=self.sup_in,
            country=self.country_in,
            quantity=3,
            eggs_per_unit=360,
            batch_reference="RAW-IN-001",
            idempotency_key="idem-raw-002",
        )
        self.assertEqual(res_dup_batch.status_code, status.HTTP_400_BAD_REQUEST)

        # Raw Egg Stock balances endpoint check
        bal_res = wh_client.get("/api/v1/origin/balances/")
        self.assertEqual(bal_res.status_code, status.HTTP_200_OK)
        self.assertEqual(bal_res.data["summary"]["total_current_eggs"], 1800)
        self.assertEqual(bal_res.data["summary"]["total_consumed_eggs"], 0)
        self.assertEqual(len(bal_res.data["raw_batches"]), 1)
        self.assertEqual(bal_res.data["raw_batches"][0]["id"], res1.data["id"])
        self.assertEqual(bal_res.data["raw_batches"][0]["receipt_id"], res1.data["id"])
        self.assertEqual(bal_res.data["raw_batches"][0]["batch_reference"], "RAW-IN-001")
        self.assertEqual(bal_res.data["raw_batches"][0]["remaining_eggs"], 1800)

    def test_02_full_connected_flow_multi_batch_production_van_sales_reports(self):
        wh_client = self._auth_client(self.wh_user)
        owner_client = self._auth_client(self.owner)
        sales_client = self._auth_client(self.salesman)

        # 1. Receive raw eggs from India (10 cartons * 360 = 3600 eggs) & Turkey (5 cartons * 360 = 1800 eggs)
        r_in = self._receive_raw(
            wh_client,
            supplier=self.sup_in,
            country=self.country_in,
            quantity=10,
            eggs_per_unit=360,
            batch_reference="BATCH-IN-100",
        )
        r_tr = self._receive_raw(
            wh_client,
            supplier=self.sup_tr,
            country=self.country_tr,
            quantity=5,
            eggs_per_unit=360,
            batch_reference="BATCH-TR-200",
        )
        self.assertEqual(r_in.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_tr.status_code, status.HTTP_201_CREATED)
        rec_in_id = r_in.data["id"]
        rec_tr_id = r_tr.data["id"]

        # 2. Multi-batch Production: Produce 30 packs of Chicken 3 Tray (30 * 90 = 2700 eggs required)
        #    Take 1800 eggs (20 packs) from India & 900 eggs (10 packs) from Turkey
        #    Must fail if allocation sum != total_eggs_required or overdraws raw batch
        bad_alloc = wh_client.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.prod_chicken_3tray.id),
                "quantity_produced": 30,
                "allocations": [
                    {"source_receipt_id": rec_in_id, "eggs_consumed": 1800},
                    {"source_receipt_id": rec_tr_id, "eggs_consumed": 500},  # sum = 2300 != 2700
                ],
            },
            format="json",
        )
        self.assertEqual(bad_alloc.status_code, status.HTTP_400_BAD_REQUEST)

        over_draw = wh_client.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.prod_chicken_3tray.id),
                "quantity_produced": 30,
                "allocations": [
                    {"source_receipt_id": rec_in_id, "eggs_consumed": 800},
                    {"source_receipt_id": rec_tr_id, "eggs_consumed": 1900},  # TR only has 1800
                ],
            },
            format="json",
        )
        self.assertEqual(over_draw.status_code, status.HTTP_400_BAD_REQUEST)

        prod_res = wh_client.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.prod_chicken_3tray.id),
                "quantity_produced": 30,
                "idempotency_key": "idem-prod-001",
                "allocations": [
                    {"source_receipt_id": rec_in_id, "eggs_consumed": 1800},
                    {"source_receipt_id": rec_tr_id, "eggs_consumed": 900},
                ],
            },
            format="json",
        )
        self.assertEqual(prod_res.status_code, status.HTTP_201_CREATED, prod_res.data)
        self.assertEqual(prod_res.data["total_eggs_required"], 2700)
        self.assertEqual(prod_res.data["eggs_per_pack"], 90)
        self.assertEqual(len(prod_res.data["consumptions"]), 2)
        self.assertEqual(len(prod_res.data["finished_batches"]), 2)

        # Idempotent retry returns same production without double-deducting
        prod_retry = wh_client.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.prod_chicken_3tray.id),
                "quantity_produced": 30,
                "idempotency_key": "idem-prod-001",
                "allocations": [
                    {"source_receipt_id": rec_in_id, "eggs_consumed": 1800},
                    {"source_receipt_id": rec_tr_id, "eggs_consumed": 900},
                ],
            },
            format="json",
        )
        self.assertEqual(prod_retry.status_code, status.HTTP_201_CREATED)
        self.assertEqual(prod_retry.data["id"], prod_res.data["id"])
        self.assertEqual(ProductionBatch.objects.count(), 1)

        # Verify raw balances updated: India = 3600 - 1800 = 1800, Turkey = 1800 - 900 = 900
        raw_bals = wh_client.get("/api/v1/origin/balances/").data
        by_ref = {r["batch_reference"]: r for r in raw_bals["raw_batches"]}
        self.assertEqual(by_ref["BATCH-IN-100"]["consumed_eggs"], 1800)
        self.assertEqual(by_ref["BATCH-IN-100"]["remaining_eggs"], 1800)
        self.assertEqual(by_ref["BATCH-TR-200"]["consumed_eggs"], 900)
        self.assertEqual(by_ref["BATCH-TR-200"]["remaining_eggs"], 900)

        # Verify warehouse stock separates the 2 origins/suppliers even for the same product!
        wh_bal = [
            row
            for row in wh_client.get("/api/v1/inventory/balances/warehouse/").data
            if row["balance_eggs"] > 0
        ]
        self.assertEqual(len(wh_bal), 1)
        batches = wh_bal[0]["batches"]
        self.assertEqual(len(batches), 2)
        by_country = {b["country_of_origin_name"]: b for b in batches}
        self.assertEqual(by_country["India"]["balance_eggs"], 1800)
        self.assertEqual(by_country["India"]["origin_supplier_name"], "Deccan Layer Farms")
        self.assertEqual(by_country["Turkey"]["balance_eggs"], 900)
        self.assertEqual(by_country["Turkey"]["origin_supplier_name"], "Anatolia Eggs Co")

        batch_in_id = by_country["India"]["batch_id"]
        batch_tr_id = by_country["Turkey"]["batch_id"]

        # 3. Van Allocation: Transfer without batch_id when 2 batches exist MUST fail
        res_ambig = wh_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.prod_chicken_3tray.id),
                "packaging_unit_id": str(self.tray_unit.id),
                "quantity": 10,
            },
            format="json",
        )
        self.assertEqual(res_ambig.status_code, status.HTTP_400_BAD_REQUEST)

        # Multi-line Van Allocation: 30 trays (900 eggs) from India batch + 15 trays (450 eggs) from Turkey batch
        van_alloc = wh_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "idempotency_key": "idem-van-alloc-1",
                "items": [
                    {
                        "product_id": str(self.prod_chicken_3tray.id),
                        "batch_id": batch_in_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "quantity": 30,  # 900 eggs
                    },
                    {
                        "product_id": str(self.prod_chicken_3tray.id),
                        "batch_id": batch_tr_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "quantity": 15,  # 450 eggs
                    },
                ],
            },
            format="json",
        )
        self.assertEqual(van_alloc.status_code, status.HTTP_201_CREATED, van_alloc.data)

        # Verify warehouse remaining = 900 IN + 450 TR; van balance = 900 IN + 450 TR
        van_bal = sales_client.get("/api/v1/inventory/balances/salesman/").data
        van_batches = {b["batch_id"]: b for b in van_bal[0]["batches"]}
        self.assertEqual(van_batches[batch_in_id]["balance_eggs"], 900)
        self.assertEqual(van_batches[batch_tr_id]["balance_eggs"], 450)

        # Over-allocation from warehouse India batch (> 900 eggs remaining) MUST fail
        res_over_alloc = wh_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.prod_chicken_3tray.id),
                "batch_id": batch_in_id,
                "packaging_unit_id": str(self.tray_unit.id),
                "quantity": 31,  # 930 > 900
            },
            format="json",
        )
        self.assertEqual(res_over_alloc.status_code, status.HTTP_400_BAD_REQUEST)

        # 4. Direct Sale by Salesman from exact van batch (India batch, 10 trays = 300 eggs)
        #    Ambiguous sale without batch_id when 2 van batches exist MUST fail
        sale_ambig = sales_client.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": InvoicePaymentMode.CASH,
                "items": [
                    {
                        "product_id": str(self.prod_chicken_3tray.id),
                        "packaging_unit_id": str(self.tray_unit.id),
                        "quantity": 5,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(sale_ambig.status_code, status.HTTP_400_BAD_REQUEST)

        sale_res = sales_client.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": InvoicePaymentMode.CASH,
                "amount_paid": "150.00",
                "items": [
                    {
                        "product_id": str(self.prod_chicken_3tray.id),
                        "batch_id": batch_in_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "quantity": 10,  # 300 eggs @ 15.00 = 150.00 AED
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(sale_res.status_code, status.HTTP_201_CREATED, sale_res.data)
        inv_items = sale_res.data["invoice"]["items"]
        self.assertEqual(len(inv_items), 1)
        self.assertEqual(str(inv_items[0]["stock_batch"]), batch_in_id)
        self.assertEqual(inv_items[0]["source_supplier_name"], "Deccan Layer Farms")
        self.assertEqual(inv_items[0]["country_of_origin_name"], "India")
        self.assertTrue(inv_items[0]["production_batch_number"].startswith("PRD-"))

        # Remaining van India batch = 900 - 300 = 600 eggs
        van_bal_after = sales_client.get("/api/v1/inventory/balances/salesman/").data
        van_after_map = {b["batch_id"]: b for b in van_bal_after[0]["batches"]}
        self.assertEqual(van_after_map[batch_in_id]["balance_eggs"], 600)
        self.assertEqual(van_after_map[batch_tr_id]["balance_eggs"], 450)

        # 5. Connected Reports JSON & all 8 CSV exports
        # Salesman forbidden from reports
        self.assertEqual(sales_client.get("/api/v1/inventory/reports/").status_code, status.HTTP_403_FORBIDDEN)

        rep_res = owner_client.get("/api/v1/inventory/reports/")
        self.assertEqual(rep_res.status_code, status.HTTP_200_OK)
        rep = rep_res.data
        self.assertEqual(len(rep["supplier_purchases"]), 2)
        self.assertEqual(len(rep["country_raw_stock"]), 2)
        self.assertEqual(len(rep["production_consumption"]), 1)
        fp_chicken = [
            r for r in rep["finished_products_available"] if r["product_id"] == str(self.prod_chicken_3tray.id)
        ][0]
        self.assertEqual(fp_chicken["warehouse_eggs"], 1350)
        self.assertEqual(fp_chicken["van_eggs"], 1050)
        self.assertEqual(len(rep["warehouse_stock"]), 2)
        self.assertEqual(len(rep["van_stock"]), 2)
        self.assertTrue(any(r["sold_eggs"] == 300 and r["source_supplier_name"] == "Deccan Layer Farms" for r in rep["sales_and_remaining"]))
        self.assertGreaterEqual(len(rep["batch_history"]), 6)

        for csv_type in [
            "supplier-purchases",
            "country-raw-stock",
            "production-consumption",
            "finished-products",
            "warehouse-stock",
            "van-stock",
            "sales-and-remaining",
            "batch-history",
        ]:
            csv_res = owner_client.get(f"/api/v1/inventory/reports/?export=csv&report_type={csv_type}")
            self.assertEqual(csv_res.status_code, status.HTTP_200_OK, csv_type)
            self.assertIn("text/csv", csv_res["Content-Type"])

    def test_03_reversals_and_immutable_ledger_safeguards(self):
        wh_client = self._auth_client(self.wh_user)
        owner_client = self._auth_client(self.owner)
        sales_client = self._auth_client(self.salesman)

        # Receive 2 cartons (720 eggs) -> Produce 5 packs of Chicken 3 Tray (450 eggs)
        rec = self._receive_raw(
            wh_client,
            supplier=self.sup_in,
            country=self.country_in,
            quantity=2,
            eggs_per_unit=360,
            batch_reference="REV-IN-001",
        ).data

        # Once unconsumed, reversing works & frees batch_reference
        unconsumed_rec = self._receive_raw(
            wh_client,
            supplier=self.sup_in,
            country=self.country_in,
            quantity=1,
            eggs_per_unit=360,
            batch_reference="REV-TEMP-002",
        ).data
        rev_ok = owner_client.post(
            f"/api/v1/origin/receipts/{unconsumed_rec['id']}/reverse/",
            {"reason": "Wrong batch reference entered"},
            format="json",
        )
        self.assertEqual(rev_ok.status_code, status.HTTP_200_OK, rev_ok.data)

        # Produce from REV-IN-001
        prod = wh_client.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.prod_chicken_3tray.id),
                "quantity_produced": 5,  # 450 eggs
                "allocations": [{"source_receipt_id": rec["id"], "eggs_consumed": 450}],
            },
            format="json",
        ).data
        batch_id = prod["finished_batches"][0]["id"]

        # Consumed raw receipt CANNOT be reversed or edited
        rev_consumed = owner_client.post(
            f"/api/v1/origin/receipts/{rec['id']}/reverse/",
            {"reason": "Attempt reverse consumed receipt"},
            format="json",
        )
        self.assertEqual(rev_consumed.status_code, status.HTTP_400_BAD_REQUEST)

        # Transfer 2 trays (60 eggs) to van
        tr_res = wh_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.prod_chicken_3tray.id),
                "batch_id": batch_id,
                "packaging_unit_id": str(self.tray_unit.id),
                "quantity": 2,
            },
            format="json",
        )
        self.assertEqual(tr_res.status_code, status.HTTP_201_CREATED)
        transfer_mov_id = tr_res.data["id"]

        # Cannot reverse production while van stock is still issued out
        rev_prod_blocked = owner_client.post(
            f"/api/v1/inventory/productions/{prod['id']}/reverse/",
            {"reason": "Should fail while batch is in van"},
            format="json",
        )
        self.assertEqual(rev_prod_blocked.status_code, status.HTTP_400_BAD_REQUEST)

        # Salesman cannot reverse movement (403)
        self.assertEqual(
            sales_client.post(f"/api/v1/movements/{transfer_mov_id}/reverse/", {"reason": "no"}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Owner reverses van transfer movement -> restores warehouse batch to 450 & van to 0 without deleting
        rev_mov = owner_client.post(
            f"/api/v1/movements/{transfer_mov_id}/reverse/",
            {"reason": "Loaded onto wrong van"},
            format="json",
        )
        self.assertEqual(rev_mov.status_code, status.HTTP_201_CREATED, rev_mov.data)
        self.assertTrue(StockMovement.objects.get(id=transfer_mov_id).is_reversed)
        wh_loc = StockLocation.objects.get(warehouse=self.warehouse)
        van_loc = StockLocation.objects.get(salesman=self.salesman)
        self.assertEqual(get_available_stock(wh_loc, self.prod_chicken_3tray), 450)
        self.assertEqual(get_available_stock(van_loc, self.prod_chicken_3tray), 0)

        # Now reverse production -> restores raw batch REV-IN-001 back to 720 remaining & warehouse to 0
        rev_prod_ok = owner_client.post(
            f"/api/v1/inventory/productions/{prod['id']}/reverse/",
            {"reason": "Mistake in product selection"},
            format="json",
        )
        self.assertEqual(rev_prod_ok.status_code, status.HTTP_200_OK, rev_prod_ok.data)
        self.assertEqual(rev_prod_ok.data["status"], ProductionStatus.REVERSED)
        self.assertEqual(get_available_stock(wh_loc, self.prod_chicken_3tray), 0)
        rec_refreshed = OriginStockReceipt.objects.get(id=rec["id"])
        self.assertEqual(rec_refreshed.consumed_eggs, 0)
        self.assertEqual(rec_refreshed.remaining_eggs, 720)

    def test_04_order_delivery_manual_invoice_and_daily_closing(self):
        wh_client = self._auth_client(self.wh_user)
        owner_client = self._auth_client(self.owner)
        sales_client = self._auth_client(self.salesman)

        rec = self._receive_raw(
            wh_client,
            supplier=self.sup_tr,
            country=self.country_tr,
            quantity=3,
            eggs_per_unit=360,  # 1080 eggs
            batch_reference="BATCH-TR-CLOSING",
        ).data
        prod = wh_client.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.prod_chicken_3tray.id),
                "quantity_produced": 12,  # 1080 eggs
                "allocations": [{"source_receipt_id": rec["id"], "eggs_consumed": 1080}],
            },
            format="json",
        ).data
        batch_id = prod["finished_batches"][0]["id"]

        # Issue 20 trays (600 eggs) to van
        tr = wh_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.prod_chicken_3tray.id),
                "batch_id": batch_id,
                "packaging_unit_id": str(self.tray_unit.id),
                "quantity": 20,
            },
            format="json",
        )
        self.assertEqual(tr.status_code, status.HTTP_201_CREATED)

        # Manual Invoice deducting exact van batch (2 trays = 60 eggs)
        man_inv = owner_client.post(
            "/api/v1/invoices/",
            {
                "customer_id": str(self.customer.id),
                "salesman_id": str(self.salesman.id),
                "invoice_number": "MAN-WF-0001",
                "invoice_date": str(timezone.localdate()),
                "manual_entry_reason": "Field manual receipt",
                "stock_treatment": "DEDUCT_NOW",
                "payment_mode": InvoicePaymentMode.CASH,
                "items": [
                    {
                        "product_id": str(self.prod_chicken_3tray.id),
                        "batch_id": batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "quantity": 2,
                        "unit_price": "15.00",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(man_inv.status_code, status.HTTP_201_CREATED, man_inv.data)
        self.assertEqual(man_inv.data["items"][0]["source_supplier_name"], "Anatolia Eggs Co")
        self.assertEqual(man_inv.data["items"][0]["country_of_origin_name"], "Turkey")
        self.assertEqual(str(man_inv.data["items"][0]["stock_batch"]), batch_id)

        # Sales Order -> Approve -> Deliver deducting exact batch (3 trays = 90 eggs)
        order_res = sales_client.post(
            "/api/v1/orders/",
            {
                "customer_id": str(self.customer.id),
                "items": [
                    {
                        "product_id": str(self.prod_chicken_3tray.id),
                        "batch_id": batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "quantity": 3,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(order_res.status_code, status.HTTP_201_CREATED, order_res.data)
        order_id = order_res.data["id"]
        so_item_id = order_res.data["items"][0]["id"]

        self.assertEqual(
            owner_client.post(f"/api/v1/orders/{order_id}/approve/", {}, format="json").status_code,
            status.HTTP_200_OK,
        )
        deliv_res = sales_client.post(
            f"/api/v1/orders/{order_id}/deliver/",
            {
                "items": [
                    {
                        "order_item_id": so_item_id,
                        "batch_id": batch_id,
                        "quantity_delivered": 3,
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(deliv_res.status_code, status.HTTP_201_CREATED, deliv_res.data)
        self.assertEqual(
            deliv_res.data["invoice"]["items"][0]["source_supplier_name"],
            "Anatolia Eggs Co",
        )
        self.assertEqual(
            deliv_res.data["invoice"]["items"][0]["country_of_origin_name"],
            "Turkey",
        )
        self.assertEqual(
            str(deliv_res.data["invoice"]["items"][0]["stock_batch"]),
            batch_id,
        )

        # Van balance should now be 600 - 60 - 90 = 450 eggs
        van_loc = StockLocation.objects.get(salesman=self.salesman)
        self.assertEqual(get_available_stock(van_loc, self.prod_chicken_3tray, StockBatch.objects.get(id=batch_id)), 450)

        # Daily closing still computes cleanly
        dc_res = sales_client.post(
            "/api/v1/daily-closings/",
            {"closing_date": str(timezone.localdate())},
            format="json",
        )
        self.assertEqual(dc_res.status_code, status.HTTP_201_CREATED, dc_res.data)
        self.assertEqual(dc_res.data["status"], "DRAFT")

