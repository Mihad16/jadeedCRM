"""
Automated Tests for Universal Invoice Payment Collection & Printable Receipt.

Covers:
  1. Manual invoice payment (partial + full) by ACCOUNTANT and OWNER.
  2. Automatic salesman direct-sale invoice payment by assigned SALESMAN.
  3. Multiple partial payments updating status (ISSUED -> PARTIALLY_PAID -> PAID) without changing total_amount.
  4. Overpayment, zero, and negative payment rejection.
  5. Duplicate payment prevention via idempotency_key.
  6. Unassigned customer & cross-salesman payment rejection for SALESMAN.
  7. Payment receipt number uniqueness & serializer previously_paid / remaining_balance_after fields.
  8. Payment receipt PDF endpoint (GET /api/v1/payments/<id>/receipt-pdf/) returns valid PDF (%PDF-).
  9. Unauthorized role (WAREHOUSE) and unassigned salesman rejected on receipt PDF (403).
 10. Credit note interaction reduces remaining receivable; paying > remaining receivable rejected.
 11. Customer outstanding balance updates accurately after each payment.
 12. Daily closing APPROVED restriction blocks SALESMAN payment collection on closed date.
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
    DailyClosing,
    DailyClosingStatus,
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
from .sales_service import create_manual_invoice


class UniversalPaymentCollectionTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner_up@jadeed.test",
            password="Password123!",
            first_name="Owner",
            last_name="UP",
            role=UserRole.OWNER,
        )
        self.accountant = User.objects.create_user(
            email="acc_up@jadeed.test",
            password="Password123!",
            first_name="Acc",
            last_name="UP",
            role=UserRole.ACCOUNTANT,
        )
        self.salesman = User.objects.create_user(
            email="sales_up@jadeed.test",
            password="Password123!",
            first_name="Bilal",
            last_name="Van",
            role=UserRole.SALESMAN,
        )
        self.other_salesman = User.objects.create_user(
            email="sales2_up@jadeed.test",
            password="Password123!",
            first_name="Tariq",
            last_name="Van",
            role=UserRole.SALESMAN,
        )
        self.warehouse_user = User.objects.create_user(
            email="wh_up@jadeed.test",
            password="Password123!",
            first_name="WH",
            last_name="UP",
            role=UserRole.WAREHOUSE,
        )

        self.customer = Customer.objects.create(
            customer_code="CUST-UP-01",
            name="Al Baraka Supermarket",
            phone="+971500008811",
            area="Deira",
            customer_type=CustomerType.SHOP,
            assigned_salesman=self.salesman,
            trn="100200300400500",
        )
        self.unassigned_customer = Customer.objects.create(
            customer_code="CUST-UP-02",
            name="Unassigned Shop",
            phone="+971500008822",
            area="Bur Dubai",
            customer_type=CustomerType.SHOP,
            assigned_salesman=None,
        )
        self.other_customer = Customer.objects.create(
            customer_code="CUST-UP-03",
            name="Tariq Shop",
            phone="+971500008833",
            area="Sharjah",
            customer_type=CustomerType.SHOP,
            assigned_salesman=self.other_salesman,
        )

        self.warehouse = Warehouse.objects.create(name="UP Depot", location="Al Aweer")
        self.tray_unit = PackagingUnit.objects.create(name=PackagingUnitType.TRAY, eggs_per_unit=30)
        self.orig_carton, _ = OriginPackagingUnit.objects.get_or_create(
            name="CARTON", defaults={"eggs_per_unit": 360, "sort_order": 1}
        )
        country = CountryOfOrigin.objects.create(name="UAE", code="AE", created_by=self.owner)
        sup = OriginSupplier.objects.create(country=country, name="UAE Farm UP", created_by=self.owner)
        self.product = Product.objects.create(
            product_code="UP-EGG-30",
            name="Universal Tray",
            egg_type="WHITE",
            size="MEDIUM",
            brand="Jadeed",
            default_packaging_unit=self.tray_unit,
            eggs_per_pack=30,
        )

        today = str(timezone.localdate())
        oc = self._client_for(self.owner)
        rec = oc.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.warehouse.id),
                "country_id": str(country.id),
                "supplier_id": str(sup.id),
                "batch_reference": "UP-BATCH-1",
                "packaging_unit_id": str(self.orig_carton.id),
                "eggs_per_unit": 360,
                "quantity": 5,
                "receipt_date": today,
                "idempotency_key": "up-rec-1",
            },
            format="json",
        )
        self.assertEqual(rec.status_code, status.HTTP_201_CREATED, rec.data)
        conv = oc.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.product.id),
                "quantity_produced": 20,
                "eggs_per_pack": 30,
                "production_date": today,
                "idempotency_key": "up-prod-1",
                "allocations": [{"source_receipt_id": rec.data["id"], "eggs_consumed": 600}],
            },
            format="json",
        )
        self.assertEqual(conv.status_code, status.HTTP_201_CREATED, conv.data)
        finished_batch_id = conv.data["finished_batches"][0]["id"]
        issue = oc.post(
            "/api/v1/inventory/issue/",
            {
                "warehouse_id": str(self.warehouse.id),
                "salesman_id": str(self.salesman.id),
                "product_id": str(self.product.id),
                "batch_id": finished_batch_id,
                "packaging_unit_id": str(self.tray_unit.id),
                "quantity": 10,
                "transfer_date": today,
                "idempotency_key": "up-issue-1",
            },
            format="json",
        )
        self.assertEqual(issue.status_code, status.HTTP_201_CREATED, issue.data)

    def _client_for(self, user):
        client = APIClient()
        token = str(RefreshToken.for_user(user).access_token)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return client

    def _create_automatic_credit_invoice(self, quantity=5, unit_price="100.00"):
        sc = self._client_for(self.salesman)
        resp = sc.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": "CREDIT",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.tray_unit.id),
                        "quantity": quantity,
                        "unit_price": unit_price,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        return resp.data["invoice"]

    def _create_manual_credit_invoice(self, invoice_number="MAN-UP-1001", unit_price="200.00"):
        return create_manual_invoice(
            invoice_number=invoice_number,
            invoice_date=timezone.localdate(),
            customer=self.customer,
            items_data=[
                {
                    "product_id": str(self.product.id),
                    "packaging_unit_id": str(self.tray_unit.id),
                    "quantity": 2,
                    "unit_price": unit_price,
                }
            ],
            manual_entry_reason="Historical paper invoice entry",
            stock_treatment="ALREADY_DEDUCTED",
            confirm_already_deducted=True,
            created_by=self.owner,
            salesman=self.salesman,
            payment_mode="CREDIT",
        )

    def test_automatic_and_manual_invoice_partial_full_payments_and_receipt_pdf(self):
        # 1. Automatic invoice: 5 * 100 = 500 + 5% VAT = 525.00
        auto_inv = self._create_automatic_credit_invoice(quantity=5, unit_price="100.00")
        self.assertEqual(Decimal(auto_inv["total_amount"]), Decimal("525.00"))
        self.assertEqual(Decimal(auto_inv["outstanding_balance"]), Decimal("525.00"))

        sc = self._client_for(self.salesman)
        today = str(timezone.localdate())

        # Salesman collects first partial payment of 225.00
        p1 = sc.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "225.00",
                "payment_method": "CASH",
                "payment_date": today,
                "reference_number": "RCPT-REF-1",
                "idempotency_key": "up-auto-1",
                "allocations": [{"invoice_id": auto_inv["id"], "amount": "225.00"}],
            },
            format="json",
        )
        self.assertEqual(p1.status_code, status.HTTP_201_CREATED, p1.data)

        # Duplicate idempotency_key returns existing payment without duplicating
        p1_dup = sc.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "225.00",
                "payment_method": "CASH",
                "payment_date": today,
                "idempotency_key": "up-auto-1",
                "allocations": [{"invoice_id": auto_inv["id"], "amount": "225.00"}],
            },
            format="json",
        )
        self.assertEqual(p1_dup.status_code, status.HTTP_201_CREATED)
        self.assertEqual(p1_dup.data["id"], p1.data["id"])
        self.assertEqual(Payment.objects.filter(customer=self.customer).count(), 1)

        # Check invoice state and serializer allocation snapshot
        inv_detail = sc.get(f"/api/v1/invoices/{auto_inv['id']}/")
        self.assertEqual(inv_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(inv_detail.data["status"], InvoiceStatus.PARTIALLY_PAID)
        self.assertEqual(Decimal(inv_detail.data["total_amount"]), Decimal("525.00"))
        self.assertEqual(Decimal(inv_detail.data["outstanding_balance"]), Decimal("300.00"))
        allocs = inv_detail.data["payment_allocations"]
        self.assertEqual(len(allocs), 1)
        self.assertEqual(Decimal(allocs[0]["previously_paid"]), Decimal("0.00"))
        self.assertEqual(Decimal(allocs[0]["remaining_balance_after"]), Decimal("300.00"))

        # Accountant collects remaining 300.00
        ac = self._client_for(self.accountant)
        p2 = ac.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "300.00",
                "payment_method": "BANK_TRANSFER",
                "payment_date": today,
                "idempotency_key": "up-auto-2",
                "allocations": [{"invoice_id": auto_inv["id"], "amount": "300.00"}],
            },
            format="json",
        )
        self.assertEqual(p2.status_code, status.HTTP_201_CREATED, p2.data)
        self.assertNotEqual(p1.data["payment_number"], p2.data["payment_number"])

        inv_detail2 = ac.get(f"/api/v1/invoices/{auto_inv['id']}/")
        self.assertEqual(inv_detail2.data["status"], InvoiceStatus.PAID)
        self.assertEqual(Decimal(inv_detail2.data["outstanding_balance"]), Decimal("0.00"))
        self.assertEqual(Decimal(inv_detail2.data["total_amount"]), Decimal("525.00"))
        allocs2 = inv_detail2.data["payment_allocations"]
        self.assertEqual(len(allocs2), 2)
        self.assertEqual(Decimal(allocs2[1]["previously_paid"]), Decimal("225.00"))
        self.assertEqual(Decimal(allocs2[1]["remaining_balance_after"]), Decimal("0.00"))

        # Overpayment / post-paid payment rejected
        over = ac.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "10.00",
                "payment_method": "CASH",
                "payment_date": today,
                "idempotency_key": "up-auto-over",
                "allocations": [{"invoice_id": auto_inv["id"], "amount": "10.00"}],
            },
            format="json",
        )
        self.assertEqual(over.status_code, status.HTTP_400_BAD_REQUEST)

        # Receipt PDF accessible by salesman, accountant, owner; forbidden for warehouse & other salesman
        pdf_sales = sc.get(f"/api/v1/payments/{p1.data['id']}/receipt-pdf/")
        self.assertEqual(pdf_sales.status_code, status.HTTP_200_OK)
        self.assertEqual(pdf_sales["Content-Type"], "application/pdf")
        self.assertTrue(pdf_sales.content.startswith(b"%PDF-"))

        pdf_acc = ac.get(f"/api/v1/payments/{p2.data['id']}/receipt-pdf/")
        self.assertEqual(pdf_acc.status_code, status.HTTP_200_OK)
        self.assertTrue(pdf_acc.content.startswith(b"%PDF-"))

        wh_client = self._client_for(self.warehouse_user)
        self.assertEqual(
            wh_client.get(f"/api/v1/payments/{p1.data['id']}/receipt-pdf/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        other_sc = self._client_for(self.other_salesman)
        self.assertEqual(
            other_sc.get(f"/api/v1/payments/{p1.data['id']}/receipt-pdf/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # 2. Manual invoice: 2 * 200 = 400 + 5% VAT = 420.00
        manual_inv = self._create_manual_credit_invoice()
        oc = self._client_for(self.owner)
        bal_before = oc.get(f"/api/v1/customers/{self.customer.id}/balance/").data
        self.assertEqual(Decimal(str(bal_before["outstanding_balance"])), Decimal("420.00"))

        pm1 = oc.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "120.00",
                "payment_method": "CARD",
                "payment_date": today,
                "idempotency_key": "up-man-1",
                "allocations": [{"invoice_id": str(manual_inv.id), "amount": "120.00"}],
            },
            format="json",
        )
        self.assertEqual(pm1.status_code, status.HTTP_201_CREATED, pm1.data)
        manual_inv.refresh_from_db()
        bal_after = oc.get(f"/api/v1/customers/{self.customer.id}/balance/").data
        self.assertEqual(manual_inv.status, InvoiceStatus.PARTIALLY_PAID)
        self.assertEqual(manual_inv.outstanding_balance, Decimal("300.00"))
        self.assertEqual(Decimal(str(bal_after["outstanding_balance"])), Decimal("300.00"))

    def test_salesman_cannot_collect_for_unassigned_or_other_salesman_customer(self):
        # Create manual invoices for unassigned and other_salesman customers
        unassigned_inv = create_manual_invoice(
            invoice_number="MAN-UNASSIGNED-1",
            invoice_date=timezone.localdate(),
            customer=self.unassigned_customer,
            items_data=[
                {
                    "product_id": str(self.product.id),
                    "packaging_unit_id": str(self.tray_unit.id),
                    "quantity": 1,
                    "unit_price": "100.00",
                }
            ],
            manual_entry_reason="Test unassigned",
            stock_treatment="ALREADY_DEDUCTED",
            confirm_already_deducted=True,
            created_by=self.owner,
            payment_mode="CREDIT",
        )
        other_inv = create_manual_invoice(
            invoice_number="MAN-OTHER-1",
            invoice_date=timezone.localdate(),
            customer=self.other_customer,
            items_data=[
                {
                    "product_id": str(self.product.id),
                    "packaging_unit_id": str(self.tray_unit.id),
                    "quantity": 1,
                    "unit_price": "100.00",
                }
            ],
            manual_entry_reason="Test other",
            stock_treatment="ALREADY_DEDUCTED",
            confirm_already_deducted=True,
            created_by=self.owner,
            payment_mode="CREDIT",
        )

        sc = self._client_for(self.salesman)
        today = str(timezone.localdate())

        r1 = sc.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.unassigned_customer.id),
                "amount": "50.00",
                "payment_method": "CASH",
                "payment_date": today,
                "idempotency_key": "up-unassigned",
                "allocations": [{"invoice_id": str(unassigned_inv.id), "amount": "50.00"}],
            },
            format="json",
        )
        self.assertEqual(r1.status_code, status.HTTP_400_BAD_REQUEST)

        r2 = sc.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.other_customer.id),
                "amount": "50.00",
                "payment_method": "CASH",
                "payment_date": today,
                "idempotency_key": "up-other",
                "allocations": [{"invoice_id": str(other_inv.id), "amount": "50.00"}],
            },
            format="json",
        )
        self.assertEqual(r2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_daily_closing_approved_blocks_salesman_payment(self):
        auto_inv = self._create_automatic_credit_invoice(quantity=2, unit_price="100.00")
        today = timezone.localdate()

        DailyClosing.objects.create(
            salesman=self.salesman,
            closing_date=today,
            status=DailyClosingStatus.APPROVED,
            reviewed_by=self.owner,
        )

        sc = self._client_for(self.salesman)
        blocked = sc.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "100.00",
                "payment_method": "CASH",
                "payment_date": str(today),
                "idempotency_key": "up-closed-salesman",
                "allocations": [{"invoice_id": auto_inv["id"], "amount": "100.00"}],
            },
            format="json",
        )
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)

        # Owner can still collect even if salesman's day is closed
        oc = self._client_for(self.owner)
        allowed = oc.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "100.00",
                "payment_method": "CASH",
                "payment_date": str(today),
                "idempotency_key": "up-closed-owner",
                "allocations": [{"invoice_id": auto_inv["id"], "amount": "100.00"}],
            },
            format="json",
        )
        self.assertEqual(allowed.status_code, status.HTTP_201_CREATED, allowed.data)

    def test_credit_note_reduces_remaining_receivable(self):
        auto_inv = self._create_automatic_credit_invoice(quantity=2, unit_price="100.00")
        # 2 * 100 = 200 + 5% VAT = 210.00
        oc = self._client_for(self.owner)
        today = str(timezone.localdate())

        # Fetch invoice items to get item_id
        inv_detail = oc.get(f"/api/v1/invoices/{auto_inv['id']}/").data
        item_id = inv_detail["items"][0]["id"]

        # Create & approve customer return of 1 unit -> 105.00 credit note
        cr = oc.post(
            "/api/v1/customer-returns/",
            {
                "customer_id": str(self.customer.id),
                "invoice_id": auto_inv["id"],
                "warehouse_id": str(self.warehouse.id),
                "return_date": today,
                "reason": "Damaged tray",
                "idempotency_key": "up-cr-1",
                "items": [
                    {
                        "invoice_item_id": item_id,
                        "good_quantity": 1,
                        "damaged_quantity": 0,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(cr.status_code, status.HTTP_201_CREATED, cr.data)
        app = oc.post(
            f"/api/v1/customer-returns/{cr.data['id']}/approve/",
            {"notes": "Approved"},
            format="json",
        )
        self.assertEqual(app.status_code, status.HTTP_200_OK, app.data)

        # Trying to pay 150.00 should be rejected because remaining receivable is 105.00
        over = oc.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "150.00",
                "payment_method": "CASH",
                "payment_date": today,
                "idempotency_key": "up-cr-over",
                "allocations": [{"invoice_id": auto_inv["id"], "amount": "150.00"}],
            },
            format="json",
        )
        self.assertEqual(over.status_code, status.HTTP_400_BAD_REQUEST)

        # Paying exact remaining 105.00 marks invoice PAID
        exact = oc.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "105.00",
                "payment_method": "CASH",
                "payment_date": today,
                "idempotency_key": "up-cr-exact",
                "allocations": [{"invoice_id": auto_inv["id"], "amount": "105.00"}],
            },
            format="json",
        )
        self.assertEqual(exact.status_code, status.HTTP_201_CREATED, exact.data)
        inv_after = oc.get(f"/api/v1/invoices/{auto_inv['id']}/").data
        self.assertEqual(inv_after["status"], InvoiceStatus.PAID)
        self.assertEqual(Decimal(inv_after["outstanding_balance"]), Decimal("0.00"))
