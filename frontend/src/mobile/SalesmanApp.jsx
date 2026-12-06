/**
 * Dedicated Salesman Mobile Application (Android / Capacitor)
 *
 * Jadeed Al Jazeera Egg Trading LLC.
 *
 * Exclusively serves the SALESMAN role on van delivery routes.
 * Enforces role restrictions at the UI level while Django API
 * enforces permissions on all protected backend requests.
 */
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from '../context/AuthContext'
import { PWAProvider } from '../context/PWAContext'
import OfflineBanner from '../components/pwa/OfflineBanner'
import SalesmanLayout from './components/SalesmanLayout'
import Login from '../pages/Login'

// Salesman core views
import SalesmanDashboard from '../pages/SalesmanDashboard'
import CustomersPage from '../pages/CustomersPage'
import SalesmanInventoryPage from '../pages/SalesmanInventoryPage'
import DirectSalesPage from '../pages/DirectSalesPage'
import InvoiceManagementPage from '../pages/InvoiceManagementPage'
import PaymentsPage from '../pages/PaymentsPage'
import CustomerStatementPage from '../pages/CustomerStatementPage'
import ReturnsAndDamagePage from '../pages/ReturnsAndDamagePage'
import ExpensesPage from '../pages/ExpensesPage'
import DailyClosingsPage from '../pages/DailyClosingsPage'
import CashHandoverPage from '../pages/CashHandoverPage'
import PrinterSettingsPage from './pages/PrinterSettingsPage'

import { ShieldAlert, LogOut } from 'lucide-react'

/**
 * Strict role guard for mobile app:
 * Only users with role === 'SALESMAN' are permitted.
 * Other roles are politely directed to the Web CRM.
 */
function SalesmanGuard({ children }) {
  const { user, loading, logout } = useAuth()

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="flex flex-col items-center gap-3 text-slate-500 text-sm">
          <div className="w-8 h-8 border-3 border-emerald-600 border-t-transparent rounded-full animate-spin" />
          <span>Starting Jadeed Sales...</span>
        </div>
      </div>
    )
  }

  if (!user) {
    return <Navigate to="/login" replace />
  }

  // Reject office roles from salesman mobile app
  if (user.role !== 'SALESMAN') {
    return (
      <div className="min-h-screen flex items-center justify-center p-6 bg-slate-50 text-center">
        <div className="bg-white border border-slate-200 rounded-3xl p-6 shadow-sm max-w-sm w-full space-y-4">
          <div className="w-14 h-14 bg-amber-100 text-amber-700 rounded-2xl flex items-center justify-center mx-auto shadow-2xs">
            <ShieldAlert size={28} />
          </div>
          <div>
            <h2 className="text-lg font-bold text-slate-900">Dedicated Salesman App</h2>
            <p className="text-xs text-slate-600 mt-2 leading-relaxed">
              This Android application is exclusively for active van delivery salesmen.
              Your account ({user.email}) has role <strong className="text-slate-800">{user.role}</strong>.
            </p>
            <p className="text-xs text-slate-500 mt-2">
              Please access owner, manager, accountant, and warehouse features through the desktop Web CRM.
            </p>
          </div>
          <button
            type="button"
            onClick={logout}
            className="w-full py-3 px-4 bg-slate-900 hover:bg-slate-800 text-white font-semibold rounded-xl text-sm flex items-center justify-center gap-2 transition"
          >
            <LogOut size={16} />
            <span>Sign Out & Switch Account</span>
          </button>
        </div>
      </div>
    )
  }

  return children
}

export default function SalesmanApp() {
  return (
    <PWAProvider>
      <AuthProvider>
        <BrowserRouter>
          <OfflineBanner />
          <Routes>
          {/* Public Login Route */}
          <Route path="/login" element={<Login />} />

          {/* Authenticated Salesman App */}
          <Route
            element={
              <SalesmanGuard>
                <SalesmanLayout />
              </SalesmanGuard>
            }
          >
            {/* 1. Dashboard */}
            <Route index element={<SalesmanDashboard />} />

            {/* 2. My Customers */}
            <Route path="customers" element={<CustomersPage />} />

            {/* 3. My Van Stock */}
            <Route path="van-stock" element={<SalesmanInventoryPage />} />

            {/* 4. New Sale */}
            <Route path="new-sale" element={<DirectSalesPage />} />
            <Route path="direct-sales" element={<DirectSalesPage />} />

            {/* 5. Sales History & 6. Invoice Details */}
            <Route path="invoices" element={<InvoiceManagementPage />} />
            <Route path="invoices/:id" element={<InvoiceManagementPage />} />

            {/* 7. Customer Payments & Statements */}
            <Route path="payments" element={<PaymentsPage />} />
            <Route path="statement" element={<CustomerStatementPage />} />

            {/* 8. Returns and Damaged Eggs */}
            <Route path="returns" element={<ReturnsAndDamagePage />} />

            {/* 9. Daily Expenses */}
            <Route path="expenses" element={<ExpensesPage />} />

            {/* 10. Daily Closing & Cash Handover */}
            <Route path="daily-closing" element={<DailyClosingsPage />} />
            <Route path="cash-handover" element={<CashHandoverPage />} />

            {/* 11. Printer Settings (Placeholder for Phase 3B) */}
            <Route path="printer-settings" element={<PrinterSettingsPage />} />

            {/* Fallback to Dashboard */}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  </PWAProvider>
)
}
