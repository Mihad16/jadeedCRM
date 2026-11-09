"""
Serializers for Jadeed Al Jazeera CRM authentication & user management.
"""

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User, UserRole


class UserPublicSerializer(serializers.ModelSerializer):
    """
    Safe serializer for current user profile and user listings.
    Never exposes passwords or sensitive internals.
    """

    role_display = serializers.CharField(source="get_role_display", read_only=True)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "role_display",
            "phone_number",
            "is_active",
            "date_joined",
            "last_login",
        ]
        read_only_fields = [
            "id",
            "email",
            "role",
            "role_display",
            "full_name",
            "is_active",
            "date_joined",
            "last_login",
        ]


class UserMeUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer for the /auth/me/ endpoint (PATCH / PUT).
    Strictly permits only safe profile fields.
    Role, email, and permissions CANNOT be modified here.
    """

    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone_number"]


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Custom SimpleJWT token serializer.
    Authenticates with email + password, embeds role and full_name in token claims,
    and returns user profile metadata alongside access and refresh tokens.
    """

    username_field = "email"

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        # Custom claims embedded in the JWT payload
        token["email"] = user.email
        token["role"] = user.role
        token["full_name"] = user.full_name
        return token

    def validate(self, attrs):
        email = attrs.get("email", "").strip().lower()
        password = attrs.get("password", "")

        if not email or not password:
            raise serializers.ValidationError(
                {"detail": "Both email and password are required."}
            )

        # Case-insensitive email lookup
        user = authenticate(
            request=self.context.get("request"),
            username=email,
            password=password,
        )

        if not user:
            raise serializers.ValidationError(
                {"detail": "No active account found with the given credentials."}
            )

        if not user.is_active:
            raise serializers.ValidationError(
                {"detail": "This user account is inactive. Please contact your manager."}
            )

        refresh = self.get_token(user)

        data = {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
            "user": UserPublicSerializer(user).data,
        }

        return data


class UserAdminCreateSerializer(serializers.ModelSerializer):
    """
    Serializer used by OWNER and MANAGER to create new staff accounts.
    Strictly checks that MANAGER cannot create OWNER or MANAGER accounts.
    Hashes password using Django's password hashing system.
    """

    password = serializers.CharField(
        write_only=True,
        required=True,
        style={"input_type": "password"},
    )
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "role_display",
            "phone_number",
            "is_active",
            "password",
            "date_joined",
        ]
        read_only_fields = ["id", "full_name", "role_display", "date_joined"]

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        target_role = attrs.get("role", UserRole.SALESMAN)

        # Permission gate for Manager:
        if request and request.user.role == UserRole.MANAGER:
            if target_role in (UserRole.OWNER, UserRole.MANAGER):
                raise serializers.ValidationError(
                    {"role": "Managers can only create SALESMAN, WAREHOUSE, or ACCOUNTANT users."}
                )

        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        # create_user properly normalizes and hashes the password via set_password
        user = User.objects.create_user(password=password, **validated_data)
        return user


class UserAdminUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer for updating users.
    Enforces role hierarchy:
      - Managers cannot edit Owners or Managers.
      - Managers cannot promote anyone to Owner or Manager.
      - Users cannot change their own role.
    """

    password = serializers.CharField(
        write_only=True,
        required=False,
        style={"input_type": "password"},
    )
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "role_display",
            "phone_number",
            "is_active",
            "password",
            "date_joined",
        ]
        read_only_fields = ["id", "full_name", "role_display", "date_joined"]

    def validate_password(self, value):
        if value:
            validate_password(value)
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        instance = self.instance
        acting_user = request.user if request else None

        if acting_user and instance:
            # Users cannot change their own role or active status
            if acting_user.id == instance.id:
                if "role" in attrs and attrs["role"] != instance.role:
                    raise serializers.ValidationError(
                        {"role": "You cannot change your own role."}
                    )
                if "is_active" in attrs and attrs["is_active"] != instance.is_active:
                    raise serializers.ValidationError(
                        {"is_active": "You cannot alter your own active status."}
                    )

            # Manager restrictions
            if acting_user.role == UserRole.MANAGER:
                # Manager cannot modify Owner or another Manager
                if instance.role in (UserRole.OWNER, UserRole.MANAGER) and instance.id != acting_user.id:
                    raise serializers.ValidationError(
                        {"detail": "Managers cannot edit Owner or Manager accounts."}
                    )
                # Manager cannot promote anyone to Owner or Manager
                if "role" in attrs and attrs["role"] in (UserRole.OWNER, UserRole.MANAGER):
                    raise serializers.ValidationError(
                        {"role": "Managers cannot promote users to Owner or Manager."}
                    )

        return attrs

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance
