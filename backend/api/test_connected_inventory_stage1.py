"""
Stage 1 Automated Tests: Connected Inventory Schema, Traceability & Legacy Balance Safety.
"""

from decimal import Decimal
from django.core.exceptions import ValidationError as DjangoValidationError
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .inventory_service import (
    adjust_stock,
    get_available_stock,
    get_location_balance,
    get_location_batch_breakdown,
    receive_stock,
    transfer_to_salesman,
)
from .models import (
    CountryOfOrigin,
    Customer,
    Invoice,
    InvoiceItem,
    MovementType,
    OriginBrandProduct,
    OriginEggGrade,
    OriginPackagingUnit,
    OriginStockReceipt,
    OriginSupplier,
    PackagingUnit,
    PackagingUnitType,
    Product,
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
from .origin_service import receive_origin_stock
from .sales_service import create_direct_sale


class ConnectedInventoryStage1Tests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner_s1@jadeed.test",
            password="Password123!",
            first_name="Owner",
            last_name="Stage1",
            role=UserRole.OWNER,
        )
        self.salesman = User.objects.create_user(
            email="sales_s1@jadeed.test",
            password="Password123!",
            first_name="Sales",
            last_name="One",
            role=UserRole.SALESMAN,
        )
        self.warehouse = Warehouse.objects.create(
            name="Stage1 Main Depot",
            location="Al Aweer, Dubai",
        )
        self.tray = PackagingUnit.objects.create(name=PackagingUnitType.TRAY, eggs_per_unit=30)
        self.carton = PackagingUnit.objects.create(name=PackagingUnitType.CARTON, eggs_per_unit=360)
        self.piece = PackagingUnit.objects.create(name=PackagingUnitType.PIECE, eggs_per_unit=1)

        self.origin_tray, _ = OriginPackagingUnit.objects.get_or_create(
            name="TRAY", defaults={"eggs_per_unit": 30, "sort_order": 1}
        )
        self.origin_carton, _ = OriginPackagingUnit.objects.get_or_create(
            name="CARTON", defaults={"eggs_per_unit": 360, "sort_order": 2}
        )

        self.country_in = CountryOfOrigin.objects.create(name="India", code="IN", created_by=self.owner)
        self.country_tr = CountryOfOrigin.objects.create(name="Turkey", code="TR", created_by=self.owner)

        self.ap_supplier = Supplier.objects.create(
            supplier_code="SUP-S1-01",
            name="Al Ain AP Supplier",
            phone="+97150000001",
            city="Al Ain",
            country="United Arab Emirates",
            supplier_type=SupplierType.CREDIT,
        )
        self.origin_sup_in = OriginSupplier.objects.create(
            country=self.country_in,
            linked_supplier=self.ap_supplier,
            name="India Farm Alpha",
            created_by=self.owner,
        )
        self.origin_sup_tr = OriginSupplier.objects.create(
            country=self.country_tr,
            name="Turkey Farm Beta",
            created_by=self.owner,
        )
        self.grade_l = OriginEggGrade.objects.create(name="Large", code="L", created_by=self.owner)
        self.brand_ref = OriginBrandProduct.objects.create(name="Raw Bulk", code="RAW", created_by=self.owner)

        self.product_3tray = Product.objects.create(
            product_code="CHK-3T",
            name="Chicken 3 Tray",
            eggs_per_pack=90,
            default_packaging_unit=self.tray,
        )
        self.product_default_unit = Product.objects.create(
            product_code="JAD-CTN",
            name="Jadeed Carton",
            default_packaging_unit=self.carton,
        )
        self.product_plain = Product.objects.create(
            product_code="PLN-01",
            name="Plain Egg",
        )
        self.customer = Customer.objects.create(
            customer_code="CUST-S1",
            name="Stage1 Mart",
            phone="+97150000002",
            area="Deira",
            assigned_salesman=self.salesman,
        )

        self.client = APIClient()

    def _auth(self, user):
        token = str(RefreshToken.for_user(user).access_token)
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_01_product_packaging_capacity_and_supplier_link(self):
        self.assertEqual(self.product_3tray.resolved_eggs_per_pack, 90)
        self.assertEqual(self.product_default_unit.resolved_eggs_per_pack, 360)
        self.assertEqual(self.product_plain.resolved_eggs_per_pack, 1)

        invalid = Product(product_code="BAD-01", name="Bad Pack", eggs_per_pack=0)
        with self.assertRaises(DjangoValidationError):
            invalid.full_clean()

        # API serialization includes new capacity fields & optional supplier link
        prod_resp = self.client.get(f"/api/v1/products/{self.product_3tray.id}/", **self._auth(self.owner))
        self.assertEqual(prod_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(prod_resp.data["eggs_per_pack"], 90)
        self.assertEqual(prod_resp.data["resolved_eggs_per_pack"], 90)
        self.assertEqual(str(prod_resp.data["default_packaging_unit"]), str(self.tray.id))

        sup_resp = self.client.get(f"/api/v1/origin/suppliers/{self.origin_sup_in.id}/", **self._auth(self.owner))
        self.assertEqual(sup_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(str(sup_resp.data["linked_supplier"]), str(self.ap_supplier.id))
        self.assertEqual(sup_resp.data["linked_supplier_name"], "Al Ain AP Supplier")

        # Original Supplier and OriginSupplier remain distinct records
        self.assertEqual(Supplier.objects.count(), 1)
        self.assertEqual(OriginSupplier.objects.count(), 2)

    def test_02_production_batch_consumption_and_raw_tracking(self):
        rec_in = receive_origin_stock(
            warehouse=self.warehouse,
            country=self.country_in,
            supplier=self.origin_sup_in,
            brand_product=self.brand_ref,
            egg_grade=self.grade_l,
            packaging_unit=self.origin_carton,
            quantity=2,  # 720 eggs
            batch_reference="IN-BATCH-001",
            created_by=self.owner,
        )
        rec_tr = receive_origin_stock(
            warehouse=self.warehouse,
            country=self.country_tr,
            supplier=self.origin_sup_tr,
            brand_product=self.brand_ref,
            egg_grade=self.grade_l,
            packaging_unit=self.origin_carton,
            quantity=1,  # 360 eggs
            batch_reference="TR-BATCH-001",
            created_by=self.owner,
        )

        # 5 packs * 90 eggs/pack = 450 eggs (split across India 270 + Turkey 180)
        prod_batch = ProductionBatch.objects.create(
            warehouse=self.warehouse,
            product=self.product_3tray,
            packaging_unit=self.tray,
            quantity_produced=5,
            eggs_per_pack=90,
            total_eggs_required=450,
            created_by=self.owner,
        )
        prod_batch.full_clean()
        self.assertTrue(prod_batch.production_number.startswith("PRD-"))

        c1 = ProductionConsumption.objects.create(
            production_batch=prod_batch,
            source_receipt=rec_in,
            country_of_origin=self.country_in,
            origin_supplier=self.origin_sup_in,
            raw_batch_reference=rec_in.batch_reference,
            eggs_consumed=270,
        )
        c2 = ProductionConsumption.objects.create(
            production_batch=prod_batch,
            source_receipt=rec_tr,
            country_of_origin=self.country_tr,
            origin_supplier=self.origin_sup_tr,
            raw_batch_reference=rec_tr.batch_reference,
            eggs_consumed=180,
        )
        c1.full_clean()
        c2.full_clean()

        self.assertEqual(rec_in.consumed_eggs, 270)
        self.assertEqual(rec_in.remaining_eggs, 450)
        self.assertEqual(rec_tr.consumed_eggs, 180)
        self.assertEqual(rec_tr.remaining_eggs, 180)

        # Reversed consumption restores raw remaining eggs
        c2.is_reversed = True
        c2.reversed_at = timezone.now()
        c2.save()
        self.assertEqual(rec_tr.consumed_eggs, 0)
        self.assertEqual(rec_tr.remaining_eggs, 360)

        # Mismatched total_eggs_required fails clean()
        bad_pb = ProductionBatch(
            warehouse=self.warehouse,
            product=self.product_3tray,
            quantity_produced=5,
            eggs_per_pack=90,
            total_eggs_required=100,
            created_by=self.owner,
        )
        with self.assertRaises(DjangoValidationError):
            bad_pb.full_clean()

    def test_03_stock_batch_movement_reversal_and_invoice_snapshots(self):
        rec_in = receive_origin_stock(
            warehouse=self.warehouse,
            country=self.country_in,
            supplier=self.origin_sup_in,
            brand_product=self.brand_ref,
            egg_grade=self.grade_l,
            packaging_unit=self.origin_carton,
            quantity=1,
            batch_reference="IN-SB-01",
            created_by=self.owner,
        )
        pb = ProductionBatch.objects.create(
            warehouse=self.warehouse,
            product=self.product_3tray,
            quantity_produced=2,
            eggs_per_pack=90,
            total_eggs_required=180,
            created_by=self.owner,
        )

        # Mismatched country/supplier on StockBatch fails clean()
        bad_sb = StockBatch(
            warehouse=self.warehouse,
            product=self.product_3tray,
            batch_number="BAD-SB",
            origin_supplier=self.origin_sup_in,
            country_of_origin=self.country_tr,
            source_receipt=rec_in,
            production_batch=pb,
        )
        with self.assertRaises(DjangoValidationError):
            bad_sb.full_clean()

        sb = StockBatch.objects.create(
            warehouse=self.warehouse,
            product=self.product_3tray,
            batch_number=f"{pb.production_number}-S1",
            origin_supplier=self.origin_sup_in,
            country_of_origin=self.country_in,
            source_receipt=rec_in,
            production_batch=pb,
            eggs_per_pack=90,
        )
        sb.full_clean()

        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        ext_loc = StockLocation.get_external_location()
        m_out = StockMovement.objects.create(
            product=self.product_3tray,
            batch=sb,
            source_location=ext_loc,
            destination_location=wh_loc,
            movement_type=MovementType.PRODUCTION_OUTPUT,
            quantity=2,
            packaging_unit=None,
            base_quantity=180,
            production_batch=pb,
            reference_number=pb.production_number,
            created_by=self.owner,
        )
        self.assertEqual(get_available_stock(wh_loc, self.product_3tray, batch=sb), 180)

        # Compensating REVERSAL movement zeros out balance without deleting history
        m_rev = StockMovement.objects.create(
            product=self.product_3tray,
            batch=sb,
            source_location=wh_loc,
            destination_location=ext_loc,
            movement_type=MovementType.REVERSAL,
            quantity=2,
            packaging_unit=None,
            base_quantity=180,
            production_batch=pb,
            reference_number=f"REV-{pb.production_number}",
            reversal_reason="Test reversal",
            created_by=self.owner,
        )
        m_out.is_reversed = True
        m_out.reversed_by_movement = m_rev
        m_out.cancelled_by = self.owner
        m_out.cancelled_at = timezone.now()
        m_out.save()

        self.assertEqual(get_available_stock(wh_loc, self.product_3tray, batch=sb), 0)
        self.assertEqual(get_location_balance(wh_loc, self.product_3tray), 0)

        # InvoiceItem traceability snapshots
        inv = Invoice.objects.create(
            invoice_number="INV-S1-001",
            customer=self.customer,
            created_by=self.owner,
        )
        inv_item = InvoiceItem.objects.create(
            invoice=inv,
            product=self.product_3tray,
            product_name=self.product_3tray.name,
            product_code=self.product_3tray.product_code,
            country_of_origin=self.country_in,
            country_of_origin_name=self.country_in.name,
            stock_batch=sb,
            production_batch_number=pb.production_number,
            source_supplier=self.origin_sup_in,
            source_supplier_name=self.origin_sup_in.name,
            packaging_unit=self.tray,
            packaging_unit_name="Tray",
            eggs_per_unit=30,
            quantity=3,
            base_quantity=90,
            unit_price=Decimal("10.00"),
            line_total=Decimal("31.50"),
        )
        self.assertEqual(inv_item.stock_batch_id, sb.id)
        self.assertEqual(inv_item.production_batch_number, pb.production_number)
        self.assertEqual(inv_item.source_supplier_name, "India Farm Alpha")

    def test_04_safe_legacy_unbatched_balance_reconciliation(self):
        """
        Reproduces the exact live-DB legacy state:
          - Warehouse receives 18,000 eggs with legacy StockBatch (no production_batch)
          - Warehouse transfers 3,900 eggs (batch=None) & adjusts down 14,100 eggs (batch=None)
          - Warehouse total = 0, Van total = 3,900 -> later sells 322 -> Van = 3,578
        Verifies:
          - Legacy batch in warehouse is reconciled to 0 (not overstated as 18,000)
          - Salesman van legacy balance (3,578) is preserved in `legacy_unbatched_eggs`
          - Adding a new ProductionBatch StockBatch (360 eggs) reports exactly 360 eggs!
        """
        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        sm_loc = StockLocation.get_salesman_location(self.salesman)

        m_rec = receive_stock(
            product=self.product_default_unit,
            warehouse=self.warehouse,
            batch_number="LEGACY-B1",
            quantity=50,
            packaging_unit=self.carton,
            created_by=self.owner,
        )
        legacy_batch = m_rec.batch

        # Legacy unbatched transfer + adjustment (batch=None)
        transfer_to_salesman(
            salesman_user=self.salesman,
            warehouse=self.warehouse,
            product=self.product_default_unit,
            quantity=130,
            packaging_unit=self.tray,  # 3,900 eggs
            batch=None,
            created_by=self.owner,
        )
        adjust_stock(
            product=self.product_default_unit,
            warehouse=self.warehouse,
            quantity=470,
            packaging_unit=self.tray,  # 14,100 eggs
            adjustment_type="DECREASE",
            reason="Legacy physical reconciliation",
            batch=None,
            created_by=self.owner,
        )

        # Legacy van sale (batch=None)
        from .models import ProductPrice
        ProductPrice.objects.create(
            product=self.product_default_unit,
            packaging_unit=self.piece,
            selling_price=Decimal("1.00"),
        )
        create_direct_sale(
            customer=self.customer,
            salesman=self.salesman,
            items_data=[{
                "product_id": str(self.product_default_unit.id),
                "packaging_unit_id": str(self.piece.id),
                "quantity": 322,
                "unit_price": "1.00",
            }],
            created_by=self.salesman,
            payment_mode="CASH",
        )

        # Warehouse checks
        self.assertEqual(get_location_balance(wh_loc, self.product_default_unit), 0)
        self.assertEqual(get_available_stock(wh_loc, self.product_default_unit, batch=legacy_batch), 0)
        wh_bd = get_location_batch_breakdown(wh_loc, self.product_default_unit)
        self.assertEqual(wh_bd["total_eggs"], 0)
        self.assertEqual(wh_bd["batches"], [])
        self.assertEqual(wh_bd["legacy_unbatched_eggs"], 0)

        # Van checks
        sm_bd = get_location_batch_breakdown(sm_loc, self.product_default_unit)
        self.assertEqual(sm_bd["total_eggs"], 3578)
        self.assertEqual(sm_bd["batches"], [])
        self.assertEqual(sm_bd["legacy_unbatched_eggs"], 3578)

        # Now add a new traced ProductionBatch output (360 eggs) in the same warehouse
        rec_in = receive_origin_stock(
            warehouse=self.warehouse,
            country=self.country_in,
            supplier=self.origin_sup_in,
            brand_product=self.brand_ref,
            egg_grade=self.grade_l,
            packaging_unit=self.origin_carton,
            quantity=1,
            batch_reference="IN-LEG-01",
            created_by=self.owner,
        )
        pb = ProductionBatch.objects.create(
            warehouse=self.warehouse,
            product=self.product_default_unit,
            packaging_unit=self.carton,
            quantity_produced=1,
            eggs_per_pack=360,
            total_eggs_required=360,
            created_by=self.owner,
        )
        traced_batch = StockBatch.objects.create(
            warehouse=self.warehouse,
            product=self.product_default_unit,
            batch_number=f"{pb.production_number}-S1",
            origin_supplier=self.origin_sup_in,
            country_of_origin=self.country_in,
            source_receipt=rec_in,
            production_batch=pb,
            eggs_per_pack=360,
        )
        StockMovement.objects.create(
            product=self.product_default_unit,
            batch=traced_batch,
            source_location=StockLocation.get_external_location(),
            destination_location=wh_loc,
            movement_type=MovementType.PRODUCTION_OUTPUT,
            quantity=1,
            packaging_unit=self.carton,
            base_quantity=360,
            production_batch=pb,
            reference_number=pb.production_number,
            created_by=self.owner,
        )

        # Verify warehouse balance API shows ONLY the 360-egg traced batch, NOT the legacy 18,000
        wh_api = self.client.get(
            f"/api/v1/inventory/balances/warehouse/?warehouse_id={self.warehouse.id}&product_id={self.product_default_unit.id}",
            **self._auth(self.owner),
        )
        self.assertEqual(wh_api.status_code, status.HTTP_200_OK)
        self.assertEqual(len(wh_api.data), 1)
        row = wh_api.data[0]
        self.assertEqual(row["balance_eggs"], 360)
        self.assertEqual(row["legacy_unbatched_eggs"], 0)
        self.assertEqual(len(row["batches"]), 1)
        self.assertEqual(row["batches"][0]["batch_id"], str(traced_batch.id))
        self.assertEqual(row["batches"][0]["origin_supplier_name"], "India Farm Alpha")
        self.assertEqual(row["batches"][0]["country_of_origin_name"], "India")
        self.assertEqual(row["batches"][0]["production_number"], pb.production_number)

        # Verify salesman balance API preserves legacy 3,578 eggs
        sm_api = self.client.get(
            f"/api/v1/inventory/balances/salesman/?salesman_id={self.salesman.id}&product_id={self.product_default_unit.id}",
            **self._auth(self.owner),
        )
        self.assertEqual(sm_api.status_code, status.HTTP_200_OK)
        self.assertEqual(sm_api.data[0]["balance_eggs"], 3578)
        self.assertEqual(sm_api.data[0]["legacy_unbatched_eggs"], 3578)
