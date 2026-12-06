"""
Tests for Owner-only Invoice Void / Cancellation & Mistake Correction:
- Role enforcement (OWNER allowed; MANAGER, ACCOUNTANT, WAREHOUSE, SALESMAN denied)
- SALESMAN cannot delete, cancel, void, or modify issued invoices
- Mandatory cancellation reason & double-void prevention
- Stock movement reversal & balance restoration
- Accounting exclusion (customer balance, finance sales) while preserving invoice & audit log
- Proper handling of already-paid invoices (requires payment reversal first)
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from .finance_service import get_finance_overview_data
from .inventory_service import get_available_stock
from .models import (
    Customer,
    CustomerType,
    EggSize,
    EggType,
    Invoice,
    InvoiceAuditAction,
    InvoiceAuditLog,
    InvoiceStatus,
    MovementType,
    PackagingUnit,
    PackagingUnitType,
    Payment,
    PaymentStatus,
    Product,
    StockBatch,
    StockLocation,
    StockLocationType,
    StockMovement,
    UserRole,
    Warehouse,
)
from .payment_service import get_customer_account_balance

User = get_user_model()


class OwnerInvoiceVoidTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner_void@jadeed.ae",
            password="Password123!",
            first_name="Hamad",
            last_name="Owner",
            role=UserRole.OWNER,
        )
        self.manager = User.objects.create_user(
            email="mgr_void@jadeed.ae",
            password="Password123!",
            first_name="Sultan",
            last_name="Manager",
            role=UserRole.MANAGER,
        )
        self.accountant = User.objects.create_user(
            email="acc_void@jadeed.ae",
            password="Password123!",
            first_name="Nafith",
            last_name="Accountant",
            role=UserRole.ACCOUNTANT,
        )
        self.warehouse_user = User.objects.create_user(
            email="wh_void@jadeed.ae",
            password="Password123!",
            first_name="Bilal",
            last_name="Warehouse",
            role=UserRole.WAREHOUSE,
        )
        self.salesman = User.objects.create_user(
            email="sales_void@jadeed.ae",
            password="Password123!",
            first_name="Ali",
            last_name="Salesman",
            role=UserRole.SALESMAN,
        )
        self.customer = Customer.objects.create(
            name="Void Test Shop",
            phone="+971501119999",
            area="Deira",
            customer_type=CustomerType.SHOP,
            assigned_salesman=self.salesman,
        )
        self.warehouse = Warehouse.objects.create(name="Void WH")
        self.van_loc = StockLocation.get_salesman_location(self.salesman)
        self.product = Product.objects.create(
            name="Void White Eggs",
            egg_type=EggType.WHITE,
            size=EggSize.LARGE,
        )
        self.carton = PackagingUnit.objects.create(
            name=PackagingUnitType.CARTON,
            eggs_per_unit=360,
        )
        self.batch = StockBatch.objects.create(
            product=self.product,
            warehouse=self.warehouse,
            batch_number="BAT-VOID-001",
        )
        StockMovement.objects.create(
            product=self.product,
            batch=self.batch,
            source_location=None,
            destination_location=self.van_loc,
            movement_type=MovementType.RECEIPT,
            quantity=10,
            packaging_unit=self.carton,
            base_quantity=3600,
            created_by=self.owner,
        )

    def _auth(self, user):
        token = str(RefreshToken.for_user(user).access_token)
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def _create_direct_sale(self, payment_mode="CREDIT", qty=2):
        resp = self.client.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": payment_mode,
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.carton.id),
                        "quantity": qty,
                        "unit_price": "200.00",
                    }
                ],
            },
            format="json",
            **self._auth(self.salesman),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        return resp.data["invoice"]

    def test_only_owner_can_void_and_salesman_cannot_modify_or_delete(self):
        inv_data = self._create_direct_sale(payment_mode="CREDIT", qty=1)
        inv_id = inv_data["id"]

        # Salesman cannot DELETE or PATCH
        del_resp = self.client.delete(f"/api/v1/invoices/{inv_id}/", **self._auth(self.salesman))
        self.assertIn(del_resp.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_405_METHOD_NOT_ALLOWED))
        patch_resp = self.client.patch(
            f"/api/v1/invoices/{inv_id}/",
            {"notes": "tamper"},
            format="json",
            **self._auth(self.salesman),
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Non-OWNER roles cannot void
        for non_owner in (self.salesman, self.manager, self.accountant, self.warehouse_user):
            resp = self.client.post(
                f"/api/v1/invoices/{inv_id}/void/",
                {"reason": "Unauthorized attempt"},
                format="json",
                **self._auth(non_owner),
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, f"Role {non_owner.role} should be forbidden")

        # OWNER without reason is rejected
        bad_resp = self.client.post(
            f"/api/v1/invoices/{inv_id}/void/",
            {"reason": ""},
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_owner_voids_credit_invoice_reverses_stock_and_excludes_from_accounting(self):
        inv_data = self._create_direct_sale(payment_mode="CREDIT", qty=2)
        inv_id = inv_data["id"]

        # Stock deducted: 3600 - 720 = 2880; balance = 420.00
        self.assertEqual(get_available_stock(self.van_loc, product=self.product), 2880)
        self.assertEqual(get_customer_account_balance(self.customer)["outstanding_balance"], Decimal("420.00"))

        # OWNER voids invoice
        void_resp = self.client.post(
            f"/api/v1/invoices/{inv_id}/void/",
            {"reason": "Wrong quantity entered by salesman"},
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(void_resp.status_code, status.HTTP_200_OK, void_resp.data)
        self.assertEqual(void_resp.data["status"], InvoiceStatus.CANCELLED)
        self.assertEqual(void_resp.data["cancelled_by"], self.owner.id)
        self.assertEqual(void_resp.data["cancellation_reason"], "Wrong quantity entered by salesman")
        self.assertIsNotNone(void_resp.data["cancelled_at"])

        # Original invoice still exists in DB (never deleted)
        inv_obj = Invoice.objects.get(id=inv_id)
        self.assertEqual(inv_obj.status, InvoiceStatus.CANCELLED)
        self.assertEqual(inv_obj.items.count(), 1)

        # Stock restored: 2880 + 720 = 3600 via REVERSAL movement
        self.assertEqual(get_available_stock(self.van_loc, product=self.product), 3600)
        self.assertTrue(
            StockMovement.objects.filter(
                movement_type=MovementType.REVERSAL,
                reference_number=f"VOID-{inv_obj.invoice_number}",
            ).exists()
        )

        # Excluded from customer balance & sales revenue
        bal = get_customer_account_balance(self.customer)
        self.assertEqual(bal["total_credit_sales"], Decimal("0.00"))
        self.assertEqual(bal["outstanding_balance"], Decimal("0.00"))

        fin = get_finance_overview_data(period="today", requesting_user=self.owner)
        self.assertEqual(Decimal(str(fin["sales"]["total_invoiced"])), Decimal("0.00"))

        # Audit log recorded
        self.assertTrue(
            InvoiceAuditLog.objects.filter(
                invoice=inv_obj,
                action=InvoiceAuditAction.CANCELLED,
                actor=self.owner,
            ).exists()
        )

        # Double cancellation is prevented
        dup_resp = self.client.post(
            f"/api/v1/invoices/{inv_id}/void/",
            {"reason": "Second attempt"},
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_paid_invoice_requires_payment_reversal_before_void(self):
        inv_data = self._create_direct_sale(payment_mode="CASH", qty=1)
        inv_id = inv_data["id"]

        # Voiding while confirmed payment exists must fail and preserve payment
        blocked = self.client.post(
            f"/api/v1/invoices/{inv_id}/void/",
            {"reason": "Customer returned goods"},
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)
        pay = Payment.objects.get(customer=self.customer)
        self.assertEqual(pay.status, PaymentStatus.CONFIRMED)

        # Reverse the payment first
        rev_pay = self.client.post(
            f"/api/v1/payments/{pay.id}/reverse/",
            {"reason": "Refund for voided cash sale"},
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(rev_pay.status_code, status.HTTP_200_OK)

        # Now voiding succeeds
        void_ok = self.client.post(
            f"/api/v1/invoices/{inv_id}/void/",
            {"reason": "Customer returned goods"},
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(void_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(void_ok.data["status"], InvoiceStatus.CANCELLED)
        self.assertEqual(get_available_stock(self.van_loc, product=self.product), 3600)
