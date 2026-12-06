"""
End-to-end tests for Customer Credit Balance Tracking, Payment Collection,
Customer Statements, Salesman/Manager visibility, and Accounting Rules.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from .finance_service import get_finance_overview_data
from .models import (
    Customer,
    CustomerType,
    EggSize,
    EggType,
    Invoice,
    InvoicePaymentMode,
    InvoiceStatus,
    MovementType,
    PackagingUnit,
    PackagingUnitType,
    Payment,
    PaymentMethod,
    PaymentStatus,
    Product,
    StockBatch,
    StockLocation,
    StockLocationType,
    StockMovement,
    UserRole,
)
from .payment_service import (
    get_customer_account_balance,
    get_customer_statement,
    get_owner_dashboard_metrics,
    reverse_payment,
)

User = get_user_model()


class CustomerCreditBalanceScenarioTests(APITestCase):
    def setUp(self):
        self.manager = User.objects.create_user(
            email="manager_cb@jadeed.ae",
            password="Password123!",
            first_name="Tariq",
            last_name="Manager",
            role=UserRole.MANAGER,
        )
        self.salesman = User.objects.create_user(
            email="salesman_cb@jadeed.ae",
            password="Password123!",
            first_name="Ali",
            last_name="Salesman",
            role=UserRole.SALESMAN,
        )
        self.customer = Customer.objects.create(
            customer_code="CUST-ABC-01",
            name="ABC Shop",
            phone="+971501234567",
            area="Deira",
            customer_type=CustomerType.SHOP,
            credit_limit=Decimal("5000.00"),
            assigned_salesman=self.salesman,
        )

    def _auth(self, user):
        token = str(RefreshToken.for_user(user).access_token)
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_complete_abc_shop_credit_and_collection_scenario(self):
        """
        Scenario:
        1. Dec 6: ABC Shop purchases AED 1,000 on credit (incl. 5% UAE VAT).
        2. Dec 7: ABC Shop purchases AED 500 on credit (incl. 5% UAE VAT).
        3. Salesman searches ABC Shop -> sees credit sales 1,500, paid 0, outstanding 1,500.
        4. Dec 7: Salesman collects AED 1,000 cash -> duplicate idempotency blocked.
        5. Customer outstanding shows AED 500.
        6. Customer statement shows all 3 transactions chronologically with summary.
        7. Manager sees collection & responsible salesman.
        8. Cash collection is NOT counted as new sales revenue.
        """
        day1 = date(2026, 12, 6)
        day2 = date(2026, 12, 7)

        # 1. Dec 6: Credit purchase AED 1,000.00 (subtotal 952.38 + 5% VAT 47.62 = 1,000.00)
        inv1 = Invoice.objects.create(
            invoice_number="INV-ABC-1001",
            customer=self.customer,
            invoice_date=day1,
            payment_mode=InvoicePaymentMode.CREDIT,
            subtotal=Decimal("952.38"),
            taxable_amount=Decimal("952.38"),
            tax_amount=Decimal("47.62"),
            total_amount=Decimal("1000.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.salesman,
        )

        # 2. Dec 7: Credit purchase AED 500.00 (subtotal 476.19 + 5% VAT 23.81 = 500.00)
        inv2 = Invoice.objects.create(
            invoice_number="INV-ABC-1002",
            customer=self.customer,
            invoice_date=day2,
            payment_mode=InvoicePaymentMode.CREDIT,
            subtotal=Decimal("476.19"),
            taxable_amount=Decimal("476.19"),
            tax_amount=Decimal("23.81"),
            total_amount=Decimal("500.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.salesman,
        )

        # 3. Search ABC Shop as Salesman
        search_resp = self.client.get("/api/v1/customers/?search=ABC+Shop", **self._auth(self.salesman))
        self.assertEqual(search_resp.status_code, status.HTTP_200_OK)
        results = search_resp.data if isinstance(search_resp.data, list) else search_resp.data["results"]
        self.assertEqual(len(results), 1)
        abc = results[0]
        self.assertEqual(abc["name"], "ABC Shop")
        self.assertEqual(abc["total_credit_sales"], "1500.00")
        self.assertEqual(abc["total_payments"], "0.00")
        self.assertEqual(abc["outstanding_balance"], "1500.00")

        # 4. Salesman collects AED 1,000 cash on Dec 7 (with idempotency key)
        pay_payload = {
            "customer_id": str(self.customer.id),
            "amount": "1000.00",
            "payment_method": PaymentMethod.CASH,
            "payment_date": str(day2),
            "reference_number": "CASH-REC-001",
            "idempotency_key": "IDEMP-ABC-1000",
            "auto_allocate": True,
        }
        pay_resp = self.client.post("/api/v1/payments/", pay_payload, format="json", **self._auth(self.salesman))
        self.assertEqual(pay_resp.status_code, status.HTTP_201_CREATED, pay_resp.data)

        # Duplicate submission with same idempotency_key must NOT create a second payment
        dup_resp = self.client.post("/api/v1/payments/", pay_payload, format="json", **self._auth(self.salesman))
        self.assertEqual(dup_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(dup_resp.data["id"], pay_resp.data["id"])
        self.assertEqual(Payment.objects.filter(customer=self.customer).count(), 1)

        # 5. Customer outstanding must show AED 500
        inv1.refresh_from_db()
        inv2.refresh_from_db()
        self.assertEqual(inv1.status, InvoiceStatus.PAID)
        self.assertEqual(inv2.status, InvoiceStatus.ISSUED)
        self.assertEqual(inv2.outstanding_balance, Decimal("500.00"))

        bal_resp = self.client.get(f"/api/v1/customers/{self.customer.id}/balance/", **self._auth(self.salesman))
        self.assertEqual(bal_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(str(bal_resp.data["total_credit_sales"])), Decimal("1500.00"))
        self.assertEqual(Decimal(str(bal_resp.data["total_payments"])), Decimal("1000.00"))
        self.assertEqual(Decimal(str(bal_resp.data["outstanding_balance"])), Decimal("500.00"))

        # Search again reflects AED 500 outstanding
        search_resp2 = self.client.get("/api/v1/customers/?search=ABC+Shop", **self._auth(self.salesman))
        abc2 = (search_resp2.data if isinstance(search_resp2.data, list) else search_resp2.data["results"])[0]
        self.assertEqual(abc2["total_credit_sales"], "1500.00")
        self.assertEqual(abc2["total_payments"], "1000.00")
        self.assertEqual(abc2["outstanding_balance"], "500.00")

        # 6. Customer statement must show all 3 transactions chronologically
        stmt_resp = self.client.get(f"/api/v1/customers/{self.customer.id}/statement/", **self._auth(self.salesman))
        self.assertEqual(stmt_resp.status_code, status.HTTP_200_OK)
        stmt = stmt_resp.data
        self.assertEqual(Decimal(str(stmt["total_credit_sales"])), Decimal("1500.00"))
        self.assertEqual(Decimal(str(stmt["total_payments"])), Decimal("1000.00"))
        self.assertEqual(Decimal(str(stmt["outstanding_balance"])), Decimal("500.00"))
        self.assertEqual(len(stmt["transactions"]), 3)
        self.assertEqual(stmt["transactions"][0]["reference"], "INV-ABC-1001")
        self.assertEqual(stmt["transactions"][0]["balance"], 1000.0)
        self.assertEqual(stmt["transactions"][1]["reference"], "INV-ABC-1002")
        self.assertEqual(stmt["transactions"][1]["balance"], 1500.0)
        self.assertEqual(stmt["transactions"][2]["type"], "PAYMENT")
        self.assertEqual(stmt["transactions"][2]["balance"], 500.0)
        self.assertEqual(stmt["transactions"][2]["received_by_name"], "Ali Salesman")

        # 7. Manager sees customer credit balance, collection, and responsible salesman
        mgr_cust = self.client.get("/api/v1/customers/?search=ABC+Shop", **self._auth(self.manager))
        self.assertEqual(mgr_cust.status_code, status.HTTP_200_OK)
        mgr_abc = (mgr_cust.data if isinstance(mgr_cust.data, list) else mgr_cust.data["results"])[0]
        self.assertEqual(mgr_abc["outstanding_balance"], "500.00")

        mgr_pay = self.client.get(f"/api/v1/payments/?customer_id={self.customer.id}", **self._auth(self.manager))
        self.assertEqual(mgr_pay.status_code, status.HTTP_200_OK)
        pay_list = mgr_pay.data if isinstance(mgr_pay.data, list) else mgr_pay.data["results"]
        self.assertEqual(len(pay_list), 1)
        self.assertEqual(pay_list[0]["received_by_name"], "Ali Salesman")
        self.assertEqual(Decimal(str(pay_list[0]["amount"])), Decimal("1000.00"))

        # 8. Cash collection is NOT counted as new sales revenue
        fin = get_finance_overview_data(
            period="custom",
            start_date_str=str(day1),
            end_date_str=str(day2),
            requesting_user=self.manager,
        )
        # Sales total (incl VAT) = 1,500.00 (not 2,500.00!)
        self.assertEqual(Decimal(str(fin["sales"]["total_invoiced"])), Decimal("1500.00"))
        self.assertEqual(Decimal(str(fin["collections"]["total"])), Decimal("1000.00"))

        owner_metrics = get_owner_dashboard_metrics(start_date=day1, end_date=day2)
        self.assertEqual(Decimal(str(owner_metrics["sales"]["total"])), Decimal("1500.00"))
        self.assertEqual(Decimal(str(owner_metrics["collections"]["total"])), Decimal("1000.00"))

    def test_unallocated_partial_payments_blank_idempotency_and_reversal(self):
        """
        Verify:
        - Blank idempotency_key="" does not cause UniqueViolation on multiple payments.
        - Unallocated payments still reduce customer outstanding_balance.
        - Reversing a payment restores customer outstanding_balance and invoice status.
        - Cancelled invoices are excluded from outstanding_balance.
        """
        today = timezone.localdate()
        inv = Invoice.objects.create(
            invoice_number="INV-PARTIAL-01",
            customer=self.customer,
            invoice_date=today,
            payment_mode=InvoicePaymentMode.CREDIT,
            subtotal=Decimal("1000.00"),
            taxable_amount=Decimal("1000.00"),
            tax_amount=Decimal("50.00"),
            total_amount=Decimal("1050.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.salesman,
        )
        # Cancelled invoice should not affect balance
        Invoice.objects.create(
            invoice_number="INV-CANCEL-01",
            customer=self.customer,
            invoice_date=today,
            payment_mode=InvoicePaymentMode.CREDIT,
            subtotal=Decimal("500.00"),
            taxable_amount=Decimal("500.00"),
            tax_amount=Decimal("25.00"),
            total_amount=Decimal("525.00"),
            status=InvoiceStatus.CANCELLED,
            created_by=self.salesman,
        )

        # Two partial payments with blank idempotency_key=""
        r1 = self.client.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "300.00",
                "payment_method": PaymentMethod.CASH,
                "idempotency_key": "",
                "auto_allocate": False,
            },
            format="json",
            **self._auth(self.salesman),
        )
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED, r1.data)

        r2 = self.client.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "200.00",
                "payment_method": PaymentMethod.BANK_TRANSFER,
                "reference_number": "WIRE-99",
                "idempotency_key": "",
                "auto_allocate": True,
            },
            format="json",
            **self._auth(self.salesman),
        )
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED, r2.data)

        bal = get_customer_account_balance(self.customer)
        self.assertEqual(bal["total_credit_sales"], Decimal("1050.00"))
        self.assertEqual(bal["total_payments"], Decimal("500.00"))
        self.assertEqual(bal["outstanding_balance"], Decimal("550.00"))

        # Reverse second payment
        pay2 = Payment.objects.get(id=r2.data["id"])
        reverse_payment(pay2, reversed_by=self.manager, reason="Bounced transfer")
        bal_after_rev = get_customer_account_balance(self.customer)
        self.assertEqual(bal_after_rev["total_payments"], Decimal("300.00"))
        self.assertEqual(bal_after_rev["outstanding_balance"], Decimal("750.00"))
        inv.refresh_from_db()
        self.assertEqual(inv.status, InvoiceStatus.ISSUED)

    def test_statement_filters_opening_balance_and_pdf_excel_exports(self):
        """
        Verify:
        - Date range computes opening_balance from prior invoices/payments.
        - transaction_type filter filters rows while preserving summary & running balance.
        - ?format=pdf returns valid PDF bytes.
        - ?format=xlsx returns valid Excel OOXML workbook with transaction rows and totals.
        """
        import io
        import zipfile

        day1 = date(2026, 12, 1)
        day2 = date(2026, 12, 5)

        Invoice.objects.create(
            invoice_number="INV-STMT-01",
            customer=self.customer,
            invoice_date=day1,
            payment_mode=InvoicePaymentMode.CREDIT,
            subtotal=Decimal("500.00"),
            taxable_amount=Decimal("500.00"),
            tax_amount=Decimal("25.00"),
            total_amount=Decimal("525.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.salesman,
        )
        Invoice.objects.create(
            invoice_number="INV-STMT-02",
            customer=self.customer,
            invoice_date=day2,
            payment_mode=InvoicePaymentMode.CREDIT,
            subtotal=Decimal("200.00"),
            taxable_amount=Decimal("200.00"),
            tax_amount=Decimal("10.00"),
            total_amount=Decimal("210.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.salesman,
        )

        # Filtered statement from day2 -> opening_balance = 525.00
        stmt_resp = self.client.get(
            f"/api/v1/customers/{self.customer.id}/statement/?start_date={day2}&transaction_type=CREDIT_SALE",
            **self._auth(self.manager),
        )
        self.assertEqual(stmt_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(stmt_resp.data["opening_balance"], 525.0)
        self.assertEqual(stmt_resp.data["closing_balance"], 735.0)
        self.assertEqual(len(stmt_resp.data["transactions"]), 1)
        self.assertEqual(stmt_resp.data["transactions"][0]["reference"], "INV-STMT-02")
        self.assertEqual(stmt_resp.data["transactions"][0]["recorded_by"], "Ali Salesman")

        # PDF export
        pdf_resp = self.client.get(
            f"/api/v1/customers/{self.customer.id}/statement/?format=pdf",
            **self._auth(self.manager),
        )
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))

        # Excel (.xlsx) export
        xlsx_resp = self.client.get(
            f"/api/v1/customers/{self.customer.id}/statement/?format=xlsx",
            **self._auth(self.manager),
        )
        self.assertEqual(xlsx_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            xlsx_resp["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        with zipfile.ZipFile(io.BytesIO(xlsx_resp.content), "r") as zf:
            self.assertIn("xl/worksheets/sheet1.xml", zf.namelist())
            xml_text = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
            self.assertIn("ABC Shop", xml_text)
            self.assertIn("INV-STMT-01", xml_text)
            self.assertIn("INV-STMT-02", xml_text)
            self.assertIn("735.00", xml_text)

    def test_yesterday_credit_invoice_partial_collection_today(self):
        """
        Scenario:
        - Yesterday: INV-001 AED 1,000 CREDIT.
        - Today: Salesman collects AED 400 against INV-001.
        - Verify original invoice remains AED 1,000 on yesterday's date,
          total_paid=400, outstanding=600, status=PARTIALLY_PAID,
          no new invoice created, statement shows payment under today's date,
          and today's sales revenue is 0.00.
        """
        today = timezone.localdate()
        yesterday = today - timedelta(days=1)

        inv = Invoice.objects.create(
            invoice_number="INV-001",
            customer=self.customer,
            invoice_date=yesterday,
            payment_mode=InvoicePaymentMode.CREDIT,
            subtotal=Decimal("952.38"),
            taxable_amount=Decimal("952.38"),
            tax_amount=Decimal("47.62"),
            total_amount=Decimal("1000.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.salesman,
        )

        # Salesman sees yesterday's unpaid invoice in balance & invoices endpoint
        bal_before = self.client.get(f"/api/v1/customers/{self.customer.id}/balance/", **self._auth(self.salesman))
        self.assertEqual(bal_before.status_code, status.HTTP_200_OK)
        self.assertEqual(len(bal_before.data["open_invoices"]), 1)
        self.assertEqual(bal_before.data["open_invoices"][0]["invoice_number"], "INV-001")

        # Today's partial collection linked explicitly to INV-001
        pay_resp = self.client.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "400.00",
                "payment_method": PaymentMethod.CASH,
                "payment_date": str(today),
                "auto_allocate": False,
                "allocations": [{"invoice_id": str(inv.id), "amount": "400.00"}],
            },
            format="json",
            **self._auth(self.salesman),
        )
        self.assertEqual(pay_resp.status_code, status.HTTP_201_CREATED, pay_resp.data)

        # No new invoice created; original invoice date & total preserved
        self.assertEqual(Invoice.objects.filter(customer=self.customer).count(), 1)
        inv.refresh_from_db()
        self.assertEqual(inv.invoice_date, yesterday)
        self.assertEqual(inv.total_amount, Decimal("1000.00"))
        self.assertEqual(inv.total_paid, Decimal("400.00"))
        self.assertEqual(inv.outstanding_balance, Decimal("600.00"))
        self.assertEqual(inv.status, InvoiceStatus.PARTIALLY_PAID)

        # Statement shows payment under today's actual collection date
        stmt = get_customer_statement(self.customer)
        self.assertEqual(len(stmt["transactions"]), 2)
        self.assertEqual(stmt["transactions"][0]["date"], str(yesterday))
        self.assertEqual(stmt["transactions"][1]["date"], str(today))
        self.assertEqual(stmt["transactions"][1]["credit"], 400.0)
        self.assertEqual(stmt["closing_balance"], 600.0)

        # Today's collection is NOT counted as today's sales revenue
        fin_today = get_finance_overview_data(
            period="custom",
            start_date_str=str(today),
            end_date_str=str(today),
            requesting_user=self.manager,
        )
        self.assertEqual(Decimal(str(fin_today["sales"]["total_invoiced"])), Decimal("0.00"))
        self.assertEqual(Decimal(str(fin_today["collections"]["total"])), Decimal("400.00"))
