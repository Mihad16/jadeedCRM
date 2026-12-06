import test from 'node:test'
import assert from 'node:assert/strict'
import { buildThermalInvoiceReceiptHtml } from '../src/utils/invoicePrint.js'

test('buildThermalInvoiceReceiptHtml renders CREDIT INVOICE 80mm thermal tax invoice with exact totals', () => {
  const creditInvoice = {
    invoice_number: 'INV-20261119-0002',
    invoice_date: '2026-11-19',
    created_at: '2026-11-19T10:15:00+04:00',
    payment_mode: 'CREDIT',
    payment_mode_display: 'Credit',
    company_name: 'Jadeed Al Jazeera Egg Trading LLC',
    company_address: 'Al Aweer Fruit & Vegetable Market Zone C, Dubai, UAE',
    company_phone: '+971 4 333 4567',
    company_trn: '100234567800003',
    salesman_name: 'ahmad noufal',
    salesman_phone: '505000123',
    customer_name: 'Al Madina',
    customer_trn: '100999888777666',
    customer_phone: '123456789',
    customer_address: 'deira, dubai',
    subtotal: '420.00',
    discount_amount: '0.00',
    taxable_amount: '420.00',
    tax_amount: '21.00',
    total_amount: '441.00',
    total_paid: '0.00',
    outstanding_balance: '441.00',
    items: [
      {
        product_code: 'EGG-W-L',
        product_name: 'Fresh White Eggs Large',
        packaging_unit_name: 'Carton',
        quantity: 2,
        unit_price: '210.00',
        discount: '0.00',
        tax_amount: '21.00',
        line_total: '441.00',
      },
    ],
  }

  const html = buildThermalInvoiceReceiptHtml(creditInvoice)

  assert.match(html, /size:\s*80mm auto/)
  assert.match(html, /JADEED AL JAZEERA EGG TRADING LLC/)
  assert.match(html, /\+971 4 333 4567/)
  assert.match(html, /100234567800003/)
  assert.match(html, /TAX INVOICE/)
  assert.match(html, /CREDIT INVOICE/)
  assert.match(html, /INV-20261119-0002/)
  assert.match(html, /ahmad noufal/)
  assert.match(html, /505000123/)
  assert.match(html, /Al Madina/)
  assert.match(html, /100999888777666/)
  assert.match(html, /EGG-W-L/)
  assert.match(html, /Fresh White Eggs Large/)
  assert.match(html, /Total Items \/ Qty:.*1 \/ 2/)
  assert.match(html, /Subtotal \(Excl\. VAT\):.*AED 420\.00/)
  assert.match(html, /Discount:.*AED 0\.00/)
  assert.match(html, /Taxable Amount:.*AED 420\.00/)
  assert.match(html, /VAT \(5%\):.*AED 21\.00/)
  assert.match(html, /NET TOTAL \(INCL\. VAT\):.*AED 441\.00/)
  assert.match(html, /Amount Paid:.*AED 0\.00/)
  assert.match(html, /Outstanding Balance:.*AED 441\.00/)
  assert.match(html, /Customer Signature/)
  assert.match(html, /Authorized Signature/)
})

test('buildThermalInvoiceReceiptHtml renders CASH INVOICE banner for cash sales', () => {
  const cashInvoice = {
    invoice_number: 'INV-CASH-001',
    invoice_date: '2026-12-07',
    payment_mode: 'CASH',
    payment_mode_display: 'Cash',
    customer_name: 'ABC Shop',
    subtotal: '100.00',
    discount_amount: '0.00',
    taxable_amount: '100.00',
    tax_amount: '5.00',
    total_amount: '105.00',
    total_paid: '105.00',
    outstanding_balance: '0.00',
    items: [],
  }

  const html = buildThermalInvoiceReceiptHtml(cashInvoice)
  assert.match(html, /CASH INVOICE/)
  assert.match(html, /Amount Paid:.*AED 105\.00/)
  assert.match(html, /Outstanding Balance:.*AED 0\.00/)
})
