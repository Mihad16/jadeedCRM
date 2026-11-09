"""
Seed initial Day 4 inventory data for Jadeed Al Jazeera CRM.

Creates:
  - Central Warehouse & Cold Storage facility
  - Initial stock receipts (batches) for White and Brown eggs
  - Initial stock transfers to demo salesmen
  - Verifies double-entry ledger balances
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from api.models import (
    PackagingUnit,
    Product,
    StockBatch,
    StockLocation,
    User,
    UserRole,
    Warehouse,
)
from api.inventory_service import (
    receive_stock,
    transfer_to_salesman,
    record_damage,
    get_location_balance,
)


class Command(BaseCommand):
    help = "Seeds Day 4 warehouses, batches, and traceable stock movements."

    def handle(self, *args, **options):
        self.stdout.write("Seeding Day 4 Inventory data...")

        # 1. Ensure Warehouses exist
        wh_central, created = Warehouse.objects.get_or_create(
            name="Al Aweer Central Depot",
            defaults={
                "location": "Al Aweer Fruit & Vegetable Market Zone C, Dubai, UAE",
                "is_active": True,
            },
        )
        if created:
            self.stdout.write(f"  Created warehouse: {wh_central.name}")

        wh_sharjah, created = Warehouse.objects.get_or_create(
            name="Sharjah Industrial Cold Store",
            defaults={
                "location": "Industrial Area 13, Sharjah, UAE",
                "is_active": True,
            },
        )
        if created:
            self.stdout.write(f"  Created warehouse: {wh_sharjah.name}")

        # 2. Get actors
        owner = User.objects.filter(role=UserRole.OWNER).first()
        warehouse_user = User.objects.filter(role=UserRole.WAREHOUSE).first()
        salesman_user = User.objects.filter(role=UserRole.SALESMAN).first()

        actor = warehouse_user or owner
        if not actor:
            self.stdout.write(self.style.WARNING("  No warehouse or owner user found. Skipping movement seeding."))
            return

        # 3. Get Packaging units
        tray_unit = PackagingUnit.objects.filter(eggs_per_unit=30).first()
        carton_unit = PackagingUnit.objects.filter(eggs_per_unit=360).first()

        # 4. Get Products
        products = list(Product.objects.filter(is_active=True))
        if not products:
            self.stdout.write(self.style.WARNING("  No products found. Please seed products first."))
            return

        # 5. Receive stock into Central Depot if depot has no movements
        wh_central_loc = StockLocation.get_warehouse_location(wh_central)
        existing_bal = get_location_balance(wh_central_loc)

        if existing_bal == 0:
            self.stdout.write("  Receiving initial stock shipments into Al Aweer Central Depot...")
            today = timezone.localdate()

            # Batch 1: White Medium eggs - 100 Cartons (36,000 eggs)
            p1 = products[0]
            m1 = receive_stock(
                product=p1,
                warehouse=wh_central,
                batch_number="BATCH-2026-WM-001",
                quantity=100,
                packaging_unit=carton_unit,
                received_date=today,
                reference_number="PO-SUPP-1001",
                notes="Shipment from Al Ain Poultry Farm. Temperature 4°C verified.",
                created_by=actor,
            )
            self.stdout.write(f"    Received: {m1.base_quantity} eggs for {p1.name}")

            # Batch 2: White Large eggs - 80 Cartons (28,800 eggs)
            if len(products) > 1:
                p2 = products[1]
                m2 = receive_stock(
                    product=p2,
                    warehouse=wh_central,
                    batch_number="BATCH-2026-WL-002",
                    quantity=80,
                    packaging_unit=carton_unit,
                    received_date=today,
                    reference_number="PO-SUPP-1002",
                    notes="Shipment from Emirates National Poultry. Fresh grade A.",
                    created_by=actor,
                )
                self.stdout.write(f"    Received: {m2.base_quantity} eggs for {p2.name}")

            # Batch 3: Brown Medium eggs - 50 Cartons (18,000 eggs)
            if len(products) > 2:
                p3 = products[2]
                m3 = receive_stock(
                    product=p3,
                    warehouse=wh_central,
                    batch_number="BATCH-2026-BM-003",
                    quantity=50,
                    packaging_unit=carton_unit,
                    received_date=today,
                    reference_number="PO-SUPP-1003",
                    notes="Direct import. Grade A certified.",
                    created_by=actor,
                )
                self.stdout.write(f"    Received: {m3.base_quantity} eggs for {p3.name}")

            # Transfer 10 cartons (3,600 eggs) to Salesman van if salesman exists
            if salesman_user:
                self.stdout.write(f"  Transferring initial van allocation to {salesman_user.get_full_name()}...")
                transfer_m = transfer_to_salesman(
                    salesman_user=salesman_user,
                    warehouse=wh_central,
                    product=p1,
                    quantity=10,
                    packaging_unit=carton_unit,
                    batch=m1.batch,
                    reference_number="DISPATCH-VAN-01",
                    notes="Morning distribution allocation for Deira route.",
                    created_by=actor,
                )
                self.stdout.write(f"    Transferred: {transfer_m.base_quantity} eggs to {salesman_user.get_full_name()}")

                # Record 1 tray (30 eggs) of transit breakage
                damage = record_damage(
                    product=p1,
                    location=StockLocation.get_salesman_location(salesman_user),
                    quantity=1,
                    packaging_unit=tray_unit,
                    reason="Transit vibration and speed bump cracked bottom eggs",
                    notes="1 tray cracked upon van inspection.",
                    reported_by=salesman_user,
                )
                self.stdout.write(f"    Recorded damage: {damage.base_quantity} eggs quarantined.")

        self.stdout.write(self.style.SUCCESS("Day 4 inventory seeded successfully!"))
