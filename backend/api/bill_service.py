"""
Bills Management & Accounts Payable Service for Jadeed Al Jazeera CRM.

Handles:
  - Vendor bill creation with automatic VAT computation (pre-VAT amount + VAT = Total).
  - Supplier purchase bills linked to Purchase Orders (PO) and Goods Receipt Notes (GRN).
  - Atomic partial and full bill payments with strict overpayment prevention.
  - Automatic status transitions: UNPAID -> PARTIALLY_PAID -> PAID.
  - Prevention of duplicate payments and double-counting in financial reports.
"""

from decimal import Decimal, ROUND_HALF_UP
import uuid
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import (
    Bill,
    BillCategory,
    BillPayment,
    BillStatus,
    GoodsReceiptNote,
    GoodsReceiptStatus,
    PaymentMethod,
    PaymentStatus,
    PurchaseOrder,
    Supplier,
    User,
    UserRole,
)
from .payment_service import generate_financial_code

CENT_DECIMAL = Decimal("0.01")
ZERO_DECIMAL = Decimal("0.00")


def create_bill(
    vendor_name: str,
    category: str,
    amount_before_vat: Decimal | str | float,
    created_by: User,
    supplier_id: str | uuid.UUID | None = None,
    vendor_trn: str = "",
    bill_date=None,
    due_date=None,
    description: str = "",
    vat_rate: Decimal | str | float = Decimal("5.00"),
    purchase_order_id: str | uuid.UUID | None = None,
    goods_receipt_id: str | uuid.UUID | None = None,
    attachment=None,
    notes: str = "",
) -> Bill:
    """
    Creates a new vendor/supplier bill with auto-calculated VAT and total.
    """
    if category not in BillCategory.values:
        raise ValidationError({"category": f"Invalid bill category '{category}'."})

    amount_net = Decimal(str(amount_before_vat)).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)
    if amount_net < ZERO_DECIMAL:
        raise ValidationError({"amount_before_vat": "Bill amount cannot be negative."})

    rate = Decimal(str(vat_rate or "0.00")).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)
    if rate < ZERO_DECIMAL:
        raise ValidationError({"vat_rate": "VAT rate cannot be negative."})

    vat_amt = (amount_net * rate / Decimal("100.00")).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)
    total_amt = amount_net + vat_amt

    supplier = None
    if supplier_id:
        supplier = Supplier.objects.filter(id=supplier_id).first()
        if not supplier:
            raise ValidationError({"supplier": "Selected supplier does not exist."})
        if not supplier.is_active:
            raise ValidationError(
                {"supplier": f"Supplier '{supplier.name}' is inactive and cannot be used for new bills."}
            )
        if not vendor_name:
            vendor_name = supplier.name
        if not vendor_trn and supplier.trn:
            vendor_trn = supplier.trn

    if not vendor_name.strip():
        raise ValidationError({"vendor_name": "Vendor name or supplier is required."})

    po = None
    if purchase_order_id:
        po = PurchaseOrder.objects.filter(id=purchase_order_id).first()
        if not po:
            raise ValidationError({"purchase_order": "Linked purchase order does not exist."})

    grn = None
    if goods_receipt_id:
        grn = GoodsReceiptNote.objects.filter(id=goods_receipt_id).first()
        if not grn:
            raise ValidationError({"goods_receipt": "Linked goods receipt note does not exist."})

    with transaction.atomic():
        bill_number = generate_financial_code("BIL", Bill, "bill_number")
        bill = Bill.objects.create(
            bill_number=bill_number,
            supplier=supplier,
            vendor_name=vendor_name.strip(),
            vendor_trn=vendor_trn.strip(),
            category=category,
            bill_date=bill_date or timezone.localdate(),
            due_date=due_date,
            description=description.strip(),
            purchase_order=po,
            goods_receipt=grn,
            amount_before_vat=amount_net,
            vat_rate=rate,
            vat_amount=vat_amt,
            total_amount=total_amt,
            status=BillStatus.UNPAID,
            attachment=attachment,
            notes=notes.strip(),
            created_by=created_by,
        )
        return bill


def record_bill_payment(
    bill: Bill | str | uuid.UUID,
    amount: Decimal | str | float,
    payment_method: str,
    paid_by: User,
    payment_date=None,
    reference_number: str = "",
    notes: str = "",
) -> BillPayment:
    """
    Records a payment (partial or full) against a bill with concurrency locking and status update.
    """
    bill_id = bill.id if isinstance(bill, Bill) else bill

    with transaction.atomic():
        locked_bill = Bill.objects.select_for_update().filter(id=bill_id).first()
        if not locked_bill:
            raise ValidationError({"bill": "Bill not found."})

        if locked_bill.status == BillStatus.CANCELLED:
            raise ValidationError({"bill": "Cannot pay a cancelled bill."})

        pay_amount = Decimal(str(amount)).quantize(CENT_DECIMAL, rounding=ROUND_HALF_UP)
        if pay_amount <= ZERO_DECIMAL:
            raise ValidationError({"amount": "Payment amount must be greater than zero."})

        current_outstanding = locked_bill.outstanding_amount
        if pay_amount > current_outstanding:
            raise ValidationError(
                {"amount": f"Payment amount ({pay_amount} AED) exceeds remaining outstanding balance ({current_outstanding} AED)."}
            )

        if payment_method not in PaymentMethod.values:
            raise ValidationError({"payment_method": f"Invalid payment method '{payment_method}'."})

        payment_number = generate_financial_code("BPAY", BillPayment, "payment_number")
        payment = BillPayment.objects.create(
            payment_number=payment_number,
            bill=locked_bill,
            payment_date=payment_date or timezone.localdate(),
            amount=pay_amount,
            payment_method=payment_method,
            reference_number=reference_number.strip(),
            notes=notes.strip(),
            status=PaymentStatus.CONFIRMED,
            paid_by=paid_by,
        )

        # Refresh and update status
        new_outstanding = locked_bill.outstanding_amount
        if new_outstanding == ZERO_DECIMAL:
            locked_bill.status = BillStatus.PAID
        else:
            locked_bill.status = BillStatus.PARTIALLY_PAID
        locked_bill.save(update_fields=["status", "updated_at"])

        return payment
