"""
Automated Tests for Direct Production-to-Salesman Stock Allocation & Dynamic Packaging.

Covers:
  1. Dynamic product packaging: Jadeed 15x24 (360), Piba 20x10 (200), Jazeera 30x12 (360), Jazeera 6x60 (360).
  2. Packaging validation (positive integers required; partial config rejected).
  3. Preserving historical stock balances when product packaging is edited later.
  4. Direct production-to-van allocation (destination_type="SALESMAN"):
     - Raw origin stock deducted exactly once.
     - Finished stock added directly to salesman van without adding to Sales Warehouse.
     - Full origin/supplier/batch traceability preserved.
  5. Production-to-warehouse allocation (destination_type="WAREHOUSE").
  6. Salesman direct sale deduction using product's dynamic packaging + negative stock prevention.
  7. Fractional carton balance display & Salesman Stock Dashboard metrics (opening, from production, sold, good returns, damaged, remaining).
  8. Approved VanReturn good GRV & damaged quarantine reconciliation.
  9. Duplicate production/allocation idempotency protection.
 10. Direct production reversal (allowed when untouched, blocked after van sale).
 11. Concurrent production requests against limited raw stock (atomic lock prevents double-consumption).
"""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from django.db import close_old_connections, connection
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .inventory_service import get_available_stock, get_location_balance, get_location_batch_breakdown
from .models import (
    CountryOfOrigin,
    Customer,
    CustomerType,
    OriginPackagingUnit,
    OriginStockReceipt,
    OriginSupplier,
    PackagingUnit,
    PackagingUnitType,
    Product,
    ProductionBatch,
    StockLocation,
    StockMovement,
    User,
    UserRole,
    Warehouse,
)


class DirectProductionAndDynamicPackagingTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner_dp@jadeed.test",
            password="Password123!",
            first_name="Owner",
            last_name="DP",
            role=UserRole.OWNER,
        )
        self.salesman = User.objects.create_user(
            email="sales_dp@jadeed.test",
            password="Password123!",
            first_name="Bilal",
            last_name="Van",
            role=UserRole.SALESMAN,
        )
        self.warehouse = Warehouse.objects.create(name="DP Depot", location="Al Aweer")
        self.carton_unit, _ = PackagingUnit.objects.get_or_create(
            name=PackagingUnitType.CARTON, defaults={"eggs_per_unit": 360}
        )
        self.piece_unit, _ = PackagingUnit.objects.get_or_create(
            name=PackagingUnitType.PIECE, defaults={"eggs_per_unit": 1}
        )
        self.orig_carton, _ = OriginPackagingUnit.objects.get_or_create(
            name="CARTON", defaults={"eggs_per_unit": 360, "sort_order": 1}
        )
        self.india = CountryOfOrigin.objects.create(name="India", code="IN", created_by=self.owner)
        self.india_sup = OriginSupplier.objects.create(
            country=self.india, name="India Farm DP", created_by=self.owner
        )
        self.customer = Customer.objects.create(
            customer_code="CUST-DP-01",
            name="Fresh Mart",
            phone="+971500007711",
            area="Deira",
            customer_type=CustomerType.SHOP,
            assigned_salesman=self.salesman,
        )

    def _client_for(self, user):
        client = APIClient()
        token = str(RefreshToken.for_user(user).access_token)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return client

    def _create_product(self, code, name, epp, ppc):
        oc = self._client_for(self.owner)
        resp = oc.post(
            "/api/v1/products/",
            {
                "product_code": code,
                "name": name,
                "egg_type": "WHITE",
                "size": "MEDIUM",
                "brand": "Jadeed",
                "default_packaging_unit": str(self.carton_unit.id),
                "eggs_per_piece": epp,
                "pieces_per_carton": ppc,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        return Product.objects.get(id=resp.data["id"]), resp.data

    def _receive_raw(self, cartons=20, key="dp-rec-1"):
        oc = self._client_for(self.owner)
        resp = oc.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.warehouse.id),
                "country_id": str(self.india.id),
                "supplier_id": str(self.india_sup.id),
                "batch_reference": f"IN-{key}",
                "packaging_unit_id": str(self.orig_carton.id),
                "eggs_per_unit": 360,
                "quantity": cartons,
                "receipt_date": str(timezone.localdate()),
                "idempotency_key": key,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        return resp.data

    def test_dynamic_packaging_configurations_and_validation(self):
        cases = [
            ("DP-15x24", "Jadeed 15 x 24", 15, 24, 360),
            ("DP-20x10", "Piba 20 x 10", 20, 10, 200),
            ("DP-30x12", "Jazeera 30 x 12", 30, 12, 360),
            ("DP-6x60", "Jazeera 6 x 60", 6, 60, 360),
        ]
        for code, name, epp, ppc, expected_epc in cases:
            prod, data = self._create_product(code, name, epp, ppc)
            self.assertEqual(data["eggs_per_piece"], epp)
            self.assertEqual(data["pieces_per_carton"], ppc)
            self.assertEqual(data["eggs_per_pack"], expected_epc)
            self.assertEqual(data["resolved_eggs_per_carton"], expected_epc)
            self.assertEqual(prod.resolved_eggs_per_carton, expected_epc)

        # Invalid zero / negative / partial configuration rejected
        oc = self._client_for(self.owner)
        bad_zero = oc.post(
            "/api/v1/products/",
            {
                "product_code": "DP-BAD-1",
                "name": "Bad Zero",
                "eggs_per_piece": 0,
                "pieces_per_carton": 10,
            },
            format="json",
        )
        self.assertEqual(bad_zero.status_code, status.HTTP_400_BAD_REQUEST)

        bad_half = oc.post(
            "/api/v1/products/",
            {
                "product_code": "DP-BAD-2",
                "name": "Bad Half",
                "eggs_per_piece": 15,
            },
            format="json",
        )
        self.assertEqual(bad_half.status_code, status.HTTP_400_BAD_REQUEST)

    def test_direct_production_to_van_and_warehouse_isolation_and_sales(self):
        jadeed_prod, _ = self._create_product("DP-JAD", "Jadeed 15 x 24", 15, 24)
        piba_prod, _ = self._create_product("DP-PIBA", "Piba 20 x 10", 20, 10)
        rec = self._receive_raw(cartons=20, key="dp-rec-main")  # 7,200 raw eggs

        oc = self._client_for(self.owner)
        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        van_loc = StockLocation.get_salesman_location(self.salesman)

        # 1. Direct production-to-van: 10 cartons of Jadeed 15x24 (3,600 eggs)
        prod_van = oc.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(jadeed_prod.id),
                "packaging_unit_id": str(self.carton_unit.id),
                "quantity_produced": 10,
                "destination_type": "SALESMAN",
                "destination_salesman_id": self.salesman.id,
                "production_date": str(timezone.localdate()),
                "idempotency_key": "dp-prod-van-1",
                "allocations": [{"source_receipt_id": rec["id"], "eggs_consumed": 3600}],
            },
            format="json",
        )
        self.assertEqual(prod_van.status_code, status.HTTP_201_CREATED, prod_van.data)
        self.assertEqual(prod_van.data["destination_type"], "SALESMAN")
        self.assertEqual(prod_van.data["destination_salesman"], self.salesman.id)

        # Duplicate idempotency_key does not allocate twice
        prod_van_dup = oc.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(jadeed_prod.id),
                "packaging_unit_id": str(self.carton_unit.id),
                "quantity_produced": 10,
                "destination_type": "SALESMAN",
                "destination_salesman_id": self.salesman.id,
                "production_date": str(timezone.localdate()),
                "idempotency_key": "dp-prod-van-1",
                "allocations": [{"source_receipt_id": rec["id"], "eggs_consumed": 3600}],
            },
            format="json",
        )
        self.assertEqual(prod_van_dup.status_code, status.HTTP_201_CREATED)
        self.assertEqual(prod_van_dup.data["id"], prod_van.data["id"])

        # Warehouse MUST have 0 eggs for Jadeed 15x24; van MUST have 3,600 eggs
        self.assertEqual(get_available_stock(wh_loc, jadeed_prod), 0)
        self.assertEqual(get_available_stock(van_loc, jadeed_prod), 3600)

        # 2. Direct production-to-van: 10 cartons of Piba 20x10 (2,000 eggs)
        prod_piba = oc.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(piba_prod.id),
                "packaging_unit_id": str(self.carton_unit.id),
                "quantity_produced": 10,
                "destination_type": "SALESMAN",
                "destination_salesman_id": self.salesman.id,
                "production_date": str(timezone.localdate()),
                "idempotency_key": "dp-prod-piba-1",
                "allocations": [{"source_receipt_id": rec["id"], "eggs_consumed": 2000}],
            },
            format="json",
        )
        self.assertEqual(prod_piba.status_code, status.HTTP_201_CREATED, prod_piba.data)
        self.assertEqual(prod_piba.data["total_eggs_required"], 2000)
        self.assertEqual(get_available_stock(wh_loc, piba_prod), 0)
        self.assertEqual(get_available_stock(van_loc, piba_prod), 2000)

        # 3. Production-to-warehouse: 2 cartons of Piba 20x10 (400 eggs)
        prod_wh = oc.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(piba_prod.id),
                "packaging_unit_id": str(self.carton_unit.id),
                "quantity_produced": 2,
                "destination_type": "WAREHOUSE",
                "production_date": str(timezone.localdate()),
                "idempotency_key": "dp-prod-wh-1",
                "allocations": [{"source_receipt_id": rec["id"], "eggs_consumed": 400}],
            },
            format="json",
        )
        self.assertEqual(prod_wh.status_code, status.HTTP_201_CREATED, prod_wh.data)
        self.assertEqual(get_available_stock(wh_loc, piba_prod), 400)
        self.assertEqual(get_available_stock(van_loc, piba_prod), 2000)

        # Raw remaining: 7,200 - 3,600 - 2,000 - 400 = 1,200 eggs
        bal_res = oc.get(f"/api/v1/origin/receipts/{rec['id']}/")
        self.assertEqual(bal_res.data["remaining_eggs"], 1200)

        # 4. Salesman sells 3 cartons of Piba 20x10 (600 eggs) + 5 pieces of Jadeed 15x24 (75 eggs)
        sc = self._client_for(self.salesman)
        piba_batch_id = prod_piba.data["finished_batches"][0]["id"]
        jadeed_batch_id = prod_van.data["finished_batches"][0]["id"]

        sale1 = sc.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": "CASH",
                "items": [
                    {
                        "product_id": str(piba_prod.id),
                        "batch_id": piba_batch_id,
                        "packaging_unit_id": str(self.carton_unit.id),
                        "quantity": 3,
                        "unit_price": "50.00",
                    },
                    {
                        "product_id": str(jadeed_prod.id),
                        "batch_id": jadeed_batch_id,
                        "packaging_unit_id": str(self.piece_unit.id),
                        "quantity": 5,
                        "unit_price": "10.00",
                    },
                ],
            },
            format="json",
        )
        self.assertEqual(sale1.status_code, status.HTTP_201_CREATED, sale1.data)

        # Negative stock prevention: selling 8 more cartons of Piba (only 7 remaining) must fail
        over_sale = sc.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": "CASH",
                "items": [
                    {
                        "product_id": str(piba_prod.id),
                        "batch_id": piba_batch_id,
                        "packaging_unit_id": str(self.carton_unit.id),
                        "quantity": 8,
                        "unit_price": "50.00",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(over_sale.status_code, status.HTTP_400_BAD_REQUEST)

        # 5. VanReturn: 1 carton good GRV (200 eggs) + 1 piece damaged (20 eggs) of Piba 20x10
        vr = sc.post(
            "/api/v1/van-returns/",
            {
                "warehouse_id": str(self.warehouse.id),
                "return_date": str(timezone.localdate()),
                "notes": "End of route",
                "idempotency_key": "dp-vr-1",
                "items": [
                    {
                        "product_id": str(piba_prod.id),
                        "batch_id": piba_batch_id,
                        "packaging_unit_id": None,
                        "reported_good_qty": 200,
                        "reported_damaged_qty": 20,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(vr.status_code, status.HTTP_201_CREATED, vr.data)
        vr_item_id = vr.data["items"][0]["id"]
        ver = oc.post(
            f"/api/v1/van-returns/{vr.data['id']}/verify/",
            {
                "items": [
                    {
                        "item_id": vr_item_id,
                        "verified_good_qty": 200,
                        "verified_damaged_qty": 20,
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(ver.status_code, status.HTTP_200_OK, ver.data)
        app = oc.post(f"/api/v1/van-returns/{vr.data['id']}/approve/", {}, format="json")
        self.assertEqual(app.status_code, status.HTTP_200_OK, app.data)

        # Check Salesman Stock Dashboard API
        dash = oc.get(f"/api/v1/inventory/balances/salesman/?salesman_id={self.salesman.id}")
        self.assertEqual(dash.status_code, status.HTTP_200_OK)
        by_prod = {row["product_code"]: row for row in dash.data}

        piba_row = by_prod["DP-PIBA"]
        self.assertEqual(piba_row["received_from_production"]["cartons"], 10)
        self.assertEqual(piba_row["received_from_production"]["eggs"], 2000)
        self.assertEqual(piba_row["sold_stock"]["cartons"], 3)
        self.assertEqual(piba_row["sold_stock"]["eggs"], 600)
        self.assertEqual(piba_row["good_returns"]["eggs"], 200)
        self.assertEqual(piba_row["damaged_stock"]["eggs"], 20)
        # Remaining: 2000 - 600 - 200 - 20 = 1180 eggs = 5 cartons 9 pieces (59 total pieces)
        self.assertEqual(piba_row["remaining_stock"]["eggs"], 1180)
        self.assertEqual(piba_row["remaining_stock"]["pieces"], 59)
        self.assertEqual(piba_row["remaining_stock"]["cartons"], 5)
        self.assertEqual(piba_row["remaining_stock"]["remainder_pieces"], 9)

        jad_row = by_prod["DP-JAD"]
        # 3600 - 75 = 3525 eggs = 235 pieces = 9 cartons 19 pieces (9.79 cartons)
        self.assertEqual(jad_row["remaining_stock"]["eggs"], 3525)
        self.assertEqual(jad_row["remaining_stock"]["pieces"], 235)
        self.assertEqual(jad_row["remaining_stock"]["cartons"], 9)
        self.assertEqual(jad_row["remaining_stock"]["remainder_pieces"], 19)
        self.assertEqual(jad_row["remaining_stock"]["cartons_decimal"], 9.79)

        # 5b. Salesman isolation: salesman sees only their own van even if querying another salesman_id
        other_salesman = User.objects.create_user(
            email="sales2_dp@jadeed.test",
            password="Password123!",
            first_name="Other",
            last_name="Van",
            role=UserRole.SALESMAN,
        )
        other_sc = self._client_for(other_salesman)
        own_dash = sc.get(f"/api/v1/inventory/balances/salesman/?salesman_id={other_salesman.id}")
        self.assertEqual(own_dash.status_code, status.HTTP_200_OK)
        self.assertTrue(all(r["salesman_id"] == self.salesman.id for r in own_dash.data))
        other_dash = other_sc.get(f"/api/v1/inventory/balances/salesman/?salesman_id={self.salesman.id}")
        self.assertEqual(other_dash.status_code, status.HTTP_200_OK)
        self.assertTrue(
            all(r["salesman_id"] == other_salesman.id and r["balance_eggs"] == 0 for r in other_dash.data)
        )

        # 6. Historical preservation: changing Piba packaging later must NOT alter existing balances
        edit_res = oc.patch(
            f"/api/v1/products/{piba_prod.id}/",
            {"eggs_per_piece": 12, "pieces_per_carton": 10},
            format="json",
        )
        self.assertEqual(edit_res.status_code, status.HTTP_200_OK)
        self.assertEqual(get_available_stock(van_loc, piba_prod), 1180)

        # 7. Reversal of direct-to-salesman batch blocked after sales/returns
        rev_blocked = oc.post(
            f"/api/v1/inventory/productions/{prod_piba.data['id']}/reverse/",
            {"reason": "Too late"},
            format="json",
        )
        self.assertEqual(rev_blocked.status_code, status.HTTP_400_BAD_REQUEST)

    def test_direct_production_reversal_when_untouched(self):
        jadeed_prod, _ = self._create_product("DP-REV", "Jadeed Rev", 15, 24)
        rec = self._receive_raw(cartons=5, key="dp-rec-rev")
        oc = self._client_for(self.owner)
        van_loc = StockLocation.get_salesman_location(self.salesman)

        prod_van = oc.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(jadeed_prod.id),
                "packaging_unit_id": str(self.carton_unit.id),
                "quantity_produced": 2,
                "destination_type": "SALESMAN",
                "destination_salesman_id": self.salesman.id,
                "production_date": str(timezone.localdate()),
                "idempotency_key": "dp-prod-rev-1",
                "allocations": [{"source_receipt_id": rec["id"], "eggs_consumed": 720}],
            },
            format="json",
        )
        self.assertEqual(prod_van.status_code, status.HTTP_201_CREATED)
        self.assertEqual(get_available_stock(van_loc, jadeed_prod), 720)

        rev = oc.post(
            f"/api/v1/inventory/productions/{prod_van.data['id']}/reverse/",
            {"reason": "Wrong van selected"},
            format="json",
        )
        self.assertEqual(rev.status_code, status.HTTP_200_OK, rev.data)
        self.assertEqual(get_available_stock(van_loc, jadeed_prod), 0)
        bal_res = oc.get(f"/api/v1/origin/receipts/{rec['id']}/")
        self.assertEqual(bal_res.data["remaining_eggs"], 1800)

    def test_zero_stock_clean_start_and_all_four_packaging_workflows(self):
        # 1. Confirm isolated test database and zero initial stock
        self.assertTrue(connection.settings_dict["NAME"].startswith("test_"))
        self.assertEqual(OriginStockReceipt.objects.count(), 0)
        self.assertEqual(ProductionBatch.objects.count(), 0)
        self.assertEqual(StockMovement.objects.count(), 0)

        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        van_loc = StockLocation.get_salesman_location(self.salesman)
        damaged_loc = StockLocation.get_damaged_location()
        self.assertEqual(get_location_balance(wh_loc), 0)
        self.assertEqual(get_location_balance(van_loc), 0)

        # 2. Configure all 4 packaging products
        p_jad, _ = self._create_product("Z-JAD-15X24", "Jadeed 15 x 24", 15, 24)
        p_pib, _ = self._create_product("Z-PIB-20X10", "Piba 20 x 10", 20, 10)
        p_j30, _ = self._create_product("Z-JAZ-30X12", "Jazeera 30 x 12", 30, 12)
        p_j6, _ = self._create_product("Z-JAZ-6X60", "Jazeera 6 x 60", 6, 60)

        # 3. Receive 10 cartons (3,600 raw eggs)
        rec = self._receive_raw(cartons=10, key="z-rec-1")
        self.assertEqual(rec["remaining_eggs"], 3600)

        oc = self._client_for(self.owner)
        sc = self._client_for(self.salesman)
        today = str(timezone.localdate())

        # 4. Direct production-to-van: 2 cartons of each product (720 + 400 + 720 + 720 = 2,560 eggs)
        batches = {}
        for idx, (prod, expected_eggs) in enumerate(
            [(p_jad, 720), (p_pib, 400), (p_j30, 720), (p_j6, 720)], start=1
        ):
            resp = oc.post(
                "/api/v1/inventory/productions/",
                {
                    "warehouse_id": str(self.warehouse.id),
                    "product_id": str(prod.id),
                    "packaging_unit_id": str(self.carton_unit.id),
                    "quantity_produced": 2,
                    "destination_type": "SALESMAN",
                    "destination_salesman_id": self.salesman.id,
                    "production_date": today,
                    "idempotency_key": f"z-prod-{idx}",
                    "allocations": [{"source_receipt_id": rec["id"], "eggs_consumed": expected_eggs}],
                },
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
            self.assertEqual(resp.data["total_eggs_required"], expected_eggs)
            self.assertEqual(get_available_stock(wh_loc, prod), 0)
            self.assertEqual(get_available_stock(van_loc, prod), expected_eggs)
            batches[prod.product_code] = resp.data["finished_batches"][0]["id"]

        # Origin stock deducted once: 3,600 - 2,560 = 1,040 eggs remaining
        self.assertEqual(
            oc.get(f"/api/v1/origin/receipts/{rec['id']}/").data["remaining_eggs"],
            1040,
        )

        # 5. Test sale: 1 carton of Jadeed 15x24 (360 eggs) + 3 pieces of Piba 20x10 (60 eggs)
        sale = sc.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": "CASH",
                "items": [
                    {
                        "product_id": str(p_jad.id),
                        "batch_id": batches["Z-JAD-15X24"],
                        "packaging_unit_id": str(self.carton_unit.id),
                        "quantity": 1,
                        "unit_price": "100.00",
                    },
                    {
                        "product_id": str(p_pib.id),
                        "batch_id": batches["Z-PIB-20X10"],
                        "packaging_unit_id": str(self.piece_unit.id),
                        "quantity": 3,
                        "unit_price": "10.00",
                    },
                ],
            },
            format="json",
        )
        self.assertEqual(sale.status_code, status.HTTP_201_CREATED, sale.data)

        # 6. Good GRV (30 eggs) + Damaged (30 eggs) on Jazeera 30x12
        vr = sc.post(
            "/api/v1/van-returns/",
            {
                "warehouse_id": str(self.warehouse.id),
                "return_date": today,
                "notes": "Zero-stock test return",
                "idempotency_key": "z-vr-1",
                "items": [
                    {
                        "product_id": str(p_j30.id),
                        "batch_id": batches["Z-JAZ-30X12"],
                        "packaging_unit_id": None,
                        "reported_good_qty": 30,
                        "reported_damaged_qty": 30,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(vr.status_code, status.HTTP_201_CREATED, vr.data)
        vr_item_id = vr.data["items"][0]["id"]
        self.assertEqual(
            oc.post(
                f"/api/v1/van-returns/{vr.data['id']}/verify/",
                {"items": [{"item_id": vr_item_id, "verified_good_qty": 30, "verified_damaged_qty": 30}]},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            oc.post(f"/api/v1/van-returns/{vr.data['id']}/approve/", {}, format="json").status_code,
            status.HTTP_200_OK,
        )

        # 7. Final balance reconciliation: API vs StockMovement vs StockBatch
        dash = oc.get(f"/api/v1/inventory/balances/salesman/?salesman_id={self.salesman.id}").data
        by_code = {r["product_code"]: r for r in dash}

        expected = {
            "Z-JAD-15X24": (720, 360, 0, 0, 360, 1, 24),
            "Z-PIB-20X10": (400, 60, 0, 0, 340, 1, 17),
            "Z-JAZ-30X12": (720, 0, 30, 30, 660, 1, 22),
            "Z-JAZ-6X60": (720, 0, 0, 0, 720, 2, 120),
        }
        for code, (recv, sold, good_ret, dmg, rem, exp_ctn, exp_pcs) in expected.items():
            row = by_code[code]
            self.assertEqual(row["received_from_production"]["eggs"], recv)
            self.assertEqual(row["sold_stock"]["eggs"], sold)
            self.assertEqual(row["good_returns"]["eggs"], good_ret)
            self.assertEqual(row["damaged_stock"]["eggs"], dmg)
            self.assertEqual(row["remaining_stock"]["eggs"], rem)
            self.assertEqual(row["remaining_stock"]["cartons"], exp_ctn)
            self.assertEqual(row["remaining_stock"]["pieces"], exp_pcs)

            prod_obj = Product.objects.get(product_code=code)
            self.assertEqual(get_available_stock(van_loc, prod_obj), rem)
            self.assertEqual(get_location_batch_breakdown(van_loc, prod_obj)["total_eggs"], rem)
            self.assertGreaterEqual(rem, 0)

        # Saleable good GRV went to warehouse (30 eggs); damaged went to quarantine (30 eggs)
        self.assertEqual(get_available_stock(wh_loc, p_j30), 30)
        self.assertEqual(get_available_stock(damaged_loc, p_j30), 30)


class ConcurrentDirectProductionTests(TransactionTestCase):
    def test_concurrent_direct_production_prevents_double_consumption(self):
        owner = User.objects.create_user(
            email="owner_dpc@jadeed.test",
            password="Password123!",
            first_name="Owner",
            last_name="DPC",
            role=UserRole.OWNER,
        )
        salesman = User.objects.create_user(
            email="sales_dpc@jadeed.test",
            password="Password123!",
            first_name="Bilal",
            last_name="DPC",
            role=UserRole.SALESMAN,
        )
        wh = Warehouse.objects.create(name="DPC Depot", location="Al Aweer")
        carton_unit, _ = PackagingUnit.objects.get_or_create(
            name=PackagingUnitType.CARTON, defaults={"eggs_per_unit": 360}
        )
        orig_carton, _ = OriginPackagingUnit.objects.get_or_create(
            name="CARTON", defaults={"eggs_per_unit": 360, "sort_order": 1}
        )
        country = CountryOfOrigin.objects.create(name="UAE", code="AE", created_by=owner)
        sup = OriginSupplier.objects.create(country=country, name="UAE DPC", created_by=owner)
        prod = Product.objects.create(
            product_code="DPC-15x24",
            name="Jadeed DPC",
            egg_type="WHITE",
            size="MEDIUM",
            brand="Jadeed",
            default_packaging_unit=carton_unit,
            eggs_per_piece=15,
            pieces_per_carton=24,
            eggs_per_pack=360,
        )

        oc = APIClient()
        oc.credentials(HTTP_AUTHORIZATION=f"Bearer {str(RefreshToken.for_user(owner).access_token)}")
        rec = oc.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(wh.id),
                "country_id": str(country.id),
                "supplier_id": str(sup.id),
                "batch_reference": "DPC-RAW-1",
                "packaging_unit_id": str(orig_carton.id),
                "eggs_per_unit": 360,
                "quantity": 1,  # Only 360 eggs available
                "receipt_date": str(timezone.localdate()),
                "idempotency_key": "dpc-rec-1",
            },
            format="json",
        )
        self.assertEqual(rec.status_code, status.HTTP_201_CREATED, rec.data)
        rec_id = rec.data["id"]

        def attempt(idx):
            c = APIClient()
            c.credentials(HTTP_AUTHORIZATION=f"Bearer {str(RefreshToken.for_user(owner).access_token)}")
            res = c.post(
                "/api/v1/inventory/productions/",
                {
                    "warehouse_id": str(wh.id),
                    "product_id": str(prod.id),
                    "packaging_unit_id": str(carton_unit.id),
                    "quantity_produced": 1,
                    "destination_type": "SALESMAN",
                    "destination_salesman_id": salesman.id,
                    "production_date": str(timezone.localdate()),
                    "idempotency_key": f"dpc-conc-{idx}",
                    "allocations": [{"source_receipt_id": rec_id, "eggs_consumed": 360}],
                },
                format="json",
            )
            close_old_connections()
            return res.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            codes = list(pool.map(attempt, [1, 2]))

        self.assertEqual(sorted(codes), [201, 400])
        van_loc = StockLocation.get_salesman_location(salesman)
        self.assertEqual(get_available_stock(van_loc, prod), 360)
