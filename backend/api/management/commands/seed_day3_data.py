"""
Management command to seed Day 3 CRM data:
Packaging units, Products, Pricing, Customers, and Suppliers.

Usage:
    python manage.py seed_day3_data
"""

from decimal import Decimal
from django.core.management.base import BaseCommand
from api.models import (
    Customer,
    CustomerType,
    EggSize,
    EggType,
    PackagingUnit,
    PackagingUnitType,
    Product,
    ProductPrice,
    Supplier,
    User,
    UserRole,
)


class Command(BaseCommand):
    help = "Seeds standard packaging units, products, pricing, customers, and suppliers."

    def handle(self, *args, **options):
        self.stdout.write("Seeding Day 3 CRM records...")

        # 1. Packaging Units
        units_data = [
            (PackagingUnitType.TRAY, 30),
            (PackagingUnitType.CARTON, 360),
            (PackagingUnitType.BOX, 180),
            (PackagingUnitType.CRATE, 210),
            (PackagingUnitType.PIECE, 1),
        ]
        created_units = {}
        for name, eggs in units_data:
            unit, created = PackagingUnit.objects.get_or_create(
                name=name,
                defaults={"eggs_per_unit": eggs, "is_active": True},
            )
            created_units[name] = unit
            status_text = "Created" if created else "Existing"
            self.stdout.write(f"  {status_text} packaging unit: {unit}")

        # 2. Products
        products_data = [
            {
                "product_code": "PRD-0001",
                "name": "White Table Eggs — Large",
                "egg_type": EggType.WHITE,
                "size": EggSize.LARGE,
                "brand": "Al Jazira",
                "description": "Premium Grade A fresh white table eggs, minimum weight 63g.",
                "prices": [
                    (PackagingUnitType.TRAY, Decimal("18.50"), Decimal("15.00")),
                    (PackagingUnitType.CARTON, Decimal("210.00"), Decimal("175.00")),
                    (PackagingUnitType.BOX, Decimal("108.00"), Decimal("90.00")),
                ],
            },
            {
                "product_code": "PRD-0002",
                "name": "White Table Eggs — Medium",
                "egg_type": EggType.WHITE,
                "size": EggSize.MEDIUM,
                "brand": "Al Jazira",
                "description": "Fresh white table eggs, average weight 53g-63g.",
                "prices": [
                    (PackagingUnitType.TRAY, Decimal("16.50"), Decimal("13.50")),
                    (PackagingUnitType.CARTON, Decimal("190.00"), Decimal("160.00")),
                ],
            },
            {
                "product_code": "PRD-0003",
                "name": "Brown Farm Eggs — Large",
                "egg_type": EggType.BROWN,
                "size": EggSize.LARGE,
                "brand": "Al Jazira Gold",
                "description": "Farm-fresh rich yolk brown eggs, large grade.",
                "prices": [
                    (PackagingUnitType.TRAY, Decimal("21.00"), Decimal("17.00")),
                    (PackagingUnitType.CARTON, Decimal("240.00"), Decimal("200.00")),
                ],
            },
            {
                "product_code": "PRD-0004",
                "name": "Brown Farm Eggs — Medium",
                "egg_type": EggType.BROWN,
                "size": EggSize.MEDIUM,
                "brand": "Al Jazira Gold",
                "description": "Farm-fresh brown eggs, medium grade.",
                "prices": [
                    (PackagingUnitType.TRAY, Decimal("19.00"), Decimal("15.50")),
                    (PackagingUnitType.CARTON, Decimal("220.00"), Decimal("185.00")),
                ],
            },
        ]

        for p_data in products_data:
            prices = p_data.pop("prices")
            code = p_data["product_code"]
            product, created = Product.objects.get_or_create(
                product_code=code,
                defaults=p_data,
            )
            p_status = "Created" if created else "Existing"
            self.stdout.write(f"  {p_status} product: {product}")

            for u_type, sell_p, buy_p in prices:
                unit = created_units.get(u_type)
                if unit:
                    ProductPrice.objects.get_or_create(
                        product=product,
                        packaging_unit=unit,
                        defaults={
                            "selling_price": sell_p,
                            "purchase_price": buy_p,
                            "currency": "AED",
                            "is_active": True,
                        },
                    )

        # 3. Salesman lookup for assignment
        salesman = User.objects.filter(role=UserRole.SALESMAN).first()

        # 4. Customers
        customers_data = [
            {
                "customer_code": "CUST-0001",
                "name": "Al Madina Supermarket LLC",
                "contact_person": "Shamsudheen",
                "phone": "+971501234111",
                "email": "almadina@store.ae",
                "address": "Building 14, Al Barsha 1, Dubai",
                "area": "Al Barsha, Dubai",
                "customer_type": CustomerType.SUPERMARKET,
                "credit_limit": Decimal("5000.00"),
                "assigned_salesman": salesman,
            },
            {
                "customer_code": "CUST-0002",
                "name": "Daily Fresh Grocery",
                "contact_person": "Muhammad Rafiq",
                "phone": "+971502345222",
                "email": "dailyfresh@gmail.com",
                "address": "Shop 4, Al Muraqqabat Street, Deira",
                "area": "Deira, Dubai",
                "customer_type": CustomerType.SHOP,
                "credit_limit": Decimal("2000.00"),
                "assigned_salesman": salesman,
            },
            {
                "customer_code": "CUST-0003",
                "name": "Royal Golden Cafeteria",
                "contact_person": "Nasser Ali",
                "phone": "+971503456333",
                "email": "goldencafeteria@yahoo.com",
                "address": "Behind Post Office, Al Karama",
                "area": "Karama, Dubai",
                "customer_type": CustomerType.RESTAURANT,
                "credit_limit": Decimal("3000.00"),
                "assigned_salesman": salesman,
            },
            {
                "customer_code": "CUST-0004",
                "name": "Emirates Wholesale Foodstuff",
                "contact_person": "Haji Abdullah",
                "phone": "+971504567444",
                "email": "orders@emirateswholesale.ae",
                "address": "Industrial Area 10, Sharjah",
                "area": "Sharjah Industrial",
                "customer_type": CustomerType.WHOLESALER,
                "credit_limit": Decimal("15000.00"),
                "assigned_salesman": None,
            },
        ]

        for c_data in customers_data:
            code = c_data["customer_code"]
            c_obj, created = Customer.objects.get_or_create(
                customer_code=code,
                defaults=c_data,
            )
            c_status = "Created" if created else "Existing"
            self.stdout.write(f"  {c_status} customer: {c_obj}")

        # 5. Suppliers
        suppliers_data = [
            {
                "supplier_code": "SUP-0001",
                "name": "Al Ain Poultry & Egg Farms",
                "contact_person": "Eng. Khalid",
                "phone": "+97137812000",
                "email": "supply@alainpoultry.ae",
                "address": "Al Hayer Road, Al Ain",
            },
            {
                "supplier_code": "SUP-0002",
                "name": "Gulf Golden Eggs Hatchery",
                "contact_person": "Dr. Tariq",
                "phone": "+97172284000",
                "email": "sales@gulfgoldeneggs.ae",
                "address": "Al Nakheel, Ras Al Khaimah",
            },
        ]

        for s_data in suppliers_data:
            code = s_data["supplier_code"]
            s_obj, created = Supplier.objects.get_or_create(
                supplier_code=code,
                defaults=s_data,
            )
            s_status = "Created" if created else "Existing"
            self.stdout.write(f"  {s_status} supplier: {s_obj}")

        self.stdout.write(self.style.SUCCESS("Day 3 CRM data seeded successfully!"))
