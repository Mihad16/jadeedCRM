"""
Automated Tests for Van GRV & Damaged Stock Return Verification and Approval Workflow.

Covers all 12 required scenarios using isolated TestCase records:
  1. Salesman submits good GRV and damaged stock (no stock movement yet).
  2. Warehouse verifies matching quantities (status -> PENDING_APPROVAL, no stock movement yet).
  3. Warehouse records a quantity difference (requires discrepancy_reason).
  4. Owner approves a matching return (good GRV -> warehouse, damaged -> quarantine).
  5. Owner approves a return with a documented discrepancy (uses verified quantities).
  6. Owner creates and approves a return directly (auto_approve=True).
  7. Damaged stock does not enter available warehouse stock.
  8. Good GRV stock enters warehouse stock exactly once.
  9. Duplicate submissions and repeated approvals do not duplicate stock movements.
 10. Unauthorized roles (SALESMAN, WAREHOUSE, ACCOUNTANT, MANAGER) cannot approve returns.
 11. Rejected returns do not change stock.
 12. Batch and origin traceability remain correct across return & damage movements.
"""

from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .inventory_service import get_location_balance
from .models import (
    CountryOfOrigin,
    DamageRecord,
    OriginPackagingUnit,
    OriginSupplier,
    PackagingUnit,
    PackagingUnitType,
    Product,
    StockBatch,
    StockLocation,
    StockMovement,
    User,
    UserRole,
    VanReturn,
    VanReturnStatus,
    Warehouse,
)


class VanReturnWorkflowTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner_vr@jadeed.test", password="Password123!", first_name="Owner", last_name="VR", role=UserRole.OWNER
        )
        self.manager = User.objects.create_user(
            email="mgr_vr@jadeed.test", password="Password123!", first_name="Mgr", last_name="VR", role=UserRole.MANAGER
        )
        self.warehouse_user = User.objects.create_user(
            email="wh_vr@jadeed.test", password="Password123!", first_name="WH", last_name="VR", role=UserRole.WAREHOUSE
        )
        self.accountant = User.objects.create_user(
            email="acc_vr@jadeed.test", password="Password123!", first_name="Acc", last_name="VR", role=UserRole.ACCOUNTANT
        )
        self.salesman = User.objects.create_user(
            email="sales_vr@jadeed.test", password="Password123!", first_name="Salim", last_name="Van", role=UserRole.SALESMAN
        )

        self.warehouse = Warehouse.objects.create(name="VR Central Depot", location="Al Aweer")
        self.tray_unit = PackagingUnit.objects.create(name=PackagingUnitType.TRAY, eggs_per_unit=30)
        self.orig_carton, _ = OriginPackagingUnit.objects.get_or_create(
            name="CARTON", defaults={"eggs_per_unit": 360, "sort_order": 1}
        )

        self.country_in = CountryOfOrigin.objects.create(name="India", code="IN", created_by=self.owner)
        self.sup_in = OriginSupplier.objects.create(country=self.country_in, name="Deccan Farms", created_by=self.owner)
        self.product = Product.objects.create(
            product_code="VR-EGG-30",
            name="White Eggs Tray",
            egg_type="WHITE",
            size="MEDIUM",
            brand="Jadeed",
            default_packaging_unit=self.tray_unit,
            eggs_per_pack=30,
        )

        # Seed warehouse via connected origin receipt -> production -> issue 10 trays (300 eggs) to van
        today = str(timezone.localdate())
        owner_client = self._client_for(self.owner)
        rec = owner_client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.warehouse.id),
                "country_id": str(self.country_in.id),
                "supplier_id": str(self.sup_in.id),
                "batch_reference": "VR-BATCH-IN-1",
                "packaging_unit_id": str(self.orig_carton.id),
                "eggs_per_unit": 360,
                "quantity": 1,
                "receipt_date": today,
                "idempotency_key": "vr-seed-rec-1",
            },
            format="json",
        )
        self.assertEqual(rec.status_code, status.HTTP_201_CREATED, rec.data)

        prod = owner_client.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.product.id),
                "quantity_produced": 12,
                "eggs_per_pack": 30,
                "production_date": today,
                "idempotency_key": "vr-seed-prod-1",
                "allocations": [{"source_receipt_id": rec.data["id"], "eggs_consumed": 360}],
            },
            format="json",
        )
        self.assertEqual(prod.status_code, status.HTTP_201_CREATED, prod.data)
        self.batch_id = prod.data["finished_batches"][0]["id"]
        self.batch = StockBatch.objects.get(id=self.batch_id)

        # Issue 10 trays (300 eggs) to salesman van (2 trays = 60 eggs stay in warehouse)
        issue = owner_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.product.id),
                "batch_id": self.batch_id,
                "quantity": 10,
                "packaging_unit_id": str(self.tray_unit.id),
                "transfer_date": today,
                "idempotency_key": "vr-seed-issue-1",
            },
            format="json",
        )
        self.assertEqual(issue.status_code, status.HTTP_201_CREATED, issue.data)

        self.wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        self.van_loc = StockLocation.get_salesman_location(self.salesman)
        self.dmg_loc = StockLocation.get_damaged_location()

    def _client_for(self, user):
        c = APIClient()
        token = RefreshToken.for_user(user).access_token
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {str(token)}")
        return c

    def test_1_to_4_and_7_to_12_full_matching_workflow(self):
        sales_client = self._client_for(self.salesman)
        wh_client = self._client_for(self.warehouse_user)
        acc_client = self._client_for(self.accountant)
        mgr_client = self._client_for(self.manager)
        owner_client = self._client_for(self.owner)

        # 1. Salesman submits 3 trays good GRV + 1 tray damaged (120 eggs total)
        payload = {
            "warehouse_id": str(self.warehouse.id),
            "idempotency_key": "vr-sub-1",
            "notes": "End of day return",
            "items": [
                {
                    "product_id": str(self.product.id),
                    "batch_id": self.batch_id,
                    "packaging_unit_id": str(self.tray_unit.id),
                    "reported_good_qty": 3,
                    "reported_damaged_qty": 1,
                }
            ],
        }
        sub = sales_client.post("/api/v1/van-returns/", payload, format="json")
        self.assertEqual(sub.status_code, status.HTTP_201_CREATED, sub.data)
        vr_id = sub.data["id"]
        item_id = sub.data["items"][0]["id"]
        self.assertEqual(sub.data["status"], VanReturnStatus.PENDING_VERIFICATION)

        # 9a. Duplicate submission returns same record
        dup_sub = sales_client.post("/api/v1/van-returns/", payload, format="json")
        self.assertEqual(dup_sub.data["id"], vr_id)
        self.assertEqual(VanReturn.objects.count(), 1)

        # Stock must NOT move before final approval
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 60)
        self.assertEqual(get_location_balance(self.van_loc, self.product, self.batch), 300)

    def _seed_second_product_and_batch(self):
        """Helper to create a second product & traceable batch in warehouse and issue to salesman."""
        today = str(timezone.localdate())
        owner_client = self._client_for(self.owner)
        prod2 = Product.objects.create(
            product_code="VR-BRN-30",
            name="Brown Eggs Tray",
            egg_type="BROWN",
            size="LARGE",
            brand="Jadeed",
            default_packaging_unit=self.tray_unit,
            eggs_per_pack=30,
        )
        rec2 = owner_client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.warehouse.id),
                "country_id": str(self.country_in.id),
                "supplier_id": str(self.sup_in.id),
                "batch_reference": "VR-BATCH-IN-2",
                "packaging_unit_id": str(self.orig_carton.id),
                "eggs_per_unit": 360,
                "quantity": 1,
                "receipt_date": today,
                "idempotency_key": "vr-seed-rec-2",
            },
            format="json",
        )
        self.assertEqual(rec2.status_code, status.HTTP_201_CREATED, rec2.data)
        p2 = owner_client.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(prod2.id),
                "quantity_produced": 12,
                "eggs_per_pack": 30,
                "production_date": today,
                "idempotency_key": "vr-seed-prod-2",
                "allocations": [{"source_receipt_id": rec2.data["id"], "eggs_consumed": 360}],
            },
            format="json",
        )
        self.assertEqual(p2.status_code, status.HTTP_201_CREATED, p2.data)
        b2_id = p2.data["finished_batches"][0]["id"]
        issue2 = owner_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(prod2.id),
                "batch_id": b2_id,
                "quantity": 6,
                "packaging_unit_id": str(self.tray_unit.id),
                "transfer_date": today,
                "idempotency_key": "vr-seed-issue-2",
            },
            format="json",
        )
        self.assertEqual(issue2.status_code, status.HTTP_201_CREATED, issue2.data)
        return prod2, StockBatch.objects.get(id=b2_id)

    def test_edge_1_and_2_reversal_blocked_when_full_or_partial_stock_consumed(self):
        """Edge 1 & 2: Reversal fails when all or part of returned stock has left warehouse."""
        owner_client = self._client_for(self.owner)
        salesman_b = User.objects.create_user(
            email="sales_b_rev@jadeed.test", password="Password123!", first_name="B", last_name="Van", role=UserRole.SALESMAN
        )
        today = str(timezone.localdate())

        # Direct approve 3 trays (90 eggs) Good GRV -> warehouse now has 60 + 90 = 150 eggs
        vr = owner_client.post(
            "/api/v1/van-returns/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "auto_approve": True,
                "idempotency_key": "vr-rev-guard-1",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 3,
                        "reported_damaged_qty": 0,
                    }
                ],
            },
            format="json",
        ).data

        # Transfer 3 trays (90 eggs) out to salesman_b -> warehouse has 60 eggs left (< 90 needed to reverse)
        owner_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(salesman_b.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.product.id),
                "batch_id": self.batch_id,
                "quantity": 3,
                "packaging_unit_id": str(self.tray_unit.id),
                "transfer_date": today,
                "idempotency_key": "vr-drain-partial",
            },
            format="json",
        )
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 60)

        # Partial availability (60 < 90): reversal must fail
        rev_partial = owner_client.post(
            f"/api/v1/van-returns/{vr['id']}/reverse/",
            {"reason": "Attempt partial reversal"},
            format="json",
        )
        self.assertEqual(rev_partial.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 60)
        vr_obj = VanReturn.objects.get(id=vr["id"])
        self.assertEqual(vr_obj.status, VanReturnStatus.APPROVED)
        self.assertTrue(vr_obj.audit_logs.filter(action="REVERSAL_REJECTED").exists())

        # Drain remaining 60 eggs -> 0 available in warehouse
        owner_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(salesman_b.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.product.id),
                "batch_id": self.batch_id,
                "quantity": 2,
                "packaging_unit_id": str(self.tray_unit.id),
                "transfer_date": today,
                "idempotency_key": "vr-drain-all",
            },
            format="json",
        )
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 0)

        rev_empty = owner_client.post(
            f"/api/v1/van-returns/{vr['id']}/reverse/",
            {"reason": "Attempt empty reversal"},
            format="json",
        )
        self.assertEqual(rev_empty.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 0)

    def test_edge_3_and_8_multi_item_return_and_atomic_reversal_failure(self):
        """Edge 3 & 8: Multi-item return works; if one batch is unavailable on reversal, entire reversal aborts."""
        owner_client = self._client_for(self.owner)
        prod2, batch2 = self._seed_second_product_and_batch()
        salesman_b = User.objects.create_user(
            email="sales_b_multi@jadeed.test", password="Password123!", first_name="B", last_name="Multi", role=UserRole.SALESMAN
        )
        today = str(timezone.localdate())

        # Multi-item return: 2 trays of product1/batch1 + 2 trays of prod2/batch2
        vr = owner_client.post(
            "/api/v1/van-returns/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "auto_approve": True,
                "idempotency_key": "vr-multi-1",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 2,
                        "reported_damaged_qty": 0,
                    },
                    {
                        "product_id": str(prod2.id),
                        "batch_id": str(batch2.id),
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 2,
                        "reported_damaged_qty": 0,
                    },
                ],
            },
            format="json",
        )
        self.assertEqual(vr.status_code, status.HTTP_201_CREATED, vr.data)
        self.assertEqual(len(vr.data["items"]), 2)
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 60 + 60)
        self.assertEqual(get_location_balance(self.wh_loc, prod2, batch2), 180 + 60)

        # Drain batch2 completely from warehouse so batch2 cannot be reversed (batch1 is still available)
        owner_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(salesman_b.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(prod2.id),
                "batch_id": str(batch2.id),
                "quantity": 8,
                "packaging_unit_id": str(self.tray_unit.id),
                "transfer_date": today,
                "idempotency_key": "vr-drain-b2",
            },
            format="json",
        )
        self.assertEqual(get_location_balance(self.wh_loc, prod2, batch2), 0)

        mv_before = StockMovement.objects.count()
        rev = owner_client.post(
            f"/api/v1/van-returns/{vr.data['id']}/reverse/",
            {"reason": "Atomic multi-item check"},
            format="json",
        )
        self.assertEqual(rev.status_code, status.HTTP_400_BAD_REQUEST)
        # Neither batch1 nor batch2 should have been reversed!
        self.assertEqual(StockMovement.objects.count(), mv_before)
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 120)
        self.assertEqual(VanReturn.objects.get(id=vr.data["id"]).status, VanReturnStatus.APPROVED)

    def test_edge_4_to_7_cross_salesman_isolation_and_invalid_reverify(self):
        """Edge 4, 5, 6, 7: Cross-salesman isolation + re-verifying APPROVED/REJECTED returns."""
        sales_a = self._client_for(self.salesman)
        salesman_b = User.objects.create_user(
            email="sales_b_iso@jadeed.test", password="Password123!", first_name="B", last_name="Iso", role=UserRole.SALESMAN
        )
        sales_b = self._client_for(salesman_b)
        wh_client = self._client_for(self.warehouse_user)
        owner_client = self._client_for(self.owner)

        sub = sales_a.post(
            "/api/v1/van-returns/",
            {
                "warehouse_id": str(self.warehouse.id),
                "idempotency_key": "vr-iso-1",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 1,
                        "reported_damaged_qty": 0,
                    }
                ],
            },
            format="json",
        )
        vr_id = sub.data["id"]
        item_id = sub.data["items"][0]["id"]

        # Edge 4 & 5: Salesman B cannot list, retrieve, verify, or approve Salesman A's return
        b_list_data = sales_b.get("/api/v1/van-returns/").data
        b_rows = b_list_data["results"] if isinstance(b_list_data, dict) else b_list_data
        self.assertEqual(len(b_rows), 0)
        self.assertEqual(sales_b.get(f"/api/v1/van-returns/{vr_id}/").status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            sales_b.post(
                f"/api/v1/van-returns/{vr_id}/verify/",
                {"items": [{"item_id": item_id, "verified_good_qty": 1, "verified_damaged_qty": 0}]},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(sales_b.post(f"/api/v1/van-returns/{vr_id}/approve/", {}, format="json").status_code, status.HTTP_403_FORBIDDEN)

        # Approve, then attempt re-verification -> 400
        owner_client.post(f"/api/v1/van-returns/{vr_id}/approve/", {}, format="json")
        reverify_app = wh_client.post(
            f"/api/v1/van-returns/{vr_id}/verify/",
            {"items": [{"item_id": item_id, "verified_good_qty": 1, "verified_damaged_qty": 0}]},
            format="json",
        )
        self.assertEqual(reverify_app.status_code, status.HTTP_400_BAD_REQUEST)

        # Create a second return, reject it, then attempt re-verification -> 400
        sub2 = sales_a.post(
            "/api/v1/van-returns/",
            {
                "warehouse_id": str(self.warehouse.id),
                "idempotency_key": "vr-iso-2",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 1,
                        "reported_damaged_qty": 0,
                    }
                ],
            },
            format="json",
        )
        vr2_id = sub2.data["id"]
        item2_id = sub2.data["items"][0]["id"]
        owner_client.post(f"/api/v1/van-returns/{vr2_id}/reject/", {"rejection_reason": "Not needed"}, format="json")
        reverify_rej = wh_client.post(
            f"/api/v1/van-returns/{vr2_id}/verify/",
            {"items": [{"item_id": item2_id, "verified_good_qty": 1, "verified_damaged_qty": 0}]},
            format="json",
        )
        self.assertEqual(reverify_rej.status_code, status.HTTP_400_BAD_REQUEST)

    def test_edge_9_to_12_direct_notes_repeated_reversal_and_daily_closing(self):
        """Edge 9, 10, 11, 12: Direct owner audit & no duplicate notes, repeated reversal, same-day closing reconciliation."""
        from .closing_service import get_daily_stock_reconciliation

        owner_client = self._client_for(self.owner)
        today = timezone.localdate()

        # Edge 9 & 12: Owner direct approval with notes -> notes appear once, both audit logs created
        res = owner_client.post(
            "/api/v1/van-returns/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "auto_approve": True,
                "notes": "Direct physical check",
                "idempotency_key": "vr-direct-notes-1",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 3,
                        "reported_damaged_qty": 1,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual(res.data["notes"], "Direct physical check")
        self.assertEqual(res.data["verified_by"], self.owner.id)
        self.assertEqual(res.data["approved_by"], self.owner.id)
        self.assertIsNotNone(res.data["verified_at"])
        self.assertIsNotNone(res.data["approved_at"])
        actions = {log["action"] for log in res.data["audit_logs"]}
        self.assertIn("VERIFIED_DIRECT", actions)
        self.assertIn("APPROVED", actions)

        # Daily closing before reversal: 300 issued, 90 returned, 30 damaged, closing = 180
        recon_before = get_daily_stock_reconciliation(self.salesman, today)
        self.assertEqual(recon_before["stock_issued"], 300)
        self.assertEqual(recon_before["stock_returned"], 90)
        self.assertEqual(recon_before["stock_damaged"], 30)
        self.assertEqual(recon_before["items"][0]["closing_stock"], 180)

        # Reverse the return on the same day
        rev1 = owner_client.post(
            f"/api/v1/van-returns/{res.data['id']}/reverse/",
            {"reason": "Wrong van selected"},
            format="json",
        )
        self.assertEqual(rev1.status_code, status.HTTP_200_OK, rev1.data)
        self.assertEqual(rev1.data["status"], VanReturnStatus.REVERSED)

        # Edge 10: Repeated reversal must be rejected and not duplicate movements
        mv_count = StockMovement.objects.count()
        rev2 = owner_client.post(
            f"/api/v1/van-returns/{res.data['id']}/reverse/",
            {"reason": "Duplicate reversal"},
            format="json",
        )
        self.assertEqual(rev2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(StockMovement.objects.count(), mv_count)

        # Edge 11: Same-day reversal reconciles cleanly in daily closing (300 issued, 0 returned, 0 damaged, closing = 300)
        recon_after = get_daily_stock_reconciliation(self.salesman, today)
        self.assertEqual(recon_after["stock_issued"], 300)
        self.assertEqual(recon_after["stock_returned"], 0)
        self.assertEqual(recon_after["stock_damaged"], 0)
        self.assertEqual(recon_after["items"][0]["closing_stock"], 300)

        # 10a. Unauthorized roles cannot approve even before/after verification
        for unauth_client in (sales_client, wh_client, acc_client, mgr_client):
            r = unauth_client.post(f"/api/v1/van-returns/{vr_id}/approve/", {}, format="json")
            self.assertEqual(r.status_code, status.HTTP_403_FORBIDDEN)

        # 2. Warehouse verifies matching quantities (3 good, 1 damaged)
        ver = wh_client.post(
            f"/api/v1/van-returns/{vr_id}/verify/",
            {
                "items": [
                    {
                        "item_id": item_id,
                        "verified_good_qty": 3,
                        "verified_damaged_qty": 1,
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(ver.status_code, status.HTTP_200_OK, ver.data)
        self.assertEqual(ver.data["status"], VanReturnStatus.PENDING_APPROVAL)
        # Still no stock movement before Owner approval
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 60)

        # 10b. Warehouse & Accountant still cannot give final approval
        self.assertEqual(wh_client.post(f"/api/v1/van-returns/{vr_id}/approve/", {}, format="json").status_code, 403)
        self.assertEqual(acc_client.post(f"/api/v1/van-returns/{vr_id}/approve/", {}, format="json").status_code, 403)

        # 4. Owner approves matching return
        app = owner_client.post(f"/api/v1/van-returns/{vr_id}/approve/", {}, format="json")
        self.assertEqual(app.status_code, status.HTTP_200_OK, app.data)
        self.assertEqual(app.data["status"], VanReturnStatus.APPROVED)

        # 7 & 8. Good GRV (90 eggs) enters warehouse once; Damaged (30 eggs) goes to quarantine, NOT warehouse
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 60 + 90)
        self.assertEqual(get_location_balance(self.dmg_loc, self.product, self.batch), 30)
        self.assertEqual(get_location_balance(self.van_loc, self.product, self.batch), 300 - 120)
        self.assertEqual(DamageRecord.objects.count(), 1)

        # 9b. Repeated approval is idempotent and does NOT duplicate stock movements
        mv_count_before = StockMovement.objects.count()
        app_repeat = owner_client.post(f"/api/v1/van-returns/{vr_id}/approve/", {}, format="json")
        self.assertEqual(app_repeat.status_code, status.HTTP_200_OK)
        self.assertEqual(StockMovement.objects.count(), mv_count_before)
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 150)

        # 12. Batch & origin traceability preserved on return & damage movements
        ret_item = VanReturn.objects.get(id=vr_id).items.first()
        self.assertEqual(ret_item.good_movement.batch_id, self.batch.id)
        self.assertEqual(ret_item.damaged_movement.batch_id, self.batch.id)
        self.assertEqual(ret_item.good_movement.batch.country_of_origin.name, "India")
        self.assertEqual(ret_item.good_movement.batch.origin_supplier.name, "Deccan Farms")

    def test_3_and_5_discrepancy_verification_and_owner_approval(self):
        sales_client = self._client_for(self.salesman)
        acc_client = self._client_for(self.accountant)
        owner_client = self._client_for(self.owner)

        sub = sales_client.post(
            "/api/v1/van-returns/",
            {
                "warehouse_id": str(self.warehouse.id),
                "idempotency_key": "vr-disc-1",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 3,
                        "reported_damaged_qty": 1,
                    }
                ],
            },
            format="json",
        )
        vr_id = sub.data["id"]
        item_id = sub.data["items"][0]["id"]

        # Discrepancy without reason must fail
        bad_ver = acc_client.post(
            f"/api/v1/van-returns/{vr_id}/verify/",
            {
                "items": [{"item_id": item_id, "verified_good_qty": 2, "verified_damaged_qty": 1}],
            },
            format="json",
        )
        self.assertEqual(bad_ver.status_code, status.HTTP_400_BAD_REQUEST)

        # Discrepancy WITH reason succeeds
        good_ver = acc_client.post(
            f"/api/v1/van-returns/{vr_id}/verify/",
            {
                "discrepancy_reason": "1 good tray missing during physical unload count",
                "items": [{"item_id": item_id, "verified_good_qty": 2, "verified_damaged_qty": 1}],
            },
            format="json",
        )
        self.assertEqual(good_ver.status_code, status.HTTP_200_OK, good_ver.data)
        self.assertTrue(good_ver.data["has_discrepancy"])
        self.assertEqual(good_ver.data["items"][0]["good_diff_qty"], -1)

        # Owner approves discrepancy return -> uses verified quantities (2 good = 60 eggs, 1 damaged = 30 eggs)
        app = owner_client.post(f"/api/v1/van-returns/{vr_id}/approve/", {}, format="json")
        self.assertEqual(app.status_code, status.HTTP_200_OK)
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 60 + 60)
        self.assertEqual(get_location_balance(self.dmg_loc, self.product, self.batch), 30)
        self.assertEqual(get_location_balance(self.van_loc, self.product, self.batch), 300 - 90)

    def test_6_owner_direct_create_and_approve(self):
        owner_client = self._client_for(self.owner)
        res = owner_client.post(
            "/api/v1/van-returns/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "auto_approve": True,
                "idempotency_key": "vr-owner-direct-1",
                "notes": "Owner checked van physically",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 2,
                        "reported_damaged_qty": 1,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual(res.data["status"], VanReturnStatus.APPROVED)
        self.assertTrue(res.data["is_direct_owner_entry"])
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 60 + 60)
        self.assertEqual(get_location_balance(self.dmg_loc, self.product, self.batch), 30)
        self.assertEqual(get_location_balance(self.van_loc, self.product, self.batch), 300 - 90)

    def test_11_rejected_return_does_not_change_stock(self):
        sales_client = self._client_for(self.salesman)
        owner_client = self._client_for(self.owner)

        sub = sales_client.post(
            "/api/v1/van-returns/",
            {
                "warehouse_id": str(self.warehouse.id),
                "idempotency_key": "vr-rej-1",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 2,
                        "reported_damaged_qty": 0,
                    }
                ],
            },
            format="json",
        )
        vr_id = sub.data["id"]
        rej = owner_client.post(
            f"/api/v1/van-returns/{vr_id}/reject/",
            {"rejection_reason": "Driver kept stock for tomorrow route"},
            format="json",
        )
        self.assertEqual(rej.status_code, status.HTTP_200_OK, rej.data)
        self.assertEqual(rej.data["status"], VanReturnStatus.REJECTED)
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 60)
        self.assertEqual(get_location_balance(self.van_loc, self.product, self.batch), 300)

    def _seed_second_product_and_batch(self):
        """Helper to create a second product & traceable batch in warehouse and issue to salesman."""
        today = str(timezone.localdate())
        owner_client = self._client_for(self.owner)
        prod2 = Product.objects.create(
            product_code="VR-BRN-30",
            name="Brown Eggs Tray",
            egg_type="BROWN",
            size="LARGE",
            brand="Jadeed",
            default_packaging_unit=self.tray_unit,
            eggs_per_pack=30,
        )
        rec2 = owner_client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.warehouse.id),
                "country_id": str(self.country_in.id),
                "supplier_id": str(self.sup_in.id),
                "batch_reference": "VR-BATCH-IN-2",
                "packaging_unit_id": str(self.orig_carton.id),
                "eggs_per_unit": 360,
                "quantity": 1,
                "receipt_date": today,
                "idempotency_key": "vr-seed-rec-2",
            },
            format="json",
        )
        self.assertEqual(rec2.status_code, status.HTTP_201_CREATED, rec2.data)
        p2 = owner_client.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(prod2.id),
                "quantity_produced": 12,
                "eggs_per_pack": 30,
                "production_date": today,
                "idempotency_key": "vr-seed-prod-2",
                "allocations": [{"source_receipt_id": rec2.data["id"], "eggs_consumed": 360}],
            },
            format="json",
        )
        self.assertEqual(p2.status_code, status.HTTP_201_CREATED, p2.data)
        b2_id = p2.data["finished_batches"][0]["id"]
        issue2 = owner_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(prod2.id),
                "batch_id": b2_id,
                "quantity": 6,
                "packaging_unit_id": str(self.tray_unit.id),
                "transfer_date": today,
                "idempotency_key": "vr-seed-issue-2",
            },
            format="json",
        )
        self.assertEqual(issue2.status_code, status.HTTP_201_CREATED, issue2.data)
        return prod2, StockBatch.objects.get(id=b2_id)

    def test_edge_1_and_2_reversal_blocked_when_full_or_partial_stock_consumed(self):
        """Edge 1 & 2: Reversal fails when all or part of returned stock has left warehouse."""
        owner_client = self._client_for(self.owner)
        salesman_b = User.objects.create_user(
            email="sales_b_rev@jadeed.test", password="Password123!", first_name="B", last_name="Van", role=UserRole.SALESMAN
        )
        today = str(timezone.localdate())

        # Direct approve 3 trays (90 eggs) Good GRV -> warehouse now has 60 + 90 = 150 eggs
        vr = owner_client.post(
            "/api/v1/van-returns/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "auto_approve": True,
                "idempotency_key": "vr-rev-guard-1",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 3,
                        "reported_damaged_qty": 0,
                    }
                ],
            },
            format="json",
        ).data

        # Transfer 3 trays (90 eggs) out to salesman_b -> warehouse has 60 eggs left (< 90 needed to reverse)
        owner_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(salesman_b.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.product.id),
                "batch_id": self.batch_id,
                "quantity": 3,
                "packaging_unit_id": str(self.tray_unit.id),
                "transfer_date": today,
                "idempotency_key": "vr-drain-partial",
            },
            format="json",
        )
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 60)

        # Partial availability (60 < 90): reversal must fail
        rev_partial = owner_client.post(
            f"/api/v1/van-returns/{vr['id']}/reverse/",
            {"reason": "Attempt partial reversal"},
            format="json",
        )
        self.assertEqual(rev_partial.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 60)
        vr_obj = VanReturn.objects.get(id=vr["id"])
        self.assertEqual(vr_obj.status, VanReturnStatus.APPROVED)
        self.assertTrue(vr_obj.audit_logs.filter(action="REVERSAL_REJECTED").exists())

        # Drain remaining 60 eggs -> 0 available in warehouse
        owner_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(salesman_b.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.product.id),
                "batch_id": self.batch_id,
                "quantity": 2,
                "packaging_unit_id": str(self.tray_unit.id),
                "transfer_date": today,
                "idempotency_key": "vr-drain-all",
            },
            format="json",
        )
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 0)

        rev_empty = owner_client.post(
            f"/api/v1/van-returns/{vr['id']}/reverse/",
            {"reason": "Attempt empty reversal"},
            format="json",
        )
        self.assertEqual(rev_empty.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 0)

    def test_edge_3_and_8_multi_item_return_and_atomic_reversal_failure(self):
        """Edge 3 & 8: Multi-item return works; if one batch is unavailable on reversal, entire reversal aborts."""
        owner_client = self._client_for(self.owner)
        prod2, batch2 = self._seed_second_product_and_batch()
        salesman_b = User.objects.create_user(
            email="sales_b_multi@jadeed.test", password="Password123!", first_name="B", last_name="Multi", role=UserRole.SALESMAN
        )
        today = str(timezone.localdate())

        # Multi-item return: 2 trays of product1/batch1 + 2 trays of prod2/batch2
        vr = owner_client.post(
            "/api/v1/van-returns/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "auto_approve": True,
                "idempotency_key": "vr-multi-1",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 2,
                        "reported_damaged_qty": 0,
                    },
                    {
                        "product_id": str(prod2.id),
                        "batch_id": str(batch2.id),
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 2,
                        "reported_damaged_qty": 0,
                    },
                ],
            },
            format="json",
        )
        self.assertEqual(vr.status_code, status.HTTP_201_CREATED, vr.data)
        self.assertEqual(len(vr.data["items"]), 2)
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 60 + 60)
        self.assertEqual(get_location_balance(self.wh_loc, prod2, batch2), 180 + 60)

        # Drain batch2 completely from warehouse so batch2 cannot be reversed (batch1 is still available)
        owner_client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(salesman_b.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(prod2.id),
                "batch_id": str(batch2.id),
                "quantity": 8,
                "packaging_unit_id": str(self.tray_unit.id),
                "transfer_date": today,
                "idempotency_key": "vr-drain-b2",
            },
            format="json",
        )
        self.assertEqual(get_location_balance(self.wh_loc, prod2, batch2), 0)

        mv_before = StockMovement.objects.count()
        rev = owner_client.post(
            f"/api/v1/van-returns/{vr.data['id']}/reverse/",
            {"reason": "Atomic multi-item check"},
            format="json",
        )
        self.assertEqual(rev.status_code, status.HTTP_400_BAD_REQUEST)
        # Neither batch1 nor batch2 should have been reversed!
        self.assertEqual(StockMovement.objects.count(), mv_before)
        self.assertEqual(get_location_balance(self.wh_loc, self.product, self.batch), 120)
        self.assertEqual(VanReturn.objects.get(id=vr.data["id"]).status, VanReturnStatus.APPROVED)

    def test_edge_4_to_7_cross_salesman_isolation_and_invalid_reverify(self):
        """Edge 4, 5, 6, 7: Cross-salesman isolation + re-verifying APPROVED/REJECTED returns."""
        sales_a = self._client_for(self.salesman)
        salesman_b = User.objects.create_user(
            email="sales_b_iso@jadeed.test", password="Password123!", first_name="B", last_name="Iso", role=UserRole.SALESMAN
        )
        sales_b = self._client_for(salesman_b)
        wh_client = self._client_for(self.warehouse_user)
        owner_client = self._client_for(self.owner)

        sub = sales_a.post(
            "/api/v1/van-returns/",
            {
                "warehouse_id": str(self.warehouse.id),
                "idempotency_key": "vr-iso-1",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 1,
                        "reported_damaged_qty": 0,
                    }
                ],
            },
            format="json",
        )
        vr_id = sub.data["id"]
        item_id = sub.data["items"][0]["id"]

        # Edge 4 & 5: Salesman B cannot list, retrieve, verify, or approve Salesman A's return
        b_list_data = sales_b.get("/api/v1/van-returns/").data
        b_rows = b_list_data["results"] if isinstance(b_list_data, dict) else b_list_data
        self.assertEqual(len(b_rows), 0)
        self.assertEqual(sales_b.get(f"/api/v1/van-returns/{vr_id}/").status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            sales_b.post(
                f"/api/v1/van-returns/{vr_id}/verify/",
                {"items": [{"item_id": item_id, "verified_good_qty": 1, "verified_damaged_qty": 0}]},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(sales_b.post(f"/api/v1/van-returns/{vr_id}/approve/", {}, format="json").status_code, status.HTTP_403_FORBIDDEN)

        # Approve, then attempt re-verification -> 400
        owner_client.post(f"/api/v1/van-returns/{vr_id}/approve/", {}, format="json")
        reverify_app = wh_client.post(
            f"/api/v1/van-returns/{vr_id}/verify/",
            {"items": [{"item_id": item_id, "verified_good_qty": 1, "verified_damaged_qty": 0}]},
            format="json",
        )
        self.assertEqual(reverify_app.status_code, status.HTTP_400_BAD_REQUEST)

        # Create a second return, reject it, then attempt re-verification -> 400
        sub2 = sales_a.post(
            "/api/v1/van-returns/",
            {
                "warehouse_id": str(self.warehouse.id),
                "idempotency_key": "vr-iso-2",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 1,
                        "reported_damaged_qty": 0,
                    }
                ],
            },
            format="json",
        )
        vr2_id = sub2.data["id"]
        item2_id = sub2.data["items"][0]["id"]
        owner_client.post(f"/api/v1/van-returns/{vr2_id}/reject/", {"rejection_reason": "Not needed"}, format="json")
        reverify_rej = wh_client.post(
            f"/api/v1/van-returns/{vr2_id}/verify/",
            {"items": [{"item_id": item2_id, "verified_good_qty": 1, "verified_damaged_qty": 0}]},
            format="json",
        )
        self.assertEqual(reverify_rej.status_code, status.HTTP_400_BAD_REQUEST)

    def test_edge_9_to_12_direct_notes_repeated_reversal_and_daily_closing(self):
        """Edge 9, 10, 11, 12: Direct owner audit & no duplicate notes, repeated reversal, same-day closing reconciliation."""
        from .closing_service import get_daily_stock_reconciliation

        owner_client = self._client_for(self.owner)
        today = timezone.localdate()

        # Edge 9 & 12: Owner direct approval with notes -> notes appear once, both audit logs created
        res = owner_client.post(
            "/api/v1/van-returns/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "auto_approve": True,
                "notes": "Direct physical check",
                "idempotency_key": "vr-direct-notes-1",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "reported_good_qty": 3,
                        "reported_damaged_qty": 1,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual(res.data["notes"], "Direct physical check")
        self.assertEqual(res.data["verified_by"], self.owner.id)
        self.assertEqual(res.data["approved_by"], self.owner.id)
        self.assertIsNotNone(res.data["verified_at"])
        self.assertIsNotNone(res.data["approved_at"])
        actions = {log["action"] for log in res.data["audit_logs"]}
        self.assertIn("VERIFIED_DIRECT", actions)
        self.assertIn("APPROVED", actions)

        # Daily closing before reversal: 300 issued, 90 returned, 30 damaged, closing = 180
        recon_before = get_daily_stock_reconciliation(self.salesman, today)
        self.assertEqual(recon_before["stock_issued"], 300)
        self.assertEqual(recon_before["stock_returned"], 90)
        self.assertEqual(recon_before["stock_damaged"], 30)
        self.assertEqual(recon_before["items"][0]["closing_stock"], 180)

        # Reverse the return on the same day
        rev1 = owner_client.post(
            f"/api/v1/van-returns/{res.data['id']}/reverse/",
            {"reason": "Wrong van selected"},
            format="json",
        )
        self.assertEqual(rev1.status_code, status.HTTP_200_OK, rev1.data)
        self.assertEqual(rev1.data["status"], VanReturnStatus.REVERSED)

        # Edge 10: Repeated reversal must be rejected and not duplicate movements
        mv_count = StockMovement.objects.count()
        rev2 = owner_client.post(
            f"/api/v1/van-returns/{res.data['id']}/reverse/",
            {"reason": "Duplicate reversal"},
            format="json",
        )
        self.assertEqual(rev2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(StockMovement.objects.count(), mv_count)

        # Edge 11: Same-day reversal reconciles cleanly in daily closing (300 issued, 0 returned, 0 damaged, closing = 300)
        recon_after = get_daily_stock_reconciliation(self.salesman, today)
        self.assertEqual(recon_after["stock_issued"], 300)
        self.assertEqual(recon_after["stock_returned"], 0)
        self.assertEqual(recon_after["stock_damaged"], 0)
        self.assertEqual(recon_after["items"][0]["closing_stock"], 300)
