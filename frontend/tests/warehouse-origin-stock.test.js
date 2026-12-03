import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

test('Sidebar does not have a separate Country of Origin navigation entry', () => {
  const sidebarPath = path.resolve(__dirname, '../src/components/layout/Sidebar.jsx')
  const content = fs.readFileSync(sidebarPath, 'utf8')

  assert.doesNotMatch(
    content,
    /to:\s*['"]\/origin-stock['"]/,
    'Sidebar must not expose a separate /origin-stock route'
  )
  assert.doesNotMatch(
    content,
    /label:\s*['"]Country of Origin['"]/,
    'Sidebar must not expose a separate Country of Origin item'
  )
  assert.match(
    content,
    /to:\s*['"]\/warehouse['"]/,
    'Sidebar must keep the Warehouse Stock entry'
  )
})

test('App.jsx has no separate /origin-stock route and keeps /warehouse', () => {
  const appPath = path.resolve(__dirname, '../src/App.jsx')
  const content = fs.readFileSync(appPath, 'utf8')

  assert.doesNotMatch(
    content,
    /origin-stock/,
    'App.jsx must not declare a separate origin-stock route'
  )
  assert.doesNotMatch(
    content,
    /OriginManagementPage/,
    'App.jsx must not import OriginManagementPage'
  )
  assert.match(
    content,
    /path="warehouse"\s+element=\{<WarehouseStockPage\s*\/>\}/,
    'App.jsx must route /warehouse to WarehouseStockPage'
  )
})

test('WarehouseStockPage integrates OriginStockPanel with all 10 required tabs', () => {
  const pagePath = path.resolve(__dirname, '../src/pages/WarehouseStockPage.jsx')
  const content = fs.readFileSync(pagePath, 'utf8')

  assert.match(
    content,
    /import\s+OriginStockPanel\s+from\s+['"]\.\.\/components\/inventory\/OriginStockPanel['"]/,
    'WarehouseStockPage must import OriginStockPanel'
  )

  const requiredLabels = [
    'Stock Overview',
    'Receive New Stock',
    'Stock Balances',
    'Stock History',
    'Country of Origin',
    'Origin Suppliers',
    'Egg Brand / Product',
    'Egg Sizes / Grades',
    'Packaging Units',
    'Stock Adjustments',
  ]
  for (const label of requiredLabels) {
    assert.ok(
      content.includes(label),
      `WarehouseStockPage must include tab/section label: ${label}`
    )
  }

  // Ensure existing warehouse operations remain intact
  assert.match(content, /inventoryApi\.receiveStock/, 'Normal warehouse receiving must remain intact')
  assert.match(content, /inventoryApi\.adjustStock/, 'Normal warehouse stock adjustment must remain intact')
})

test('OriginStockPanel includes all 12 Receive New Stock fields and keeps ledger separate', () => {
  const panelPath = path.resolve(__dirname, '../src/components/inventory/OriginStockPanel.jsx')
  const content = fs.readFileSync(panelPath, 'utf8')

  const requiredFields = [
    'Target Warehouse',
    'Country of Origin',
    'Origin Supplier',
    'Egg Brand / Product',
    'Egg Size / Grade',
    'Batch Number',
    'Packaging Unit',
    'Quantity',
    'Received Date',
    'Expiry Date',
    'Supplier PO / Invoice Reference',
    'Notes',
  ]
  for (const field of requiredFields) {
    assert.ok(
      content.includes(field),
      `OriginStockPanel Receive New Stock form must include field: ${field}`
    )
  }

  assert.match(content, /originStockApi\.receiveStock/, 'OriginStockPanel must use originStockApi.receiveStock')
  assert.match(content, /originStockApi\.editShipment/, 'OriginStockPanel must support audited shipment edits')
  assert.match(content, /originStockApi\.reverseShipment/, 'OriginStockPanel must support shipment reversal')
})

test('WarehouseStockPage and SalesmanInventoryPage enforce idempotent van transfers with live balances', () => {
  const whPath = path.resolve(__dirname, '../src/pages/WarehouseStockPage.jsx')
  const smPath = path.resolve(__dirname, '../src/pages/SalesmanInventoryPage.jsx')
  const whContent = fs.readFileSync(whPath, 'utf8')
  const smContent = fs.readFileSync(smPath, 'utf8')

  for (const [label, content] of [
    ['WarehouseStockPage', whContent],
    ['SalesmanInventoryPage', smContent],
  ]) {
    assert.match(content, /inventoryApi\.issueStock/, `${label} must call inventoryApi.issueStock`)
    assert.match(content, /idempotency_key/, `${label} must include idempotency_key on transfers`)
    assert.match(content, /transfer_date/, `${label} must include transfer_date on transfers`)
    assert.match(content, /warehouse_balance/, `${label} must display updated warehouse_balance after transfer`)
    assert.match(content, /van_balance/, `${label} must display updated van_balance after transfer`)
  }
})
