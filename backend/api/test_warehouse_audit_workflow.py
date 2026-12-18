"""
Final Functional Audit Tests for Simplified Jadeed CRM Warehouse Workflow.

Uses isolated Django TestCase records (never touches production data) and
actual packaging conversion rules (Tray=30, 3-Tray=90, Carton=360).
"""

from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    CountryOfOrigin,
    OriginPackagingUnit,
    OriginSupplier,
    PackagingUnit,
    PackagingUnitType,
    Product,
    StockBatch,
    Supplier,
    SupplierType,
    User,
    UserRole,
    Warehouse,
)


class WarehouseFinalAuditTests(TestCase):
    def setUp(self):
        self.wh_user = User.objects.create_user(
            email="wh_audit@jadeed.test",
            password="Password123!",
            first_name="Warehouse",
            last_name="Auditor",
            role=UserRole.WAREHOUSE,
        )
        self.salesman = User.objects.create_user(
            email="van_audit@jadeed.test",
            password="Password123!",
            first_name="Tariq",
            last_name="Van",
            role=UserRole.SALESMAN,
        )

        self.warehouse = Warehouse.objects.create(name="Audit Central Depot", location="Al Aweer")
        self.tray_unit = PackagingUnit.objects.create(name=PackagingUnitType.TRAY, eggs_per_unit=30)
        self.carton_unit = PackagingUnit.objects.create(name=PackagingUnitType.CARTON, eggs_per_unit=360)

        self.orig_carton, _ = OriginPackagingUnit.objects.get_or_create(
            name="CARTON", defaults={"eggs_per_unit": 360, "sort_order": 1}
        )

        self.country_in = CountryOfOrigin.objects.create(name="India", code="IN", created_by=self.wh_user)
        self.country_uae = CountryOfOrigin.objects.create(name="UAE", code="AE", created_by=self.wh_user)

        self.ap_sup_in = Supplier.objects.create(
            supplier_code="SUP-AUD-IN",
            name="Indian Poultry Farms",
            phone="+919800000001",
            supplier_type=SupplierType.CREDIT,
        )
        self.ap_sup_uae = Supplier.objects.create(
            supplier_code="SUP-AUD-AE",
            name="UAE Emirates Farms",
            phone="+971500000002",
            supplier_type=SupplierType.CREDIT,
        )

        self.sup_in = OriginSupplier.objects.create(
            country=self.country_in,
            linked_supplier=self.ap_sup_in,
            name="Indian Poultry Farms",
            created_by=self.wh_user,
        )
        self.sup_uae = OriginSupplier.objects.create(
            country=self.country_uae,
            linked_supplier=self.ap_sup_uae,
            name="UAE Emirates Farms",
            created_by=self.wh_user,
        )

        # Product 1: 3-Tray Pack (90 eggs/pack) - non-360 pack size
        self.prod_in_3tray = Product.objects.create(
            product_code="AUD-IN-3T",
            name="White Eggs 3-Tray",
            egg_type="WHITE",
            size="MEDIUM",
            brand="Jadeed",
            default_packaging_unit=self.tray_unit,
            eggs_per_pack=90,
        )
        # Product 2: Carton Pack (360 eggs/pack)
        self.prod_uae_carton = Product.objects.create(
            product_code="AUD-AE-CTN",
            name="UAE Brown Carton",
            egg_type="BROWN",
            size="LARGE",
            brand="Jadeed",
            default_packaging_unit=self.carton_unit,
            eggs_per_pack=360,
        )

        self.client = APIClient()
        token = RefreshToken.for_user(self.wh_user).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(token)}")

    def test_complete_13_step_warehouse_workflow(self):
        today = str(timezone.localdate())

        # 1. Receive 1 Indian-origin carton (360 eggs) from Indian supplier
        res_in = self.client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.warehouse.id),
                "country_id": str(self.country_in.id),
                "supplier_id": str(self.sup_in.id),
                "batch_reference": "AUDIT-IN-01",
                "packaging_unit_id": str(self.orig_carton.id),
                "eggs_per_unit": 360,
                "quantity": 1,
                "receipt_date": today,
                "idempotency_key": "audit-rec-in-1",
            },
            format="json",
        )
        self.assertEqual(res_in.status_code, status.HTTP_201_CREATED, res_in.data)
        in_receipt_id = res_in.data["id"]
        self.assertEqual(res_in.data["base_quantity"], 360)

        # 2. Receive 1 UAE-origin carton (360 eggs) from UAE supplier
        res_uae = self.client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.warehouse.id),
                "country_id": str(self.country_uae.id),
                "supplier_id": str(self.sup_uae.id),
                "batch_reference": "AUDIT-AE-01",
                "packaging_unit_id": str(self.orig_carton.id),
                "eggs_per_unit": 360,
                "quantity": 1,
                "receipt_date": today,
                "idempotency_key": "audit-rec-uae-1",
            },
            format="json",
        )
        self.assertEqual(res_uae.status_code, status.HTTP_201_CREATED, res_uae.data)
        uae_receipt_id = res_uae.data["id"]
        self.assertEqual(res_uae.data["base_quantity"], 360)

        # 3. Convert the Indian batch into White Eggs 3-Tray (4 packs * 90 eggs = 360 eggs)
        prod_in_res = self.client.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.prod_in_3tray.id),
                "quantity_produced": 4,
                "eggs_per_pack": 90,
                "production_date": today,
                "idempotency_key": "audit-prod-in-1",
                "allocations": [{"source_receipt_id": in_receipt_id, "eggs_consumed": 360}],
            },
            format="json",
        )
        self.assertEqual(prod_in_res.status_code, status.HTTP_201_CREATED, prod_in_res.data)
        self.assertEqual(prod_in_res.data["total_eggs_required"], 360)

        # 4. Verify ONLY Indian origin stock decreases (UAE remains 360 eggs)
        bal_after_in = self.client.get("/api/v1/origin/balances/").data
        in_row = next(r for r in bal_after_in["raw_batches"] if r["receipt_id"] == in_receipt_id)
        uae_row = next(r for r in bal_after_in["raw_batches"] if r["receipt_id"] == uae_receipt_id)
        self.assertEqual(in_row["remaining_eggs"], 0)
        self.assertEqual(in_row["consumed_eggs"], 360)
        self.assertEqual(uae_row["remaining_eggs"], 360)
        self.assertEqual(uae_row["consumed_eggs"], 0)

        # 5. Convert the UAE batch into UAE Brown Carton (1 pack * 360 eggs = 360 eggs)
        prod_uae_res = self.client.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.prod_uae_carton.id),
                "quantity_produced": 1,
                "eggs_per_pack": 360,
                "production_date": today,
                "idempotency_key": "audit-prod-uae-1",
                "allocations": [{"source_receipt_id": uae_receipt_id, "eggs_consumed": 360}],
            },
            format="json",
        )
        self.assertEqual(prod_uae_res.status_code, status.HTTP_201_CREATED, prod_uae_res.data)

        # 6. Verify UAE origin stock also decreases to 0
        bal_after_uae = self.client.get("/api/v1/origin/balances/").data
        uae_row_2 = next(r for r in bal_after_uae["raw_batches"] if r["receipt_id"] == uae_receipt_id)
        self.assertEqual(uae_row_2["remaining_eggs"], 0)
        self.assertEqual(uae_row_2["consumed_eggs"], 360)

        # 7. Verify finished products appear correctly in Sales Warehouse
        wh_bal = self.client.get(
            "/api/v1/inventory/balances/warehouse/", {"warehouse_id": str(self.warehouse.id)}
        ).data
        p_in = next(b for b in wh_bal if b["product_id"] == str(self.prod_in_3tray.id))
        p_uae = next(b for b in wh_bal if b["product_id"] == str(self.prod_uae_carton.id))
        self.assertEqual(p_in["balance_eggs"], 360)
        self.assertEqual(p_uae["balance_eggs"], 360)
        self.assertEqual(p_in["batches"][0]["country_of_origin_name"], "India")
        self.assertEqual(p_uae["batches"][0]["country_of_origin_name"], "UAE")

        # Prepare 12 cartons of UAE Brown Carton for 10-carton Van Allocation test
        res_uae_bulk = self.client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.warehouse.id),
                "country_id": str(self.country_uae.id),
                "supplier_id": str(self.sup_uae.id),
                "batch_reference": "AUDIT-AE-BULK",
                "packaging_unit_id": str(self.orig_carton.id),
                "eggs_per_unit": 360,
                "quantity": 12,
                "receipt_date": today,
                "idempotency_key": "audit-rec-uae-bulk",
            },
            format="json",
        )
        self.assertEqual(res_uae_bulk.status_code, status.HTTP_201_CREATED)
        bulk_prod_res = self.client.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.prod_uae_carton.id),
                "quantity_produced": 12,
                "eggs_per_pack": 360,
                "production_date": today,
                "idempotency_key": "audit-prod-uae-bulk",
                "allocations": [{"source_receipt_id": res_uae_bulk.data["id"], "eggs_consumed": 4320}],
            },
            format="json",
        )
        self.assertEqual(bulk_prod_res.status_code, status.HTTP_201_CREATED)
        bulk_batch_id = bulk_prod_res.data["finished_batches"][0]["id"]

        # 8. Issue 10 cartons (3,600 eggs) to selected van
        issue_payload = {
            "salesman_id": str(self.salesman.id),
            "warehouse_id": str(self.warehouse.id),
            "product_id": str(self.prod_uae_carton.id),
            "batch_id": bulk_batch_id,
            "quantity": 10,
            "packaging_unit_id": str(self.carton_unit.id),
            "transfer_date": today,
            "reference_number": "DISPATCH-AUDIT-10",
            "idempotency_key": "audit-van-issue-10",
        }
        issue_res = self.client.post("/api/v1/inventory/issue/", issue_payload, format="json")
        self.assertEqual(issue_res.status_code, status.HTTP_201_CREATED, issue_res.data)

        # 9. Verify warehouse stock decreases by exactly 10 cartons (13 total -> 3 remaining = 1080 eggs)
        self.assertEqual(issue_res.data["warehouse_balance"]["balance_eggs"], 1080)
        self.assertEqual(issue_res.data["warehouse_balance"]["cartons"], 3)

        # 10. Verify van stock increases by exactly 10 cartons (3,600 eggs)
        self.assertEqual(issue_res.data["van_balance"]["balance_eggs"], 3600)
        self.assertEqual(issue_res.data["van_balance"]["cartons"], 10)

        # 11. Test insufficient stock validation (try issuing 5 more cartons from bulk_batch which only has 2 left)
        insuff_res = self.client.post(
            "/api/v1/inventory/issue/",
            {
                **issue_payload,
                "quantity": 5,
                "idempotency_key": "audit-van-issue-insuff",
            },
            format="json",
        )
        self.assertEqual(insuff_res.status_code, status.HTTP_400_BAD_REQUEST)

        # 12. Test duplicate submission protection (re-submit same idempotency_key)
        dup_res = self.client.post("/api/v1/inventory/issue/", issue_payload, format="json")
        self.assertIn(dup_res.status_code, [status.HTTP_200_OK, status.HTTP_201_CREATED, status.HTTP_400_BAD_REQUEST])
        # Verify van balance did NOT double-increment (still exactly 3,600 eggs / 10 cartons)
        van_bal = self.client.get(
            "/api/v1/inventory/balances/salesman/", {"salesman_id": str(self.salesman.id)}
        ).data
        van_prod = next(b for b in van_bal if b["product_id"] == str(self.prod_uae_carton.id))
        self.assertEqual(van_prod["balance_eggs"], 3600)
        self.assertEqual(van_prod["cartons"], 10)

        # 13. Verify batch traceability from origin stock to finished stock and van allocation
        batch_obj = StockBatch.objects.select_related("country_of_origin", "origin_supplier").get(id=bulk_batch_id)
        self.assertEqual(batch_obj.country_of_origin.name, "UAE")
        self.assertEqual(batch_obj.origin_supplier.name, "UAE Emirates Farms")
        self.assertEqual(van_prod["batches"][0]["batch_id"], bulk_batch_id)
        self.assertEqual(van_prod["batches"][0]["country_of_origin_name"], "UAE")
        self.assertEqual(van_prod["batches"][0]["origin_supplier_name"], "UAE Emirates Farms")
