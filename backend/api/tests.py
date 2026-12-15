"""
Tests for Jadeed Al Jazeera CRM API — Day 1 & Day 2.

Day 1:
  - Health check endpoint (/api/v1/health/, /api/health/)

Day 2:
  - User model & password hashing
  - Login & JWT generation
  - Invalid credentials & inactive user
  - Token refresh & logout (blacklist)
  - Current user endpoint (/api/v1/auth/me/)
  - Role-based access control & permission enforcement
  - User management endpoints (/api/v1/users/)
"""

import json
import time
from datetime import timedelta
from decimal import Decimal
import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.test import Client, TestCase
from rest_framework.test import APIClient
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from .closing_service import (
    create_or_update_daily_closing,
    get_daily_payment_reconciliation,
    get_daily_sales_reconciliation,
    get_daily_stock_reconciliation,
)
from .inventory_service import (
    calculate_base_quantity,
    confirm_return_request,
    create_return_request,
    get_location_balance,
    receive_stock,
    record_damage,
    transfer_to_salesman,
)
from .payment_service import (
    allocate_payment,
    approve_expense,
    confirm_cash_handover,
    create_cash_handover,
    get_customer_account_balance,
    record_expense,
    record_payment,
)
from .sales_service import (
    calculate_line_amounts,
    create_direct_sale,
)
from .purchase_service import (
    approve_purchase_order,
    cancel_purchase_order,
    create_purchase_order,
    recalculate_purchase_order_totals,
    reject_purchase_order,
    submit_purchase_order,
    update_purchase_order,
)
from .bill_service import create_bill, record_bill_payment

from .models import (
    CashHandover,
    CashHandoverStatus,
    Customer,
    CustomerType,
    DailyClosing,
    DailyClosingStatus,
    DailyClosingStockItem,
    DamageRecord,
    Delivery,
    DeliveryItem,
    DeliveryStatus,
    EggSize,
    EggType,
    Expense,
    ExpenseCategory,
    ExpenseStatus,
    Invoice,
    InvoiceItem,
    InvoiceStatus,
    MovementType,
    OrderStatus,
    PackagingUnit,
    PackagingUnitType,
    Payment,
    PaymentAllocation,
    PaymentMethod,
    PaymentStatus,
    Product,
    ProductPrice,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderStatus,
    ReturnRequestStatus,
    SalesOrder,
    SalesOrderItem,
    SalesType,
    StockBatch,
    StockLocation,
    StockLocationType,
    StockMovement,
    StockReturnRequest,
    Supplier,
    GoodsReceiptNote,
    GoodsReceiptItem,
    GoodsReceiptStatus,
    Bill,
    BillCategory,
    BillPayment,
    CountryOfOrigin,
    OriginBrandProduct,
    OriginEggGrade,
    OriginPackagingUnit,
    OriginStockAdjustment,
    OriginStockReceipt,
    OriginSupplier,
    BillStatus,
    UserRole,
    Warehouse,
)
from .finance_service import get_finance_overview_data

User = get_user_model()


# ===========================================================================
# Day 1 Tests: Health Check
# ===========================================================================
class HealthCheckV1TestCase(TestCase):
    """Tests for GET /api/v1/health/ — versioned primary endpoint."""

    def setUp(self):
        self.client = Client()
        self.url = "/api/v1/health/"

    def test_health_returns_200(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_health_response_is_json(self):
        response = self.client.get(self.url)
        self.assertIn("application/json", response["Content-Type"])

    def test_health_response_structure(self):
        response = self.client.get(self.url)
        data = json.loads(response.content)
        required_keys = [
            "status", "application", "timestamp_utc",
            "django_version", "database", "project",
        ]
        for key in required_keys:
            self.assertIn(key, data, msg=f"Missing key: {key}")

    def test_health_status_is_ok(self):
        response = self.client.get(self.url)
        data = json.loads(response.content)
        self.assertEqual(data["status"], "ok")

    def test_health_application_field(self):
        response = self.client.get(self.url)
        data = json.loads(response.content)
        self.assertEqual(data["application"], "Jadeed Al Jazeera CRM")

    def test_health_database_connected(self):
        response = self.client.get(self.url)
        data = json.loads(response.content)
        self.assertTrue(data["database"]["connected"])

    def test_health_method_not_allowed(self):
        response = self.client.post(self.url, data={})
        self.assertEqual(response.status_code, 405)

    def test_health_no_auth_required(self):
        fresh_client = Client()
        response = fresh_client.get(self.url)
        self.assertNotEqual(response.status_code, 401)
        self.assertNotEqual(response.status_code, 403)


class HealthCheckAliasTestCase(TestCase):
    """Tests for GET /api/health/ — convenience alias (no version prefix)."""

    def setUp(self):
        self.client = Client()
        self.url = "/api/health/"

    def test_alias_returns_200(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_alias_has_application_field(self):
        response = self.client.get(self.url)
        data = json.loads(response.content)
        self.assertEqual(data["application"], "Jadeed Al Jazeera CRM")

    def test_alias_status_ok(self):
        response = self.client.get(self.url)
        data = json.loads(response.content)
        self.assertEqual(data["status"], "ok")


# ===========================================================================
# Day 2 Tests: Authentication & RBAC
# ===========================================================================
class AuthModelTestCase(TestCase):
    """Tests for custom User model, roles, and password hashing."""

    def test_user_creation_hashes_password(self):
        raw_password = "SecretPassword123!"
        user = User.objects.create_user(
            email="salesman@jadeed.ae",
            password=raw_password,
            role=UserRole.SALESMAN,
            first_name="Tariq",
            last_name="Ali",
        )
        self.assertNotEqual(user.password, raw_password)
        self.assertTrue(user.check_password(raw_password))
        self.assertFalse(user.check_password("WrongPassword"))
        self.assertEqual(user.role, UserRole.SALESMAN)
        self.assertEqual(user.full_name, "Tariq Ali")
        self.assertTrue(user.is_salesman)
        self.assertFalse(user.is_owner)

    def test_superuser_creation(self):
        admin = User.objects.create_superuser(
            email="admin@jadeed.ae",
            password="AdminPassword123!",
        )
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        self.assertEqual(admin.role, UserRole.OWNER)
        self.assertTrue(admin.is_owner)


class LoginAPITestCase(TestCase):
    """Tests for POST /api/v1/auth/login/."""

    def setUp(self):
        cache.clear()
        self.client = Client()
        self.login_url = "/api/v1/auth/login/"
        self.password = "SecurePass123!"
        self.owner = User.objects.create_user(
            email="owner@jadeed.ae",
            password=self.password,
            role=UserRole.OWNER,
            first_name="Hamad",
            last_name="Al Nuaimi",
        )
        self.inactive_user = User.objects.create_user(
            email="inactive@jadeed.ae",
            password=self.password,
            role=UserRole.SALESMAN,
            is_active=False,
        )

    def tearDown(self):
        cache.clear()

    def test_repeated_failed_login_throttled(self):
        """Repeated failed login attempts trigger HTTP 429 Too Many Requests."""
        cache.clear()
        # First 5 failed attempts return HTTP 400
        for i in range(5):
            res = self.client.post(
                self.login_url,
                data=json.dumps({"email": "attacker@jadeed.ae", "password": f"WrongPass{i}"}),
                content_type="application/json",
            )
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # 6th attempt must be throttled
        res_throttled = self.client.post(
            self.login_url,
            data=json.dumps({"email": "attacker@jadeed.ae", "password": "WrongPassword6"}),
            content_type="application/json",
        )
        self.assertEqual(res_throttled.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("throttled", res_throttled.json().get("detail", "").lower())

    def test_login_success(self):
        response = self.client.post(
            self.login_url,
            data=json.dumps({"email": "owner@jadeed.ae", "password": self.password}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIn("access", data)
        self.assertIn("refresh", data)
        self.assertIn("user", data)
        self.assertEqual(data["user"]["email"], "owner@jadeed.ae")
        self.assertEqual(data["user"]["role"], "OWNER")
        self.assertEqual(data["user"]["full_name"], "Hamad Al Nuaimi")
        self.assertNotIn("password", data["user"])

    def test_login_case_insensitive_email(self):
        response = self.client.post(
            self.login_url,
            data=json.dumps({"email": "OWNER@JADEED.AE", "password": self.password}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_login_invalid_password(self):
        response = self.client.post(
            self.login_url,
            data=json.dumps({"email": "owner@jadeed.ae", "password": "WrongPassword"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_nonexistent_user(self):
        response = self.client.post(
            self.login_url,
            data=json.dumps({"email": "nobody@jadeed.ae", "password": self.password}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_inactive_user_rejected(self):
        response = self.client.post(
            self.login_url,
            data=json.dumps({"email": "inactive@jadeed.ae", "password": self.password}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_missing_fields(self):
        response = self.client.post(
            self.login_url,
            data=json.dumps({"email": "owner@jadeed.ae"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class TokenRefreshAndLogoutTestCase(TestCase):
    """Tests for token refresh and logout / token blacklist."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            email="manager@jadeed.ae",
            password="ManagerPass123!",
            role=UserRole.MANAGER,
        )
        self.refresh = RefreshToken.for_user(self.user)
        self.access_token = str(self.refresh.access_token)

    def test_token_refresh_success(self):
        response = self.client.post(
            "/api/v1/auth/refresh/",
            data=json.dumps({"refresh": str(self.refresh)}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIn("access", data)

    def test_logout_blacklists_refresh_token(self):
        # Authenticated logout request
        response = self.client.post(
            "/api/v1/auth/logout/",
            data=json.dumps({"refresh": str(self.refresh)}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.access_token}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Attempting to refresh with the blacklisted token must fail
        refresh_response = self.client.post(
            "/api/v1/auth/refresh/",
            data=json.dumps({"refresh": str(self.refresh)}),
            content_type="application/json",
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_unauthenticated_fails(self):
        response = self.client.post(
            "/api/v1/auth/logout/",
            data=json.dumps({"refresh": str(self.refresh)}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class CurrentUserAPITestCase(TestCase):
    """Tests for GET & PATCH /api/v1/auth/me/."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            email="sales@jadeed.ae",
            password="SalesPass123!",
            role=UserRole.SALESMAN,
            first_name="Ahmed",
            last_name="Mansoor",
            phone_number="+971500000001",
        )
        self.token = str(RefreshToken.for_user(self.user).access_token)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Bearer {self.token}"}

    def test_me_unauthenticated_fails(self):
        response = self.client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_authenticated_returns_profile(self):
        response = self.client.get("/api/v1/auth/me/", **self.auth_header)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data["email"], "sales@jadeed.ae")
        self.assertEqual(data["role"], "SALESMAN")
        self.assertEqual(data["full_name"], "Ahmed Mansoor")
        self.assertEqual(data["phone_number"], "+971500000001")

    def test_me_patch_updates_allowed_fields(self):
        response = self.client.patch(
            "/api/v1/auth/me/",
            data=json.dumps({"first_name": "Ahmed Updated", "phone_number": "+971509999999"}),
            content_type="application/json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Ahmed Updated")
        self.assertEqual(self.user.phone_number, "+971509999999")

    def test_me_patch_cannot_change_role_or_email(self):
        """Security: Users cannot promote themselves or alter email via /me/."""
        response = self.client.patch(
            "/api/v1/auth/me/",
            data=json.dumps({"role": "OWNER", "email": "hacked@jadeed.ae"}),
            content_type="application/json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, UserRole.SALESMAN)
        self.assertEqual(self.user.email, "sales@jadeed.ae")


class UserManagementAndRBAC(TestCase):
    """Tests for role permissions and safe user management."""

    def setUp(self):
        self.client = Client()
        self.owner = User.objects.create_user(
            email="owner@jadeed.ae",
            password="OwnerPass123!",
            role=UserRole.OWNER,
        )
        self.manager = User.objects.create_user(
            email="manager@jadeed.ae",
            password="ManagerPass123!",
            role=UserRole.MANAGER,
        )
        self.salesman = User.objects.create_user(
            email="salesman@jadeed.ae",
            password="SalesmanPass123!",
            role=UserRole.SALESMAN,
        )
        self.warehouse = User.objects.create_user(
            email="warehouse@jadeed.ae",
            password="WarehousePass123!",
            role=UserRole.WAREHOUSE,
        )
        self.accountant = User.objects.create_user(
            email="accountant@jadeed.ae",
            password="AccountantPass123!",
            role=UserRole.ACCOUNTANT,
        )

        self.owner_token = str(RefreshToken.for_user(self.owner).access_token)
        self.manager_token = str(RefreshToken.for_user(self.manager).access_token)
        self.salesman_token = str(RefreshToken.for_user(self.salesman).access_token)
        self.warehouse_token = str(RefreshToken.for_user(self.warehouse).access_token)
        self.accountant_token = str(RefreshToken.for_user(self.accountant).access_token)

    def test_salesman_forbidden_from_user_management(self):
        response = self.client.get(
            "/api/v1/users/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_token}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_warehouse_forbidden_from_user_management(self):
        response = self.client.get(
            "/api/v1/users/",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_accountant_forbidden_from_user_management(self):
        response = self.client.get(
            "/api/v1/users/",
            HTTP_AUTHORIZATION=f"Bearer {self.accountant_token}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_can_list_users(self):
        response = self.client.get(
            "/api/v1/users/",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertGreaterEqual(len(data), 5)

    def test_owner_can_create_manager(self):
        response = self.client.post(
            "/api/v1/users/",
            data=json.dumps({
                "email": "newmanager@jadeed.ae",
                "password": "StrongPassword123!",
                "role": "MANAGER",
                "first_name": "New",
                "last_name": "Manager",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        created = User.objects.get(email="newmanager@jadeed.ae")
        self.assertEqual(created.role, UserRole.MANAGER)
        self.assertTrue(created.check_password("StrongPassword123!"))

    def test_manager_can_create_salesman(self):
        response = self.client.post(
            "/api/v1/users/",
            data=json.dumps({
                "email": "newsales@jadeed.ae",
                "password": "StrongPassword123!",
                "role": "SALESMAN",
                "first_name": "New",
                "last_name": "Sales",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_manager_cannot_create_owner(self):
        response = self.client.post(
            "/api/v1/users/",
            data=json.dumps({
                "email": "rogueowner@jadeed.ae",
                "password": "StrongPassword123!",
                "role": "OWNER",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email="rogueowner@jadeed.ae").exists())

    def test_manager_cannot_create_another_manager(self):
        response = self.client.post(
            "/api/v1/users/",
            data=json.dumps({
                "email": "peer_manager@jadeed.ae",
                "password": "StrongPassword123!",
                "role": "MANAGER",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_manager_cannot_delete_owner(self):
        response = self.client.delete(
            f"/api/v1/users/{self.owner.id}/",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(User.objects.filter(id=self.owner.id).exists())

    def test_user_cannot_delete_self(self):
        response = self.client.delete(
            f"/api/v1/users/{self.owner.id}/",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(User.objects.filter(id=self.owner.id).exists())

    def test_user_cannot_change_own_role_via_admin_view(self):
        # Owner attempts to change own role to SALESMAN -> 400 Bad Request
        response_owner = self.client.patch(
            f"/api/v1/users/{self.owner.id}/",
            data=json.dumps({"role": "SALESMAN"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(response_owner.status_code, status.HTTP_400_BAD_REQUEST)
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.role, UserRole.OWNER)

        # Manager attempts to edit own record via admin view -> 403 Forbidden
        response_manager = self.client.patch(
            f"/api/v1/users/{self.manager.id}/",
            data=json.dumps({"role": "OWNER"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertIn(
            response_manager.status_code,
            (status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN),
        )
        self.manager.refresh_from_db()
        self.assertEqual(self.manager.role, UserRole.MANAGER)


class UnauthorizedAccessAndSecurityTestCase(TestCase):
    """
    Dedicated security tests covering unauthorized access, token expiration,
    malformed/tampered JWT tokens, and CORS configuration.
    """

    def setUp(self):
        cache.clear()
        self.client = Client()
        self.owner = User.objects.create_user(
            email="owner_sec@jadeed.ae",
            password="OwnerSecPassword123!",
            role=UserRole.OWNER,
        )
        self.salesman = User.objects.create_user(
            email="salesman_sec@jadeed.ae",
            password="SalesSecPassword123!",
            role=UserRole.SALESMAN,
        )
        self.warehouse = User.objects.create_user(
            email="warehouse_sec@jadeed.ae",
            password="WarehouseSecPassword123!",
            role=UserRole.WAREHOUSE,
        )
        self.accountant = User.objects.create_user(
            email="accountant_sec@jadeed.ae",
            password="AccountantSecPassword123!",
            role=UserRole.ACCOUNTANT,
        )

        self.owner_token = str(RefreshToken.for_user(self.owner).access_token)
        self.salesman_token = str(RefreshToken.for_user(self.salesman).access_token)

    def tearDown(self):
        cache.clear()

    def test_unauthenticated_requests_to_protected_endpoints(self):
        """All private endpoints return 401 when called without credentials."""
        protected_endpoints = [
            ("GET", "/api/v1/auth/me/"),
            ("PATCH", "/api/v1/auth/me/"),
            ("GET", "/api/v1/users/"),
            ("POST", "/api/v1/users/"),
            ("DELETE", f"/api/v1/users/{self.owner.id}/"),
            ("POST", "/api/v1/auth/logout/"),
        ]

        for method, url in protected_endpoints:
            if method == "GET":
                resp = self.client.get(url)
            elif method == "POST":
                resp = self.client.post(url, data={}, content_type="application/json")
            elif method == "PATCH":
                resp = self.client.patch(url, data={}, content_type="application/json")
            elif method == "DELETE":
                resp = self.client.delete(url)
            self.assertEqual(
                resp.status_code,
                status.HTTP_401_UNAUTHORIZED,
                msg=f"{method} {url} should require authentication",
            )

    def test_malformed_token_rejected(self):
        """Requests with malformed token return 401 Unauthorized."""
        resp = self.client.get(
            "/api/v1/auth/me/",
            HTTP_AUTHORIZATION="Bearer not-a-valid-token-string",
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_expired_token_rejected(self):
        """Expired JWT tokens must be rejected with 401 Unauthorized."""
        token = AccessToken.for_user(self.owner)
        # Manually backdate the expiration timestamp by 2 hours
        token.set_exp(lifetime=timedelta(seconds=-7200))
        expired_token_str = str(token)

        resp = self.client.get(
            "/api/v1/auth/me/",
            HTTP_AUTHORIZATION=f"Bearer {expired_token_str}",
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
        data = resp.json()
        self.assertEqual(data.get("code"), "token_not_valid")

    def test_tampered_token_signature_rejected(self):
        """Tokens with modified signatures must be rejected with 401 Unauthorized."""
        token_str = str(AccessToken.for_user(self.owner))
        # Modify the last 6 characters of the signature
        tampered_token_str = token_str[:-6] + "xxxxxx"

        resp = self.client.get(
            "/api/v1/auth/me/",
            HTTP_AUTHORIZATION=f"Bearer {tampered_token_str}",
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_token_signed_with_wrong_secret_rejected(self):
        """Tokens signed with a foreign secret key must be rejected with 401."""
        rogue_secret = "completely-different-rogue-secret-key-12345678"
        payload = {
            "token_type": "access",
            "exp": int(time.time()) + 3600,
            "iat": int(time.time()),
            "jti": "randomjti123",
            "user_id": self.owner.id,
            "role": "OWNER",
        }
        forged_token = jwt.encode(payload, rogue_secret, algorithm="HS256")

        resp = self.client.get(
            "/api/v1/auth/me/",
            HTTP_AUTHORIZATION=f"Bearer {forged_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_salesman_forbidden_from_creating_or_deleting_users(self):
        """Salesman receives 403 Forbidden on all user administration operations."""
        # Attempt to create
        resp_create = self.client.post(
            "/api/v1/users/",
            data=json.dumps({
                "email": "hacked@jadeed.ae",
                "password": "Password123!",
                "role": "OWNER",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_token}",
        )
        self.assertEqual(resp_create.status_code, status.HTTP_403_FORBIDDEN)

        # Attempt to delete
        resp_delete = self.client.delete(
            f"/api/v1/users/{self.owner.id}/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_token}",
        )
        self.assertEqual(resp_delete.status_code, status.HTTP_403_FORBIDDEN)

    def test_cors_credentials_and_origins(self):
        """CORS headers must allow credentials for allowed origins."""
        resp = self.client.options(
            "/api/v1/auth/me/",
            HTTP_ORIGIN="http://localhost:5173",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
        )
        self.assertEqual(resp.get("Access-Control-Allow-Origin"), "http://localhost:5173")
        self.assertEqual(resp.get("Access-Control-Allow-Credentials"), "true")


# ===========================================================================
# Day 3 Tests: Customer Management
# ===========================================================================
class CustomerAPITestCase(TestCase):
    """
    Tests for Customer CRUD, salesman scoping, validation, and deactivation.
    """

    def setUp(self):
        cache.clear()
        self.client = Client()
        self.owner = User.objects.create_user(
            email="owner_cust@jadeed.ae",
            password="OwnerCustPassword123!",
            role=UserRole.OWNER,
        )
        self.manager = User.objects.create_user(
            email="manager_cust@jadeed.ae",
            password="ManagerCustPassword123!",
            role=UserRole.MANAGER,
        )
        self.salesman_a = User.objects.create_user(
            email="salesman_a@jadeed.ae",
            password="SalesPass123!",
            role=UserRole.SALESMAN,
        )
        self.salesman_b = User.objects.create_user(
            email="salesman_b@jadeed.ae",
            password="SalesPass123!",
            role=UserRole.SALESMAN,
        )
        self.warehouse = User.objects.create_user(
            email="warehouse_cust@jadeed.ae",
            password="WarehousePass123!",
            role=UserRole.WAREHOUSE,
        )

        self.owner_token = str(RefreshToken.for_user(self.owner).access_token)
        self.manager_token = str(RefreshToken.for_user(self.manager).access_token)
        self.salesman_a_token = str(RefreshToken.for_user(self.salesman_a).access_token)
        self.salesman_b_token = str(RefreshToken.for_user(self.salesman_b).access_token)
        self.warehouse_token = str(RefreshToken.for_user(self.warehouse).access_token)

        # Existing customer for tests
        self.customer_a = Customer.objects.create(
            customer_code="CUST-1001",
            name="Supermarket One",
            phone="+971501111111",
            area="Deira",
            customer_type=CustomerType.SUPERMARKET,
            credit_limit=Decimal("5000.00"),
            assigned_salesman=self.salesman_a,
        )
        self.customer_b = Customer.objects.create(
            customer_code="CUST-1002",
            name="Grocery Two",
            phone="+971502222222",
            area="Al Barsha",
            customer_type=CustomerType.SHOP,
            credit_limit=Decimal("2000.00"),
            assigned_salesman=self.salesman_b,
        )

    def tearDown(self):
        cache.clear()

    def test_create_and_retrieve_customer(self):
        """Owner can create and retrieve a customer with full details."""
        resp = self.client.post(
            "/api/v1/customers/",
            data=json.dumps({
                "customer_code": "CUST-9999",
                "name": "New Golden Cafeteria",
                "contact_person": "Ali",
                "phone": "+971509999999",
                "email": "goldencaf@gmail.com",
                "address": "Street 10, Karama",
                "area": "Karama",
                "customer_type": "RESTAURANT",
                "credit_limit": "3500.50",
                "assigned_salesman": self.salesman_a.id,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        cust_id = resp.json()["id"]

        # Retrieve
        get_resp = self.client.get(
            f"/api/v1/customers/{cust_id}/",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)
        data = get_resp.json()
        self.assertEqual(data["name"], "New Golden Cafeteria")
        self.assertEqual(Decimal(str(data["credit_limit"])), Decimal("3500.50"))
        self.assertEqual(data["assigned_salesman"], self.salesman_a.id)

    def test_update_customer(self):
        """Owner can update customer details; Manager is forbidden (403)."""
        mgr_resp = self.client.patch(
            f"/api/v1/customers/{self.customer_a.id}/",
            data=json.dumps({
                "name": "Supermarket One Renamed",
                "credit_limit": "7500.00",
                "area": "Deira Clock Tower",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(mgr_resp.status_code, status.HTTP_403_FORBIDDEN)

        resp = self.client.patch(
            f"/api/v1/customers/{self.customer_a.id}/",
            data=json.dumps({
                "name": "Supermarket One Renamed",
                "credit_limit": "7500.00",
                "area": "Deira Clock Tower",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.customer_a.refresh_from_db()
        self.assertEqual(self.customer_a.name, "Supermarket One Renamed")
        self.assertEqual(self.customer_a.credit_limit, Decimal("7500.00"))

    def test_search_and_filter_customers(self):
        """Filtering by query search and customer type."""
        # Search by name
        resp = self.client.get(
            "/api/v1/customers/?search=Grocery",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        results = resp.json()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["customer_code"], "CUST-1002")

        # Filter by customer_type
        resp_type = self.client.get(
            "/api/v1/customers/?customer_type=SUPERMARKET",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp_type.status_code, status.HTTP_200_OK)
        results_type = resp_type.json()
        self.assertTrue(all(c["customer_type"] == "SUPERMARKET" for c in results_type))

    def test_salesman_can_only_see_assigned_customers(self):
        """Security: Salesman A cannot view or retrieve Salesman B's customers."""
        resp = self.client.get(
            "/api/v1/customers/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()
        codes = [c["customer_code"] for c in data]
        self.assertIn("CUST-1001", codes)
        self.assertNotIn("CUST-1002", codes)

        # Salesman A trying to directly fetch customer_b -> 404 Not Found
        direct_resp = self.client.get(
            f"/api/v1/customers/{self.customer_b.id}/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(direct_resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_salesman_creating_customer_auto_assigns_self(self):
        """Security: Salesman cannot create customer master records (403 Forbidden)."""
        resp = self.client.post(
            "/api/v1/customers/",
            data=json.dumps({
                "name": "Corner Mini Mart",
                "phone": "+971505555555",
                "area": "Satwa",
                "customer_type": "SHOP",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_salesman_cannot_modify_credit_limit_or_reassign(self):
        """Security: Salesman cannot modify customer records (403 Forbidden)."""
        resp = self.client.patch(
            f"/api/v1/customers/{self.customer_a.id}/",
            data=json.dumps({"credit_limit": "99999.00"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        resp_reassign = self.client.patch(
            f"/api/v1/customers/{self.customer_a.id}/",
            data=json.dumps({"assigned_salesman": self.salesman_b.id}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp_reassign.status_code, status.HTTP_403_FORBIDDEN)

    def test_customer_deletion_permissions_and_deactivation(self):
        """Owner can delete customer; salesman cannot. Business history triggers deactivation."""
        # Salesman attempt -> 403 Forbidden
        resp_sales = self.client.delete(
            f"/api/v1/customers/{self.customer_a.id}/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp_sales.status_code, status.HTTP_403_FORBIDDEN)

        # Deletion with business history converts to deactivation
        temp_cust = Customer.objects.create(
            customer_code="CUST-HIST",
            name="Historic Client",
            phone="+971500001111",
            area="Jumeirah",
        )
        # Simulate business history
        with unittest_mock_history(temp_cust):
            del_resp = self.client.delete(
                f"/api/v1/customers/{temp_cust.id}/",
                HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
            )
            self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
            temp_cust.refresh_from_db()
            self.assertFalse(temp_cust.is_active)

    def test_invalid_customer_data_rejected(self):
        """Negative credit limit or duplicate code rejected."""
        resp = self.client.post(
            "/api/v1/customers/",
            data=json.dumps({
                "customer_code": "CUST-1001",  # duplicate
                "name": "Duplicate Shop",
                "phone": "+971501112233",
                "area": "Deira",
                "credit_limit": "-50.00",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)


# Helper context manager to simulate business history on Customer
class unittest_mock_history:
    def __init__(self, customer):
        self.customer = customer

    def __enter__(self):
        self.orig = Customer.has_business_history
        Customer.has_business_history = property(lambda s: True)

    def __exit__(self, exc_type, exc_val, exc_tb):
        Customer.has_business_history = self.orig


# ===========================================================================
# Day 3 Tests: Supplier Management
# ===========================================================================
class SupplierAPITestCase(TestCase):
    """Tests for Supplier CRUD and permissions."""

    def setUp(self):
        cache.clear()
        self.client = Client()
        self.owner = User.objects.create_user(
            email="owner_sup@jadeed.ae",
            password="OwnerPassword123!",
            role=UserRole.OWNER,
        )
        self.warehouse = User.objects.create_user(
            email="warehouse_sup@jadeed.ae",
            password="WarehousePassword123!",
            role=UserRole.WAREHOUSE,
        )
        self.salesman = User.objects.create_user(
            email="salesman_sup@jadeed.ae",
            password="SalesPassword123!",
            role=UserRole.SALESMAN,
        )

        self.owner_token = str(RefreshToken.for_user(self.owner).access_token)
        self.warehouse_token = str(RefreshToken.for_user(self.warehouse).access_token)
        self.salesman_token = str(RefreshToken.for_user(self.salesman).access_token)

        self.supplier = Supplier.objects.create(
            supplier_code="SUP-101",
            name="Al Ain Farms",
            phone="+97137812000",
            city="Al Ain",
            trn="100200300400500",
            address="Al Ain, UAE",
        )

    def tearDown(self):
        cache.clear()

    def test_owner_crud_supplier(self):
        """Owner can create, retrieve, update, and search suppliers with city and TRN."""
        # Create with explicit city & TRN
        resp = self.client.post(
            "/api/v1/suppliers/",
            data=json.dumps({
                "supplier_code": "SUP-102",
                "name": "Gulf Hatchery",
                "phone": "+97172284000",
                "email": "orders@gulfhatchery.ae",
                "trn": "100998877665544",
                "city": "Ras Al Khaimah",
                "address": "Al Nakheel, Ras Al Khaimah",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        created_data = resp.json()
        self.assertEqual(created_data["city"], "Ras Al Khaimah")
        self.assertEqual(created_data["trn"], "100998877665544")
        self.assertEqual(created_data["supplier_code"], "SUP-102")

        # Search by city and TRN
        city_list = self.client.get(
            "/api/v1/suppliers/?search=Khaimah",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(city_list.status_code, status.HTTP_200_OK)
        self.assertEqual(len(city_list.json()), 1)
        self.assertEqual(city_list.json()[0]["supplier_code"], "SUP-102")

        # Update existing supplier
        patch_resp = self.client.patch(
            f"/api/v1/suppliers/{self.supplier.id}/",
            data=json.dumps({
                "contact_person": "Eng. Tariq",
                "city": "Dubai",
                "trn": "100555666777888",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.supplier.refresh_from_db()
        self.assertEqual(self.supplier.contact_person, "Eng. Tariq")
        self.assertEqual(self.supplier.city, "Dubai")
        self.assertEqual(self.supplier.trn, "100555666777888")

    def test_create_supplier_without_city_returns_400(self):
        """Missing, blank, whitespace, or null city must return HTTP 400 rather than IntegrityError."""
        base_payload = {
            "name": "No City Poultry Farm",
            "phone": "+971501234567",
        }
        for bad_payload in (
            base_payload,
            {**base_payload, "city": ""},
            {**base_payload, "city": "   "},
            {**base_payload, "city": None},
        ):
            resp = self.client.post(
                "/api/v1/suppliers/",
                data=json.dumps(bad_payload),
                content_type="application/json",
                HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
            )
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("city", resp.json())
        self.assertEqual(Supplier.objects.filter(name="No City Poultry Farm").count(), 0)

    def test_supplier_required_fields_code_and_trn_validation(self):
        """Auto-generated supplier_code, duplicate code rejection, null optional fields, and required fields."""
        # Missing name and phone returns 400
        missing_resp = self.client.post(
            "/api/v1/suppliers/",
            data=json.dumps({"city": "Sharjah"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(missing_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", missing_resp.json())
        self.assertIn("phone", missing_resp.json())

        # Blank supplier_code auto-generates, and null optional strings normalize safely
        auto_resp = self.client.post(
            "/api/v1/suppliers/",
            data=json.dumps({
                "supplier_code": "",
                "name": "Dhaid Egg Producers",
                "phone": "+97168821111",
                "city": "Dhaid",
                "trn": None,
                "address": None,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(auto_resp.status_code, status.HTTP_201_CREATED)
        auto_data = auto_resp.json()
        self.assertTrue(auto_data["supplier_code"].startswith("SUP-"))
        self.assertEqual(auto_data["city"], "Dhaid")
        self.assertEqual(auto_data["trn"], "")

        # Duplicate supplier_code (case-insensitive) returns 400
        dup_resp = self.client.post(
            "/api/v1/suppliers/",
            data=json.dumps({
                "supplier_code": "sup-101",
                "name": "Duplicate Code Farm",
                "phone": "+971509998888",
                "city": "Dubai",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("supplier_code", dup_resp.json())

        # Editing supplier with blank supplier_code returns 400
        blank_code_patch = self.client.patch(
            f"/api/v1/suppliers/{self.supplier.id}/",
            data=json.dumps({"supplier_code": "   "}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(blank_code_patch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("supplier_code", blank_code_patch.json())

    def test_warehouse_read_only_and_salesman_forbidden(self):
        """Warehouse can view suppliers; Salesman is forbidden."""
        # Warehouse can read
        wh_resp = self.client.get(
            "/api/v1/suppliers/",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(wh_resp.status_code, status.HTTP_200_OK)

        # Warehouse cannot write
        wh_post = self.client.post(
            "/api/v1/suppliers/",
            data=json.dumps({"name": "Disallowed Farm", "phone": "+971000000"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(wh_post.status_code, status.HTTP_403_FORBIDDEN)

        # Salesman cannot view
        sales_resp = self.client.get(
            "/api/v1/suppliers/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_token}",
        )
        self.assertEqual(sales_resp.status_code, status.HTTP_403_FORBIDDEN)


# ===========================================================================
# Day 3 Tests: Product, Packaging Units & Pricing
# ===========================================================================
class ProductAndPricingAPITestCase(TestCase):
    """Tests for Products, Packaging Units, and Decimal Pricing."""

    def setUp(self):
        cache.clear()
        self.client = Client()
        self.owner = User.objects.create_user(
            email="owner_prod@jadeed.ae",
            password="OwnerPassword123!",
            role=UserRole.OWNER,
        )
        self.salesman = User.objects.create_user(
            email="salesman_prod@jadeed.ae",
            password="SalesPassword123!",
            role=UserRole.SALESMAN,
        )

        self.owner_token = str(RefreshToken.for_user(self.owner).access_token)
        self.salesman_token = str(RefreshToken.for_user(self.salesman).access_token)

        self.unit_tray = PackagingUnit.objects.create(
            name=PackagingUnitType.TRAY,
            eggs_per_unit=30,
        )
        self.unit_carton = PackagingUnit.objects.create(
            name=PackagingUnitType.CARTON,
            eggs_per_unit=360,
        )

        self.product = Product.objects.create(
            product_code="PRD-0100",
            name="White Table Eggs — Large",
            egg_type=EggType.WHITE,
            size=EggSize.LARGE,
            brand="Al Jazira",
        )

    def tearDown(self):
        cache.clear()

    def test_create_and_retrieve_product(self):
        """Owner creates and retrieves an egg product."""
        resp = self.client.post(
            "/api/v1/products/",
            data=json.dumps({
                "product_code": "PRD-0101",
                "name": "Brown Farm Eggs — Medium",
                "egg_type": "BROWN",
                "size": "MEDIUM",
                "brand": "Al Jazira Gold",
                "description": "Rich yolk fresh brown eggs.",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        get_resp = self.client.get(
            f"/api/v1/products/{resp.json()['id']}/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_token}",
        )
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(get_resp.json()["name"], "Brown Farm Eggs — Medium")

    def test_packaging_units_and_validation(self):
        """Packaging units require positive integer egg count."""
        resp = self.client.post(
            "/api/v1/packaging-units/",
            data=json.dumps({"name": "BOX", "eggs_per_unit": 180}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        # Invalid zero or negative eggs
        resp_invalid = self.client.post(
            "/api/v1/packaging-units/",
            data=json.dumps({"name": "CRATE", "eggs_per_unit": 0}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp_invalid.status_code, status.HTTP_400_BAD_REQUEST)

    def test_decimal_pricing_accuracy(self):
        """Pricing handles exact decimal currency amounts without float issues."""
        resp = self.client.post(
            "/api/v1/product-prices/",
            data=json.dumps({
                "product": str(self.product.id),
                "packaging_unit": str(self.unit_tray.id),
                "selling_price": "18.50",
                "purchase_price": "15.25",
                "currency": "AED",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        price_id = resp.json()["id"]

        price_obj = ProductPrice.objects.get(id=price_id)
        self.assertEqual(price_obj.selling_price, Decimal("18.50"))
        self.assertEqual(price_obj.purchase_price, Decimal("15.25"))

        # Zero or negative selling price rejected
        resp_bad_price = self.client.post(
            "/api/v1/product-prices/",
            data=json.dumps({
                "product": str(self.product.id),
                "packaging_unit": str(self.unit_carton.id),
                "selling_price": "0.00",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp_bad_price.status_code, status.HTTP_400_BAD_REQUEST)

    def test_salesman_read_only_access(self):
        """Salesman has read-only access to products and packaging units."""
        # Salesman can view
        list_resp = self.client.get(
            "/api/v1/products/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_token}",
        )
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)

        # Salesman cannot create product
        post_resp = self.client.post(
            "/api/v1/products/",
            data=json.dumps({"name": "Disallowed Product"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_token}",
        )
        self.assertEqual(post_resp.status_code, status.HTTP_403_FORBIDDEN)


# ===========================================================================
# Day 4 Tests: Inventory and Stock Management
# ===========================================================================
class InventoryAndStockManagementAPITestCase(TestCase):
    """
    Day 4 Comprehensive Test Suite covering:
      1. Stock receiving increases warehouse stock
      2. Stock transfer decreases warehouse stock
      3. Stock transfer increases salesman stock
      4. Warehouse and salesman balances reconcile (conservation of stock)
      5. Insufficient stock transfer is rejected
      6. Negative stock is impossible
      7. Salesman cannot view another salesman's stock
      8. Salesman cannot modify stock directly
      9. Returns increase warehouse stock only after approval
      10. Damaged stock is excluded from sellable stock
      11. Packaging conversions are exact and frozen
      12. Ledger movements audit trail & role scoping
      13. Low stock alert reporting
    """

    def setUp(self):
        # 1. Create Users
        self.owner = User.objects.create_user(
            email="owner_inv@jadeed.ae",
            password="OwnerPassword123!",
            role=UserRole.OWNER,
            first_name="Humaid",
            last_name="Al Nuaimi",
        )
        self.manager = User.objects.create_user(
            email="manager_inv@jadeed.ae",
            password="ManagerPassword123!",
            role=UserRole.MANAGER,
            first_name="Bilal",
            last_name="Farooq",
        )
        self.warehouse_user = User.objects.create_user(
            email="wh_inv@jadeed.ae",
            password="WarehousePassword123!",
            role=UserRole.WAREHOUSE,
            first_name="Saeed",
            last_name="Qasimi",
        )
        self.salesman_a = User.objects.create_user(
            email="sales_a_inv@jadeed.ae",
            password="SalesPassword123!",
            role=UserRole.SALESMAN,
            first_name="Rashid",
            last_name="Khan",
        )
        self.salesman_b = User.objects.create_user(
            email="sales_b_inv@jadeed.ae",
            password="SalesPassword123!",
            role=UserRole.SALESMAN,
            first_name="Tariq",
            last_name="Mahmood",
        )
        self.accountant = User.objects.create_user(
            email="acc_inv@jadeed.ae",
            password="AccountantPassword123!",
            role=UserRole.ACCOUNTANT,
            first_name="Farah",
            last_name="Siddiqui",
        )

        # Tokens
        self.owner_token = str(AccessToken.for_user(self.owner))
        self.manager_token = str(AccessToken.for_user(self.manager))
        self.warehouse_token = str(AccessToken.for_user(self.warehouse_user))
        self.salesman_a_token = str(AccessToken.for_user(self.salesman_a))
        self.salesman_b_token = str(AccessToken.for_user(self.salesman_b))
        self.accountant_token = str(AccessToken.for_user(self.accountant))

        # 2. Warehouses
        self.wh_central = Warehouse.objects.create(
            name="Test Central Depot",
            location="Al Aweer, Dubai",
        )
        self.wh_cold = Warehouse.objects.create(
            name="Test Cold Store",
            location="Industrial Area, Sharjah",
        )

        # 3. Packaging Units
        self.tray = PackagingUnit.objects.create(
            name=PackagingUnitType.TRAY,
            eggs_per_unit=30,
        )
        self.carton = PackagingUnit.objects.create(
            name=PackagingUnitType.CARTON,
            eggs_per_unit=360,
        )

        # 4. Products
        self.product_white = Product.objects.create(
            product_code="PRD-WHITE-M",
            name="White Table Eggs Medium",
            egg_type=EggType.WHITE,
            size=EggSize.MEDIUM,
        )
        self.product_brown = Product.objects.create(
            product_code="PRD-BROWN-L",
            name="Brown Farm Eggs Large",
            egg_type=EggType.BROWN,
            size=EggSize.LARGE,
        )

    def test_stock_receiving_increases_warehouse_stock(self):
        """1. Stock receiving increases warehouse stock."""
        resp = self.client.post(
            "/api/v1/inventory/receive/",
            data=json.dumps({
                "product_id": str(self.product_white.id),
                "warehouse_id": str(self.wh_central.id),
                "batch_number": "BATCH-001",
                "quantity": 50,  # 50 Cartons = 18,000 eggs
                "packaging_unit_id": str(self.carton.id),
                "reference_number": "PO-999",
                "notes": "Intake from poultry farm",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        data = resp.json()
        self.assertEqual(data["base_quantity"], 18000)
        self.assertEqual(data["movement_type"], "RECEIPT")

        # Verify warehouse balance API
        bal_resp = self.client.get(
            f"/api/v1/inventory/balances/warehouse/?warehouse_id={self.wh_central.id}&product_id={self.product_white.id}",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(bal_resp.status_code, status.HTTP_200_OK)
        results = bal_resp.json()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["balance_eggs"], 18000)
        self.assertEqual(results[0]["cartons"], 50)

    def test_stock_transfer_decreases_warehouse_and_increases_salesman(self):
        """2 & 3. Stock transfer decreases warehouse stock and increases salesman stock."""
        # Step A: Receive 100 cartons (36,000 eggs)
        self.client.post(
            "/api/v1/inventory/receive/",
            data=json.dumps({
                "product_id": str(self.product_white.id),
                "warehouse_id": str(self.wh_central.id),
                "batch_number": "BATCH-002",
                "quantity": 100,
                "packaging_unit_id": str(self.carton.id),
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )

        # Step B: Transfer 10 cartons (3,600 eggs) to Salesman A
        transfer_resp = self.client.post(
            "/api/v1/inventory/issue/",
            data=json.dumps({
                "salesman_id": self.salesman_a.id,
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "quantity": 10,
                "packaging_unit_id": str(self.carton.id),
                "reference_number": "DISPATCH-01",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(transfer_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(transfer_resp.json()["base_quantity"], 3600)

        # Step C: Verify warehouse balance decreased to 32,400 eggs
        wh_bal = self.client.get(
            f"/api/v1/inventory/balances/warehouse/?warehouse_id={self.wh_central.id}&product_id={self.product_white.id}",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        ).json()[0]["balance_eggs"]
        self.assertEqual(wh_bal, 32400)

        # Step D: Verify Salesman A balance increased to 3,600 eggs
        salesman_bal = self.client.get(
            f"/api/v1/inventory/balances/salesman/?salesman_id={self.salesman_a.id}&product_id={self.product_white.id}",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        ).json()[0]["balance_eggs"]
        self.assertEqual(salesman_bal, 3600)

    def test_warehouse_and_salesman_balances_reconcile(self):
        """4. Balances reconcile: total eggs received equals sum of locations."""
        # Receive 50 cartons = 18,000 eggs
        self.client.post(
            "/api/v1/inventory/receive/",
            data=json.dumps({
                "product_id": str(self.product_brown.id),
                "warehouse_id": str(self.wh_cold.id),
                "batch_number": "BATCH-BR-01",
                "quantity": 50,
                "packaging_unit_id": str(self.carton.id),
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )

        # Transfer 5 cartons (1,800 eggs) to Salesman A
        self.client.post(
            "/api/v1/inventory/issue/",
            data=json.dumps({
                "salesman_id": self.salesman_a.id,
                "warehouse_id": str(self.wh_cold.id),
                "product_id": str(self.product_brown.id),
                "quantity": 5,
                "packaging_unit_id": str(self.carton.id),
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )

        # Transfer 3 cartons (1,080 eggs) to Salesman B
        self.client.post(
            "/api/v1/inventory/issue/",
            data=json.dumps({
                "salesman_id": self.salesman_b.id,
                "warehouse_id": str(self.wh_cold.id),
                "product_id": str(self.product_brown.id),
                "quantity": 3,
                "packaging_unit_id": str(self.carton.id),
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )

        # Reconcile: 18,000 == 15,120 (wh) + 1,800 (A) + 1,080 (B)
        wh_loc = StockLocation.get_warehouse_location(self.wh_cold)
        sm_a_loc = StockLocation.get_salesman_location(self.salesman_a)
        sm_b_loc = StockLocation.get_salesman_location(self.salesman_b)

        from .inventory_service import get_location_balance
        bal_wh = get_location_balance(wh_loc, self.product_brown)
        bal_a = get_location_balance(sm_a_loc, self.product_brown)
        bal_b = get_location_balance(sm_b_loc, self.product_brown)

        self.assertEqual(bal_wh, 15120)
        self.assertEqual(bal_a, 1800)
        self.assertEqual(bal_b, 1080)
        self.assertEqual(bal_wh + bal_a + bal_b, 18000)

    def test_insufficient_stock_transfer_is_rejected_and_negative_stock_impossible(self):
        """5 & 6. Insufficient stock transfer is rejected and negative stock is impossible."""
        # Warehouse currently has 0 eggs. Attempt to transfer 1 carton
        resp = self.client.post(
            "/api/v1/inventory/issue/",
            data=json.dumps({
                "salesman_id": self.salesman_a.id,
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "quantity": 1,
                "packaging_unit_id": str(self.carton.id),
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Verify warehouse balance remains strictly 0 (never negative)
        wh_loc = StockLocation.get_warehouse_location(self.wh_central)
        from .inventory_service import get_location_balance
        self.assertEqual(get_location_balance(wh_loc, self.product_white), 0)

    def test_salesman_cannot_view_another_salesman_stock(self):
        """7. Salesman cannot view another salesman's stock."""
        # Give Salesman B 1 carton (360 eggs)
        self.client.post(
            "/api/v1/inventory/receive/",
            data=json.dumps({
                "product_id": str(self.product_white.id),
                "warehouse_id": str(self.wh_central.id),
                "batch_number": "BATCH-SEC-01",
                "quantity": 10,
                "packaging_unit_id": str(self.carton.id),
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.client.post(
            "/api/v1/inventory/issue/",
            data=json.dumps({
                "salesman_id": self.salesman_b.id,
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "quantity": 1,
                "packaging_unit_id": str(self.carton.id),
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )

        # Salesman A requests Salesman B's stock explicitly
        resp = self.client.get(
            f"/api/v1/inventory/balances/salesman/?salesman_id={self.salesman_b.id}",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # Endpoint strictly forces query to request.user (Salesman A)
        data = resp.json()
        for item in data:
            self.assertEqual(item["salesman_id"], self.salesman_a.id)

    def test_salesman_cannot_modify_stock_directly(self):
        """8. Salesman cannot modify stock directly (receive, issue or adjust)."""
        # Attempt receiving -> 403
        resp_receive = self.client.post(
            "/api/v1/inventory/receive/",
            data=json.dumps({
                "product_id": str(self.product_white.id),
                "warehouse_id": str(self.wh_central.id),
                "batch_number": "BAD-RECEIVE",
                "quantity": 10,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp_receive.status_code, status.HTTP_403_FORBIDDEN)

        # Attempt issue -> 403
        resp_issue = self.client.post(
            "/api/v1/inventory/issue/",
            data=json.dumps({
                "salesman_id": self.salesman_a.id,
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "quantity": 1,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp_issue.status_code, status.HTTP_403_FORBIDDEN)

        # Attempt adjustment -> 403
        resp_adjust = self.client.post(
            "/api/v1/inventory/adjust/",
            data=json.dumps({
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "quantity": 10,
                "adjustment_type": "INCREASE",
                "reason": "Unauthorized hack",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp_adjust.status_code, status.HTTP_403_FORBIDDEN)

    def test_returns_increase_warehouse_stock_after_approval(self):
        """9. Returns increase warehouse stock only after confirmation."""
        # 1. Setup: Give Salesman A 10 cartons (3,600 eggs)
        self.client.post(
            "/api/v1/inventory/receive/",
            data=json.dumps({
                "product_id": str(self.product_white.id),
                "warehouse_id": str(self.wh_central.id),
                "batch_number": "BATCH-RET-01",
                "quantity": 20,
                "packaging_unit_id": str(self.carton.id),
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.client.post(
            "/api/v1/inventory/issue/",
            data=json.dumps({
                "salesman_id": self.salesman_a.id,
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "quantity": 10,
                "packaging_unit_id": str(self.carton.id),
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )

        from .inventory_service import get_location_balance
        wh_loc = StockLocation.get_warehouse_location(self.wh_central)
        sm_a_loc = StockLocation.get_salesman_location(self.salesman_a)

        self.assertEqual(get_location_balance(wh_loc, self.product_white), 3600)
        self.assertEqual(get_location_balance(sm_a_loc, self.product_white), 3600)

        # 2. Salesman A submits return request for 2 cartons (720 eggs)
        ret_resp = self.client.post(
            "/api/v1/return-requests/",
            data=json.dumps({
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "quantity": 2,
                "packaging_unit_id": str(self.carton.id),
                "reason": "Customer canceled evening event; returning unsold stock",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(ret_resp.status_code, status.HTTP_201_CREATED)
        return_id = ret_resp.json()["id"]
        self.assertEqual(ret_resp.json()["status"], "PENDING")

        # Crucial check: Warehouse stock has NOT increased yet!
        self.assertEqual(get_location_balance(wh_loc, self.product_white), 3600)

        # 3. Salesman attempts to confirm their own return -> 403 Forbidden
        confirm_sales_resp = self.client.post(
            f"/api/v1/return-requests/{return_id}/confirm/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(confirm_sales_resp.status_code, status.HTTP_403_FORBIDDEN)

        # 4. Warehouse manager confirms return request
        confirm_resp = self.client.post(
            f"/api/v1/return-requests/{return_id}/confirm/",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(confirm_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(confirm_resp.json()["status"], "CONFIRMED")

        # Now warehouse stock increased by 720 eggs (to 4,320)
        # Salesman stock decreased by 720 eggs (to 2,880)
        self.assertEqual(get_location_balance(wh_loc, self.product_white), 4320)
        self.assertEqual(get_location_balance(sm_a_loc, self.product_white), 2880)

    def test_damaged_stock_excluded_from_sellable_stock(self):
        """10. Damaged stock is excluded from sellable stock."""
        # Receive 5 cartons (1,800 eggs) in warehouse
        self.client.post(
            "/api/v1/inventory/receive/",
            data=json.dumps({
                "product_id": str(self.product_white.id),
                "warehouse_id": str(self.wh_central.id),
                "batch_number": "BATCH-DMG-01",
                "quantity": 5,
                "packaging_unit_id": str(self.carton.id),
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )

        wh_loc = StockLocation.get_warehouse_location(self.wh_central)

        # Record 1 tray (30 eggs) of handling damage
        dmg_resp = self.client.post(
            "/api/v1/damage-records/",
            data=json.dumps({
                "product_id": str(self.product_white.id),
                "location_id": str(wh_loc.id),
                "quantity": 1,
                "packaging_unit_id": str(self.tray.id),
                "reason": "Dropped during forklift pallet transfer",
                "notes": "Bottom tray crushed",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(dmg_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(dmg_resp.json()["base_quantity"], 30)

        # Check inventory summary API:
        # Sellable stock must be 1,770 eggs (1,800 - 30)
        # Damaged stock must be 30 eggs
        summary_resp = self.client.get(
            "/api/v1/inventory/summary/",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(summary_resp.status_code, status.HTTP_200_OK)
        data = summary_resp.json()
        self.assertEqual(data["total_damaged_stock_eggs"], 30)
        self.assertEqual(data["total_sellable_stock_eggs"], 1770)

    def test_packaging_conversion_and_frozen_history(self):
        """11. Packaging conversions are exact and history remains immutable."""
        # 1 tray = 30 eggs. Quantity = 5 -> 150 eggs
        rec = self.client.post(
            "/api/v1/inventory/receive/",
            data=json.dumps({
                "product_id": str(self.product_brown.id),
                "warehouse_id": str(self.wh_central.id),
                "batch_number": "BATCH-CONV-01",
                "quantity": 5,
                "packaging_unit_id": str(self.tray.id),
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(rec.status_code, status.HTTP_201_CREATED)
        mov_id = rec.json()["id"]
        mov = StockMovement.objects.get(id=mov_id)
        self.assertEqual(mov.base_quantity, 150)

        # Silently edit packaging unit eggs_per_unit in DB
        self.tray.eggs_per_unit = 36
        self.tray.save()

        # The historical movement's base_quantity remains frozen at 150!
        mov.refresh_from_db()
        self.assertEqual(mov.base_quantity, 150)

    def test_movement_ledger_search_and_role_scoping(self):
        """12. Ledger movements audit trail and salesman scoping."""
        # Warehouse receives stock
        self.client.post(
            "/api/v1/inventory/receive/",
            data=json.dumps({
                "product_id": str(self.product_white.id),
                "warehouse_id": str(self.wh_central.id),
                "batch_number": "BATCH-AUDIT",
                "quantity": 10,
                "packaging_unit_id": str(self.carton.id),
                "reference_number": "REF-WH-ONLY",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )

        # Salesman A should NOT see the warehouse intake movement
        sm_resp = self.client.get(
            "/api/v1/movements/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(sm_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(sm_resp.json()["results"]), 0)

        # Manager sees the movement
        mgr_resp = self.client.get(
            "/api/v1/movements/",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(mgr_resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(mgr_resp.json()["results"]), 1)

    def test_low_stock_alert_reporting(self):
        """13. Low stock alert reporting for products under threshold."""
        # Product with 0 stock triggers low stock alert
        alert_resp = self.client.get(
            "/api/v1/inventory/low-stock/",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(alert_resp.status_code, status.HTTP_200_OK)
        data = alert_resp.json()
        self.assertTrue(any(p["product_id"] == str(self.product_white.id) for p in data))

    def test_physical_stock_reconciliation_decrease(self):
        """14. Physical stock reconciliation: Decrease from 500 trays to 480 trays."""
        # 1. Initial intake of 500 trays (15,000 eggs)
        receive_stock(
            product=self.product_white,
            warehouse=self.wh_central,
            batch_number="BATCH-RECON-01",
            quantity=500,
            packaging_unit=self.tray,
            created_by=self.warehouse_user,
        )
        wh_loc = StockLocation.get_warehouse_location(self.wh_central)
        self.assertEqual(get_location_balance(wh_loc, self.product_white), 15000)

        # 2. Manager adjusts stock based on physical count of 480 trays
        resp = self.client.post(
            "/api/v1/inventory/adjust/",
            data=json.dumps({
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "actual_quantity": 480,
                "packaging_unit_id": str(self.tray.id),
                "reason": "Physical count audit discrepancy (stacking damage found)",
                "notes": "Verified by inventory auditor",
                "idempotency_key": "TEST-RECON-KEY-001",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        data = resp.json()

        # 3. Verify movement details
        self.assertEqual(data["movement_type"], "ADJUSTMENT")
        self.assertEqual(data["quantity"], 20)  # Difference is 20 trays
        self.assertEqual(data["base_quantity"], 600)  # 20 * 30 eggs
        self.assertIn("[Physical Count Reconciliation]", data["notes"])
        self.assertIn("System: 500 Tray (15000 eggs)", data["notes"])
        self.assertIn("Actual: 480 Tray (14400 eggs)", data["notes"])
        self.assertIn("Diff: -20 Tray (-600 eggs)", data["notes"])

        # 4. Verify balance is exactly 480 trays (14,400 eggs)
        new_balance = get_location_balance(wh_loc, self.product_white)
        self.assertEqual(new_balance, 14400)
        self.assertEqual(new_balance // 30, 480)

    def test_physical_stock_reconciliation_increase(self):
        """15. Physical stock reconciliation: Increase from 480 trays to 510 trays."""
        wh_loc = StockLocation.get_warehouse_location(self.wh_central)
        receive_stock(
            product=self.product_white,
            warehouse=self.wh_central,
            batch_number="BATCH-RECON-02",
            quantity=480,
            packaging_unit=self.tray,
            created_by=self.warehouse_user,
        )
        self.assertEqual(get_location_balance(wh_loc, self.product_white), 14400)

        # Owner reconciles count up to 510 trays (+30 trays / +900 eggs)
        resp = self.client.post(
            "/api/v1/inventory/adjust/",
            data=json.dumps({
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "actual_quantity": 510,
                "packaging_unit_id": str(self.tray.id),
                "reason": "Found unrecorded carton stack in back cold room",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.json()["base_quantity"], 900)
        self.assertEqual(get_location_balance(wh_loc, self.product_white), 15300)

    def test_physical_stock_reconciliation_validation_and_idempotency(self):
        """16. Validation: Zero difference, negative actual, duplicate submission protection."""
        wh_loc = StockLocation.get_warehouse_location(self.wh_central)
        receive_stock(
            product=self.product_white,
            warehouse=self.wh_central,
            batch_number="BATCH-VAL-01",
            quantity=100,
            packaging_unit=self.tray,
            created_by=self.warehouse_user,
        )

        # Attempting zero difference
        zero_diff_resp = self.client.post(
            "/api/v1/inventory/adjust/",
            data=json.dumps({
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "actual_quantity": 100,
                "packaging_unit_id": str(self.tray.id),
                "reason": "Checking zero diff",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(zero_diff_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("actual_quantity", zero_diff_resp.json())

        # Attempting negative actual quantity
        neg_resp = self.client.post(
            "/api/v1/inventory/adjust/",
            data=json.dumps({
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "actual_quantity": -5,
                "packaging_unit_id": str(self.tray.id),
                "reason": "Invalid negative count",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(neg_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Non-manager (Salesman / Warehouse) forbidden
        salesman_resp = self.client.post(
            "/api/v1/inventory/adjust/",
            data=json.dumps({
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "actual_quantity": 90,
                "packaging_unit_id": str(self.tray.id),
                "reason": "Salesman attempt",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(salesman_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Idempotency duplicate submission
        key = "IDEM-TEST-123456"
        first_resp = self.client.post(
            "/api/v1/inventory/adjust/",
            data=json.dumps({
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "actual_quantity": 95,
                "packaging_unit_id": str(self.tray.id),
                "reason": "Idempotent recount",
                "idempotency_key": key,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(first_resp.status_code, status.HTTP_201_CREATED)
        first_id = first_resp.json()["id"]

        # Duplicate submit with identical key returns existing movement without changing balance
        second_resp = self.client.post(
            "/api/v1/inventory/adjust/",
            data=json.dumps({
                "warehouse_id": str(self.wh_central.id),
                "product_id": str(self.product_white.id),
                "actual_quantity": 95,
                "packaging_unit_id": str(self.tray.id),
                "reason": "Idempotent recount duplicate",
                "idempotency_key": key,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(second_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second_resp.json()["id"], first_id)
        self.assertEqual(get_location_balance(wh_loc, self.product_white), 95 * 30)


class Day5SalesWorkflowTests(TestCase):
    """
    Day 5 Comprehensive Sales, Orders, Deliveries & Invoices Test Suite.
    Validates:
      1. Order calculation (5% VAT, line total, zero inventory side-effects).
      2. Manager / Owner approval workflow.
      3. Warehouse order preparation.
      4. Full delivery with stock deduction and invoice generation.
      5. Partial deliveries and remaining quantity tracking.
      6. Completion of partial deliveries with subsequent slips and invoices.
      7. Validation preventing delivery exceeding ordered amounts.
      8. Warehouse stock exhaustion handling.
      9. Direct van sales with instant van stock deduction.
      10. Direct sales failure on insufficient van stock.
      11. Isolation of warehouse stock during direct van sales.
      12. Salesman data isolation (cannot access other salesman's orders/invoices).
      13. Immutable invoice snapshots on subsequent catalog/pricing changes.
      14. PDF invoice generation endpoint returning valid binary PDF.
      15. Discount limit validation (cannot exceed gross amount).
    """

    def setUp(self):
        cache.clear()
        self.client = Client()

        # 1. Users & Tokens
        self.owner = User.objects.create_user(
            email="owner_sales@jadeed.ae",
            password="OwnerPassword123!",
            role=UserRole.OWNER,
            first_name="Ahmed",
            last_name="Al-Mansoor",
        )
        self.manager = User.objects.create_user(
            email="mgr_sales@jadeed.ae",
            password="ManagerPassword123!",
            role=UserRole.MANAGER,
            first_name="Fatima",
            last_name="Al-Zahra",
        )
        self.warehouse_user = User.objects.create_user(
            email="wh_sales@jadeed.ae",
            password="WarehousePassword123!",
            role=UserRole.WAREHOUSE,
            first_name="Saeed",
            last_name="Qasimi",
        )
        self.salesman_a = User.objects.create_user(
            email="sales_a_sales@jadeed.ae",
            password="SalesPassword123!",
            role=UserRole.SALESMAN,
            first_name="Rashid",
            last_name="Khan",
        )
        self.salesman_b = User.objects.create_user(
            email="sales_b_sales@jadeed.ae",
            password="SalesPassword123!",
            role=UserRole.SALESMAN,
            first_name="Tariq",
            last_name="Mahmood",
        )
        self.accountant = User.objects.create_user(
            email="acc_sales@jadeed.ae",
            password="AccountantPassword123!",
            role=UserRole.ACCOUNTANT,
            first_name="Farah",
            last_name="Siddiqui",
        )

        self.owner_token = str(AccessToken.for_user(self.owner))
        self.manager_token = str(AccessToken.for_user(self.manager))
        self.warehouse_token = str(AccessToken.for_user(self.warehouse_user))
        self.salesman_a_token = str(AccessToken.for_user(self.salesman_a))
        self.salesman_b_token = str(AccessToken.for_user(self.salesman_b))
        self.accountant_token = str(AccessToken.for_user(self.accountant))

        # 2. Locations & Packaging
        self.warehouse = Warehouse.objects.create(
            name="Main Sales Depot",
            location="Al Aweer Wholesale Market, Dubai",
        )
        self.tray = PackagingUnit.objects.create(
            name=PackagingUnitType.TRAY,
            eggs_per_unit=30,
        )
        self.carton = PackagingUnit.objects.create(
            name=PackagingUnitType.CARTON,
            eggs_per_unit=360,
        )

        # 3. Products & Pricing
        self.product_white = Product.objects.create(
            product_code="EGG-WHT-LRG",
            name="Fresh White Eggs Large",
            egg_type=EggType.WHITE,
            size=EggSize.LARGE,
        )
        self.product_brown = Product.objects.create(
            product_code="EGG-BRN-MED",
            name="Fresh Brown Eggs Medium",
            egg_type=EggType.BROWN,
            size=EggSize.MEDIUM,
        )

        # Prices:
        # White tray: 15.00 AED
        ProductPrice.objects.create(
            product=self.product_white,
            packaging_unit=self.tray,
            selling_price=Decimal("15.00"),
            currency="AED",
        )
        # White carton: 180.00 AED
        ProductPrice.objects.create(
            product=self.product_white,
            packaging_unit=self.carton,
            selling_price=Decimal("180.00"),
            currency="AED",
        )
        # Brown tray: 18.00 AED
        ProductPrice.objects.create(
            product=self.product_brown,
            packaging_unit=self.tray,
            selling_price=Decimal("18.00"),
            currency="AED",
        )

        # 4. Customers
        self.customer_a = Customer.objects.create(
            customer_code="CUST-SM-001",
            name="Al Madina Supermarket",
            customer_type=CustomerType.SUPERMARKET,
            phone="+971501234567",
            address="Al Barsha 1",
            area="Al Barsha",
            assigned_salesman=self.salesman_a,
        )
        self.customer_b = Customer.objects.create(
            customer_code="CUST-RT-002",
            name="Bait Al Mandi Restaurant",
            customer_type=CustomerType.RESTAURANT,
            phone="+971509876543",
            address="Deira, Dubai",
            area="Deira",
            assigned_salesman=self.salesman_b,
        )

        # 5. Inventory service helpers
        from .inventory_service import receive_stock, transfer_to_salesman
        # Seed 100 cartons (36,000 eggs) into warehouse
        receive_stock(
            product=self.product_white,
            warehouse=self.warehouse,
            batch_number="BATCH-WH-01",
            quantity=100,
            packaging_unit=self.carton,
            created_by=self.warehouse_user,
        )
        # Transfer 10 cartons (3,600 eggs) to Salesman A van
        transfer_to_salesman(
            salesman_user=self.salesman_a,
            warehouse=self.warehouse,
            product=self.product_white,
            quantity=10,
            packaging_unit=self.carton,
            created_by=self.warehouse_user,
        )

    def test_01_create_sales_order_calculates_subtotal_vat_and_no_stock_impact(self):
        """1. Sales order calculation with 5% VAT; no stock deducted at creation."""
        from .inventory_service import get_available_stock
        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        initial_wh_stock = get_available_stock(wh_loc, self.product_white)

        payload = {
            "customer_id": str(self.customer_a.id),
            "notes": "Weekly supermarket replenishment",
            "items": [
                {
                    "product_id": str(self.product_white.id),
                    "packaging_unit_id": str(self.carton.id),
                    "quantity": 2,
                    "unit_price": "180.00",
                    "discount": "0.00",
                    "tax_rate": "5.00",
                },
                {
                    "product_id": str(self.product_white.id),
                    "packaging_unit_id": str(self.tray.id),
                    "quantity": 4,
                    "unit_price": "15.00",
                    "discount": "0.00",
                    "tax_rate": "5.00",
                },
            ],
        }

        resp = self.client.post(
            "/api/v1/orders/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        data = resp.json()

        # Expected:
        # Line 1: 2 * 180 = 360.00; tax = 18.00; line total = 378.00
        # Line 2: 4 * 15 = 60.00; tax = 3.00; line total = 63.00
        # Subtotal: 420.00, Tax: 21.00, Total: 441.00
        self.assertEqual(Decimal(str(data["subtotal"])), Decimal("420.00"))
        self.assertEqual(Decimal(str(data["tax_amount"])), Decimal("21.00"))
        self.assertEqual(Decimal(str(data["total_amount"])), Decimal("441.00"))
        self.assertEqual(data["status"], OrderStatus.PENDING)

        # Inventory check: stock must NOT have changed
        current_wh_stock = get_available_stock(wh_loc, self.product_white)
        self.assertEqual(current_wh_stock, initial_wh_stock)

    def test_02_manager_or_owner_approves_order(self):
        """2. Manager / Owner approves sales order; Salesman cannot approve."""
        order = SalesOrder.objects.create(
            order_number="SO-TEST-02",
            customer=self.customer_a,
            salesman=self.salesman_a,
            subtotal=Decimal("180.00"),
            tax_amount=Decimal("9.00"),
            total_amount=Decimal("189.00"),
            created_by=self.salesman_a,
            status=OrderStatus.PENDING,
        )

        # Salesman attempts to approve -> 403 Forbidden
        sm_resp = self.client.post(
            f"/api/v1/orders/{order.id}/approve/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(sm_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Manager approves -> 200 OK
        mgr_resp = self.client.post(
            f"/api/v1/orders/{order.id}/approve/",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(mgr_resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.APPROVED)
        self.assertEqual(order.approved_by, self.manager)

    def test_03_warehouse_prepares_order(self):
        """3. Warehouse marks order as PREPARING."""
        order = SalesOrder.objects.create(
            order_number="SO-TEST-03",
            customer=self.customer_a,
            salesman=self.salesman_a,
            subtotal=Decimal("180.00"),
            tax_amount=Decimal("9.00"),
            total_amount=Decimal("189.00"),
            created_by=self.salesman_a,
            status=OrderStatus.APPROVED,
        )

        wh_resp = self.client.post(
            f"/api/v1/orders/{order.id}/prepare/",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(wh_resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.PREPARING)

    def test_04_full_delivery_deducts_warehouse_stock_and_creates_invoice(self):
        """4. Full order delivery deducts stock via SALE movement and generates invoice."""
        from .inventory_service import get_location_balance
        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        initial_wh_eggs = get_location_balance(wh_loc, self.product_white)

        order = SalesOrder.objects.create(
            order_number="SO-TEST-04",
            customer=self.customer_a,
            salesman=self.salesman_a,
            subtotal=Decimal("360.00"),
            tax_amount=Decimal("18.00"),
            total_amount=Decimal("378.00"),
            created_by=self.salesman_a,
            status=OrderStatus.APPROVED,
        )
        item = SalesOrderItem.objects.create(
            order=order,
            product=self.product_white,
            packaging_unit=self.carton,
            quantity=2,
            base_quantity=720,
            unit_price=Decimal("180.00"),
            tax_rate=Decimal("5.00"),
            tax_amount=Decimal("18.00"),
            line_total=Decimal("378.00"),
        )

        payload = {
            "warehouse_id": str(self.warehouse.id),
            "notes": "Full dispatch from central depot",
            "items": [
                {
                    "order_item_id": str(item.id),
                    "quantity_delivered": 2,
                }
            ],
        }

        resp = self.client.post(
            f"/api/v1/orders/{order.id}/deliver/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        data = resp.json()

        # Verify order marked DELIVERED
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.DELIVERED)

        # Verify warehouse stock deducted by 720 eggs (2 cartons)
        final_wh_eggs = get_location_balance(wh_loc, self.product_white)
        self.assertEqual(final_wh_eggs, initial_wh_eggs - 720)

        # Verify DeliveryItem has SALE movement
        delivery_id = data["delivery"]["id"]
        delivery = Delivery.objects.get(id=delivery_id)
        del_item = delivery.items.first()
        self.assertIsNotNone(del_item.movement)
        self.assertEqual(del_item.movement.movement_type, MovementType.SALE)
        self.assertEqual(del_item.movement.base_quantity, 720)

        # Verify Invoice generated
        invoice_id = data["invoice"]["id"]
        invoice = Invoice.objects.get(id=invoice_id)
        self.assertEqual(invoice.status, InvoiceStatus.ISSUED)
        self.assertEqual(invoice.total_amount, Decimal("378.00"))
        self.assertEqual(invoice.tax_amount, Decimal("18.00"))

    def test_05_partial_delivery_deducts_proportional_stock_updates_remaining(self):
        """5. Partial delivery (4 of 10 cartons): stock decreases by 4 cartons, remaining is 6."""
        from .inventory_service import get_location_balance
        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        initial_wh_eggs = get_location_balance(wh_loc, self.product_white)

        order = SalesOrder.objects.create(
            order_number="SO-TEST-05",
            customer=self.customer_a,
            salesman=self.salesman_a,
            subtotal=Decimal("1800.00"),
            tax_amount=Decimal("90.00"),
            total_amount=Decimal("1890.00"),
            created_by=self.salesman_a,
            status=OrderStatus.APPROVED,
        )
        item = SalesOrderItem.objects.create(
            order=order,
            product=self.product_white,
            packaging_unit=self.carton,
            quantity=10,
            base_quantity=3600,
            unit_price=Decimal("180.00"),
            tax_rate=Decimal("5.00"),
            tax_amount=Decimal("90.00"),
            line_total=Decimal("1890.00"),
        )

        payload = {
            "warehouse_id": str(self.warehouse.id),
            "notes": "First partial batch: 4 cartons",
            "items": [
                {
                    "order_item_id": str(item.id),
                    "quantity_delivered": 4,
                }
            ],
        }

        resp = self.client.post(
            f"/api/v1/orders/{order.id}/deliver/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        order.refresh_from_db()
        item.refresh_from_db()

        self.assertEqual(order.status, OrderStatus.PARTIALLY_DELIVERED)
        self.assertEqual(item.delivered_quantity, 4)
        self.assertEqual(item.remaining_quantity, 6)

        # Stock deducted by 4 cartons = 1,440 eggs
        final_wh_eggs = get_location_balance(wh_loc, self.product_white)
        self.assertEqual(final_wh_eggs, initial_wh_eggs - 1440)

        # Invoice for partial delivery: 4 * 180 = 720.00, Tax = 36.00, Total = 756.00
        inv = Invoice.objects.filter(sales_order=order).first()
        self.assertEqual(inv.total_amount, Decimal("756.00"))

    def test_06_complete_partial_delivery_second_slip_and_invoice(self):
        """6. Complete remaining partial delivery (6 cartons): order becomes DELIVERED with separate invoice."""
        order = SalesOrder.objects.create(
            order_number="SO-TEST-06",
            customer=self.customer_a,
            salesman=self.salesman_a,
            subtotal=Decimal("1800.00"),
            tax_amount=Decimal("90.00"),
            total_amount=Decimal("1890.00"),
            created_by=self.salesman_a,
            status=OrderStatus.APPROVED,
        )
        item = SalesOrderItem.objects.create(
            order=order,
            product=self.product_white,
            packaging_unit=self.carton,
            quantity=10,
            base_quantity=3600,
            unit_price=Decimal("180.00"),
            tax_rate=Decimal("5.00"),
            tax_amount=Decimal("90.00"),
            line_total=Decimal("1890.00"),
        )

        # Delivery 1: 4 cartons
        self.client.post(
            f"/api/v1/orders/{order.id}/deliver/",
            data=json.dumps({
                "warehouse_id": str(self.warehouse.id),
                "items": [{"order_item_id": str(item.id), "quantity_delivered": 4}],
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )

        # Delivery 2: Remaining 6 cartons
        resp2 = self.client.post(
            f"/api/v1/orders/{order.id}/deliver/",
            data=json.dumps({
                "warehouse_id": str(self.warehouse.id),
                "items": [{"order_item_id": str(item.id), "quantity_delivered": 6}],
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(resp2.status_code, status.HTTP_201_CREATED)
        order.refresh_from_db()
        item.refresh_from_db()

        self.assertEqual(order.status, OrderStatus.DELIVERED)
        self.assertEqual(item.remaining_quantity, 0)
        self.assertEqual(Invoice.objects.filter(sales_order=order).count(), 2)

    def test_07_attempt_delivery_more_than_ordered_fails(self):
        """7. Delivering more than remaining quantity is strictly rejected."""
        order = SalesOrder.objects.create(
            order_number="SO-TEST-07",
            customer=self.customer_a,
            salesman=self.salesman_a,
            subtotal=Decimal("180.00"),
            tax_amount=Decimal("9.00"),
            total_amount=Decimal("189.00"),
            created_by=self.salesman_a,
            status=OrderStatus.APPROVED,
        )
        item = SalesOrderItem.objects.create(
            order=order,
            product=self.product_white,
            packaging_unit=self.carton,
            quantity=1,
            base_quantity=360,
            unit_price=Decimal("180.00"),
            tax_rate=Decimal("5.00"),
            tax_amount=Decimal("9.00"),
            line_total=Decimal("189.00"),
        )

        # Attempt to deliver 2 cartons against order for 1
        resp = self.client.post(
            f"/api/v1/orders/{order.id}/deliver/",
            data=json.dumps({
                "warehouse_id": str(self.warehouse.id),
                "items": [{"order_item_id": str(item.id), "quantity_delivered": 2}],
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("exceeds remaining", str(resp.json()))

    def test_08_delivery_fails_when_insufficient_warehouse_stock(self):
        """8. Delivery attempt fails with clear error when warehouse has insufficient physical stock."""
        # Product Brown has 0 warehouse stock
        order = SalesOrder.objects.create(
            order_number="SO-TEST-08",
            customer=self.customer_a,
            salesman=self.salesman_a,
            subtotal=Decimal("18.00"),
            tax_amount=Decimal("0.90"),
            total_amount=Decimal("18.90"),
            created_by=self.salesman_a,
            status=OrderStatus.APPROVED,
        )
        item = SalesOrderItem.objects.create(
            order=order,
            product=self.product_brown,
            packaging_unit=self.tray,
            quantity=1,
            base_quantity=30,
            unit_price=Decimal("18.00"),
            tax_rate=Decimal("5.00"),
            tax_amount=Decimal("0.90"),
            line_total=Decimal("18.90"),
        )

        resp = self.client.post(
            f"/api/v1/orders/{order.id}/deliver/",
            data=json.dumps({
                "warehouse_id": str(self.warehouse.id),
                "items": [{"order_item_id": str(item.id), "quantity_delivered": 1}],
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Insufficient stock", str(resp.json()))

    def test_09_direct_van_sale_deducts_strictly_from_salesman_stock(self):
        """9. Direct van sale executes atomically, deducting strictly from salesman van stock."""
        from .inventory_service import get_location_balance
        sm_loc = StockLocation.get_salesman_location(self.salesman_a)
        initial_van_stock = get_location_balance(sm_loc, self.product_white)
        self.assertEqual(initial_van_stock, 3600)  # 10 cartons transferred in setUp

        payload = {
            "customer_id": str(self.customer_a.id),
            "notes": "Instant van delivery at supermarket",
            "items": [
                {
                    "product_id": str(self.product_white.id),
                    "packaging_unit_id": str(self.carton.id),
                    "quantity": 2,
                    "unit_price": "180.00",
                    "discount": "0.00",
                    "tax_rate": "5.00",
                }
            ],
        }

        resp = self.client.post(
            "/api/v1/sales/direct/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        data = resp.json()

        # Check SalesOrder
        self.assertEqual(data["order"]["sales_type"], SalesType.DIRECT_SALE)
        self.assertEqual(data["order"]["status"], OrderStatus.DELIVERED)

        # Check Van Stock: 3600 - 720 = 2880 eggs (8 cartons)
        final_van_stock = get_location_balance(sm_loc, self.product_white)
        self.assertEqual(final_van_stock, 2880)

        # Check Tax Invoice
        self.assertEqual(Decimal(str(data["invoice"]["total_amount"])), Decimal("378.00"))
        self.assertEqual(Decimal(str(data["invoice"]["tax_amount"])), Decimal("18.00"))

    def test_10_direct_sale_fails_when_van_has_insufficient_stock(self):
        """10. Direct sale fails immediately when salesman van stock is insufficient."""
        # Salesman B has 0 stock in his van
        payload = {
            "customer_id": str(self.customer_b.id),
            "items": [
                {
                    "product_id": str(self.product_white.id),
                    "packaging_unit_id": str(self.carton.id),
                    "quantity": 1,
                    "unit_price": "180.00",
                }
            ],
        }

        resp = self.client.post(
            "/api/v1/sales/direct/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_b_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Insufficient stock", str(resp.json()))

    def test_11_direct_sale_does_not_affect_warehouse_stock(self):
        """11. Direct van sale strictly consumes van inventory; central warehouse is untouched."""
        from .inventory_service import get_location_balance
        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        initial_wh_eggs = get_location_balance(wh_loc, self.product_white)

        payload = {
            "customer_id": str(self.customer_a.id),
            "items": [
                {
                    "product_id": str(self.product_white.id),
                    "packaging_unit_id": str(self.carton.id),
                    "quantity": 1,
                    "unit_price": "180.00",
                }
            ],
        }

        resp = self.client.post(
            "/api/v1/sales/direct/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        current_wh_eggs = get_location_balance(wh_loc, self.product_white)
        self.assertEqual(current_wh_eggs, initial_wh_eggs)

    def test_12_salesman_cannot_access_other_salesman_orders_or_invoices(self):
        """12. Salesman data isolation: Salesman B cannot view Salesman A's orders or invoices."""
        order_a = SalesOrder.objects.create(
            order_number="SO-ISOLATION-A",
            customer=self.customer_a,
            salesman=self.salesman_a,
            subtotal=Decimal("180.00"),
            tax_amount=Decimal("9.00"),
            total_amount=Decimal("189.00"),
            created_by=self.salesman_a,
            status=OrderStatus.PENDING,
        )

        # Salesman B list orders
        resp_b = self.client.get(
            "/api/v1/orders/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_b_token}",
        )
        self.assertEqual(resp_b.status_code, status.HTTP_200_OK)
        data_b = resp_b.json()
        orders_b = data_b.get("results", data_b) if isinstance(data_b, dict) else data_b
        order_ids_b = [o["id"] for o in orders_b]
        self.assertNotIn(str(order_a.id), order_ids_b)

        # Salesman A list orders
        resp_a = self.client.get(
            "/api/v1/orders/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp_a.status_code, status.HTTP_200_OK)
        data_a = resp_a.json()
        orders_a = data_a.get("results", data_a) if isinstance(data_a, dict) else data_a
        order_ids_a = [o["id"] for o in orders_a]
        self.assertIn(str(order_a.id), order_ids_a)

    def test_13_immutable_invoice_snapshot_preserved_on_catalog_updates(self):
        """13. Invoices preserve immutable price and product snapshots even after catalog edits."""
        # Direct sale creates an invoice
        payload = {
            "customer_id": str(self.customer_a.id),
            "items": [
                {
                    "product_id": str(self.product_white.id),
                    "packaging_unit_id": str(self.carton.id),
                    "quantity": 1,
                    "unit_price": "180.00",
                }
            ],
        }
        resp = self.client.post(
            "/api/v1/sales/direct/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        inv_id = resp.json()["invoice"]["id"]

        # Later, manager changes product name and product price
        self.product_white.name = "Renamed White Eggs 2027"
        self.product_white.save()

        price_obj = ProductPrice.objects.get(product=self.product_white, packaging_unit=self.carton)
        price_obj.selling_price = Decimal("250.00")
        price_obj.save()

        # Fetch existing invoice: must still show original name and 180.00 AED
        inv_resp = self.client.get(
            f"/api/v1/invoices/{inv_id}/",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(inv_resp.status_code, status.HTTP_200_OK)
        inv_data = inv_resp.json()

        item_data = inv_data["items"][0]
        self.assertEqual(item_data["product_name"], "Fresh White Eggs Large")
        self.assertEqual(Decimal(str(item_data["unit_price"])), Decimal("180.00"))
        self.assertEqual(Decimal(str(inv_data["total_amount"])), Decimal("189.00"))

    def test_14_pdf_invoice_endpoint_returns_pdf(self):
        """14. GET /api/v1/invoices/{id}/pdf/ returns binary PDF with valid header."""
        # Create a direct sale to get an invoice
        payload = {
            "customer_id": str(self.customer_a.id),
            "items": [
                {
                    "product_id": str(self.product_white.id),
                    "packaging_unit_id": str(self.carton.id),
                    "quantity": 1,
                    "unit_price": "180.00",
                }
            ],
        }
        sale_resp = self.client.post(
            "/api/v1/sales/direct/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        inv_id = sale_resp.json()["invoice"]["id"]

        # Request PDF
        pdf_resp = self.client.get(
            f"/api/v1/invoices/{inv_id}/pdf/",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))



    def test_15_discount_cannot_exceed_line_total(self):
        """15. Discount cannot exceed the gross line total (and salesman policy)."""
        # A. Salesman cannot exceed 10% discount threshold
        payload_salesman = {
            "customer_id": str(self.customer_a.id),
            "items": [
                {
                    "product_id": str(self.product_white.id),
                    "packaging_unit_id": str(self.carton.id),
                    "quantity": 1,
                    "unit_price": "180.00",
                    "discount": "25.00",  # exceeds 10% (18.00)
                }
            ],
        }

        resp_sm = self.client.post(
            "/api/v1/orders/",
            data=json.dumps(payload_salesman),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp_sm.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("exceeds salesman threshold", str(resp_sm.json()))

        # B. Owner cannot set discount exceeding gross line amount
        payload_owner = {
            "customer_id": str(self.customer_a.id),
            "items": [
                {
                    "product_id": str(self.product_white.id),
                    "packaging_unit_id": str(self.carton.id),
                    "quantity": 1,
                    "unit_price": "180.00",
                    "discount": "250.00",  # exceeds 180.00
                }
            ],
        }

        resp_owner = self.client.post(
            "/api/v1/orders/",
            data=json.dumps(payload_owner),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp_owner.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("cannot exceed the line amount", str(resp_owner.json()))


class Day6PaymentAndDashboardTests(TestCase):
    """
    Day 6 Comprehensive Test Suite:
      - Payments & Collections (Cash, Card, Bank Transfer)
      - Partial and Multi-Invoice Allocations
      - Overpayment Allocation Rejection
      - Idempotency Duplicate Prevention
      - Customer Balance & Running Statement Calculation
      - Salesman Scoping & Collection Isolation
      - Cash Handover Reconciliation & Double-Handover Prevention
      - Operational Expense Multi-Tier Approvals
      - Owner Financial Command Dashboard Metric Accuracy
      - Exclusion of Draft and Cancelled Invoices from Receivables
      - CSV and PDF Statement Exports
    """

    def setUp(self):
        cache.clear()
        self.client = Client()

        # 1. Users
        self.owner = User.objects.create_user(
            email="owner_fin@jadeed.ae",
            password="OwnerPassword123!",
            role=UserRole.OWNER,
            first_name="Ahmed",
            last_name="Al-Mansoor",
        )
        self.manager = User.objects.create_user(
            email="mgr_fin@jadeed.ae",
            password="ManagerPassword123!",
            role=UserRole.MANAGER,
            first_name="Fatima",
            last_name="Al-Zahra",
        )
        self.accountant = User.objects.create_user(
            email="acc_fin@jadeed.ae",
            password="AccountantPassword123!",
            role=UserRole.ACCOUNTANT,
            first_name="Farah",
            last_name="Siddiqui",
        )
        self.salesman_a = User.objects.create_user(
            email="sales_a_fin@jadeed.ae",
            password="SalesPassword123!",
            role=UserRole.SALESMAN,
            first_name="Rashid",
            last_name="Khan",
        )
        self.salesman_b = User.objects.create_user(
            email="sales_b_fin@jadeed.ae",
            password="SalesPassword123!",
            role=UserRole.SALESMAN,
            first_name="Tariq",
            last_name="Mahmood",
        )
        self.warehouse_user = User.objects.create_user(
            email="wh_fin@jadeed.ae",
            password="WarehousePassword123!",
            role=UserRole.WAREHOUSE,
            first_name="Saeed",
            last_name="Qasimi",
        )

        self.owner_token = str(AccessToken.for_user(self.owner))
        self.manager_token = str(AccessToken.for_user(self.manager))
        self.accountant_token = str(AccessToken.for_user(self.accountant))
        self.salesman_a_token = str(AccessToken.for_user(self.salesman_a))
        self.salesman_b_token = str(AccessToken.for_user(self.salesman_b))
        self.warehouse_token = str(AccessToken.for_user(self.warehouse_user))

        # 2. Customers
        self.customer_a = Customer.objects.create(
            customer_code="CUST-FIN-001",
            name="Al Barsha Hypermarket",
            customer_type=CustomerType.SUPERMARKET,
            phone="+971501112233",
            address="Al Barsha 1, Dubai",
            area="Al Barsha",
            credit_limit=Decimal("10000.00"),
            assigned_salesman=self.salesman_a,
        )
        self.customer_b = Customer.objects.create(
            customer_code="CUST-FIN-002",
            name="Deira Mandi House",
            customer_type=CustomerType.RESTAURANT,
            phone="+971504445566",
            address="Deira, Dubai",
            area="Deira",
            credit_limit=Decimal("5000.00"),
            assigned_salesman=self.salesman_b,
        )

        # 3. Invoices for testing
        # Customer A: Invoice 1 for 378.00 AED
        self.invoice_1 = Invoice.objects.create(
            invoice_number="INV-TEST-001",
            customer=self.customer_a,
            subtotal=Decimal("360.00"),
            taxable_amount=Decimal("360.00"),
            tax_amount=Decimal("18.00"),
            total_amount=Decimal("378.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.salesman_a,
        )
        # Customer A: Invoice 2 for 210.00 AED
        self.invoice_2 = Invoice.objects.create(
            invoice_number="INV-TEST-002",
            customer=self.customer_a,
            subtotal=Decimal("200.00"),
            taxable_amount=Decimal("200.00"),
            tax_amount=Decimal("10.00"),
            total_amount=Decimal("210.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.salesman_a,
        )

    def test_01_record_cash_payment(self):
        """1. Record cash collection with confirmed status and formatted payment number."""
        payload = {
            "customer_id": str(self.customer_a.id),
            "amount": "150.00",
            "payment_method": "CASH",
            "notes": "Cash on delivery receipt",
        }
        resp = self.client.post(
            "/api/v1/payments/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        data = resp.json()
        self.assertTrue(data["payment_number"].startswith("PAY-"))
        self.assertEqual(Decimal(str(data["amount"])), Decimal("150.00"))
        self.assertEqual(data["payment_method"], "CASH")
        self.assertEqual(data["status"], "CONFIRMED")
        self.assertEqual(Decimal(str(data["unallocated_amount"])), Decimal("150.00"))

    def test_02_record_card_payment_with_terminal_reference(self):
        """2. Record card POS payment with authorization reference."""
        payload = {
            "customer_id": str(self.customer_a.id),
            "amount": "300.00",
            "payment_method": "CARD",
            "reference_number": "AUTH-POS-98765",
            "notes": "Network POS machine swipe",
        }
        resp = self.client.post(
            "/api/v1/payments/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        data = resp.json()
        self.assertEqual(data["payment_method"], "CARD")
        self.assertEqual(data["reference_number"], "AUTH-POS-98765")

    def test_03_record_bank_transfer(self):
        """3. Record direct bank transfer payment."""
        payload = {
            "customer_id": str(self.customer_a.id),
            "amount": "5000.00",
            "payment_method": "BANK_TRANSFER",
            "reference_number": "ENBD-TXN-20261109-1234",
            "notes": "Emirates NBD direct credit",
        }
        resp = self.client.post(
            "/api/v1/payments/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.accountant_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.json()["payment_method"], "BANK_TRANSFER")

    def test_04_partial_payment_against_invoice(self):
        """4. Partial payment allocates against invoice and sets status to PARTIALLY_PAID."""
        payload = {
            "customer_id": str(self.customer_a.id),
            "amount": "100.00",
            "payment_method": "CASH",
            "allocations": [
                {
                    "invoice_id": str(self.invoice_1.id),
                    "amount": "100.00",
                }
            ],
        }
        resp = self.client.post(
            "/api/v1/payments/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        self.invoice_1.refresh_from_db()
        self.assertEqual(self.invoice_1.status, InvoiceStatus.PARTIALLY_PAID)
        self.assertEqual(self.invoice_1.total_paid, Decimal("100.00"))
        self.assertEqual(self.invoice_1.outstanding_balance, Decimal("278.00"))

    def test_05_multiple_payments_against_one_invoice(self):
        """5. Second payment completes remaining balance and sets status to PAID."""
        # Payment 1: 100 AED
        self.client.post(
            "/api/v1/payments/",
            data=json.dumps({
                "customer_id": str(self.customer_a.id),
                "amount": "100.00",
                "payment_method": "CASH",
                "allocations": [{"invoice_id": str(self.invoice_1.id), "amount": "100.00"}],
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )

        # Payment 2: Remaining 278 AED
        self.client.post(
            "/api/v1/payments/",
            data=json.dumps({
                "customer_id": str(self.customer_a.id),
                "amount": "278.00",
                "payment_method": "CARD",
                "allocations": [{"invoice_id": str(self.invoice_1.id), "amount": "278.00"}],
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )

        self.invoice_1.refresh_from_db()
        self.assertEqual(self.invoice_1.status, InvoiceStatus.PAID)
        self.assertEqual(self.invoice_1.total_paid, Decimal("378.00"))
        self.assertEqual(self.invoice_1.outstanding_balance, Decimal("0.00"))

    def test_06_one_payment_allocated_across_multiple_invoices(self):
        """6. One payment split across multiple invoices atomically."""
        # Invoice 1 outstanding: 378.00, Invoice 2 outstanding: 210.00
        # Total: 588.00 AED
        payload = {
            "customer_id": str(self.customer_a.id),
            "amount": "588.00",
            "payment_method": "BANK_TRANSFER",
            "allocations": [
                {"invoice_id": str(self.invoice_1.id), "amount": "378.00"},
                {"invoice_id": str(self.invoice_2.id), "amount": "210.00"},
            ],
        }
        resp = self.client.post(
            "/api/v1/payments/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.accountant_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        self.invoice_1.refresh_from_db()
        self.invoice_2.refresh_from_db()
        self.assertEqual(self.invoice_1.status, InvoiceStatus.PAID)
        self.assertEqual(self.invoice_2.status, InvoiceStatus.PAID)

    def test_07_outstanding_balance_calculation(self):
        """7. Outstanding balance endpoint matches ledger calculations."""
        # Customer A has two invoices: 378.00 + 210.00 = 588.00 AED
        bal_resp = self.client.get(
            f"/api/v1/customers/{self.customer_a.id}/balance/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(bal_resp.status_code, status.HTTP_200_OK)
        data = bal_resp.json()
        self.assertEqual(Decimal(str(data["total_invoiced"])), Decimal("588.00"))
        self.assertEqual(Decimal(str(data["outstanding_receivables"])), Decimal("588.00"))

        # Pay 200 AED towards invoice 1
        self.client.post(
            "/api/v1/payments/",
            data=json.dumps({
                "customer_id": str(self.customer_a.id),
                "amount": "200.00",
                "payment_method": "CASH",
                "allocations": [{"invoice_id": str(self.invoice_1.id), "amount": "200.00"}],
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )

        bal_resp2 = self.client.get(
            f"/api/v1/customers/{self.customer_a.id}/balance/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        data2 = bal_resp2.json()
        self.assertEqual(Decimal(str(data2["total_payments"])), Decimal("200.00"))
        self.assertEqual(Decimal(str(data2["outstanding_receivables"])), Decimal("388.00"))

    def test_08_reject_overpayment_allocation(self):
        """8. Cannot allocate more than invoice's outstanding balance."""
        # Invoice 1 outstanding: 378.00; attempt to allocate 500.00
        payload = {
            "customer_id": str(self.customer_a.id),
            "amount": "500.00",
            "payment_method": "CASH",
            "allocations": [{"invoice_id": str(self.invoice_1.id), "amount": "500.00"}],
        }
        resp = self.client.post(
            "/api/v1/payments/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("exceeds outstanding balance", str(resp.json()))

    def test_09_reject_duplicate_payment_submission_via_idempotency(self):
        """9. Idempotency key prevents duplicate payment creation."""
        idempotency_token = "PAY-IDEMP-TEST-9999"
        payload = {
            "customer_id": str(self.customer_a.id),
            "amount": "100.00",
            "payment_method": "CASH",
            "idempotency_key": idempotency_token,
        }

        # First request creates payment
        resp1 = self.client.post(
            "/api/v1/payments/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp1.status_code, status.HTTP_201_CREATED)
        first_id = resp1.json()["id"]

        # Duplicate request returns the same payment without double billing
        resp2 = self.client.post(
            "/api/v1/payments/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp2.json()["id"], first_id)
        self.assertEqual(Payment.objects.filter(idempotency_key=idempotency_token).count(), 1)

    def test_10_customer_statement_accuracy(self):
        """10. Customer statement chronological running ledger balance."""
        # Make a payment of 100 AED
        self.client.post(
            "/api/v1/payments/",
            data=json.dumps({
                "customer_id": str(self.customer_a.id),
                "amount": "100.00",
                "payment_method": "CASH",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )

        resp = self.client.get(
            f"/api/v1/customers/{self.customer_a.id}/statement/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()
        self.assertEqual(Decimal(str(data["total_debit"])), Decimal("588.00"))
        self.assertEqual(Decimal(str(data["total_credit"])), Decimal("100.00"))
        self.assertEqual(Decimal(str(data["closing_balance"])), Decimal("488.00"))
        self.assertGreaterEqual(len(data["transactions"]), 3)

    def test_11_salesman_collection_restrictions(self):
        """11. Salesman A cannot collect from or inspect Customer B assigned to Salesman B."""
        # Salesman A attempts to record payment for Customer B (assigned to Salesman B)
        payload = {
            "customer_id": str(self.customer_b.id),
            "amount": "50.00",
            "payment_method": "CASH",
        }
        resp = self.client.post(
            "/api/v1/payments/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("only collect payments from their assigned customers", str(resp.json()))

    def test_12_cash_handover_reconciliation(self):
        """12. Cash handover computes expected cash and flags discrepancy."""
        # Salesman A collects two cash payments: 150 AED and 200 AED = 350 AED expected
        self.client.post(
            "/api/v1/payments/",
            data=json.dumps({"customer_id": str(self.customer_a.id), "amount": "150.00", "payment_method": "CASH"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.client.post(
            "/api/v1/payments/",
            data=json.dumps({"customer_id": str(self.customer_a.id), "amount": "200.00", "payment_method": "CASH"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )

        # Salesman A hands over only 320 AED (30 AED shortage)
        ho_payload = {
            "actual_cash": "320.00",
            "notes": "Shortage due to change withheld for morning route",
        }
        ho_resp = self.client.post(
            "/api/v1/cash-handovers/",
            data=json.dumps(ho_payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(ho_resp.status_code, status.HTTP_201_CREATED)
        ho_data = ho_resp.json()

        self.assertEqual(Decimal(str(ho_data["expected_cash"])), Decimal("350.00"))
        self.assertEqual(Decimal(str(ho_data["actual_cash"])), Decimal("320.00"))
        self.assertEqual(Decimal(str(ho_data["difference"])), Decimal("-30.00"))
        self.assertEqual(ho_data["status"], "DISCREPANCY")

    def test_13_prevent_duplicate_cash_handover(self):
        """13. Payments linked to a handover cannot be handed over twice."""
        # Record 100 AED cash
        self.client.post(
            "/api/v1/payments/",
            data=json.dumps({"customer_id": str(self.customer_a.id), "amount": "100.00", "payment_method": "CASH"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )

        # Handover 1 bundles this payment
        self.client.post(
            "/api/v1/cash-handovers/",
            data=json.dumps({"actual_cash": "100.00"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )

        # Subsequent handover has 0 un-handed over cash
        ho2_resp = self.client.post(
            "/api/v1/cash-handovers/",
            data=json.dumps({"actual_cash": "0.00"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(ho2_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(str(ho2_resp.json()["expected_cash"])), Decimal("0.00"))

    def test_14_expense_approval_permissions(self):
        """14. Expense recorded as PENDING; Salesman cannot approve; Manager can approve."""
        # Salesman records fuel expense
        exp_resp = self.client.post(
            "/api/v1/expenses/",
            data=json.dumps({
                "category": "FUEL",
                "description": "Van diesel refill at ADNOC Al Aweer",
                "amount": "120.00",
                "payment_method": "CASH",
                "receipt_reference": "ADNOC-REC-4432",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(exp_resp.status_code, status.HTTP_201_CREATED)
        exp_id = exp_resp.json()["id"]
        self.assertEqual(exp_resp.json()["status"], "PENDING")

        # Salesman tries to approve -> 403 Forbidden
        sm_app = self.client.post(
            f"/api/v1/expenses/{exp_id}/approve/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(sm_app.status_code, status.HTTP_403_FORBIDDEN)

        # Manager approves -> 200 OK
        mgr_app = self.client.post(
            f"/api/v1/expenses/{exp_id}/approve/",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(mgr_app.status_code, status.HTTP_200_OK)
        self.assertEqual(mgr_app.json()["status"], "APPROVED")

    def test_15_dashboard_totals_against_underlying_records(self):
        """15. Dashboard distinguishes sales revenue, collections, receivables and expenses."""
        dash_resp = self.client.get(
            "/api/v1/dashboard/owner/?period=today",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(dash_resp.status_code, status.HTTP_200_OK)
        data = dash_resp.json()

        self.assertIn("sales", data)
        self.assertIn("collections", data)
        self.assertIn("receivables", data)
        self.assertIn("expenses", data)
        self.assertIn("inventory", data)

        # Confirm collections breakdown exists
        self.assertIn("cash", data["collections"])
        self.assertIn("card", data["collections"])
        self.assertIn("bank_transfer", data["collections"])

    def test_16_confirm_cancelled_invoices_excluded_from_receivables(self):
        """16. Cancelled invoices are strictly excluded from receivables and statements."""
        Invoice.objects.create(
            invoice_number="INV-CANCELLED-999",
            customer=self.customer_a,
            subtotal=Decimal("1000.00"),
            total_amount=Decimal("1050.00"),
            status=InvoiceStatus.CANCELLED,
            created_by=self.salesman_a,
        )

        bal_resp = self.client.get(
            f"/api/v1/customers/{self.customer_a.id}/balance/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        data = bal_resp.json()
        # Should not include the 1050.00 from the cancelled invoice
        self.assertEqual(Decimal(str(data["total_invoiced"])), Decimal("588.00"))

    def test_17_confirm_draft_invoices_excluded_from_receivables(self):
        """17. Draft invoices are strictly excluded from receivables and statements."""
        Invoice.objects.create(
            invoice_number="INV-DRAFT-888",
            customer=self.customer_a,
            subtotal=Decimal("2000.00"),
            total_amount=Decimal("2100.00"),
            status=InvoiceStatus.DRAFT,
            created_by=self.salesman_a,
        )

        bal_resp = self.client.get(
            f"/api/v1/customers/{self.customer_a.id}/balance/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        data = bal_resp.json()
        self.assertEqual(Decimal(str(data["total_invoiced"])), Decimal("588.00"))

    def test_18_statement_csv_and_pdf_export(self):
        """18. Statement exports in CSV and PDF formats."""
        # CSV Export
        csv_resp = self.client.get(
            f"/api/v1/customers/{self.customer_a.id}/statement/?format=csv",
            HTTP_AUTHORIZATION=f"Bearer {self.accountant_token}",
        )
        self.assertEqual(csv_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(csv_resp["Content-Type"], "text/csv")
        self.assertIn("Statement of Account", csv_resp.content.decode("utf-8"))

        # PDF Export
        pdf_resp = self.client.get(
            f"/api/v1/customers/{self.customer_a.id}/statement/?format=pdf",
            HTTP_AUTHORIZATION=f"Bearer {self.accountant_token}",
        )
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))


# ===========================================================================
# Day 7 Tests: Daily Closing, Complete Business Workflow & End-of-Day Audit
# ===========================================================================
class Day7DailyClosingAndWorkflowTests(TestCase):
    """
    Day 7 end-to-end integration and daily closing test suite.
    Includes the complete 20-step business workflow scenario.
    """

    def setUp(self):
        self.client = Client()
        # 1. Staff users
        self.owner = User.objects.create_user(
            email="owner_d7@jadeed.ae",
            password="OwnerPassword123!",
            role=UserRole.OWNER,
            first_name="Ahmed",
            last_name="Al Mansoori",
        )
        self.manager = User.objects.create_user(
            email="manager_d7@jadeed.ae",
            password="ManagerPassword123!",
            role=UserRole.MANAGER,
            first_name="Sultan",
            last_name="Al Shamsi",
        )
        self.accountant = User.objects.create_user(
            email="accountant_d7@jadeed.ae",
            password="AccountantPassword123!",
            role=UserRole.ACCOUNTANT,
            first_name="Zayd",
            last_name="Farooq",
        )
        self.salesman_a = User.objects.create_user(
            email="sales_a_d7@jadeed.ae",
            password="SalesPassword123!",
            role=UserRole.SALESMAN,
            first_name="Rashid",
            last_name="Khatri",
        )
        self.salesman_b = User.objects.create_user(
            email="sales_b_d7@jadeed.ae",
            password="SalesPassword123!",
            role=UserRole.SALESMAN,
            first_name="Tariq",
            last_name="Mahmood",
        )
        self.warehouse_user = User.objects.create_user(
            email="wh_d7@jadeed.ae",
            password="WarehousePassword123!",
            role=UserRole.WAREHOUSE,
            first_name="Saeed",
            last_name="Qasimi",
        )

        self.owner_token = str(AccessToken.for_user(self.owner))
        self.manager_token = str(AccessToken.for_user(self.manager))
        self.accountant_token = str(AccessToken.for_user(self.accountant))
        self.salesman_a_token = str(AccessToken.for_user(self.salesman_a))
        self.salesman_b_token = str(AccessToken.for_user(self.salesman_b))
        self.warehouse_token = str(AccessToken.for_user(self.warehouse_user))

        self.warehouse = Warehouse.objects.create(name="Central Coldstore Al Aweer", location="Al Aweer Zone C")
        self.warehouse_loc = StockLocation.get_warehouse_location(self.warehouse)
        self.salesman_a_loc = StockLocation.get_salesman_location(self.salesman_a)
        self.salesman_b_loc = StockLocation.get_salesman_location(self.salesman_b)

    def test_01_full_business_workflow_scenario_20_steps(self):
        """
        Complete 20-step end-to-end business workflow scenario from Section G:
        1. Create customer.
        2. Create egg products and packaging units.
        3. Receive 500 trays into the warehouse.
        4. Issue 100 trays to Salesman A.
        5. Issue 150 trays to Salesman B.
        6. Salesman A creates order for 20 trays.
        7. Approve and deliver the order.
        8. Verify stock decreases exactly once.
        9. Generate the invoice.
        10. Record a partial customer payment.
        11. Allocate payment to invoice.
        12. Verify outstanding customer balance.
        13. Record direct sale from Salesman A's stock.
        14. Record damaged stock report.
        15. Record stock return to warehouse.
        16. Record approved cash expense.
        17. Submit Salesman A's daily closing report.
        18. Reconcile cash and stock.
        19. Manager reviews the report.
        20. Owner views final dashboard.
        """
        # Step 1: Create a customer
        cust_payload = {
            "name": "Al Maya Supermarket LLC",
            "phone": "+971501234567",
            "area": "Deira, Dubai",
            "customer_type": "SUPERMARKET",
            "credit_limit": "20000.00",
            "assigned_salesman": str(self.salesman_a.id),
        }
        cust_resp = self.client.post(
            "/api/v1/customers/",
            data=json.dumps(cust_payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(cust_resp.status_code, status.HTTP_201_CREATED)
        customer_id = cust_resp.json()["id"]

        # Step 2: Create egg products and packaging units (30 eggs/tray)
        pkg_unit = PackagingUnit.objects.create(name=PackagingUnitType.TRAY, eggs_per_unit=30)
        product = Product.objects.create(
            product_code="EGG-WHT-MED-D7",
            name="White Fresh Table Eggs Medium",
            egg_type=EggType.WHITE,
            size=EggSize.MEDIUM,
        )
        ProductPrice.objects.create(
            product=product,
            packaging_unit=pkg_unit,
            selling_price=Decimal("18.00"),
            purchase_price=Decimal("12.00"),
        )

        # Step 3: Receive 500 trays into warehouse (500 * 30 = 15,000 eggs)
        receive_payload = {
            "product_id": str(product.id),
            "warehouse_id": str(self.warehouse.id),
            "packaging_unit_id": str(pkg_unit.id),
            "quantity": 500,
            "unit_cost": "12.00",
            "batch_number": "BATCH-500-D7",
        }
        rec_resp = self.client.post(
            "/api/v1/inventory/receive/",
            data=json.dumps(receive_payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(rec_resp.status_code, status.HTTP_201_CREATED)

        # Step 4: Issue 100 trays to Salesman A (100 * 30 = 3,000 eggs)
        issue_a = self.client.post(
            "/api/v1/inventory/issue/",
            data=json.dumps({
                "product_id": str(product.id),
                "warehouse_id": str(self.warehouse.id),
                "salesman_id": str(self.salesman_a.id),
                "packaging_unit_id": str(pkg_unit.id),
                "quantity": 100,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(issue_a.status_code, status.HTTP_201_CREATED)

        # Step 5: Issue 150 trays to Salesman B (150 * 30 = 4,500 eggs)
        issue_b = self.client.post(
            "/api/v1/inventory/issue/",
            data=json.dumps({
                "product_id": str(product.id),
                "warehouse_id": str(self.warehouse.id),
                "salesman_id": str(self.salesman_b.id),
                "packaging_unit_id": str(pkg_unit.id),
                "quantity": 150,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        self.assertEqual(issue_b.status_code, status.HTTP_201_CREATED)

        # Step 6: Salesman A creates an order for 20 trays
        order_resp = self.client.post(
            "/api/v1/orders/",
            data=json.dumps({
                "customer_id": customer_id,
                "sales_type": "ORDER_BASED",
                "items": [{
                    "product_id": str(product.id),
                    "packaging_unit_id": str(pkg_unit.id),
                    "quantity": 20,
                    "unit_price": "18.00",
                }],
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(order_resp.status_code, status.HTTP_201_CREATED)
        order_id = order_resp.json()["id"]

        # Step 7: Approve, prepare, and deliver the order
        self.client.post(
            f"/api/v1/orders/{order_id}/approve/",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.client.post(
            f"/api/v1/orders/{order_id}/prepare/",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )
        del_item = SalesOrderItem.objects.filter(order_id=order_id).first()
        del_resp = self.client.post(
            f"/api/v1/orders/{order_id}/deliver/",
            data=json.dumps({
                "items": [{"order_item_id": str(del_item.id), "quantity_delivered": 20}],
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(del_resp.status_code, status.HTTP_201_CREATED)

        # Step 8: Verify stock decreases exactly once (100 - 20 = 80 trays = 2,400 eggs in Salesman A van)
        sm_bal = self.client.get(
            f"/api/v1/inventory/balances/salesman/?salesman_id={self.salesman_a.id}",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(sm_bal.json()[0]["balance_eggs"], 2400)

        # Step 9: Generate/Verify invoice (20 trays * 18 AED = 360 AED + 5% VAT 18 AED = 378.00 AED)
        invoice = Invoice.objects.filter(sales_order_id=order_id).first()
        self.assertIsNotNone(invoice)
        self.assertEqual(invoice.total_amount, Decimal("378.00"))
        self.assertEqual(invoice.status, InvoiceStatus.ISSUED)

        # Step 10 & 11: Record partial customer payment of 100 AED and allocate
        pay_resp = self.client.post(
            "/api/v1/payments/",
            data=json.dumps({
                "customer_id": customer_id,
                "amount": "100.00",
                "payment_method": "CASH",
                "allocations": [{"invoice_id": str(invoice.id), "amount": "100.00"}],
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(pay_resp.status_code, status.HTTP_201_CREATED)

        # Step 12: Verify outstanding customer balance (378 - 100 = 278 AED)
        bal_resp = self.client.get(
            f"/api/v1/customers/{customer_id}/balance/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(Decimal(str(bal_resp.json()["outstanding_receivables"])), Decimal("278.00"))

        # Step 13: Record direct van sale from Salesman A's stock (5 trays = 150 eggs)
        direct_resp = self.client.post(
            "/api/v1/sales/direct/",
            data=json.dumps({
                "customer_id": customer_id,
                "items": [{
                    "product_id": str(product.id),
                    "packaging_unit_id": str(pkg_unit.id),
                    "quantity": 5,
                    "unit_price": "18.00",
                }],
                "payment_method": "CASH",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(direct_resp.status_code, status.HTTP_201_CREATED)

        # Step 14: Record damaged stock report (1 tray = 30 eggs)
        dmg_resp = self.client.post(
            "/api/v1/damage-records/",
            data=json.dumps({
                "product_id": str(product.id),
                "location_id": str(self.salesman_a_loc.id),
                "packaging_unit_id": str(pkg_unit.id),
                "quantity": 1,
                "reason": "Accidental transit breakage",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(dmg_resp.status_code, status.HTTP_201_CREATED)

        # Step 15: Record stock return to warehouse (4 trays = 120 eggs)
        ret_resp = self.client.post(
            "/api/v1/return-requests/",
            data=json.dumps({
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(product.id),
                "packaging_unit_id": str(pkg_unit.id),
                "quantity": 4,
                "reason": "End-of-route surplus return",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(ret_resp.status_code, status.HTTP_201_CREATED)
        ret_id = ret_resp.json()["id"]
        # Warehouse confirms return
        self.client.post(
            f"/api/v1/return-requests/{ret_id}/confirm/",
            HTTP_AUTHORIZATION=f"Bearer {self.warehouse_token}",
        )

        # Step 16: Record approved cash expense (50.00 AED diesel)
        exp_resp = self.client.post(
            "/api/v1/expenses/",
            data=json.dumps({
                "category": "FUEL",
                "description": "Route delivery diesel",
                "amount": "50.00",
                "payment_method": "CASH",
                "receipt_reference": "ADNOC-D7-111",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(exp_resp.status_code, status.HTTP_201_CREATED)
        exp_id = exp_resp.json()["id"]
        self.client.post(
            f"/api/v1/expenses/{exp_id}/approve/",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )

        # Step 17: Submit Salesman A's daily closing report
        closing_resp = self.client.post(
            "/api/v1/daily-closings/",
            data=json.dumps({
                "closing_notes": "Completed route 7 successfully.",
                "auto_submit": True,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(closing_resp.status_code, status.HTTP_201_CREATED)
        closing_data = closing_resp.json()
        closing_id = closing_data["id"]
        self.assertEqual(closing_data["status"], "SUBMITTED")

        # Step 18: Reconcile cash and stock
        # Stock: 100 issued - 20 order - 5 direct - 1 damaged - 4 returned = 70 trays = 2,100 eggs
        self.assertEqual(closing_data["stock_sold"], 750)  # (20 + 5) * 30 = 750 eggs
        self.assertEqual(closing_data["stock_returned"], 120)  # 4 * 30 = 120 eggs
        self.assertEqual(closing_data["stock_damaged"], 30)  # 1 * 30 = 30 eggs

        # Cash: 100 AED collected (order payment) - 50 AED approved fuel expense
        # Expected cash = 100 - 50 = 50.00 AED
        self.assertEqual(Decimal(str(closing_data["cash_collected"])), Decimal("100.00"))
        self.assertEqual(Decimal(str(closing_data["approved_cash_expenses"])), Decimal("50.00"))
        self.assertEqual(Decimal(str(closing_data["expected_cash"])), Decimal("50.00"))
        self.assertEqual(Decimal(str(closing_data["total_sales"])), Decimal("472.50"))
        self.assertEqual(Decimal(str(closing_data["credit_sales"])), Decimal("372.50"))

        # Step 19: Manager reviews and approves report
        review_resp = self.client.post(
            f"/api/v1/daily-closings/{closing_id}/review/",
            data=json.dumps({
                "action": "APPROVE",
                "review_notes": "All route sales, expenses, and tray balances reconciled accurately.",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(review_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(review_resp.json()["status"], "APPROVED")

        # Step 20: Owner views final dashboard
        dash_resp = self.client.get(
            "/api/v1/dashboard/owner/?period=today",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(dash_resp.status_code, status.HTTP_200_OK)
        dash_data = dash_resp.json()
        self.assertIn("closings_status", dash_data)
        self.assertIn("top_products", dash_data)
        self.assertIn("sales_by_salesman", dash_data)

    def test_02_prevent_duplicate_closing_report_unless_reopened(self):
        """2. Prevent duplicate closing reports for same salesman and date."""
        # Create and submit first closing
        c1 = self.client.post(
            "/api/v1/daily-closings/",
            data=json.dumps({"auto_submit": True}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(c1.status_code, status.HTTP_201_CREATED)

        # Attempting second closing for same date while SUBMITTED fails
        c2 = self.client.post(
            "/api/v1/daily-closings/",
            data=json.dumps({}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(c2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already SUBMITTED", str(c2.json()))

    def test_03_reopen_closing_report_allows_corrections(self):
        """3. Manager can reopen closing report with reason, returning status to DRAFT."""
        c1 = self.client.post(
            "/api/v1/daily-closings/",
            data=json.dumps({"auto_submit": True}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        closing_id = c1.json()["id"]

        # Salesman cannot reopen -> 403 Forbidden
        sm_reopen = self.client.post(
            f"/api/v1/daily-closings/{closing_id}/reopen/",
            data=json.dumps({"reason": "I made an error"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(sm_reopen.status_code, status.HTTP_403_FORBIDDEN)

        # Manager reopens -> 200 OK
        mgr_reopen = self.client.post(
            f"/api/v1/daily-closings/{closing_id}/reopen/",
            data=json.dumps({"reason": "Reopened to verify returned tray counts"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(mgr_reopen.status_code, status.HTTP_200_OK)
        self.assertEqual(mgr_reopen.json()["status"], "DRAFT")
        self.assertIn("Reopened to verify returned tray counts", mgr_reopen.json()["review_notes"])

    def test_04_salesman_isolation_on_closing_reports(self):
        """4. Salesman B cannot view or submit closing reports for Salesman A."""
        c1 = self.client.post(
            "/api/v1/daily-closings/",
            data=json.dumps({"auto_submit": False}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        closing_id = c1.json()["id"]

        # Salesman B tries to access closing of Salesman A -> 404 or 403
        resp = self.client.get(
            f"/api/v1/daily-closings/{closing_id}/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_b_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

        # Salesman B tries to submit closing of Salesman A -> 404 or 403
        sub_resp = self.client.post(
            f"/api/v1/daily-closings/{closing_id}/submit/",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_b_token}",
        )
        self.assertIn(sub_resp.status_code, [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND])

    def test_05_manager_review_rejection_and_under_review(self):
        """5. Manager can set closing report to UNDER_REVIEW or REJECT with review notes."""
        c1 = self.client.post(
            "/api/v1/daily-closings/",
            data=json.dumps({"auto_submit": True}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        closing_id = c1.json()["id"]

        # 1. Set UNDER_REVIEW
        ur_resp = self.client.post(
            f"/api/v1/daily-closings/{closing_id}/review/",
            data=json.dumps({"action": "UNDER_REVIEW", "review_notes": "Auditing fuel receipts"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(ur_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(ur_resp.json()["status"], "UNDER_REVIEW")

        # 2. Reject
        rej_resp = self.client.post(
            f"/api/v1/daily-closings/{closing_id}/review/",
            data=json.dumps({"action": "REJECT", "review_notes": "Physical cash count does not match handover slip"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
        )
        self.assertEqual(rej_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(rej_resp.json()["status"], "REJECTED")

    def test_06_extended_owner_dashboard_metrics(self):
        """6. Extended owner dashboard returns closings status, top products and sales by salesman."""
        dash_resp = self.client.get(
            "/api/v1/dashboard/owner/?period=today",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(dash_resp.status_code, status.HTTP_200_OK)
        data = dash_resp.json()
        self.assertIn("closings_status", data)
        self.assertIn("top_products", data)
        self.assertIn("sales_by_salesman", data)
        self.assertIn("cash_discrepancies", data)
        self.assertIn("stock_discrepancies", data)






# ===========================================================================
# Final Financial and Inventory Integrity Audit Test Suite
# ===========================================================================
class FinalFinancialAndInventoryIntegrityAuditTests(TestCase):
    """
    Dedicated financial, stock ledger, and reconciliation audit test suite.
    Verifies multi-handover math, stock ledger conservation, VAT rounding,
    allocation limits, and duplicate payment idempotency.
    """

    def setUp(self):
        # 1. Users
        self.owner = User.objects.create_user(
            email="audit_owner@jadeed.ae",
            password="SecureAuditPassword123!",
            first_name="Audit",
            last_name="Owner",
            role=UserRole.OWNER,
        )
        self.manager = User.objects.create_user(
            email="audit_mgr@jadeed.ae",
            password="SecureAuditPassword123!",
            first_name="Audit",
            last_name="Manager",
            role=UserRole.MANAGER,
        )
        self.salesman = User.objects.create_user(
            email="audit_salesman@jadeed.ae",
            password="SecureAuditPassword123!",
            first_name="Audit",
            last_name="Salesman",
            role=UserRole.SALESMAN,
        )
        self.warehouse_user = User.objects.create_user(
            email="audit_wh@jadeed.ae",
            password="SecureAuditPassword123!",
            first_name="Audit",
            last_name="Warehouse",
            role=UserRole.WAREHOUSE,
        )

        # 2. Locations & Packaging
        self.warehouse = Warehouse.objects.create(name="Central Depo Al Aweer", location="Zone C", is_active=True)
        self.wh_location = StockLocation.get_warehouse_location(self.warehouse)
        self.salesman_location = StockLocation.get_salesman_location(self.salesman)
        self.external_location = StockLocation.get_external_location()

        self.unit_tray = PackagingUnit.objects.create(
            name=PackagingUnitType.TRAY,
            eggs_per_unit=30,
            is_active=True,
        )
        self.unit_carton = PackagingUnit.objects.create(
            name=PackagingUnitType.CARTON,
            eggs_per_unit=360,
            is_active=True,
        )

        # 3. Product & Price
        self.product = Product.objects.create(
            product_code="PRD-AUDIT-01",
            name="Audit Fresh White Medium",
            egg_type=EggType.WHITE,
            size=EggSize.MEDIUM,
            is_active=True,
        )
        self.price = ProductPrice.objects.create(
            product=self.product,
            packaging_unit=self.unit_tray,
            selling_price=Decimal("18.00"),
            effective_from=timezone.localdate(),
            is_active=True,
        )

        # 4. Customer
        self.customer = Customer.objects.create(
            customer_code="CUST-AUDIT-01",
            name="Audit Supermarket LLC",
            phone="+971501112233",
            address="Deira, Dubai",
            area="Deira",
            credit_limit=Decimal("50000.00"),
            assigned_salesman=self.salesman,
            is_active=True,
        )

        # Tokens
        self.owner_token = str(RefreshToken.for_user(self.owner).access_token)
        self.manager_token = str(RefreshToken.for_user(self.manager).access_token)
        self.salesman_token = str(RefreshToken.for_user(self.salesman).access_token)

    def test_priority_1_cash_reconciliation_multi_handovers_expenses_and_methods(self):
        """
        Priority 1 Audit:
        Expected cash = Confirmed cash collections - Approved cash expenses - Previous cash handovers.
        Cash discrepancy = Actual current handover - Expected cash.
        Ensure current handover is not deducted twice.
        Test multiple handovers, multiple expenses, and multiple payment methods.
        """
        today = timezone.localdate()

        # A. Payments with multiple methods
        p_cash1 = record_payment(self.customer, Decimal("500.00"), PaymentMethod.CASH, self.salesman, payment_date=today)
        p_cash2 = record_payment(self.customer, Decimal("300.00"), PaymentMethod.CASH, self.salesman, payment_date=today)
        p_card = record_payment(self.customer, Decimal("400.00"), PaymentMethod.CARD, self.salesman, payment_date=today)
        p_bank = record_payment(self.customer, Decimal("1000.00"), PaymentMethod.BANK_TRANSFER, self.salesman, payment_date=today)

        # B. Expenses: approved vs pending vs non-cash
        e_fuel = record_expense(ExpenseCategory.FUEL, "Fuel route", Decimal("50.00"), PaymentMethod.CASH, self.salesman, expense_date=today)
        approve_expense(e_fuel, self.manager)

        e_toll = record_expense(ExpenseCategory.TRANSPORT, "Salik Toll", Decimal("25.00"), PaymentMethod.CASH, self.salesman, expense_date=today)
        approve_expense(e_toll, self.manager)

        # Pending cash expense (must NOT be deducted)
        e_pending = record_expense(ExpenseCategory.MAINTENANCE, "Tire pressure", Decimal("100.00"), PaymentMethod.CASH, self.salesman, expense_date=today)

        # Approved non-cash expense (must NOT be deducted from physical cash)
        e_card = record_expense(ExpenseCategory.OTHER, "Supplies", Decimal("60.00"), PaymentMethod.CARD, self.salesman, expense_date=today)
        approve_expense(e_card, self.manager)

        # C. Multiple Mid-Day Cash Handovers
        ho1 = create_cash_handover(self.salesman, Decimal("200.00"), handover_date=today, notes="Mid-day drop 1")
        ho2 = create_cash_handover(self.salesman, Decimal("150.00"), handover_date=today, notes="Afternoon drop 2")

        # Mathematical verification:
        # Cash collections: 500 + 300 = 800.00
        # Approved cash expenses: 50 + 25 = 75.00
        # Previous cash handovers: 200 + 150 = 350.00
        # Expected cash before current handover: 800 - 75 - 350 = 375.00
        recon = get_daily_payment_reconciliation(self.salesman, today)
        self.assertEqual(recon["cash_collected"], Decimal("800.00"))
        self.assertEqual(recon["card_collected"], Decimal("400.00"))
        self.assertEqual(recon["bank_transfer_collected"], Decimal("1000.00"))
        self.assertEqual(recon["approved_cash_expenses"], Decimal("75.00"))
        self.assertEqual(recon["cash_previously_handed_over"], Decimal("350.00"))
        self.assertEqual(recon["expected_cash"], Decimal("375.00"))

        # D. Closing report creation with exact handover
        closing = create_or_update_daily_closing(
            salesman=self.salesman,
            closing_date=today,
            actual_cash_handed_over=Decimal("375.00"),
        )
        self.assertEqual(closing.expected_cash, Decimal("375.00"))
        self.assertEqual(closing.actual_cash_handed_over, Decimal("375.00"))
        self.assertEqual(closing.cash_difference, Decimal("0.00"))

        # E. Verify current handover is NOT deducted twice if closing is refreshed / previewed
        recon_after = get_daily_payment_reconciliation(self.salesman, today)
        self.assertEqual(recon_after["expected_cash"], Decimal("375.00"))
        self.assertEqual(recon_after["cash_previously_handed_over"], Decimal("350.00"))

        # F. Test Shortage and Surplus
        closing_short = create_or_update_daily_closing(
            salesman=self.salesman,
            closing_date=today,
            actual_cash_handed_over=Decimal("350.00"),
        )
        self.assertEqual(closing_short.cash_difference, Decimal("-25.00"))  # Shortage of 25

        closing_surplus = create_or_update_daily_closing(
            salesman=self.salesman,
            closing_date=today,
            actual_cash_handed_over=Decimal("400.00"),
        )
        self.assertEqual(closing_surplus.cash_difference, Decimal("25.00"))  # Surplus of 25

    def test_priority_2_stock_reconciliation_warehouse_and_salesman_conservation(self):
        """
        Priority 2 Audit:
        Opening + received - sold - returned - damaged = expected closing stock.
        Separate location tracking for warehouse and salesman.
        Verify transfers do not double count stock.
        """
        today = timezone.localdate()

        # Step 1: Warehouse receives 1,000 trays = 30,000 eggs from supplier
        receive_stock(
            product=self.product,
            warehouse=self.warehouse,
            batch_number="BATCH-AUDIT-001",
            quantity=1000,
            packaging_unit=self.unit_tray,
            received_date=today,
            created_by=self.warehouse_user,
        )
        self.assertEqual(get_location_balance(self.wh_location, self.product), 30000)
        self.assertEqual(get_location_balance(self.salesman_location, self.product), 0)

        # Step 2: Transfer 200 trays (6,000 eggs) to salesman van
        transfer_to_salesman(
            salesman_user=self.salesman,
            warehouse=self.warehouse,
            product=self.product,
            quantity=200,
            packaging_unit=self.unit_tray,
            created_by=self.warehouse_user,
        )
        # Warehouse debited, Salesman credited, Total stock conserved at exactly 30,000
        wh_bal = get_location_balance(self.wh_location, self.product)
        sm_bal = get_location_balance(self.salesman_location, self.product)
        self.assertEqual(wh_bal, 24000)
        self.assertEqual(sm_bal, 6000)
        self.assertEqual(wh_bal + sm_bal, 30000)

        # Step 3: Salesman delivers 50 trays (1,500 eggs) via Direct Sale
        create_direct_sale(
            customer=self.customer,
            salesman=self.salesman,
            items_data=[{
                "product_id": str(self.product.id),
                "packaging_unit_id": str(self.unit_tray.id),
                "quantity": 50,
                "unit_price": Decimal("18.00"),
            }],
        )
        sm_bal = get_location_balance(self.salesman_location, self.product)
        self.assertEqual(sm_bal, 4500)

        # Step 4: Salesman records 2 trays (60 eggs) damaged
        record_damage(
            location=self.salesman_location,
            product=self.product,
            quantity=2,
            packaging_unit=self.unit_tray,
            reason="Cracked during transport",
            reported_by=self.salesman,
        )
        sm_bal = get_location_balance(self.salesman_location, self.product)
        self.assertEqual(sm_bal, 4440)

        # Step 5: Salesman returns 10 trays (300 eggs) to warehouse; warehouse confirms
        ret_req = create_return_request(
            salesman_user=self.salesman,
            warehouse=self.warehouse,
            product=self.product,
            quantity=10,
            packaging_unit=self.unit_tray,
            reason="Excess stock",
        )
        confirm_return_request(ret_req, confirmed_by=self.warehouse_user)
        sm_bal = get_location_balance(self.salesman_location, self.product)
        wh_bal = get_location_balance(self.wh_location, self.product)
        self.assertEqual(sm_bal, 4140)
        self.assertEqual(wh_bal, 24300)

        # Total eggs in system = Warehouse (24,300) + Van (4,140) + Sold (1,500) + Damaged (60) = 30,000
        self.assertEqual(wh_bal + sm_bal + 1500 + 60, 30000)

        # Step 6: Verify Daily Stock Reconciliation calculation
        stock_recon = get_daily_stock_reconciliation(self.salesman, today)
        self.assertEqual(stock_recon["stock_issued"], 6000)
        self.assertEqual(stock_recon["stock_sold"], 1500)
        self.assertEqual(stock_recon["stock_returned"], 300)
        self.assertEqual(stock_recon["stock_damaged"], 60)

        item = stock_recon["items"][0]
        self.assertEqual(item["opening_stock"], 0)
        self.assertEqual(item["received_stock"], 6000)
        self.assertEqual(item["sold_stock"], 1500)
        self.assertEqual(item["returned_stock"], 300)
        self.assertEqual(item["damaged_stock"], 60)
        # Expected closing: 0 + 6000 - 1500 - 300 - 60 = 4140
        self.assertEqual(item["closing_stock"], 4140)
        self.assertEqual(item["closing_stock"], sm_bal)

    def test_priority_3_financial_integrity_invoices_vat_allocations_and_cancellations(self):
        """
        Priority 3 Audit:
        - Invoice line totals and commercial VAT half-up rounding.
        - Partial payment allocations with over-allocation prevention.
        - Customer outstanding balances excluding cancelled invoices.
        - Idempotency key preventing duplicate payment processing.
        """
        today = timezone.localdate()

        # A. VAT Rounding Verification
        # 17 trays @ 13.55 AED = 230.35 gross, discount 5.25 = 225.10 taxable
        # VAT @ 5% = 11.255 -> rounds half-up to 11.26 AED
        # Total = 225.10 + 11.26 = 236.36 AED
        gross, disc, taxable, tax, total = calculate_line_amounts(
            quantity=17,
            unit_price=Decimal("13.55"),
            discount=Decimal("5.25"),
            tax_rate=Decimal("5.00"),
        )
        self.assertEqual(gross, Decimal("230.35"))
        self.assertEqual(disc, Decimal("5.25"))
        self.assertEqual(taxable, Decimal("225.10"))
        self.assertEqual(tax, Decimal("11.26"))
        self.assertEqual(total, Decimal("236.36"))

        # B. Invoices & Partial Payment Allocations
        inv1 = Invoice.objects.create(
            invoice_number="INV-AUDIT-001",
            customer=self.customer,
            invoice_date=today,
            subtotal=Decimal("500.00"),
            taxable_amount=Decimal("500.00"),
            tax_amount=Decimal("25.00"),
            total_amount=Decimal("525.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.salesman,
        )
        inv2 = Invoice.objects.create(
            invoice_number="INV-AUDIT-002",
            customer=self.customer,
            invoice_date=today,
            subtotal=Decimal("300.00"),
            taxable_amount=Decimal("300.00"),
            tax_amount=Decimal("15.00"),
            total_amount=Decimal("315.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.salesman,
        )

        bal_initial = get_customer_account_balance(self.customer)
        self.assertEqual(bal_initial["total_invoiced"], Decimal("840.00"))
        self.assertEqual(bal_initial["outstanding_receivables"], Decimal("840.00"))

        # Partial payment with explicit allocation
        pay = record_payment(
            customer=self.customer,
            amount=Decimal("600.00"),
            payment_method=PaymentMethod.CASH,
            received_by=self.salesman,
            invoice_allocations=[
                {"invoice_id": str(inv1.id), "amount": "525.00"},
                {"invoice_id": str(inv2.id), "amount": "75.00"},
            ],
            idempotency_key="IDEMP-AUDIT-TEST-001",
        )
        inv1.refresh_from_db()
        inv2.refresh_from_db()
        self.assertEqual(inv1.status, InvoiceStatus.PAID)
        self.assertEqual(inv1.outstanding_balance, Decimal("0.00"))
        self.assertEqual(inv2.status, InvoiceStatus.PARTIALLY_PAID)
        self.assertEqual(inv2.outstanding_balance, Decimal("240.00"))

        bal_after_pay = get_customer_account_balance(self.customer)
        self.assertEqual(bal_after_pay["outstanding_receivables"], Decimal("240.00"))

        # Over-allocation prevention test
        with self.assertRaises((DjangoValidationError, DRFValidationError)):
            allocate_payment(
                payment=pay,
                allocations_data=[{"invoice_id": str(inv2.id), "amount": "300.00"}],
            )

        # C. Cancelled Invoice Treatment
        inv_cancelled = Invoice.objects.create(
            invoice_number="INV-AUDIT-CANCELLED",
            customer=self.customer,
            invoice_date=today,
            subtotal=Decimal("1000.00"),
            taxable_amount=Decimal("1000.00"),
            tax_amount=Decimal("50.00"),
            total_amount=Decimal("1050.00"),
            status=InvoiceStatus.CANCELLED,
            created_by=self.salesman,
        )
        self.assertEqual(inv_cancelled.outstanding_balance, Decimal("0.00"))

        # Customer balance must NOT include the cancelled invoice
        bal_with_cancelled = get_customer_account_balance(self.customer)
        self.assertEqual(bal_with_cancelled["outstanding_receivables"], Decimal("240.00"))
        self.assertEqual(bal_with_cancelled["total_invoiced"], Decimal("840.00"))

        # Attempt to allocate to cancelled invoice must fail
        pay_fresh = record_payment(
            customer=self.customer,
            amount=Decimal("100.00"),
            payment_method=PaymentMethod.CASH,
            received_by=self.salesman,
        )
        with self.assertRaises((DjangoValidationError, DRFValidationError)):
            allocate_payment(
                payment=pay_fresh,
                allocations_data=[{"invoice_id": str(inv_cancelled.id), "amount": "100.00"}],
            )

        # D. Idempotency Key Duplicate Prevention
        dup_pay = record_payment(
            customer=self.customer,
            amount=Decimal("600.00"),
            payment_method=PaymentMethod.CASH,
            received_by=self.salesman,
            idempotency_key="IDEMP-AUDIT-TEST-001",
        )
        self.assertEqual(dup_pay.id, pay.id)  # Returned existing payment without duplicate


# ===========================================================================
# Phase 1: Purchase Order & Approval Workflow Tests
# ===========================================================================
class PurchaseOrderWorkflowTests(TestCase):
    """
    Comprehensive tests for Purchase Order creation, validation, calculations,
    status transitions, audit tracking, role permissions, and direct API endpoints.
    """

    def setUp(self):
        self.client = Client()

        # Users
        self.owner = User.objects.create_user(
            email="owner_po@jadeed.ae",
            password="Password123!",
            role=UserRole.OWNER,
            first_name="Owner",
            last_name="PO",
        )
        self.manager = User.objects.create_user(
            email="manager_po@jadeed.ae",
            password="Password123!",
            role=UserRole.MANAGER,
            first_name="Manager",
            last_name="PO",
        )
        self.accountant = User.objects.create_user(
            email="accountant_po@jadeed.ae",
            password="Password123!",
            role=UserRole.ACCOUNTANT,
            first_name="Accountant",
            last_name="PO",
        )
        self.warehouse_user = User.objects.create_user(
            email="warehouse_po@jadeed.ae",
            password="Password123!",
            role=UserRole.WAREHOUSE,
            first_name="Warehouse",
            last_name="PO",
        )
        self.salesman = User.objects.create_user(
            email="salesman_po@jadeed.ae",
            password="Password123!",
            role=UserRole.SALESMAN,
            first_name="Salesman",
            last_name="PO",
        )

        # Supplier & Warehouse
        self.supplier = Supplier.objects.create(
            supplier_code="SUP-PO-01",
            name="Al Jazeera Poultry Farm",
            contact_person="Ahmed Supplier",
            phone="+971501112233",
            email="supplier@aljazeera.ae",
            is_active=True,
        )
        self.warehouse = Warehouse.objects.create(
            name="Central Cold Depot",
            location="Al Aweer, Dubai",
            is_active=True,
        )

        # Products & Packaging Units
        self.unit_crate, _ = PackagingUnit.objects.get_or_create(
            name=PackagingUnitType.CRATE,
            defaults={"eggs_per_unit": 360},
        )
        self.unit_tray, _ = PackagingUnit.objects.get_or_create(
            name=PackagingUnitType.TRAY,
            defaults={"eggs_per_unit": 30},
        )
        self.product_white = Product.objects.create(
            product_code="EGG-W-L-PO",
            name="Fresh White Eggs Large",
            size=EggSize.LARGE,
            egg_type=EggType.WHITE,
            is_active=True,
        )
        self.product_brown = Product.objects.create(
            product_code="EGG-B-M-PO",
            name="Fresh Brown Eggs Medium",
            size=EggSize.MEDIUM,
            egg_type=EggType.BROWN,
            is_active=True,
        )

    def _auth_headers(self, user):
        token = str(AccessToken.for_user(user))
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_create_purchase_order_with_multiple_items_and_calculations(self):
        """Verify PO creation, multi-item line totals, conversions, VAT and grand totals."""
        payload = {
            "supplier_id": str(self.supplier.id),
            "warehouse_id": str(self.warehouse.id),
            "purchase_date": str(timezone.localdate()),
            "discount": "20.00",
            "vat_rate": "15.00",
            "notes": "Urgent procurement for weekend stock",
            "items": [
                {
                    "product_id": str(self.product_white.id),
                    "packaging_unit_id": str(self.unit_crate.id),
                    "quantity": 10,
                    "unit_price": "120.00",
                    "discount": "50.00",
                    "vat_rate": "15.00",
                },
                {
                    "product_id": str(self.product_brown.id),
                    "packaging_unit_id": str(self.unit_tray.id),
                    "quantity": 20,
                    "unit_price": "15.00",
                    "discount": "0.00",
                    "vat_rate": "15.00",
                },
            ],
        }

        resp = self.client.post(
            "/api/v1/purchases/",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        data = resp.data

        self.assertTrue(data["po_number"].startswith("PO-"))
        self.assertEqual(data["status"], "DRAFT")
        self.assertEqual(str(data["supplier"]), str(self.supplier.id))
        self.assertEqual(str(data["warehouse"]), str(self.warehouse.id))

        # Check line items:
        # Item 1: 10 * 120 = 1200 - 50 = 1150.00, base_qty = 3600
        item1 = next(i for i in data["items"] if str(i["product"]) == str(self.product_white.id))
        self.assertEqual(Decimal(str(item1["subtotal"])), Decimal("1150.00"))
        self.assertEqual(Decimal(str(item1["vat_amount"])), Decimal("172.50"))
        self.assertEqual(Decimal(str(item1["total"])), Decimal("1322.50"))
        self.assertEqual(item1["base_quantity"], 3600)

        # Item 2: 20 * 15 = 300, base_qty = 600
        item2 = next(i for i in data["items"] if str(i["product"]) == str(self.product_brown.id))
        self.assertEqual(Decimal(str(item2["subtotal"])), Decimal("300.00"))
        self.assertEqual(Decimal(str(item2["vat_amount"])), Decimal("45.00"))
        self.assertEqual(Decimal(str(item2["total"])), Decimal("345.00"))
        self.assertEqual(item2["base_quantity"], 600)

        # Header totals: Subtotal = 1450.00, Discount = 20.00, Taxable = 1430.00, VAT (15%) = 214.50, Total = 1644.50
        self.assertEqual(Decimal(str(data["subtotal"])), Decimal("1450.00"))
        self.assertEqual(Decimal(str(data["discount"])), Decimal("20.00"))
        self.assertEqual(Decimal(str(data["vat_amount"])), Decimal("214.50"))
        self.assertEqual(Decimal(str(data["total_amount"])), Decimal("1644.50"))

    def test_unique_po_number_collision_prevention(self):
        """PO numbers must be unique, prefixed with PO-, and sequentially generated."""
        po1 = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=[{
                "product_id": self.product_white.id,
                "quantity": 5,
                "unit_price": "100.00",
            }],
            created_by=self.owner,
        )
        po2 = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=[{
                "product_id": self.product_white.id,
                "quantity": 5,
                "unit_price": "100.00",
            }],
            created_by=self.owner,
        )
        self.assertNotEqual(po1.po_number, po2.po_number)
        self.assertTrue(po1.po_number.startswith("PO-"))
        self.assertTrue(po2.po_number.startswith("PO-"))

    def test_draft_editing_and_recalculation(self):
        """DRAFT purchase orders can be updated via PATCH and totals recompute."""
        po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=[{
                "product_id": self.product_white.id,
                "quantity": 10,
                "unit_price": "100.00",
            }],
            created_by=self.manager,
        )
        self.assertEqual(po.vat_rate, Decimal("5.00"))
        self.assertEqual(po.total_amount, Decimal("1050.00"))

        patch_payload = {
            "notes": "Updated note",
            "discount": "100.00",
            "items": [{
                "product_id": str(self.product_white.id),
                "quantity": 20,
                "unit_price": "100.00",
                "discount": "0.00",
                "vat_rate": "15.00",
            }],
        }
        resp = self.client.patch(
            f"/api/v1/purchases/{po.id}/",
            data=json.dumps(patch_payload),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # Gross = 2000, Header discount = 100 -> Taxable = 1900 -> VAT 15% = 285 -> Total = 2185.00
        self.assertEqual(Decimal(str(resp.data["subtotal"])), Decimal("2000.00"))
        self.assertEqual(Decimal(str(resp.data["discount"])), Decimal("100.00"))
        self.assertEqual(Decimal(str(resp.data["vat_amount"])), Decimal("285.00"))
        self.assertEqual(Decimal(str(resp.data["total_amount"])), Decimal("2185.00"))
        self.assertEqual(resp.data["notes"], "Updated note")

    def test_submission_and_approval_workflow(self):
        """Test DRAFT -> SUBMITTED -> APPROVED lifecycle."""
        po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=[{
                "product_id": self.product_white.id,
                "quantity": 10,
                "unit_price": "100.00",
            }],
            created_by=self.accountant,
        )
        self.assertEqual(po.status, PurchaseOrderStatus.DRAFT)

        # 1. Submit
        resp = self.client.post(
            f"/api/v1/purchases/{po.id}/submit/",
            **self._auth_headers(self.accountant),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["status"], "SUBMITTED")
        self.assertEqual(resp.data["submitted_by"], self.accountant.id)

        # 2. Approve by Owner
        resp = self.client.post(
            f"/api/v1/purchases/{po.id}/approve/",
            **self._auth_headers(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["status"], "APPROVED")
        self.assertEqual(resp.data["approved_by"], self.owner.id)
        self.assertIsNotNone(resp.data["approval_date"])

    def test_cannot_edit_approved_purchase_order(self):
        """Approved purchase orders are locked against modifications."""
        po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=[{
                "product_id": self.product_white.id,
                "quantity": 10,
                "unit_price": "100.00",
            }],
            created_by=self.manager,
        )
        submit_purchase_order(po, self.manager)
        approve_purchase_order(po, self.owner)

        resp = self.client.patch(
            f"/api/v1/purchases/{po.id}/",
            data=json.dumps({"notes": "Attempt hack on approved order"}),
            content_type="application/json",
            **self._auth_headers(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Only DRAFT purchase orders can be modified", str(resp.data))

    def test_accountant_cannot_approve_or_reject(self):
        """Accountant role cannot approve or reject purchase orders."""
        po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=[{
                "product_id": self.product_white.id,
                "quantity": 5,
                "unit_price": "50.00",
            }],
            created_by=self.accountant,
        )
        submit_purchase_order(po, self.accountant)

        # Attempt approve
        resp_approve = self.client.post(
            f"/api/v1/purchases/{po.id}/approve/",
            **self._auth_headers(self.accountant),
        )
        self.assertEqual(resp_approve.status_code, status.HTTP_403_FORBIDDEN)

        # Attempt reject
        resp_reject = self.client.post(
            f"/api/v1/purchases/{po.id}/reject/",
            data=json.dumps({"rejection_reason": "Price too high"}),
            content_type="application/json",
            **self._auth_headers(self.accountant),
        )
        self.assertEqual(resp_reject.status_code, status.HTTP_403_FORBIDDEN)

    def test_warehouse_role_restrictions(self):
        """Warehouse cannot create or approve, and can only see approved orders."""
        # Warehouse attempt create -> 403
        resp_create = self.client.post(
            "/api/v1/purchases/",
            data=json.dumps({
                "supplier_id": str(self.supplier.id),
                "warehouse_id": str(self.warehouse.id),
                "items": [{"product_id": str(self.product_white.id), "quantity": 1, "unit_price": "10.00"}],
            }),
            content_type="application/json",
            **self._auth_headers(self.warehouse_user),
        )
        self.assertEqual(resp_create.status_code, status.HTTP_403_FORBIDDEN)

        # Create draft and approved orders
        draft_po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=[{"product_id": self.product_white.id, "quantity": 10, "unit_price": "10.00"}],
            created_by=self.manager,
        )
        approved_po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=[{"product_id": self.product_brown.id, "quantity": 20, "unit_price": "15.00"}],
            created_by=self.manager,
        )
        submit_purchase_order(approved_po, self.manager)
        approve_purchase_order(approved_po, self.owner)

        # Warehouse lists orders -> should only contain approved_po, NOT draft_po
        resp_list = self.client.get(
            "/api/v1/purchases/",
            **self._auth_headers(self.warehouse_user),
        )
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)
        results = resp_list.data.get("results") if isinstance(resp_list.data, dict) else resp_list.data
        returned_ids = [item["id"] for item in results]
        self.assertIn(str(approved_po.id), returned_ids)
        self.assertNotIn(str(draft_po.id), returned_ids)

    def test_salesman_completely_forbidden(self):
        """Salesman has zero access to purchase management APIs."""
        po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=[{"product_id": self.product_white.id, "quantity": 10, "unit_price": "10.00"}],
            created_by=self.manager,
        )

        resp_list = self.client.get("/api/v1/purchases/", **self._auth_headers(self.salesman))
        self.assertEqual(resp_list.status_code, status.HTTP_403_FORBIDDEN)

        resp_create = self.client.post("/api/v1/purchases/", data={}, **self._auth_headers(self.salesman))
        self.assertEqual(resp_create.status_code, status.HTTP_403_FORBIDDEN)

        resp_get = self.client.get(f"/api/v1/purchases/{po.id}/", **self._auth_headers(self.salesman))
        self.assertEqual(resp_get.status_code, status.HTTP_403_FORBIDDEN)

        resp_approve = self.client.post(f"/api/v1/purchases/{po.id}/approve/", **self._auth_headers(self.salesman))
        self.assertEqual(resp_approve.status_code, status.HTTP_403_FORBIDDEN)

    def test_rejection_workflow_with_reason(self):
        """Rejection requires mandatory reason and sets audit trail."""
        po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=[{"product_id": self.product_white.id, "quantity": 10, "unit_price": "10.00"}],
            created_by=self.manager,
        )
        submit_purchase_order(po, self.manager)

        # Missing rejection reason -> 400
        resp = self.client.post(
            f"/api/v1/purchases/{po.id}/reject/",
            data=json.dumps({"rejection_reason": ""}),
            content_type="application/json",
            **self._auth_headers(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid rejection
        resp = self.client.post(
            f"/api/v1/purchases/{po.id}/reject/",
            data=json.dumps({"rejection_reason": "Farm supplier prices higher than benchmark"}),
            content_type="application/json",
            **self._auth_headers(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["status"], "REJECTED")
        self.assertEqual(resp.data["rejected_by"], self.owner.id)
        self.assertEqual(resp.data["rejection_reason"], "Farm supplier prices higher than benchmark")

    def test_cancellation_workflow_with_reason(self):
        """Cancellation requires mandatory reason and records audit trail."""
        po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=[{"product_id": self.product_white.id, "quantity": 10, "unit_price": "10.00"}],
            created_by=self.manager,
        )

        resp = self.client.post(
            f"/api/v1/purchases/{po.id}/cancel/",
            data=json.dumps({"cancellation_reason": "Order duplicate entered by mistake"}),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["status"], "CANCELLED")
        self.assertEqual(resp.data["cancelled_by"], self.manager.id)
        self.assertEqual(resp.data["cancellation_reason"], "Order duplicate entered by mistake")

        # Attempt to cancel an already cancelled order
        resp_again = self.client.post(
            f"/api/v1/purchases/{po.id}/cancel/",
            data=json.dumps({"cancellation_reason": "Duplicate cancel"}),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp_again.status_code, status.HTTP_400_BAD_REQUEST)

    def test_default_vat_is_5_percent_uae_and_preserves_historical_rates(self):
        """New POs default to 5% UAE VAT; existing POs retain their saved VAT rates."""
        historical_po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            vat_rate=Decimal("15.00"),
            items_data=[{
                "product_id": self.product_white.id,
                "quantity": 10,
                "unit_price": "100.00",
            }],
            created_by=self.owner,
        )
        self.assertEqual(historical_po.vat_rate, Decimal("15.00"))
        self.assertEqual(historical_po.vat_amount, Decimal("150.00"))

        payload = {
            "supplier_id": str(self.supplier.id),
            "warehouse_id": str(self.warehouse.id),
            "items": [{
                "product_id": str(self.product_white.id),
                "quantity": 10,
                "unit_price": "100.00",
            }],
        }
        resp = self.client.post(
            "/api/v1/purchases/",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(str(resp.data["vat_rate"])), Decimal("5.00"))
        self.assertEqual(Decimal(str(resp.data["vat_amount"])), Decimal("50.00"))
        self.assertEqual(Decimal(str(resp.data["total_amount"])), Decimal("1050.00"))

        # Confirm historical PO was not modified
        historical_po.refresh_from_db()
        self.assertEqual(historical_po.vat_rate, Decimal("15.00"))
        self.assertEqual(historical_po.vat_amount, Decimal("150.00"))

    def test_mixed_vat_rates_with_order_level_discount(self):
        """Order-level discount is allocated proportionally across items with mixed VAT rates (e.g., 5% and 0%)."""
        payload = {
            "supplier_id": str(self.supplier.id),
            "warehouse_id": str(self.warehouse.id),
            "discount": "30.00",
            "vat_rate": "5.00",
            "items": [
                {
                    "product_id": str(self.product_white.id),
                    "quantity": 2,
                    "unit_price": "100.00",
                    "vat_rate": "5.00",
                },
                {
                    "product_id": str(self.product_brown.id),
                    "quantity": 1,
                    "unit_price": "100.00",
                    "vat_rate": "0.00",
                },
            ],
        }
        resp = self.client.post(
            "/api/v1/purchases/",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        # Item 1: 200.00 -> proportional discount 20.00 -> taxable 180.00 * 5% = 9.00 VAT
        # Item 2: 100.00 -> proportional discount 10.00 -> taxable 90.00 * 0% = 0.00 VAT
        # Total subtotal = 300.00, discount = 30.00, taxable = 270.00, VAT = 9.00, total = 279.00
        self.assertEqual(Decimal(str(resp.data["subtotal"])), Decimal("300.00"))
        self.assertEqual(Decimal(str(resp.data["discount"])), Decimal("30.00"))
        self.assertEqual(Decimal(str(resp.data["vat_amount"])), Decimal("9.00"))
        self.assertEqual(Decimal(str(resp.data["total_amount"])), Decimal("279.00"))

    def test_half_cent_rounding_round_half_up(self):
        """Verify ROUND_HALF_UP precision on half-cent boundary (10.10 * 5% = 0.505 -> 0.51)."""
        payload = {
            "supplier_id": str(self.supplier.id),
            "warehouse_id": str(self.warehouse.id),
            "vat_rate": "5.00",
            "items": [{
                "product_id": str(self.product_white.id),
                "quantity": 1,
                "unit_price": "10.10",
                "vat_rate": "5.00",
            }],
        }
        resp = self.client.post(
            "/api/v1/purchases/",
            data=json.dumps(payload),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(str(resp.data["vat_amount"])), Decimal("0.51"))
        self.assertEqual(Decimal(str(resp.data["total_amount"])), Decimal("10.61"))

    def test_excessive_order_and_line_discounts_rejected(self):
        """Discounts exceeding line gross or order subtotal must return 400 Bad Request."""
        # Line discount > gross
        resp_line = self.client.post(
            "/api/v1/purchases/",
            data=json.dumps({
                "supplier_id": str(self.supplier.id),
                "warehouse_id": str(self.warehouse.id),
                "items": [{
                    "product_id": str(self.product_white.id),
                    "quantity": 2,
                    "unit_price": "50.00",
                    "discount": "150.00",
                }],
            }),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp_line.status_code, status.HTTP_400_BAD_REQUEST)

        # Order discount > subtotal
        resp_order = self.client.post(
            "/api/v1/purchases/",
            data=json.dumps({
                "supplier_id": str(self.supplier.id),
                "warehouse_id": str(self.warehouse.id),
                "discount": "200.00",
                "items": [{
                    "product_id": str(self.product_white.id),
                    "quantity": 2,
                    "unit_price": "50.00",
                }],
            }),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp_order.status_code, status.HTTP_400_BAD_REQUEST)

    def test_empty_items_and_negative_quantity_or_price_rejected(self):
        """Empty items list, negative quantity, and negative unit price must be rejected."""
        resp_empty = self.client.post(
            "/api/v1/purchases/",
            data=json.dumps({
                "supplier_id": str(self.supplier.id),
                "warehouse_id": str(self.warehouse.id),
                "items": [],
            }),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp_empty.status_code, status.HTTP_400_BAD_REQUEST)

        resp_neg_qty = self.client.post(
            "/api/v1/purchases/",
            data=json.dumps({
                "supplier_id": str(self.supplier.id),
                "warehouse_id": str(self.warehouse.id),
                "items": [{
                    "product_id": str(self.product_white.id),
                    "quantity": -3,
                    "unit_price": "50.00",
                }],
            }),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp_neg_qty.status_code, status.HTTP_400_BAD_REQUEST)

        resp_neg_price = self.client.post(
            "/api/v1/purchases/",
            data=json.dumps({
                "supplier_id": str(self.supplier.id),
                "warehouse_id": str(self.warehouse.id),
                "items": [{
                    "product_id": str(self.product_white.id),
                    "quantity": 3,
                    "unit_price": "-10.00",
                }],
            }),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp_neg_price.status_code, status.HTTP_400_BAD_REQUEST)

    def test_inactive_supplier_and_warehouse_rejected(self):
        """PO creation must reject inactive suppliers and inactive warehouses."""
        inactive_sup = Supplier.objects.create(
            supplier_code="SUP-INACT",
            name="Inactive Farm",
            is_active=False,
        )
        inactive_wh = Warehouse.objects.create(
            name="Closed Depot",
            location="Sharjah",
            is_active=False,
        )

        resp_sup = self.client.post(
            "/api/v1/purchases/",
            data=json.dumps({
                "supplier_id": str(inactive_sup.id),
                "warehouse_id": str(self.warehouse.id),
                "items": [{"product_id": str(self.product_white.id), "quantity": 1, "unit_price": "10.00"}],
            }),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp_sup.status_code, status.HTTP_400_BAD_REQUEST)

        resp_wh = self.client.post(
            "/api/v1/purchases/",
            data=json.dumps({
                "supplier_id": str(self.supplier.id),
                "warehouse_id": str(inactive_wh.id),
                "items": [{"product_id": str(self.product_white.id), "quantity": 1, "unit_price": "10.00"}],
            }),
            content_type="application/json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(resp_wh.status_code, status.HTTP_400_BAD_REQUEST)

    def test_patch_cannot_inject_approved_status(self):
        """Attempting to inject status=APPROVED via PATCH must not transition the order."""
        po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=[{"product_id": self.product_white.id, "quantity": 5, "unit_price": "10.00"}],
            created_by=self.accountant,
        )
        resp = self.client.patch(
            f"/api/v1/purchases/{po.id}/",
            data=json.dumps({"status": "APPROVED", "notes": "Legit note update"}),
            content_type="application/json",
            **self._auth_headers(self.accountant),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["status"], "DRAFT")
        po.refresh_from_db()
        self.assertEqual(po.status, PurchaseOrderStatus.DRAFT)
        self.assertIsNone(po.approved_by)

    def test_purchase_list_filtering(self):
        """Verify filtering by status, supplier, warehouse, date range, and search."""
        other_sup = Supplier.objects.create(supplier_code="SUP-02", name="Emirates Hatchery", is_active=True)
        other_wh = Warehouse.objects.create(name="Abu Dhabi Depot", location="Mussafah", is_active=True)
        today = timezone.localdate()
        yesterday = today - timedelta(days=1)

        po1 = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            purchase_date=yesterday,
            items_data=[{"product_id": self.product_white.id, "quantity": 5, "unit_price": "10.00"}],
            created_by=self.manager,
        )
        po2 = create_purchase_order(
            supplier_id=other_sup.id,
            warehouse_id=other_wh.id,
            purchase_date=today,
            items_data=[{"product_id": self.product_brown.id, "quantity": 5, "unit_price": "20.00"}],
            created_by=self.manager,
        )
        submit_purchase_order(po2, self.manager)

        # Filter by status=SUBMITTED
        r_status = self.client.get("/api/v1/purchases/?status=SUBMITTED", **self._auth_headers(self.manager))
        self.assertEqual(r_status.status_code, status.HTTP_200_OK)
        rows = r_status.data.get("results") if isinstance(r_status.data, dict) else r_status.data
        self.assertEqual([r["id"] for r in rows], [str(po2.id)])

        # Filter by supplier & warehouse
        r_sup = self.client.get(f"/api/v1/purchases/?supplier={self.supplier.id}&warehouse={self.warehouse.id}", **self._auth_headers(self.manager))
        rows_sup = r_sup.data.get("results") if isinstance(r_sup.data, dict) else r_sup.data
        self.assertEqual([r["id"] for r in rows_sup], [str(po1.id)])

        # Filter by date range (from_date=today)
        r_date = self.client.get(f"/api/v1/purchases/?from_date={today}", **self._auth_headers(self.manager))
        rows_date = r_date.data.get("results") if isinstance(r_date.data, dict) else r_date.data
        self.assertEqual([r["id"] for r in rows_date], [str(po2.id)])

        # Search by supplier name
        r_search = self.client.get("/api/v1/purchases/?search=Emirates", **self._auth_headers(self.manager))
        rows_search = r_search.data.get("results") if isinstance(r_search.data, dict) else r_search.data
        self.assertEqual([r["id"] for r in rows_search], [str(po2.id)])




# ===========================================================================
# Finance Overview Dashboard & Financial Auditing Tests
# ===========================================================================
class FinanceOverviewWorkflowTests(TestCase):
    """
    Tests for the complete Finance Overview dashboard for Accountant and Owner:
      - RBAC permissions (Owner, Accountant, Manager allowed; Salesman, Warehouse forbidden)
      - Period date filters (Today, This week, This month, Previous month, This year, Custom)
      - Accrual sales revenue vs gross invoiced vs discounts
      - Cost of Goods Sold (COGS) and Gross Profit calculations
      - Approved operating expenses and Net Profit calculations
      - Output VAT, Eligible Input VAT, and Estimated Net VAT Payable
      - Customer collections by payment method (Cash, Card, Bank Wire)
      - Customer Accounts Receivable & Unallocated advance credit balances
      - Cash and Bank operating balances
      - Supplier payments and supplier balances explicitly flagged as unavailable
      - Exact Decimal precision and zero double-counting
    """

    def setUp(self):
        self.client = Client()

        # Users for RBAC testing
        self.owner = User.objects.create_user(
            email="owner_fin@jadeed.ae",
            password="Password123!",
            role=UserRole.OWNER,
            first_name="Owner",
            last_name="Fin",
        )
        self.accountant = User.objects.create_user(
            email="accountant_fin@jadeed.ae",
            password="Password123!",
            role=UserRole.ACCOUNTANT,
            first_name="Accountant",
            last_name="Fin",
        )
        self.manager = User.objects.create_user(
            email="manager_fin@jadeed.ae",
            password="Password123!",
            role=UserRole.MANAGER,
            first_name="Manager",
            last_name="Fin",
        )
        self.salesman = User.objects.create_user(
            email="salesman_fin@jadeed.ae",
            password="Password123!",
            role=UserRole.SALESMAN,
            first_name="Salesman",
            last_name="Fin",
        )
        self.warehouse_user = User.objects.create_user(
            email="warehouse_fin@jadeed.ae",
            password="Password123!",
            role=UserRole.WAREHOUSE,
            first_name="Warehouse",
            last_name="Fin",
        )

        # Base CRM entities
        self.packaging_unit = PackagingUnit.objects.create(
            name=PackagingUnitType.TRAY,
            eggs_per_unit=30,
            is_active=True,
        )
        self.product = Product.objects.create(
            product_code="PRD-FIN-01",
            name="Grade A White Eggs",
            egg_type=EggType.WHITE,
            size=EggSize.LARGE,
            is_active=True,
        )
        # Cost price: 15.00 AED per tray, Selling price: 20.00 AED per tray
        self.product_price = ProductPrice.objects.create(
            product=self.product,
            packaging_unit=self.packaging_unit,
            selling_price=Decimal("20.00"),
            purchase_price=Decimal("15.00"),
            effective_from=timezone.localdate(),
            is_active=True,
        )
        self.customer = Customer.objects.create(
            customer_code="CUST-FIN-01",
            name="Al Safeer Supermarket",
            contact_person="Rami",
            phone="+971501234567",
            area="Deira, Dubai",
            customer_type=CustomerType.SUPERMARKET,
            credit_limit=Decimal("50000.00"),
            is_active=True,
        )
        self.warehouse = Warehouse.objects.create(
            name="Fin Central Depot",
            location="Dubai",
            is_active=True,
        )
        self.supplier = Supplier.objects.create(
            supplier_code="SUP-FIN-01",
            name="Emirates Poultry Farm",
            contact_person="Khaled",
            phone="+971509988776",
            is_active=True,
        )

    def _auth_headers(self, user):
        token = str(AccessToken.for_user(user))
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_01_rbac_permissions(self):
        """Owner, Accountant, and Manager can access overview; Salesman and Warehouse are blocked (403)."""
        url = "/api/v1/finance/overview/"

        # Anonymous -> 401
        r_anon = self.client.get(url)
        self.assertEqual(r_anon.status_code, status.HTTP_401_UNAUTHORIZED)

        # Salesman -> 403
        r_sales = self.client.get(url, **self._auth_headers(self.salesman))
        self.assertEqual(r_sales.status_code, status.HTTP_403_FORBIDDEN)

        # Warehouse -> 403
        r_wh = self.client.get(url, **self._auth_headers(self.warehouse_user))
        self.assertEqual(r_wh.status_code, status.HTTP_403_FORBIDDEN)

        # Accountant -> 200
        r_acc = self.client.get(url, **self._auth_headers(self.accountant))
        self.assertEqual(r_acc.status_code, status.HTTP_200_OK)
        self.assertIn("sales", r_acc.data)
        self.assertIn("profitability", r_acc.data)

        # Owner -> 200
        r_owner = self.client.get(url, **self._auth_headers(self.owner))
        self.assertEqual(r_owner.status_code, status.HTTP_200_OK)

        # Manager -> 200
        r_mgr = self.client.get(url, **self._auth_headers(self.manager))
        self.assertEqual(r_mgr.status_code, status.HTTP_200_OK)

    def test_02_period_filters(self):
        """All required period filters resolve correctly without errors."""
        url = "/api/v1/finance/overview/"
        headers = self._auth_headers(self.accountant)

        for p in ["today", "this_week", "this_month", "previous_month", "this_year"]:
            resp = self.client.get(f"{url}?period={p}", **headers)
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertEqual(resp.data["period"]["name"], p)

        # Valid custom period
        today = timezone.localdate()
        week_ago = today - timedelta(days=7)
        resp_custom = self.client.get(f"{url}?period=custom&start_date={week_ago}&end_date={today}", **headers)
        self.assertEqual(resp_custom.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_custom.data["period"]["start_date"], str(week_ago))
        self.assertEqual(resp_custom.data["period"]["end_date"], str(today))

        # Invalid custom period (start > end)
        resp_invalid = self.client.get(f"{url}?period=custom&start_date={today}&end_date={week_ago}", **headers)
        self.assertEqual(resp_invalid.status_code, status.HTTP_400_BAD_REQUEST)

    def test_03_accrual_sales_and_vat_calculations(self):
        """Accrual sales revenue is strictly net of VAT; Output VAT is tracked separately; Draft/Cancelled are excluded."""
        today = timezone.localdate()

        # Valid Issued Invoice: Subtotal 1000, Discount 100 -> Taxable 900, VAT 5% (45), Total 945
        inv_issued = Invoice.objects.create(
            invoice_number="INV-FIN-001",
            customer=self.customer,
            invoice_date=today,
            subtotal=Decimal("1000.00"),
            discount_amount=Decimal("100.00"),
            taxable_amount=Decimal("900.00"),
            tax_amount=Decimal("45.00"),
            total_amount=Decimal("945.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.accountant,
        )
        InvoiceItem.objects.create(
            invoice=inv_issued,
            product=self.product,
            product_name=self.product.name,
            product_code=self.product.product_code,
            packaging_unit=self.packaging_unit,
            packaging_unit_name=self.packaging_unit.name,
            quantity=50,
            base_quantity=1500,
            unit_price=Decimal("20.00"),
            discount=Decimal("100.00"),
            taxable_amount=Decimal("900.00"),
            tax_rate=Decimal("5.00"),
            tax_amount=Decimal("45.00"),
            line_total=Decimal("945.00"),
        )

        # Draft Invoice (Must be excluded)
        Invoice.objects.create(
            invoice_number="INV-FIN-DRAFT",
            customer=self.customer,
            invoice_date=today,
            subtotal=Decimal("500.00"),
            discount_amount=Decimal("0.00"),
            taxable_amount=Decimal("500.00"),
            tax_amount=Decimal("25.00"),
            total_amount=Decimal("525.00"),
            status=InvoiceStatus.DRAFT,
            created_by=self.accountant,
        )

        # Cancelled Invoice (Must be excluded)
        Invoice.objects.create(
            invoice_number="INV-FIN-CANCELLED",
            customer=self.customer,
            invoice_date=today,
            subtotal=Decimal("800.00"),
            discount_amount=Decimal("0.00"),
            taxable_amount=Decimal("800.00"),
            tax_amount=Decimal("40.00"),
            total_amount=Decimal("840.00"),
            status=InvoiceStatus.CANCELLED,
            created_by=self.accountant,
        )

        resp = self.client.get("/api/v1/finance/overview/?period=today", **self._auth_headers(self.accountant))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        sales = resp.data["sales"]
        self.assertEqual(sales["gross_sales"], 1000.00)
        self.assertEqual(sales["discount_amount"], 100.00)
        self.assertEqual(sales["net_sales"], 900.00)  # Revenue excluding VAT
        self.assertEqual(sales["output_vat"], 45.00)
        self.assertEqual(sales["total_invoiced"], 945.00)
        self.assertEqual(sales["invoices_count"], 1)

    def test_04_cogs_gross_profit_and_net_profit(self):
        """Profit calculations use actual Cost of Goods Sold (COGS), not simply total purchases."""
        today = timezone.localdate()

        # Invoice: 50 trays sold. Unit cost in ProductPrice is 15.00 AED.
        # Net Sales = 900.00 AED.
        # COGS = 50 trays * 15.00 AED = 750.00 AED.
        # Gross Profit = 900.00 - 750.00 = 150.00 AED.
        # Margin = 150 / 900 = 16.67%.
        inv = Invoice.objects.create(
            invoice_number="INV-FIN-002",
            customer=self.customer,
            invoice_date=today,
            subtotal=Decimal("1000.00"),
            discount_amount=Decimal("100.00"),
            taxable_amount=Decimal("900.00"),
            tax_amount=Decimal("45.00"),
            total_amount=Decimal("945.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.accountant,
        )
        InvoiceItem.objects.create(
            invoice=inv,
            product=self.product,
            product_name=self.product.name,
            product_code=self.product.product_code,
            packaging_unit=self.packaging_unit,
            packaging_unit_name=self.packaging_unit.name,
            quantity=50,
            base_quantity=1500,
            unit_price=Decimal("20.00"),
            taxable_amount=Decimal("900.00"),
            tax_amount=Decimal("45.00"),
            line_total=Decimal("945.00"),
        )

        # Approved Operating Expense: 50.00 AED (Transport)
        exp = record_expense(
            category=ExpenseCategory.TRANSPORT,
            description="Delivery fuel",
            amount=Decimal("50.00"),
            payment_method=PaymentMethod.CASH,
            recorded_by=self.accountant,
            expense_date=today,
        )
        approve_expense(exp, self.manager)

        # Pending Expense: 100.00 AED (Must be excluded)
        record_expense(
            category=ExpenseCategory.SALARY,
            description="Pending bonus",
            amount=Decimal("100.00"),
            payment_method=PaymentMethod.CASH,
            recorded_by=self.accountant,
            expense_date=today,
        )

        resp = self.client.get("/api/v1/finance/overview/?period=today", **self._auth_headers(self.accountant))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        profit = resp.data["profitability"]
        self.assertEqual(profit["cogs"], 750.00)
        self.assertEqual(profit["eggs_sold_count"], 1500)
        self.assertEqual(profit["gross_profit"], 150.00)
        self.assertEqual(profit["gross_profit_margin_pct"], 16.67)

        # Net Profit = Gross Profit (150.00) - Operating Expenses (50.00) = 100.00 AED
        self.assertEqual(profit["net_profit"], 100.00)
        self.assertEqual(profit["net_profit_margin_pct"], 11.11)

        # Operating expenses
        expenses = resp.data["operating_expenses"]
        self.assertEqual(expenses["total"], 50.00)

    def test_05_actual_purchase_costs_from_posted_grn(self):
        """Purchase Orders are NOT treated as expenses; only accepted stock from posted GRNs counts as actual purchases."""
        today = timezone.localdate()

        # Create PO
        po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            purchase_date=today,
            items_data=[{
                "product_id": self.product.id,
                "quantity": 100,
                "unit_price": "14.00",
                "vat_rate": "5.00",
                "packaging_unit_id": self.packaging_unit.id,
            }],
            created_by=self.accountant,
        )
        submit_purchase_order(po, self.accountant)
        approve_purchase_order(po, self.manager)

        # Without posted GRN: actual received purchase cost is 0
        resp_before_grn = self.client.get("/api/v1/finance/overview/?period=today", **self._auth_headers(self.accountant))
        self.assertEqual(resp_before_grn.data["purchase_costs"]["actual_received_cost"], 0.00)
        self.assertEqual(resp_before_grn.data["purchase_costs"]["eligible_input_vat"], 0.00)

        # Post GRN: 60 trays accepted into warehouse stock (at 14.00 AED = 840.00 AED, 5% VAT = 42.00 AED)
        grn = GoodsReceiptNote.objects.create(
            grn_number="GRN-FIN-001",
            purchase_order=po,
            supplier=self.supplier,
            warehouse=self.warehouse,
            received_date=today,
            received_by=self.warehouse_user,
            delivery_note_number="DN-9901",
            status=GoodsReceiptStatus.POSTED,
        )
        po_item = po.items.first()
        GoodsReceiptItem.objects.create(
            goods_receipt=grn,
            purchase_order_item=po_item,
            product=self.product,
            packaging_unit=self.packaging_unit,
            ordered_quantity=100,
            current_delivery_quantity=60,
            accepted_quantity=60,
            damaged_quantity=0,
            rejected_quantity=0,
            base_quantity=1800,
            batch_number="BATCH-FIN-01",
        )

        resp_after_grn = self.client.get("/api/v1/finance/overview/?period=today", **self._auth_headers(self.accountant))
        self.assertEqual(resp_after_grn.data["purchase_costs"]["actual_received_cost"], 840.00)
        self.assertEqual(resp_after_grn.data["purchase_costs"]["eligible_input_vat"], 42.00)
        self.assertEqual(resp_after_grn.data["purchase_costs"]["total_eggs_received"], 1800)

    def test_06_net_vat_payable_calculation(self):
        """Net VAT Payable = Output VAT (sales) - Eligible Input VAT (received purchases)."""
        today = timezone.localdate()

        # Sales Invoice: Output VAT = 100.00 AED
        Invoice.objects.create(
            invoice_number="INV-VAT-01",
            customer=self.customer,
            invoice_date=today,
            subtotal=Decimal("2000.00"),
            discount_amount=Decimal("0.00"),
            taxable_amount=Decimal("2000.00"),
            tax_amount=Decimal("100.00"),
            total_amount=Decimal("2100.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.accountant,
        )

        # Posted GRN: Input VAT = 40.00 AED
        po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            purchase_date=today,
            items_data=[{
                "product_id": self.product.id,
                "quantity": 100,
                "unit_price": "8.00",
                "vat_rate": "5.00",
                "packaging_unit_id": self.packaging_unit.id,
            }],
            created_by=self.accountant,
        )
        submit_purchase_order(po, self.accountant)
        approve_purchase_order(po, self.manager)

        grn = GoodsReceiptNote.objects.create(
            grn_number="GRN-VAT-01",
            purchase_order=po,
            supplier=self.supplier,
            warehouse=self.warehouse,
            received_date=today,
            received_by=self.warehouse_user,
            status=GoodsReceiptStatus.POSTED,
        )
        GoodsReceiptItem.objects.create(
            goods_receipt=grn,
            purchase_order_item=po.items.first(),
            product=self.product,
            packaging_unit=self.packaging_unit,
            ordered_quantity=100,
            current_delivery_quantity=100,
            accepted_quantity=100,  # 100 * 8.00 = 800.00, 5% VAT = 40.00
            base_quantity=3000,
        )

        resp = self.client.get("/api/v1/finance/overview/?period=today", **self._auth_headers(self.accountant))
        vat = resp.data["vat"]
        self.assertEqual(vat["output_vat"], 100.00)
        self.assertEqual(vat["eligible_input_vat"], 40.00)
        self.assertEqual(vat["net_vat_payable"], 60.00)  # 100.00 - 40.00
        self.assertEqual(vat["vat_status"], "PAYABLE")

    def test_07_customer_collections_and_receivables(self):
        """Collections track cash, card, and bank transfers; Receivables reflect unpaid invoices minus unallocated credits."""
        today = timezone.localdate()

        # Invoiced: 5000.00 AED
        inv = Invoice.objects.create(
            invoice_number="INV-COLL-01",
            customer=self.customer,
            invoice_date=today,
            subtotal=Decimal("5000.00"),
            taxable_amount=Decimal("5000.00"),
            tax_amount=Decimal("0.00"),
            total_amount=Decimal("5000.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.accountant,
        )

        # Confirmed Payments: 2000 Cash, 1000 Card, 1000 Bank Wire = 4000 total
        p_cash = record_payment(
            customer=self.customer,
            amount=Decimal("2000.00"),
            payment_method=PaymentMethod.CASH,
            received_by=self.accountant,
            payment_date=today,
            invoice_allocations=[{"invoice_id": str(inv.id), "amount": "2000.00"}],
        )
        p_card = record_payment(
            customer=self.customer,
            amount=Decimal("1000.00"),
            payment_method=PaymentMethod.CARD,
            received_by=self.accountant,
            payment_date=today,
            invoice_allocations=[{"invoice_id": str(inv.id), "amount": "1000.00"}],
        )
        p_bank = record_payment(
            customer=self.customer,
            amount=Decimal("1000.00"),
            payment_method=PaymentMethod.BANK_TRANSFER,
            received_by=self.accountant,
            payment_date=today,
            invoice_allocations=[],  # Unallocated advance credit
        )

        resp = self.client.get("/api/v1/finance/overview/?period=today", **self._auth_headers(self.accountant))
        coll = resp.data["collections"]
        self.assertEqual(coll["total"], 4000.00)
        self.assertEqual(coll["cash"], 2000.00)
        self.assertEqual(coll["card"], 1000.00)
        self.assertEqual(coll["bank_transfer"], 1000.00)

        recv = resp.data["receivables"]
        # Invoiced 5000 - Allocated 3000 = Unpaid 2000
        self.assertEqual(recv["total_unpaid_invoices"], 2000.00)
        # Unallocated advance payments = 1000
        self.assertEqual(recv["unallocated_customer_credits"], 1000.00)
        # Net Receivables = 2000 - 1000 = 1000
        self.assertEqual(recv["net_receivables"], 1000.00)

    def test_08_cash_and_bank_operating_balances(self):
        """Cash and Bank balances compute operating custody from confirmed collections and approved expenses."""
        today = timezone.localdate()

        # Cash: 3000 collected, 500 approved cash expense -> Cash balance = 2500
        record_payment(
            customer=self.customer,
            amount=Decimal("3000.00"),
            payment_method=PaymentMethod.CASH,
            received_by=self.salesman,
            payment_date=today,
        )
        exp_cash = record_expense(
            category=ExpenseCategory.MAINTENANCE,
            description="Van tire repair",
            amount=Decimal("500.00"),
            payment_method=PaymentMethod.CASH,
            recorded_by=self.accountant,
            expense_date=today,
        )
        approve_expense(exp_cash, self.manager)

        # Bank: 4000 wire collected, 1200 approved bank expense -> Bank balance = 2800
        record_payment(
            customer=self.customer,
            amount=Decimal("4000.00"),
            payment_method=PaymentMethod.BANK_TRANSFER,
            received_by=self.accountant,
            payment_date=today,
        )
        exp_bank = record_expense(
            category=ExpenseCategory.SALARY,
            description="Staff salary transfer",
            amount=Decimal("1200.00"),
            payment_method=PaymentMethod.BANK_TRANSFER,
            recorded_by=self.accountant,
            expense_date=today,
        )
        approve_expense(exp_bank, self.manager)

        resp = self.client.get("/api/v1/finance/overview/?period=today", **self._auth_headers(self.accountant))
        cash = resp.data["cash_balance"]
        self.assertEqual(cash["operating_cash_balance"], 2500.00)
        self.assertEqual(cash["route_cash_in_transit"], 3000.00)  # Salesman cash not yet handed over

        bank = resp.data["bank_balance"]
        self.assertEqual(bank["operating_bank_balance"], 2800.00)

    def test_09_supplier_payments_and_payables_marked_unavailable(self):
        """Supplier Payments and Accounts Payable are strictly marked as unavailable per implementation rules."""
        resp = self.client.get("/api/v1/finance/overview/?period=this_month", **self._auth_headers(self.accountant))
        self.assertFalse(resp.data["supplier_payments"]["available"])
        self.assertIsNone(resp.data["supplier_payments"]["value"])
        self.assertEqual(resp.data["supplier_payments"]["status_label"], "Not Implemented")

        self.assertFalse(resp.data["supplier_outstanding"]["available"])
        self.assertIsNone(resp.data["supplier_outstanding"]["value"])
        self.assertEqual(resp.data["supplier_outstanding"]["status_label"], "Not Implemented")

    def test_10_monthly_trend_and_explanations(self):
        """Monthly trend returns 12 months in chronological order; clear explanations exist for all metrics."""
        resp = self.client.get("/api/v1/finance/overview/?period=this_year", **self._auth_headers(self.accountant))
        trend = resp.data["monthly_trend"]
        self.assertEqual(len(trend), 12)
        for m in trend:
            self.assertIn("month_key", m)
            self.assertIn("sales_revenue", m)
            self.assertIn("cogs", m)
            self.assertIn("gross_profit", m)
            self.assertIn("operating_expenses", m)
            self.assertIn("net_profit", m)
            self.assertIn("collections", m)

        explanations = resp.data["explanations"]
        self.assertIn("sales", explanations)
        self.assertIn("gross_profit", explanations)
        self.assertIn("net_profit", explanations)
        self.assertIn("vat", explanations)
        self.assertIn("cash_balance", explanations)
        self.assertIn("bank_balance", explanations)


# ===========================================================================
# Basic ERP Finance & Bills Module & 4 Mandatory Corrections Tests
# ===========================================================================
class BasicERPBillsAndFinanceAccuracyTests(TestCase):
    """
    Comprehensive verification for:
      1. Vendor Bills (AP) Creation, Auto-calculated VAT & Total.
      2. Partial and Full Bill Payments with strict concurrency and status transitions.
      3. Overpayment prevention.
      4. Mandatory Correction 1: Supplier Purchase Bills NOT counted as operating expenses;
         no duplicate counting across PO, GRN, and Finance reports.
      5. Mandatory Correction 2: Customer receivables strictly calculated customer-by-customer;
         Customer B's advance never offsets Customer A's debt.
      6. Mandatory Correction 3: Settled bank transfers separated from POS card collections;
         POS card clearing balance reported separately.
      7. Mandatory Correction 4: Verified supplier tax invoice VAT separated from estimated unbilled GRN VAT.
      8. Egg damage/breakage write-off deduction from operating profit.
      9. Role-based permissions: OWNER & ACCOUNTANT full access; MANAGER operational view;
         SALESMAN & WAREHOUSE 403 Forbidden.
      10. Bills summary API KPIs.
    """

    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            email="owner_erp@jadeed.ae",
            password="ownerpassword123",
            role=UserRole.OWNER,
            first_name="Owner",
            last_name="ERP",
        )
        self.accountant = User.objects.create_user(
            email="accountant_erp@jadeed.ae",
            password="accpassword123",
            role=UserRole.ACCOUNTANT,
            first_name="Accountant",
            last_name="ERP",
        )
        self.manager = User.objects.create_user(
            email="manager_erp@jadeed.ae",
            password="mgrpassword123",
            role=UserRole.MANAGER,
            first_name="Manager",
            last_name="ERP",
        )
        self.salesman = User.objects.create_user(
            email="salesman_erp@jadeed.ae",
            password="smpassword123",
            role=UserRole.SALESMAN,
            first_name="Salesman",
            last_name="ERP",
        )
        self.warehouse_user = User.objects.create_user(
            email="wh_erp@jadeed.ae",
            password="whpassword123",
            role=UserRole.WAREHOUSE,
            first_name="Warehouse",
            last_name="ERP",
        )

        self.warehouse = Warehouse.objects.create(name="Central Warehouse ERP", location="Al Aweer, Dubai")
        self.supplier = Supplier.objects.create(
            supplier_code="SUP-ERP-01",
            name="Al Jazira Poultry Farm",
            contact_person="Dr. Tariq",
            phone="+971501239999",
        )
        self.customer_a = Customer.objects.create(
            customer_code="CUST-ERP-A",
            name="Supermarket Al Madina",
            customer_type=CustomerType.SUPERMARKET,
            phone="+971509998881",
            credit_limit=Decimal("15000.00"),
            area="Deira, Dubai",
        )
        self.customer_b = Customer.objects.create(
            customer_code="CUST-ERP-B",
            name="Baqala Al Baraha",
            customer_type=CustomerType.SHOP,
            phone="+971509998882",
            credit_limit=Decimal("5000.00"),
            area="Baraha, Dubai",
        )
        self.product = Product.objects.create(
            name="Fresh White Eggs Medium",
            egg_type=EggType.WHITE,
            size=EggSize.MEDIUM,
            brand="Jadeed Al Jazeera",
        )
        self.packaging_unit = PackagingUnit.objects.create(
            name=PackagingUnitType.TRAY,
            eggs_per_unit=30,
        )
        ProductPrice.objects.create(
            product=self.product,
            packaging_unit=self.packaging_unit,
            selling_price=Decimal("18.00"),
            purchase_price=Decimal("12.00"),
        )

    def _auth_headers(self, user):
        token = str(AccessToken.for_user(user))
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_01_bill_creation_and_automatic_vat_calculation(self):
        """Creating a vendor bill automatically computes 5% VAT and total amount with unique BIL code."""
        today = timezone.localdate()
        bill = create_bill(
            vendor_name="DEWA Electricity & Water",
            category=BillCategory.UTILITIES,
            amount_before_vat=Decimal("1000.00"),
            vat_rate=Decimal("5.00"),
            created_by=self.accountant,
            bill_date=today,
            description="Warehouse monthly electricity",
        )
        self.assertTrue(bill.bill_number.startswith("BIL-"))
        self.assertEqual(bill.amount_before_vat, Decimal("1000.00"))
        self.assertEqual(bill.vat_rate, Decimal("5.00"))
        self.assertEqual(bill.vat_amount, Decimal("50.00"))
        self.assertEqual(bill.total_amount, Decimal("1050.00"))
        self.assertEqual(bill.paid_amount, Decimal("0.00"))
        self.assertEqual(bill.outstanding_amount, Decimal("1050.00"))
        self.assertEqual(bill.status, BillStatus.UNPAID)

    def test_02_bill_partial_and_full_payment_transitions(self):
        """Bill records partial and full payments, accurately updating status and outstanding balance."""
        bill = create_bill(
            vendor_name="Etisalat Telecom",
            category=BillCategory.INTERNET_PHONE,
            amount_before_vat=Decimal("500.00"),
            vat_rate=Decimal("5.00"),
            created_by=self.accountant,
        )
        # Total = 500 + 25 = 525.00
        self.assertEqual(bill.total_amount, Decimal("525.00"))

        # 1. Partial Payment of 200.00
        p1 = record_bill_payment(
            bill=bill,
            amount=Decimal("200.00"),
            payment_method=PaymentMethod.BANK_TRANSFER,
            paid_by=self.accountant,
            reference_number="WIRE-001",
        )
        self.assertTrue(p1.payment_number.startswith("BPAY-"))
        bill.refresh_from_db()
        self.assertEqual(bill.status, BillStatus.PARTIALLY_PAID)
        self.assertEqual(bill.paid_amount, Decimal("200.00"))
        self.assertEqual(bill.outstanding_amount, Decimal("325.00"))

        # 2. Final Payment of 325.00
        p2 = record_bill_payment(
            bill=bill,
            amount=Decimal("325.00"),
            payment_method=PaymentMethod.CASH,
            paid_by=self.accountant,
            reference_number="CASH-RECEIPT-01",
        )
        bill.refresh_from_db()
        self.assertEqual(bill.status, BillStatus.PAID)
        self.assertEqual(bill.paid_amount, Decimal("525.00"))
        self.assertEqual(bill.outstanding_amount, Decimal("0.00"))

    def test_03_overpayment_prevention(self):
        """Attempting to disburse more than the remaining outstanding balance raises a ValidationError."""
        bill = create_bill(
            vendor_name="Warehouse Landlord",
            category=BillCategory.RENT,
            amount_before_vat=Decimal("2000.00"),
            vat_rate=Decimal("0.00"),
            created_by=self.accountant,
        )
        # Outstanding is 2000.00. Attempt 2500.00
        from rest_framework.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            record_bill_payment(
                bill=bill,
                amount=Decimal("2500.00"),
                payment_method=PaymentMethod.BANK_TRANSFER,
                paid_by=self.accountant,
            )

    def test_04_mandatory_correction_1_supplier_bills_not_operating_expenses(self):
        """
        Mandatory Correction 1:
        Supplier purchase bills linked to inventory purchases must NOT be counted as operating expenses.
        No duplicate counting across PO, GRN, and Finance reports.
        """
        today = timezone.localdate()

        # 1. Supplier Purchase Bill (Inventory): 10,000 AED pre-VAT (500 VAT)
        sup_bill = create_bill(
            vendor_name="Al Jazira Poultry Farm",
            category=BillCategory.SUPPLIER_PURCHASE,
            supplier_id=self.supplier.id,
            amount_before_vat=Decimal("10000.00"),
            vat_rate=Decimal("5.00"),
            created_by=self.accountant,
            bill_date=today,
        )

        # 2. Operating Rent Bill (Expense): 1,500 AED pre-VAT
        rent_bill = create_bill(
            vendor_name="Al Quoz Real Estate",
            category=BillCategory.RENT,
            amount_before_vat=Decimal("1500.00"),
            vat_rate=Decimal("5.00"),
            created_by=self.accountant,
            bill_date=today,
        )

        # 3. Petty Operating Expense: 120.00 AED
        exp = record_expense(
            category=ExpenseCategory.FUEL,
            description="Fleet diesel",
            amount=Decimal("120.00"),
            payment_method=PaymentMethod.CASH,
            recorded_by=self.accountant,
            expense_date=today,
        )
        approve_expense(exp, self.manager)

        resp = self.client.get("/api/v1/finance/overview/?period=today", **self._auth_headers(self.accountant))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        # Operating expenses must be exactly: 1500 (rent) + 120 (petty fuel) = 1620.00 AED
        # Strictly EXCLUDES the 10,000.00 AED supplier purchase bill!
        self.assertEqual(resp.data["operating_expenses"]["total"], 1620.00)

        # Total Purchases reflects the 10,000.00 AED inventory purchase
        self.assertEqual(resp.data["purchases"]["verified_bills_cost"], 10000.00)
        self.assertEqual(resp.data["purchases"]["total_purchase_costs"], 10000.00)

    def test_05_mandatory_correction_2_isolated_customer_receivables(self):
        """
        Mandatory Correction 2:
        Customer receivables must be calculated customer by customer.
        Never offset Customer B's advance against Customer A's outstanding balance.
        """
        today = timezone.localdate()

        # Customer A has an unpaid invoice of 3,000 AED
        inv_a = Invoice.objects.create(
            invoice_number="INV-CUST-A-01",
            customer=self.customer_a,
            invoice_date=today,
            subtotal=Decimal("3000.00"),
            taxable_amount=Decimal("3000.00"),
            tax_amount=Decimal("0.00"),
            total_amount=Decimal("3000.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.accountant,
        )

        # Customer B pays an unallocated advance of 2,000 AED
        record_payment(
            customer=self.customer_b,
            amount=Decimal("2000.00"),
            payment_method=PaymentMethod.BANK_TRANSFER,
            received_by=self.accountant,
            payment_date=today,
            invoice_allocations=[],  # unallocated advance
        )

        resp = self.client.get("/api/v1/finance/overview/?period=today", **self._auth_headers(self.accountant))
        recv = resp.data["receivables"]

        # Gross AR is strictly Customer A's 3,000 AED (never reduced by Customer B's 2,000 AED advance)
        self.assertEqual(recv["gross_accounts_receivable"], 3000.00)
        # Advance liabilities is strictly Customer B's 2,000 AED
        self.assertEqual(recv["customer_advance_liabilities"], 2000.00)
        self.assertEqual(recv["debtors_count"], 1)
        self.assertEqual(recv["advances_count"], 1)

    def test_06_mandatory_correction_3_settled_bank_vs_pos_card_clearing(self):
        """
        Mandatory Correction 3:
        Separate settled bank transfers from POS card collections.
        Report unsettled POS card clearing separately.
        """
        today = timezone.localdate()

        # Settled Wire Transfer: 4,000 AED
        record_payment(
            customer=self.customer_a,
            amount=Decimal("4000.00"),
            payment_method=PaymentMethod.BANK_TRANSFER,
            received_by=self.accountant,
            payment_date=today,
        )

        # POS Card Collection: 2,500 AED
        record_payment(
            customer=self.customer_b,
            amount=Decimal("2500.00"),
            payment_method=PaymentMethod.CARD,
            received_by=self.accountant,
            payment_date=today,
        )

        resp = self.client.get("/api/v1/finance/overview/?period=today", **self._auth_headers(self.accountant))
        custody = resp.data["custody"]

        # Bank balance includes only settled bank transfers
        self.assertEqual(custody["settled_bank_balance"], 4000.00)
        # Card clearing tracks POS merchant clearing balance separately
        self.assertEqual(custody["pos_card_clearing"], 2500.00)

    def test_07_mandatory_correction_4_verified_vat_vs_unbilled_grn_vat(self):
        """
        Mandatory Correction 4:
        Separate verified supplier tax invoice VAT from estimated VAT on unbilled GRNs.
        Explicitly disclaim official FTA VAT return.
        """
        today = timezone.localdate()

        # Sales Output VAT = 50.00 AED
        Invoice.objects.create(
            invoice_number="INV-VAT-TEST",
            customer=self.customer_a,
            invoice_date=today,
            subtotal=Decimal("1000.00"),
            taxable_amount=Decimal("1000.00"),
            tax_amount=Decimal("50.00"),
            total_amount=Decimal("1050.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.accountant,
        )

        # Verified Supplier Tax Invoice: 600.00 AED net, 30.00 AED VAT
        create_bill(
            vendor_name="Al Jazira Poultry",
            category=BillCategory.SUPPLIER_PURCHASE,
            supplier_id=self.supplier.id,
            amount_before_vat=Decimal("600.00"),
            vat_rate=Decimal("5.00"),
            created_by=self.accountant,
            bill_date=today,
        )

        resp = self.client.get("/api/v1/finance/overview/?period=today", **self._auth_headers(self.accountant))
        vat = resp.data["vat"]

        self.assertEqual(vat["output_vat"], 50.00)
        self.assertEqual(vat["verified_supplier_input_vat"], 30.00)
        self.assertEqual(vat["verified_net_vat_payable"], 20.00)  # 50 - 30
        self.assertIn("Operational Tax Estimate", vat["disclaimer"])
        self.assertIn("Not an official FTA VAT return", vat["disclaimer"])

    def test_08_damaged_stock_write_off(self):
        """Egg breakage and damage quarantined during the period is deducted from operating profit."""
        today = timezone.localdate()

        # Direct sale of 50 trays (1500 eggs) at 20.00 AED = 1000.00 AED (cost 12.00 = 600.00)
        inv = Invoice.objects.create(
            invoice_number="INV-DMG-01",
            customer=self.customer_a,
            invoice_date=today,
            subtotal=Decimal("1000.00"),
            taxable_amount=Decimal("1000.00"),
            tax_amount=Decimal("0.00"),
            total_amount=Decimal("1000.00"),
            status=InvoiceStatus.ISSUED,
            created_by=self.accountant,
        )
        InvoiceItem.objects.create(
            invoice=inv,
            product=self.product,
            product_name=self.product.name,
            product_code=self.product.product_code,
            packaging_unit=self.packaging_unit,
            packaging_unit_name=self.packaging_unit.name,
            quantity=50,
            base_quantity=1500,
            unit_price=Decimal("20.00"),
            cost_price=Decimal("12.00"),
            taxable_amount=Decimal("1000.00"),
            tax_rate=Decimal("0.00"),
            tax_amount=Decimal("0.00"),
            line_total=Decimal("1000.00"),
        )
        # Revenue 1000, COGS 600 -> Gross Profit = 400.00

        # Record egg breakage: 100 eggs damaged in warehouse
        loc = StockLocation.objects.filter(warehouse=self.warehouse).first()
        if not loc:
            loc = StockLocation.objects.create(
                name="Central Storage Floor",
                warehouse=self.warehouse,
                location_type=StockLocationType.WAREHOUSE,
            )
        DamageRecord.objects.create(
            product=self.product,
            location=loc,
            packaging_unit=self.packaging_unit,
            quantity=100,
            base_quantity=3000,
            reason="Cracked during sorting",
            reported_by=self.warehouse_user,
        )

        resp = self.client.get("/api/v1/finance/overview/?period=today", **self._auth_headers(self.accountant))
        profit = resp.data["profitability"]

        self.assertEqual(profit["gross_profit"], 400.00)
        self.assertGreater(profit["damaged_stock_write_off"], 0.0)
        self.assertEqual(profit["eggs_damaged_count"], 3000)
        # Operating profit = Gross profit (400) - damage write-off
        expected_operating_profit = round(400.00 - profit["damaged_stock_write_off"], 2)
        self.assertEqual(profit["estimated_operating_profit"], expected_operating_profit)

    def test_09_rbac_permissions_bills_and_finance(self):
        """
        RBAC:
          - OWNER & ACCOUNTANT have full management of bills & executive financial access.
          - MANAGER has read-only access to bills, and gets operational tier (confidential profit/bank stripped).
          - SALESMAN & WAREHOUSE receive 403 Forbidden on bills and finance overview.
        """
        url_bills = "/api/v1/bills/"
        url_finance = "/api/v1/finance/overview/"

        # 1. Salesman & Warehouse blocked (403)
        r_sm_bills = self.client.get(url_bills, **self._auth_headers(self.salesman))
        self.assertEqual(r_sm_bills.status_code, status.HTTP_403_FORBIDDEN)
        r_wh_bills = self.client.get(url_bills, **self._auth_headers(self.warehouse_user))
        self.assertEqual(r_wh_bills.status_code, status.HTTP_403_FORBIDDEN)

        # 2. Manager has GET (200), but POST is blocked (403)
        r_mgr_get = self.client.get(url_bills, **self._auth_headers(self.manager))
        self.assertEqual(r_mgr_get.status_code, status.HTTP_200_OK)
        r_mgr_post = self.client.post(
            url_bills,
            {"vendor_name": "Test", "category": "FUEL", "amount_before_vat": "100.00"},
            format="json",
            **self._auth_headers(self.manager),
        )
        self.assertEqual(r_mgr_post.status_code, status.HTTP_403_FORBIDDEN)

        # 3. Manager finance overview is OPERATIONAL tier (bank & profit stripped)
        r_mgr_fin = self.client.get(url_finance, **self._auth_headers(self.manager))
        self.assertEqual(r_mgr_fin.status_code, status.HTTP_200_OK)
        self.assertEqual(r_mgr_fin.data["role_tier"], "OPERATIONAL")
        self.assertIsNone(r_mgr_fin.data["bank_balance"]["operating_bank_balance"])
        self.assertIn("notice", r_mgr_fin.data["profitability"])

        # 4. Accountant has full access: POST bill and GET summary
        r_acc_post = self.client.post(
            url_bills,
            {"vendor_name": "ADNOC Fuel", "category": "FUEL", "amount_before_vat": "300.00"},
            format="json",
            **self._auth_headers(self.accountant),
        )
        self.assertEqual(r_acc_post.status_code, status.HTTP_201_CREATED)
        bill_id = r_acc_post.data["id"]

        # Pay action
        r_pay = self.client.post(
            f"/api/v1/bills/{bill_id}/pay/",
            {"amount": "315.00", "payment_method": "BANK_TRANSFER"},
            format="json",
            **self._auth_headers(self.accountant),
        )
        self.assertEqual(r_pay.status_code, status.HTTP_201_CREATED)

    def test_10_bills_summary_api(self):
        """Bills summary endpoint returns correct aggregate counts and amounts."""
        create_bill(
            vendor_name="ADNOC",
            category=BillCategory.FUEL,
            amount_before_vat=Decimal("200.00"),
            vat_rate=Decimal("5.00"),
            created_by=self.accountant,
        )
        resp = self.client.get("/api/v1/bills/summary/", **self._auth_headers(self.accountant))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("total_count", resp.data)
        self.assertIn("total_amount", resp.data)
        self.assertIn("total_paid", resp.data)
        self.assertIn("total_outstanding", resp.data)
        self.assertIn("overdue_count", resp.data)

    def test_11_create_bill_multipart_without_attachment(self):
        """Creating a bill using multipart/form-data without an attachment succeeds with 201 Created."""
        url_bills = "/api/v1/bills/"
        data = {
            "vendor_name": "Al Quoz Fleet Maintenance",
            "category": "MAINTENANCE",
            "amount_before_vat": "800.00",
            "vat_rate": "5.00",
            "supplier_id": "",
            "due_date": "",
            "description": "Oil change for delivery van 3",
            "notes": "Regular service",
        }
        resp = self.client.post(
            url_bills,
            data,
            format="multipart",
            **self._auth_headers(self.accountant),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["vendor_name"], "Al Quoz Fleet Maintenance")
        self.assertEqual(Decimal(str(resp.data["amount_before_vat"])), Decimal("800.00"))
        self.assertEqual(Decimal(str(resp.data["vat_amount"])), Decimal("40.00"))
        self.assertEqual(Decimal(str(resp.data["total_amount"])), Decimal("840.00"))
        self.assertIsNone(resp.data["attachment"])

    def test_12_create_bill_multipart_with_pdf_attachment(self):
        """Creating a bill with a PDF attachment via multipart/form-data parses correctly and saves file."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        url_bills = "/api/v1/bills/"
        pdf_file = SimpleUploadedFile(
            "supplier_tax_invoice.pdf",
            b"%PDF-1.4 test invoice content for audit",
            content_type="application/pdf",
        )
        data = {
            "vendor_name": "Emirates Gas",
            "category": "UTILITIES",
            "amount_before_vat": "1200.00",
            "vat_rate": "5.00",
            "vendor_trn": "100234567800003",
            "description": "Forklift LPG refilling",
            "attachment": pdf_file,
        }
        resp = self.client.post(
            url_bills,
            data,
            format="multipart",
            **self._auth_headers(self.accountant),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["vendor_name"], "Emirates Gas")
        self.assertEqual(Decimal(str(resp.data["total_amount"])), Decimal("1260.00"))
        self.assertIsNotNone(resp.data["attachment"])
        self.assertIn("supplier_tax_invoice", resp.data["attachment"])

        # Clean up uploaded file from storage
        bill = Bill.objects.get(id=resp.data["id"])
        if bill.attachment:
            bill.attachment.delete(save=False)

    def test_13_create_bill_multipart_with_image_attachment(self):
        """Creating a bill with an image attachment (PNG/JPEG) via multipart/form-data succeeds."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        url_bills = "/api/v1/bills/"
        png_file = SimpleUploadedFile(
            "receipt_scan.png",
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR dummy image bytes",
            content_type="image/png",
        )
        data = {
            "vendor_name": "Super Fast Printing Press",
            "category": "PACKAGING",
            "amount_before_vat": "450.00",
            "vat_rate": "5.00",
            "description": "Branded egg carton labels",
            "attachment": png_file,
        }
        resp = self.client.post(
            url_bills,
            data,
            format="multipart",
            **self._auth_headers(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["vendor_name"], "Super Fast Printing Press")
        self.assertIsNotNone(resp.data["attachment"])
        self.assertIn("receipt_scan", resp.data["attachment"])

        # Clean up uploaded file from storage
        bill = Bill.objects.get(id=resp.data["id"])
        if bill.attachment:
            bill.attachment.delete(save=False)

    def test_14_update_bill_patch(self):
        """Updating an existing bill via PATCH supports both JSON and multipart updates."""
        bill = create_bill(
            vendor_name="Al Quoz Real Estate",
            category=BillCategory.RENT,
            amount_before_vat=Decimal("5000.00"),
            vat_rate=Decimal("5.00"),
            created_by=self.accountant,
        )
        url = f"/api/v1/bills/{bill.id}/"

        # 1. JSON PATCH update
        resp_json = self.client.patch(
            url,
            {"notes": "Annual lease contract updated", "description": "Warehouse rent block B"},
            format="json",
            **self._auth_headers(self.accountant),
        )
        self.assertEqual(resp_json.status_code, status.HTTP_200_OK)
        bill.refresh_from_db()
        self.assertEqual(bill.notes, "Annual lease contract updated")
        self.assertEqual(bill.description, "Warehouse rent block B")

        # 2. Multipart PATCH update (e.g. adding attachment later)
        from django.core.files.uploadedfile import SimpleUploadedFile
        doc_file = SimpleUploadedFile(
            "lease_agreement.pdf",
            b"%PDF-1.4 lease agreement copy",
            content_type="application/pdf",
        )
        resp_mp = self.client.patch(
            url,
            {"attachment": doc_file, "vendor_trn": "100987654300003"},
            format="multipart",
            **self._auth_headers(self.accountant),
        )
        self.assertEqual(resp_mp.status_code, status.HTTP_200_OK)
        bill.refresh_from_db()
        self.assertEqual(bill.vendor_trn, "100987654300003")
        self.assertIsNotNone(bill.attachment)
        if bill.attachment:
            bill.attachment.delete(save=False)

    def test_15_create_bill_validation_errors(self):
        """Validation errors on invalid amount, empty vendor, or invalid category are properly reported."""
        url_bills = "/api/v1/bills/"

        # 1. Negative amount
        r1 = self.client.post(
            url_bills,
            {"vendor_name": "Test", "category": "FUEL", "amount_before_vat": "-50.00"},
            format="multipart",
            **self._auth_headers(self.accountant),
        )
        self.assertEqual(r1.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Empty vendor and no supplier
        r2 = self.client.post(
            url_bills,
            {"vendor_name": "   ", "category": "FUEL", "amount_before_vat": "100.00"},
            format="multipart",
            **self._auth_headers(self.accountant),
        )
        self.assertEqual(r2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_16_purchase_order_pdf_download(self):
        """Purchase Order PDF endpoint generates valid A4 PDF with Content-Disposition attachment."""
        po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=[
                {
                    "product_id": str(self.product.id),
                    "packaging_unit_id": str(self.packaging_unit.id),
                    "quantity": 100,
                    "unit_price": "12.00",
                    "discount": "50.00",
                    "vat_rate": "5.00",
                }
            ],
            created_by=self.accountant,
            discount=Decimal("20.00"),
            vat_rate=Decimal("5.00"),
            notes="Please maintain cold-chain storage at 15-18 C during transit.",
        )

        url = f"/api/v1/purchases/{po.id}/pdf/"
        resp = self.client.get(url, **self._auth_headers(self.accountant))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        self.assertIn("attachment", resp["Content-Disposition"])
        self.assertIn(f"{po.po_number}.pdf", resp["Content-Disposition"])
        self.assertTrue(resp.content.startswith(b"%PDF-"))
        self.assertGreater(len(resp.content), 2000)

    def test_17_purchase_order_pdf_multi_item_and_permissions(self):
        """Large multi-item Purchase Orders paginate correctly; Salesmen are blocked (403)."""
        # Create a large order with 15 items to test table continuation and multi-page pagination
        p2 = Product.objects.create(
            name="Fresh Brown Eggs Large",
            product_code="PRD-TEST-BROWN-01",
            egg_type=EggType.BROWN,
            size=EggSize.LARGE,
            brand="Jadeed Al Jazeera",
        )
        items_data = []
        for i in range(15):
            prod = self.product if i % 2 == 0 else p2
            items_data.append({
                "product_id": str(prod.id),
                "packaging_unit_id": str(self.packaging_unit.id),
                "quantity": 20 + i,
                "unit_price": "14.50",
                "discount": "0.00",
                "vat_rate": "5.00",
            })

        large_po = create_purchase_order(
            supplier_id=self.supplier.id,
            warehouse_id=self.warehouse.id,
            items_data=items_data,
            created_by=self.accountant,
            notes="Multi-item large egg shipment contract.",
        )

        url = f"/api/v1/purchases/{large_po.id}/pdf/"

        # 1. Owner can download large PO PDF
        resp_owner = self.client.get(url, **self._auth_headers(self.owner))
        self.assertEqual(resp_owner.status_code, status.HTTP_200_OK)
        self.assertTrue(resp_owner.content.startswith(b"%PDF-"))
        self.assertGreater(len(resp_owner.content), 5000)

        # 2. Salesman is strictly forbidden (403)
        resp_salesman = self.client.get(url, **self._auth_headers(self.salesman))
        self.assertEqual(resp_salesman.status_code, status.HTTP_403_FORBIDDEN)

    def test_18_bill_pdf_download_and_permissions(self):
        """Supplier/Vendor Bill PDF generates valid A4 document with payment history; permissions enforced."""
        bill = create_bill(
            vendor_name="Al Jazira Poultry Farm",
            category=BillCategory.SUPPLIER_PURCHASE,
            supplier_id=self.supplier.id,
            vendor_trn="100999888777003",
            amount_before_vat=Decimal("4000.00"),
            vat_rate=Decimal("5.00"),
            created_by=self.accountant,
            description="500 egg cartons delivery payment",
            notes="Payment schedule as per contract.",
        )

        # Record a partial payment
        record_bill_payment(
            bill=bill,
            amount=Decimal("1500.00"),
            payment_method=PaymentMethod.BANK_TRANSFER,
            paid_by=self.accountant,
            reference_number="WT-987654",
        )

        url = f"/api/v1/bills/{bill.id}/pdf/"

        # 1. Accountant can download bill PDF
        resp_acc = self.client.get(url, **self._auth_headers(self.accountant))
        self.assertEqual(resp_acc.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_acc["Content-Type"], "application/pdf")
        self.assertIn("attachment", resp_acc["Content-Disposition"])
        self.assertIn(f"{bill.bill_number}.pdf", resp_acc["Content-Disposition"])
        self.assertTrue(resp_acc.content.startswith(b"%PDF-"))
        self.assertGreater(len(resp_acc.content), 2000)

        # 2. Salesman receives 403 Forbidden
        resp_sm = self.client.get(url, **self._auth_headers(self.salesman))
        self.assertEqual(resp_sm.status_code, status.HTTP_403_FORBIDDEN)

    def test_19_bill_attachment_download(self):
        """Original physical supplier tax invoice attachment download endpoint functions correctly."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        pdf_file = SimpleUploadedFile(
            "original_invoice_scan.pdf",
            b"%PDF-1.4 raw scan bytes for verification",
            content_type="application/pdf",
        )
        bill = create_bill(
            vendor_name="DEWA Electricity & Water",
            category=BillCategory.UTILITIES,
            amount_before_vat=Decimal("600.00"),
            created_by=self.accountant,
            attachment=pdf_file,
        )

        url = f"/api/v1/bills/{bill.id}/attachment/"

        # 1. Download existing attachment
        resp = self.client.get(url, **self._auth_headers(self.accountant))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("attachment", resp["Content-Disposition"])
        self.assertIn("original_invoice_scan", resp["Content-Disposition"])
        self.assertEqual(resp.getvalue(), b"%PDF-1.4 raw scan bytes for verification")

        # Clean up storage
        if bill.attachment:
            bill.attachment.delete(save=False)

        # 2. Bill without attachment returns 404
        bill_no_att = create_bill(
            vendor_name="Adnoc",
            category=BillCategory.FUEL,
            amount_before_vat=Decimal("200.00"),
            created_by=self.accountant,
        )
        r_404 = self.client.get(f"/api/v1/bills/{bill_no_att.id}/attachment/", **self._auth_headers(self.accountant))
        self.assertEqual(r_404.status_code, status.HTTP_404_NOT_FOUND)


# ===========================================================================
# Phase 2: Backend Security and Sales Reliability Tests
# ===========================================================================
class Phase2BackendSecurityAndReliabilityTests(TestCase):
    """
    Comprehensive verification for Phase 2:
      1. Salesman cannot retrieve purchase costs.
      2. Salesman cannot retrieve central warehouse stock.
      3. Salesman can still view own van stock.
      4. Salesman cannot view another salesman's stock.
      5. Duplicate direct-sale requests create only one sale.
      6. Duplicate requests do not deduct stock twice.
      7. Insufficient stock cannot create a sale.
      8. Concurrent sales cannot create negative stock.
      9. Owner and manager permissions continue working.
      10. Cash handover discrepancy preserves status and audit trail.
    """

    def setUp(self):
        self.client = APIClient()

        # Users
        self.owner = User.objects.create_user(
            email="owner_p2@testjadeed.ae",
            password="StrongPassword123!",
            role=UserRole.OWNER,
            first_name="Owner",
            last_name="Test",
        )
        self.manager = User.objects.create_user(
            email="manager_p2@testjadeed.ae",
            password="StrongPassword123!",
            role=UserRole.MANAGER,
            first_name="Manager",
            last_name="Test",
        )
        self.accountant = User.objects.create_user(
            email="accountant_p2@testjadeed.ae",
            password="StrongPassword123!",
            role=UserRole.ACCOUNTANT,
            first_name="Accountant",
            last_name="Test",
        )
        self.warehouse_user = User.objects.create_user(
            email="warehouse_p2@testjadeed.ae",
            password="StrongPassword123!",
            role=UserRole.WAREHOUSE,
            first_name="Warehouse",
            last_name="Staff",
        )
        self.salesman_1 = User.objects.create_user(
            email="salesman1_p2@testjadeed.ae",
            password="StrongPassword123!",
            role=UserRole.SALESMAN,
            first_name="Tariq",
            last_name="Salesman",
        )
        self.salesman_2 = User.objects.create_user(
            email="salesman2_p2@testjadeed.ae",
            password="StrongPassword123!",
            role=UserRole.SALESMAN,
            first_name="Bilal",
            last_name="Salesman",
        )

        # Facility & Catalog
        self.warehouse = Warehouse.objects.create(
            name="Al Aweer Central Phase 2 Depot",
            location="Al Aweer, Dubai",
        )
        self.wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        self.sm1_loc = StockLocation.get_salesman_location(self.salesman_1)
        self.sm2_loc = StockLocation.get_salesman_location(self.salesman_2)

        self.unit_carton = PackagingUnit.objects.create(
            name=PackagingUnitType.CARTON,
            eggs_per_unit=360,
        )
        self.unit_tray = PackagingUnit.objects.create(
            name=PackagingUnitType.TRAY,
            eggs_per_unit=30,
        )

        self.product = Product.objects.create(
            name="Phase 2 Fresh White Large Eggs",
            product_code="PRD-P2-001",
            egg_type=EggType.WHITE,
            size=EggSize.LARGE,
        )

        self.price_carton = ProductPrice.objects.create(
            product=self.product,
            packaging_unit=self.unit_carton,
            selling_price=Decimal("180.00"),
            purchase_price=Decimal("130.00"),
            effective_from=timezone.localdate(),
            is_active=True,
        )

        self.customer = Customer.objects.create(
            customer_code="CUST-P2-001",
            name="Supermarket Al Barsha",
            customer_type=CustomerType.SUPERMARKET,
            assigned_salesman=self.salesman_1,
            credit_limit=Decimal("10000.00"),
            is_active=True,
        )

    def _auth(self, user):
        token = str(AccessToken.for_user(user))
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_01_salesman_cannot_retrieve_purchase_cost(self):
        """1. Salesman cannot retrieve purchase cost fields through products or price endpoints."""
        # A. Product detail endpoint as salesman
        resp = self.client.get(f"/api/v1/products/{self.product.id}/", **self._auth(self.salesman_1))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertNotIn("purchase_price", resp.data)
        self.assertNotIn("default_purchase_price", resp.data)
        self.assertTrue(len(resp.data["prices"]) > 0)
        for p in resp.data["prices"]:
            self.assertNotIn("purchase_price", p)
            self.assertNotIn("default_purchase_price", p)
            # Selling price is preserved
            self.assertEqual(Decimal(str(p["selling_price"])), Decimal("180.00"))

        # B. Product list endpoint as salesman
        resp_list = self.client.get("/api/v1/products/", **self._auth(self.salesman_1))
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)
        results = resp_list.data.get("results", resp_list.data) if isinstance(resp_list.data, dict) else resp_list.data
        for prod in results:
            self.assertNotIn("purchase_price", prod)
            for p in prod.get("prices", []):
                self.assertNotIn("purchase_price", p)

        # C. Product Price matrix list & detail as salesman
        resp_price = self.client.get(f"/api/v1/product-prices/{self.price_carton.id}/", **self._auth(self.salesman_1))
        self.assertEqual(resp_price.status_code, status.HTTP_200_OK)
        self.assertNotIn("purchase_price", resp_price.data)
        self.assertEqual(Decimal(str(resp_price.data["selling_price"])), Decimal("180.00"))

        # D. Office roles (Owner, Manager, Accountant) CAN view purchase costs
        for office_user in [self.owner, self.manager, self.accountant]:
            r_office = self.client.get(f"/api/v1/products/{self.product.id}/", **self._auth(office_user))
            self.assertEqual(r_office.status_code, status.HTTP_200_OK)
            self.assertEqual(Decimal(str(r_office.data["prices"][0]["purchase_price"])), Decimal("130.00"))

            r_price_office = self.client.get(f"/api/v1/product-prices/{self.price_carton.id}/", **self._auth(office_user))
            self.assertEqual(r_price_office.status_code, status.HTTP_200_OK)
            self.assertEqual(Decimal(str(r_price_office.data["purchase_price"])), Decimal("130.00"))

    def test_02_salesman_cannot_retrieve_central_warehouse_stock(self):
        """2. Salesman is strictly forbidden (403) from accessing warehouse stock balances and summaries."""
        forbidden_endpoints = [
            "/api/v1/inventory/balances/warehouse/",
            "/api/v1/inventory/summary/",
            "/api/v1/inventory/low-stock/",
            "/api/v1/batches/",
        ]
        for url in forbidden_endpoints:
            resp = self.client.get(url, **self._auth(self.salesman_1))
            self.assertEqual(
                resp.status_code,
                status.HTTP_403_FORBIDDEN,
                f"Salesman was not blocked from {url} (returned {resp.status_code})"
            )

        # Authorized roles can view warehouse stock
        for auth_user in [self.owner, self.manager, self.warehouse_user, self.accountant]:
            r_wh = self.client.get("/api/v1/inventory/balances/warehouse/", **self._auth(auth_user))
            self.assertEqual(r_wh.status_code, status.HTTP_200_OK)

    def test_03_salesman_can_view_own_van_stock(self):
        """3. Salesman can view their own van stock."""
        # Receive stock into warehouse and transfer 2 cartons (720 eggs) to salesman 1
        receive_stock(
            product=self.product,
            warehouse=self.warehouse,
            quantity=10,
            packaging_unit=self.unit_carton,
            batch_number="BAT-P2-001",
            received_date=timezone.localdate(),
            expiry_date=timezone.localdate() + timedelta(days=30),
            created_by=self.warehouse_user,
        )
        transfer_to_salesman(
            salesman_user=self.salesman_1,
            warehouse=self.warehouse,
            product=self.product,
            quantity=2,
            packaging_unit=self.unit_carton,
            created_by=self.warehouse_user,
        )

        resp = self.client.get("/api/v1/inventory/balances/salesman/", **self._auth(self.salesman_1))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        van_items = [i for i in resp.data if i["product_id"] == str(self.product.id)]
        self.assertEqual(len(van_items), 1)
        self.assertEqual(van_items[0]["balance_eggs"], 720)
        self.assertEqual(van_items[0]["cartons"], 2)

    def test_04_salesman_cannot_view_another_salesmans_stock(self):
        """4. Salesman cannot view another salesman's stock even if salesman_id query param is supplied."""
        # Give salesman 2 stock (3 cartons = 1080 eggs)
        receive_stock(
            product=self.product,
            warehouse=self.warehouse,
            quantity=10,
            packaging_unit=self.unit_carton,
            batch_number="BAT-P2-002",
            received_date=timezone.localdate(),
            expiry_date=timezone.localdate() + timedelta(days=30),
            created_by=self.warehouse_user,
        )
        transfer_to_salesman(
            salesman_user=self.salesman_2,
            warehouse=self.warehouse,
            product=self.product,
            quantity=3,
            packaging_unit=self.unit_carton,
            created_by=self.warehouse_user,
        )

        # Salesman 1 attempts to query salesman 2's balance
        resp = self.client.get(
            f"/api/v1/inventory/balances/salesman/?salesman_id={self.salesman_2.id}",
            **self._auth(self.salesman_1)
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # Result must only contain salesman 1's records
        for item in resp.data:
            self.assertEqual(item["salesman_id"], self.salesman_1.id)
            self.assertNotEqual(item["salesman_id"], self.salesman_2.id)

    def test_05_duplicate_direct_sale_requests_create_only_one_sale(self):
        """5. Duplicate direct-sale requests with the same idempotency key create only one sale."""
        # Seed 5 cartons to salesman 1
        receive_stock(
            product=self.product,
            warehouse=self.warehouse,
            quantity=10,
            packaging_unit=self.unit_carton,
            batch_number="BAT-P2-003",
            received_date=timezone.localdate(),
            expiry_date=timezone.localdate() + timedelta(days=30),
            created_by=self.warehouse_user,
        )
        transfer_to_salesman(
            salesman_user=self.salesman_1,
            warehouse=self.warehouse,
            product=self.product,
            quantity=5,
            packaging_unit=self.unit_carton,
            created_by=self.warehouse_user,
        )

        idempotency_key = "P2-TEST-IDEMP-001"
        payload = {
            "customer_id": str(self.customer.id),
            "idempotency_key": idempotency_key,
            "notes": "Direct van delivery order",
            "items": [
                {
                    "product_id": str(self.product.id),
                    "packaging_unit_id": str(self.unit_carton.id),
                    "quantity": 2,
                    "unit_price": "180.00",
                    "discount": "0.00",
                    "tax_rate": "5.00",
                }
            ],
        }

        # Request 1
        r1 = self.client.post("/api/v1/sales/direct/", payload, format="json", **self._auth(self.salesman_1))
        self.assertIn(r1.status_code, [status.HTTP_201_CREATED, status.HTTP_200_OK])
        order_1_id = r1.data["order"]["id"]
        inv_1_id = r1.data["invoice"]["id"]

        # Request 2 (Duplicate / Retry)
        r2 = self.client.post("/api/v1/sales/direct/", payload, format="json", **self._auth(self.salesman_1))
        self.assertIn(r2.status_code, [status.HTTP_201_CREATED, status.HTTP_200_OK])
        order_2_id = r2.data["order"]["id"]
        inv_2_id = r2.data["invoice"]["id"]

        # Exact same order and invoice returned
        self.assertEqual(order_1_id, order_2_id)
        self.assertEqual(inv_1_id, inv_2_id)

        # Database verification: only 1 sales order and 1 invoice exist
        self.assertEqual(SalesOrder.objects.filter(idempotency_key=idempotency_key).count(), 1)
        self.assertEqual(Invoice.objects.filter(sales_order__idempotency_key=idempotency_key).count(), 1)
        self.assertEqual(Delivery.objects.filter(order__idempotency_key=idempotency_key).count(), 1)

    def test_06_duplicate_requests_do_not_deduct_stock_twice(self):
        """6. Retrying the same direct sale request does not deduct physical van stock a second time."""
        # Salesman 1 starts with exactly 2 cartons (720 eggs)
        receive_stock(
            product=self.product,
            warehouse=self.warehouse,
            quantity=10,
            packaging_unit=self.unit_carton,
            batch_number="BAT-P2-004",
            received_date=timezone.localdate(),
            expiry_date=timezone.localdate() + timedelta(days=30),
            created_by=self.warehouse_user,
        )
        transfer_to_salesman(
            salesman_user=self.salesman_1,
            warehouse=self.warehouse,
            product=self.product,
            quantity=2,
            packaging_unit=self.unit_carton,
            created_by=self.warehouse_user,
        )
        self.assertEqual(get_location_balance(self.sm1_loc, self.product), 720)

        idempotency_key = "P2-TEST-IDEMP-002"
        payload = {
            "customer_id": str(self.customer.id),
            "idempotency_key": idempotency_key,
            "items": [
                {
                    "product_id": str(self.product.id),
                    "packaging_unit_id": str(self.unit_carton.id),
                    "quantity": 1,
                    "unit_price": "180.00",
                }
            ],
        }

        # Request 1: Sells 1 carton (360 eggs) -> Van balance becomes 360
        r1 = self.client.post("/api/v1/sales/direct/", payload, format="json", **self._auth(self.salesman_1))
        self.assertIn(r1.status_code, [status.HTTP_201_CREATED, status.HTTP_200_OK])
        self.assertEqual(get_location_balance(self.sm1_loc, self.product), 360)

        # Request 2: Duplicate retry with same idempotency key
        r2 = self.client.post("/api/v1/sales/direct/", payload, format="json", **self._auth(self.salesman_1))
        self.assertIn(r2.status_code, [status.HTTP_201_CREATED, status.HTTP_200_OK])

        # Van stock must remain 360 (NOT deducted again to 0)
        self.assertEqual(get_location_balance(self.sm1_loc, self.product), 360)
        # Movements for this customer and sale: exactly 1 sale movement
        movements = StockMovement.objects.filter(
            source_location=self.sm1_loc,
            movement_type=MovementType.SALE,
        )
        self.assertEqual(movements.count(), 1)

    def test_07_insufficient_stock_cannot_create_a_sale(self):
        """7. Direct sale request requesting more stock than available fails with 400 and creates no records."""
        # Salesman 1 has 1 carton (360 eggs) on van
        receive_stock(
            product=self.product,
            warehouse=self.warehouse,
            quantity=5,
            packaging_unit=self.unit_carton,
            batch_number="BAT-P2-005",
            received_date=timezone.localdate(),
            expiry_date=timezone.localdate() + timedelta(days=30),
            created_by=self.warehouse_user,
        )
        transfer_to_salesman(
            salesman_user=self.salesman_1,
            warehouse=self.warehouse,
            product=self.product,
            quantity=1,
            packaging_unit=self.unit_carton,
            created_by=self.warehouse_user,
        )
        self.assertEqual(get_location_balance(self.sm1_loc, self.product), 360)

        initial_orders = SalesOrder.objects.count()
        initial_invoices = Invoice.objects.count()

        # Attempt to sell 5 cartons (1800 eggs) when only 1 carton (360 eggs) is available
        payload = {
            "customer_id": str(self.customer.id),
            "idempotency_key": "P2-FAIL-KEY-001",
            "items": [
                {
                    "product_id": str(self.product.id),
                    "packaging_unit_id": str(self.unit_carton.id),
                    "quantity": 5,
                    "unit_price": "180.00",
                }
            ],
        }

        resp = self.client.post("/api/v1/sales/direct/", payload, format="json", **self._auth(self.salesman_1))
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Insufficient stock on van", str(resp.data))

        # Stock is unchanged and no orders/invoices created
        self.assertEqual(get_location_balance(self.sm1_loc, self.product), 360)
        self.assertEqual(SalesOrder.objects.count(), initial_orders)
        self.assertEqual(Invoice.objects.count(), initial_invoices)

    def test_08_concurrent_sales_cannot_create_negative_stock(self):
        """8. Consecutive / concurrent sales that would exceed van stock are rejected, preventing negative stock."""
        # Salesman has exactly 1 carton (360 eggs)
        receive_stock(
            product=self.product,
            warehouse=self.warehouse,
            quantity=5,
            packaging_unit=self.unit_carton,
            batch_number="BAT-P2-006",
            received_date=timezone.localdate(),
            expiry_date=timezone.localdate() + timedelta(days=30),
            created_by=self.warehouse_user,
        )
        transfer_to_salesman(
            salesman_user=self.salesman_1,
            warehouse=self.warehouse,
            product=self.product,
            quantity=1,
            packaging_unit=self.unit_carton,
            created_by=self.warehouse_user,
        )
        self.assertEqual(get_location_balance(self.sm1_loc, self.product), 360)

        # First sale of 1 carton
        order1, del1, inv1 = create_direct_sale(
            customer=self.customer,
            salesman=self.salesman_1,
            items_data=[
                {"product_id": str(self.product.id), "packaging_unit_id": str(self.unit_carton.id), "quantity": 1}
            ],
            created_by=self.salesman_1,
            idempotency_key="P2-CONCUR-SALE-1",
        )
        self.assertIsNotNone(order1)
        self.assertEqual(get_location_balance(self.sm1_loc, self.product), 0)

        # Second simultaneous/consecutive sale attempt for 1 carton must raise ValidationError
        with self.assertRaises(DRFValidationError) as ctx:
            create_direct_sale(
                customer=self.customer,
                salesman=self.salesman_1,
                items_data=[
                    {"product_id": str(self.product.id), "packaging_unit_id": str(self.unit_carton.id), "quantity": 1}
                ],
                created_by=self.salesman_1,
                idempotency_key="P2-CONCUR-SALE-2",
            )
        self.assertIn("Insufficient stock on van", str(ctx.exception))

        # Ledger balance must never drop below 0
        final_balance = get_location_balance(self.sm1_loc, self.product)
        self.assertEqual(final_balance, 0)
        self.assertGreaterEqual(final_balance, 0)

    def test_09_owner_and_manager_permissions_continue_working(self):
        """9. Owner and Manager retain full access to warehouse stock, catalog costs, and sales creation."""
        for admin_user in [self.owner, self.manager]:
            # View warehouse balances
            r_wh = self.client.get("/api/v1/inventory/balances/warehouse/", **self._auth(admin_user))
            self.assertEqual(r_wh.status_code, status.HTTP_200_OK)

            # View inventory summary
            r_sum = self.client.get("/api/v1/inventory/summary/", **self._auth(admin_user))
            self.assertEqual(r_sum.status_code, status.HTTP_200_OK)

            # View purchase prices
            r_prod = self.client.get(f"/api/v1/products/{self.product.id}/", **self._auth(admin_user))
            self.assertEqual(r_prod.status_code, status.HTTP_200_OK)
            self.assertIn("purchase_price", r_prod.data["prices"][0])

    def test_10_cash_handover_discrepancy_preserves_status_and_audit_trail(self):
        """10. Confirming a cash handover with a shortage preserves DISCREPANCY status and records manager audit notes."""
        # Record a cash payment of 500 AED collected by salesman 1
        pay = record_payment(
            customer=self.customer,
            amount=Decimal("500.00"),
            payment_method=PaymentMethod.CASH,
            received_by=self.salesman_1,
        )

        # Salesman hands over 450 AED (shortage of 50 AED)
        handover = create_cash_handover(
            salesman=self.salesman_1,
            payment_ids=[str(pay.id)],
            actual_cash=Decimal("450.00"),
            notes="Salesman route cash handover with coin shortage",
        )
        self.assertEqual(handover.expected_cash, Decimal("500.00"))
        self.assertEqual(handover.actual_cash, Decimal("450.00"))
        self.assertEqual(handover.difference, Decimal("-50.00"))
        self.assertEqual(handover.status, CashHandoverStatus.DISCREPANCY)
        self.assertIsNone(handover.received_by)

        # Manager confirms handover via API endpoint
        resp = self.client.post(
            f"/api/v1/cash-handovers/{handover.id}/confirm/",
            {"notes": "Verified in vault, 50 AED shortage to be reconciled tomorrow."},
            format="json",
            **self._auth(self.manager),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        handover.refresh_from_db()
        # DISCREPANCY status is strictly preserved (never overwritten to CONFIRMED)
        self.assertEqual(handover.status, CashHandoverStatus.DISCREPANCY)
        self.assertEqual(handover.difference, Decimal("-50.00"))
        self.assertEqual(handover.received_by, self.manager)
        # Audit note in notes field
        self.assertIn("Confirmed by Manager Test", handover.notes)
        self.assertIn("Discrepancy of -50.00 AED acknowledged by manager", handover.notes)


class DynamicCountryAndSupplierManagementTests(TestCase):
    """
    Comprehensive tests for Editable Origin Stock Shipment Receiving,
    Dynamic Countries, Suppliers, Brand/Product References, Egg Sizes/Grades,
    Packaging Units, Auditable Shipment Editing/Reversals, Balance Filters,
    and complete isolation from Sales Product & Salesman Van Inventory.
    """

    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            email="origin_owner@jadeed.test",
            password="Password123!",
            first_name="Owner",
            last_name="Origin",
            role=UserRole.OWNER,
        )
        self.manager = User.objects.create_user(
            email="origin_manager@jadeed.test",
            password="Password123!",
            first_name="Manager",
            last_name="Origin",
            role=UserRole.MANAGER,
        )
        self.accountant = User.objects.create_user(
            email="origin_accountant@jadeed.test",
            password="Password123!",
            first_name="Accountant",
            last_name="Origin",
            role=UserRole.ACCOUNTANT,
        )
        self.warehouse_user = User.objects.create_user(
            email="origin_warehouse@jadeed.test",
            password="Password123!",
            first_name="Warehouse",
            last_name="Origin",
            role=UserRole.WAREHOUSE,
        )
        self.salesman = User.objects.create_user(
            email="origin_salesman@jadeed.test",
            password="Password123!",
            first_name="Salesman",
            last_name="Origin",
            role=UserRole.SALESMAN,
        )

        self.wh_jadeed = Warehouse.objects.create(
            name="Jadeed Al Jazeera",
            location="Al Aweer, Dubai",
        )
        self.wh_abu_dhabi = Warehouse.objects.create(
            name="Abu Dhabi Cold Store",
            location="Mussafah, Abu Dhabi",
        )

        # Existing sales catalogue product + salesman van stock to verify independence
        self.catalog_product = Product.objects.create(
            product_code="AAJ-30X12",
            name="Al Ain Jazeera 30x12",
            egg_type=EggType.WHITE,
            size=EggSize.LARGE,
            brand="Al Ain Jazeera",
        )
        self.sales_pkg_tray = PackagingUnit.objects.create(
            name=PackagingUnitType.TRAY,
            eggs_per_unit=30,
        )
        receive_stock(
            product=self.catalog_product,
            warehouse=self.wh_jadeed,
            batch_number="SALES-INIT-01",
            quantity=10,
            packaging_unit=self.sales_pkg_tray,
            created_by=self.warehouse_user,
        )
        transfer_to_salesman(
            salesman_user=self.salesman,
            warehouse=self.wh_jadeed,
            product=self.catalog_product,
            quantity=2,
            packaging_unit=self.sales_pkg_tray,
            created_by=self.warehouse_user,
        )

    def _auth(self, user):
        token = str(AccessToken.for_user(user))
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_01_no_hardcoded_countries_or_grades_and_initial_packaging_units(self):
        """
        Countries, suppliers, brands, and egg grades start empty (not hardcoded);
        initial packaging units (PIECE=1, BOX=12, TRAY=30, CARTON=360) exist and are configurable.
        """
        self.assertEqual(CountryOfOrigin.objects.count(), 0)
        self.assertEqual(OriginSupplier.objects.count(), 0)
        self.assertEqual(OriginBrandProduct.objects.count(), 0)
        self.assertEqual(OriginEggGrade.objects.count(), 0)
        self.assertEqual(OriginStockReceipt.objects.count(), 0)

        units_res = self.client.get("/api/v1/origin/packaging-units/", **self._auth(self.owner))
        self.assertEqual(units_res.status_code, status.HTTP_200_OK)
        unit_map = {u["name"]: u["eggs_per_unit"] for u in units_res.data}
        self.assertEqual(unit_map["PIECE"], 1)
        self.assertEqual(unit_map["BOX"], 12)
        self.assertEqual(unit_map["TRAY"], 30)
        self.assertEqual(unit_map["CARTON"], 360)

        # Add, edit, deactivate & activate a custom packaging unit
        add_unit = self.client.post(
            "/api/v1/origin/packaging-units/",
            {"name": "PALLET", "eggs_per_unit": 10800, "description": "30 Cartons"},
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(add_unit.status_code, status.HTTP_201_CREATED)
        unit_id = add_unit.data["id"]

        deact = self.client.post(
            f"/api/v1/origin/packaging-units/{unit_id}/deactivate/",
            {},
            format="json",
            **self._auth(self.manager),
        )
        self.assertEqual(deact.status_code, status.HTTP_200_OK)
        self.assertFalse(deact.data["is_active"])

    def test_02_country_crud_activate_deactivate_and_duplicate_validation(self):
        """Add, edit, activate, deactivate countries and reject duplicate names/codes."""
        res = self.client.post(
            "/api/v1/origin/countries/",
            {"name": "Turkey", "code": "tr", "notes": "Turkish egg imports"},
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        turkey_id = res.data["id"]
        self.assertEqual(res.data["name"], "Turkey")
        self.assertEqual(res.data["code"], "TR")

        # Duplicate country name (case + whitespace variation) must fail
        dup_res = self.client.post(
            "/api/v1/origin/countries/",
            {"name": "  turkey  ", "code": "TR2"},
            format="json",
            **self._auth(self.manager),
        )
        self.assertEqual(dup_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Duplicate country code must fail
        dup_code = self.client.post(
            "/api/v1/origin/countries/",
            {"name": "India", "code": "tr"},
            format="json",
            **self._auth(self.manager),
        )
        self.assertEqual(dup_code.status_code, status.HTTP_400_BAD_REQUEST)

        # Deactivate & re-activate
        deact_res = self.client.post(
            f"/api/v1/origin/countries/{turkey_id}/deactivate/",
            {},
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(deact_res.status_code, status.HTTP_200_OK)
        self.assertFalse(deact_res.data["is_active"])

        act_res = self.client.post(
            f"/api/v1/origin/countries/{turkey_id}/activate/",
            {},
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(act_res.status_code, status.HTTP_200_OK)
        self.assertTrue(act_res.data["is_active"])

    def test_03_india_uae_pakistan_then_turkey_multi_supplier_brands_warehouses_and_filters(self):
        """
        Test receiving shipments for India, UAE, and Pakistan, then adding Turkey later
        without code changes, multiple suppliers per country, different brands/products,
        different warehouses, idempotency, balance filters, and strict isolation from
        existing sales Product, StockMovement, and salesman van stock.
        """
        wh_jadeed_loc = StockLocation.get_warehouse_location(self.wh_jadeed)
        salesman_loc = StockLocation.get_salesman_location(self.salesman)
        initial_sales_wh_balance = get_location_balance(wh_jadeed_loc, self.catalog_product)
        initial_sales_van_balance = get_location_balance(salesman_loc, self.catalog_product)
        initial_product_count = Product.objects.count()
        initial_movement_count = StockMovement.objects.count()
        initial_sales_supplier_count = Supplier.objects.count()

        # Sync & list brand/products (existing catalogue product + custom Jazeera UAE Egg & Jadeed PK)
        brands_res = self.client.get("/api/v1/origin/brand-products/", **self._auth(self.owner))
        self.assertEqual(brands_res.status_code, status.HTTP_200_OK)
        self.assertTrue(any(b["name"] == "Al Ain Jazeera 30x12" for b in brands_res.data))
        cat_brand_id = next(b["id"] for b in brands_res.data if b["name"] == "Al Ain Jazeera 30x12")

        b_uae = self.client.post(
            "/api/v1/origin/brand-products/",
            {"name": "Jazeera UAE Egg", "code": "JAZ-UAE", "brand": "Jazeera"},
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(b_uae.status_code, status.HTTP_201_CREATED)
        b_uae_id = b_uae.data["id"]

        b_pk = self.client.post(
            "/api/v1/origin/brand-products/",
            {"name": "Jadeed PK", "code": "JAD-PK", "brand": "Jadeed"},
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(b_pk.status_code, status.HTTP_201_CREATED)
        b_pk_id = b_pk.data["id"]

        # Egg grades
        g_large = self.client.post(
            "/api/v1/origin/egg-grades/",
            {"name": "Large", "code": "L", "sort_order": 1},
            format="json",
            **self._auth(self.owner),
        ).data["id"]
        g_jumbo = self.client.post(
            "/api/v1/origin/egg-grades/",
            {"name": "Jumbo", "code": "JUMBO", "sort_order": 2},
            format="json",
            **self._auth(self.owner),
        ).data["id"]

        tray_unit_id = str(OriginPackagingUnit.objects.get(name="TRAY").id)
        carton_unit_id = str(OriginPackagingUnit.objects.get(name="CARTON").id)

        # Countries: India, UAE, Pakistan
        c_india = self.client.post(
            "/api/v1/origin/countries/", {"name": "India", "code": "IN"}, format="json", **self._auth(self.owner)
        ).data["id"]
        c_uae = self.client.post(
            "/api/v1/origin/countries/", {"name": "UAE", "code": "AE"}, format="json", **self._auth(self.owner)
        ).data["id"]
        c_pak = self.client.post(
            "/api/v1/origin/countries/", {"name": "Pakistan", "code": "PK"}, format="json", **self._auth(self.owner)
        ).data["id"]

        # Suppliers (multiple per country)
        s_in = self.client.post(
            "/api/v1/origin/suppliers/",
            {"country_id": c_india, "name": "Namakkal Farms"},
            format="json",
            **self._auth(self.owner),
        ).data["id"]
        s_uae = self.client.post(
            "/api/v1/origin/suppliers/",
            {"country_id": c_uae, "name": "Al Ain Poultry Farm"},
            format="json",
            **self._auth(self.owner),
        ).data["id"]
        s_pk = self.client.post(
            "/api/v1/origin/suppliers/",
            {"country_id": c_pak, "name": "Lahore Hatcheries"},
            format="json",
            **self._auth(self.owner),
        ).data["id"]

        # Receive shipments for India, UAE, Pakistan across different warehouses & brands
        r_in = self.client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.wh_jadeed.id),
                "country_id": c_india,
                "supplier_id": s_in,
                "brand_product_id": cat_brand_id,
                "egg_grade_id": g_large,
                "batch_reference": "BATCH-IN-01",
                "packaging_unit_id": carton_unit_id,
                "quantity": 10,
                "receipt_date": "2026-12-01",
                "expiry_date": "2026-12-30",
                "po_invoice_reference": "PO-IN-101",
                "notes": "India container 1",
                "idempotency_key": "idem-in-01",
            },
            format="json",
            **self._auth(self.warehouse_user),
        )
        self.assertEqual(r_in.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_in.data["base_quantity"], 3600)

        # Duplicate submission with same idempotency_key returns same shipment, does NOT double-credit
        r_in_dup = self.client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.wh_jadeed.id),
                "country_id": c_india,
                "supplier_id": s_in,
                "brand_product_id": cat_brand_id,
                "egg_grade_id": g_large,
                "batch_reference": "BATCH-IN-01",
                "packaging_unit_id": carton_unit_id,
                "quantity": 10,
                "receipt_date": "2026-12-01",
                "idempotency_key": "idem-in-01",
            },
            format="json",
            **self._auth(self.warehouse_user),
        )
        self.assertEqual(r_in_dup.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_in_dup.data["id"], r_in.data["id"])

        r_uae = self.client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.wh_abu_dhabi.id),
                "country_id": c_uae,
                "supplier_id": s_uae,
                "brand_product_id": b_uae_id,
                "egg_grade_id": g_large,
                "batch_reference": "BATCH-AE-01",
                "packaging_unit_id": tray_unit_id,
                "quantity": 50,
                "receipt_date": "2026-12-02",
                "expiry_date": "2026-12-25",
            },
            format="json",
            **self._auth(self.warehouse_user),
        )
        self.assertEqual(r_uae.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_uae.data["base_quantity"], 1500)

        r_pk = self.client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.wh_jadeed.id),
                "country_id": c_pak,
                "supplier_id": s_pk,
                "brand_product_id": b_pk_id,
                "egg_grade_id": g_large,
                "batch_reference": "BATCH-PK-01",
                "packaging_unit_id": tray_unit_id,
                "quantity": 40,
                "receipt_date": "2026-12-02",
            },
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(r_pk.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_pk.data["base_quantity"], 1200)

        # Dynamically add Turkey later with multiple suppliers without code changes
        c_turkey = self.client.post(
            "/api/v1/origin/countries/", {"name": "Turkey", "code": "TR"}, format="json", **self._auth(self.manager)
        ).data["id"]
        s_tr_1 = self.client.post(
            "/api/v1/origin/suppliers/",
            {"country_id": c_turkey, "name": "Bosphorus Golden Eggs"},
            format="json",
            **self._auth(self.owner),
        ).data["id"]
        s_tr_2 = self.client.post(
            "/api/v1/origin/suppliers/",
            {"country_id": c_turkey, "name": "Izmir Valley Farms"},
            format="json",
            **self._auth(self.owner),
        ).data["id"]

        r_tr_1 = self.client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.wh_jadeed.id),
                "country_id": c_turkey,
                "supplier_id": s_tr_1,
                "brand_product_id": b_uae_id,
                "egg_grade_id": g_jumbo,
                "batch_reference": "BATCH-TR-01",
                "packaging_unit_id": carton_unit_id,
                "quantity": 5,
                "receipt_date": "2026-12-03",
                "expiry_date": "2027-01-10",
            },
            format="json",
            **self._auth(self.warehouse_user),
        )
        self.assertEqual(r_tr_1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_tr_1.data["base_quantity"], 1800)

        r_tr_2 = self.client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.wh_abu_dhabi.id),
                "country_id": c_turkey,
                "supplier_id": s_tr_2,
                "brand_product_id": b_pk_id,
                "egg_grade_id": g_large,
                "batch_reference": "BATCH-TR-02",
                "packaging_unit_id": tray_unit_id,
                "quantity": 30,
                "receipt_date": "2026-12-03",
                "expiry_date": "2027-01-15",
            },
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(r_tr_2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_tr_2.data["base_quantity"], 900)

        # Verify balance filtering by country, supplier, brand, warehouse, batch, expiry
        all_bal = self.client.get("/api/v1/origin/balances/", **self._auth(self.owner)).data
        self.assertEqual(all_bal["summary"]["total_received_eggs"], 3600 + 1500 + 1200 + 1800 + 900)
        self.assertEqual(len(all_bal["balances"]), 5)

        tr_bal = self.client.get(
            f"/api/v1/origin/balances/?country_id={c_turkey}", **self._auth(self.owner)
        ).data
        self.assertEqual(tr_bal["summary"]["total_current_eggs"], 2700)
        self.assertEqual(len(tr_bal["balances"]), 2)

        sup_bal = self.client.get(
            f"/api/v1/origin/balances/?supplier_id={s_tr_1}", **self._auth(self.owner)
        ).data
        self.assertEqual(sup_bal["summary"]["total_current_eggs"], 1800)

        brand_bal = self.client.get(
            f"/api/v1/origin/balances/?brand_product_id={b_pk_id}", **self._auth(self.owner)
        ).data
        self.assertEqual(brand_bal["summary"]["total_current_eggs"], 1200 + 900)

        wh_bal = self.client.get(
            f"/api/v1/origin/balances/?warehouse_id={self.wh_abu_dhabi.id}", **self._auth(self.owner)
        ).data
        self.assertEqual(wh_bal["summary"]["total_current_eggs"], 1500 + 900)

        batch_bal = self.client.get(
            "/api/v1/origin/balances/?batch_reference=BATCH-TR-01", **self._auth(self.owner)
        ).data
        self.assertEqual(batch_bal["summary"]["total_current_eggs"], 1800)

        exp_bal = self.client.get(
            "/api/v1/origin/balances/?expiry_date=2026-12-25", **self._auth(self.owner)
        ).data
        self.assertEqual(exp_bal["summary"]["total_current_eggs"], 1500)

        # Confirm existing sales Product, StockMovement, and salesman van inventory are untouched
        self.assertEqual(Product.objects.count(), initial_product_count)
        self.assertEqual(StockMovement.objects.count(), initial_movement_count)
        self.assertEqual(Supplier.objects.count(), initial_sales_supplier_count)
        self.assertEqual(get_location_balance(wh_jadeed_loc, self.catalog_product), initial_sales_wh_balance)
        self.assertEqual(get_location_balance(salesman_loc, self.catalog_product), initial_sales_van_balance)

    def test_04_shipment_editing_and_reversal_audit_trail(self):
        """
        OWNER and MANAGER can edit/reverse shipments with mandatory reason;
        original base_quantity is preserved, adjusted_eggs & current_eggs update cleanly,
        OriginStockAdjustment records previous->new, reason, user, and timestamp;
        WAREHOUSE cannot edit/reverse (403); DELETE is blocked (405);
        deactivating config items preserves historical records.
        """
        turkey = CountryOfOrigin.objects.create(name="Turkey", code="TR")
        sup = OriginSupplier.objects.create(country=turkey, name="Marmara Farms")
        brand = OriginBrandProduct.objects.create(name="Jadeed PK", code="JAD-PK")
        grade = OriginEggGrade.objects.create(name="Large", code="L")
        carton_unit = OriginPackagingUnit.objects.get(name="CARTON")

        rec_res = self.client.post(
            "/api/v1/origin/receipts/",
            {
                "warehouse_id": str(self.wh_jadeed.id),
                "country_id": str(turkey.id),
                "supplier_id": str(sup.id),
                "brand_product_id": str(brand.id),
                "egg_grade_id": str(grade.id),
                "batch_reference": "TR-MAR-100",
                "packaging_unit_id": str(carton_unit.id),
                "quantity": 10,
                "receipt_date": "2026-12-01",
                "po_invoice_reference": "PO-900",
            },
            format="json",
            **self._auth(self.warehouse_user),
        )
        self.assertEqual(rec_res.status_code, status.HTTP_201_CREATED)
        rec_id = rec_res.data["id"]
        self.assertEqual(rec_res.data["base_quantity"], 3600)
        self.assertEqual(rec_res.data["current_eggs"], 3600)

        # WAREHOUSE user is forbidden from editing or reversing shipments
        wh_edit = self.client.patch(
            f"/api/v1/origin/receipts/{rec_id}/",
            {"quantity": 8, "reason": "Try edit"},
            format="json",
            **self._auth(self.warehouse_user),
        )
        self.assertEqual(wh_edit.status_code, status.HTTP_403_FORBIDDEN)

        wh_rev = self.client.post(
            f"/api/v1/origin/receipts/{rec_id}/reverse/",
            {"reason": "Try reverse"},
            format="json",
            **self._auth(self.warehouse_user),
        )
        self.assertEqual(wh_rev.status_code, status.HTTP_403_FORBIDDEN)

        # Editing without reason fails
        no_reason = self.client.patch(
            f"/api/v1/origin/receipts/{rec_id}/",
            {"quantity": 8},
            format="json",
            **self._auth(self.manager),
        )
        self.assertEqual(no_reason.status_code, status.HTTP_400_BAD_REQUEST)

        # MANAGER edits shipment quantity from 10 cartons (3600) -> 8 cartons (2880) + updates PO ref
        edit_res = self.client.patch(
            f"/api/v1/origin/receipts/{rec_id}/",
            {
                "quantity": 8,
                "po_invoice_reference": "PO-900-REV",
                "reason": "Short-landed 2 cartons at port inspection",
            },
            format="json",
            **self._auth(self.manager),
        )
        self.assertEqual(edit_res.status_code, status.HTTP_200_OK)
        # Original received base_quantity is NEVER silently overwritten!
        self.assertEqual(edit_res.data["base_quantity"], 3600)
        self.assertEqual(edit_res.data["adjusted_eggs"], -720)
        self.assertEqual(edit_res.data["current_eggs"], 2880)
        self.assertEqual(edit_res.data["po_invoice_reference"], "PO-900-REV")
        self.assertEqual(len(edit_res.data["adjustments"]), 1)

        adj = edit_res.data["adjustments"][0]
        self.assertEqual(adj["previous_quantity"], 3600)
        self.assertEqual(adj["new_quantity"], 2880)
        self.assertEqual(adj["delta_quantity"], -720)
        self.assertEqual(adj["reason"], "Short-landed 2 cartons at port inspection")
        self.assertEqual(adj["adjusted_by"], self.manager.id)
        self.assertIn("po_invoice_reference", adj["changes_summary"])

        # Balance reflects received, adjusted, and current cleanly
        bal = self.client.get("/api/v1/origin/balances/", **self._auth(self.owner)).data
        self.assertEqual(bal["summary"]["total_received_eggs"], 3600)
        self.assertEqual(bal["summary"]["total_adjusted_eggs"], -720)
        self.assertEqual(bal["summary"]["total_current_eggs"], 2880)

        # DELETE is strictly blocked (405 Method Not Allowed)
        del_res = self.client.delete(f"/api/v1/origin/receipts/{rec_id}/", **self._auth(self.owner))
        self.assertEqual(del_res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

        # Deactivate country, supplier, brand, grade, unit -> historical records stay intact
        self.client.post(f"/api/v1/origin/countries/{turkey.id}/deactivate/", {}, format="json", **self._auth(self.owner))
        self.client.post(f"/api/v1/origin/suppliers/{sup.id}/deactivate/", {}, format="json", **self._auth(self.owner))
        self.client.post(f"/api/v1/origin/brand-products/{brand.id}/deactivate/", {}, format="json", **self._auth(self.owner))
        self.client.post(f"/api/v1/origin/egg-grades/{grade.id}/deactivate/", {}, format="json", **self._auth(self.owner))
        self.client.post(f"/api/v1/origin/packaging-units/{carton_unit.id}/deactivate/", {}, format="json", **self._auth(self.owner))

        bal_after_deact = self.client.get("/api/v1/origin/balances/", **self._auth(self.owner)).data
        self.assertEqual(bal_after_deact["summary"]["total_current_eggs"], 2880)

        # OWNER reverses shipment -> current balance drops to 0 via REVERSAL audit entry, shipment preserved
        rev_res = self.client.post(
            f"/api/v1/origin/receipts/{rec_id}/reverse/",
            {"reason": "Full shipment rejected by QC"},
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(rev_res.status_code, status.HTTP_200_OK)
        self.assertTrue(rev_res.data["is_reversed"])
        self.assertEqual(rev_res.data["base_quantity"], 3600)
        self.assertEqual(rev_res.data["adjusted_eggs"], -3600)
        self.assertEqual(rev_res.data["current_eggs"], 0)
        self.assertEqual(OriginStockReceipt.objects.count(), 1)
        self.assertEqual(OriginStockAdjustment.objects.count(), 2)

    def test_05_role_permissions_enforced_and_salesman_blocked(self):
        """OWNER, MANAGER, WAREHOUSE, ACCOUNTANT permissions enforced; SALESMAN strictly blocked (403)."""
        origin_read_urls = [
            "/api/v1/origin/countries/",
            "/api/v1/origin/suppliers/",
            "/api/v1/origin/brand-products/",
            "/api/v1/origin/egg-grades/",
            "/api/v1/origin/packaging-units/",
            "/api/v1/origin/receipts/",
            "/api/v1/origin/adjustments/",
            "/api/v1/origin/balances/",
        ]

        # SALESMAN has zero access across all origin endpoints
        for url in origin_read_urls:
            resp = self.client.get(url, **self._auth(self.salesman))
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, f"Expected 403 on {url}")

        # OWNER, MANAGER, WAREHOUSE, ACCOUNTANT can read all origin endpoints
        for role_user in (self.owner, self.manager, self.warehouse_user, self.accountant):
            for url in origin_read_urls:
                resp = self.client.get(url, **self._auth(role_user))
                self.assertEqual(
                    resp.status_code,
                    status.HTTP_200_OK,
                    f"Expected 200 for {role_user.role} on {url}",
                )

        # WAREHOUSE cannot create configuration items (403)
        self.assertEqual(
            self.client.post(
                "/api/v1/origin/countries/",
                {"name": "Brazil"},
                format="json",
                **self._auth(self.warehouse_user),
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/origin/brand-products/",
                {"name": "Brazil Egg"},
                format="json",
                **self._auth(self.warehouse_user),
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # ACCOUNTANT cannot create countries or receive stock, but can manage origin suppliers
        self.assertEqual(
            self.client.post(
                "/api/v1/origin/countries/",
                {"name": "Brazil"},
                format="json",
                **self._auth(self.accountant),
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )


class WarehouseToVanTransferIntegrityTests(TestCase):
    """
    Tests for atomic, auditable, idempotent Warehouse-to-Salesman Van Stock Transfers.
    Verifies:
      - 100 cartons -> issue 20 -> warehouse 80, van 20
      - Immediate balance snapshot returned in response
      - Insufficient stock rejection & zero negative stock
      - Duplicate submission prevention via idempotency_key
      - Full atomic rollback if either side fails
      - Origin Stock balances remain completely untouched
      - Immutable ledger (no direct edit/delete) and role permissions
    """

    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            email="trf_owner@jadeed.test",
            password="Password123!",
            first_name="Owner",
            last_name="Transfer",
            role=UserRole.OWNER,
        )
        self.manager = User.objects.create_user(
            email="trf_manager@jadeed.test",
            password="Password123!",
            first_name="Manager",
            last_name="Transfer",
            role=UserRole.MANAGER,
        )
        self.warehouse_user = User.objects.create_user(
            email="trf_wh@jadeed.test",
            password="Password123!",
            first_name="Warehouse",
            last_name="Transfer",
            role=UserRole.WAREHOUSE,
        )
        self.accountant = User.objects.create_user(
            email="trf_acc@jadeed.test",
            password="Password123!",
            first_name="Accountant",
            last_name="Transfer",
            role=UserRole.ACCOUNTANT,
        )
        self.salesman = User.objects.create_user(
            email="trf_salesman@jadeed.test",
            password="Password123!",
            first_name="Ali",
            last_name="Van",
            role=UserRole.SALESMAN,
        )

        self.warehouse = Warehouse.objects.create(
            name="Jadeed Al Jazeera",
            location="Al Aweer, Dubai",
        )
        self.product = Product.objects.create(
            product_code="JAZ-30X12",
            name="Al Ain Jazeera 30x12",
            egg_type=EggType.WHITE,
            size=EggSize.LARGE,
            brand="Al Ain Jazeera",
        )
        self.carton = PackagingUnit.objects.create(
            name=PackagingUnitType.CARTON,
            eggs_per_unit=360,
        )

        # Seed 100 cartons (36,000 eggs) into selling warehouse inventory
        self.init_receipt = receive_stock(
            product=self.product,
            warehouse=self.warehouse,
            batch_number="BATCH-SELL-100",
            quantity=100,
            packaging_unit=self.carton,
            created_by=self.warehouse_user,
        )

        # Also seed independent Origin Stock that must NEVER be affected by van transfers
        self.origin_country = CountryOfOrigin.objects.create(name="Turkey", code="TR")
        self.origin_supplier = OriginSupplier.objects.create(
            country=self.origin_country, name="Anatolia Eggs"
        )
        self.origin_brand = OriginBrandProduct.objects.create(
            name="Al Ain Jazeera 30x12",
            code="JAZ-30X12",
            catalog_product=self.product,
        )
        self.origin_grade = OriginEggGrade.objects.create(name="Large", code="L")
        self.origin_unit = OriginPackagingUnit.objects.get(name="CARTON")
        self.origin_receipt = OriginStockReceipt.objects.create(
            warehouse=self.warehouse,
            country=self.origin_country,
            supplier=self.origin_supplier,
            brand_product=self.origin_brand,
            egg_grade=self.origin_grade,
            packaging_unit=self.origin_unit,
            quantity=50,
            unit_label="CARTON",
            eggs_per_unit=360,
            base_quantity=18000,
            batch_reference="ORIGIN-TR-50",
            created_by=self.warehouse_user,
        )

    def _auth(self, user):
        token = str(AccessToken.for_user(user))
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_01_issue_20_from_100_cartons_updates_both_balances_and_leaves_origin_untouched(self):
        """Issuing 20 cartons from 100-carton warehouse yields 80 warehouse cartons & 20 van cartons."""
        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        van_loc = StockLocation.get_salesman_location(self.salesman)

        self.assertEqual(get_location_balance(wh_loc, self.product), 36000)
        self.assertEqual(get_location_balance(van_loc, self.product), 0)

        resp = self.client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": self.salesman.id,
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.product.id),
                "batch_id": str(self.init_receipt.batch.id),
                "quantity": 20,
                "packaging_unit_id": str(self.carton.id),
                "transfer_date": "2026-12-03",
                "reference_number": "TRF-VAN-001",
                "notes": "Morning van load",
                "idempotency_key": "TRF-IDEMP-001",
            },
            format="json",
            **self._auth(self.warehouse_user),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["base_quantity"], 7200)
        self.assertEqual(resp.data["quantity"], 20)
        self.assertEqual(resp.data["movement_date"], "2026-12-03")
        self.assertEqual(resp.data["reference_number"], "TRF-VAN-001")
        self.assertEqual(resp.data["created_by"], self.warehouse_user.id)

        # Immediate balance snapshot returned
        self.assertEqual(resp.data["warehouse_balance"]["balance_eggs"], 28800)
        self.assertEqual(resp.data["warehouse_balance"]["cartons"], 80)
        self.assertEqual(resp.data["van_balance"]["balance_eggs"], 7200)
        self.assertEqual(resp.data["van_balance"]["cartons"], 20)

        # Ledger balances match exactly
        self.assertEqual(get_location_balance(wh_loc, self.product), 28800)
        self.assertEqual(get_location_balance(van_loc, self.product), 7200)

        # Origin Stock balance remains 100% unchanged (18,000 eggs / 50 cartons)
        self.origin_receipt.refresh_from_db()
        self.assertEqual(self.origin_receipt.current_eggs, 18000)

        # Immutable ledger: cannot edit or delete movement directly
        mov_id = resp.data["id"]
        self.assertEqual(
            self.client.patch(
                f"/api/v1/movements/{mov_id}/", {"quantity": 99}, format="json", **self._auth(self.owner)
            ).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/v1/movements/{mov_id}/", **self._auth(self.owner)
            ).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def test_02_duplicate_submission_prevented_and_insufficient_stock_rejected(self):
        """Duplicate idempotency_key does not double-deduct; insufficient stock is rejected."""
        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        van_loc = StockLocation.get_salesman_location(self.salesman)

        payload = {
            "salesman_id": self.salesman.id,
            "warehouse_id": str(self.warehouse.id),
            "product_id": str(self.product.id),
            "quantity": 20,
            "packaging_unit_id": str(self.carton.id),
            "idempotency_key": "TRF-IDEMP-DUP-001",
        }
        r1 = self.client.post("/api/v1/inventory/issue/", payload, format="json", **self._auth(self.manager))
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED)

        # Exact duplicate retry
        r2 = self.client.post("/api/v1/inventory/issue/", payload, format="json", **self._auth(self.manager))
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r2.data["id"], r1.data["id"])

        # Only ONE transfer movement recorded; warehouse is 80 cartons, van is 20 cartons
        self.assertEqual(StockMovement.objects.filter(movement_type=MovementType.TRANSFER).count(), 1)
        self.assertEqual(get_location_balance(wh_loc, self.product), 28800)
        self.assertEqual(get_location_balance(van_loc, self.product), 7200)

        # Attempt to issue 85 cartons when only 80 remain -> rejected (400), no negative stock
        r_over = self.client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": self.salesman.id,
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.product.id),
                "quantity": 85,
                "packaging_unit_id": str(self.carton.id),
                "idempotency_key": "TRF-IDEMP-OVER-001",
            },
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(r_over.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(get_location_balance(wh_loc, self.product), 28800)
        self.assertEqual(get_location_balance(van_loc, self.product), 7200)

    def test_03_atomic_rollback_on_failure_and_role_permissions(self):
        """If an error occurs during transfer transaction, both warehouse and van balances roll back."""
        from unittest.mock import patch

        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        van_loc = StockLocation.get_salesman_location(self.salesman)
        initial_mov_count = StockMovement.objects.count()

        with patch("api.models.StockMovement.save", side_effect=RuntimeError("Simulated DB crash")):
            with self.assertRaises(RuntimeError):
                transfer_to_salesman(
                    salesman_user=self.salesman,
                    warehouse=self.warehouse,
                    product=self.product,
                    quantity=20,
                    packaging_unit=self.carton,
                    created_by=self.owner,
                )

        # Neither warehouse nor van changed; no movement saved
        self.assertEqual(StockMovement.objects.count(), initial_mov_count)
        self.assertEqual(get_location_balance(wh_loc, self.product), 36000)
        self.assertEqual(get_location_balance(van_loc, self.product), 0)

        # Accountant and Salesman are forbidden from issuing warehouse stock to vans
        for forbidden_user in (self.accountant, self.salesman):
            resp = self.client.post(
                "/api/v1/inventory/issue/",
                {
                    "salesman_id": self.salesman.id,
                    "warehouse_id": str(self.warehouse.id),
                    "product_id": str(self.product.id),
                    "quantity": 1,
                    "packaging_unit_id": str(self.carton.id),
                },
                format="json",
                **self._auth(forbidden_user),
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        turkey = CountryOfOrigin.objects.create(name="Turkey", code="TR")
        sup_resp = self.client.post(
            "/api/v1/origin/suppliers/",
            {"country_id": str(turkey.id), "name": "Ankara Poultry"},
            format="json",
            **self._auth(self.accountant),
        )
        self.assertEqual(sup_resp.status_code, status.HTTP_201_CREATED)

        brand = OriginBrandProduct.objects.create(name="Jadeed PK", code="JAD-PK")
        grade = OriginEggGrade.objects.create(name="Large", code="L")
        self.assertEqual(
            self.client.post(
                "/api/v1/origin/receipts/",
                {
                    "warehouse_id": str(self.wh_jadeed.id),
                    "country_id": str(turkey.id),
                    "supplier_id": sup_resp.data["id"],
                    "brand_product_id": str(brand.id),
                    "egg_grade_id": str(grade.id),
                    "quantity": 10,
                    "receipt_date": "2026-12-03",
                    "batch_reference": "ACC-DENY-01",
                },
                format="json",
                **self._auth(self.accountant),
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )


class WarehouseToVanTransferIntegrityTests(TestCase):
    """
    Tests for atomic, auditable, idempotent Warehouse-to-Salesman Van Stock Transfers.
    Verifies:
      - 100 cartons -> issue 20 -> warehouse 80, van 20
      - Immediate balance snapshot returned in response
      - Insufficient stock rejection & zero negative stock
      - Duplicate submission prevention via idempotency_key
      - Full atomic rollback if either side fails
      - Origin Stock balances remain completely untouched
      - Immutable ledger (no direct edit/delete) and role permissions
    """

    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            email="trf_owner@jadeed.test",
            password="Password123!",
            first_name="Owner",
            last_name="Transfer",
            role=UserRole.OWNER,
        )
        self.manager = User.objects.create_user(
            email="trf_manager@jadeed.test",
            password="Password123!",
            first_name="Manager",
            last_name="Transfer",
            role=UserRole.MANAGER,
        )
        self.warehouse_user = User.objects.create_user(
            email="trf_wh@jadeed.test",
            password="Password123!",
            first_name="Warehouse",
            last_name="Transfer",
            role=UserRole.WAREHOUSE,
        )
        self.accountant = User.objects.create_user(
            email="trf_acc@jadeed.test",
            password="Password123!",
            first_name="Accountant",
            last_name="Transfer",
            role=UserRole.ACCOUNTANT,
        )
        self.salesman = User.objects.create_user(
            email="trf_salesman@jadeed.test",
            password="Password123!",
            first_name="Ali",
            last_name="Van",
            role=UserRole.SALESMAN,
        )

        self.warehouse = Warehouse.objects.create(
            name="Jadeed Al Jazeera",
            location="Al Aweer, Dubai",
        )
        self.product = Product.objects.create(
            product_code="JAZ-30X12",
            name="Al Ain Jazeera 30x12",
            egg_type=EggType.WHITE,
            size=EggSize.LARGE,
            brand="Al Ain Jazeera",
        )
        self.carton = PackagingUnit.objects.create(
            name=PackagingUnitType.CARTON,
            eggs_per_unit=360,
        )

        # Seed 100 cartons (36,000 eggs) into selling warehouse inventory
        self.init_receipt = receive_stock(
            product=self.product,
            warehouse=self.warehouse,
            batch_number="BATCH-SELL-100",
            quantity=100,
            packaging_unit=self.carton,
            created_by=self.warehouse_user,
        )

        # Also seed independent Origin Stock that must NEVER be affected by van transfers
        self.origin_country = CountryOfOrigin.objects.create(name="Turkey", code="TR")
        self.origin_supplier = OriginSupplier.objects.create(
            country=self.origin_country, name="Anatolia Eggs"
        )
        self.origin_brand = OriginBrandProduct.objects.create(
            name="Al Ain Jazeera 30x12",
            code="JAZ-30X12",
            catalog_product=self.product,
        )
        self.origin_grade = OriginEggGrade.objects.create(name="Large", code="L")
        self.origin_unit = OriginPackagingUnit.objects.get(name="CARTON")
        self.origin_receipt = OriginStockReceipt.objects.create(
            warehouse=self.warehouse,
            country=self.origin_country,
            supplier=self.origin_supplier,
            brand_product=self.origin_brand,
            egg_grade=self.origin_grade,
            packaging_unit=self.origin_unit,
            quantity=50,
            unit_label="CARTON",
            eggs_per_unit=360,
            base_quantity=18000,
            batch_reference="ORIGIN-TR-50",
            created_by=self.warehouse_user,
        )

    def _auth(self, user):
        token = str(AccessToken.for_user(user))
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_01_issue_20_from_100_cartons_updates_both_balances_and_leaves_origin_untouched(self):
        """Issuing 20 cartons from 100-carton warehouse yields 80 warehouse cartons & 20 van cartons."""
        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        van_loc = StockLocation.get_salesman_location(self.salesman)

        self.assertEqual(get_location_balance(wh_loc, self.product), 36000)
        self.assertEqual(get_location_balance(van_loc, self.product), 0)

        resp = self.client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": self.salesman.id,
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.product.id),
                "batch_id": str(self.init_receipt.batch.id),
                "quantity": 20,
                "packaging_unit_id": str(self.carton.id),
                "transfer_date": "2026-12-03",
                "reference_number": "TRF-VAN-001",
                "notes": "Morning van load",
                "idempotency_key": "TRF-IDEMP-001",
            },
            format="json",
            **self._auth(self.warehouse_user),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["base_quantity"], 7200)
        self.assertEqual(resp.data["quantity"], 20)
        self.assertEqual(resp.data["movement_date"], "2026-12-03")
        self.assertEqual(resp.data["reference_number"], "TRF-VAN-001")
        self.assertEqual(resp.data["created_by"], self.warehouse_user.id)

        # Immediate balance snapshot returned
        self.assertEqual(resp.data["warehouse_balance"]["balance_eggs"], 28800)
        self.assertEqual(resp.data["warehouse_balance"]["cartons"], 80)
        self.assertEqual(resp.data["van_balance"]["balance_eggs"], 7200)
        self.assertEqual(resp.data["van_balance"]["cartons"], 20)

        # Ledger balances match exactly
        self.assertEqual(get_location_balance(wh_loc, self.product), 28800)
        self.assertEqual(get_location_balance(van_loc, self.product), 7200)

        # Origin Stock balance remains 100% unchanged (18,000 eggs / 50 cartons)
        self.origin_receipt.refresh_from_db()
        self.assertEqual(self.origin_receipt.current_eggs, 18000)

        # Immutable ledger: cannot edit or delete movement directly
        mov_id = resp.data["id"]
        self.assertEqual(
            self.client.patch(
                f"/api/v1/movements/{mov_id}/", {"quantity": 99}, format="json", **self._auth(self.owner)
            ).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/v1/movements/{mov_id}/", **self._auth(self.owner)
            ).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def test_02_duplicate_submission_prevented_and_insufficient_stock_rejected(self):
        """Duplicate idempotency_key does not double-deduct; insufficient stock is rejected."""
        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        van_loc = StockLocation.get_salesman_location(self.salesman)

        payload = {
            "salesman_id": self.salesman.id,
            "warehouse_id": str(self.warehouse.id),
            "product_id": str(self.product.id),
            "quantity": 20,
            "packaging_unit_id": str(self.carton.id),
            "idempotency_key": "TRF-IDEMP-DUP-001",
        }
        r1 = self.client.post("/api/v1/inventory/issue/", payload, format="json", **self._auth(self.manager))
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED)

        # Exact duplicate retry
        r2 = self.client.post("/api/v1/inventory/issue/", payload, format="json", **self._auth(self.manager))
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r2.data["id"], r1.data["id"])

        # Only ONE transfer movement recorded; warehouse is 80 cartons, van is 20 cartons
        self.assertEqual(StockMovement.objects.filter(movement_type=MovementType.TRANSFER).count(), 1)
        self.assertEqual(get_location_balance(wh_loc, self.product), 28800)
        self.assertEqual(get_location_balance(van_loc, self.product), 7200)

        # Attempt to issue 85 cartons when only 80 remain -> rejected (400), no negative stock
        r_over = self.client.post(
            "/api/v1/inventory/issue/",
            {
                "salesman_id": self.salesman.id,
                "warehouse_id": str(self.warehouse.id),
                "product_id": str(self.product.id),
                "quantity": 85,
                "packaging_unit_id": str(self.carton.id),
                "idempotency_key": "TRF-IDEMP-OVER-001",
            },
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(r_over.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(get_location_balance(wh_loc, self.product), 28800)
        self.assertEqual(get_location_balance(van_loc, self.product), 7200)

    def test_03_atomic_rollback_on_failure_and_role_permissions(self):
        """If an error occurs during transfer transaction, both warehouse and van balances roll back."""
        from unittest.mock import patch

        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        van_loc = StockLocation.get_salesman_location(self.salesman)
        initial_mov_count = StockMovement.objects.count()

        with patch("api.models.StockMovement.save", side_effect=RuntimeError("Simulated DB crash")):
            with self.assertRaises(RuntimeError):
                transfer_to_salesman(
                    salesman_user=self.salesman,
                    warehouse=self.warehouse,
                    product=self.product,
                    quantity=20,
                    packaging_unit=self.carton,
                    created_by=self.owner,
                )

        # Neither warehouse nor van changed; no movement saved
        self.assertEqual(StockMovement.objects.count(), initial_mov_count)
        self.assertEqual(get_location_balance(wh_loc, self.product), 36000)
        self.assertEqual(get_location_balance(van_loc, self.product), 0)

        # Accountant and Salesman are forbidden from issuing warehouse stock to vans
        for forbidden_user in (self.accountant, self.salesman):
            resp = self.client.post(
                "/api/v1/inventory/issue/",
                {
                    "salesman_id": self.salesman.id,
                    "warehouse_id": str(self.warehouse.id),
                    "product_id": str(self.product.id),
                    "quantity": 1,
                    "packaging_unit_id": str(self.carton.id),
                },
                format="json",
                **self._auth(forbidden_user),
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)


class ManualSalesInvoiceTests(TestCase):
    """
    Comprehensive tests for Manual Sales Invoice Entry, Scenario A/B/C/D,
    UAE 5% VAT, dynamic Country of Origin, stock & payment integrity,
    configurable Company TRN, PDF generation, filters, and audit history.
    """

    def setUp(self):
        self.client = APIClient()
        from .models import (
            CountryOfOrigin,
            InvoiceAuditLog,
            InvoiceSource,
            ManualStockTreatment,
        )
        self.CountryOfOrigin = CountryOfOrigin
        self.InvoiceAuditLog = InvoiceAuditLog
        self.InvoiceSource = InvoiceSource
        self.ManualStockTreatment = ManualStockTreatment

        self.owner = User.objects.create_user(
            email="owner_manual@jadeed.ae",
            password="Password123!",
            first_name="Owner",
            last_name="Admin",
            role=UserRole.OWNER,
        )
        self.manager = User.objects.create_user(
            email="manager_manual@jadeed.ae",
            password="Password123!",
            first_name="Manager",
            last_name="Ops",
            role=UserRole.MANAGER,
        )
        self.accountant = User.objects.create_user(
            email="acc_manual@jadeed.ae",
            password="Password123!",
            first_name="Acc",
            last_name="Finance",
            role=UserRole.ACCOUNTANT,
        )
        self.salesman = User.objects.create_user(
            email="sales_manual@jadeed.ae",
            password="Password123!",
            first_name="Ali",
            last_name="Van",
            role=UserRole.SALESMAN,
        )
        self.warehouse_user = User.objects.create_user(
            email="wh_manual@jadeed.ae",
            password="Password123!",
            first_name="Wh",
            last_name="User",
            role=UserRole.WAREHOUSE,
        )

        self.customer = Customer.objects.create(
            customer_code="CUST-MAN-01",
            name="Al Noor Supermarket",
            contact_person="Tariq",
            phone="+971501112233",
            area="Deira, Dubai",
            address="Shop 14, Al Muraqqabat",
            trn="100555666777003",
            assigned_salesman=self.salesman,
        )

        self.warehouse = Warehouse.objects.create(
            name="Al Aweer Depot M",
            location="Al Aweer, Dubai",
        )
        self.product = Product.objects.create(
            product_code="PRD-MAN-01",
            name="Fresh White Eggs Large",
            egg_type=EggType.WHITE,
            size=EggSize.LARGE,
        )
        self.carton, _ = PackagingUnit.objects.get_or_create(
            name=PackagingUnitType.CARTON,
            defaults={"eggs_per_unit": 360},
        )
        self.tray, _ = PackagingUnit.objects.get_or_create(
            name=PackagingUnitType.TRAY,
            defaults={"eggs_per_unit": 30},
        )
        ProductPrice.objects.create(
            product=self.product,
            packaging_unit=self.carton,
            selling_price=Decimal("180.00"),
            purchase_price=Decimal("140.00"),
        )
        self.country_turkey = CountryOfOrigin.objects.create(
            name="Turkey",
            code="TR",
            created_by=self.owner,
        )

        # Seed warehouse stock (20 cartons = 7,200 eggs) and salesman van stock (5 cartons = 1,800 eggs)
        receive_stock(
            product=self.product,
            warehouse=self.warehouse,
            batch_number="BATCH-MAN-001",
            quantity=25,
            packaging_unit=self.carton,
            created_by=self.owner,
        )
        transfer_to_salesman(
            salesman_user=self.salesman,
            warehouse=self.warehouse,
            product=self.product,
            quantity=5,
            packaging_unit=self.carton,
            created_by=self.owner,
        )

    def _auth(self, user):
        refresh = RefreshToken.for_user(user)
        return {"HTTP_AUTHORIZATION": f"Bearer {str(refresh.access_token)}"}

    def test_01_scenario_a_automatic_invoice_saved_and_downloadable_later(self):
        """Scenario A: Automatic invoice from direct sale is saved, tagged AUTOMATIC, and PDF downloadable later."""
        resp = self.client.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "idempotency_key": "AUTO-SCEN-A-001",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.carton.id),
                        "quantity": 1,
                        "unit_price": "180.00",
                    }
                ],
            },
            format="json",
            **self._auth(self.salesman),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        inv_id = resp.data["invoice"]["id"]
        self.assertEqual(resp.data["invoice"]["source"], self.InvoiceSource.AUTOMATIC)

        # Later retrieve & download PDF without needing a manual invoice
        pdf_resp = self.client.get(f"/api/v1/invoices/{inv_id}/pdf/", **self._auth(self.salesman))
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))

    def test_02_scenario_b_handwritten_manual_invoice_deducts_stock_once_and_allocates_payment_once(self):
        """Scenario B: Manual invoice with origin, attachment, 5% VAT, single stock deduction & payment allocation."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .inventory_service import get_location_balance

        wh_loc = StockLocation.get_warehouse_location(self.warehouse)
        initial_wh_eggs = get_location_balance(wh_loc, self.product)
        self.assertEqual(initial_wh_eggs, 7200)

        scan_file = SimpleUploadedFile(
            "handwritten_inv_101.png",
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRtest",
            content_type="image/png",
        )
        items_json = json.dumps([
            {
                "product_id": str(self.product.id),
                "country_of_origin_id": str(self.country_turkey.id),
                "packaging_unit_id": str(self.carton.id),
                "quantity": 2,
                "unit_price": "180.00",
                "discount": "10.00",
                "tax_rate": "5.00",
            }
        ])
        # Gross: 360.00, Disc: 10.00, Taxable: 350.00, VAT 5%: 17.50, Total: 367.50
        resp = self.client.post(
            "/api/v1/invoices/",
            {
                "invoice_number": "HW-2026-0101",
                "invoice_date": "2026-12-01",
                "customer_id": str(self.customer.id),
                "manual_entry_reason": "Handwritten paper invoice issued during route outage",
                "stock_treatment": self.ManualStockTreatment.DEDUCT_NOW,
                "warehouse_id": str(self.warehouse.id),
                "payment_mode": "CASH",
                "paid_amount": "200.00",
                "payment_date": "2026-12-01",
                "payment_reference": "RCPT-101",
                "idempotency_key": "MAN-IDEMP-0101",
                "items": items_json,
                "attachment": scan_file,
            },
            format="multipart",
            **self._auth(self.accountant),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        data = resp.data
        self.assertEqual(data["invoice_number"], "HW-2026-0101")
        self.assertEqual(data["source"], self.InvoiceSource.MANUAL)
        self.assertEqual(data["invoice_date"], "2026-12-01")
        self.assertEqual(data["customer_trn"], "100555666777003")
        self.assertEqual(Decimal(str(data["subtotal"])), Decimal("360.00"))
        self.assertEqual(Decimal(str(data["discount_amount"])), Decimal("10.00"))
        self.assertEqual(Decimal(str(data["taxable_amount"])), Decimal("350.00"))
        self.assertEqual(Decimal(str(data["tax_amount"])), Decimal("17.50"))
        self.assertEqual(Decimal(str(data["total_amount"])), Decimal("367.50"))
        self.assertEqual(Decimal(str(data["total_paid"])), Decimal("200.00"))
        self.assertEqual(Decimal(str(data["outstanding_balance"])), Decimal("167.50"))
        self.assertEqual(data["status"], InvoiceStatus.PARTIALLY_PAID)
        self.assertEqual(data["items"][0]["country_of_origin_name"], "Turkey")

        # Stock deducted exactly once: 7200 - (2 * 360) = 6480 eggs
        self.assertEqual(get_location_balance(wh_loc, self.product), 6480)
        self.assertEqual(StockMovement.objects.filter(reference_number="MINV-HW-2026-0101").count(), 1)

        # Payment & allocation created exactly once
        self.assertEqual(Payment.objects.filter(customer=self.customer).count(), 1)
        self.assertEqual(PaymentAllocation.objects.filter(invoice_id=data["id"]).count(), 1)

        # Idempotent retry returns same invoice without deducting stock or payment twice
        retry = self.client.post(
            "/api/v1/invoices/",
            {
                "invoice_number": "HW-2026-0101",
                "invoice_date": "2026-12-01",
                "customer_id": str(self.customer.id),
                "manual_entry_reason": "Handwritten paper invoice issued during route outage",
                "stock_treatment": self.ManualStockTreatment.DEDUCT_NOW,
                "warehouse_id": str(self.warehouse.id),
                "payment_mode": "CASH",
                "paid_amount": "200.00",
                "idempotency_key": "MAN-IDEMP-0101",
                "items": items_json,
            },
            format="multipart",
            **self._auth(self.accountant),
        )
        self.assertEqual(retry.status_code, status.HTTP_201_CREATED)
        self.assertEqual(retry.data["id"], data["id"])
        self.assertEqual(get_location_balance(wh_loc, self.product), 6480)
        self.assertEqual(Payment.objects.filter(customer=self.customer).count(), 1)

        # Clean up uploaded file
        inv_obj = Invoice.objects.get(id=data["id"])
        if inv_obj.attachment:
            inv_obj.attachment.delete(save=False)

    def test_03_scenario_c_existing_sale_prevents_duplicate_and_reconciles_safely(self):
        """Scenario C: Existing sale cannot be double-invoiced; reconcile attaches paper ref without duplicating stock/sales/payments."""
        from .inventory_service import get_location_balance

        sale_resp = self.client.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.carton.id),
                        "quantity": 1,
                        "unit_price": "180.00",
                    }
                ],
            },
            format="json",
            **self._auth(self.salesman),
        )
        self.assertEqual(sale_resp.status_code, status.HTTP_201_CREATED)
        order_id = sale_resp.data["order"]["id"]
        existing_inv_id = sale_resp.data["invoice"]["id"]

        sm_loc = StockLocation.get_salesman_location(self.salesman)
        bal_after_sale = get_location_balance(sm_loc, self.product)
        inv_count_before = Invoice.objects.count()
        mov_count_before = StockMovement.objects.count()

        # Attempting to create a second manual invoice linked to the already-invoiced SalesOrder is blocked
        dup_link_resp = self.client.post(
            "/api/v1/invoices/",
            {
                "invoice_number": "HW-DUP-LINK-01",
                "invoice_date": "2026-12-04",
                "customer_id": str(self.customer.id),
                "manual_entry_reason": "Already sold in CRM",
                "stock_treatment": self.ManualStockTreatment.ALREADY_DEDUCTED,
                "sales_order_id": order_id,
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.carton.id),
                        "quantity": 1,
                        "unit_price": "180.00",
                    }
                ],
            },
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(dup_link_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Invoice.objects.count(), inv_count_before)
        self.assertEqual(StockMovement.objects.count(), mov_count_before)

        # Reconcile handwritten reference safely onto the existing automatic invoice
        rec_resp = self.client.post(
            f"/api/v1/invoices/{existing_inv_id}/reconcile-manual/",
            {
                "external_reference": "HW-PAPER-778",
                "reason": "Reconciled paper slip issued to driver at store",
            },
            format="json",
            **self._auth(self.manager),
        )
        self.assertEqual(rec_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(rec_resp.data["external_reference"], "HW-PAPER-778")
        self.assertEqual(Invoice.objects.count(), inv_count_before)
        self.assertEqual(StockMovement.objects.count(), mov_count_before)
        self.assertEqual(get_location_balance(sm_loc, self.product), bal_after_sale)

        # Also: ALREADY_DEDUCTED without linked order requires explicit confirmation, and creates zero StockMovements
        unconfirmed = self.client.post(
            "/api/v1/invoices/",
            {
                "invoice_number": "HW-NO-CONF-01",
                "invoice_date": "2026-12-04",
                "customer_id": str(self.customer.id),
                "manual_entry_reason": "Historical paper bill",
                "stock_treatment": self.ManualStockTreatment.ALREADY_DEDUCTED,
                "confirm_already_deducted": False,
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.carton.id),
                        "quantity": 1,
                        "unit_price": "180.00",
                    }
                ],
            },
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(unconfirmed.status_code, status.HTTP_400_BAD_REQUEST)

        confirmed = self.client.post(
            "/api/v1/invoices/",
            {
                "invoice_number": "HW-CONF-02",
                "invoice_date": "2026-12-03",
                "customer_id": str(self.customer.id),
                "manual_entry_reason": "Prior stock deduction confirmed by warehouse count",
                "stock_treatment": self.ManualStockTreatment.ALREADY_DEDUCTED,
                "confirm_already_deducted": True,
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.carton.id),
                        "quantity": 1,
                        "unit_price": "180.00",
                    }
                ],
            },
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(confirmed.status_code, status.HTTP_201_CREATED)
        self.assertEqual(StockMovement.objects.count(), mov_count_before)

    def test_04_scenario_d_duplicate_invoice_number_blocked_across_auto_and_manual(self):
        """Scenario D: Duplicate invoice numbers (case-insensitive) are blocked across Automatic & Manual invoices."""
        auto_resp = self.client.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.carton.id),
                        "quantity": 1,
                        "unit_price": "180.00",
                    }
                ],
            },
            format="json",
            **self._auth(self.salesman),
        )
        auto_num = auto_resp.data["invoice"]["invoice_number"]

        # Check-number reports unavailable for automatic invoice number
        chk = self.client.get(
            f"/api/v1/invoices/check-number/?invoice_number={auto_num.lower()}",
            **self._auth(self.owner),
        )
        self.assertEqual(chk.status_code, status.HTTP_200_OK)
        self.assertFalse(chk.data["available"])

        # Creating a manual invoice with the automatic invoice's number is rejected
        dup_auto = self.client.post(
            "/api/v1/invoices/",
            {
                "invoice_number": auto_num.lower(),
                "invoice_date": "2026-12-04",
                "customer_id": str(self.customer.id),
                "manual_entry_reason": "Duplicate test",
                "stock_treatment": self.ManualStockTreatment.ALREADY_DEDUCTED,
                "confirm_already_deducted": True,
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.carton.id),
                        "quantity": 1,
                        "unit_price": "180.00",
                    }
                ],
            },
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(dup_auto.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already exists", str(dup_auto.data))

        # Create manual invoice HW-UNIQ-900, then block duplicate HW-UNIQ-900
        m1 = self.client.post(
            "/api/v1/invoices/",
            {
                "invoice_number": "HW-UNIQ-900",
                "invoice_date": "2026-12-04",
                "customer_id": str(self.customer.id),
                "manual_entry_reason": "Unique invoice",
                "stock_treatment": self.ManualStockTreatment.ALREADY_DEDUCTED,
                "confirm_already_deducted": True,
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.carton.id),
                        "quantity": 1,
                        "unit_price": "180.00",
                    }
                ],
            },
            format="json",
            **self._auth(self.manager),
        )
        self.assertEqual(m1.status_code, status.HTTP_201_CREATED)

        m2 = self.client.post(
            "/api/v1/invoices/",
            {
                "invoice_number": "hw-uniq-900",
                "invoice_date": "2026-12-04",
                "customer_id": str(self.customer.id),
                "manual_entry_reason": "Duplicate attempt",
                "stock_treatment": self.ManualStockTreatment.ALREADY_DEDUCTED,
                "confirm_already_deducted": True,
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.carton.id),
                        "quantity": 1,
                        "unit_price": "180.00",
                    }
                ],
            },
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(m2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_05_permissions_delete_protection_audit_edit_and_attachment_security(self):
        """Enforces role permissions, blocks invoice deletion, logs edits, and rejects unsafe attachments."""
        from django.core.files.uploadedfile import SimpleUploadedFile

        # Salesman and Warehouse cannot create manual invoices
        for forbidden in (self.salesman, self.warehouse_user):
            resp = self.client.post(
                "/api/v1/invoices/",
                {
                    "invoice_number": "HW-FORBID-01",
                    "invoice_date": "2026-12-04",
                    "customer_id": str(self.customer.id),
                    "manual_entry_reason": "Unauthorized",
                    "stock_treatment": self.ManualStockTreatment.ALREADY_DEDUCTED,
                    "confirm_already_deducted": True,
                    "items": [{"product_id": str(self.product.id), "quantity": 1, "unit_price": "180.00"}],
                },
                format="json",
                **self._auth(forbidden),
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # Unsafe .sh attachment rejected
        evil_file = SimpleUploadedFile("script.sh", b"#!/bin/sh", content_type="text/plain")
        bad_att = self.client.post(
            "/api/v1/invoices/",
            {
                "invoice_number": "HW-BADFILE-01",
                "invoice_date": "2026-12-04",
                "customer_id": str(self.customer.id),
                "manual_entry_reason": "Bad file test",
                "stock_treatment": self.ManualStockTreatment.ALREADY_DEDUCTED,
                "confirm_already_deducted": True,
                "items": json.dumps([{"product_id": str(self.product.id), "quantity": 1, "unit_price": "180.00"}]),
                "attachment": evil_file,
            },
            format="multipart",
            **self._auth(self.owner),
        )
        self.assertEqual(bad_att.status_code, status.HTTP_400_BAD_REQUEST)

        # Create valid manual invoice then test edit audit log & delete block
        created = self.client.post(
            "/api/v1/invoices/",
            {
                "invoice_number": "HW-AUDIT-500",
                "invoice_date": "2026-12-04",
                "customer_id": str(self.customer.id),
                "manual_entry_reason": "Initial paper entry",
                "stock_treatment": self.ManualStockTreatment.ALREADY_DEDUCTED,
                "confirm_already_deducted": True,
                "items": [{"product_id": str(self.product.id), "quantity": 1, "unit_price": "180.00"}],
            },
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        inv_id = created.data["id"]

        # DELETE blocked even for Owner
        del_resp = self.client.delete(f"/api/v1/invoices/{inv_id}/", **self._auth(self.owner))
        self.assertIn(del_resp.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_405_METHOD_NOT_ALLOWED))
        self.assertTrue(Invoice.objects.filter(id=inv_id).exists())

        # Controlled edit by Accountant updates notes & logs audit history
        patch_resp = self.client.patch(
            f"/api/v1/invoices/{inv_id}/",
            {
                "notes": "Corrected delivery area note",
                "edit_reason": "Added missing driver note",
            },
            format="json",
            **self._auth(self.accountant),
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["updated_by"], self.accountant.id)
        self.assertGreaterEqual(len(patch_resp.data["audit_logs"]), 2)

    def test_06_company_trn_config_pdf_history_filters_and_daily_sales_report(self):
        """Verified Company TRN configuration applies to PDFs, and history filters + CSV report include manual invoices."""
        # Configure verified TRN
        cfg_resp = self.client.patch(
            "/api/v1/sales/config/",
            {
                "company_name": "Jadeed Al Jazeera Egg Trading LLC",
                "company_trn": "104999888777003",
                "is_trn_verified": True,
            },
            format="json",
            **self._auth(self.owner),
        )
        self.assertEqual(cfg_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(cfg_resp.data["company_trn"], "104999888777003")

        # Create 1 automatic + 1 manual invoice
        self.client.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "items": [{"product_id": str(self.product.id), "packaging_unit_id": str(self.carton.id), "quantity": 1, "unit_price": "180.00"}],
            },
            format="json",
            **self._auth(self.salesman),
        )
        man_resp = self.client.post(
            "/api/v1/invoices/",
            {
                "invoice_number": "HW-RPT-001",
                "invoice_date": "2026-12-04",
                "customer_id": str(self.customer.id),
                "manual_entry_reason": "Report verification",
                "stock_treatment": self.ManualStockTreatment.ALREADY_DEDUCTED,
                "confirm_already_deducted": True,
                "items": [{"product_id": str(self.product.id), "packaging_unit_id": str(self.carton.id), "quantity": 1, "unit_price": "180.00"}],
            },
            format="json",
            **self._auth(self.accountant),
        )
        self.assertEqual(man_resp.status_code, status.HTTP_201_CREATED)
        man_id = man_resp.data["id"]

        # PDF generation succeeds
        pdf_resp = self.client.get(f"/api/v1/invoices/{man_id}/pdf/", **self._auth(self.accountant))
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))

        # Filter by source=MANUAL and PaymentsPage open-invoice filter (customer + comma-separated status)
        filt_manual = self.client.get("/api/v1/invoices/?source=MANUAL", **self._auth(self.owner))
        self.assertEqual(filt_manual.status_code, status.HTTP_200_OK)
        self.assertTrue(all(r["source"] == "MANUAL" for r in filt_manual.data))

        open_invs = self.client.get(
            f"/api/v1/invoices/?customer={self.customer.id}&status=ISSUED,PARTIALLY_PAID",
            **self._auth(self.accountant),
        )
        self.assertEqual(open_invs.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(open_invs.data), 2)

        # Daily Sales CSV Report includes both Automatic and Manual invoices with verified TRN
        csv_resp = self.client.get("/api/v1/reports/daily-sales/", **self._auth(self.accountant))
        self.assertEqual(csv_resp.status_code, status.HTTP_200_OK)
        csv_text = csv_resp.content.decode("utf-8")
        self.assertIn("HW-RPT-001", csv_text)
        self.assertIn("Manual", csv_text)
        self.assertIn("Automatic", csv_text)
        self.assertIn("104999888777003", csv_text)


class CashCreditInvoicePaymentModeTests(TestCase):
    """
    Comprehensive tests for Cash / Credit payment mode across Manual and Automatic
    (Direct Van Sale & Order Delivery) invoices, idempotent retries, receivables,
    daily cash closing, cash handover, finance overview, PDF, and CSV reports.
    """

    def setUp(self):
        self.client = APIClient()
        from .models import InvoicePaymentMode, InvoiceSource, ManualStockTreatment

        self.InvoicePaymentMode = InvoicePaymentMode
        self.InvoiceSource = InvoiceSource
        self.ManualStockTreatment = ManualStockTreatment

        self.owner = User.objects.create_user(
            email="owner_cc@jadeed.ae",
            password="Password123!",
            first_name="Owner",
            last_name="CC",
            role=UserRole.OWNER,
        )
        self.manager = User.objects.create_user(
            email="manager_cc@jadeed.ae",
            password="Password123!",
            first_name="Manager",
            last_name="CC",
            role=UserRole.MANAGER,
        )
        self.accountant = User.objects.create_user(
            email="acc_cc@jadeed.ae",
            password="Password123!",
            first_name="Accountant",
            last_name="CC",
            role=UserRole.ACCOUNTANT,
        )
        self.salesman = User.objects.create_user(
            email="sales_cc@jadeed.ae",
            password="Password123!",
            first_name="Bilal",
            last_name="Driver",
            role=UserRole.SALESMAN,
        )

        self.customer = Customer.objects.create(
            customer_code="CUST-CC-01",
            name="Emirates Fresh Mart",
            contact_person="Hassan",
            phone="+971509988776",
            area="Deira, Dubai",
            address="Block B, Market",
            assigned_salesman=self.salesman,
        )
        self.warehouse = Warehouse.objects.create(
            name="Al Aweer Depot CC",
            location="Al Aweer, Dubai",
        )
        self.product = Product.objects.create(
            product_code="PRD-CC-01",
            name="Brown Eggs Large",
            egg_type=EggType.BROWN,
            size=EggSize.LARGE,
        )
        self.carton, _ = PackagingUnit.objects.get_or_create(
            name=PackagingUnitType.CARTON,
            defaults={"eggs_per_unit": 360},
        )
        ProductPrice.objects.create(
            product=self.product,
            packaging_unit=self.carton,
            selling_price=Decimal("200.00"),
            purchase_price=Decimal("150.00"),
        )

        receive_stock(
            product=self.product,
            warehouse=self.warehouse,
            batch_number="BATCH-CC-001",
            quantity=20,
            packaging_unit=self.carton,
            created_by=self.owner,
        )
        transfer_to_salesman(
            salesman_user=self.salesman,
            warehouse=self.warehouse,
            product=self.product,
            quantity=8,
            packaging_unit=self.carton,
            created_by=self.owner,
        )

    def _auth(self, user):
        refresh = RefreshToken.for_user(user)
        return {"HTTP_AUTHORIZATION": f"Bearer {str(refresh.access_token)}"}

    def test_01_direct_sale_cash_records_payment_updates_closing_and_handover(self):
        """Cash direct sale records immediate CASH Payment, marks invoice PAID, updates daily closing & handover."""
        from .closing_service import generate_daily_closing_preview
        from .finance_service import get_finance_overview_data
        from .payment_service import create_cash_handover, get_customer_account_balance

        # 1 carton * 200.00 + 5% VAT = 210.00 AED
        resp = self.client.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": "CASH",
                "idempotency_key": "CC-DIRECT-CASH-001",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.carton.id),
                        "quantity": 1,
                        "unit_price": "200.00",
                    }
                ],
            },
            format="json",
            **self._auth(self.salesman),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        inv_data = resp.data["invoice"]
        self.assertEqual(inv_data["source"], self.InvoiceSource.AUTOMATIC)
        self.assertEqual(inv_data["payment_mode"], self.InvoicePaymentMode.CASH)
        self.assertEqual(inv_data["payment_mode_display"], "Cash")
        self.assertEqual(inv_data["status"], InvoiceStatus.PAID)
        self.assertEqual(Decimal(str(inv_data["total_amount"])), Decimal("210.00"))
        self.assertEqual(Decimal(str(inv_data["total_paid"])), Decimal("210.00"))
        self.assertEqual(Decimal(str(inv_data["outstanding_balance"])), Decimal("0.00"))

        # Single confirmed CASH payment & allocation created
        payments = Payment.objects.filter(customer=self.customer, status=PaymentStatus.CONFIRMED)
        self.assertEqual(payments.count(), 1)
        pay = payments.first()
        self.assertEqual(pay.payment_method, PaymentMethod.CASH)
        self.assertEqual(pay.amount, Decimal("210.00"))
        self.assertEqual(pay.received_by_id, self.salesman.id)
        self.assertEqual(PaymentAllocation.objects.filter(payment=pay, invoice_id=inv_data["id"]).count(), 1)

        # Customer balance has 0 outstanding receivable
        bal = get_customer_account_balance(self.customer)
        self.assertEqual(bal["total_invoiced"], Decimal("210.00"))
        self.assertEqual(bal["total_payments"], Decimal("210.00"))
        self.assertEqual(bal["outstanding_receivables"], Decimal("0.00"))

        # Daily closing preview shows cash_collected = 210.00, expected_cash = 210.00, credit_sales = 0.00
        preview = generate_daily_closing_preview(self.salesman)
        self.assertEqual(preview["sales"]["total_sales"], Decimal("210.00"))
        self.assertEqual(preview["sales"]["credit_sales"], Decimal("0.00"))
        self.assertEqual(preview["sales"]["cash_invoices_total"], Decimal("210.00"))
        self.assertEqual(preview["payments"]["cash_collected"], Decimal("210.00"))
        self.assertEqual(preview["payments"]["expected_cash"], Decimal("210.00"))

        # Cash handover includes this cash collection
        handover = create_cash_handover(self.salesman, actual_cash="210.00")
        self.assertEqual(handover.expected_cash, Decimal("210.00"))
        self.assertEqual(handover.difference, Decimal("0.00"))

        # Finance overview reflects cash invoice & cash collection
        fin = get_finance_overview_data(period="today", requesting_user=self.accountant)
        self.assertEqual(fin["sales"]["cash_invoices_count"], 1)
        self.assertEqual(fin["sales"]["credit_invoices_count"], 0)
        self.assertEqual(Decimal(str(fin["collections"]["cash"])), Decimal("210.00"))

        # PDF generation succeeds for Cash invoice
        pdf_resp = self.client.get(f"/api/v1/invoices/{inv_data['id']}/pdf/", **self._auth(self.salesman))
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))

    def test_02_direct_sale_credit_creates_receivable_without_cash_collection(self):
        """Credit direct sale creates ISSUED invoice & receivable without recording any cash collection."""
        from .closing_service import generate_daily_closing_preview
        from .payment_service import get_customer_account_balance

        resp = self.client.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": "CREDIT",
                "idempotency_key": "CC-DIRECT-CREDIT-001",
                "items": [
                    {
                        "product_id": str(self.product.id),
                        "packaging_unit_id": str(self.carton.id),
                        "quantity": 1,
                        "unit_price": "200.00",
                    }
                ],
            },
            format="json",
            **self._auth(self.salesman),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        inv_data = resp.data["invoice"]
        self.assertEqual(inv_data["payment_mode"], self.InvoicePaymentMode.CREDIT)
        self.assertEqual(inv_data["payment_mode_display"], "Credit")
        self.assertEqual(inv_data["status"], InvoiceStatus.ISSUED)
        self.assertEqual(Decimal(str(inv_data["total_paid"])), Decimal("0.00"))
        self.assertEqual(Decimal(str(inv_data["outstanding_balance"])), Decimal("210.00"))

        # Zero payments created
        self.assertEqual(Payment.objects.filter(customer=self.customer).count(), 0)

        # Customer balance shows 210.00 outstanding receivable
        bal = get_customer_account_balance(self.customer)
        self.assertEqual(bal["outstanding_receivables"], Decimal("210.00"))

        # Daily closing shows credit_sales = 210.00 and cash_collected = 0.00
        preview = generate_daily_closing_preview(self.salesman)
        self.assertEqual(preview["sales"]["credit_sales"], Decimal("210.00"))
        self.assertEqual(preview["sales"]["credit_invoices_total"], Decimal("210.00"))
        self.assertEqual(preview["payments"]["cash_collected"], Decimal("0.00"))
        self.assertEqual(preview["payments"]["expected_cash"], Decimal("0.00"))

        # PDF generation succeeds for Credit invoice
        pdf_resp = self.client.get(f"/api/v1/invoices/{inv_data['id']}/pdf/", **self._auth(self.salesman))
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))

        # Later collection settles the Credit invoice while preserving payment_mode=CREDIT
        pay_resp = self.client.post(
            "/api/v1/payments/",
            {
                "customer_id": str(self.customer.id),
                "amount": "210.00",
                "payment_method": "CASH",
                "allocations": [{"invoice_id": inv_data["id"], "amount": "210.00"}],
            },
            format="json",
            **self._auth(self.salesman),
        )
        self.assertEqual(pay_resp.status_code, status.HTTP_201_CREATED)
        inv_obj = Invoice.objects.get(id=inv_data["id"])
        self.assertEqual(inv_obj.status, InvoiceStatus.PAID)
        self.assertEqual(inv_obj.payment_mode, self.InvoicePaymentMode.CREDIT)
        self.assertEqual(inv_obj.outstanding_balance, Decimal("0.00"))

    def test_03_direct_sale_retry_prevents_duplicate_invoice_and_payment(self):
        """Retrying a Cash direct sale with the same idempotency_key (including 100-char keys) prevents duplicates."""
        long_key = "K" * 100
        payload = {
            "customer_id": str(self.customer.id),
            "payment_mode": "CASH",
            "idempotency_key": long_key,
            "items": [
                {
                    "product_id": str(self.product.id),
                    "packaging_unit_id": str(self.carton.id),
                    "quantity": 1,
                    "unit_price": "200.00",
                }
            ],
        }
        r1 = self.client.post("/api/v1/sales/direct/", payload, format="json", **self._auth(self.salesman))
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED, r1.data)

        r2 = self.client.post("/api/v1/sales/direct/", payload, format="json", **self._auth(self.salesman))
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED, r2.data)
        self.assertEqual(r1.data["invoice"]["id"], r2.data["invoice"]["id"])
        self.assertEqual(r1.data["order"]["id"], r2.data["order"]["id"])
        self.assertEqual(Invoice.objects.filter(customer=self.customer).count(), 1)
        self.assertEqual(Payment.objects.filter(customer=self.customer).count(), 1)
        self.assertEqual(StockMovement.objects.filter(movement_type=MovementType.SALE).count(), 1)

    def test_04_invalid_payment_mode_rejected_and_order_delivery_supports_cash_and_credit(self):
        """Invalid payment_mode on direct sale is rejected; order delivery supports CASH and CREDIT."""
        bad = self.client.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": "",
                "items": [{"product_id": str(self.product.id), "packaging_unit_id": str(self.carton.id), "quantity": 1, "unit_price": "200.00"}],
            },
            format="json",
            **self._auth(self.salesman),
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

        # Create & approve an order, then deliver with payment_mode=CASH
        order_resp = self.client.post(
            "/api/v1/orders/",
            {
                "customer_id": str(self.customer.id),
                "items": [{"product_id": str(self.product.id), "packaging_unit_id": str(self.carton.id), "quantity": 1, "unit_price": "200.00"}],
            },
            format="json",
            **self._auth(self.salesman),
        )
        self.assertEqual(order_resp.status_code, status.HTTP_201_CREATED)
        order_id = order_resp.data["id"]
        item_id = order_resp.data["items"][0]["id"]

        self.client.post(f"/api/v1/orders/{order_id}/approve/", {}, format="json", **self._auth(self.manager))
        deliv_resp = self.client.post(
            f"/api/v1/orders/{order_id}/deliver/",
            {
                "warehouse_id": str(self.warehouse.id),
                "payment_mode": "CASH",
                "items": [{"order_item_id": item_id, "quantity_delivered": 1}],
            },
            format="json",
            **self._auth(self.manager),
        )
        self.assertEqual(deliv_resp.status_code, status.HTTP_201_CREATED, deliv_resp.data)
        self.assertEqual(deliv_resp.data["invoice"]["payment_mode"], "CASH")
        self.assertEqual(deliv_resp.data["invoice"]["status"], InvoiceStatus.PAID)

    def test_05_reports_and_invoice_filters_distinguish_cash_and_credit_manual_and_auto(self):
        """Manager and Accountant can filter and distinguish Cash vs Credit across automatic and manual invoices."""
        # Auto Cash
        self.client.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": "CASH",
                "items": [{"product_id": str(self.product.id), "packaging_unit_id": str(self.carton.id), "quantity": 1, "unit_price": "200.00"}],
            },
            format="json",
            **self._auth(self.salesman),
        )
        # Auto Credit
        self.client.post(
            "/api/v1/sales/direct/",
            {
                "customer_id": str(self.customer.id),
                "payment_mode": "CREDIT",
                "items": [{"product_id": str(self.product.id), "packaging_unit_id": str(self.carton.id), "quantity": 1, "unit_price": "200.00"}],
            },
            format="json",
            **self._auth(self.salesman),
        )
        # Manual Cash
        m_cash = self.client.post(
            "/api/v1/invoices/",
            {
                "invoice_number": "HW-CC-CASH-01",
                "invoice_date": str(timezone.localdate()),
                "customer_id": str(self.customer.id),
                "manual_entry_reason": "Manual cash bill",
                "stock_treatment": self.ManualStockTreatment.ALREADY_DEDUCTED,
                "confirm_already_deducted": True,
                "payment_mode": "CASH",
                "items": [{"product_id": str(self.product.id), "packaging_unit_id": str(self.carton.id), "quantity": 1, "unit_price": "200.00"}],
            },
            format="json",
            **self._auth(self.accountant),
        )
        self.assertEqual(m_cash.status_code, status.HTTP_201_CREATED)
        self.assertEqual(m_cash.data["payment_mode"], "CASH")
        self.assertEqual(m_cash.data["status"], InvoiceStatus.PAID)

        # Manual Credit
        m_credit = self.client.post(
            "/api/v1/invoices/",
            {
                "invoice_number": "HW-CC-CRED-01",
                "invoice_date": str(timezone.localdate()),
                "customer_id": str(self.customer.id),
                "manual_entry_reason": "Manual credit bill",
                "stock_treatment": self.ManualStockTreatment.ALREADY_DEDUCTED,
                "confirm_already_deducted": True,
                "payment_mode": "CREDIT",
                "items": [{"product_id": str(self.product.id), "packaging_unit_id": str(self.carton.id), "quantity": 1, "unit_price": "200.00"}],
            },
            format="json",
            **self._auth(self.manager),
        )
        self.assertEqual(m_credit.status_code, status.HTTP_201_CREATED)
        self.assertEqual(m_credit.data["payment_mode"], "CREDIT")
        self.assertEqual(m_credit.data["status"], InvoiceStatus.ISSUED)

        # Filter API by payment_mode
        cash_list = self.client.get("/api/v1/invoices/?payment_mode=CASH", **self._auth(self.manager))
        self.assertEqual(cash_list.status_code, status.HTTP_200_OK)
        self.assertEqual(len(cash_list.data), 2)
        self.assertTrue(all(r["payment_mode"] == "CASH" for r in cash_list.data))

        credit_list = self.client.get("/api/v1/invoices/?payment_mode=CREDIT", **self._auth(self.accountant))
        self.assertEqual(credit_list.status_code, status.HTTP_200_OK)
        self.assertEqual(len(credit_list.data), 2)
        self.assertTrue(all(r["payment_mode"] == "CREDIT" for r in credit_list.data))

        # Daily Sales CSV Report includes Payment Mode column and supports payment_mode filtering
        csv_all = self.client.get("/api/v1/reports/daily-sales/", **self._auth(self.accountant))
        self.assertEqual(csv_all.status_code, status.HTTP_200_OK)
        text_all = csv_all.content.decode("utf-8")
        self.assertIn("Payment Mode", text_all)
        self.assertIn("HW-CC-CASH-01", text_all)
        self.assertIn("HW-CC-CRED-01", text_all)
        self.assertIn("Cash Invoices Count,2", text_all)
        self.assertIn("Credit Invoices Count,2", text_all)

        csv_cash = self.client.get("/api/v1/reports/daily-sales/?payment_mode=CASH", **self._auth(self.manager))
        text_cash = csv_cash.content.decode("utf-8")
        self.assertIn("HW-CC-CASH-01", text_cash)
        self.assertNotIn("HW-CC-CRED-01", text_cash)








