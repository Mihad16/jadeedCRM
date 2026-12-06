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
import zipfile
from decimal import Decimal
from xml.sax.saxutils import escape as xml_escape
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
    period = statement_data.get("period", {})
    period_str = (
        f"{period.get('start_date') or 'Beginning'} to {period.get('end_date') or 'Present'}"
        if (period.get("start_date") or period.get("end_date"))
        else "All Time"
    )
    writer.writerow(["Jadeed Al Jazeera Egg Trading LLC - Statement of Account"])
    writer.writerow(["Customer Name", cust["name"]])
    writer.writerow(["Customer Code", cust["code"]])
    writer.writerow(["Phone", cust["phone"]])
    writer.writerow(["Area", cust["area"]])
    writer.writerow(["Statement Period", period_str])
    writer.writerow(["Credit Limit (AED)", f"{cust['credit_limit']:.2f}"])
    writer.writerow(["Opening Balance (AED)", f"{statement_data.get('opening_balance', 0):.2f}"])
    writer.writerow([])
    writer.writerow([
        "Date & Time",
        "Transaction Type",
        "Reference",
        "Description",
        "Payment Method",
        "Recorded / Collected By",
        "Debit (AED)",
        "Credit (AED)",
        "Running Balance (AED)",
    ])

    for tx in statement_data["transactions"]:
        writer.writerow([
            tx.get("date_time") or tx["date"],
            tx.get("category") or tx["type"],
            tx["reference"],
            tx["description"],
            tx.get("payment_method") or tx.get("payment_mode") or "",
            tx.get("recorded_by") or tx.get("received_by_name") or "",
            f"{tx['debit']:.2f}",
            f"{tx['credit']:.2f}",
            f"{tx['balance']:.2f}",
        ])

    writer.writerow([])
    writer.writerow(["Opening Balance (AED)", f"{statement_data.get('opening_balance', 0):.2f}"])
    writer.writerow(["Credit Sales (AED)", f"{statement_data.get('total_credit_sales', 0):.2f}"])
    writer.writerow(["Cash Sales (AED)", f"{statement_data.get('total_cash_sales', 0):.2f}"])
    writer.writerow(["Payments Received (AED)", f"{statement_data.get('total_payments', statement_data['total_credit']):.2f}"])
    writer.writerow(["Total Invoiced (Debit)", f"{statement_data['total_debit']:.2f}"])
    writer.writerow(["Total Paid (Credit)", f"{statement_data['total_credit']:.2f}"])
    writer.writerow(["Closing Balance (AED)", f"{statement_data['closing_balance']:.2f}"])

    return output.getvalue()


def _xlsx_col_letter(idx: int) -> str:
    """Converts 1-based column index to Excel column letter (1->A, 27->AA)."""
    result = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        result = chr(65 + rem) + result
    return result


def export_statement_xlsx(statement_data: dict) -> bytes:
    """
    Generates a valid Excel (.xlsx) customer account statement containing
    company/customer headers, summary totals, and all chronological transaction rows.
    """
    cust = statement_data["customer"]
    company = get_company_tax_profile()
    period = statement_data.get("period", {})
    period_str = (
        f"{period.get('start_date') or 'Beginning'} to {period.get('end_date') or 'Present'}"
        if (period.get("start_date") or period.get("end_date"))
        else "All Time"
    )
    summary = statement_data.get("summary", {})
    opening_bal = float(statement_data.get("opening_balance", 0))
    credit_sales = float(summary.get("credit_sales", statement_data.get("total_credit_sales", 0)))
    cash_sales = float(summary.get("cash_sales", statement_data.get("total_cash_sales", 0)))
    payments_recv = float(summary.get("payments_received", statement_data.get("total_credit", 0)))
    discounts = float(summary.get("discounts", statement_data.get("total_discounts", 0)))
    total_debit = float(statement_data.get("total_debit", 0))
    total_credit = float(statement_data.get("total_credit", 0))
    closing_bal = float(statement_data.get("closing_balance", 0))

    rows = [
        [company.get("company_name", "Jadeed Al Jazeera Egg Trading LLC"), "", "", "", "", "", "", "", ""],
        [f"{company.get('company_address', '')} | TRN: {company.get('company_trn', '')}", "", "", "", "", "", "", "", ""],
        ["CUSTOMER ACCOUNT STATEMENT", "", "", "", "", "", "", "", ""],
        [],
        ["Customer Name", cust["name"], "", "Statement Period", period_str],
        ["Customer Code", cust["code"], "", "Credit Limit (AED)", float(cust.get("credit_limit", 0))],
        ["Phone", cust.get("phone", ""), "", "Generated On", timezone.localdate().strftime("%Y-%m-%d")],
        ["Area / Address", f"{cust.get('area', '')} {cust.get('address', '')}".strip(), "", "Customer TRN", cust.get("trn") or "N/A"],
        [],
        ["ACCOUNT SUMMARY", "Amount (AED)"],
        ["Opening Balance", opening_bal],
        ["Credit Sales", credit_sales],
        ["Cash Sales", cash_sales],
        ["Payments Received", payments_recv],
        ["Discounts (Netted in Invoices)", discounts],
        ["Total Debit (Invoiced)", total_debit],
        ["Total Credit (Payments)", total_credit],
        ["Closing Outstanding Balance", closing_bal],
        [],
        [
            "Date & Time",
            "Type",
            "Reference #",
            "Description",
            "Payment Method",
            "Recorded / Collected By",
            "Debit (AED)",
            "Credit (AED)",
            "Running Balance (AED)",
        ],
    ]

    if opening_bal != 0:
        rows.append([
            period.get("start_date") or "",
            "OPENING",
            "—",
            "Opening Balance Brought Forward",
            "—",
            "—",
            0.0,
            0.0,
            opening_bal,
        ])

    for tx in statement_data.get("transactions", []):
        rows.append([
            tx.get("date_time") or tx["date"],
            tx.get("category") or tx["type"],
            tx["reference"],
            tx["description"],
            tx.get("payment_method") or tx.get("payment_mode") or "",
            tx.get("recorded_by") or tx.get("received_by_name") or "",
            float(tx["debit"]),
            float(tx["credit"]),
            float(tx.get("running_balance", tx["balance"])),
        ])

    rows.append([])
    rows.append([
        "TOTALS",
        "",
        "",
        f"Transactions: {len(statement_data.get('transactions', []))}",
        "",
        "",
        total_debit,
        total_credit,
        closing_bal,
    ])

    sheet_rows_xml = []
    for r_idx, row in enumerate(rows, start=1):
        cells_xml = []
        for c_idx, val in enumerate(row, start=1):
            ref = f"{_xlsx_col_letter(c_idx)}{r_idx}"
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                cells_xml.append(f'<c r="{ref}" s="1"><v>{val:.2f}</v></c>')
            else:
                text = xml_escape(str(val or ""))
                cells_xml.append(f'<c r="{ref}" t="inlineStr"><is><t>{text}</t></is></c>')
        sheet_rows_xml.append(f'<row r="{r_idx}">{"".join(cells_xml)}</row>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        "<cols>"
        '<col min="1" max="1" width="18" customWidth="1"/>'
        '<col min="2" max="2" width="15" customWidth="1"/>'
        '<col min="3" max="3" width="22" customWidth="1"/>'
        '<col min="4" max="4" width="38" customWidth="1"/>'
        '<col min="5" max="5" width="18" customWidth="1"/>'
        '<col min="6" max="6" width="22" customWidth="1"/>'
        '<col min="7" max="9" width="16" customWidth="1"/>'
        "</cols>"
        f'<sheetData>{"".join(sheet_rows_xml)}</sheetData>'
        "</worksheet>"
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Account Statement" sheetId="1" r:id="rId1"/></sheets>'
        "</workbook>"
    )
    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0.00"/></numFmts>'
        '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="1"><fill><patternFill patternType="none"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
        "</cellXfs>"
        "</styleSheet>"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml)
        zf.writestr("xl/styles.xml", styles_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return buf.getvalue()


def export_statement_pdf(statement_data: dict) -> bytes:
    """Generates a professional PDF statement of account using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        textColor=colors.HexColor("#1e293b"),
    )
    meta_style = ParagraphStyle(
        "MetaText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#475569"),
    )
    bold_style = ParagraphStyle(
        "BoldText",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#0f172a"),
    )

    story = []
    cust = statement_data["customer"]
    company = get_company_tax_profile()
    period = statement_data.get("period", {})
    period_str = (
        f"{period.get('start_date') or 'Beginning'} to {period.get('end_date') or 'Present'}"
        if (period.get("start_date") or period.get("end_date"))
        else "All Time"
    )
    summary = statement_data.get("summary", {})
    opening_bal = float(statement_data.get("opening_balance", 0))
    credit_sales = float(summary.get("credit_sales", statement_data.get("total_credit_sales", 0)))
    cash_sales = float(summary.get("cash_sales", statement_data.get("total_cash_sales", 0)))
    payments_recv = float(summary.get("payments_received", statement_data.get("total_credit", 0)))
    discounts = float(summary.get("discounts", statement_data.get("total_discounts", 0)))
    closing_bal = float(statement_data.get("closing_balance", 0))

    story.append(Paragraph(company["company_name"].upper(), title_style))
    story.append(
        Paragraph(
            f"{company['company_address']} • Tel: {company.get('company_phone', '')} • TRN: {company['company_trn']}",
            meta_style,
        )
    )
    story.append(Spacer(1, 3 * mm))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#059669"), spaceBefore=2, spaceAfter=6))

    story.append(
        Paragraph(
            "CUSTOMER STATEMENT OF ACCOUNT",
            ParagraphStyle("SubHead", parent=title_style, fontSize=13, leading=15, textColor=colors.HexColor("#059669")),
        )
    )
    story.append(Spacer(1, 2 * mm))

    # Customer & Statement Metadata
    cust_table_data = [
        [
            Paragraph(f"<b>Customer:</b> {cust['name']} ({cust['code']})", meta_style),
            Paragraph(f"<b>Statement Date:</b> {timezone.localdate().strftime('%d-%b-%Y')}", meta_style),
        ],
        [
            Paragraph(f"<b>Area / Address:</b> {cust.get('area') or 'Dubai'}, {cust.get('address') or 'UAE'}", meta_style),
            Paragraph(f"<b>Statement Period:</b> {period_str}", meta_style),
        ],
        [
            Paragraph(f"<b>Phone:</b> {cust['phone']} | <b>TRN:</b> {cust.get('trn') or 'N/A'}", meta_style),
            Paragraph(f"<b>Credit Limit:</b> AED {cust['credit_limit']:,.2f}", meta_style),
        ],
        [
            Paragraph(f"<b>Opening Balance:</b> AED {opening_bal:,.2f}", meta_style),
            Paragraph(f"<b>Closing Balance:</b> <b>AED {closing_bal:,.2f}</b>", bold_style),
        ],
    ]
    cust_table = Table(cust_table_data, colWidths=[106 * mm, 80 * mm])
    cust_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("PADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(cust_table)
    story.append(Spacer(1, 4 * mm))

    # Account Summary Grid
    summary_rows = [
        ["Opening Balance", f"AED {opening_bal:,.2f}", "Credit Sales", f"AED {credit_sales:,.2f}"],
        ["Cash Sales", f"AED {cash_sales:,.2f}", "Payments Received", f"AED {payments_recv:,.2f}"],
        ["Discounts (Netted)", f"AED {discounts:,.2f}", "Closing Outstanding", f"AED {closing_bal:,.2f}"],
    ]
    sum_table = Table(summary_rows, colWidths=[45 * mm, 48 * mm, 45 * mm, 48 * mm])
    sum_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f1f5f9")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTNAME", (3, 2), (3, 2), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("ALIGN", (3, 0), (3, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(sum_table)
    story.append(Spacer(1, 4 * mm))

    # Transactions Table
    tx_headers = ["Date & Time", "Reference", "Description", "Method", "Recorded By", "Debit", "Credit", "Balance"]
    tx_rows = [tx_headers]

    if opening_bal != 0:
        tx_rows.append([
            period.get("start_date") or "",
            "—",
            Paragraph("Opening Balance Brought Forward", meta_style),
            "—",
            "—",
            "—",
            "—",
            f"{opening_bal:,.2f}",
        ])

    for tx in statement_data["transactions"]:
        tx_rows.append([
            tx.get("date_time") or tx["date"],
            Paragraph(str(tx["reference"]), meta_style),
            Paragraph(str(tx["description"])[:60], meta_style),
            str(tx.get("payment_method") or tx.get("payment_mode") or "—")[:14],
            Paragraph(str(tx.get("recorded_by") or tx.get("received_by_name") or "—"), meta_style),
            f"{tx['debit']:,.2f}" if tx["debit"] > 0 else "—",
            f"{tx['credit']:,.2f}" if tx["credit"] > 0 else "—",
            f"{tx['balance']:,.2f}",
        ])

    tx_table = Table(
        tx_rows,
        colWidths=[24 * mm, 24 * mm, 42 * mm, 18 * mm, 24 * mm, 18 * mm, 18 * mm, 18 * mm],
        repeatRows=1,
    )
    tx_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#059669")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 7.5),
        ("ALIGN", (5, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("PADDING", (0, 0), (-1, -1), 3.5),
        ("FONTSIZE", (0, 1), (-1, -1), 7.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(tx_table)
    story.append(Spacer(1, 5 * mm))

    # Totals Table
    totals_data = [
        ["Opening Balance:", f"AED {opening_bal:,.2f}"],
        ["Total Debits (Invoiced):", f"AED {statement_data['total_debit']:,.2f}"],
        ["Total Credits (Payments):", f"AED {statement_data['total_credit']:,.2f}"],
        ["Closing Outstanding Balance:", f"AED {closing_bal:,.2f}"],
    ]
    tot_table = Table(totals_data, colWidths=[136 * mm, 50 * mm])
    tot_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (1, 3), (1, 3), colors.HexColor("#059669")),
        ("LINEABOVE", (0, 3), (-1, 3), 1, colors.HexColor("#059669")),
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
