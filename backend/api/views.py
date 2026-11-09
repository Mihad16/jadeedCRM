"""
API views for Jadeed Al Jazeera CRM — Day 1 & Day 2.

Includes:
  - health_check (Day 1)
  - CustomTokenObtainPairView (Login)
  - LogoutView
  - CurrentUserView (GET /api/v1/auth/me/)
  - UserViewSet (Owner & Manager User Management)
"""

import datetime
import django
from django.conf import settings
from django.db import connection
from rest_framework import status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import User, UserRole
from .permissions import IsUserManagementAllowed
from .throttling import LoginRateThrottle
from .serializers import (
    CustomTokenObtainPairSerializer,
    UserAdminCreateSerializer,
    UserAdminUpdateSerializer,
    UserMeUpdateSerializer,
    UserPublicSerializer,
)


# ---------------------------------------------------------------------------
# Day 1: System Health Check
# ---------------------------------------------------------------------------
@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    """
    GET /api/v1/health/

    Returns HTTP 200 with system metadata when healthy.
    Returns HTTP 503 if database cannot be reached.
    """
    db_ok = False
    db_error = None
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        db_ok = True
    except Exception as exc:  # pragma: no cover
        db_error = str(exc)

    now_utc = datetime.datetime.now(tz=datetime.timezone.utc)

    payload = {
        "status": "ok" if db_ok else "degraded",
        "application": "Jadeed Al Jazeera CRM",
        "project": "Jadeed Al Jazeera Egg Trading LLC — CRM",
        "timestamp_utc": now_utc.isoformat(),
        "django_version": django.__version__,
        "debug": settings.DEBUG,
        "timezone": settings.TIME_ZONE,
        "database": {
            "engine": settings.DATABASES["default"]["ENGINE"],
            "connected": db_ok,
            "error": db_error,
        },
    }

    http_status = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
    return Response(payload, status=http_status)


# ---------------------------------------------------------------------------
# Day 2: Authentication Views
# ---------------------------------------------------------------------------
class CustomLoginView(TokenObtainPairView):
    """
    POST /api/v1/auth/login/

    Authenticates user with email and password.
    Returns JWT access + refresh tokens and user profile payload.
    """

    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]
    serializer_class = CustomTokenObtainPairSerializer


class CustomTokenRefreshView(TokenRefreshView):
    """
    POST /api/v1/auth/refresh/

    Takes a valid refresh token and returns a new access token
    (and rotated refresh token when token rotation is enabled).
    """

    permission_classes = [AllowAny]


class LogoutView(APIView):
    """
    POST /api/v1/auth/logout/

    Blacklists the provided refresh token so it can no longer be used.
    Requires authentication.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if not refresh_token:
            return Response(
                {"detail": "Refresh token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response(
                {"detail": "Successfully logged out."},
                status=status.HTTP_200_OK,
            )
        except Exception:
            return Response(
                {"detail": "Invalid or expired token."},
                status=status.HTTP_400_BAD_REQUEST,
            )


class CurrentUserView(APIView):
    """
    GET /api/v1/auth/me/
    PATCH /api/v1/auth/me/

    GET: Returns full profile of current authenticated user.
    PATCH: Allows updating own profile (first_name, last_name, phone_number only).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserPublicSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = UserMeUpdateSerializer(
            request.user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserPublicSerializer(request.user).data, status=status.HTTP_200_OK)


# ---------------------------------------------------------------------------
# Day 2: User Management (Owner & Manager)
# ---------------------------------------------------------------------------
class UserManagementViewSet(viewsets.ModelViewSet):
    """
    User management endpoint for administrative roles:
      - OWNER: Full control over all accounts
      - MANAGER: Can manage operational accounts (SALESMAN, WAREHOUSE, ACCOUNTANT)
      - Non-admin staff: 403 Forbidden
    """

    queryset = User.objects.all().order_by("-date_joined")
    permission_classes = [IsAuthenticated, IsUserManagementAllowed]

    def get_serializer_class(self):
        if self.action == "create":
            return UserAdminCreateSerializer
        elif self.action in ("update", "partial_update"):
            return UserAdminUpdateSerializer
        return UserPublicSerializer

    def get_queryset(self):
        user = self.request.user
        if not user or not user.is_authenticated:
            return User.objects.none()

        if user.role == UserRole.OWNER:
            return User.objects.all().order_by("-date_joined")

        if user.role == UserRole.MANAGER:
            # Manager can view all users or operational users + self
            return User.objects.all().order_by("-date_joined")

        return User.objects.none()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()

        # Prevent self-deletion
        if instance.id == request.user.id:
            return Response(
                {"detail": "You cannot delete your own account."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Manager cannot delete Owner or another Manager
        if request.user.role == UserRole.MANAGER:
            if instance.role in (UserRole.OWNER, UserRole.MANAGER):
                return Response(
                    {"detail": "Managers cannot delete Owner or Manager accounts."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)
