"""
Automated Tests for Owner Dashboard Credit Invoice Payment Collection.

Covers all 10 required scenarios using isolated TestCase records:
  1. Salesman creates a CREDIT invoice for assigned customer.
  2. Owner sees the credit invoice in the credit invoice list.
  3. Owner records a partial payment (50 AED on 200 AED -> 150 AED remaining, PARTIALLY_PAID).
  4. Owner records a second partial payment (75 AED -> 75 AED remaining, PARTIALLY_PAID).
  5. Owner records final payment (75 AED -> 0 AED remaining, PAID; original total_amount unchanged).
  6. Payment greater than outstanding balance is rejected (400 Bad Request).
  7. Duplicate payment request with same idempotency_key does not create duplicate records.
  8. Customer balance updates correctly after each payment.
  9. Payment is linked to the exact invoice and recorded in payment_allocations history.
 10. Unauthorized users (WAREHOUSE) cannot record payments or view credit invoices (403 Forbidden).
"""

from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    CountryOfOrigin,
    Customer,
    CustomerType,
    InvoiceStatus,
    OriginPackagingUnit,
    OriginSupplier,
    PackagingUnit,
    PackagingUnitType,
    Payment,
    Product,
    User,
    UserRole,
    Warehouse,
)


class OwnerCreditInvoiceCollectionTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner_ci@jadeed.test", password="Password123!", first_name="Owner", last_name="CI", role=UserRole.OWNER
        )
        self.salesman = User.objects.create_user(
            email="sales_ci@jadeed.test", password="Password123!", first_name="Bilal", last_name="Van", role=UserRole.SALESMAN
        )
        self.warehouse_user = User.objects.create_user(
            email="wh_ci@jadeed.test", password="Password123!", first_name="WH", last_name="CI", role=UserRole.WAREHOUSE
        )

        self.customer = Customer.objects.create(
            customer_code="CUST-CI-01",
            name="Al Noor Grocery",
            phone="+971500001234",
            area="Deira",
            customer_type=CustomerType.SHOP,
            assigned_salesman=self.salesman,
        )

        self.warehouse = Warehouse.objects.create(name="CI Depot", location="Al Aweer")
        self.tray_unit = PackagingUnit.objects.create(name=PackagingUnitType.TRAY, eggs_per_unit=30)
        self.orig_carton, _ = OriginPackagingUnit.objects.get_or_create(
            name="CARTON", defaults={"eggs_per_unit": 360, "sort_order": 1}
        )
        country = CountryOfOrigin.objects.create(name="UAE", code="AE", created_by=self.owner)
        sup = OriginSupplier.objects.create(country=country, name="UAE Farm", created_by=self.owner)
        self.product = Product.objects.create(
            product_code="CI-EGG-30",
            name="Standard Tray",
            egg_type="WHITE",
            size="MEDIUM",
            brand="Jadeed",
            default_packaging_unit=self.tray_unit,
            eggs_per_pack=30,
        )

        # Seed 10 trays to salesman van
        today = str(timezone.localdate())
        oc = self._client_for(self.owner)
        rec = oc.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.warehouse.id),
                "country_id": str(country.id),
                "supplier_id": str(sup.id),
                "batch_reference": "CI-BATCH-1",
                "packaging_unit_id": str(self.orig_carton.id),
                "eggs_per_unit": 360,
                "quantity": 1,
                "receipt_date": today,
                "idempotency_key": "ci-rec-1",
            },
            format="json",
        )
        prod = oc.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.product.id),
                "quantity_produced": 12,
                "eggs_per_pack": 30,
                "production_date": today,
                "idempotency_key": "ci-prod-1",
                "allocations": [{"source_receipt_id": rec.data["id"], "eggs_consumed": 360}],
            },
            format="json",
        )
        self.batch_id = prod.data["finished_batches"][0]["id"]
        oc.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(self.salesman.id),
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.product.id),
                "batch_id": self.batch_id,
                "quantity": 10,
                "packaging_unit_id": str(self.tray_unit.id),
                "transfer_date": today,
                "idempotency_key": "ci-issue-1",
            },
            format="json",
        )

    def _client_for(self, user):
        c = APIClient()
        token = RefreshToken.for_user(user).access_token
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {str(token)}")
        return c

    def test_1_to_10_credit_invoice_partial_payments_and_permissions(self):
        sales_client = self._client_for(self.salesman)
        owner_client = self._client_for(self.owner)
        wh_client = self._client_for(self.warehouse_user)
        today = str(timezone.localdate())

        # 1. Salesman creates a CREDIT invoice for 200.00 AED (e.g., 10 trays @ 19.0476... or 4 trays @ 47.62 + 5% VAT)
        # Let's use quantity=10, unit_price=19.05, tax_rate=0.00 -> exact 200.00? Or 10 * 19.05 = 190.50 + 5% VAT (9.53) = 200.03
        # Using tax_rate=5.00, quantity=1, unit_price=190.48 -> taxable 190.48, tax 9.52, total = 200.00 AED!
        sale_res = sales_client.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": "CREDIT",
                "idempotency_key": "ci-sale-200",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "quantity": 1,
                        "unit_price": "190.48",
                        "discount": "0.00",
                        "tax_rate": "5.00",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(sale_res.status_code, status.HTTP_201_CREATED, sale_res.data)
        inv_id = sale_res.data["invoice"]["id"]
        self.assertEqual(Decimal(sale_res.data["invoice"]["total_amount"]), Decimal("200.00"))

        # 2. Owner sees the credit invoice in Owner Dashboard credit invoice list
        list_res = owner_client.get("/api/v1/invoices/?payment_mode=CREDIT&status=ISSUED,PARTIALLY_PAID,PAID")
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        rows = list_res.data["results"] if isinstance(list_res.data, dict) else list_res.data
        inv_row = next(r for r in rows if r["id"] == inv_id)
        self.assertEqual(Decimal(inv_row["total_amount"]), Decimal("200.00"))
        self.assertEqual(Decimal(inv_row["outstanding_balance"]), Decimal("200.00"))
        self.assertEqual(inv_row["customer_name"], "Al Noor Grocery")

        # 10. Unauthorized user (WAREHOUSE) cannot view invoices or record payments
        self.assertEqual(wh_client.get("/api/v1/invoices/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            wh_client.post(
                "/api/v1/payments/",
                {
                    "customer_id": str(self.customer.id),
                    "amount": "50.00",
                    "payment_method": "CASH",
                    "payment_date": today,
                    "allocations": [{"invoice_id": inv_id, "amount": "50.00"}],
                },
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # 3. Owner records 1st partial payment: 50.00 AED -> 150.00 remaining, PARTIALLY_PAID
        p1_payload = {
            "customer_id": str(self.customer.id),
            "amount": "50.00",
            "payment_method": "CASH",
            "payment_date": today,
            "idempotency_key": "ci-pay-1",
            "allocations": [{"invoice_id": inv_id, "amount": "50.00"}],
        }
        p1 = owner_client.post("/api/v1/payments/", p1_payload, format="json")
        self.assertEqual(p1.status_code, status.HTTP_201_CREATED, p1.data)

        # 7. Duplicate payment request with same idempotency_key does not create duplicate record
        p1_dup = owner_client.post("/api/v1/payments/", p1_payload, format="json")
        self.assertEqual(p1_dup.data["id"], p1.data["id"])
        self.assertEqual(Payment.objects.count(), 1)

        inv_after_1 = owner_client.get(f"/api/v1/invoices/{inv_id}/").data
        self.assertEqual(inv_after_1["status"], InvoiceStatus.PARTIALLY_PAID)
        self.assertEqual(Decimal(inv_after_1["total_amount"]), Decimal("200.00"))
        self.assertEqual(Decimal(inv_after_1["total_paid"]), Decimal("50.00"))
        self.assertEqual(Decimal(inv_after_1["outstanding_balance"]), Decimal("150.00"))

        # 8. Customer balance updates to 150.00 AED
        bal1 = owner_client.get(f"/api/v1/customers/{self.customer.id}/balance/").data
        self.assertEqual(Decimal(str(bal1["outstanding_balance"])), Decimal("150.00"))

        # 4. Owner records 2nd partial payment: 75.00 AED -> 75.00 remaining, PARTIALLY_PAID
        p2 = owner_client.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "75.00",
                "payment_method": "CARD",
                "payment_date": today,
                "idempotency_key": "ci-pay-2",
                "allocations": [{"invoice_id": inv_id, "amount": "75.00"}],
            },
            format="json",
        )
        self.assertEqual(p2.status_code, status.HTTP_201_CREATED, p2.data)
        inv_after_2 = owner_client.get(f"/api/v1/invoices/{inv_id}/").data
        self.assertEqual(inv_after_2["status"], InvoiceStatus.PARTIALLY_PAID)
        self.assertEqual(Decimal(inv_after_2["outstanding_balance"]), Decimal("75.00"))

        # 6. Payment greater than outstanding (e.g., 80.00 > 75.00) is rejected
        overpay = owner_client.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "80.00",
                "payment_method": "CASH",
                "payment_date": today,
                "idempotency_key": "ci-pay-over",
                "allocations": [{"invoice_id": inv_id, "amount": "80.00"}],
            },
            format="json",
        )
        self.assertEqual(overpay.status_code, status.HTTP_400_BAD_REQUEST)

        # 5. Owner records 3rd payment: 75.00 AED -> 0.00 remaining, PAID; original amount still 200.00
        p3 = owner_client.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "75.00",
                "payment_method": "BANK_TRANSFER",
                "payment_date": today,
                "idempotency_key": "ci-pay-3",
                "allocations": [{"invoice_id": inv_id, "amount": "75.00"}],
            },
            format="json",
        )
        self.assertEqual(p3.status_code, status.HTTP_201_CREATED, p3.data)

        inv_final = owner_client.get(f"/api/v1/invoices/{inv_id}/").data
        self.assertEqual(inv_final["status"], InvoiceStatus.PAID)
        self.assertEqual(Decimal(inv_final["total_amount"]), Decimal("200.00"))
        self.assertEqual(Decimal(inv_final["total_paid"]), Decimal("200.00"))
        self.assertEqual(Decimal(inv_final["outstanding_balance"]), Decimal("0.00"))

        # 9. Payment history linked to exact invoice with 3 allocations and received_by_name
        self.assertEqual(len(inv_final["payment_allocations"]), 3)
        self.assertEqual(inv_final["payment_allocations"][0]["received_by_name"], "Owner CI")

        # 8. Customer balance is now 0.00 AED
        bal_final = owner_client.get(f"/api/v1/customers/{self.customer.id}/balance/").data
        self.assertEqual(Decimal(str(bal_final["outstanding_balance"])), Decimal("0.00"))
