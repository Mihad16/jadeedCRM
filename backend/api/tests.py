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
from django.test import Client, TestCase
from rest_framework import status
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from .models import (
    Customer,
    CustomerType,
    EggSize,
    EggType,
    PackagingUnit,
    PackagingUnitType,
    Product,
    ProductPrice,
    Supplier,
    UserRole,
)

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
        """Manager can update customer details."""
        resp = self.client.patch(
            f"/api/v1/customers/{self.customer_a.id}/",
            data=json.dumps({
                "name": "Supermarket One Renamed",
                "credit_limit": "7500.00",
                "area": "Deira Clock Tower",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.manager_token}",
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
        """Salesman creating customer automatically assigns himself."""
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
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        created = Customer.objects.get(id=resp.json()["id"])
        self.assertEqual(created.assigned_salesman, self.salesman_a)

    def test_salesman_cannot_modify_credit_limit_or_reassign(self):
        """Security: Salesman cannot alter credit limit or reassign customer."""
        # Attempt to change credit limit
        resp = self.client.patch(
            f"/api/v1/customers/{self.customer_a.id}/",
            data=json.dumps({"credit_limit": "99999.00"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Attempt to reassign salesman
        resp_reassign = self.client.patch(
            f"/api/v1/customers/{self.customer_a.id}/",
            data=json.dumps({"assigned_salesman": self.salesman_b.id}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.salesman_a_token}",
        )
        self.assertEqual(resp_reassign.status_code, status.HTTP_400_BAD_REQUEST)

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
            address="Al Ain, UAE",
        )

    def tearDown(self):
        cache.clear()

    def test_owner_crud_supplier(self):
        """Owner can create, retrieve, update, and delete suppliers."""
        # Create
        resp = self.client.post(
            "/api/v1/suppliers/",
            data=json.dumps({
                "supplier_code": "SUP-102",
                "name": "Gulf Hatchery",
                "phone": "+97172284000",
                "email": "orders@gulfhatchery.ae",
                "address": "Ras Al Khaimah",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        # Update
        patch_resp = self.client.patch(
            f"/api/v1/suppliers/{self.supplier.id}/",
            data=json.dumps({"contact_person": "Eng. Tariq"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.owner_token}",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.supplier.refresh_from_db()
        self.assertEqual(self.supplier.contact_person, "Eng. Tariq")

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

