"""
Role-based permission classes for Jadeed Al Jazeera CRM — Day 2 & Day 3.

Enforces role boundaries at the API layer. Roles:
  - OWNER
  - MANAGER
  - SALESMAN
  - WAREHOUSE
  - ACCOUNTANT
"""

from rest_framework.permissions import BasePermission
from .models import PurchaseOrderStatus, UserRole


class BaseRolePermission(BasePermission):
    """Base class requiring authentication and an active user account."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
        )


class IsOwner(BaseRolePermission):
    """Allows access only to users with the OWNER role."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role == UserRole.OWNER


class IsManager(BaseRolePermission):
    """Allows access only to users with the MANAGER role."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role == UserRole.MANAGER


class IsOwnerOrManager(BaseRolePermission):
    """Allows access to users with either OWNER or MANAGER role."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role in (UserRole.OWNER, UserRole.MANAGER)


class IsSalesman(BaseRolePermission):
    """Allows access only to users with the SALESMAN role."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role == UserRole.SALESMAN


class IsWarehouse(BaseRolePermission):
    """Allows access only to users with the WAREHOUSE role."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role == UserRole.WAREHOUSE


class IsAccountant(BaseRolePermission):
    """Allows access only to users with the ACCOUNTANT role."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role == UserRole.ACCOUNTANT


class IsUserManagementAllowed(BaseRolePermission):
    """
    User management access policy:
      - OWNER: Can perform all actions (list, create, retrieve, update, delete)
      - MANAGER: Can list, retrieve, create and update operational roles
                 (SALESMAN, WAREHOUSE, ACCOUNTANT), but cannot manage OWNER/MANAGER
      - Others: Denied (403)
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role in (UserRole.OWNER, UserRole.MANAGER)

    def has_object_permission(self, request, view, obj):
        if not super().has_permission(request, view):
            return False

        # OWNER has full authority over all user objects
        if request.user.role == UserRole.OWNER:
            return True

        # MANAGER can only view/manage operational staff (not owner or other managers)
        if request.user.role == UserRole.MANAGER:
            # Manager cannot touch OWNER or other MANAGER records
            if obj.role in (UserRole.OWNER, UserRole.MANAGER):
                # Manager may only view their own profile via this endpoint, not edit it
                if obj.id == request.user.id and request.method in ("GET", "HEAD", "OPTIONS"):
                    return True
                return False
            return True

        return False


# ===========================================================================
# Day 3: Customer, Supplier & Product Permissions
# ===========================================================================
class IsCustomerPermission(BaseRolePermission):
    """
    Customer permission policy (Centralized Owner-Only Management):
      - OWNER: Full view / create / edit / activate / deactivate / safe delete.
      - MANAGER, ACCOUNTANT: Read-only access (needed for orders, invoices, payments, statements).
      - SALESMAN: Read-only access to their assigned customers.
      - WAREHOUSE: Denied (403).
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False

        # Warehouse staff does not manage or view customers
        if request.user.role == UserRole.WAREHOUSE:
            return False

        if request.method in ("GET", "HEAD", "OPTIONS"):
            return request.user.role in (
                UserRole.OWNER,
                UserRole.MANAGER,
                UserRole.ACCOUNTANT,
                UserRole.SALESMAN,
            )

        # Create, update, activate/deactivate, delete: OWNER only
        return request.user.role == UserRole.OWNER

    def has_object_permission(self, request, view, obj):
        if not super().has_permission(request, view):
            return False

        if request.user.role == UserRole.OWNER:
            return True

        if request.method in ("GET", "HEAD", "OPTIONS"):
            if request.user.role in (UserRole.MANAGER, UserRole.ACCOUNTANT):
                return True
            if request.user.role == UserRole.SALESMAN:
                return obj.assigned_salesman_id == request.user.id

        return False


class IsSupplierPermission(BaseRolePermission):
    """
    Supplier permission policy (Centralized Owner-Only Management):
      - OWNER: Full view / create / edit / activate / deactivate / safe delete.
      - MANAGER, ACCOUNTANT, WAREHOUSE: Read-only access (for POs, bills, receiving).
      - SALESMAN: Denied (403).
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False

        # Salesmen do not deal with suppliers
        if request.user.role == UserRole.SALESMAN:
            return False

        if request.method in ("GET", "HEAD", "OPTIONS"):
            return request.user.role in (
                UserRole.OWNER,
                UserRole.MANAGER,
                UserRole.ACCOUNTANT,
                UserRole.WAREHOUSE,
            )

        # Create, update, activate/deactivate, delete: OWNER only
        return request.user.role == UserRole.OWNER


class IsProductCatalogAdminOrReadOnly(BaseRolePermission):
    """
    Product & Packaging Unit permission policy:
      - All authenticated users: Read-only (GET, HEAD, OPTIONS).
      - Write (POST, PUT, PATCH, DELETE): OWNER and MANAGER only.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False

        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True

        return request.user.role in (UserRole.OWNER, UserRole.MANAGER)


class IsPriceAdminOrReadOnly(BaseRolePermission):
    """
    Product Price matrix permission policy:
      - All authenticated users: Read-only.
      - Write: OWNER, MANAGER, and ACCOUNTANT.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False

        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True

        return request.user.role in (
            UserRole.OWNER,
            UserRole.MANAGER,
            UserRole.ACCOUNTANT,
        )


# ===========================================================================
# Day 4: Inventory, Stock & Movement Permissions
# ===========================================================================
class IsWarehouseStockViewAllowed(BaseRolePermission):
    """
    Central Warehouse Stock and Inventory Summary view permissions:
      - OWNER, MANAGER, WAREHOUSE, ACCOUNTANT: Full access.
      - SALESMAN: Strictly forbidden (403). Salesmen must only view their own van stock.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False

        if request.user.role == UserRole.SALESMAN:
            return False

        return request.user.role in (
            UserRole.OWNER,
            UserRole.MANAGER,
            UserRole.WAREHOUSE,
            UserRole.ACCOUNTANT,
        )


class IsWarehouseAdminOrReadOnly(BaseRolePermission):
    """
    Warehouse definition policy:
      - Authenticated users: Read-only.
      - OWNER and MANAGER: Create, update, deactivate warehouses.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False

        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True

        return request.user.role in (UserRole.OWNER, UserRole.MANAGER)


class IsStockReceivingAllowed(BaseRolePermission):
    """
    Stock receiving into warehouse depots:
      - OWNER, MANAGER, and WAREHOUSE staff.
      - SALESMAN and ACCOUNTANT are forbidden.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role in (
            UserRole.OWNER,
            UserRole.MANAGER,
            UserRole.WAREHOUSE,
        )


class IsStockTransferAllowed(BaseRolePermission):
    """
    Stock allocation / transfer from warehouse to salesman van:
      - OWNER, MANAGER, and WAREHOUSE staff.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role in (
            UserRole.OWNER,
            UserRole.MANAGER,
            UserRole.WAREHOUSE,
        )


class IsReturnRequestAllowed(BaseRolePermission):
    """
    Salesman stock returns:
      - Creation: SALESMAN (for self), OWNER, MANAGER, WAREHOUSE.
      - Confirmation/Approval: OWNER, MANAGER, WAREHOUSE.
      - Salesmen cannot approve or confirm return requests.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False

        # Everyone authenticated can view or create according to their scope
        if request.method in ("GET", "POST", "HEAD", "OPTIONS"):
            return True

        # Confirmations/Approvals restricted to warehouse supervisors and managers
        return request.user.role in (
            UserRole.OWNER,
            UserRole.MANAGER,
            UserRole.WAREHOUSE,
        )


class IsDamageReportAllowed(BaseRolePermission):
    """
    Damage recording policy:
      - OWNER, MANAGER, WAREHOUSE, and SALESMAN can report damaged eggs.
      - ACCOUNTANT is read-only.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False

        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True

        return request.user.role in (
            UserRole.OWNER,
            UserRole.MANAGER,
            UserRole.WAREHOUSE,
            UserRole.SALESMAN,
        )


class IsAdjustmentAdmin(BaseRolePermission):
    """
    Physical inventory adjustments and cycle count audits:
      - OWNER and MANAGER only.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role in (UserRole.OWNER, UserRole.MANAGER)


class IsVanReturnAllowed(BaseRolePermission):
    """
    Van GRV & Damaged Stock Return workflow permissions:
      - SALESMAN: View & submit own van returns.
      - WAREHOUSE / ACCOUNTANT: View returns & record physical verification.
      - OWNER: Full access (direct create, verify, approve, reject, reverse).
      - MANAGER: View-only (cannot give final owner approval).
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return request.user.role in (
                UserRole.OWNER,
                UserRole.MANAGER,
                UserRole.WAREHOUSE,
                UserRole.ACCOUNTANT,
                UserRole.SALESMAN,
            )
        return request.user.role in (
            UserRole.OWNER,
            UserRole.WAREHOUSE,
            UserRole.ACCOUNTANT,
            UserRole.SALESMAN,
        )


class IsFinancialManagementPermission(BaseRolePermission):
    """
    Unified Financial Management page & API access:
      - OWNER and ACCOUNTANT only.
      - SALESMAN, MANAGER, and WAREHOUSE are strictly denied (403).
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role in (UserRole.OWNER, UserRole.ACCOUNTANT)


# ===========================================================================
# Day 5: Sales Orders, Deliveries & Invoices Permissions
# ===========================================================================
class IsSalesOrderPermission(BaseRolePermission):
    """
    Sales Order access policy:
      - OWNER, MANAGER: Full access (view, approve, cancel, edit).
      - SALESMAN: Create orders for assigned customers; view own orders.
      - WAREHOUSE: View approved orders requiring preparation; update to PREPARING / READY_FOR_DELIVERY.
      - ACCOUNTANT: Read-only access.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        # All authenticated roles can list or retrieve (scoped in get_queryset)
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        # Creation & workflow actions allowed for Salesmen, Owner, Manager, and Warehouse
        if request.method == "POST":
            return request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.SALESMAN, UserRole.WAREHOUSE)
        # Updates / Deletions restricted to Owner and Manager
        return request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.WAREHOUSE)

    def has_object_permission(self, request, view, obj):
        if not super().has_permission(request, view):
            return False
        if request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT):
            return True
        if request.user.role == UserRole.WAREHOUSE:
            # Warehouse can view approved/prep orders and mark prepared
            return True
        if request.user.role == UserRole.SALESMAN:
            return obj.salesman_id == request.user.id or (
                obj.customer.assigned_salesman_id == request.user.id
            )
        return False


class IsDeliveryPermission(BaseRolePermission):
    """
    Delivery access policy:
      - OWNER, MANAGER, WAREHOUSE: Can create, update, and dispatch deliveries.
      - SALESMAN: View assigned deliveries.
      - ACCOUNTANT: Read-only.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        return request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.WAREHOUSE, UserRole.SALESMAN)

    def has_object_permission(self, request, view, obj):
        if not super().has_permission(request, view):
            return False
        if request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.WAREHOUSE, UserRole.ACCOUNTANT):
            return True
        if request.user.role == UserRole.SALESMAN:
            return obj.salesman_id == request.user.id
        return False


class IsInvoicePermission(BaseRolePermission):
    """
    Commercial Tax Invoice policy (Automatic & Manual):
      - OWNER, MANAGER, ACCOUNTANT: View, create manual invoices, edit manual invoices, reconcile.
      - SALESMAN: Read-only for their own / assigned customers' invoices.
      - WAREHOUSE: Denied.
      - DELETE: Strictly forbidden for all roles to preserve finalized tax & accounting records.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.role == UserRole.WAREHOUSE:
            return False
        if request.method == "DELETE":
            return False
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        return request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT)

    def has_object_permission(self, request, view, obj):
        if not super().has_permission(request, view):
            return False
        if request.method == "DELETE":
            return False
        if request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT):
            return True
        if request.user.role == UserRole.SALESMAN:
            if request.method not in ("GET", "HEAD", "OPTIONS"):
                return False
            return (
                (obj.sales_order and obj.sales_order.salesman_id == request.user.id)
                or obj.stock_salesman_id == request.user.id
                or obj.customer.assigned_salesman_id == request.user.id
            )
        return False


# ===========================================================================
# Day 6: Payments, Handovers & Expenses Permissions
# ===========================================================================
class IsPaymentPermission(BaseRolePermission):
    """
    Payments access policy:
      - OWNER, MANAGER, ACCOUNTANT: Full access.
      - SALESMAN: Can record collections for assigned customers; view own collections.
      - WAREHOUSE: No access.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.role == UserRole.WAREHOUSE:
            return False
        if request.method == "POST":
            return request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT, UserRole.SALESMAN)
        return True

    def has_object_permission(self, request, view, obj):
        if not super().has_permission(request, view):
            return False
        if request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT):
            return True
        if request.user.role == UserRole.SALESMAN:
            return obj.received_by_id == request.user.id or obj.customer.assigned_salesman_id == request.user.id
        return False


class IsCashHandoverPermission(BaseRolePermission):
    """
    Cash Handover policy:
      - OWNER, MANAGER: View all, confirm receipt.
      - SALESMAN: Create own handovers, view own handovers.
      - ACCOUNTANT: View all.
      - WAREHOUSE: No access.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.role == UserRole.WAREHOUSE:
            return False
        if request.method == "POST":
            return request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.SALESMAN)
        return True

    def has_object_permission(self, request, view, obj):
        if not super().has_permission(request, view):
            return False
        if request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT):
            return True
        if request.user.role == UserRole.SALESMAN:
            return obj.salesman_id == request.user.id
        return False


class IsExpensePermission(BaseRolePermission):
    """
    Expense policy:
      - OWNER, MANAGER: Full access (record, approve, reject).
      - SALESMAN: Record own expenses, view own expenses.
      - ACCOUNTANT: View all, record.
      - WAREHOUSE: No access.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.role == UserRole.WAREHOUSE:
            return False
        if request.method == "POST":
            return request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT, UserRole.SALESMAN)
        return True

    def has_object_permission(self, request, view, obj):
        if not super().has_permission(request, view):
            return False
        if request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT):
            return True
        if request.user.role == UserRole.SALESMAN:
            return obj.recorded_by_id == request.user.id
        return False


class IsFinancialDashboardPermission(BaseRolePermission):
    """
    Financial reports & executive dashboard:
      - OWNER, MANAGER, ACCOUNTANT: Full access (Manager scoped in service).
      - SALESMAN, WAREHOUSE: Forbidden.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT)


class IsBillPermission(BaseRolePermission):
    """
    Vendor Bills & AP permissions:
      - OWNER, ACCOUNTANT: Full management and payment recording.
      - MANAGER: Read-only access to bills.
      - SALESMAN, WAREHOUSE: Forbidden (403).
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.role in (UserRole.SALESMAN, UserRole.WAREHOUSE):
            return False
        if request.method in ["GET", "HEAD", "OPTIONS"]:
            return request.user.role in (UserRole.OWNER, UserRole.ACCOUNTANT, UserRole.MANAGER)
        return request.user.role in (UserRole.OWNER, UserRole.ACCOUNTANT)

    def has_object_permission(self, request, view, obj):
        if not super().has_permission(request, view):
            return False
        if request.user.role in (UserRole.SALESMAN, UserRole.WAREHOUSE):
            return False
        if request.method in ["GET", "HEAD", "OPTIONS"]:
            return request.user.role in (UserRole.OWNER, UserRole.ACCOUNTANT, UserRole.MANAGER)
        return request.user.role in (UserRole.OWNER, UserRole.ACCOUNTANT)


class IsDailyClosingPermission(BaseRolePermission):
    """
    Daily Closing permissions policy:
      - OWNER, MANAGER, ACCOUNTANT: Full view, review (approve/reject), reopening.
      - SALESMAN: Can create, preview, submit, and view their OWN daily closings.
      - WAREHOUSE: Denied.
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.role == UserRole.WAREHOUSE:
            return False
        return request.user.role in (
            UserRole.OWNER,
            UserRole.MANAGER,
            UserRole.ACCOUNTANT,
            UserRole.SALESMAN,
        )

    def has_object_permission(self, request, view, obj):
        if not super().has_permission(request, view):
            return False
        if request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT):
            return True
        if request.user.role == UserRole.SALESMAN:
            return obj.salesman_id == request.user.id
        return False


# ===========================================================================
# Phase 1: Purchase Order Permissions
# ===========================================================================
class IsPurchaseOrderPermission(BaseRolePermission):
    """
    Role-based permissions for Purchase Orders:
      - OWNER: Full access.
      - MANAGER: Full operational access (create, manage drafts, submit, approve, reject, cancel).
      - ACCOUNTANT: Create and view purchase orders, manage drafts. Cannot approve or reject.
      - WAREHOUSE: Read-only access to approved/active orders for warehouse intake. Cannot create, edit, or approve.
      - SALESMAN: Strictly forbidden (403).
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False

        # SALESMAN is strictly forbidden from all purchase operations
        if request.user.role == UserRole.SALESMAN:
            return False

        # WAREHOUSE staff can only view (read-only)
        if request.user.role == UserRole.WAREHOUSE:
            return request.method in ("GET", "HEAD", "OPTIONS")

        # OWNER, MANAGER, ACCOUNTANT can list, view, create
        if request.method == "POST":
            return request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT)

        return True

    def has_object_permission(self, request, view, obj):
        if not super().has_permission(request, view):
            return False

        if request.user.role == UserRole.SALESMAN:
            return False

        if request.user.role == UserRole.WAREHOUSE:
            # Warehouse can only view approved, partially received, or completed orders
            if request.method not in ("GET", "HEAD", "OPTIONS"):
                return False
            return obj.status in [
                PurchaseOrderStatus.APPROVED,
                PurchaseOrderStatus.PARTIALLY_RECEIVED,
                PurchaseOrderStatus.COMPLETED,
            ]

        if request.user.role == UserRole.ACCOUNTANT:
            # Accountants can view all; can edit/delete/submit drafts; cannot approve/reject
            if request.method in ("GET", "HEAD", "OPTIONS"):
                return True
            if request.method in ("PUT", "PATCH", "DELETE"):
                return obj.status == PurchaseOrderStatus.DRAFT
            if request.method == "POST":
                action = getattr(view, "action", None)
                if action in ("submit", "cancel") and obj.status == PurchaseOrderStatus.DRAFT:
                    return True
                return False
            return False

        if request.user.role in (UserRole.OWNER, UserRole.MANAGER):
            return True

        return False


# ===========================================================================
# Dynamic Country of Origin, Origin Supplier & Origin Stock Permissions
# ===========================================================================
class IsOriginCountryAdminOrReadOnly(BaseRolePermission):
    """
    Country of Origin management:
      - OWNER, MANAGER: Create, edit, activate, deactivate countries.
      - WAREHOUSE, ACCOUNTANT: Read-only.
      - SALESMAN: Strictly forbidden (403).
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.role == UserRole.SALESMAN:
            return False
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return request.user.role in (
                UserRole.OWNER,
                UserRole.MANAGER,
                UserRole.WAREHOUSE,
                UserRole.ACCOUNTANT,
            )
        return request.user.role in (UserRole.OWNER, UserRole.MANAGER)


class IsOriginSupplierPermission(BaseRolePermission):
    """
    Origin Supplier management (Owner-Only write):
      - OWNER: Create, edit, activate, deactivate, delete suppliers.
      - MANAGER, WAREHOUSE, ACCOUNTANT: Read-only.
      - SALESMAN: Strictly forbidden (403).
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.role == UserRole.SALESMAN:
            return False
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return request.user.role in (
                UserRole.OWNER,
                UserRole.MANAGER,
                UserRole.WAREHOUSE,
                UserRole.ACCOUNTANT,
            )
        return request.user.role == UserRole.OWNER


class IsOriginEggGradeAdminOrReadOnly(BaseRolePermission):
    """
    Configurable Egg Size / Grade management:
      - OWNER, MANAGER: Create, edit, activate, deactivate egg sizes/grades.
      - WAREHOUSE, ACCOUNTANT: Read-only.
      - SALESMAN: Strictly forbidden (403).
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.role == UserRole.SALESMAN:
            return False
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return request.user.role in (
                UserRole.OWNER,
                UserRole.MANAGER,
                UserRole.WAREHOUSE,
                UserRole.ACCOUNTANT,
            )
        return request.user.role in (UserRole.OWNER, UserRole.MANAGER)


class IsOriginBrandProductAdminOrReadOnly(BaseRolePermission):
    """
    Origin Egg Brand / Product reference configuration:
      - OWNER, MANAGER: Create, edit, activate, deactivate.
      - WAREHOUSE, ACCOUNTANT: Read-only.
      - SALESMAN: Strictly forbidden (403).
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.role == UserRole.SALESMAN:
            return False
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return request.user.role in (
                UserRole.OWNER,
                UserRole.MANAGER,
                UserRole.WAREHOUSE,
                UserRole.ACCOUNTANT,
            )
        return request.user.role in (UserRole.OWNER, UserRole.MANAGER)


class IsOriginPackagingUnitAdminOrReadOnly(BaseRolePermission):
    """
    Origin Packaging Unit configuration:
      - OWNER, MANAGER: Create, edit, activate, deactivate.
      - WAREHOUSE, ACCOUNTANT: Read-only.
      - SALESMAN: Strictly forbidden (403).
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.role == UserRole.SALESMAN:
            return False
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return request.user.role in (
                UserRole.OWNER,
                UserRole.MANAGER,
                UserRole.WAREHOUSE,
                UserRole.ACCOUNTANT,
            )
        return request.user.role in (UserRole.OWNER, UserRole.MANAGER)


class IsOriginStockReceiptPermission(BaseRolePermission):
    """
    Origin Stock Shipment intake, viewing, editing & reversal:
      - OWNER, MANAGER: View, receive, edit (with audit trail), and reverse shipments.
      - WAREHOUSE: View and receive shipments ONLY (cannot edit or reverse, consistent with IsAdjustmentAdmin).
      - ACCOUNTANT: Read-only access to shipment records.
      - SALESMAN: Strictly forbidden (403).
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.role == UserRole.SALESMAN:
            return False
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return request.user.role in (
                UserRole.OWNER,
                UserRole.MANAGER,
                UserRole.WAREHOUSE,
                UserRole.ACCOUNTANT,
            )
        action = getattr(view, "action", None)
        if request.method == "POST" and action != "reverse":
            return request.user.role in (UserRole.OWNER, UserRole.MANAGER, UserRole.WAREHOUSE)
        # PUT, PATCH, DELETE, and POST .../reverse/ are strictly OWNER and MANAGER
        return request.user.role in (UserRole.OWNER, UserRole.MANAGER)


class IsOriginStockBalanceViewAllowed(BaseRolePermission):
    """
    Origin Stock Balance & Audit Trail view:
      - OWNER, MANAGER, WAREHOUSE, ACCOUNTANT: Read-only access.
      - SALESMAN: Strictly forbidden (403).
    """

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role in (
            UserRole.OWNER,
            UserRole.MANAGER,
            UserRole.WAREHOUSE,
            UserRole.ACCOUNTANT,
        )





