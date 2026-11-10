"""
Seed Day 7 Daily Closings and Reconciliations for Jadeed Al Jazeera CRM.
"""

from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from api.models import (
    DailyClosing,
    DailyClosingStatus,
    User,
    UserRole,
)
from api.closing_service import (
    create_or_update_daily_closing,
    submit_daily_closing,
    review_daily_closing,
)


class Command(BaseCommand):
    help = "Seeds Day 7 Daily Closings, Stock & Payment Reconciliations."

    def handle(self, *args, **options):
        self.stdout.write("Seeding Day 7 Daily Closings data...")

        owner = User.objects.filter(role=UserRole.OWNER).first()
        manager = User.objects.filter(role=UserRole.MANAGER).first()
        salesman_1 = User.objects.filter(role=UserRole.SALESMAN).first()
        salesman_2 = User.objects.filter(role=UserRole.SALESMAN).exclude(id=salesman_1.id if salesman_1 else None).first() or salesman_1

        if not salesman_1:
            self.stdout.write(self.style.ERROR("No salesman found. Please seed users first."))
            return

        today = timezone.localdate()

        # 1. Salesman 1: Reconciled Closing for today
        closing_1 = create_or_update_daily_closing(
            salesman=salesman_1,
            closing_date=today,
            closing_notes="Full route completed. All cash collections and van stock verified.",
        )
        self.stdout.write(f"Generated draft closing for Salesman 1: {closing_1.closing_number}")

        # Submit closing
        closing_1 = submit_daily_closing(closing_1, salesman_1)
        self.stdout.write(f"Submitted closing: {closing_1.closing_number}")

        # Manager approves closing
        if manager:
            closing_1 = review_daily_closing(
                closing=closing_1,
                manager_user=manager,
                action="APPROVE",
                review_notes="All cash counts, POS settlement receipts, and physical tray counts in van match.",
            )
            self.stdout.write(f"Approved closing {closing_1.closing_number} by Manager {manager.get_full_name()}")

        # 2. Salesman 2: Closing with minor difference if second salesman exists
        if salesman_2 and salesman_2.id != salesman_1.id:
            closing_2 = create_or_update_daily_closing(
                salesman=salesman_2,
                closing_date=today,
                actual_cash_handed_over=Decimal("490.00"),
                closing_notes="Route completed with 10 AED uncollected coin shortage.",
            )
            closing_2 = submit_daily_closing(closing_2, salesman_2)
            self.stdout.write(f"Submitted closing for Salesman 2: {closing_2.closing_number} (Diff: {closing_2.cash_difference} AED)")

            if manager:
                closing_2 = review_daily_closing(
                    closing=closing_2,
                    manager_user=manager,
                    action="UNDER_REVIEW",
                    review_notes="Shortage flagged for salesman explanation.",
                )
                self.stdout.write(f"Closing {closing_2.closing_number} set to UNDER_REVIEW by Manager")

        self.stdout.write(self.style.SUCCESS("Successfully seeded Day 7 Daily Closings!"))
