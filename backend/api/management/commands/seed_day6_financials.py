"""
Seed Day 6 Payments, Allocations, Cash Handovers, and Expenses for Jadeed Al Jazeera CRM.
"""

from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from api.models import (
    Customer,
    Expense,
    ExpenseCategory,
    ExpenseStatus,
    Invoice,
    InvoiceStatus,
    Payment,
    PaymentMethod,
    PaymentStatus,
    User,
    UserRole,
)
from api.payment_service import (
    record_payment,
    create_cash_handover,
    confirm_cash_handover,
    record_expense,
    approve_expense,
)


class Command(BaseCommand):
    help = "Seeds Day 6 Payments, Allocations, Cash Handovers, and Operational Expenses."

    def handle(self, *args, **options):
        self.stdout.write("Seeding Day 6 Payments and Financials data...")

        owner = User.objects.filter(role=UserRole.OWNER).first()
        manager = User.objects.filter(role=UserRole.MANAGER).first()
        accountant = User.objects.filter(role=UserRole.ACCOUNTANT).first() or manager
        salesman_1 = User.objects.filter(role=UserRole.SALESMAN).first()
        salesman_2 = User.objects.filter(role=UserRole.SALESMAN).exclude(id=salesman_1.id if salesman_1 else None).first() or salesman_1

        if not salesman_1:
            self.stdout.write(self.style.ERROR("No salesman found. Please seed users first."))
            return

        # 1. Inspect existing invoices
        invoices = list(Invoice.objects.filter(status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]))
        if not invoices:
            self.stdout.write(self.style.WARNING("No open issued invoices found. Generating payments against active customers."))

        # 2. Record Payments and Allocations
        payments_created = 0
        if invoices:
            # Payment 1: Full cash payment for first invoice
            inv1 = invoices[0]
            if inv1.outstanding_balance > Decimal("0.00"):
                p1 = record_payment(
                    customer=inv1.customer,
                    amount=inv1.outstanding_balance,
                    payment_method=PaymentMethod.CASH,
                    received_by=salesman_1,
                    notes=f"Full cash settlement for {inv1.invoice_number}",
                    invoice_allocations=[{"invoice_id": str(inv1.id), "amount": str(inv1.outstanding_balance)}],
                )
                payments_created += 1
                self.stdout.write(f"Recorded cash payment {p1.payment_number} ({p1.amount} AED) -> {inv1.invoice_number}")

            # Payment 2: Partial card payment for second invoice if available
            if len(invoices) > 1:
                inv2 = invoices[1]
                partial_amt = (inv2.outstanding_balance / Decimal("2")).quantize(Decimal("0.01"))
                if partial_amt > Decimal("0.00"):
                    p2 = record_payment(
                        customer=inv2.customer,
                        amount=partial_amt,
                        payment_method=PaymentMethod.CARD,
                        received_by=salesman_1,
                        reference_number="POS-TXN-982341",
                        notes=f"50% card payment via Mashreq POS for {inv2.invoice_number}",
                        invoice_allocations=[{"invoice_id": str(inv2.id), "amount": str(partial_amt)}],
                    )
                    payments_created += 1
                    self.stdout.write(f"Recorded card payment {p2.payment_number} ({p2.amount} AED) -> {inv2.invoice_number}")

        # Payment 3: Bank transfer from supermarket client directly to corporate account
        cust = Customer.objects.filter(is_active=True).first()
        if cust:
            p3 = record_payment(
                customer=cust,
                amount=Decimal("2500.00"),
                payment_method=PaymentMethod.BANK_TRANSFER,
                received_by=accountant,
                reference_number="ENBD-FT-20261109-8877",
                notes="Emirates NBD advance transfer for weekly wholesale supply",
                auto_allocate=True,
            )
            payments_created += 1
            self.stdout.write(f"Recorded bank transfer {p3.payment_number} ({p3.amount} AED) for {cust.name}")

        # 3. Create Cash Handover
        # Record extra cash collections for Salesman 1 to facilitate cash handover
        p_cash1 = record_payment(
            customer=cust,
            amount=Decimal("350.00"),
            payment_method=PaymentMethod.CASH,
            received_by=salesman_1,
            notes="Cash collection on delivery route A",
        )
        p_cash2 = record_payment(
            customer=cust,
            amount=Decimal("450.00"),
            payment_method=PaymentMethod.CASH,
            received_by=salesman_1,
            notes="Cash collection on delivery route B",
        )
        self.stdout.write(f"Created additional cash payments for handover testing: {p_cash1.payment_number}, {p_cash2.payment_number}")

        handover = create_cash_handover(
            salesman=salesman_1,
            payment_ids=[str(p_cash1.id), str(p_cash2.id)],
            actual_cash=Decimal("800.00"),
            notes="End of day route cash handover — exact match",
        )
        self.stdout.write(f"Created cash handover {handover.handover_number} (Expected: {handover.expected_cash} AED, Actual: {handover.actual_cash} AED)")

        if manager:
            confirm_cash_handover(handover, received_by=manager, notes="All notes and bills verified in safe.")
            self.stdout.write(f"Confirmed cash handover {handover.handover_number} by Manager {manager.get_full_name()}")

        # Record a cash payment for Salesman 2 with a minor discrepancy handover
        if salesman_2:
            p_cash3 = record_payment(
                customer=cust,
                amount=Decimal("500.00"),
                payment_method=PaymentMethod.CASH,
                received_by=salesman_2,
                notes="Route C cash collection",
            )
            handover_disc = create_cash_handover(
                salesman=salesman_2,
                payment_ids=[str(p_cash3.id)],
                actual_cash=Decimal("490.00"),
                notes="Shortage of 10 AED due to uncollected small change",
            )
            self.stdout.write(f"Created cash handover with discrepancy {handover_disc.handover_number} (Difference: {handover_disc.difference} AED)")

        # 4. Seed Operational Expenses
        exp1 = record_expense(
            category=ExpenseCategory.FUEL,
            amount=Decimal("185.50"),
            description="Diesel fuel for Van #4 (Dubai-Sharjah route)",
            recorded_by=salesman_1,
            payment_method=PaymentMethod.CASH,
            receipt_reference="ADNOC-PUMP-9021",
        )
        if manager:
            approve_expense(exp1, approved_by=manager)
            self.stdout.write(f"Approved fuel expense {exp1.expense_number} ({exp1.amount} AED)")

        exp2 = record_expense(
            category=ExpenseCategory.MAINTENANCE,
            amount=Decimal("450.00"),
            description="Refrigeration chiller temperature sensor check & refrigerant refill",
            recorded_by=salesman_1,
            payment_method=PaymentMethod.CASH,
            receipt_reference="COOL-FIX-INVOICE-330",
        )
        self.stdout.write(f"Recorded pending maintenance expense {exp2.expense_number} ({exp2.amount} AED)")

        exp3 = record_expense(
            category=ExpenseCategory.PACKAGING,
            amount=Decimal("120.00"),
            description="Heavy-duty packaging tape and barcode sticker rolls",
            recorded_by=accountant,
            payment_method=PaymentMethod.BANK_TRANSFER,
            receipt_reference="OFFICE-ONE-INV-4412",
        )
        if owner:
            approve_expense(exp3, approved_by=owner)
            self.stdout.write(f"Approved supplies expense {exp3.expense_number} ({exp3.amount} AED)")

        self.stdout.write(self.style.SUCCESS("Successfully seeded Day 6 Payments, Handovers, and Expenses!"))
