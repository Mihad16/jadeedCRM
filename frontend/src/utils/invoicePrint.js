/**
 * Shared invoice payment-mode display helpers and 80mm thermal / browser receipt printing.
 *
 * Designed for both desktop browsers, PWA, and the Android Capacitor Salesman app
 * (compatible with Android Print Service & 80mm Bluetooth ESC/POS thermal printers).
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

function formatInvoiceDateTime(invoice) {
  const dateStr = invoice.invoice_date || ''
  if (!invoice.created_at) return dateStr
  const dt = new Date(invoice.created_at)
  if (Number.isNaN(dt.getTime())) return dateStr
  const timeStr = dt.toLocaleTimeString('en-AE', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
  })
  return `${dateStr} ${timeStr}`.trim()
}

/**
 * Builds the 80mm thermal Tax Invoice HTML document using exact saved invoice figures.
 */
export function buildThermalInvoiceReceiptHtml(invoice) {
  if (!invoice) return ''

  const modeMeta = getPaymentModeMeta(invoice.payment_mode, invoice.payment_mode_display)
  const items = Array.isArray(invoice.items) ? invoice.items : []

  const totalItems = items.length
  const totalQuantity = items.reduce((sum, item) => sum + Number(item.quantity || 0), 0)
  const totalItemDiscount = items.reduce((sum, item) => sum + Number(item.discount || 0), 0)

  const subtotal = Number(invoice.subtotal || 0)
  const totalDiscount = Number(invoice.discount_amount || 0)
  const invoiceDiscount = Math.max(0, totalDiscount - totalItemDiscount)
  const taxableAmount = Number(invoice.taxable_amount || 0)
  const taxAmount = Number(invoice.tax_amount || 0)
  const totalAmount = Number(invoice.total_amount || 0)
  const roundOff = totalAmount - (taxableAmount + taxAmount)
  const totalPaid = Number(invoice.total_paid || 0)
  const balanceDue = Number(invoice.outstanding_balance ?? Math.max(0, totalAmount - totalPaid))

  const companyName = (invoice.company_name || 'JADEED AL JAZEERA EGG TRADING LLC').toUpperCase()
  const companyAddress = invoice.company_address || ''
  const companyPhone = invoice.company_phone || ''
  const companyTrn = invoice.company_trn || ''
  const hasUaeInAddress = /\bUAE\b|United Arab Emirates/i.test(companyAddress)

  const salesmanName =
    invoice.salesman_name || invoice.stock_salesman_name || invoice.created_by_name || ''
  const salesmanPhone = invoice.salesman_phone || ''
  const invoiceDateTime = formatInvoiceDateTime(invoice)
  const customerAddress = invoice.customer_address || invoice.customer_area || ''

  const itemsHtml = items
    .map((item, idx) => {
      const unitLabel = item.packaging_unit_name ? ` ${item.packaging_unit_name}` : ''
      const qtyText = `${Number(item.quantity || 0)}${unitLabel}`
      const rateText = Number(item.unit_price || 0).toFixed(2)
      const discText = Number(item.discount || 0).toFixed(2)
      const vatText = Number(item.tax_amount || 0).toFixed(2)
      const lineTotalText = Number(item.line_total || 0).toFixed(2)

      return `
      <tr class="item-top">
        <td class="sn">${idx + 1}</td>
        <td class="code" colspan="5">
          <span class="mono">${escapeHtml(item.product_code || '-')}</span>
          <span class="pname"> ${escapeHtml(item.product_name || '')}</span>
        </td>
      </tr>
      <tr class="item-nums">
        <td></td>
        <td>${escapeHtml(qtyText)}</td>
        <td class="num">${rateText}</td>
        <td class="num">${discText}</td>
        <td class="num">${vatText}</td>
        <td class="num bold">${lineTotalText}</td>
      </tr>`
    })
    .join('')

  return `<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <title>Tax Invoice ${escapeHtml(invoice.invoice_number)}</title>
  <style>
    @page { size: 80mm auto; margin: 2mm; }
    * { box-sizing: border-box; }
    body {
      font-family: 'Courier New', Courier, monospace;
      font-size: 10.5px;
      line-height: 1.25;
      color: #000;
      width: 74mm;
      margin: 0 auto;
      padding: 2mm 1mm;
      background: #fff;
    }
    .center { text-align: center; }
    .bold { font-weight: 700; }
    .mono { font-family: 'Courier New', Courier, monospace; font-weight: 700; }
    .divider { border-top: 1px dashed #000; margin: 4px 0; }
    .solid-line { border-top: 1px solid #000; margin: 4px 0; }
    .row { display: flex; justify-content: space-between; gap: 6px; margin: 1.5px 0; }
    .row > span:last-child { text-align: right; }
    .title-box {
      border-top: 1.5px solid #000;
      border-bottom: 1.5px solid #000;
      padding: 3px 0;
      margin: 4px 0 3px;
      font-size: 12px;
      font-weight: 700;
      text-align: center;
      letter-spacing: 0.5px;
    }
    .mode-banner {
      border: 1.5px solid #000;
      padding: 2.5px 4px;
      margin: 3px 0 4px;
      font-size: 11.5px;
      font-weight: 700;
      text-align: center;
      letter-spacing: 0.5px;
    }
    table.items { width: 100%; border-collapse: collapse; table-layout: fixed; }
    table.items th {
      font-size: 9px;
      text-align: left;
      border-bottom: 1px solid #000;
      padding: 2px 1px;
    }
    table.items th.num, table.items td.num { text-align: right; }
    table.items td { padding: 1.5px 1px; vertical-align: top; font-size: 9.5px; }
    table.items tr.item-top td { padding-top: 3px; }
    table.items tr.item-top td.sn { font-weight: 700; }
    table.items tr.item-top td.code { word-break: break-word; overflow-wrap: anywhere; }
    table.items tr.item-nums td {
      border-bottom: 1px dotted #888;
      padding-bottom: 3px;
      font-size: 9px;
      white-space: nowrap;
    }
    .pname { font-weight: 700; }
    .net-row {
      font-size: 12px;
      font-weight: 700;
      border-top: 1px solid #000;
      border-bottom: 1px solid #000;
      padding: 3px 0;
      margin: 3px 0;
    }
    .sig-grid {
      display: flex;
      justify-content: space-between;
      gap: 8px;
      margin-top: 14px;
      font-size: 9.5px;
    }
    .sig-box {
      flex: 1;
      text-align: center;
      border-top: 1px solid #000;
      padding-top: 2px;
    }
    .stamp-box {
      margin-top: 8px;
      border: 1px dashed #555;
      padding: 6px 4px;
      text-align: center;
      font-size: 9px;
      color: #333;
    }
  </style>
</head>
<body>
  <div class="center">
    <div class="bold" style="font-size:12px;">${escapeHtml(companyName)}</div>
    ${companyAddress ? `<div style="font-size:9.5px;">${escapeHtml(companyAddress)}</div>` : ''}
    ${!hasUaeInAddress ? `<div style="font-size:9.5px;">UAE</div>` : ''}
    ${companyPhone ? `<div style="font-size:9.5px;">Tel: ${escapeHtml(companyPhone)}</div>` : ''}
    ${companyTrn ? `<div class="bold" style="font-size:10px;">TRN: ${escapeHtml(companyTrn)}</div>` : ''}
  </div>

  <div class="title-box">TAX INVOICE</div>
  <div class="mode-banner">${escapeHtml(modeMeta.code === 'CREDIT' ? 'CREDIT INVOICE' : modeMeta.code === 'CASH' ? 'CASH INVOICE' : `${modeMeta.label.toUpperCase()} INVOICE`)}</div>

  <div class="row"><span>Invoice #:</span><span class="bold">${escapeHtml(invoice.invoice_number)}</span></div>
  <div class="row"><span>Date &amp; Time:</span><span>${escapeHtml(invoiceDateTime)}</span></div>
  <div class="row"><span>Payment Mode:</span><span class="bold">${escapeHtml(modeMeta.label.toUpperCase())}</span></div>
  ${salesmanName ? `<div class="row"><span>Salesman:</span><span>${escapeHtml(salesmanName)}</span></div>` : ''}
  ${salesmanPhone ? `<div class="row"><span>Salesman Tel:</span><span>${escapeHtml(salesmanPhone)}</span></div>` : ''}

  <div class="divider"></div>

  <div class="row"><span>Customer:</span><span class="bold">${escapeHtml(invoice.customer_name)}</span></div>
  <div class="row"><span>Customer TRN:</span><span>${escapeHtml(invoice.customer_trn || 'N/A')}</span></div>
  ${invoice.customer_phone ? `<div class="row"><span>Customer Tel:</span><span>${escapeHtml(invoice.customer_phone)}</span></div>` : ''}
  ${customerAddress ? `<div class="row"><span>Address:</span><span>${escapeHtml(customerAddress)}</span></div>` : ''}

  <div class="divider"></div>

  <table class="items">
    <thead>
      <tr>
        <th style="width:7%;">#</th>
        <th style="width:24%;">Code / Qty</th>
        <th class="num" style="width:17%;">Rate</th>
        <th class="num" style="width:14%;">Disc</th>
        <th class="num" style="width:17%;">VAT 5%</th>
        <th class="num" style="width:21%;">Total</th>
      </tr>
    </thead>
    <tbody>
      ${itemsHtml}
    </tbody>
  </table>

  <div class="divider"></div>

  <div class="row"><span>Total Items / Qty:</span><span>${totalItems} / ${totalQuantity}</span></div>
  <div class="row"><span>Subtotal (Excl. VAT):</span><span>AED ${subtotal.toFixed(2)}</span></div>
  <div class="row"><span>Discount:</span><span>AED ${totalDiscount.toFixed(2)}</span></div>
  ${invoiceDiscount > 0 ? `<div class="row" style="font-size:9.5px;"><span>(Item: ${totalItemDiscount.toFixed(2)} | Inv: ${invoiceDiscount.toFixed(2)})</span><span></span></div>` : ''}
  <div class="row"><span>Taxable Amount:</span><span>AED ${taxableAmount.toFixed(2)}</span></div>
  <div class="row"><span>VAT (5%):</span><span>AED ${taxAmount.toFixed(2)}</span></div>
  ${Math.abs(roundOff) >= 0.005 ? `<div class="row"><span>Round Off:</span><span>AED ${roundOff.toFixed(2)}</span></div>` : ''}

  <div class="row net-row"><span>NET TOTAL (INCL. VAT):</span><span>AED ${totalAmount.toFixed(2)}</span></div>

  <div class="row"><span>Amount Paid:</span><span>AED ${totalPaid.toFixed(2)}</span></div>
  <div class="row bold"><span>Outstanding Balance:</span><span>AED ${balanceDue.toFixed(2)}</span></div>

  <div class="divider"></div>
  <div class="center bold" style="font-size:10px;margin-top:3px;">Thank you for your business!</div>

  <div class="sig-grid">
    <div class="sig-box">Customer Signature</div>
    <div class="sig-box">Authorized Signature</div>
  </div>

  <div class="stamp-box">Goods Received Stamp</div>
</body>
</html>`
}

/**
 * Formats an invoice into an 80mm thermal receipt HTML document and triggers print.
 */
export function printThermalInvoiceReceipt(invoice) {
  if (!invoice || typeof window === 'undefined') return false

  const html = buildThermalInvoiceReceiptHtml(invoice)
  const printWin = window.open('', '_blank', 'width=380,height=680')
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
