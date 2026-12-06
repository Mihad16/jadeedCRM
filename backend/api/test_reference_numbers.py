"""
Tests for Centralized Automatic Reference Number Generation System.
Covers format, UAE timezone (Asia/Dubai), non-reuse after deletion,
preservation of existing codes, concurrency safety, and searchability.
"""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import connections
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    Customer,
    CustomerType,
    DamageRecord,
    EggSize,
    EggType,
    Expense,
    ExpenseCategory,
    MovementType,
    PackagingUnit,
    PackagingUnitType,
    Product,
    SalesOrder,
    StockBatch,
    StockLocation,
    StockLocationType,
    StockMovement,
    StockReturnRequest,
    Supplier,
    SupplierType,
    UserRole,
    Warehouse,
)
from .reference_service import generate_reference_number, get_uae_date_key

User = get_user_model()


class ReferenceNumberSystemTests(APITestCase):
    def setUp(self):
        self.manager = User.objects.create_user(
            email="mgr_ref@jadeed.ae",
            password="Password123!",
            first_name="Manager",
            last_name="Ref",
            role=UserRole.MANAGER,
        )
        self.salesman = User.objects.create_user(
            email="sales_ref@jadeed.ae",
            password="Password123!",
            first_name="Sales",
            last_name="Ref",
            role=UserRole.SALESMAN,
        )
        self.warehouse = Warehouse.objects.create(name="Ref Warehouse")
        self.wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        self.van_loc = StockLocation.get_salesman_location(self.salesman)
        self.pkg = PackagingUnit.objects.create(
            name=PackagingUnitType.TRAY,
            eggs_per_unit=30,
        )

    def _auth(self, user):
        token = str(RefreshToken.for_user(user).access_token)
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_auto_generation_formats_uae_date_and_preservation(self):
        today_uae = timezone.now().astimezone(ZoneInfo("Asia/Dubai")).strftime("%Y%m%d")
        self.assertEqual(get_uae_date_key(), today_uae)

        # Customer, Supplier, Product
        cust = Customer.objects.create(
            name="Ref Test Shop",
            phone="+971501112223",
            area="Deira",
            customer_type=CustomerType.SHOP,
            assigned_salesman=self.salesman,
        )
        self.assertTrue(cust.customer_code.startswith(f"CUS-{today_uae}-"))

        sup = Supplier.objects.create(
            name="Ref Test Farm",
            phone="+971501112224",
            city="Al Ain",
            supplier_type=SupplierType.CREDIT,
        )
        self.assertTrue(sup.supplier_code.startswith(f"SUP-{today_uae}-"))

        prod = Product.objects.create(
            name="Ref White Eggs",
            egg_type=EggType.WHITE,
            size=EggSize.LARGE,
        )
        self.assertTrue(prod.product_code.startswith(f"PROD-{today_uae}-"))

        # Legacy customer code must NEVER be overwritten
        legacy = Customer.objects.create(
            customer_code="LEGACY-999",
            name="Legacy Shop",
            phone="+971501112225",
            area="Dubai",
        )
        legacy.name = "Legacy Shop Updated"
        legacy.save()
        legacy.refresh_from_db()
        self.assertEqual(legacy.customer_code, "LEGACY-999")

        # StockBatch, StockMovement, StockReturnRequest, DamageRecord
        batch = StockBatch.objects.create(product=prod, warehouse=self.warehouse)
        self.assertTrue(batch.batch_number.startswith(f"BAT-{today_uae}-"))

        mov = StockMovement.objects.create(
            product=prod,
            batch=batch,
            source_location=self.wh_loc,
            destination_location=self.van_loc,
            movement_type=MovementType.TRANSFER,
            quantity=1,
            packaging_unit=self.pkg,
            base_quantity=30,
            created_by=self.manager,
        )
        self.assertTrue(mov.reference_number.startswith(f"ST-{today_uae}-"))

        ret = StockReturnRequest.objects.create(
            salesman=self.salesman,
            warehouse=self.warehouse,
            product=prod,
            batch=batch,
            packaging_unit=self.pkg,
            quantity=1,
            base_quantity=30,
            reason="Unsold",
            created_by=self.salesman,
        )
        self.assertTrue(ret.return_number.startswith(f"RET-{today_uae}-"))

        dmg = DamageRecord.objects.create(
            product=prod,
            batch=batch,
            location=self.van_loc,
            packaging_unit=self.pkg,
            quantity=1,
            base_quantity=30,
            reason="Broken",
            reported_by=self.salesman,
        )
        self.assertTrue(dmg.damage_number.startswith(f"DMG-{today_uae}-"))

        # Searchable via API
        ret_resp = self.client.get(f"/api/v1/return-requests/?search={ret.return_number}", **self._auth(self.manager))
        self.assertEqual(ret_resp.status_code, status.HTTP_200_OK)
        ret_list = ret_resp.data if isinstance(ret_resp.data, list) else ret_resp.data["results"]
        self.assertEqual(len(ret_list), 1)
        self.assertEqual(ret_list[0]["return_number"], ret.return_number)

        dmg_resp = self.client.get(f"/api/v1/damage-records/?search={dmg.damage_number}", **self._auth(self.manager))
        self.assertEqual(dmg_resp.status_code, status.HTTP_200_OK)
        dmg_list = dmg_resp.data if isinstance(dmg_resp.data, list) else dmg_resp.data["results"]
        self.assertEqual(len(dmg_list), 1)
        self.assertEqual(dmg_list[0]["damage_number"], dmg.damage_number)

    def test_deleted_record_number_is_never_reused(self):
        c1 = Customer.objects.create(name="Shop 1", phone="1", area="A")
        c2 = Customer.objects.create(name="Shop 2", phone="2", area="A")
        code2 = c2.customer_code
        c2.delete()
        c3 = Customer.objects.create(name="Shop 3", phone="3", area="A")
        self.assertNotEqual(c3.customer_code, code2)
        self.assertGreater(int(c3.customer_code.split("-")[-1]), int(code2.split("-")[-1]))
        self.assertNotEqual(c1.customer_code, c3.customer_code)


class ConcurrentReferenceNumberTests(TransactionTestCase):
    def test_concurrent_reference_generation_produces_unique_numbers(self):
        def worker(_):
            try:
                return generate_reference_number("SO", SalesOrder, "order_number")
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(worker, range(12)))

        self.assertEqual(len(results), 12)
        self.assertEqual(len(set(results)), 12)
