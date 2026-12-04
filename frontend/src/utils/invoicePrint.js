/**
 * Shared invoice payment-mode display helpers and 80mm thermal / browser receipt printing.
 *
 * Designed for both desktop browsers and the Android Capacitor Salesman app
 * (compatible with Android Print Service & 80mm Rongta RPP300 thermal receipt formatting).
 */

export function getPaymentModeMeta(paymentMode, paymentModeDisplay) {
  const mode = (paymentMode || 'CREDIT').toUpperCase()
  switch (mode) {
    case 'CASH':
      return {
        code: 'CASH',
        label: paymentModeDisplay || 'Cash',
        badgeClass: 'bg-emerald-100 text-emerald-800 border border-emerald-200',
      }
    case 'CARD':
      return {
        code: 'CARD',
        label: paymentModeDisplay || 'Card / POS',
        badgeClass: 'bg-sky-100 text-sky-800 border border-sky-200',
      }
    case 'BANK_TRANSFER':
      return {
        code: 'BANK_TRANSFER',
        label: paymentModeDisplay || 'Bank Transfer',
        badgeClass: 'bg-indigo-100 text-indigo-800 border border-indigo-200',
      }
    case 'CREDIT':
    default:
      return {
        code: 'CREDIT',
        label: paymentModeDisplay || 'Credit',
        badgeClass: 'bg-amber-100 text-amber-800 border border-amber-200',
      }
  }
}

function escapeHtml(val) {
  return String(val ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

/**
 * Formats an invoice into an 80mm thermal receipt HTML document and triggers print.
 * Includes explicit Payment Method and Payment Status for Cash & Credit invoices.
 */
export function printThermalInvoiceReceipt(invoice) {
  if (!invoice || typeof window === 'undefined') return false

  const modeMeta = getPaymentModeMeta(invoice.payment_mode, invoice.payment_mode_display)
  const statusLabel = (invoice.status_display || invoice.status || 'ISSUED').toUpperCase()
  const totalAmount = Number(invoice.total_amount || 0).toFixed(2)
  const totalPaid = Number(invoice.total_paid || 0).toFixed(2)
  const balanceDue = Number(invoice.outstanding_balance ?? invoice.total_amount ?? 0).toFixed(2)
  const subtotal = Number(invoice.subtotal || 0).toFixed(2)
  const discount = Number(invoice.discount_amount || 0).toFixed(2)
  const taxable = Number(invoice.taxable_amount || 0).toFixed(2)
  const vat = Number(invoice.tax_amount || 0).toFixed(2)

  const itemsHtml = (invoice.items || [])
    .map(
      (item) => `
      <tr>
        <td style="padding:3px 0;vertical-align:top;">
          <div style="font-weight:700;">${escapeHtml(item.product_name)}</div>
          <div style="font-size:10px;color:#444;">${escapeHtml(item.quantity)} ${escapeHtml(item.packaging_unit_name || 'pcs')} x ${Number(item.unit_price || 0).toFixed(2)}</div>
        </td>
        <td style="padding:3px 0;text-align:right;vertical-align:top;font-weight:700;">
          ${Number(item.line_total || 0).toFixed(2)}
        </td>
      </tr>
    `
    )
    .join('')

  const html = `<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <title>Tax Invoice ${escapeHtml(invoice.invoice_number)}</title>
  <style>
    @page { size: 80mm auto; margin: 4mm; }
    body {
      font-family: 'Courier New', monospace;
      font-size: 11px;
      color: #000;
      width: 72mm;
      margin: 0 auto;
      padding: 4px;
    }
    .center { text-align: center; }
    .bold { font-weight: 700; }
    .divider { border-top: 1px dashed #000; margin: 6px 0; }
    .row { display: flex; justify-content: space-between; margin: 2px 0; }
    .badge {
      border: 1px solid #000;
      padding: 3px 6px;
      font-weight: 700;
      text-align: center;
      margin: 6px 0;
      font-size: 12px;
    }
    table { width: 100%; border-collapse: collapse; }
  </style>
</head>
<body>
  <div class="center">
    <div class="bold" style="font-size:13px;">${escapeHtml(invoice.company_name || 'Jadeed Al Jazeera Egg Trading LLC')}</div>
    <div style="font-size:10px;">${escapeHtml(invoice.company_address || '')}</div>
    <div style="font-size:10px;">TRN: ${escapeHtml(invoice.company_trn || '')}</div>
    <div class="bold" style="margin-top:4px;font-size:12px;">TAX INVOICE (UAE VAT 5%)</div>
  </div>

  <div class="divider"></div>
  <div class="row"><span>Invoice #:</span><span class="bold">${escapeHtml(invoice.invoice_number)}</span></div>
  <div class="row"><span>Date:</span><span>${escapeHtml(invoice.invoice_date)}</span></div>
  <div class="row"><span>Customer:</span><span class="bold">${escapeHtml(invoice.customer_name)}</span></div>
  ${invoice.customer_trn ? `<div class="row"><span>Cust TRN:</span><span>${escapeHtml(invoice.customer_trn)}</span></div>` : ''}
  ${invoice.order_number ? `<div class="row"><span>Order #:</span><span>${escapeHtml(invoice.order_number)}</span></div>` : ''}

  <div class="badge">
    PAYMENT: ${escapeHtml(modeMeta.label.toUpperCase())} | STATUS: ${escapeHtml(statusLabel)}
  </div>

  <div class="divider"></div>
  <table>
    <thead>
      <tr style="border-bottom:1px solid #000;">
        <th style="text-align:left;padding-bottom:2px;">Item</th>
        <th style="text-align:right;padding-bottom:2px;">Total (AED)</th>
      </tr>
    </thead>
    <tbody>
      ${itemsHtml}
    </tbody>
  </table>
  <div class="divider"></div>

  <div class="row"><span>Subtotal:</span><span>AED ${subtotal}</span></div>
  ${Number(discount) > 0 ? `<div class="row"><span>Discount:</span><span>-AED ${discount}</span></div>` : ''}
  <div class="row"><span>Taxable:</span><span>AED ${taxable}</span></div>
  <div class="row"><span>VAT (5%):</span><span>AED ${vat}</span></div>
  <div class="row bold" style="font-size:13px;margin-top:4px;"><span>TOTAL:</span><span>AED ${totalAmount}</span></div>
  <div class="row"><span>Amount Paid:</span><span>AED ${totalPaid}</span></div>
  <div class="row bold"><span>Balance Due:</span><span>AED ${balanceDue}</span></div>

  <div class="divider"></div>
  <div class="center" style="font-size:10px;">
    <div>Payment Method: ${escapeHtml(modeMeta.label)}</div>
    <div>Payment Status: ${escapeHtml(statusLabel)}</div>
    <div style="margin-top:4px;">Thank you for your business!</div>
  </div>
</body>
</html>`

  const printWin = window.open('', '_blank', 'width=360,height=640')
  if (printWin) {
    printWin.document.open()
    printWin.document.write(html)
    printWin.document.close()
    printWin.focus()
    setTimeout(() => {
      printWin.print()
    }, 250)
    return true
  }
  return false
}
