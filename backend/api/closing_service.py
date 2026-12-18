"""
Daily Closing, Reconciliation & End-of-Day Audit Service for Jadeed Al Jazeera CRM — Day 7.

Implements:
  - Exact reconciliation of daily completed sales and issued invoices
  - Confirmed payment collections breakdown (Cash, Card, Bank Transfer, Credit Sales)
  - Physical cash balancing (Confirmed Cash - Approved Cash Expenses - Previous Handovers)
  - Double-entry stock ledger reconciliation (Opening + In - Sold - Returned - Damaged = Closing)
  - Multi-tier manager review workflow (Submit -> Under Review -> Approve / Reject / Reopen)
  - Extended owner dashboard analytics (Top-selling products, Salesman rankings, Discrepancies)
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
    DailyClosingStockItem,
    Delivery,
    DeliveryStatus,
    Expense,
    ExpenseCategory,
    ExpenseStatus,
    Invoice,
    InvoicePaymentMode,
    InvoiceStatus,
    MovementType,
    OrderStatus,
    PackagingUnit,
    Payment,
    PaymentAllocation,
    PaymentMethod,
    PaymentStatus,
    Product,
    ProductPrice,
    SalesOrder,
    SalesOrderItem,
    SalesType,
    StockLocation,
    StockLocationType,
    StockMovement,
    User,
    UserRole,
    Warehouse,
)
from .payment_service import generate_financial_code, get_owner_dashboard_metrics


# ===========================================================================
# 1. Daily Sales Reconciliation
# ===========================================================================
def get_daily_sales_reconciliation(salesman: User, closing_date) -> dict:
    """
    Reconciles all finalized sales transactions, issued commercial tax invoices,
    deliveries, direct mobile van sales, and cancelled orders for this salesman on closing_date.
    """
    # 1. Issued Invoices associated with this salesman
    invoices_qs = Invoice.objects.filter(
        models.Q(sales_order__salesman=salesman) | models.Q(stock_salesman=salesman) | models.Q(created_by=salesman),
        invoice_date=closing_date,
    ).exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])

    total_sales = Decimal("0.00")
    credit_sales = Decimal("0.00")
    cash_invoices_total = Decimal("0.00")
    credit_invoices_total = Decimal("0.00")
    invoices_list = []

    for inv in invoices_qs:
        total_sales += inv.total_amount
        # Credit sale = portion of invoice total that remains unpaid
        credit_sales += inv.outstanding_balance
        if inv.payment_mode == InvoicePaymentMode.CASH:
            cash_invoices_total += inv.total_amount
        elif inv.payment_mode == InvoicePaymentMode.CREDIT:
            credit_invoices_total += inv.total_amount
        invoices_list.append({
            "id": str(inv.id),
            "invoice_number": inv.invoice_number,
            "customer_name": inv.customer.name,
            "customer_code": inv.customer.customer_code,
            "payment_mode": inv.payment_mode,
            "payment_mode_display": inv.get_payment_mode_display(),
            "total_amount": str(inv.total_amount),
            "total_paid": str(inv.total_paid),
            "outstanding_balance": str(inv.outstanding_balance),
            "status": inv.status,
            "status_display": inv.get_status_display(),
        })

    # 2. Completed Deliveries on closing_date
    deliveries_qs = Delivery.objects.filter(
        salesman=salesman,
        delivery_date=closing_date,
        status=DeliveryStatus.DELIVERED,
    )
    deliveries_list = [
        {
            "id": str(d.id),
            "delivery_number": d.delivery_number,
            "order_number": d.order.order_number,
            "customer_name": d.order.customer.name,
            "status": d.status,
        }
        for d in deliveries_qs
    ]

    # 3. Direct Sales on closing_date
    direct_sales_qs = SalesOrder.objects.filter(
        salesman=salesman,
        sales_type=SalesType.DIRECT_SALE,
        order_date=closing_date,
        status=OrderStatus.DELIVERED,
    )
    direct_sales_list = [
        {
            "id": str(o.id),
            "order_number": o.order_number,
            "customer_name": o.customer.name,
            "total_amount": str(o.total_amount),
        }
        for o in direct_sales_qs
    ]

    # 4. Cancelled orders on closing_date
    cancelled_orders_qs = SalesOrder.objects.filter(
        salesman=salesman,
        order_date=closing_date,
        status=OrderStatus.CANCELLED,
    )
    cancelled_orders_list = [
        {
            "id": str(o.id),
            "order_number": o.order_number,
            "customer_name": o.customer.name,
            "total_amount": str(o.total_amount),
        }
        for o in cancelled_orders_qs
    ]

    return {
        "total_sales": total_sales.quantize(Decimal("0.01")),
        "credit_sales": credit_sales.quantize(Decimal("0.01")),
        "cash_invoices_total": cash_invoices_total.quantize(Decimal("0.01")),
        "credit_invoices_total": credit_invoices_total.quantize(Decimal("0.01")),
        "invoices_count": len(invoices_list),
        "invoices": invoices_list,
        "deliveries_count": len(deliveries_list),
        "deliveries": deliveries_list,
        "direct_sales_count": len(direct_sales_list),
        "direct_sales": direct_sales_list,
        "cancelled_orders_count": len(cancelled_orders_list),
        "cancelled_orders": cancelled_orders_list,
    }


# ===========================================================================
# 2. Daily Payment & Cash Reconciliation
# ===========================================================================
def get_daily_payment_reconciliation(salesman: User, closing_date) -> dict:
    """
    Reconciles payment collections recorded by salesman, approved route expenses,
    and cash handovers to compute expected cash on hand.
    """
    # 1. Confirmed Payments collected by salesman on this date
    payments_qs = Payment.objects.filter(
        received_by=salesman,
        payment_date=closing_date,
        status=PaymentStatus.CONFIRMED,
    )

    cash_collected = Decimal("0.00")
    card_collected = Decimal("0.00")
    bank_transfer_collected = Decimal("0.00")
    unallocated_payments = Decimal("0.00")
    payments_list = []

    for p in payments_qs:
        if p.payment_method == PaymentMethod.CASH:
            cash_collected += p.amount
        elif p.payment_method == PaymentMethod.CARD:
            card_collected += p.amount
        elif p.payment_method == PaymentMethod.BANK_TRANSFER:
            bank_transfer_collected += p.amount

        unallocated_payments += p.unallocated_amount
        payments_list.append({
            "id": str(p.id),
            "payment_number": p.payment_number,
            "customer_name": p.customer.name,
            "amount": str(p.amount),
            "payment_method": p.payment_method,
            "reference_number": p.reference_number,
            "allocated_amount": str(p.total_allocated),
            "unallocated_amount": str(p.unallocated_amount),
        })

    # 2. Reversed payments on closing_date (for audit transparency)
    reversed_qs = Payment.objects.filter(
        received_by=salesman,
        payment_date=closing_date,
        status=PaymentStatus.REVERSED,
    )
    reversed_list = [
        {
            "id": str(p.id),
            "payment_number": p.payment_number,
            "amount": str(p.amount),
            "payment_method": p.payment_method,
            "notes": p.notes,
        }
        for p in reversed_qs
    ]

    # 3. Approved cash expenses paid out of route collections
    expenses_qs = Expense.objects.filter(
        recorded_by=salesman,
        expense_date=closing_date,
        payment_method=PaymentMethod.CASH,
        status=ExpenseStatus.APPROVED,
    )
    approved_cash_expenses = Decimal("0.00")
    expenses_list = []
    for exp in expenses_qs:
        approved_cash_expenses += exp.amount
        expenses_list.append({
            "id": str(exp.id),
            "expense_number": exp.expense_number,
            "category": exp.category,
            "description": exp.description,
            "amount": str(exp.amount),
            "receipt_reference": exp.receipt_reference,
        })

    # 4. Cash already handed over through CashHandover records
    handovers_qs = CashHandover.objects.filter(
        salesman=salesman,
        handover_date=closing_date,
        status__in=[CashHandoverStatus.CONFIRMED, CashHandoverStatus.PENDING, CashHandoverStatus.DISCREPANCY],
    )
    cash_previously_handed_over = Decimal("0.00")
    handovers_list = []
    for h in handovers_qs:
        cash_previously_handed_over += h.actual_cash
        handovers_list.append({
            "id": str(h.id),
            "handover_number": h.handover_number,
            "expected_cash": str(h.expected_cash),
            "actual_cash": str(h.actual_cash),
            "difference": str(h.difference),
            "status": h.status,
        })

    # Expected physical cash on hand at closing desk before current handover:
    # Confirmed cash collections minus approved cash expenses minus cash previously handed over
    expected_cash = cash_collected - approved_cash_expenses - cash_previously_handed_over

    return {
        "cash_collected": cash_collected.quantize(Decimal("0.01")),
        "card_collected": card_collected.quantize(Decimal("0.01")),
        "bank_transfer_collected": bank_transfer_collected.quantize(Decimal("0.01")),
        "unallocated_payments": unallocated_payments.quantize(Decimal("0.01")),
        "total_collected": (cash_collected + card_collected + bank_transfer_collected).quantize(Decimal("0.01")),
        "approved_cash_expenses": approved_cash_expenses.quantize(Decimal("0.01")),
        "cash_previously_handed_over": cash_previously_handed_over.quantize(Decimal("0.01")),
        "expected_cash": expected_cash.quantize(Decimal("0.01")),
        "payments": payments_list,
        "reversed_payments": reversed_list,
        "expenses": expenses_list,
        "handovers": handovers_list,
    }


# ===========================================================================
# 3. Stock Ledger Reconciliation
# ===========================================================================
def get_daily_stock_reconciliation(salesman: User, closing_date) -> dict:
    """
    Calculates product-wise stock reconciliation for this salesman on closing_date:
    Opening stock + Received from warehouse - Sold - Returned - Damaged = Closing stock.
    Source of truth is strictly the StockMovement ledger.
    """
    loc = StockLocation.get_salesman_location(salesman)
    products = Product.objects.filter(is_active=True).order_by("name")

    stock_items = []
    total_issued = 0
    total_sold = 0
    total_returned = 0
    total_damaged = 0

    for prod in products:
        # Opening stock: Movements strictly BEFORE closing_date
        in_prior = StockMovement.objects.filter(
            destination_location=loc,
            product=prod,
            created_at__date__lt=closing_date,
        ).aggregate(models.Sum("base_quantity"))["base_quantity__sum"] or 0

        out_prior = StockMovement.objects.filter(
            source_location=loc,
            product=prod,
            created_at__date__lt=closing_date,
        ).aggregate(models.Sum("base_quantity"))["base_quantity__sum"] or 0

        opening = max(0, in_prior - out_prior)

        # Stock received from central warehouse today (active transfers, excluding return reversals)
        received_today = StockMovement.objects.filter(
            destination_location=loc,
            source_location__location_type=StockLocationType.WAREHOUSE,
            product=prod,
            movement_type=MovementType.TRANSFER,
            is_reversed=False,
            created_at__date=closing_date,
        ).aggregate(models.Sum("base_quantity"))["base_quantity__sum"] or 0

        # Prior-day transfers reversed back to warehouse today
        prior_transfer_reversals = StockMovement.objects.filter(
            source_location=loc,
            destination_location__location_type=StockLocationType.WAREHOUSE,
            product=prod,
            movement_type=MovementType.REVERSAL,
            reverses_movements__movement_type=MovementType.TRANSFER,
            reverses_movements__created_at__date__lt=closing_date,
            created_at__date=closing_date,
        ).aggregate(models.Sum("base_quantity"))["base_quantity__sum"] or 0
        received_today = received_today - prior_transfer_reversals

        # Stock sold / delivered today (excluding same-day voided sales)
        sold_today = StockMovement.objects.filter(
            source_location=loc,
            product=prod,
            movement_type=MovementType.SALE,
            is_reversed=False,
            created_at__date=closing_date,
        ).aggregate(models.Sum("base_quantity"))["base_quantity__sum"] or 0

        # Prior-day sales reversed/voided back to van today
        prior_sale_reversals = StockMovement.objects.filter(
            destination_location=loc,
            product=prod,
            movement_type=MovementType.REVERSAL,
            reverses_movements__movement_type=MovementType.SALE,
            reverses_movements__created_at__date__lt=closing_date,
            created_at__date=closing_date,
        ).aggregate(models.Sum("base_quantity"))["base_quantity__sum"] or 0
        sold_today = sold_today - prior_sale_reversals

        # Stock returned to warehouse today (excluding reversed returns)
        returned_today = StockMovement.objects.filter(
            source_location=loc,
            destination_location__location_type=StockLocationType.WAREHOUSE,
            product=prod,
            movement_type=MovementType.RETURN,
            is_reversed=False,
            created_at__date=closing_date,
        ).aggregate(models.Sum("base_quantity"))["base_quantity__sum"] or 0

        # Prior-day returns reversed back to van today
        prior_return_reversals = StockMovement.objects.filter(
            destination_location=loc,
            product=prod,
            movement_type=MovementType.REVERSAL,
            reverses_movements__movement_type=MovementType.RETURN,
            reverses_movements__created_at__date__lt=closing_date,
            created_at__date=closing_date,
        ).aggregate(models.Sum("base_quantity"))["base_quantity__sum"] or 0
        returned_today = returned_today - prior_return_reversals

        # Stock damaged / quarantined today (excluding reversed damage movements)
        damaged_today = StockMovement.objects.filter(
            source_location=loc,
            product=prod,
            movement_type=MovementType.DAMAGE,
            is_reversed=False,
            created_at__date=closing_date,
        ).aggregate(models.Sum("base_quantity"))["base_quantity__sum"] or 0

        # Prior-day damage movements reversed back to van today
        prior_damage_reversals = StockMovement.objects.filter(
            destination_location=loc,
            product=prod,
            movement_type=MovementType.REVERSAL,
            reverses_movements__movement_type=MovementType.DAMAGE,
            reverses_movements__created_at__date__lt=closing_date,
            created_at__date=closing_date,
        ).aggregate(models.Sum("base_quantity"))["base_quantity__sum"] or 0
        damaged_today = damaged_today - prior_damage_reversals

        expected_closing = opening + received_today - sold_today - returned_today - damaged_today
        if expected_closing < 0:
            expected_closing = 0

        # Aggregate counts across all products
        total_issued += received_today
        total_sold += sold_today
        total_returned += returned_today
        total_damaged += damaged_today

        # Include if active transactions or stock exists
        if opening > 0 or received_today > 0 or sold_today > 0 or returned_today > 0 or damaged_today > 0 or expected_closing > 0:
            stock_items.append({
                "product_id": str(prod.id),
                "product_code": prod.product_code,
                "product_name": prod.name,
                "egg_type": prod.egg_type,
                "size": prod.size,
                "opening_stock": opening,
                "received_stock": received_today,
                "sold_stock": sold_today,
                "returned_stock": returned_today,
                "damaged_stock": damaged_today,
                "closing_stock": expected_closing,
            })

    return {
        "stock_issued": total_issued,
        "stock_sold": total_sold,
        "stock_returned": total_returned,
        "stock_damaged": total_damaged,
        "items": stock_items,
    }


# ===========================================================================
# 4. Daily Closing Generation & Preview
# ===========================================================================
def generate_daily_closing_preview(salesman: User, closing_date=None) -> dict:
    """
    Computes a full reconciliation preview for salesman closing without mutating state.
    """
    if closing_date is None:
        closing_date = timezone.localdate()

    sales_recon = get_daily_sales_reconciliation(salesman, closing_date)
    payment_recon = get_daily_payment_reconciliation(salesman, closing_date)
    stock_recon = get_daily_stock_reconciliation(salesman, closing_date)

    # Check if a closing already exists
    existing_closing = DailyClosing.objects.filter(
        salesman=salesman,
        closing_date=closing_date,
    ).first()

    return {
        "salesman_id": str(salesman.id),
        "salesman_name": salesman.get_full_name(),
        "closing_date": str(closing_date),
        "existing_closing_id": str(existing_closing.id) if existing_closing else None,
        "existing_status": existing_closing.status if existing_closing else None,
        "sales": sales_recon,
        "payments": payment_recon,
        "stock": stock_recon,
    }


# ===========================================================================
# 5. Create or Update Daily Closing
# ===========================================================================
@transaction.atomic
def create_or_update_daily_closing(
    salesman: User,
    closing_date=None,
    actual_cash_handed_over=None,
    actual_stock_counts=None,
    closing_notes: str = "",
) -> DailyClosing:
    """
    Generates or updates a daily closing report from ledger calculations.
    Prevents duplicate submissions if already SUBMITTED or APPROVED.
    """
    if closing_date is None:
        closing_date = timezone.localdate()

    # Check for existing report
    existing = DailyClosing.objects.select_for_update().filter(
        salesman=salesman,
        closing_date=closing_date,
    ).first()

    if existing and existing.status in [DailyClosingStatus.SUBMITTED, DailyClosingStatus.UNDER_REVIEW, DailyClosingStatus.APPROVED]:
        raise ValidationError(
            {"closing_date": f"A daily closing report for {closing_date} is already {existing.status}. Authorized reopening is required to make edits."}
        )

    # Calculate system ledger figures
    sales_recon = get_daily_sales_reconciliation(salesman, closing_date)
    payment_recon = get_daily_payment_reconciliation(salesman, closing_date)
    stock_recon = get_daily_stock_reconciliation(salesman, closing_date)

    expected_cash = payment_recon["expected_cash"]
    if actual_cash_handed_over is not None:
        actual_cash = Decimal(str(actual_cash_handed_over)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    elif existing:
        actual_cash = existing.actual_cash_handed_over
    else:
        actual_cash = expected_cash

    cash_diff = (actual_cash - expected_cash).quantize(Decimal("0.01"))

    if not existing:
        closing_number = generate_financial_code("CLS", DailyClosing, "closing_number")
        closing = DailyClosing.objects.create(
            closing_number=closing_number,
            salesman=salesman,
            closing_date=closing_date,
            total_sales=sales_recon["total_sales"],
            credit_sales=sales_recon["credit_sales"],
            cash_collected=payment_recon["cash_collected"],
            card_collected=payment_recon["card_collected"],
            bank_transfer_collected=payment_recon["bank_transfer_collected"],
            approved_cash_expenses=payment_recon["approved_cash_expenses"],
            expected_cash=expected_cash,
            actual_cash_handed_over=actual_cash,
            cash_difference=cash_diff,
            stock_issued=stock_recon["stock_issued"],
            stock_sold=stock_recon["stock_sold"],
            stock_returned=stock_recon["stock_returned"],
            stock_damaged=stock_recon["stock_damaged"],
            closing_notes=closing_notes,
            status=DailyClosingStatus.DRAFT,
        )
    else:
        closing = existing
        closing.total_sales = sales_recon["total_sales"]
        closing.credit_sales = sales_recon["credit_sales"]
        closing.cash_collected = payment_recon["cash_collected"]
        closing.card_collected = payment_recon["card_collected"]
        closing.bank_transfer_collected = payment_recon["bank_transfer_collected"]
        closing.approved_cash_expenses = payment_recon["approved_cash_expenses"]
        closing.expected_cash = expected_cash
        closing.actual_cash_handed_over = actual_cash
        closing.cash_difference = cash_diff
        closing.stock_issued = stock_recon["stock_issued"]
        closing.stock_sold = stock_recon["stock_sold"]
        closing.stock_returned = stock_recon["stock_returned"]
        closing.stock_damaged = stock_recon["stock_damaged"]
        if closing_notes:
            closing.closing_notes = closing_notes
        closing.save()

    # Reconcile product stock items
    actual_counts_map = actual_stock_counts or {}
    for item in stock_recon["items"]:
        prod_id = item["product_id"]
        product = Product.objects.get(id=prod_id)
        expected_c = item["closing_stock"]

        # If actual count was provided in dictionary, use it, else default to expected
        if prod_id in actual_counts_map:
            act_count = int(actual_counts_map[prod_id])
        else:
            act_count = expected_c

        diff = act_count - expected_c

        DailyClosingStockItem.objects.update_or_create(
            daily_closing=closing,
            product=product,
            defaults={
                "opening_stock": item["opening_stock"],
                "received_stock": item["received_stock"],
                "sold_stock": item["sold_stock"],
                "returned_stock": item["returned_stock"],
                "damaged_stock": item["damaged_stock"],
                "closing_stock": expected_c,
                "actual_stock": act_count,
                "difference": diff,
            },
        )

    return closing


# ===========================================================================
# 6. Workflow Transitions: Submit, Review, Reopen
# ===========================================================================
@transaction.atomic
def submit_daily_closing(closing: DailyClosing, user: User) -> DailyClosing:
    """
    Salesman submits the daily closing for manager review.
    """
    if closing.status not in [DailyClosingStatus.DRAFT, DailyClosingStatus.REJECTED]:
        raise ValidationError({"status": f"Cannot submit a daily closing with status '{closing.status}'."})

    closing.status = DailyClosingStatus.SUBMITTED
    closing.submitted_at = timezone.now()
    closing.save()
    return closing


@transaction.atomic
def review_daily_closing(
    closing: DailyClosing,
    manager_user: User,
    action: str,
    review_notes: str = "",
) -> DailyClosing:
    """
    Manager reviews a submitted daily closing (APPROVE, REJECT, or UNDER_REVIEW).
    """
    if manager_user.role not in [UserRole.OWNER, UserRole.MANAGER, UserRole.ACCOUNTANT]:
        raise ValidationError({"detail": "Only Managers, Owners, or Accountants can review daily closings."})

    action = action.upper()
    if action == "APPROVE":
        closing.status = DailyClosingStatus.APPROVED
        closing.reviewed_by = manager_user
        closing.reviewed_at = timezone.now()
    elif action == "REJECT":
        closing.status = DailyClosingStatus.REJECTED
        closing.reviewed_by = manager_user
        closing.reviewed_at = timezone.now()
    elif action == "UNDER_REVIEW":
        closing.status = DailyClosingStatus.UNDER_REVIEW
    else:
        raise ValidationError({"action": f"Invalid review action '{action}'. Choices: APPROVE, REJECT, UNDER_REVIEW."})

    if review_notes:
        closing.review_notes = review_notes

    closing.save()
    return closing


@transaction.atomic
def reopen_daily_closing(
    closing: DailyClosing,
    manager_user: User,
    reason: str,
) -> DailyClosing:
    """
    Authorized reopening of an approved or rejected report for corrections.
    """
    if manager_user.role not in [UserRole.OWNER, UserRole.MANAGER]:
        raise ValidationError({"detail": "Only Owners or Managers can reopen a closed daily report."})

    if not reason.strip():
        raise ValidationError({"reason": "A documented reason is required to reopen a daily closing report."})

    closing.status = DailyClosingStatus.DRAFT
    closing.review_notes = f"{closing.review_notes}\n[REOPENED by {manager_user.get_full_name()} on {timezone.now().strftime('%Y-%m-%d %H:%M')}]: {reason}".strip()
    closing.reviewed_by = None
    closing.reviewed_at = None
    closing.save()
    return closing


# ===========================================================================
# 7. Extended Owner Dashboard
# ===========================================================================
def get_extended_owner_dashboard(start_date=None, end_date=None) -> dict:
    """
    Extends Day 6 financial metrics with:
      - Salesman Closing Status for the period
      - Cash discrepancies across handovers and closings
      - Stock discrepancies across closings
      - Top-selling products
      - Sales and collections by salesman
    """
    # Base Day 6 financial metrics
    metrics = get_owner_dashboard_metrics(start_date=start_date, end_date=end_date)

    # Date filter
    filters = {}
    order_filters = {"status": OrderStatus.DELIVERED}
    if start_date and end_date:
        filters["closing_date__gte"] = start_date
        filters["closing_date__lte"] = end_date
        order_filters["order_date__gte"] = start_date
        order_filters["order_date__lte"] = end_date
    elif start_date:
        filters["closing_date"] = start_date
        order_filters["order_date"] = start_date

    # 1. Salesman Closing Status
    salesmen = User.objects.filter(role=UserRole.SALESMAN, is_active=True)
    closings_map = {
        c.salesman_id: c
        for c in DailyClosing.objects.filter(**filters).select_related("salesman")
    }

    salesmen_closing_status = []
    for sm in salesmen:
        c = closings_map.get(sm.id)
        salesmen_closing_status.append({
            "salesman_id": str(sm.id),
            "salesman_name": sm.get_full_name(),
            "has_closing": c is not None,
            "closing_id": str(c.id) if c else None,
            "closing_number": c.closing_number if c else None,
            "status": c.status if c else "PENDING_SUBMISSION",
            "total_sales": str(c.total_sales) if c else "0.00",
            "cash_difference": str(c.cash_difference) if c else "0.00",
        })

    # 2. Cash Discrepancies Monitor
    cash_discrepancies = []
    closings_with_cash_diff = DailyClosing.objects.filter(
        models.Q(cash_difference__lt=Decimal("0.00")) | models.Q(cash_difference__gt=Decimal("0.00")),
        **filters,
    )
    for c in closings_with_cash_diff:
        cash_discrepancies.append({
            "closing_id": str(c.id),
            "closing_number": c.closing_number,
            "salesman_name": c.salesman.get_full_name(),
            "closing_date": str(c.closing_date),
            "expected_cash": str(c.expected_cash),
            "actual_cash": str(c.actual_cash_handed_over),
            "difference": str(c.cash_difference),
            "status": c.status,
        })

    # 3. Stock Discrepancies Monitor
    stock_discrepancies = []
    stock_items_with_diff = DailyClosingStockItem.objects.filter(
        daily_closing__in=DailyClosing.objects.filter(**filters)
    ).exclude(difference=0).select_related("daily_closing", "daily_closing__salesman", "product")

    for item in stock_items_with_diff:
        stock_discrepancies.append({
            "closing_id": str(item.daily_closing_id),
            "closing_number": item.daily_closing.closing_number,
            "salesman_name": item.daily_closing.salesman.get_full_name(),
            "product_name": item.product.name,
            "closing_stock": item.closing_stock,
            "actual_stock": item.actual_stock,
            "difference": item.difference,
        })

    # 4. Top-Selling Products (by delivered eggs & revenue)
    top_products = []
    product_stats = (
        SalesOrderItem.objects.filter(order__in=SalesOrder.objects.filter(**order_filters))
        .values("product__id", "product__name", "product__egg_type", "product__size")
        .annotate(
            total_eggs=models.Sum("base_quantity"),
            total_revenue=models.Sum("line_total"),
        )
        .order_by("-total_eggs")[:5]
    )

    for p in product_stats:
        top_products.append({
            "product_id": str(p["product__id"]),
            "product_name": p["product__name"],
            "egg_type": p["product__egg_type"],
            "size": p["product__size"],
            "total_eggs_sold": p["total_eggs"] or 0,
            "total_revenue": str(p["total_revenue"] or Decimal("0.00")),
        })

    # 5. Sales by Salesman
    sales_by_salesman = (
        SalesOrder.objects.filter(**order_filters)
        .values("salesman__id", "salesman__first_name", "salesman__last_name")
        .annotate(
            order_count=models.Count("id"),
            total_sales_amount=models.Sum("total_amount"),
        )
        .order_by("-total_sales_amount")
    )
    salesman_performance = [
        {
            "salesman_id": str(s["salesman__id"]),
            "salesman_name": f"{s['salesman__first_name']} {s['salesman__last_name']}".strip(),
            "orders_count": s["order_count"],
            "sales_amount": str(s["total_sales_amount"] or Decimal("0.00")),
        }
        for s in sales_by_salesman
    ]

    metrics["closings_status"] = salesmen_closing_status
    metrics["cash_discrepancies"] = cash_discrepancies
    metrics["stock_discrepancies"] = stock_discrepancies
    metrics["top_products"] = top_products
    metrics["sales_by_salesman"] = salesman_performance

    return metrics
