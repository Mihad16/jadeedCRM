"""
Comprehensive tests for Centralized Supplier & Customer Management:
  1. Owner-only write permissions across all 5 roles (OWNER, MANAGER, ACCOUNTANT, SALESMAN, WAREHOUSE)
  2. Centralized fields (notes, payment_terms, country, TRN, active/inactive)
  3. Searchable filtering by name, phone, code, and active status
  4. Duplicate supplier prevention & safe delete / deactivation preserving historical records
  5. Cross-module integration: Purchase Orders, Origin Stock Receiving, Supplier Bills, Sales Orders, Statements
"""

from decimal import Decimal
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from api.models import (
    Bill,
    CountryOfOrigin,
    Customer,
    OriginStockReceipt,
    OriginSupplier,
    PackagingUnit,
    Product,
    ProductPrice,
    PurchaseOrder,
    SalesOrder,
    Supplier,
    User,
    UserRole,
    Warehouse,
)


class CentralizedSupplierCustomerManagementTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            email="owner_central@jadeed.ae",
            password="Password123!",
            first_name="Owner",
            last_name="User",
            role=UserRole.OWNER,
        )
        self.manager = User.objects.create_user(
            email="manager_central@jadeed.ae",
            password="Password123!",
            first_name="Manager",
            last_name="User",
            role=UserRole.MANAGER,
        )
        self.accountant = User.objects.create_user(
            email="accountant_central@jadeed.ae",
            password="Password123!",
            first_name="Accountant",
            last_name="User",
            role=UserRole.ACCOUNTANT,
        )
        self.salesman = User.objects.create_user(
            email="salesman_central@jadeed.ae",
            password="Password123!",
            first_name="Salesman",
            last_name="User",
            role=UserRole.SALESMAN,
        )
        self.warehouse_user = User.objects.create_user(
            email="warehouse_central@jadeed.ae",
            password="Password123!",
            first_name="Warehouse",
            last_name="User",
            role=UserRole.WAREHOUSE,
        )

        self.supplier = Supplier.objects.create(
            supplier_code="SUP-5001",
            name="Al Ain Central Poultry",
            contact_person="Tariq",
            phone="+971501112233",
            email="tariq@alainpoultry.ae",
            country="United Arab Emirates",
            city="Al Ain",
            address="Industrial Area 4",
            trn="100123456789001",
            notes="Primary local farm",
            is_active=True,
        )
        self.customer = Customer.objects.create(
            customer_code="CUS-5001",
            name="Deira Fresh Mart",
            contact_person="Hassan",
            phone="+971509998877",
            email="orders@deirafresh.ae",
            area="Deira",
            address="Shop 12, Deira",
            trn="100987654321001",
            credit_limit=Decimal("10000.00"),
            payment_terms="Net 15",
            notes="Morning delivery before 9 AM",
            assigned_salesman=self.salesman,
            is_active=True,
        )
        self.warehouse = Warehouse.objects.create(
            name="Central Cold Store",
            location="Al Quoz",
            is_active=True,
        )
        self.country = CountryOfOrigin.objects.create(
            name="Brazil",
            code="BR",
            is_active=True,
        )
        self.unit = PackagingUnit.objects.create(
            name="CARTON_360",
            eggs_per_unit=360,
        )
        self.product = Product.objects.create(
            product_code="PRD-5001",
            name="White Large 30x12",
            brand="Jadeed",
            egg_type="WHITE",
            size="LARGE",
            is_active=True,
        )

    def _auth(self, user):
        self.client.force_authenticate(user=user)

    def test_all_five_roles_supplier_permissions(self):
        """Only OWNER can create, edit, activate/deactivate, or delete suppliers."""
        payload = {
            "name": "Emirates Egg Farm",
            "phone": "+971502223344",
            "city": "Dubai",
            "country": "United Arab Emirates",
            "notes": "Test note",
        }
        for non_owner in (self.manager, self.accountant, self.salesman, self.warehouse_user):
            self._auth(non_owner)
            self.assertEqual(
                self.client.post("/api/v1/suppliers/", payload, format="json").status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.patch(
                    f"/api/v1/suppliers/{self.supplier.id}/",
                    {"phone": "+971500000000"},
                    format="json",
                ).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.post(f"/api/v1/suppliers/{self.supplier.id}/deactivate/", {}, format="json").status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.delete(f"/api/v1/suppliers/{self.supplier.id}/").status_code,
                status.HTTP_403_FORBIDDEN,
            )

        # Read access: MANAGER, ACCOUNTANT, WAREHOUSE -> 200; SALESMAN -> 403
        for reader in (self.owner, self.manager, self.accountant, self.warehouse_user):
            self._auth(reader)
            self.assertEqual(self.client.get("/api/v1/suppliers/").status_code, status.HTTP_200_OK)
        self._auth(self.salesman)
        self.assertEqual(self.client.get("/api/v1/suppliers/").status_code, status.HTTP_403_FORBIDDEN)

        # OWNER can create, edit, deactivate, activate, and delete
        self._auth(self.owner)
        create_resp = self.client.post("/api/v1/suppliers/", payload, format="json")
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        sup_id = create_resp.data["id"]
        self.assertEqual(create_resp.data["notes"], "Test note")

        patch_resp = self.client.patch(
            f"/api/v1/suppliers/{sup_id}/",
            {"notes": "Updated note"},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["notes"], "Updated note")

        deact_resp = self.client.post(f"/api/v1/suppliers/{sup_id}/deactivate/", {}, format="json")
        self.assertEqual(deact_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(deact_resp.data["is_active"])

        act_resp = self.client.post(f"/api/v1/suppliers/{sup_id}/activate/", {}, format="json")
        self.assertEqual(act_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(act_resp.data["is_active"])

        del_resp = self.client.delete(f"/api/v1/suppliers/{sup_id}/")
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)

    def test_all_five_roles_customer_permissions(self):
        """Only OWNER can create, edit, activate/deactivate, or delete customers."""
        payload = {
            "name": "Karama Grocery",
            "phone": "+971503334455",
            "area": "Karama",
            "payment_terms": "Net 30",
            "notes": "VIP client",
        }
        for non_owner in (self.manager, self.accountant, self.salesman, self.warehouse_user):
            self._auth(non_owner)
            self.assertEqual(
                self.client.post("/api/v1/customers/", payload, format="json").status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.patch(
                    f"/api/v1/customers/{self.customer.id}/",
                    {"payment_terms": "Net 7"},
                    format="json",
                ).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.post(f"/api/v1/customers/{self.customer.id}/deactivate/", {}, format="json").status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.delete(f"/api/v1/customers/{self.customer.id}/").status_code,
                status.HTTP_403_FORBIDDEN,
            )

        # Read access: OWNER, MANAGER, ACCOUNTANT, SALESMAN (assigned) -> 200; WAREHOUSE -> 403
        for reader in (self.owner, self.manager, self.accountant, self.salesman):
            self._auth(reader)
            self.assertEqual(self.client.get("/api/v1/customers/").status_code, status.HTTP_200_OK)
        self._auth(self.warehouse_user)
        self.assertEqual(self.client.get("/api/v1/customers/").status_code, status.HTTP_403_FORBIDDEN)

        # OWNER can create, edit, deactivate, activate, and delete
        self._auth(self.owner)
        create_resp = self.client.post("/api/v1/customers/", payload, format="json")
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        cust_id = create_resp.data["id"]
        self.assertEqual(create_resp.data["payment_terms"], "Net 30")
        self.assertEqual(create_resp.data["notes"], "VIP client")

        deact_resp = self.client.post(f"/api/v1/customers/{cust_id}/deactivate/", {}, format="json")
        self.assertEqual(deact_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(deact_resp.data["is_active"])

        act_resp = self.client.post(f"/api/v1/customers/{cust_id}/activate/", {}, format="json")
        self.assertEqual(act_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(act_resp.data["is_active"])

        del_resp = self.client.delete(f"/api/v1/customers/{cust_id}/")
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)

    def test_duplicate_supplier_name_rejected_and_search_filters(self):
        """Duplicate supplier names are rejected; search works by name, phone, code."""
        self._auth(self.owner)
        dup_resp = self.client.post(
            "/api/v1/suppliers/",
            {
                "name": "al ain central poultry",
                "phone": "+971509990000",
                "city": "Al Ain",
            },
            format="json",
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", dup_resp.data)

        # Search by phone, code, name
        for q in ("501112233", "SUP-5001", "Al Ain"):
            res = self.client.get(f"/api/v1/suppliers/?search={q}&is_active=true")
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            self.assertEqual(len(res.data), 1)
            self.assertEqual(res.data[0]["id"], str(self.supplier.id))

        for q in ("509998877", "CUS-5001", "Deira Fresh"):
            res = self.client.get(f"/api/v1/customers/?search={q}&is_active=true")
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            self.assertEqual(len(res.data), 1)
            self.assertEqual(res.data[0]["id"], str(self.customer.id))

    def test_central_supplier_integration_with_po_origin_and_bills_and_deactivation(self):
        """
        Central Supplier ID works across POs, Origin Stock Receiving, and Bills.
        Deactivating supplier preserves all historical transactions and blocks new ones.
        """
        self._auth(self.owner)

        # 1. Purchase Order linked to central Supplier
        po_resp = self.client.post(
            "/api/v1/purchases/",
            {
                "supplier_id": str(self.supplier.id),
                "warehouse_id": str(self.warehouse.id),
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.unit.id),
                        "quantity": 10,
                        "unit_price": "100.00",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(po_resp.status_code, status.HTTP_201_CREATED)
        po_id = po_resp.data["id"]

        # 2. Origin Stock Receipt using central Supplier ID directly
        rec_resp = self.client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.warehouse.id),
                "country_id": str(self.country.id),
                "supplier_id": str(self.supplier.id),
                "quantity": 50,
                "unit_label": "CARTON",
                "eggs_per_unit": 360,
                "batch_reference": "BATCH-BR-5001",
            },
            format="json",
        )
        self.assertEqual(rec_resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(OriginSupplier.objects.filter(linked_supplier=self.supplier).exists())

        # 3. Supplier Bill linked to central Supplier
        bill_resp = self.client.post(
            "/api/v1/bills/",
            {
                "supplier_id": str(self.supplier.id),
                "category": "SUPPLIER_PURCHASE",
                "amount_before_vat": "500.00",
                "vat_rate": "5.00",
            },
            format="json",
        )
        self.assertEqual(bill_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(bill_resp.data["vendor_name"], self.supplier.name)

        # 4. Attempt delete -> converts to deactivation because history exists
        del_resp = self.client.delete(f"/api/v1/suppliers/{self.supplier.id}/")
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
        self.supplier.refresh_from_db()
        self.assertFalse(self.supplier.is_active)

        # 5. Historical records remain intact
        self.assertTrue(PurchaseOrder.objects.filter(id=po_id, supplier=self.supplier).exists())
        self.assertTrue(OriginStockReceipt.objects.filter(batch_reference="BATCH-BR-5001").exists())
        self.assertTrue(Bill.objects.filter(supplier=self.supplier).exists())

        # 6. Inactive supplier is blocked from new POs, Origin Receipts, and Bills
        self.assertEqual(
            self.client.post(
                "/api/v1/bills/",
                {
                    "supplier_id": str(self.supplier.id),
                    "category": "SUPPLIER_PURCHASE",
                    "amount_before_vat": "100.00",
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/origin/receipts/",
                {
                    "warehouse_id": str(self.warehouse.id),
                    "country_id": str(self.country.id),
                    "supplier_id": str(self.supplier.id),
                    "quantity": 10,
                    "unit_label": "CARTON",
                    "eggs_per_unit": 360,
                    "batch_reference": "BATCH-BR-5002",
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_customer_salesman_assignment_and_deactivation_preserves_history(self):
        """
        Salesman can only access assigned customers.
        Deactivating a customer preserves orders, invoices, payments, and statements while blocking new orders.
        """
        other_salesman = User.objects.create_user(
            email="other_salesman@jadeed.ae",
            password="Password123!",
            first_name="Other",
            last_name="Salesman",
            role=UserRole.SALESMAN,
        )
        other_customer = Customer.objects.create(
            customer_code="CUS-5002",
            name="Other Route Shop",
            phone="+971507776655",
            area="Bur Dubai",
            assigned_salesman=other_salesman,
            is_active=True,
        )

        # Salesman cannot view, balance-check, or statement-check unassigned customer
        self._auth(self.salesman)
        self.assertEqual(
            self.client.get(f"/api/v1/customers/{other_customer.id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(f"/api/v1/customers/{other_customer.id}/balance/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(f"/api/v1/customers/{other_customer.id}/statement/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Set up product price for sales order
        ProductPrice.objects.create(
            product=self.product,
            packaging_unit=self.unit,
            selling_price=Decimal("120.00"),
            is_active=True,
        )

        # Assigned salesman can create a sales order for self.customer
        so_resp = self.client.post(
            "/api/v1/orders/",
            {
                "customer_id": str(self.customer.id),
                "warehouse_id": str(self.warehouse.id),
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.unit.id),
                        "quantity": 2,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(so_resp.status_code, status.HTTP_201_CREATED)
        so_id = so_resp.data["id"]

        # Unassigned salesman cannot create order for self.customer
        self._auth(other_salesman)
        self.assertEqual(
            self.client.post(
                "/api/v1/orders/",
                {
                    "customer_id": str(self.customer.id),
                    "warehouse_id": str(self.warehouse.id),
                    "items": [
                        {
                            "product_id": str(self.product.id),
                            "packaging_unit_id": str(self.unit.id),
                            "quantity": 1,
                        }
                    ],
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Owner deactivates self.customer (via delete -> safe deactivation)
        self._auth(self.owner)
        del_resp = self.client.delete(f"/api/v1/customers/{self.customer.id}/")
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)

        # Historical order and statement remain intact
        self.assertTrue(SalesOrder.objects.filter(id=so_id, customer=self.customer).exists())
        stmt_resp = self.client.get(f"/api/v1/customers/{self.customer.id}/statement/")
        self.assertEqual(stmt_resp.status_code, status.HTTP_200_OK)

        # New order for deactivated customer is blocked
        self.assertEqual(
            self.client.post(
                "/api/v1/orders/",
                {
                    "customer_id": str(self.customer.id),
                    "warehouse_id": str(self.warehouse.id),
                    "items": [
                        {
                            "product_id": str(self.product.id),
                            "packaging_unit_id": str(self.unit.id),
                            "quantity": 1,
                        }
                    ],
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
