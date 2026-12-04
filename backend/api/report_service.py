"""
Financial Reporting & CSV / PDF Export Service — Day 6.

Generates:
  - Daily Sales Report
  - Daily Collections Report
  - Customer Outstanding Receivables Report
  - Salesman Collections Report
  - Cash Handover Audit Report
  - Expense Report
  - Customer Account Statement (CSV & PDF)
"""

import csv
import io
from decimal import Decimal
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from .models import (
    Customer,
    Expense,
    ExpenseStatus,
    Invoice,
    InvoicePaymentMode,
    InvoiceSource,
    InvoiceStatus,
    Payment,
    PaymentAllocation,
    PaymentMethod,
    PaymentStatus,
    CashHandover,
    User,
    UserRole,
)
from .payment_service import get_customer_statement, get_customer_account_balance
from .sales_service import get_company_tax_profile


def export_statement_csv(statement_data: dict) -> str:
    """Exports customer account statement as a CSV string."""
    output = io.StringIO()
    writer = csv.writer(output)

    cust = statement_data["customer"]
    writer.writerow(["Jadeed Al Jazeera Egg Trading LLC - Statement of Account"])
    writer.writerow(["Customer Name", cust["name"]])
    writer.writerow(["Customer Code", cust["code"]])
    writer.writerow(["Phone", cust["phone"]])
    writer.writerow(["Area", cust["area"]])
    writer.writerow(["Credit Limit (AED)", cust["credit_limit"]])
    writer.writerow([])
    writer.writerow(["Date", "Transaction Type", "Reference", "Description", "Debit (AED)", "Credit (AED)", "Balance (AED)"])

    for tx in statement_data["transactions"]:
        writer.writerow([
            tx["date"],
            tx["type"],
            tx["reference"],
            tx["description"],
            f"{tx['debit']:.2f}",
            f"{tx['credit']:.2f}",
            f"{tx['balance']:.2f}",
        ])

    writer.writerow([])
    writer.writerow(["Total Invoiced (Debit)", f"{statement_data['total_debit']:.2f}"])
    writer.writerow(["Total Paid (Credit)", f"{statement_data['total_credit']:.2f}"])
    writer.writerow(["Closing Balance (AED)", f"{statement_data['closing_balance']:.2f}"])

    return output.getvalue()


def export_statement_pdf(statement_data: dict) -> bytes:
    """Generates a professional PDF statement of account using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#1e293b"),
    )
    meta_style = ParagraphStyle(
        "MetaText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#475569"),
    )
    bold_style = ParagraphStyle(
        "BoldText",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#0f172a"),
    )

    story = []
    cust = statement_data["customer"]
    company = get_company_tax_profile()

    story.append(Paragraph(company["company_name"].upper(), title_style))
    story.append(Paragraph(f"{company['company_address']} • TRN: {company['company_trn']}", meta_style))
    story.append(Spacer(1, 4 * mm))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#059669"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph("STATEMENT OF ACCOUNT", ParagraphStyle("SubHead", parent=title_style, fontSize=14, leading=16, textColor=colors.HexColor("#059669"))))
    story.append(Spacer(1, 2 * mm))

    # Customer summary table
    cust_table_data = [
        [Paragraph(f"<b>Customer:</b> {cust['name']} ({cust['code']})", meta_style), Paragraph(f"<b>Statement Date:</b> {timezone.localdate().strftime('%d-%b-%Y')}", meta_style)],
        [Paragraph(f"<b>Area / Address:</b> {cust['area'] or 'Dubai'}, UAE", meta_style), Paragraph(f"<b>Credit Limit:</b> AED {cust['credit_limit']:.2f}", meta_style)],
        [Paragraph(f"<b>Phone:</b> {cust['phone']}", meta_style), Paragraph(f"<b>Closing Balance:</b> <b>AED {statement_data['closing_balance']:.2f}</b>", bold_style)],
    ]
    cust_table = Table(cust_table_data, colWidths=[100 * mm, 80 * mm])
    cust_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("PADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(cust_table)
    story.append(Spacer(1, 5 * mm))

    # Transactions Table
    tx_headers = ["Date", "Type", "Reference", "Description", "Debit (AED)", "Credit (AED)", "Balance (AED)"]
    tx_rows = [tx_headers]

    for tx in statement_data["transactions"]:
        tx_rows.append([
            tx["date"],
            tx["type"],
            tx["reference"],
            Paragraph(tx["description"][:40], meta_style),
            f"{tx['debit']:.2f}" if tx["debit"] > 0 else "-",
            f"{tx['credit']:.2f}" if tx["credit"] > 0 else "-",
            f"{tx['balance']:.2f}",
        ])

    tx_table = Table(tx_rows, colWidths=[20 * mm, 18 * mm, 30 * mm, 46 * mm, 22 * mm, 22 * mm, 24 * mm])
    tx_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#059669")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("ALIGN", (4, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("PADDING", (0, 0), (-1, -1), 4),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
    ]))
    story.append(tx_table)
    story.append(Spacer(1, 6 * mm))

    # Totals Table
    totals_data = [
        ["Total Invoiced (Debit):", f"AED {statement_data['total_debit']:.2f}"],
        ["Total Collections (Credit):", f"AED {statement_data['total_credit']:.2f}"],
        ["Net Outstanding Balance:", f"AED {statement_data['closing_balance']:.2f}"],
    ]
    tot_table = Table(totals_data, colWidths=[130 * mm, 50 * mm])
    tot_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (1, 2), (1, 2), colors.HexColor("#059669")),
        ("LINEABOVE", (0, 2), (-1, 2), 1, colors.HexColor("#059669")),
        ("PADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(tot_table)

    doc.build(story)
    return buffer.getvalue()


def export_collections_csv(start_date=None, end_date=None, salesman=None) -> str:
    """Exports daily payment collections as CSV."""
    output = io.StringIO()
    writer = csv.writer(output)

    payments = Payment.objects.filter(status=PaymentStatus.CONFIRMED).select_related("customer", "received_by")
    if start_date:
        payments = payments.filter(payment_date__gte=start_date)
    if end_date:
        payments = payments.filter(payment_date__lte=end_date)
    if salesman:
        payments = payments.filter(received_by=salesman)

    writer.writerow(["Jadeed Al Jazeera Egg Trading LLC - Collections Report"])
    writer.writerow(["Generated At", timezone.now().strftime("%Y-%m-%d %H:%M:%S")])
    writer.writerow([])
    writer.writerow(["Payment Number", "Date", "Customer Code", "Customer Name", "Method", "Reference", "Collected By", "Amount (AED)", "Allocated (AED)", "Unallocated (AED)"])

    total_amt = Decimal("0.00")
    for p in payments:
        total_amt += p.amount
        writer.writerow([
            p.payment_number,
            str(p.payment_date),
            p.customer.customer_code,
            p.customer.name,
            p.get_payment_method_display(),
            p.reference_number,
            p.received_by.get_full_name() or p.received_by.email,
            f"{p.amount:.2f}",
            f"{p.total_allocated:.2f}",
            f"{p.unallocated_amount:.2f}",
        ])

    writer.writerow([])
    writer.writerow(["Total Collections (AED)", "", "", "", "", "", "", f"{total_amt:.2f}"])
    return output.getvalue()


def export_outstanding_receivables_csv() -> str:
    """Exports customer receivables summary as CSV."""
    output = io.StringIO()
    writer = csv.writer(output)

    customers = Customer.objects.filter(is_active=True).select_related("assigned_salesman")

    writer.writerow(["Jadeed Al Jazeera Egg Trading LLC - Outstanding Receivables Report"])
    writer.writerow(["Generated At", timezone.now().strftime("%Y-%m-%d %H:%M:%S")])
    writer.writerow([])
    writer.writerow(["Customer Code", "Customer Name", "Area", "Assigned Salesman", "Credit Limit", "Total Invoiced", "Total Payments", "Outstanding Receivables (AED)", "Unallocated Payments (AED)", "Net Balance (AED)"])

    total_receivables = Decimal("0.00")
    for c in customers:
        bal = get_customer_account_balance(c)
        total_receivables += bal["outstanding_receivables"]
        writer.writerow([
            c.customer_code,
            c.name,
            c.area,
            c.assigned_salesman.get_full_name() if c.assigned_salesman else "None",
            f"{bal['credit_limit']:.2f}",
            f"{bal['total_invoiced']:.2f}",
            f"{bal['total_payments']:.2f}",
            f"{bal['outstanding_receivables']:.2f}",
            f"{bal['unallocated_payments']:.2f}",
            f"{bal['net_balance']:.2f}",
        ])

    writer.writerow([])
    writer.writerow(["Total Outstanding Receivables (AED)", "", "", "", "", "", "", f"{total_receivables:.2f}"])
    return output.getvalue()


def export_daily_sales_csv(start_date=None, end_date=None, source=None, payment_mode=None) -> str:
    """Exports itemized sales tax invoices (both Automatic and Manual) with Cash/Credit payment mode as CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    company = get_company_tax_profile()

    invoices = (
        Invoice.objects.exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])
        .select_related("customer", "sales_order", "created_by")
        .order_by("-invoice_date", "-created_at")
    )
    if start_date:
        invoices = invoices.filter(invoice_date__gte=start_date)
    if end_date:
        invoices = invoices.filter(invoice_date__lte=end_date)
    if source and source.upper() in (InvoiceSource.AUTOMATIC, InvoiceSource.MANUAL):
        invoices = invoices.filter(source=source.upper())
    if payment_mode and payment_mode.upper() in InvoicePaymentMode.values:
        invoices = invoices.filter(payment_mode=payment_mode.upper())

    writer.writerow([f"{company['company_name']} - Daily Sales & Tax Invoice Report (TRN: {company['company_trn']})"])
    writer.writerow(["Generated At", timezone.now().strftime("%Y-%m-%d %H:%M:%S")])
    writer.writerow([])
    writer.writerow([
        "Invoice Number",
        "Source",
        "Payment Mode",
        "Paper/External Ref",
        "Invoice Date",
        "Customer Code",
        "Customer Name",
        "Customer TRN",
        "Subtotal (AED)",
        "Discount (AED)",
        "Taxable (AED)",
        "VAT 5% (AED)",
        "Total (AED)",
        "Paid (AED)",
        "Outstanding (AED)",
        "Status",
        "Stock Treatment",
        "Created By",
    ])

    sum_taxable = Decimal("0.00")
    sum_vat = Decimal("0.00")
    sum_total = Decimal("0.00")
    sum_paid = Decimal("0.00")
    sum_out = Decimal("0.00")
    cash_total = Decimal("0.00")
    cash_count = 0
    credit_total = Decimal("0.00")
    credit_count = 0

    for inv in invoices:
        paid_amt = inv.total_paid
        out_amt = inv.outstanding_balance
        sum_taxable += inv.taxable_amount
        sum_vat += inv.tax_amount
        sum_total += inv.total_amount
        sum_paid += paid_amt
        sum_out += out_amt
        if inv.payment_mode == InvoicePaymentMode.CASH:
            cash_total += inv.total_amount
            cash_count += 1
        elif inv.payment_mode == InvoicePaymentMode.CREDIT:
            credit_total += inv.total_amount
            credit_count += 1

        writer.writerow([
            inv.invoice_number,
            inv.get_source_display(),
            inv.get_payment_mode_display(),
            inv.external_reference,
            str(inv.invoice_date),
            inv.customer.customer_code,
            inv.customer_name or inv.customer.name,
            inv.customer_trn or inv.customer.trn,
            f"{inv.subtotal:.2f}",
            f"{inv.discount_amount:.2f}",
            f"{inv.taxable_amount:.2f}",
            f"{inv.tax_amount:.2f}",
            f"{inv.total_amount:.2f}",
            f"{paid_amt:.2f}",
            f"{out_amt:.2f}",
            inv.get_status_display(),
            inv.get_stock_treatment_display(),
            inv.created_by.get_full_name() or inv.created_by.email if inv.created_by else "",
        ])

    writer.writerow([])
    writer.writerow([
        "TOTALS",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        f"{sum_taxable:.2f}",
        f"{sum_vat:.2f}",
        f"{sum_total:.2f}",
        f"{sum_paid:.2f}",
        f"{sum_out:.2f}",
        "",
        "",
        "",
    ])
    writer.writerow(["Cash Invoices Count", cash_count, "Cash Invoices Total (AED)", f"{cash_total:.2f}"])
    writer.writerow(["Credit Invoices Count", credit_count, "Credit Invoices Total (AED)", f"{credit_total:.2f}"])
    return output.getvalue()
