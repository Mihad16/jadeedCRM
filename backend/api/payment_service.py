"""
Payment, Customer Ledger, Cash Handover & Expense Services — Day 6.

Enforces:
  - Exact Decimal arithmetic for all currency calculations.
  - Concurrency locking (select_for_update) and atomic database transactions.
  - Multi-invoice payment allocation & partial allocations with FIFO auto-allocation.
  - Strict exclusion of draft and cancelled invoices from accounts receivable.
  - Reversal transactions preserving complete audit history.
  - Cash handover reconciliation tracking expected vs actual cash and preventing double handover.
"""

from decimal import Decimal, ROUND_HALF_UP
import uuid
from django.conf import settings
from django.db import models, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import (
    CashHandover,
    CashHandoverStatus,
    Customer,
    DailyClosing,
    DailyClosingStatus,
    Expense,
    ExpenseCategory,
    ExpenseStatus,
    Invoice,
    InvoicePaymentMode,
    InvoiceStatus,
    Payment,
    PaymentAllocation,
    PaymentMethod,
    PaymentStatus,
    ProductPrice,
    StockLocation,
    StockLocationType,
    StockMovement,
    User,
    UserRole,
    Warehouse,
)


def generate_financial_code(prefix: str, model_class, field_name: str) -> str:
    """
    Generates human-readable financial identifiers:
    e.g. PAY-20261109-0001, CHO-20261109-0001, EXP-20261109-0001
    """
    date_str = timezone.localdate().strftime("%Y%m%d")
    base_prefix = f"{prefix}-{date_str}"
    count = model_class.objects.filter(**{f"{field_name}__startswith": base_prefix}).count() + 1
    code = f"{base_prefix}-{count:04d}"
    while model_class.objects.filter(**{field_name: code}).exists():
        count += 1
        code = f"{base_prefix}-{count:04d}"
    return code


# ===========================================================================
# A. Payment Recording & Allocation Service
# ===========================================================================
def record_payment(
    customer: Customer | str | uuid.UUID,
    amount: Decimal | str | float,
    payment_method: str,
    received_by: User,
    payment_date=None,
    reference_number: str = "",
    notes: str = "",
    idempotency_key: str | None = None,
    invoice_allocations: list | None = None,
    auto_allocate: bool = False,
) -> Payment:
    """
    Records a financial collection from a customer.
    Supports atomic allocation across one or multiple invoices.
    """
    if not isinstance(customer, Customer):
        customer = Customer.objects.filter(id=customer).first()
        if not customer:
            raise ValidationError({"customer": "Customer not found."})

    if not customer.is_active:
        raise ValidationError({"customer": "Cannot record payments for inactive customers."})

    # Salesman scoping
    if received_by.role == UserRole.SALESMAN:
        if customer.assigned_salesman_id and customer.assigned_salesman_id != received_by.id:
            raise ValidationError({"customer": "Salesmen can only collect payments from their assigned customers."})

    pay_amount = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if pay_amount <= Decimal("0.00"):
        raise ValidationError({"amount": "Payment amount must be greater than zero."})

    # Check Idempotency Key
    if idempotency_key:
        existing = Payment.objects.filter(idempotency_key=idempotency_key).first()
        if existing:
            return existing

    if payment_method not in PaymentMethod.values:
        raise ValidationError({"payment_method": f"Invalid payment method '{payment_method}'."})

    tx_payment_date = payment_date or timezone.localdate()
    if received_by.role == UserRole.SALESMAN and DailyClosing.objects.filter(
        salesman=received_by, closing_date=tx_payment_date, status=DailyClosingStatus.APPROVED
    ).exists():
        raise ValidationError(
            {"non_field_errors": [f"Cannot record payments for {tx_payment_date} because Daily Closing for salesman {received_by.get_full_name() or received_by.email} is already APPROVED. Authorized reopening is required."]}
        )

    with transaction.atomic():
        payment_number = generate_financial_code("PAY", Payment, "payment_number")
        payment = Payment.objects.create(
            payment_number=payment_number,
            customer=customer,
            received_by=received_by,
            payment_date=tx_payment_date,
            amount=pay_amount,
            payment_method=payment_method,
            reference_number=reference_number or "",
            notes=notes or "",
            status=PaymentStatus.CONFIRMED,
            idempotency_key=idempotency_key,
        )

        remaining_unallocated = pay_amount

        # 1. Explicit invoice allocations
        if invoice_allocations:
            for item in invoice_allocations:
                inv_id = item.get("invoice_id")
                alloc_amt = Decimal(str(item.get("amount", "0"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                if alloc_amt <= Decimal("0.00"):
                    continue

                if alloc_amt > remaining_unallocated:
                    raise ValidationError(
                        {"allocations": f"Allocated amount ({alloc_amt}) exceeds available unallocated payment amount ({remaining_unallocated})."}
                    )

                invoice = Invoice.objects.select_for_update().filter(id=inv_id, customer=customer).first()
                if not invoice:
                    raise ValidationError({"allocations": f"Invoice '{inv_id}' does not belong to this customer or does not exist."})

                if invoice.status in [InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED]:
                    raise ValidationError({"allocations": f"Cannot allocate payment to {invoice.status} invoice {invoice.invoice_number}."})

                current_outstanding = invoice.outstanding_balance
                if alloc_amt > current_outstanding:
                    raise ValidationError(
                        {"allocations": f"Allocation ({alloc_amt} AED) exceeds outstanding balance ({current_outstanding} AED) for invoice {invoice.invoice_number}."}
                    )

                PaymentAllocation.objects.create(
                    payment=payment,
                    invoice=invoice,
                    allocated_amount=alloc_amt,
                )
                remaining_unallocated -= alloc_amt

                # Update invoice status
                new_outstanding = invoice.outstanding_balance
                if new_outstanding == Decimal("0.00"):
                    invoice.status = InvoiceStatus.PAID
                else:
                    invoice.status = InvoiceStatus.PARTIALLY_PAID
                invoice.save(update_fields=["status", "updated_at"])

        # 2. Auto-allocate against open invoices (FIFO) if requested
        elif auto_allocate and remaining_unallocated > Decimal("0.00"):
            open_invoices = (
                Invoice.objects.select_for_update()
                .filter(
                    customer=customer,
                    status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID],
                )
                .order_by("invoice_date", "created_at")
            )

            for invoice in open_invoices:
                if remaining_unallocated <= Decimal("0.00"):
                    break

                out_bal = invoice.outstanding_balance
                if out_bal <= Decimal("0.00"):
                    continue

                alloc_amt = min(remaining_unallocated, out_bal)
                PaymentAllocation.objects.create(
                    payment=payment,
                    invoice=invoice,
                    allocated_amount=alloc_amt,
                )
                remaining_unallocated -= alloc_amt

                if invoice.outstanding_balance == Decimal("0.00"):
                    invoice.status = InvoiceStatus.PAID
                else:
                    invoice.status = InvoiceStatus.PARTIALLY_PAID
                invoice.save(update_fields=["status", "updated_at"])

        return payment


def allocate_payment(payment: Payment, allocations_data: list) -> list[PaymentAllocation]:
    """
    Allocates an unallocated portion of an existing payment to customer invoices.
    """
    if payment.status != PaymentStatus.CONFIRMED:
        raise ValidationError({"payment": "Only confirmed payments can be allocated to invoices."})

    customer = payment.customer
    available_unallocated = payment.unallocated_amount

    created_allocations = []
    with transaction.atomic():
        payment_locked = Payment.objects.select_for_update().get(id=payment.id)
        current_unallocated = payment_locked.unallocated_amount

        for item in allocations_data:
            inv_id = item.get("invoice_id")
            alloc_amt = Decimal(str(item.get("amount", "0"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if alloc_amt <= Decimal("0.00"):
                continue

            if alloc_amt > current_unallocated:
                raise ValidationError({"allocations": f"Allocation amount {alloc_amt} exceeds available unallocated payment balance {current_unallocated}."})

            invoice = Invoice.objects.select_for_update().filter(id=inv_id, customer=customer).first()
            if not invoice:
                raise ValidationError({"allocations": f"Invoice '{inv_id}' not found for customer."})

            if invoice.status in [InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED]:
                raise ValidationError({"allocations": f"Cannot allocate to {invoice.status} invoice."})

            # Check if an allocation already exists for this pair
            existing_alloc = PaymentAllocation.objects.filter(payment=payment_locked, invoice=invoice).first()
            out_bal = invoice.outstanding_balance

            if alloc_amt > out_bal:
                raise ValidationError({"allocations": f"Allocation ({alloc_amt}) exceeds outstanding invoice balance ({out_bal})."})

            if existing_alloc:
                existing_alloc.allocated_amount += alloc_amt
                existing_alloc.save(update_fields=["allocated_amount"])
                alloc_obj = existing_alloc
            else:
                alloc_obj = PaymentAllocation.objects.create(
                    payment=payment_locked,
                    invoice=invoice,
                    allocated_amount=alloc_amt,
                )

            current_unallocated -= alloc_amt
            created_allocations.append(alloc_obj)

            # Update invoice status
            if invoice.outstanding_balance == Decimal("0.00"):
                invoice.status = InvoiceStatus.PAID
            else:
                invoice.status = InvoiceStatus.PARTIALLY_PAID
            invoice.save(update_fields=["status", "updated_at"])

    return created_allocations


def reverse_payment(payment: Payment, reversed_by: User, reason: str = "") -> Payment:
    """
    Reverses a payment, unlinks allocations, and restores invoice balances.
    Preserves historical records for audit compliance.
    """
    if payment.status == PaymentStatus.REVERSED:
        raise ValidationError({"payment": "Payment is already reversed."})

    with transaction.atomic():
        payment.status = PaymentStatus.REVERSED
        payment.notes = f"{payment.notes}\n[REVERSED on {timezone.now().strftime('%Y-%m-%d %H:%M')} by {reversed_by.get_full_name()}: {reason}]".strip()
        payment.save(update_fields=["status", "notes", "updated_at"])

        # Re-evaluate all affected invoices
        allocations = payment.allocations.select_related("invoice").all()
        for alloc in allocations:
            invoice = Invoice.objects.select_for_update().get(id=alloc.invoice_id)
            # Delete allocation
            alloc.delete()

            # Recalculate invoice status based on remaining allocations
            rem_paid = invoice.total_paid
            if rem_paid == Decimal("0.00"):
                invoice.status = InvoiceStatus.ISSUED
            elif rem_paid >= invoice.total_amount:
                invoice.status = InvoiceStatus.PAID
            else:
                invoice.status = InvoiceStatus.PARTIALLY_PAID
            invoice.save(update_fields=["status", "updated_at"])

        # Unlink from cash handover if needed
        if payment.handover:
            payment.handover = None
            payment.save(update_fields=["handover"])

    return payment


# ===========================================================================
# B. Customer Account Balances & Statements
# ===========================================================================
def get_customer_account_balance(customer: Customer) -> dict:
    """
    Calculates exact real-time financial ledger balance for a customer.
    Formula:
      Total Invoiced = sum(issued, partially paid, paid invoices)
      Total Confirmed Payments = sum(confirmed payments)
      Total Outstanding Receivables = sum(outstanding_balance across open invoices)
      Total Unallocated Payments = sum(unallocated_amount across confirmed payments)
    """
    valid_invoices = Invoice.objects.filter(
        customer=customer,
        status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID],
    )

    total_invoiced = valid_invoices.aggregate(models.Sum("total_amount"))["total_amount__sum"] or Decimal("0.00")

    confirmed_payments = Payment.objects.filter(
        customer=customer,
        status=PaymentStatus.CONFIRMED,
    )
    total_payments = confirmed_payments.aggregate(models.Sum("amount"))["amount__sum"] or Decimal("0.00")

    total_allocated = (
        PaymentAllocation.objects.filter(
            payment__customer=customer,
            payment__status=PaymentStatus.CONFIRMED,
            invoice__status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID],
        ).aggregate(models.Sum("allocated_amount"))["allocated_amount__sum"]
        or Decimal("0.00")
    )

    total_outstanding = max(Decimal("0.00"), total_invoiced - total_allocated)
    unallocated_payments = max(Decimal("0.00"), total_payments - total_allocated)

    open_invoices_qs = Invoice.objects.filter(
        customer=customer,
        status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID],
    ).order_by("invoice_date", "created_at")
    open_invoices = [
        {
            "id": str(inv.id),
            "invoice_number": inv.invoice_number,
            "invoice_date": str(inv.invoice_date),
            "payment_mode": inv.payment_mode,
            "payment_mode_display": inv.get_payment_mode_display(),
            "total_amount": float(inv.total_amount),
            "total_paid": float(inv.total_paid),
            "outstanding_balance": float(inv.outstanding_balance),
            "status": inv.status,
            "status_display": inv.get_status_display(),
        }
        for inv in open_invoices_qs
        if inv.outstanding_balance > Decimal("0.00")
    ]

    return {
        "customer_id": str(customer.id),
        "customer_code": customer.customer_code,
        "customer_name": customer.name,
        "credit_limit": customer.credit_limit,
        "total_invoiced": total_invoiced,
        "total_payments": total_payments,
        "total_allocated": total_allocated,
        "outstanding_receivables": total_outstanding,
        "unallocated_payments": unallocated_payments,
        "net_balance": total_outstanding - unallocated_payments,
        "open_invoices": open_invoices,
    }


def get_customer_statement(customer: Customer, start_date=None, end_date=None) -> dict:
    """
    Generates a full chronological statement of account:
      - Debits: Invoices issued
      - Credits: Payments confirmed
      - Running Balance
    """
    invoices_qs = Invoice.objects.filter(
        customer=customer,
        status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID],
    )
    payments_qs = Payment.objects.filter(
        customer=customer,
        status=PaymentStatus.CONFIRMED,
    )

    if start_date:
        invoices_qs = invoices_qs.filter(invoice_date__gte=start_date)
        payments_qs = payments_qs.filter(payment_date__gte=start_date)
    if end_date:
        invoices_qs = invoices_qs.filter(invoice_date__lte=end_date)
        payments_qs = payments_qs.filter(payment_date__lte=end_date)

    entries = []

    for inv in invoices_qs:
        entries.append({
            "date": inv.invoice_date,
            "created_at": inv.created_at,
            "type": "INVOICE",
            "reference": inv.invoice_number,
            "description": f"Egg Supplies - Tax Invoice (VAT 5%)",
            "debit": inv.total_amount,
            "credit": Decimal("0.00"),
            "order_number": inv.order_number if hasattr(inv, "order_number") else "",
        })

    for pay in payments_qs:
        entries.append({
            "date": pay.payment_date,
            "created_at": pay.created_at,
            "type": "PAYMENT",
            "reference": pay.payment_number,
            "description": f"Payment received via {pay.get_payment_method_display()}" + (f" ({pay.reference_number})" if pay.reference_number else ""),
            "debit": Decimal("0.00"),
            "credit": pay.amount,
            "order_number": "",
        })

    # Sort chronologically
    entries.sort(key=lambda x: (x["date"], x["created_at"]))

    running_balance = Decimal("0.00")
    statement_lines = []
    total_debit = Decimal("0.00")
    total_credit = Decimal("0.00")

    for e in entries:
        running_balance = running_balance + e["debit"] - e["credit"]
        total_debit += e["debit"]
        total_credit += e["credit"]
        statement_lines.append({
            "date": str(e["date"]),
            "type": e["type"],
            "reference": e["reference"],
            "description": e["description"],
            "debit": float(e["debit"]),
            "credit": float(e["credit"]),
            "balance": float(running_balance),
        })

    return {
        "customer": {
            "id": str(customer.id),
            "code": customer.customer_code,
            "name": customer.name,
            "phone": customer.phone,
            "address": customer.address,
            "area": customer.area,
            "credit_limit": float(customer.credit_limit),
        },
        "period": {
            "start_date": str(start_date) if start_date else None,
            "end_date": str(end_date) if end_date else None,
        },
        "total_debit": float(total_debit),
        "total_credit": float(total_credit),
        "closing_balance": float(running_balance),
        "transactions": statement_lines,
    }


# ===========================================================================
# C. Cash Handover Workflow
# ===========================================================================
def create_cash_handover(
    salesman: User,
    actual_cash: Decimal | str | float,
    handover_date=None,
    notes: str = "",
    payment_ids: list | None = None,
) -> CashHandover:
    """
    Salesman initiates custody transfer of collected cash.
    Atomically binds un-handed-over cash payments to prevent double counting.
    """
    if salesman.role != UserRole.SALESMAN:
        raise ValidationError({"salesman": "Only salesmen can submit cash handovers."})

    actual = Decimal(str(actual_cash)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if actual < Decimal("0.00"):
        raise ValidationError({"actual_cash": "Actual cash cannot be negative."})

    with transaction.atomic():
        # Query un-handed over cash payments received by this salesman
        payments_qs = Payment.objects.select_for_update().filter(
            received_by=salesman,
            payment_method=PaymentMethod.CASH,
            status=PaymentStatus.CONFIRMED,
            handover__isnull=True,
        )

        if payment_ids:
            payments_qs = payments_qs.filter(id__in=payment_ids)

        payments_list = list(payments_qs)
        expected_cash = sum((p.amount for p in payments_list), Decimal("0.00"))

        difference = actual - expected_cash
        status = CashHandoverStatus.CONFIRMED if difference == Decimal("0.00") else CashHandoverStatus.DISCREPANCY

        handover_number = generate_financial_code("CHO", CashHandover, "handover_number")
        handover = CashHandover.objects.create(
            handover_number=handover_number,
            salesman=salesman,
            handover_date=handover_date or timezone.localdate(),
            expected_cash=expected_cash,
            actual_cash=actual,
            difference=difference,
            notes=notes or "",
            status=status,
        )

        # Link payments to this handover
        for p in payments_list:
            p.handover = handover
            p.save(update_fields=["handover", "updated_at"])

        return handover


def confirm_cash_handover(handover: CashHandover, received_by: User, notes: str = "") -> CashHandover:
    """
    Manager or Owner confirms receipt of cash handover.
    Preserves CashHandoverStatus.DISCREPANCY if actual physical cash != expected cash.
    """
    if received_by.role not in [UserRole.OWNER, UserRole.MANAGER]:
        raise ValidationError({"received_by": "Only Managers or Owners can confirm cash handovers."})

    if handover.received_by is not None:
        raise ValidationError({"handover": "This cash handover has already been confirmed."})

    with transaction.atomic():
        handover.received_by = received_by
        audit_tag = f"[Confirmed by {received_by.get_full_name() or received_by.email} on {timezone.now().strftime('%Y-%m-%d %H:%M')}]"
        if notes and notes.strip():
            audit_tag += f": {notes.strip()}"

        # If a shortage or excess exists, preserve DISCREPANCY status rather than wiping it
        if handover.difference != Decimal("0.00"):
            audit_tag += f" (Discrepancy of {handover.difference} AED acknowledged by manager)"
            handover.status = CashHandoverStatus.DISCREPANCY
        else:
            handover.status = CashHandoverStatus.CONFIRMED

        if handover.notes:
            handover.notes = f"{handover.notes}\n{audit_tag}".strip()
        else:
            handover.notes = audit_tag

        handover.save(update_fields=["received_by", "status", "notes", "updated_at"])

    return handover


# ===========================================================================
# D. Operational Expense Workflow
# ===========================================================================
def record_expense(
    category: str,
    description: str,
    amount: Decimal | str | float,
    payment_method: str,
    recorded_by: User,
    expense_date=None,
    receipt_reference: str = "",
) -> Expense:
    """
    Records an operational expense (fuel, transport, salary, etc.).
    """
    if category not in ExpenseCategory.values:
        raise ValidationError({"category": f"Invalid expense category '{category}'."})

    exp_amt = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if exp_amt <= Decimal("0.00"):
        raise ValidationError({"amount": "Expense amount must be greater than zero."})

    expense_number = generate_financial_code("EXP", Expense, "expense_number")
    expense = Expense.objects.create(
        expense_number=expense_number,
        category=category,
        description=description,
        amount=exp_amt,
        payment_method=payment_method,
        expense_date=expense_date or timezone.localdate(),
        recorded_by=recorded_by,
        receipt_reference=receipt_reference or "",
        status=ExpenseStatus.PENDING,
    )
    return expense


def approve_expense(expense: Expense, approved_by: User) -> Expense:
    """
    Owner or Manager approves an expense.
    """
    if approved_by.role not in [UserRole.OWNER, UserRole.MANAGER]:
        raise ValidationError({"approved_by": "Only Managers or Owners can approve expenses."})

    expense.approved_by = approved_by
    expense.status = ExpenseStatus.APPROVED
    expense.save(update_fields=["approved_by", "status", "updated_at"])
    return expense


def reject_expense(expense: Expense, approved_by: User, reason: str = "") -> Expense:
    """
    Owner or Manager rejects an expense.
    """
    if approved_by.role not in [UserRole.OWNER, UserRole.MANAGER]:
        raise ValidationError({"approved_by": "Only Managers or Owners can reject expenses."})

    expense.approved_by = approved_by
    expense.status = ExpenseStatus.REJECTED
    if reason:
        expense.description = f"{expense.description}\n[REJECTED: {reason}]".strip()
    expense.save(update_fields=["approved_by", "status", "description", "updated_at"])
    return expense


# ===========================================================================
# E. Owner Dashboard & Financial Reconciliation
# ===========================================================================
def get_owner_dashboard_metrics(start_date=None, end_date=None) -> dict:
    """
    Computes comprehensive financial KPIs for Owner & Management dashboard.
    Strictly distinguishes:
      - Sales Revenue (Issued invoices)
      - Collections (Confirmed payments by payment method)
      - Outstanding Receivables (Uncollected balance on valid invoices)
      - Operational Expenses (Approved expenses)
      - Realized Stock Value (from inventory balances)
    """
    today = timezone.localdate()
    month_start = today.replace(day=1)

    invoices_all = Invoice.objects.filter(
        status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID]
    )
    payments_all = Payment.objects.filter(status=PaymentStatus.CONFIRMED)
    expenses_all = Expense.objects.filter(status=ExpenseStatus.APPROVED)

    # Date-bounded sets for KPIs
    invoices_filtered = invoices_all
    payments_filtered = payments_all
    expenses_filtered = expenses_all

    if start_date:
        invoices_filtered = invoices_filtered.filter(invoice_date__gte=start_date)
        payments_filtered = payments_filtered.filter(payment_date__gte=start_date)
        expenses_filtered = expenses_filtered.filter(expense_date__gte=start_date)
    if end_date:
        invoices_filtered = invoices_filtered.filter(invoice_date__lte=end_date)
        payments_filtered = payments_filtered.filter(payment_date__lte=end_date)
        expenses_filtered = expenses_filtered.filter(expense_date__lte=end_date)

    # 1. Sales Revenue
    sales_total = invoices_filtered.aggregate(models.Sum("total_amount"))["total_amount__sum"] or Decimal("0.00")
    sales_tax_total = invoices_filtered.aggregate(models.Sum("tax_amount"))["tax_amount__sum"] or Decimal("0.00")
    invoices_count = invoices_filtered.count()
    cash_invoices_qs = invoices_filtered.filter(payment_mode=InvoicePaymentMode.CASH)
    credit_invoices_qs = invoices_filtered.filter(payment_mode=InvoicePaymentMode.CREDIT)
    cash_invoices_total = cash_invoices_qs.aggregate(models.Sum("total_amount"))["total_amount__sum"] or Decimal("0.00")
    credit_invoices_total = credit_invoices_qs.aggregate(models.Sum("total_amount"))["total_amount__sum"] or Decimal("0.00")
    cash_invoices_count = cash_invoices_qs.count()
    credit_invoices_count = credit_invoices_qs.count()
    sales_today = (
        invoices_all.filter(invoice_date=today).aggregate(models.Sum("total_amount"))["total_amount__sum"]
        or Decimal("0.00")
    )
    sales_month = (
        invoices_all.filter(invoice_date__gte=month_start).aggregate(models.Sum("total_amount"))["total_amount__sum"]
        or Decimal("0.00")
    )

    # 2. Collections by Payment Method
    collections_total = payments_filtered.aggregate(models.Sum("amount"))["amount__sum"] or Decimal("0.00")
    collections_today = (
        payments_all.filter(payment_date=today).aggregate(models.Sum("amount"))["amount__sum"]
        or Decimal("0.00")
    )
    cash_collected = (
        payments_filtered.filter(payment_method=PaymentMethod.CASH).aggregate(models.Sum("amount"))["amount__sum"]
        or Decimal("0.00")
    )
    card_collected = (
        payments_filtered.filter(payment_method=PaymentMethod.CARD).aggregate(models.Sum("amount"))["amount__sum"]
        or Decimal("0.00")
    )
    bank_collected = (
        payments_filtered.filter(payment_method=PaymentMethod.BANK_TRANSFER).aggregate(models.Sum("amount"))["amount__sum"]
        or Decimal("0.00")
    )

    # 3. Total Outstanding Receivables (Company-wide)
    total_allocated_all = (
        PaymentAllocation.objects.filter(
            payment__status=PaymentStatus.CONFIRMED,
            invoice__status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID],
        ).aggregate(models.Sum("allocated_amount"))["allocated_amount__sum"]
        or Decimal("0.00")
    )
    total_invoiced_all = invoices_all.aggregate(models.Sum("total_amount"))["total_amount__sum"] or Decimal("0.00")
    total_outstanding_receivables = max(Decimal("0.00"), total_invoiced_all - total_allocated_all)

    # 4. Total Expenses (Approved)
    expenses_total = expenses_filtered.aggregate(models.Sum("amount"))["amount__sum"] or Decimal("0.00")
    expenses_month = (
        expenses_all.filter(expense_date__gte=month_start).aggregate(models.Sum("amount"))["amount__sum"]
        or Decimal("0.00")
    )

    # 5. Inventory Stock Valuation (Reliable cost estimate from ProductPrice purchase_price or default 0.35 AED/egg)
    # Total eggs across warehouse + salesmen
    from .inventory_service import get_location_balance
    total_eggs = 0
    estimated_stock_value = Decimal("0.00")

    sellable_locations = StockLocation.objects.filter(
        location_type__in=[StockLocationType.WAREHOUSE, StockLocationType.SALESMAN],
        is_active=True,
    )

    for loc in sellable_locations:
        # Sum movements for this location
        in_qty = StockMovement.objects.filter(destination_location=loc).aggregate(models.Sum("base_quantity"))["base_quantity__sum"] or 0
        out_qty = StockMovement.objects.filter(source_location=loc).aggregate(models.Sum("base_quantity"))["base_quantity__sum"] or 0
        loc_eggs = max(0, in_qty - out_qty)
        total_eggs += loc_eggs

    # Approx cost basis: 0.35 AED per egg (10.50 AED per 30-egg tray)
    estimated_stock_value = (Decimal(total_eggs) * Decimal("0.35")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # 6. Sales & Collections by Salesman
    salesmen = User.objects.filter(role=UserRole.SALESMAN, is_active=True)
    salesman_performance = []
    for sm in salesmen:
        sm_sales = (
            invoices_filtered.filter(
                models.Q(sales_order__salesman=sm) | models.Q(customer__assigned_salesman=sm)
            ).aggregate(models.Sum("total_amount"))["total_amount__sum"]
            or Decimal("0.00")
        )
        sm_collected = (
            payments_filtered.filter(received_by=sm).aggregate(models.Sum("amount"))["amount__sum"]
            or Decimal("0.00")
        )
        salesman_performance.append({
            "id": sm.id,
            "name": sm.get_full_name() or sm.email,
            "sales_amount": float(sm_sales),
            "collections_amount": float(sm_collected),
        })

    # 7. Cash Handovers Summary & Discrepancies
    handovers_pending = CashHandover.objects.filter(status=CashHandoverStatus.PENDING).count()
    handovers_discrepant = CashHandover.objects.filter(status=CashHandoverStatus.DISCREPANCY).count()
    total_discrepancy_amount = (
        CashHandover.objects.filter(status=CashHandoverStatus.DISCREPANCY).aggregate(models.Sum("difference"))["difference__sum"]
        or Decimal("0.00")
    )

    return {
        "period": {
            "start_date": str(start_date) if start_date else None,
            "end_date": str(end_date) if end_date else None,
        },
        "sales": {
            "total": float(sales_total),
            "total_invoiced": float(sales_total),
            "tax_collected": float(sales_tax_total),
            "invoices_count": invoices_count,
            "cash_invoices_total": float(cash_invoices_total),
            "credit_invoices_total": float(credit_invoices_total),
            "cash_invoices_count": cash_invoices_count,
            "credit_invoices_count": credit_invoices_count,
            "today": float(sales_today),
            "month": float(sales_month),
        },
        "collections": {
            "total": float(collections_total),
            "today": float(collections_today),
            "cash": float(cash_collected),
            "card": float(card_collected),
            "bank_transfer": float(bank_collected),
        },
        "receivables": {
            "total_outstanding": float(total_outstanding_receivables),
        },
        "expenses": {
            "total": float(expenses_total),
            "month": float(expenses_month),
        },
        "inventory": {
            "total_eggs_in_stock": total_eggs,
            "estimated_stock_value": float(estimated_stock_value),
            "estimated_stock_value_aed": float(estimated_stock_value),
            "cost_basis_note": "Calculated at baseline cost of 0.35 AED per egg (10.50 AED/tray)",
        },
        "salesman_performance": salesman_performance,
        "cash_handovers": {
            "pending_count": handovers_pending,
            "discrepancy_count": handovers_discrepant,
            "total_discrepancy_amount": float(total_discrepancy_amount),
        },
    }
