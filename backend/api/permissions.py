"""
Role-based permission classes for Jadeed Al Jazeera CRM.

Enforces role boundaries at the API layer. Roles:
  - OWNER
  - MANAGER
  - SALESMAN
  - WAREHOUSE
  - ACCOUNTANT
"""

from rest_framework.permissions import BasePermission
from .models import UserRole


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
