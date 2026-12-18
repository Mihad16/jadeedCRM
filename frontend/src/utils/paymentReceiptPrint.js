/**
 * 80mm Thermal / Browser Payment Receipt Printer.
 * Distinct from the VAT Tax Invoice receipt (never creates a second VAT invoice).
 */

function esc(val) {
  return String(val ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

export function buildPaymentReceiptHtml({
  companyName = 'Jadeed Al Jazeera Egg Trading LLC',
  companyTrn = '',
  receiptNumber = '',
  invoiceNumber = '',
  customerName = '',
  customerTrn = '',
  paymentDateTime = '',
  paymentMethod = 'Cash',
  referenceNumber = '',
  invoiceAmount = 0,
  previouslyPaid = 0,
  amountReceivedNow = 0,
  remainingBalance = 0,
  receivedBy = '',
}) {
  return `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>Payment Receipt ${esc(receiptNumber)}</title>
  <style>
    @page { size: 80mm auto; margin: 4mm; }
    body { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; color: #111; margin: 0; padding: 8px; width: 72mm; }
    .center { text-align: center; }
    .bold { font-weight: 700; }
    .title { font-size: 15px; font-weight: 800; letter-spacing: 0.5px; margin: 4px 0; border-top: 1px dashed #333; border-bottom: 1px dashed #333; padding: 4px 0; }
    .row { display: flex; justify-content: space-between; margin: 3px 0; gap: 6px; }
    .divider { border-top: 1px dashed #666; margin: 6px 0; }
    .sig { margin-top: 18px; display: flex; justify-content: space-between; font-size: 10px; }
    .sig div { width: 46%; border-top: 1px solid #333; padding-top: 3px; text-align: center; }
  </style>
</head>
<body>
  <div class="center bold">${esc(companyName)}</div>
  ${companyTrn ? `<div class="center" style="font-size:10px;">TRN: ${esc(companyTrn)}</div>` : ''}
  <div class="center title">PAYMENT RECEIPT</div>

  <div class="row"><span>Receipt #:</span><span class="bold">${esc(receiptNumber)}</span></div>
  <div class="row"><span>Date/Time:</span><span>${esc(paymentDateTime)}</span></div>
  <div class="row"><span>Invoice #:</span><span class="bold">${esc(invoiceNumber)}</span></div>
  <div class="row"><span>Customer:</span><span class="bold">${esc(customerName)}</span></div>
  ${customerTrn ? `<div class="row"><span>Cust. TRN:</span><span>${esc(customerTrn)}</span></div>` : ''}
  <div class="row"><span>Method:</span><span>${esc(paymentMethod)}</span></div>
  ${referenceNumber ? `<div class="row"><span>Reference:</span><span>${esc(referenceNumber)}</span></div>` : ''}
  <div class="row"><span>Received By:</span><span>${esc(receivedBy)}</span></div>

  <div class="divider"></div>
  <div class="row"><span>Invoice Amount:</span><span>AED ${Number(invoiceAmount).toFixed(2)}</span></div>
  <div class="row"><span>Previous Payments:</span><span>AED ${Number(previouslyPaid).toFixed(2)}</span></div>
  <div class="row bold" style="font-size:13px;"><span>Amount Received Now:</span><span>AED ${Number(amountReceivedNow).toFixed(2)}</span></div>
  <div class="divider"></div>
  <div class="row bold"><span>Remaining Balance:</span><span>AED ${Number(remainingBalance).toFixed(2)}</span></div>

  <div class="sig">
    <div>Customer Signature</div>
    <div>Authorized Signature</div>
  </div>
  <div class="center" style="margin-top:10px; font-size:10px;">Thank you for your payment</div>
</body>
</html>`
}

export function printPaymentReceipt(receiptData) {
  const html = buildPaymentReceiptHtml(receiptData)
  const win = window.open('', '_blank', 'width=420,height=640')
  if (!win) {
    alert('Please allow pop-ups to print the payment receipt.')
    return
  }
  win.document.open()
  win.document.write(html)
  win.document.close()
  win.focus()
  setTimeout(() => {
    win.print()
  }, 250)
}
