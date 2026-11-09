/**
 * Root application router for Jadeed Al Jazeera CRM — Day 1 & Day 2.
 *
 * Configures authentication state, role-protected routes, and login flow.
 */
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import ProtectedRoute from './components/auth/ProtectedRoute'
import AppShell from './components/layout/AppShell'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import UsersPage from './pages/UsersPage'
import CustomersPage from './pages/CustomersPage'
import SuppliersPage from './pages/SuppliersPage'
import ProductsPage from './pages/ProductsPage'
import InventoryDashboardPage from './pages/InventoryDashboardPage'
import WarehouseStockPage from './pages/WarehouseStockPage'
import SalesmanInventoryPage from './pages/SalesmanInventoryPage'
import ReturnsAndDamagePage from './pages/ReturnsAndDamagePage'
import StockMovementsPage from './pages/StockMovementsPage'
import PlaceholderPage from './pages/PlaceholderPage'
import {
  ShoppingCart,
  Receipt,
  Truck,
  FileText,
  CreditCard,
  BarChart3,
} from 'lucide-react'

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public login route */}
          <Route path="/login" element={<Login />} />

          {/* Authenticated Application routes */}
          <Route element={<ProtectedRoute />}>
            <Route path="/" element={<AppShell />}>
              <Route index element={<Dashboard />} />

              {/* Day 2: User & Access Management (Owner & Manager only) */}
              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER']} />}>
                <Route path="users" element={<UsersPage />} />
              </Route>

              {/* Day 3: Customers & Suppliers */}
              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'SALESMAN', 'ACCOUNTANT']} />}>
                <Route path="customers" element={<CustomersPage />} />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'ACCOUNTANT', 'WAREHOUSE']} />}>
                <Route path="suppliers" element={<SuppliersPage />} />
              </Route>

              {/* Day 3: Egg Products Catalog & Pricing */}
              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'SALESMAN', 'WAREHOUSE', 'ACCOUNTANT']} />}>
                <Route path="products" element={<ProductsPage />} />
              </Route>

              {/* Day 4: Inventory & Stock Management */}
              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'WAREHOUSE', 'SALESMAN', 'ACCOUNTANT']} />}>
                <Route path="inventory" element={<InventoryDashboardPage />} />
                <Route path="movements" element={<StockMovementsPage />} />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'WAREHOUSE', 'ACCOUNTANT']} />}>
                <Route path="warehouse" element={<WarehouseStockPage />} />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'SALESMAN', 'WAREHOUSE']} />}>
                <Route path="salesman-stock" element={<SalesmanInventoryPage />} />
                <Route path="returns-damage" element={<ReturnsAndDamagePage />} />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'SALESMAN']} />}>
                <Route
                  path="orders"
                  element={
                    <PlaceholderPage
                      title="Sales Orders"
                      description="Create, manage and track customer sales orders through to delivery."
                      icon={ShoppingCart}
                    />
                  }
                />
                <Route
                  path="direct-sales"
                  element={
                    <PlaceholderPage
                      title="Direct Sales"
                      description="Record walk-in and over-the-counter direct sales transactions."
                      icon={Receipt}
                    />
                  }
                />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'SALESMAN', 'WAREHOUSE']} />}>
                <Route
                  path="deliveries"
                  element={
                    <PlaceholderPage
                      title="Deliveries"
                      description="Manage delivery schedules, routes and confirmation of delivered orders."
                      icon={Truck}
                    />
                  }
                />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'ACCOUNTANT']} />}>
                <Route
                  path="invoices"
                  element={
                    <PlaceholderPage
                      title="Invoices"
                      description="Generate, view and print customer invoices. Completed invoices are preserved."
                      icon={FileText}
                    />
                  }
                />
                <Route
                  path="payments"
                  element={
                    <PlaceholderPage
                      title="Payments"
                      description="Record cash, card, bank transfer and credit payments. Track customer balances."
                      icon={CreditCard}
                    />
                  }
                />
                <Route
                  path="expenses"
                  element={
                    <PlaceholderPage
                      title="Expenses & Cash Handovers"
                      description="Log operational expenses and daily cash handover records."
                      icon={Receipt}
                    />
                  }
                />
                <Route
                  path="reports"
                  element={
                    <PlaceholderPage
                      title="Daily Reports"
                      description="View daily closing reports, revenue summaries and stock movement logs."
                      icon={BarChart3}
                    />
                  }
                />
              </Route>

              {/* Catch-all inside AppShell */}
              <Route
                path="*"
                element={
                  <PlaceholderPage
                    title="Page Not Found"
                    description="The page you're looking for doesn't exist yet."
                  />
                }
              />
            </Route>
          </Route>

          {/* Root redirect fallback */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
