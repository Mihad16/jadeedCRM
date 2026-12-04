import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

test('DirectSalesPage requires explicit Cash or Credit selection before submission and supports printing both', () => {
  const pagePath = path.resolve(__dirname, '../src/pages/DirectSalesPage.jsx')
  const content = fs.readFileSync(pagePath, 'utf8')

  // Initial paymentMode must be empty (not pre-selected)
  assert.match(content, /const \[paymentMode, setPaymentMode\] = useState\(''\)/)
  // Validation prevents submit without paymentMode
  assert.match(content, /if \(!paymentMode\)/)
  // Payload includes payment_mode and idempotency_key
  assert.match(content, /payment_mode:\s*paymentMode/)
  assert.match(content, /idempotency_key:\s*idempotencyKey/)
  // Both Cash and Credit selections exist
  assert.match(content, /setPaymentMode\('CASH'\)/)
  assert.match(content, /setPaymentMode\('CREDIT'\)/)
  // Completion view displays payment method, payment status, thermal print, PDF preview/print, and PDF download
  assert.match(content, /printThermalInvoiceReceipt/)
  assert.match(content, /handlePreviewPdf/)
  assert.match(content, /handleDownloadPdf/)
  assert.match(content, /Payment Method:/)
  assert.match(content, /Payment Status:/)
})

test('InvoiceManagementPage preserves manual payment modes and adds payment_mode filtering and display', () => {
  const pagePath = path.resolve(__dirname, '../src/pages/InvoiceManagementPage.jsx')
  const content = fs.readFileSync(pagePath, 'utf8')

  assert.match(content, /paymentModeFilter/)
  assert.match(content, /params\.payment_mode = paymentModeFilter/)
  assert.match(content, /<option value="CREDIT">Credit \/ Unpaid<\/option>/)
  assert.match(content, /<option value="CASH">Cash<\/option>/)
  assert.match(content, /printThermalInvoiceReceipt/)
})

test('ReportsPage supports filtering Daily Sales CSV by Cash and Credit payment modes', () => {
  const pagePath = path.resolve(__dirname, '../src/pages/ReportsPage.jsx')
  const content = fs.readFileSync(pagePath, 'utf8')

  assert.match(content, /salesPaymentMode/)
  assert.match(content, /params\.payment_mode = salesPaymentMode/)
  assert.match(content, /<option value="CASH">Cash Invoices Only<\/option>/)
  assert.match(content, /<option value="CREDIT">Credit Invoices Only<\/option>/)
})
