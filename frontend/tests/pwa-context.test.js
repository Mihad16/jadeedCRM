import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

test('SalesmanApp wraps mobile tree with PWAProvider', () => {
  const salesmanAppPath = path.resolve(__dirname, '../src/mobile/SalesmanApp.jsx')
  const content = fs.readFileSync(salesmanAppPath, 'utf8')

  // Verify PWAProvider is imported
  assert.match(
    content,
    /import\s+.*PWAProvider.*from\s+['"]\.\.\/context\/PWAContext['"]/,
    'SalesmanApp must import PWAProvider'
  )

  // Verify PWAProvider wraps the application tree
  assert.match(
    content,
    /<PWAProvider>[\s\S]*<AuthProvider>[\s\S]*<\/AuthProvider>[\s\S]*<\/PWAProvider>/,
    'SalesmanApp must wrap AuthProvider and Routes within PWAProvider'
  )
})

test('PWAContext defines usePWA and safe fallback defaults', () => {
  const pwaContextPath = path.resolve(__dirname, '../src/context/PWAContext.jsx')
  const content = fs.readFileSync(pwaContextPath, 'utf8')

  // Verify PWAProvider export
  assert.match(content, /export\s+function\s+PWAProvider/, 'PWAContext must export PWAProvider')

  // Verify usePWA export
  assert.match(content, /export\s+function\s+usePWA/, 'PWAContext must export usePWA')

  // Verify DEFAULT_PWA_CONTEXT provides isOnline and essential handlers
  assert.match(content, /DEFAULT_PWA_CONTEXT/, 'PWAContext must define DEFAULT_PWA_CONTEXT fallback')
  assert.match(content, /isOnline:/, 'DEFAULT_PWA_CONTEXT must provide isOnline')
  assert.match(content, /installApp:/, 'DEFAULT_PWA_CONTEXT must provide installApp')
})

test('DirectSalesPage and PaymentsPage consume usePWA', () => {
  const directSalesPath = path.resolve(__dirname, '../src/pages/DirectSalesPage.jsx')
  const directSalesContent = fs.readFileSync(directSalesPath, 'utf8')
  assert.match(directSalesContent, /usePWA\(\)/, 'DirectSalesPage must consume usePWA()')

  const paymentsPath = path.resolve(__dirname, '../src/pages/PaymentsPage.jsx')
  const paymentsContent = fs.readFileSync(paymentsPath, 'utf8')
  assert.match(paymentsContent, /usePWA\(\)/, 'PaymentsPage must consume usePWA()')
})
