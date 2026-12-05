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

test('WarehouseStockPage integrates OriginStockPanel & ProductionPanel and retires direct finished receive UI', () => {
  const pagePath = path.resolve(__dirname, '../src/pages/WarehouseStockPage.jsx')
  const content = fs.readFileSync(pagePath, 'utf8')

  assert.match(
    content,
    /import\s+OriginStockPanel\s+from\s+['"]\.\.\/components\/inventory\/OriginStockPanel['"]/,
    'WarehouseStockPage must import OriginStockPanel'
  )
  assert.match(
    content,
    /import\s+ProductionPanel\s+from\s+['"]\.\.\/components\/inventory\/ProductionPanel['"]/,
    'WarehouseStockPage must import ProductionPanel'
  )

  const requiredLabels = [
    'Finished Stock',
    'Receive Raw Stock',
    'Raw Egg Stock',
    'Production',
    'Raw Receipt History',
    'Country of Origin',
    'Suppliers',
    'Packaging Units',
    'Adjustments',
  ]
  for (const label of requiredLabels) {
    assert.ok(
      content.includes(label),
      `WarehouseStockPage must include tab/section label: ${label}`
    )
  }

  // Confirmed decision #3: retire old direct finished-product receiving option from normal UI
  assert.doesNotMatch(
    content,
    /Receive Sales Depot Stock/,
    'Old direct finished-product receiving button must be retired from normal UI'
  )
  assert.match(content, /inventoryApi\.adjustStock/, 'Warehouse stock adjustment must remain intact')
})

test('OriginStockPanel supports raw egg receipt without product/price, raw stock consumption columns & optional supplier link', () => {
  const panelPath = path.resolve(__dirname, '../src/components/inventory/OriginStockPanel.jsx')
  const content = fs.readFileSync(panelPath, 'utf8')

  const requiredLabels = [
    'Target Warehouse',
    'Country of Origin',
    'Origin Supplier',
    'Batch Reference',
    'Packaging Unit',
    'Carton / Unit Quantity',
    'Eggs Per Carton / Unit',
    'Received Date',
    'Original Purchased',
    'Consumed in Production',
    'Eggs Remaining',
    'linked_supplier',
  ]
  for (const label of requiredLabels) {
    assert.ok(
      content.includes(label),
      `OriginStockPanel must include connected raw-stock field/column: ${label}`
    )
  }

  assert.match(content, /originStockApi\.receiveStock/, 'OriginStockPanel must use originStockApi.receiveStock')
  assert.match(content, /originStockApi\.editShipment/, 'OriginStockPanel must support audited shipment edits')
  assert.match(content, /originStockApi\.reverseShipment/, 'OriginStockPanel must support shipment reversal')
})

test('Connected Production, DirectSales batch tracking & Inventory Reports components exist and wire APIs', () => {
  const prodContent = fs.readFileSync(
    path.resolve(__dirname, '../src/components/inventory/ProductionPanel.jsx'),
    'utf8'
  )
  assert.match(prodContent, /inventoryApi\.createProduction/, 'ProductionPanel must call createProduction')
  assert.match(prodContent, /inventoryApi\.reverseProduction/, 'ProductionPanel must call reverseProduction')
  assert.match(prodContent, /Add Source Batch/, 'ProductionPanel must support multi-batch allocations')

  const directContent = fs.readFileSync(
    path.resolve(__dirname, '../src/pages/DirectSalesPage.jsx'),
    'utf8'
  )
  assert.match(directContent, /batch_id/, 'DirectSalesPage must send batch_id on sale line items')

  const repContent = fs.readFileSync(
    path.resolve(__dirname, '../src/components/inventory/ConnectedInventoryReportsPanel.jsx'),
    'utf8'
  )
  assert.match(repContent, /inventoryApi\.getInventoryReports/, 'Reports panel must call getInventoryReports')
  assert.match(repContent, /inventoryApi\.downloadInventoryReportCsv/, 'Reports panel must support CSV exports')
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
