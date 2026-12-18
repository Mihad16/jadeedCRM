"""
Comprehensive Tests for Unified Financial Management & Customer Returns / Credit Notes.

Covers all 20 requirements:
  1-5. RBAC: OWNER & ACCOUNTANT allowed; SALESMAN, MANAGER, WAREHOUSE return 403.
  6-8. Customer search (name, phone, code, invoice_number), invoice search, credit history.
  9-12. Partial & multiple payments, overpayment rejection, duplicate payment idempotency.
 13-15. Unpaid invoice correction with audit log, partially paid correction preserving allocations,
        fully paid invoice edit rejection.
 16-18. Customer returns & credit notes (good stock -> warehouse, damaged -> quarantine, 5% VAT).
 19. Concurrent payment attempts cannot overpay an invoice.
"""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .inventory_service import get_location_balance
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
    StockBatch,
    StockLocation,
    User,
    UserRole,
    Warehouse,
)


class FinancialManagementTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner_fm@jadeed.test", password="Password123!", first_name="Owner", last_name="FM", role=UserRole.OWNER
        )
        self.accountant = User.objects.create_user(
            email="acc_fm@jadeed.test", password="Password123!", first_name="Acc", last_name="FM", role=UserRole.ACCOUNTANT
        )
        self.salesman = User.objects.create_user(
            email="sales_fm@jadeed.test", password="Password123!", first_name="Sales", last_name="FM", role=UserRole.SALESMAN
        )
        self.manager = User.objects.create_user(
            email="mgr_fm@jadeed.test", password="Password123!", first_name="Mgr", last_name="FM", role=UserRole.MANAGER
        )
        self.warehouse_user = User.objects.create_user(
            email="wh_fm@jadeed.test", password="Password123!", first_name="WH", last_name="FM", role=UserRole.WAREHOUSE
        )

        self.customer = Customer.objects.create(
            customer_code="FM-CUST-001",
            name="Sunrise Hypermarket",
            phone="+971551234567",
            area="Sharjah",
            customer_type=CustomerType.SUPERMARKET,
            assigned_salesman=self.salesman,
        )

        self.warehouse = Warehouse.objects.create(name="FM Central Depot", location="Al Aweer")
        self.tray_unit = PackagingUnit.objects.create(name=PackagingUnitType.TRAY, eggs_per_unit=30)
        self.orig_carton, _ = OriginPackagingUnit.objects.get_or_create(
            name="CARTON", defaults={"eggs_per_unit": 360, "sort_order": 1}
        )
        country = CountryOfOrigin.objects.create(name="UAE", code="AE", created_by=self.owner)
        sup = OriginSupplier.objects.create(country=country, name="UAE Farm FM", created_by=self.owner)
        self.product = Product.objects.create(
            product_code="FM-EGG-30",
            name="FM Fresh Tray",
            egg_type="WHITE",
            size="LARGE",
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
                "batch_reference": "FM-BATCH-1",
                "packaging_unit_id": str(self.orig_carton.id),
                "eggs_per_unit": 360,
                "quantity": 1,
                "receipt_date": today,
                "idempotency_key": "fm-rec-1",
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
                "idempotency_key": "fm-prod-1",
                "allocations": [{"source_receipt_id": rec.data["id"], "eggs_consumed": 360}],
            },
            format="json",
        )
        self.batch_id = prod.data["finished_batches"][0]["id"]
        self.batch = StockBatch.objects.get(id=self.batch_id)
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
                "idempotency_key": "fm-issue-1",
            },
            format="json",
        )

    def _client_for(self, user):
        c = APIClient()
        token = RefreshToken.for_user(user).access_token
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {str(token)}")
        return c

    def test_1_to_5_permissions(self):
        owner_c = self._client_for(self.owner)
        acc_c = self._client_for(self.accountant)
        sales_c = self._client_for(self.salesman)
        mgr_c = self._client_for(self.manager)
        wh_c = self._client_for(self.warehouse_user)

        for allowed in (owner_c, acc_c):
            self.assertEqual(allowed.get("/api/v1/financial-management/customers/").status_code, 200)
            self.assertEqual(allowed.get("/api/v1/financial-management/invoices/").status_code, 200)
            self.assertEqual(allowed.get("/api/v1/customer-returns/").status_code, 200)

        for denied in (sales_c, mgr_c, wh_c):
            self.assertEqual(denied.get("/api/v1/financial-management/customers/").status_code, 403)
            self.assertEqual(denied.get(f"/api/v1/financial-management/customers/{self.customer.id}/overview/").status_code, 403)
            self.assertEqual(denied.get("/api/v1/financial-management/invoices/").status_code, 403)
            self.assertEqual(denied.get("/api/v1/customer-returns/").status_code, 403)

    def test_6_to_12_search_payments_overpayment_and_idempotency(self):
        sales_c = self._client_for(self.salesman)
        acc_c = self._client_for(self.accountant)
        owner_c = self._client_for(self.owner)
        today = str(timezone.localdate())

        # Create 200.00 AED credit invoice
        sale = sales_c.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": "CREDIT",
                "idempotency_key": "fm-sale-1",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "quantity": 1,
                        "unit_price": "190.48",
                        "tax_rate": "5.00",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(sale.status_code, 201)
        inv_id = sale.data["invoice"]["id"]
        inv_num = sale.data["invoice"]["invoice_number"]

        # 6. Customer search by name, phone, code, and invoice number
        for q in ("Sunrise", "+971551234567", "FM-CUST-001", inv_num):
            res = acc_c.get(f"/api/v1/financial-management/customers/?search={q}")
            self.assertEqual(len(res.data), 1, f"Query {q} failed")

        # 7. Invoice search by invoice number
        inv_res = acc_c.get(f"/api/v1/financial-management/invoices/?search={inv_num}")
        self.assertEqual(len(inv_res.data), 1)

        # 9 & 10. Partial + second payment
        p1 = {
            "customer_id": str(self.customer.id),
            "amount": "100.00",
            "payment_method": "CASH",
            "payment_date": today,
            "idempotency_key": "fm-p1",
            "allocations": [{"invoice_id": inv_id, "amount": "100.00"}],
        }
        r1 = acc_c.post("/api/v1/payments/", p1, format="json")
        self.assertEqual(r1.status_code, 201)

        # 12. Duplicate payment idempotency
        r1_dup = acc_c.post("/api/v1/payments/", p1, format="json")
        self.assertEqual(r1_dup.data["id"], r1.data["id"])
        self.assertEqual(Payment.objects.count(), 1)

        # 11. Overpayment rejected (150 > 100)
        over = owner_c.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "150.00",
                "payment_method": "CASH",
                "payment_date": today,
                "idempotency_key": "fm-over",
                "allocations": [{"invoice_id": inv_id, "amount": "150.00"}],
            },
            format="json",
        )
        self.assertEqual(over.status_code, 400)

        # Second payment 100.00 -> PAID
        r2 = owner_c.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "100.00",
                "payment_method": "CARD",
                "payment_date": today,
                "idempotency_key": "fm-p2",
                "allocations": [{"invoice_id": inv_id, "amount": "100.00"}],
            },
            format="json",
        )
        self.assertEqual(r2.status_code, 201)

        # 8. Credit history & balance
        ov = acc_c.get(f"/api/v1/financial-management/customers/{self.customer.id}/overview/").data
        self.assertEqual(Decimal(str(ov["balance"]["outstanding_balance"])), Decimal("0.00"))
        self.assertEqual(len(ov["statement"]["transactions"]), 3)

    def test_13_to_15_invoice_correction_rules(self):
        owner_c = self._client_for(self.owner)
        acc_c = self._client_for(self.accountant)
        today = str(timezone.localdate())

        # Create manual UNPAID invoice (210.00 AED: 2 * 100 + 5% VAT)
        man = owner_c.post(
            "/api/v1/invoices/",
            {
                "invoice_number": "MAN-FM-100",
                "invoice_date": today,
                "customer_id": str(self.customer.id),
                "payment_mode": "CREDIT",
                "manual_entry_reason": "Historical manual entry",
                "stock_treatment": "ALREADY_DEDUCTED",
                "confirm_already_deducted": True,
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.tray_unit.id),
                        "quantity": 2,
                        "unit_price": "100.00",
                        "tax_rate": "5.00",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(man.status_code, 201, man.data)
        inv_id = man.data["id"]

        # 13. Unpaid invoice correction works with audit log
        corr1 = owner_c.post(
            f"/api/v1/financial-management/invoices/{inv_id}/correct/",
            {"edit_reason": "Updated customer TRN", "customer_trn": "100999888777001"},
            format="json",
        )
        self.assertEqual(corr1.status_code, 200, corr1.data)
        self.assertEqual(corr1.data["customer_trn"], "100999888777001")
        self.assertTrue(len(corr1.data["audit_logs"]) >= 2)

        # Pay 105.00 AED -> PARTIALLY_PAID
        owner_c.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "105.00",
                "payment_method": "CASH",
                "payment_date": today,
                "idempotency_key": "fm-corr-p1",
                "allocations": [{"invoice_id": inv_id, "amount": "105.00"}],
            },
            format="json",
        )

        # 14. Accountant cannot apply item/amount corrections on PARTIALLY_PAID invoice (403)
        acc_corr = acc_c.post(
            f"/api/v1/financial-management/invoices/{inv_id}/correct/",
            {
                "edit_reason": "Attempt amount edit",
                "items": [{"product_id": str(self.product.id), "quantity": 3, "unit_price": "100.00", "tax_rate": "5.00"}],
            },
            format="json",
        )
        self.assertEqual(acc_corr.status_code, 403)

        # Owner updates PARTIALLY_PAID invoice to 315.00 AED -> preserves 105.00 allocation, outstanding = 210.00
        owner_corr = owner_c.post(
            f"/api/v1/financial-management/invoices/{inv_id}/correct/",
            {
                "edit_reason": "Customer added 1 tray",
                "items": [{"product_id": str(self.product.id), "quantity": 3, "unit_price": "100.00", "tax_rate": "5.00"}],
            },
            format="json",
        )
        self.assertEqual(owner_corr.status_code, 200, owner_corr.data)
        self.assertEqual(Decimal(owner_corr.data["total_paid"]), Decimal("105.00"))
        self.assertEqual(Decimal(owner_corr.data["outstanding_balance"]), Decimal("210.00"))
        self.assertEqual(owner_corr.data["status"], InvoiceStatus.PARTIALLY_PAID)

        # Pay remaining 210.00 -> PAID
        owner_c.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "210.00",
                "payment_method": "CASH",
                "payment_date": today,
                "idempotency_key": "fm-corr-p2",
                "allocations": [{"invoice_id": inv_id, "amount": "210.00"}],
            },
            format="json",
        )

        # 15. Fully PAID invoice cannot be silently edited
        paid_corr = owner_c.post(
            f"/api/v1/financial-management/invoices/{inv_id}/correct/",
            {"edit_reason": "Try editing paid", "notes": "Should fail"},
            format="json",
        )
        self.assertEqual(paid_corr.status_code, 400)

    def test_16_to_18_customer_returns_credit_notes_and_stock(self):
        sales_c = self._client_for(self.salesman)
        acc_c = self._client_for(self.accountant)
        owner_c = self._client_for(self.owner)

        # Sale of 4 trays @ 100.00 + 5% VAT = 420.00 AED
        sale = sales_c.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": "CREDIT",
                "idempotency_key": "fm-ret-sale",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "batch_id": self.batch_id,
                        "packaging_unit_id": str(self.tray_unit.id),
                        "quantity": 4,
                        "unit_price": "100.00",
                        "tax_rate": "5.00",
                    }
                ],
            },
            format="json",
        ).data["invoice"]
        inv_item_id = sale["items"][0]["id"]

        # Accountant creates Customer Return: 1 good + 1 damaged (2 trays = 200.00 + 10.00 VAT = 210.00 AED)
        cr = acc_c.post(
            "/api/v1/customer-returns/",
            {
                "customer_id": str(self.customer.id),
                "invoice_id": sale["id"],
                "warehouse_id": str(self.warehouse.id),
                "reason": "1 tray good, 1 tray cracked",
                "idempotency_key": "fm-cret-1",
                "items": [{"invoice_item_id": inv_item_id, "good_quantity": 1, "damaged_quantity": 1}],
            },
            format="json",
        )
        self.assertEqual(cr.status_code, 201, cr.data)
        self.assertEqual(Decimal(cr.data["credit_tax_amount"]), Decimal("10.00"))
        self.assertEqual(Decimal(cr.data["credit_total_amount"]), Decimal("210.00"))

        # Accountant verifies, but CANNOT approve (403)
        self.assertEqual(acc_c.post(f"/api/v1/customer-returns/{cr.data['id']}/verify/", {}, format="json").status_code, 200)
        self.assertEqual(acc_c.post(f"/api/v1/customer-returns/{cr.data['id']}/approve/", {}, format="json").status_code, 403)

        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        dmg_loc = StockLocation.get_damaged_location()
        wh_before = get_location_balance(wh_loc, self.product, self.batch)
        dmg_before = get_location_balance(dmg_loc, self.product, self.batch)

        # Owner approves -> Credit Note issued, +30 good eggs to warehouse, +30 damaged eggs to quarantine, balance=210.00
        app = owner_c.post(f"/api/v1/customer-returns/{cr.data['id']}/approve/", {}, format="json")
        self.assertEqual(app.status_code, 200, app.data)
        self.assertTrue(app.data["credit_note_number"].startswith("CN-"))
        self.assertEqual(get_location_balance(wh_loc, self.product, self.batch), wh_before + 30)
        self.assertEqual(get_location_balance(dmg_loc, self.product, self.batch), dmg_before + 30)

        bal = owner_c.get(f"/api/v1/customers/{self.customer.id}/balance/").data
        self.assertEqual(Decimal(str(bal["outstanding_balance"])), Decimal("210.00"))
        self.assertEqual(Decimal(str(bal["total_credit_notes"])), Decimal("210.00"))


class ConcurrentPaymentOverpayTests(TransactionTestCase):
    """Test 19: Concurrent payment attempts cannot overpay an invoice."""

    def test_19_concurrent_payments_prevent_overpayment(self):
        owner = User.objects.create_user(
            email="owner_conc@jadeed.test", password="Password123!", first_name="Owner", last_name="C", role=UserRole.OWNER
        )
        salesman = User.objects.create_user(
            email="sales_conc@jadeed.test", password="Password123!", first_name="Sales", last_name="C", role=UserRole.SALESMAN
        )
        customer = Customer.objects.create(
            customer_code="CONC-01", name="Conc Shop", phone="+971500009999", area="Dubai", assigned_salesman=salesman
        )
        wh = Warehouse.objects.create(name="Conc Depot", location="Dubai")
        tray = PackagingUnit.objects.create(name=PackagingUnitType.TRAY, eggs_per_unit=30)
        orig_c, _ = OriginPackagingUnit.objects.get_or_create(name="CARTON", defaults={"eggs_per_unit": 360, "sort_order": 1})
        country = CountryOfOrigin.objects.create(name="UAE", code="AE", created_by=owner)
        sup = OriginSupplier.objects.create(country=country, name="Conc Farm", created_by=owner)
        prod = Product.objects.create(
            product_code="CONC-30", name="Conc Tray", egg_type="WHITE", size="MEDIUM", brand="Jadeed", default_packaging_unit=tray, eggs_per_pack=30
        )

        today = str(timezone.localdate())
        oc = APIClient()
        oc.credentials(HTTP_AUTHORIZATION=f"Bearer {str(RefreshToken.for_user(owner).access_token)}")
        rec = oc.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(wh.id), "country_id": str(country.id), "supplier_id": str(sup.id),
                "batch_reference": "CONC-B1", "packaging_unit_id": str(orig_c.id), "eggs_per_unit": 360,
                "quantity": 1, "receipt_date": today, "idempotency_key": "conc-rec-1",
            },
            format="json",
        )
        p_res = oc.post(
            "/api/v1/inventory/productions/",
            {
                "warehouse_id": str(wh.id), "product_id": str(prod.id), "quantity_produced": 12,
                "eggs_per_pack": 30, "production_date": today, "idempotency_key": "conc-prod-1",
                "allocations": [{"source_receipt_id": rec.data["id"], "eggs_consumed": 360}],
            },
            format="json",
        )
        batch_id = p_res.data["finished_batches"][0]["id"]
        oc.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": str(salesman.id), "warehouse_id": str(wh.id), "product_id": str(prod.id),
                "batch_id": batch_id, "quantity": 5, "packaging_unit_id": str(tray.id),
                "transfer_date": today, "idempotency_key": "conc-issue-1",
            },
            format="json",
        )
        sc = APIClient()
        sc.credentials(HTTP_AUTHORIZATION=f"Bearer {str(RefreshToken.for_user(salesman).access_token)}")
        inv_id = sc.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(customer.id), "payment_mode": "CREDIT", "idempotency_key": "conc-sale-1",
                "items": [{"product_id": str(prod.id), "batch_id": batch_id, "packaging_unit_id": str(tray.id), "quantity": 1, "unit_price": "100.00", "tax_rate": "5.00"}],
            },
            format="json",
        ).data["invoice"]["id"]

        def attempt_pay(idx):
            close_old_connections()
            c = APIClient()
            c.credentials(HTTP_AUTHORIZATION=f"Bearer {str(RefreshToken.for_user(owner).access_token)}")
            res = c.post(
                "/api/v1/payments/",
                {
                    "customer_id": str(customer.id),
                    "amount": "105.00",
                    "payment_method": "CASH",
                    "payment_date": today,
                    "idempotency_key": f"conc-pay-{idx}",
                    "allocations": [{"invoice_id": inv_id, "amount": "105.00"}],
                },
                format="json",
            )
            close_old_connections()
            return res.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            codes = list(pool.map(attempt_pay, [1, 2]))

        self.assertEqual(sorted(codes), [201, 400])
        self.assertEqual(Payment.objects.filter(customer=customer).count(), 1)
