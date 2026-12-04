"""
Finance Overview & Financial Reporting Service for Jadeed Al Jazeera CRM.

Implements:
  1. Customer-by-customer receivable calculation (no cross-customer advance netting).
  2. Historical COGS preservation using frozen InvoiceItem.cost_price.
  3. Separation of Supplier Purchase Bills (inventory) from Operating Expenses (utilities, rent, etc.).
  4. Separation of Settled Bank Transfers from Unsettled POS Card Clearing.
  5. Accurate Route Cash Awaiting Handover (retains pending and rejected handovers).
  6. Verified Supplier Tax Invoice VAT vs. Estimated GRN VAT (with FTA disclaimer).
  7. Damaged/spoiled egg stock write-offs deducted from operating profit.
  8. Real Supplier Outstanding balances from vendor bills.
  9. Role-based scoping: Executive (Owner/Accountant) vs. Operational (Manager).
"""

from decimal import Decimal, ROUND_HALF_UP
import datetime
from django.db import models
from django.db.models import Sum, Q, F
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import (
    Bill,
    BillCategory,
    BillPayment,
    BillStatus,
    Customer,
    DamageRecord,
    Expense,
    ExpenseCategory,
    ExpenseStatus,
    GoodsReceiptItem,
    GoodsReceiptNote,
    GoodsReceiptStatus,
    Invoice,
    InvoiceItem,
    InvoicePaymentMode,
    InvoiceStatus,
    PackagingUnit,
    Payment,
    PaymentAllocation,
    PaymentMethod,
    PaymentStatus,
    Product,
    ProductPrice,
    PurchaseOrder,
    PurchaseOrderItem,
    StockLocation,
    StockLocationType,
    StockMovement,
    Supplier,
    User,
    UserRole,
    Warehouse,
)

ZERO_DECIMAL = Decimal("0.00")
CENT_DECIMAL = Decimal("0.01")
BASELINE_EGG_COST = Decimal("0.35")  # Baseline cost: 0.35 AED per egg (10.50 AED / 30-egg tray)


def quantize_amount(value) -> Decimal:
    """Helper to convert int/float/Decimal/str to Decimal quantized to 2 decimal places."""
    if value is None:
        return ZERO_DECIMAL
    return Decimal(str(value)).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)


def resolve_period_dates(period: str = "this_month", start_date_str: str = None, end_date_str: str = None):
    """
    Resolves human-readable period name into (start_date, end_date) tuples.
    """
    today = timezone.localdate()
    period = (period or "this_month").lower()

    if period == "today":
        return today, today
    elif period == "this_week":
        start_date = today - datetime.timedelta(days=today.weekday())
        return start_date, today
    elif period == "this_month":
        start_date = today.replace(day=1)
        return start_date, today
    elif period == "previous_month":
        first_of_this_month = today.replace(day=1)
        last_of_prev_month = first_of_this_month - datetime.timedelta(days=1)
        first_of_prev_month = last_of_prev_month.replace(day=1)
        return first_of_prev_month, last_of_prev_month
    elif period == "this_year":
        start_date = today.replace(month=1, day=1)
        return start_date, today
    elif period == "custom":
        if not start_date_str:
            raise ValidationError({"start_date": "Start date is required for custom date range."})
        if not end_date_str:
            raise ValidationError({"end_date": "End date is required for custom date range."})
        try:
            start_date = datetime.date.fromisoformat(str(start_date_str))
            end_date = datetime.date.fromisoformat(str(end_date_str))
        except ValueError:
            raise ValidationError({"date": "Invalid date format. Expected YYYY-MM-DD."})
        if start_date > end_date:
            raise ValidationError({"date": "Start date cannot be after end date."})
        return start_date, end_date
    else:
        return today.replace(day=1), today


def get_product_unit_cost(product_id, packaging_unit_id, base_quantity=1, quantity=1, transaction_date=None) -> Decimal:
    """
    Determines fallback unit cost for historical line items lacking frozen cost:
      1. ProductPrice.purchase_price active on or before transaction_date.
      2. PurchaseOrderItem unit price before or on transaction_date.
      3. Baseline egg cost (0.35 AED/egg * base_quantity / quantity).
    """
    t_date = transaction_date or timezone.localdate()
    if product_id and packaging_unit_id:
        price_record = ProductPrice.objects.filter(
            product_id=product_id,
            packaging_unit_id=packaging_unit_id,
            is_active=True,
            effective_from__lte=t_date,
            purchase_price__isnull=False,
            purchase_price__gt=0,
        ).order_by("-effective_from").first()

        if price_record and price_record.purchase_price:
            return quantize_amount(price_record.purchase_price)

    po_item = PurchaseOrderItem.objects.filter(
        product_id=product_id,
        packaging_unit_id=packaging_unit_id,
        purchase_order__purchase_date__lte=t_date,
        purchase_order__goods_receipts__status=GoodsReceiptStatus.POSTED,
    ).order_by("-purchase_order__purchase_date").first()

    if po_item and po_item.unit_price > 0:
        return quantize_amount(po_item.unit_price)

    if base_quantity and quantity and quantity > 0:
        eggs_per_unit = Decimal(str(base_quantity)) / Decimal(str(quantity))
        return quantize_amount(eggs_per_unit * BASELINE_EGG_COST)

    return quantize_amount(BASELINE_EGG_COST * Decimal(str(base_quantity or 1)))


def calculate_cogs_for_invoices(invoices_qs) -> dict:
    """
    Calculates total Cost of Goods Sold (COGS) for all invoice line items.
    Strictly prefers frozen cost_price. Flags any unfrozen items as estimated.
    """
    invoice_items = InvoiceItem.objects.filter(
        invoice__in=invoices_qs
    ).select_related("product", "packaging_unit", "invoice")

    frozen_cogs = ZERO_DECIMAL
    estimated_cogs = ZERO_DECIMAL
    total_eggs_sold = 0
    estimated_lines_count = 0

    for item in invoice_items:
        if item.cost_price is not None and not item.is_cost_estimated:
            line_cost = quantize_amount(Decimal(str(item.quantity)) * Decimal(str(item.cost_price)))
            frozen_cogs += line_cost
        else:
            unit_cost = get_product_unit_cost(
                product_id=item.product_id,
                packaging_unit_id=item.packaging_unit_id,
                base_quantity=item.base_quantity,
                quantity=item.quantity,
                transaction_date=item.invoice.invoice_date,
            )
            line_cost = quantize_amount(Decimal(str(item.quantity)) * unit_cost)
            estimated_cogs += line_cost
            estimated_lines_count += 1

        total_eggs_sold += int(item.base_quantity or 0)

    total_cogs = frozen_cogs + estimated_cogs
    is_fully_frozen = (estimated_lines_count == 0)

    return {
        "total_cogs": total_cogs,
        "frozen_cogs": frozen_cogs,
        "estimated_cogs": estimated_cogs,
        "total_eggs_sold": total_eggs_sold,
        "is_fully_frozen": is_fully_frozen,
        "estimated_lines_count": estimated_lines_count,
    }


def calculate_customer_receivables_isolated() -> dict:
    """
    Calculates customer receivables customer-by-customer.
    Strictly guarantees that Customer B's advance never offsets Customer A's debt.
    """
    customers = Customer.objects.filter(is_active=True)
    valid_statuses = [InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID]

    total_debtor_receivables = ZERO_DECIMAL
    total_customer_advances = ZERO_DECIMAL
    raw_unpaid_invoices_sum = ZERO_DECIMAL
    raw_unallocated_advances_sum = ZERO_DECIMAL
    debtor_customers = []
    advance_customers = []

    for cust in customers:
        invoiced = Invoice.objects.filter(
            customer=cust,
            status__in=valid_statuses,
        ).aggregate(total=Sum("total_amount"))["total"] or ZERO_DECIMAL

        allocated = PaymentAllocation.objects.filter(
            payment__status=PaymentStatus.CONFIRMED,
            payment__customer=cust,
            invoice__status__in=valid_statuses,
        ).aggregate(total=Sum("allocated_amount"))["total"] or ZERO_DECIMAL

        total_payments = Payment.objects.filter(
            customer=cust,
            status=PaymentStatus.CONFIRMED,
        ).aggregate(total=Sum("amount"))["total"] or ZERO_DECIMAL

        unpaid_invoices = max(ZERO_DECIMAL, quantize_amount(invoiced) - quantize_amount(allocated))
        unallocated_advance = max(ZERO_DECIMAL, quantize_amount(total_payments) - quantize_amount(allocated))

        raw_unpaid_invoices_sum += unpaid_invoices
        raw_unallocated_advances_sum += unallocated_advance

        if unpaid_invoices > unallocated_advance:
            net_debt = unpaid_invoices - unallocated_advance
            total_debtor_receivables += net_debt
            debtor_customers.append({
                "customer_id": str(cust.id),
                "customer_code": cust.customer_code,
                "name": cust.name,
                "unpaid_invoices": float(unpaid_invoices),
                "unallocated_advance": float(unallocated_advance),
                "net_receivable": float(net_debt),
            })
        elif unallocated_advance > unpaid_invoices:
            net_credit = unallocated_advance - unpaid_invoices
            total_customer_advances += net_credit
            advance_customers.append({
                "customer_id": str(cust.id),
                "customer_code": cust.customer_code,
                "name": cust.name,
                "unallocated_advance": float(net_credit),
            })

    return {
        "gross_accounts_receivable": quantize_amount(total_debtor_receivables),
        "customer_advance_liabilities": quantize_amount(total_customer_advances),
        "raw_unpaid_invoices": quantize_amount(raw_unpaid_invoices_sum),
        "raw_unallocated_advances": quantize_amount(raw_unallocated_advances_sum),
        "debtor_customers_count": len(debtor_customers),
        "advance_customers_count": len(advance_customers),
        "debtors": debtor_customers[:10],
        "advances": advance_customers[:10],
    }


def calculate_damaged_stock_write_off(start_date, end_date) -> tuple[Decimal, int]:
    """
    Calculates cost of egg breakage and damage quarantined during the period.
    Deducted as an operational inventory write-off.
    """
    damages = DamageRecord.objects.filter(
        created_at__date__range=(start_date, end_date)
    ).select_related("product", "packaging_unit")

    total_write_off = ZERO_DECIMAL
    total_eggs_damaged = 0

    for d in damages:
        cost = get_product_unit_cost(
            product_id=d.product_id,
            packaging_unit_id=d.packaging_unit_id,
            base_quantity=d.base_quantity,
            quantity=d.quantity,
            transaction_date=d.created_at.date(),
        )
        line_loss = quantize_amount(Decimal(str(d.quantity)) * cost)
        total_write_off += line_loss
        total_eggs_damaged += int(d.base_quantity or 0)

    return total_write_off, total_eggs_damaged


def get_finance_overview_data(period: str = "this_month", start_date_str: str = None, end_date_str: str = None, requesting_user: User = None) -> dict:
    """
    Main analytics service delivering Basic ERP Finance metrics.
    Supports separate Executive and Operational permission tiers.
    """
    today = timezone.localdate()
    start_date, end_date = resolve_period_dates(period, start_date_str, end_date_str)

    is_manager_role = requesting_user and requesting_user.role == UserRole.MANAGER

    # -----------------------------------------------------------------------
    # 1. Total Sales (Issued Commercial Invoices in Period)
    # -----------------------------------------------------------------------
    valid_statuses = [InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID]
    period_invoices = Invoice.objects.filter(
        status__in=valid_statuses,
        invoice_date__range=(start_date, end_date),
    )

    sales_agg = period_invoices.aggregate(
        subtotal=Sum("subtotal"),
        discount=Sum("discount_amount"),
        taxable=Sum("taxable_amount"),
        tax=Sum("tax_amount"),
        total=Sum("total_amount"),
    )

    gross_sales = quantize_amount(sales_agg["subtotal"])
    sales_discount = quantize_amount(sales_agg["discount"])
    net_sales_revenue = quantize_amount(sales_agg["taxable"])  # Accrual Revenue (Net of VAT)
    output_vat = quantize_amount(sales_agg["tax"])
    total_invoiced = quantize_amount(sales_agg["total"])
    invoices_count = period_invoices.count()
    cash_invoices_qs = period_invoices.filter(payment_mode=InvoicePaymentMode.CASH)
    credit_invoices_qs = period_invoices.filter(payment_mode=InvoicePaymentMode.CREDIT)
    cash_invoices_total = quantize_amount(cash_invoices_qs.aggregate(total=Sum("total_amount"))["total"])
    credit_invoices_total = quantize_amount(credit_invoices_qs.aggregate(total=Sum("total_amount"))["total"])
    cash_invoices_count = cash_invoices_qs.count()
    credit_invoices_count = credit_invoices_qs.count()

    # -----------------------------------------------------------------------
    # 2. Total Purchases (Supplier Purchase Bills + Unbilled GRN Intake)
    # Prevents duplicate counting between PO, GRN, and Supplier Bill
    # -----------------------------------------------------------------------
    # A. Verified Supplier Purchase Bills
    verified_purchase_bills = Bill.objects.filter(
        category=BillCategory.SUPPLIER_PURCHASE,
        bill_date__range=(start_date, end_date),
    ).exclude(status=BillStatus.CANCELLED)

    bills_purchase_pre_vat = quantize_amount(verified_purchase_bills.aggregate(total=Sum("amount_before_vat"))["total"])
    verified_supplier_input_vat = quantize_amount(verified_purchase_bills.aggregate(total=Sum("vat_amount"))["total"])
    verified_purchase_total = quantize_amount(verified_purchase_bills.aggregate(total=Sum("total_amount"))["total"])

    # B. Unbilled GRN Intake (Posted GRNs not linked to any bill yet)
    billed_grn_ids = Bill.objects.filter(
        goods_receipt__isnull=False
    ).values_list("goods_receipt_id", flat=True)

    unbilled_grn_items = GoodsReceiptItem.objects.filter(
        goods_receipt__status=GoodsReceiptStatus.POSTED,
        goods_receipt__received_date__range=(start_date, end_date),
    ).exclude(goods_receipt_id__in=billed_grn_ids).select_related("purchase_order_item")

    unbilled_grn_cost = ZERO_DECIMAL
    estimated_grn_vat = ZERO_DECIMAL
    unbilled_eggs_received = 0

    for item in unbilled_grn_items:
        qty = Decimal(str(item.accepted_quantity or 0))
        price = Decimal(str(item.purchase_order_item.unit_price or "0.00"))
        rate = Decimal(str(item.purchase_order_item.vat_rate or "5.00"))
        line_cost = (qty * price).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)
        line_vat = (line_cost * rate / Decimal("100.00")).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)
        unbilled_grn_cost += line_cost
        estimated_grn_vat += line_vat
        unbilled_eggs_received += int(item.base_quantity or 0)

    total_purchase_costs = bills_purchase_pre_vat + unbilled_grn_cost

    # -----------------------------------------------------------------------
    # 3. Total Operating Expenses (Bills != SUPPLIER_PURCHASE + Petty Expenses)
    # -----------------------------------------------------------------------
    operating_bills = Bill.objects.filter(
        bill_date__range=(start_date, end_date),
    ).exclude(
        category=BillCategory.SUPPLIER_PURCHASE
    ).exclude(
        status=BillStatus.CANCELLED
    )
    operating_bills_total = quantize_amount(operating_bills.aggregate(total=Sum("amount_before_vat"))["total"])
    operating_bills_vat = quantize_amount(operating_bills.aggregate(total=Sum("vat_amount"))["total"])

    approved_petty_expenses = Expense.objects.filter(
        status=ExpenseStatus.APPROVED,
        expense_date__range=(start_date, end_date),
    )
    petty_expenses_total = quantize_amount(approved_petty_expenses.aggregate(total=Sum("amount"))["total"])

    total_operating_expenses = operating_bills_total + petty_expenses_total

    # Category breakdown combining bills and petty expenses
    expenses_by_category = []
    for cat_choice in BillCategory.choices:
        cat_key, cat_label = cat_choice
        if cat_key == BillCategory.SUPPLIER_PURCHASE:
            continue
        bill_amt = quantize_amount(operating_bills.filter(category=cat_key).aggregate(total=Sum("amount_before_vat"))["total"])
        expenses_by_category.append({
            "category": cat_key,
            "label": str(cat_label),
            "amount": float(bill_amt),
        })

    # -----------------------------------------------------------------------
    # 4. Gross Profit, 5. Operating Profit & Damaged Stock Write-Off
    # -----------------------------------------------------------------------
    cogs_info = calculate_cogs_for_invoices(period_invoices)
    cogs_total = cogs_info["total_cogs"]
    gross_profit = quantize_amount(net_sales_revenue - cogs_total)
    gross_profit_margin = (
        quantize_amount((gross_profit / net_sales_revenue) * Decimal("100.00"))
        if net_sales_revenue > ZERO_DECIMAL
        else ZERO_DECIMAL
    )

    damage_loss, eggs_damaged_count = calculate_damaged_stock_write_off(start_date, end_date)

    operating_profit = quantize_amount(gross_profit - total_operating_expenses - damage_loss)
    operating_profit_margin = (
        quantize_amount((operating_profit / net_sales_revenue) * Decimal("100.00"))
        if net_sales_revenue > ZERO_DECIMAL
        else ZERO_DECIMAL
    )

    # -----------------------------------------------------------------------
    # 6. VAT Summary Estimate (Separating Verified vs. Estimated GRN VAT)
    # -----------------------------------------------------------------------
    total_verified_input_vat = verified_supplier_input_vat + operating_bills_vat
    estimated_total_input_vat = total_verified_input_vat + estimated_grn_vat

    verified_net_vat = quantize_amount(output_vat - total_verified_input_vat)
    estimated_net_vat = quantize_amount(output_vat - estimated_total_input_vat)

    # -----------------------------------------------------------------------
    # 7. Customer Collections & Custody Balances
    # -----------------------------------------------------------------------
    period_payments = Payment.objects.filter(
        status=PaymentStatus.CONFIRMED,
        payment_date__range=(start_date, end_date),
    )
    total_collections = quantize_amount(period_payments.aggregate(total=Sum("amount"))["total"])
    cash_collected = quantize_amount(
        period_payments.filter(payment_method=PaymentMethod.CASH).aggregate(total=Sum("amount"))["total"]
    )
    card_collected = quantize_amount(
        period_payments.filter(payment_method=PaymentMethod.CARD).aggregate(total=Sum("amount"))["total"]
    )
    bank_collected = quantize_amount(
        period_payments.filter(payment_method=PaymentMethod.BANK_TRANSFER).aggregate(total=Sum("amount"))["total"]
    )

    # All-time operational movements
    all_cash_in = quantize_amount(
        Payment.objects.filter(status=PaymentStatus.CONFIRMED, payment_method=PaymentMethod.CASH).aggregate(total=Sum("amount"))["total"]
    )
    all_cash_out = quantize_amount(
        BillPayment.objects.filter(status=PaymentStatus.CONFIRMED, payment_method=PaymentMethod.CASH).aggregate(total=Sum("amount"))["total"]
    ) + quantize_amount(
        Expense.objects.filter(status=ExpenseStatus.APPROVED, payment_method=PaymentMethod.CASH).aggregate(total=Sum("amount"))["total"]
    )
    physical_cash_balance = quantize_amount(all_cash_in - all_cash_out)

    all_bank_in = quantize_amount(
        Payment.objects.filter(status=PaymentStatus.CONFIRMED, payment_method=PaymentMethod.BANK_TRANSFER).aggregate(total=Sum("amount"))["total"]
    )
    all_bank_out = quantize_amount(
        BillPayment.objects.filter(status=PaymentStatus.CONFIRMED, payment_method=PaymentMethod.BANK_TRANSFER).aggregate(total=Sum("amount"))["total"]
    ) + quantize_amount(
        Expense.objects.filter(status=ExpenseStatus.APPROVED, payment_method=PaymentMethod.BANK_TRANSFER).aggregate(total=Sum("amount"))["total"]
    )
    settled_bank_balance = quantize_amount(all_bank_in - all_bank_out)

    # POS Card Clearing (Cards collected awaiting settlement minus any card payments)
    all_card_in = quantize_amount(
        Payment.objects.filter(status=PaymentStatus.CONFIRMED, payment_method=PaymentMethod.CARD).aggregate(total=Sum("amount"))["total"]
    )
    all_card_out = quantize_amount(
        BillPayment.objects.filter(status=PaymentStatus.CONFIRMED, payment_method=PaymentMethod.CARD).aggregate(total=Sum("amount"))["total"]
    )
    pos_card_clearing = quantize_amount(all_card_in - all_card_out)

    # Route cash awaiting verified handover
    route_cash_awaiting_handover = quantize_amount(
        Payment.objects.filter(
            status=PaymentStatus.CONFIRMED,
            payment_method=PaymentMethod.CASH,
            received_by__role=UserRole.SALESMAN,
        ).filter(
            Q(handover__isnull=True) | Q(handover__status__in=["PENDING", "DISCREPANCY", "REJECTED"])
        ).aggregate(total=Sum("amount"))["total"]
    )

    # -----------------------------------------------------------------------
    # 8. Customer Receivables & Supplier Outstanding Balances
    # -----------------------------------------------------------------------
    receivables_info = calculate_customer_receivables_isolated()

    # Supplier Outstanding (Accounts Payable from unpaid/partially paid bills)
    unpaid_bills = Bill.objects.exclude(status__in=[BillStatus.PAID, BillStatus.CANCELLED])
    total_supplier_outstanding = ZERO_DECIMAL
    supplier_aging = []

    for b in unpaid_bills.select_related("supplier"):
        out_amt = b.outstanding_amount
        if out_amt > ZERO_DECIMAL:
            total_supplier_outstanding += out_amt
            supplier_aging.append({
                "bill_id": str(b.id),
                "bill_number": b.bill_number,
                "vendor_name": b.supplier.name if b.supplier else b.vendor_name,
                "category": b.category,
                "total_amount": float(b.total_amount),
                "outstanding_amount": float(out_amt),
                "due_date": str(b.due_date) if b.due_date else None,
                "is_overdue": b.is_overdue,
            })

    # -----------------------------------------------------------------------
    # 9. Monthly Summary Trend (Last 12 Months)
    # -----------------------------------------------------------------------
    monthly_trend = []
    current_iter_date = today.replace(day=1)
    for _ in range(12):
        m_start = current_iter_date
        if m_start.month == 12:
            m_next = m_start.replace(year=m_start.year + 1, month=1, day=1)
        else:
            m_next = m_start.replace(month=m_start.month + 1, day=1)
        m_end = m_next - datetime.timedelta(days=1)

        m_inv = Invoice.objects.filter(status__in=valid_statuses, invoice_date__range=(m_start, m_end))
        m_sales = quantize_amount(m_inv.aggregate(total=Sum("taxable_amount"))["total"])
        m_cogs = calculate_cogs_for_invoices(m_inv)["total_cogs"]
        m_gp = quantize_amount(m_sales - m_cogs)

        m_bills = quantize_amount(
            Bill.objects.filter(bill_date__range=(m_start, m_end)).exclude(category=BillCategory.SUPPLIER_PURCHASE).exclude(status=BillStatus.CANCELLED).aggregate(total=Sum("amount_before_vat"))["total"]
        )
        m_petty = quantize_amount(
            Expense.objects.filter(status=ExpenseStatus.APPROVED, expense_date__range=(m_start, m_end)).aggregate(total=Sum("amount"))["total"]
        )
        m_exp = m_bills + m_petty
        m_op = quantize_amount(m_gp - m_exp)
        m_coll = quantize_amount(
            Payment.objects.filter(status=PaymentStatus.CONFIRMED, payment_date__range=(m_start, m_end)).aggregate(total=Sum("amount"))["total"]
        )

        monthly_trend.append({
            "month_key": m_start.strftime("%Y-%m"),
            "month_label": m_start.strftime("%b %Y"),
            "sales_revenue": float(m_sales),
            "cogs": float(m_cogs),
            "gross_profit": float(m_gp),
            "operating_expenses": float(m_exp),
            "operating_profit": float(m_op),
            "net_profit": float(m_op),
            "collections": float(m_coll),
        })

        prev_month_end = m_start - datetime.timedelta(days=1)
        current_iter_date = prev_month_end.replace(day=1)

    monthly_trend.reverse()

    # -----------------------------------------------------------------------
    # Assemble Response based on Role Tier
    # -----------------------------------------------------------------------
    # Supplier payments during period
    supplier_payments_total = quantize_amount(
        BillPayment.objects.filter(
            status=PaymentStatus.CONFIRMED,
            bill__category=BillCategory.SUPPLIER_PURCHASE,
            payment_date__range=(start_date, end_date),
        ).aggregate(total=Sum("amount"))["total"]
    )
    has_supplier_bills = Bill.objects.filter(category=BillCategory.SUPPLIER_PURCHASE).exists()
    has_bill_payments = BillPayment.objects.filter(bill__category=BillCategory.SUPPLIER_PURCHASE).exists()

    response_data = {
        "period": {
            "name": period,
            "start_date": str(start_date),
            "end_date": str(end_date),
            "today": str(today),
        },
        "sales": {
            "gross_sales": float(gross_sales),
            "gross_sales_invoiced": float(gross_sales),
            "discount_amount": float(sales_discount),
            "total_discounts": float(sales_discount),
            "net_sales": float(net_sales_revenue),
            "net_sales_revenue": float(net_sales_revenue),
            "total_invoiced": float(total_invoiced),
            "output_vat": float(output_vat),
            "invoices_count": invoices_count,
            "cash_invoices_total": float(cash_invoices_total),
            "credit_invoices_total": float(credit_invoices_total),
            "cash_invoices_count": cash_invoices_count,
            "credit_invoices_count": credit_invoices_count,
        },
        "purchases": {
            "actual_purchase_cost": float(total_purchase_costs),
            "total_purchase_costs": float(total_purchase_costs),
            "verified_bills_cost": float(bills_purchase_pre_vat),
            "unbilled_grn_intake_cost": float(unbilled_grn_cost),
            "unbilled_eggs_intake": unbilled_eggs_received,
            "notes": "Verified supplier bills + unbilled GRN physical intake. Prevents double counting.",
        },
        "purchase_costs": {
            "actual_received_cost": float(total_purchase_costs),
            "eligible_input_vat": float(total_verified_input_vat + estimated_grn_vat),
            "total_eggs_received": unbilled_eggs_received,
            "verified_bills_cost": float(bills_purchase_pre_vat),
            "unbilled_grn_intake_cost": float(unbilled_grn_cost),
        },
        "expenses": {
            "total": float(total_operating_expenses),
            "total_operating_expenses": float(total_operating_expenses),
            "bills_amount": float(operating_bills_total),
            "petty_amount": float(petty_expenses_total),
            "by_category": expenses_by_category,
        },
        "operating_expenses": {
            "total": float(total_operating_expenses),
            "total_operating_expenses": float(total_operating_expenses),
            "bills_amount": float(operating_bills_total),
            "petty_amount": float(petty_expenses_total),
            "by_category": expenses_by_category,
        },
        "profitability": {
            "cogs": float(cogs_total),
            "is_fully_frozen": cogs_info["is_fully_frozen"],
            "is_cogs_fully_frozen": cogs_info["is_fully_frozen"],
            "cogs_estimated_amount": float(cogs_info["estimated_cogs"]),
            "eggs_sold_count": cogs_info["total_eggs_sold"],
            "gross_profit": float(gross_profit),
            "gross_profit_margin_pct": float(gross_profit_margin),
            "damaged_stock_write_off": float(damage_loss),
            "eggs_damaged_count": eggs_damaged_count,
            "net_profit": float(operating_profit),
            "net_profit_margin_pct": float(operating_profit_margin),
            "estimated_operating_profit": float(operating_profit),
            "operating_profit": float(operating_profit),
            "operating_profit_margin_pct": float(operating_profit_margin),
        },
        "vat": {
            "output_vat": float(output_vat),
            "eligible_input_vat": float(total_verified_input_vat + estimated_grn_vat),
            "net_vat_payable": float(estimated_net_vat),
            "vat_status": "PAYABLE" if estimated_net_vat > 0 else ("REFUNDABLE" if estimated_net_vat < 0 else "ZERO"),
            "verified_supplier_input_vat": float(total_verified_input_vat),
            "estimated_grn_vat": float(estimated_grn_vat),
            "verified_net_vat_payable": float(verified_net_vat),
            "estimated_net_vat_payable": float(estimated_net_vat),
            "disclaimer": "Operational Tax Estimate — Subject to Verified Supplier Tax Invoices. Not an official FTA VAT return.",
        },
        "collections": {
            "total": float(total_collections),
            "cash": float(cash_collected),
            "card": float(card_collected),
            "card_clearing": float(card_collected),
            "bank_transfer": float(bank_collected),
            "settled_bank": float(bank_collected),
        },
        "cash_balance": {
            "operating_cash_balance": float(physical_cash_balance),
            "route_cash_in_transit": float(route_cash_awaiting_handover),
        },
        "bank_balance": {
            "operating_bank_balance": None if is_manager_role else float(settled_bank_balance),
        },
        "custody": {
            "physical_cash_balance": float(physical_cash_balance),
            "route_cash_awaiting_handover": float(route_cash_awaiting_handover),
            "settled_bank_balance": None if is_manager_role else float(settled_bank_balance),
            "pos_card_clearing": float(pos_card_clearing),
            "balance_notes": "Operational Net Inflows/Outflows. Opening balances unconfigured.",
        },
        "receivables": {
            "gross_accounts_receivable": float(receivables_info["gross_accounts_receivable"]),
            "customer_advance_liabilities": float(receivables_info["customer_advance_liabilities"]),
            "total_unpaid_invoices": float(receivables_info["raw_unpaid_invoices"]),
            "unallocated_customer_credits": float(receivables_info["raw_unallocated_advances"]),
            "net_receivables": float(receivables_info["raw_unpaid_invoices"] - receivables_info["raw_unallocated_advances"]),
            "debtors_count": receivables_info.get("debtor_customers_count", 0),
            "advances_count": receivables_info.get("advance_customers_count", 0),
            "top_debtors": receivables_info.get("debtors", []),
            "top_advances": receivables_info.get("advances", []),
        },
        "supplier_payments": {
            "available": True if has_bill_payments else False,
            "status_label": "Active" if has_bill_payments else "Not Implemented",
            "value": float(supplier_payments_total) if has_bill_payments else None,
            "total_paid": float(supplier_payments_total),
        },
        "supplier_outstanding": {
            "available": True if has_supplier_bills else False,
            "status_label": "Active" if has_supplier_bills else "Not Implemented",
            "value": float(quantize_amount(total_supplier_outstanding)) if has_supplier_bills else None,
            "total_supplier_outstanding": float(quantize_amount(total_supplier_outstanding)),
            "unpaid_bills_count": len(supplier_aging),
            "bills": supplier_aging[:10],
        },
        "monthly_trend": monthly_trend,
        "explanations": {
            "sales": "Accrual sales revenue excluding VAT, based on issued and paid invoices.",
            "purchases": "Goods received into inventory plus verified supplier bills.",
            "gross_profit": "Net sales revenue minus Cost of Goods Sold (COGS).",
            "net_profit": "Gross profit minus total operating expenses and inventory write-offs.",
            "vat": "Output VAT on sales minus verified supplier input VAT and estimated intake VAT.",
            "cash_balance": "Physical cash collected from sales minus cash operating expenses.",
            "bank_balance": "Settled wire transfers and bank deposits minus bank disbursements.",
        },
    }

    # Restrict Confidential Corporate Fields from Operations Manager
    if is_manager_role:
        response_data["role_tier"] = "OPERATIONAL"
        response_data["notice"] = "Operational finance view. Corporate profit, COGS, and bank balances are restricted."
        response_data["profitability"] = {
            "notice": "Corporate COGS and profit metrics are restricted for Operations Managers.",
        }
        return response_data

    # Executive Tier (Owner & Accountant)
    response_data["role_tier"] = "EXECUTIVE"
    return response_data
