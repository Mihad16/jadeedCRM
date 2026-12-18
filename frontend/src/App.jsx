/**
 * Root application router for Jadeed Al Jazeera CRM — Day 1 & Day 2.
 *
 * Configures authentication state, role-protected routes, and login flow.
 */
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import { PWAProvider } from './context/PWAContext'
import OfflineBanner from './components/pwa/OfflineBanner'
import UpdatePrompt from './components/pwa/UpdatePrompt'
import PWAInstallModal from './components/pwa/PWAInstallModal'
import ProtectedRoute from './components/auth/ProtectedRoute'
import AppShell from './components/layout/AppShell'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import UsersPage from './pages/UsersPage'
import CustomersPage from './pages/CustomersPage'
import SuppliersPage from './pages/SuppliersPage'
import PurchaseOrdersPage from './pages/PurchaseOrdersPage'
import CreatePurchaseOrderPage from './pages/CreatePurchaseOrderPage'
import ProductsPage from './pages/ProductsPage'
import InventoryDashboardPage from './pages/InventoryDashboardPage'
import WarehouseStockPage from './pages/WarehouseStockPage'
import SalesmanInventoryPage from './pages/SalesmanInventoryPage'
import ReturnsAndDamagePage from './pages/ReturnsAndDamagePage'
import StockMovementsPage from './pages/StockMovementsPage'
import SalesDashboardPage from './pages/SalesDashboardPage'
import OrderManagementPage from './pages/OrderManagementPage'
import CreateSalesOrderPage from './pages/CreateSalesOrderPage'
import DirectSalesPage from './pages/DirectSalesPage'
import DeliveryManagementPage from './pages/DeliveryManagementPage'
import InvoiceManagementPage from './pages/InvoiceManagementPage'
import PaymentsPage from './pages/PaymentsPage'
import CustomerStatementPage from './pages/CustomerStatementPage'
import CashHandoverPage from './pages/CashHandoverPage'
import ExpensesPage from './pages/ExpensesPage'
import BillsPage from './pages/BillsPage'
import OwnerDashboardPage from './pages/OwnerDashboardPage'
import FinanceOverviewPage from './pages/FinanceOverviewPage'
import FinancialManagementPage from './pages/FinancialManagementPage'
import ReportsPage from './pages/ReportsPage'
import DailyClosingsPage from './pages/DailyClosingsPage'
import ProfilePage from './pages/ProfilePage'
import PlaceholderPage from './pages/PlaceholderPage'

export default function App() {
  return (
    <PWAProvider>
      <AuthProvider>
        <BrowserRouter>
          <OfflineBanner />
          <UpdatePrompt />
          <PWAInstallModal />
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
                <Route path="purchases" element={<PurchaseOrdersPage />} />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'ACCOUNTANT']} />}>
                <Route path="purchases/new" element={<CreatePurchaseOrderPage />} />
                <Route path="purchases/:id/edit" element={<CreatePurchaseOrderPage />} />
              </Route>

              {/* Day 3: Egg Products Catalog & Pricing (Admin/Operations) */}
              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'WAREHOUSE', 'ACCOUNTANT']} />}>
                <Route path="products" element={<ProductsPage />} />
              </Route>

              {/* Day 4: Inventory & Stock Management (Central & Depots) */}
              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'WAREHOUSE', 'ACCOUNTANT']} />}>
                <Route path="inventory" element={<InventoryDashboardPage />} />
                <Route path="movements" element={<StockMovementsPage />} />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'WAREHOUSE', 'ACCOUNTANT']} />}>
                <Route path="warehouse" element={<WarehouseStockPage />} />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'SALESMAN', 'WAREHOUSE']} />}>
                <Route path="salesman-stock" element={<SalesmanInventoryPage />} />
              </Route>
              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'SALESMAN', 'WAREHOUSE', 'ACCOUNTANT']} />}>
                <Route path="returns-damage" element={<ReturnsAndDamagePage />} />
              </Route>

              {/* Day 5: Sales Hub, Orders, Deliveries & Invoices */}
              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'ACCOUNTANT']} />}>
                <Route path="sales" element={<SalesDashboardPage />} />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'SALESMAN', 'WAREHOUSE']} />}>
                <Route path="orders" element={<OrderManagementPage />} />
                <Route path="deliveries" element={<DeliveryManagementPage />} />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'SALESMAN']} />}>
                <Route path="orders/new" element={<CreateSalesOrderPage />} />
                <Route path="direct-sales" element={<DirectSalesPage />} />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'ACCOUNTANT', 'SALESMAN']} />}>
                <Route path="invoices" element={<InvoiceManagementPage />} />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'ACCOUNTANT']} />}>
                <Route path="financial-management" element={<FinancialManagementPage />} />
              </Route>
              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'ACCOUNTANT']} />}>
                <Route path="finance" element={<FinanceOverviewPage />} />
                <Route path="finance/overview" element={<FinanceOverviewPage />} />
                <Route path="bills" element={<BillsPage />} />
                <Route path="cash-handovers" element={<CashHandoverPage />} />
              </Route>

              {/* Day 6 & 7: Salesman Collections, Statements, Expenses & Closings */}
              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'SALESMAN', 'ACCOUNTANT']} />}>
                <Route path="payments" element={<PaymentsPage />} />
                <Route path="statement" element={<CustomerStatementPage />} />
                <Route path="expenses" element={<ExpensesPage />} />
                <Route path="daily-closings" element={<DailyClosingsPage />} />
              </Route>

              <Route element={<ProtectedRoute allowedRoles={['OWNER', 'MANAGER', 'ACCOUNTANT']} />}>
                <Route path="dashboard/owner" element={<OwnerDashboardPage />} />
                <Route path="reports" element={<ReportsPage />} />
              </Route>

              {/* User Profile (Accessible to all authenticated staff) */}
              <Route path="profile" element={<ProfilePage />} />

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
  </PWAProvider>
  )
}
