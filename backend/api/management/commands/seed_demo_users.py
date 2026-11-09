"""
Management command to create Day 2 demo users across all 5 operational roles.

Usage:
    python manage.py seed_demo_users
"""

from django.core.management.base import BaseCommand
from api.models import User, UserRole


DEMO_USERS = [
    {
        "email": "owner@jadeed.ae",
        "password": "OwnerPassword123!",
        "role": UserRole.OWNER,
        "first_name": "Hamad",
        "last_name": "Al Nuaimi",
        "phone_number": "+971501110001",
        "is_staff": True,
        "is_superuser": True,
    },
    {
        "email": "manager@jadeed.ae",
        "password": "ManagerPassword123!",
        "role": UserRole.MANAGER,
        "first_name": "Sultan",
        "last_name": "Al Shamsi",
        "phone_number": "+971502220002",
        "is_staff": True,
        "is_superuser": False,
    },
    {
        "email": "salesman@jadeed.ae",
        "password": "SalesmanPassword123!",
        "role": UserRole.SALESMAN,
        "first_name": "Rashid",
        "last_name": "Khan",
        "phone_number": "+971503330003",
        "is_staff": False,
        "is_superuser": False,
    },
    {
        "email": "warehouse@jadeed.ae",
        "password": "WarehousePassword123!",
        "role": UserRole.WAREHOUSE,
        "first_name": "Bilal",
        "last_name": "Ahmed",
        "phone_number": "+971504440004",
        "is_staff": False,
        "is_superuser": False,
    },
    {
        "email": "accountant@jadeed.ae",
        "password": "AccountantPassword123!",
        "role": UserRole.ACCOUNTANT,
        "first_name": "Mariam",
        "last_name": "Al Ali",
        "phone_number": "+971505550005",
        "is_staff": False,
        "is_superuser": False,
    },
]


class Command(BaseCommand):
    help = "Seeds standard demo accounts for all 5 roles (Owner, Manager, Salesman, Warehouse, Accountant)."

    def handle(self, *args, **options):
        self.stdout.write("Seeding Day 2 demo users...")

        for data in DEMO_USERS:
            email = data["email"]
            password = data["password"]
            role = data["role"]
            first_name = data["first_name"]
            last_name = data["last_name"]
            phone_number = data["phone_number"]
            is_staff = data["is_staff"]
            is_superuser = data["is_superuser"]

            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "role": role,
                    "first_name": first_name,
                    "last_name": last_name,
                    "phone_number": phone_number,
                    "is_staff": is_staff,
                    "is_superuser": is_superuser,
                    "is_active": True,
                },
            )

            # Always ensure password and details are set
            user.set_password(password)
            user.role = role
            user.first_name = first_name
            user.last_name = last_name
            user.phone_number = phone_number
            user.is_staff = is_staff
            user.is_superuser = is_superuser
            user.is_active = True
            user.save()

            action = "Created" if created else "Updated"
            self.stdout.write(
                self.style.SUCCESS(
                    f"  {action} [{role}] {email} (password: {password})"
                )
            )

        self.stdout.write(self.style.SUCCESS("All demo users are ready!"))
