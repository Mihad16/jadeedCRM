"""
Seed Day 5 sales orders, deliveries, direct van sales, and VAT invoices for Jadeed Al Jazeera CRM.
"""

from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from api.models import (
    Customer,
    Delivery,
    Invoice,
    OrderStatus,
    PackagingUnit,
    Product,
    ProductPrice,
    SalesOrder,
    SalesType,
    User,
    UserRole,
    Warehouse,
)
from api.inventory_service import (
    transfer_to_salesman,
    get_location_balance,
)
from api.sales_service import (
    create_sales_order,
    approve_sales_order,
    prepare_sales_order,
    create_delivery,
    create_direct_sale,
)


class Command(BaseCommand):
    help = "Seeds Day 5 Sales Orders, Deliveries, Direct Sales, and Tax Invoices."

    def handle(self, *args, **options):
        self.stdout.write("Seeding Day 5 Sales and Invoices data...")

        owner = User.objects.filter(role=UserRole.OWNER).first()
        manager = User.objects.filter(role=UserRole.MANAGER).first()
        salesman_1 = User.objects.filter(role=UserRole.SALESMAN).first()
        salesman_2 = User.objects.filter(role=UserRole.SALESMAN).exclude(id=salesman_1.id if salesman_1 else None).first() or salesman_1
        wh_user = User.objects.filter(role=UserRole.WAREHOUSE).first() or manager
        warehouse = Warehouse.objects.filter(is_active=True).first()

        if not salesman_1 or not warehouse:
            self.stdout.write(self.style.ERROR("Required salesman or warehouse missing. Run previous seed commands first."))
            return

        customers = list(Customer.objects.filter(is_active=True)[:4])
        if not customers:
            self.stdout.write(self.style.ERROR("No customers found. Run seed_day3_data first."))
            return

        cust_supermarket = customers[0]
        cust_restaurant = customers[1] if len(customers) > 1 else customers[0]
        cust_shop = customers[2] if len(customers) > 2 else customers[0]

        prod_white = Product.objects.filter(egg_type="WHITE").first() or Product.objects.first()
        prod_brown = Product.objects.filter(egg_type="BROWN").first() or Product.objects.last()

        tray = PackagingUnit.objects.filter(name="TRAY").first()
        carton = PackagingUnit.objects.filter(name="CARTON").first()

        if not prod_white or not carton:
            self.stdout.write(self.style.ERROR("Products or packaging units missing."))
            return

        # 1. Order 1: Pending Order (Awaiting Manager Approval)
        if not SalesOrder.objects.filter(order_number__contains="DEMO-PENDING").exists():
            order1 = create_sales_order(
                customer=cust_supermarket,
                salesman=salesman_1,
                items_data=[
                    {
                        "product_id": str(prod_white.id),
                        "packaging_unit_id": str(carton.id),
                        "quantity": 5,
                        "unit_price": Decimal("180.00"),
                        "discount": Decimal("0.00"),
                        "tax_rate": Decimal("5.00"),
                    },
                    {
                        "product_id": str(prod_brown.id),
                        "packaging_unit_id": str(tray.id) if tray else None,
                        "quantity": 10,
                        "unit_price": Decimal("18.00"),
                        "discount": Decimal("0.00"),
                        "tax_rate": Decimal("5.00"),
                    },
                ],
                notes="Demo pending order awaiting manager approval",
                created_by=salesman_1,
            )
            self.stdout.write(self.style.SUCCESS(f"  Created Pending Order: {order1.order_number} (Total: AED {order1.total_amount})"))

        # 2. Order 2: Approved Order (Ready for Warehouse Preparation)
        if not SalesOrder.objects.filter(order_number__contains="DEMO-APPROVED").exists():
            order2 = create_sales_order(
                customer=cust_restaurant,
                salesman=salesman_2,
                items_data=[
                    {
                        "product_id": str(prod_white.id),
                        "packaging_unit_id": str(carton.id),
                        "quantity": 4,
                        "unit_price": Decimal("180.00"),
                        "discount": Decimal("20.00"),
                        "tax_rate": Decimal("5.00"),
                    }
                ],
                notes="Demo approved order ready for packing",
                created_by=salesman_2,
            )
            approve_sales_order(order2, approved_by=manager or owner)
            self.stdout.write(self.style.SUCCESS(f"  Created Approved Order: {order2.order_number} (Total: AED {order2.total_amount})"))

        # 3. Order 3: Fully Delivered with Tax Invoice
        if not SalesOrder.objects.filter(order_number__contains="DEMO-DELIVERED").exists():
            order3 = create_sales_order(
                customer=cust_shop,
                salesman=salesman_1,
                items_data=[
                    {
                        "product_id": str(prod_white.id),
                        "packaging_unit_id": str(carton.id),
                        "quantity": 2,
                        "unit_price": Decimal("180.00"),
                        "discount": Decimal("0.00"),
                        "tax_rate": Decimal("5.00"),
                    }
                ],
                notes="Demo dispatched order",
                created_by=salesman_1,
            )
            approve_sales_order(order3, approved_by=manager or owner)
            prepare_sales_order(order3)
            del_item = order3.items.first()
            delivery, invoice = create_delivery(
                order=order3,
                items_delivered_data=[{"order_item_id": str(del_item.id), "quantity_delivered": 2}],
                warehouse=warehouse,
                delivered_by=wh_user,
                notes="Full warehouse delivery dispatch",
            )
            self.stdout.write(self.style.SUCCESS(
                f"  Delivered Order {order3.order_number} -> Delivery {delivery.delivery_number} -> Invoice {invoice.invoice_number} (AED {invoice.total_amount})"
            ))

        # 4. Direct Van Sale (Instant On-the-spot delivery)
        if not SalesOrder.objects.filter(sales_type=SalesType.DIRECT_SALE).exists():
            try:
                from api.models import StockLocation
                sm_loc = StockLocation.get_salesman_location(salesman_1)
                van_bal = get_location_balance(sm_loc, prod_white)
                if van_bal < 360:
                    transfer_to_salesman(
                        salesman_user=salesman_1,
                        warehouse=warehouse,
                        product=prod_white,
                        quantity=5,
                        packaging_unit=carton,
                        notes="Seed stock for direct van sale demonstration",
                        created_by=wh_user,
                    )
                    self.stdout.write(self.style.SUCCESS("  Transferred 5 cartons to Salesman 1 van for spot sales"))

                ds_order, ds_del, ds_inv = create_direct_sale(
                    customer=cust_supermarket,
                    salesman=salesman_1,
                    items_data=[
                        {
                            "product_id": str(prod_white.id),
                            "packaging_unit_id": str(carton.id),
                            "quantity": 1,
                            "unit_price": Decimal("180.00"),
                            "discount": Decimal("5.00"),
                            "tax_rate": Decimal("5.00"),
                        }
                    ],
                    notes="Direct spot delivery from Salesman Van",
                    created_by=salesman_1,
                )
                self.stdout.write(self.style.SUCCESS(
                    f"  Direct Van Sale: Order {ds_order.order_number} -> Invoice {ds_inv.invoice_number} (AED {ds_inv.total_amount})"
                ))
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"  Direct sale skip: {e}"))

        self.stdout.write(self.style.SUCCESS("Day 5 seeding finished successfully!"))
