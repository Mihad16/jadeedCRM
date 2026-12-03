import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

test('authApi exports both listUsers and getUsers methods', () => {
  const authPath = path.resolve(__dirname, '../src/api/auth.js')
  const content = fs.readFileSync(authPath, 'utf8')

  // Verify listUsers definition
  assert.match(
    content,
    /listUsers\s*\(/,
    'authApi must define listUsers method'
  )

  // Verify getUsers definition / alias
  assert.match(
    content,
    /getUsers\s*\(/,
    'authApi must define getUsers alias method'
  )
})

test('SalesmanInventoryPage imports authApi and uses listUsers', () => {
  const pagePath = path.resolve(__dirname, '../src/pages/SalesmanInventoryPage.jsx')
  const content = fs.readFileSync(pagePath, 'utf8')

  // Verify authApi import
  assert.match(
    content,
    /import\s+.*authApi.*from\s+['"]\.\.\/api\/auth['"]/,
    'SalesmanInventoryPage must import authApi'
  )

  // Verify no dangling undefined authApi.getUsers call
  assert.doesNotMatch(
    content,
    /authApi\.getUsers\(\)/,
    'SalesmanInventoryPage should use authApi.listUsers() instead of undefined getUsers()'
  )

  // Verify authApi.listUsers is called
  assert.match(
    content,
    /authApi\.listUsers\(\)/,
    'SalesmanInventoryPage must call authApi.listUsers()'
  )
})

test('ReturnsAndDamagePage uses listUsers', () => {
  const pagePath = path.resolve(__dirname, '../src/pages/ReturnsAndDamagePage.jsx')
  const content = fs.readFileSync(pagePath, 'utf8')

  assert.doesNotMatch(
    content,
    /authApi\.getUsers\(\)/,
    'ReturnsAndDamagePage should use authApi.listUsers() instead of undefined getUsers()'
  )

  assert.match(
    content,
    /authApi\.listUsers\(\)/,
    'ReturnsAndDamagePage must call authApi.listUsers()'
  )
})
