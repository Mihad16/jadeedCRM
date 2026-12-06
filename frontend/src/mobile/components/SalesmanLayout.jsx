/**
 * Mobile Layout for Dedicated Salesman Application (Android)
 *
 * Provides:
 *  - Edge-to-edge support with safe area insets
 *  - Top header with dynamic route titles and sync indicator
 *  - Single-column touch-optimized scroll view
 *  - Persistent thumb-friendly bottom navigation bar
 */
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import SalesmanMobileNav from './SalesmanMobileNav'
import { Egg, LogOut, ArrowLeft } from 'lucide-react'

const ROUTE_TITLES = {
  '/': 'Salesman Dashboard',
  '/van-stock': 'My Van Stock',
  '/new-sale': 'New Direct Sale',
  '/invoices': 'Sales History & Invoices',
  '/customers': 'My Route Customers',
  '/payments': 'Customer Payments',
  '/statement': 'Customer Statement',
  '/returns': 'Returns & Damaged Eggs',
  '/expenses': 'Daily Expenses',
  '/daily-closing': 'Daily Cash Closing',
  '/printer-settings': 'Printer Settings',
}

export default function SalesmanLayout() {
  const location = useLocation()
  const navigate = useNavigate()
  const { user, logout } = useAuth()

  const currentTitle = ROUTE_TITLES[location.pathname] || 'Jadeed Sales'
  const isSubPage = location.pathname !== '/'

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col font-sans select-none antialiased">
      {/* Top Header */}
      <header className="sticky top-0 z-30 bg-white/95 backdrop-blur-md border-b border-slate-200 pt-[env(safe-area-inset-top)]">
        <div className="h-14 px-4 flex items-center justify-between max-w-lg mx-auto">
          {/* Left: Back or Brand */}
          <div className="flex items-center gap-2">
            {isSubPage ? (
              <button
                type="button"
                onClick={() => navigate(-1)}
                className="w-9 h-9 rounded-full bg-slate-100 active:bg-slate-200 text-slate-700 flex items-center justify-center transition"
                aria-label="Go Back"
              >
                <ArrowLeft size={18} />
              </button>
            ) : (
              <div className="w-8 h-8 rounded-lg bg-emerald-600 text-white flex items-center justify-center shadow-xs">
                <Egg size={18} />
              </div>
            )}
            <div>
              <h1 className="text-sm font-bold text-slate-900 leading-tight truncate max-w-[170px]">
                {currentTitle}
              </h1>
              <span className="text-[10px] font-bold text-amber-600 uppercase tracking-wider block">
                Van Route
              </span>
            </div>
          </div>

          {/* Right: Salesman identity & quick signout */}
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold px-2 py-1 bg-emerald-50 text-emerald-800 rounded-lg border border-emerald-150">
              {user?.first_name || 'Salesman'}
            </span>
            <button
              type="button"
              onClick={async () => {
                await logout()
                navigate('/login', { replace: true })
              }}
              className="w-8 h-8 rounded-full bg-slate-100 hover:bg-red-50 hover:text-red-600 text-slate-600 flex items-center justify-center transition"
              title="Logout"
              aria-label="Logout"
            >
              <LogOut size={15} />
            </button>
          </div>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="flex-1 max-w-lg w-full mx-auto pb-24 overflow-y-auto">
        <Outlet />
      </main>

      {/* Persistent Bottom Bar */}
      <SalesmanMobileNav />
    </div>
  )
}
