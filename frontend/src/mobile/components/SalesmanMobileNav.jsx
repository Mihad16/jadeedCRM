/**
 * Dedicated Mobile Bottom Navigation for Salesmen (Android App)
 *
 * Designed specifically for one-handed thumb navigation on routes:
 *  - Large touch targets (min 48px height)
 *  - Prominent center button for "New Sale"
 *  - Bottom sheet for additional route actions (Payments, Returns, Expenses, Closings, Printer)
 */
import { useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import {
  LayoutDashboard,
  Package,
  Zap,
  FileText,
  Menu,
  X,
  Users,
  DollarSign,
  RotateCcw,
  Receipt,
  FileCheck,
  Printer,
  LogOut,
  ChevronRight,
} from 'lucide-react'

export default function SalesmanMobileNav() {
  const [sheetOpen, setSheetOpen] = useState(false)
  const navigate = useNavigate()
  const { logout, user } = useAuth()

  const handleLogout = async () => {
    setSheetOpen(false)
    await logout()
    navigate('/login', { replace: true })
  }

  const moreMenuItems = [
    { to: '/customers', icon: Users, label: 'My Customers', desc: 'Customer list & balance' },
    { to: '/payments', icon: DollarSign, label: 'Customer Payments', desc: 'Collect cash & cheques' },
    { to: '/returns', icon: RotateCcw, label: 'Returns & Damaged Eggs', desc: 'Log egg returns/breakage' },
    { to: '/expenses', icon: Receipt, label: 'Daily Route Expenses', desc: 'Fuel, salik, meals' },
    { to: '/daily-closing', icon: FileCheck, label: 'Daily Closing', desc: 'End of day cash reconciliation' },
    { to: '/printer-settings', icon: Printer, label: 'Printer Settings', desc: 'Rongta RPP300 (Phase 3B)' },
  ]

  const navItemClass = ({ isActive }) =>
    `flex flex-col items-center justify-center flex-1 py-1 transition-colors select-none ${
      isActive ? 'text-emerald-700 font-bold' : 'text-slate-500 hover:text-slate-800'
    }`

  return (
    <>
      {/* Slide-up "More" Sheet Backdrop */}
      {sheetOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs transition-opacity animate-in fade-in"
          onClick={() => setSheetOpen(false)}
        />
      )}

      {/* Slide-up "More" Sheet Modal */}
      {sheetOpen && (
        <div className="fixed inset-x-0 bottom-0 z-50 bg-white rounded-t-3xl shadow-2xl border-t border-slate-200 max-h-[82vh] overflow-y-auto pb-8 animate-in slide-in-from-bottom duration-200">
          {/* Header */}
          <div className="sticky top-0 bg-white/95 backdrop-blur-md px-5 py-4 border-b border-slate-100 flex items-center justify-between z-10">
            <div>
              <h3 className="font-bold text-slate-900 text-base">Route Operations</h3>
              <p className="text-xs text-slate-500">Salesman: {user?.first_name || user?.email}</p>
            </div>
            <button
              onClick={() => setSheetOpen(false)}
              className="w-9 h-9 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-600 flex items-center justify-center transition"
              aria-label="Close"
            >
              <X size={18} />
            </button>
          </div>

          {/* Menu Items Grid */}
          <div className="p-4 space-y-2">
            {moreMenuItems.map((item) => {
              const Icon = item.icon
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setSheetOpen(false)}
                  className="flex items-center justify-between p-3.5 rounded-2xl bg-slate-50 hover:bg-emerald-50/70 border border-slate-200/80 active:bg-emerald-100/70 transition"
                >
                  <div className="flex items-center gap-3.5">
                    <div className="w-10 h-10 rounded-xl bg-white text-emerald-700 border border-slate-200 flex items-center justify-center shadow-2xs">
                      <Icon size={20} />
                    </div>
                    <div>
                      <div className="text-sm font-bold text-slate-900">{item.label}</div>
                      <div className="text-xs text-slate-500">{item.desc}</div>
                    </div>
                  </div>
                  <ChevronRight size={18} className="text-slate-400" />
                </NavLink>
              )
            })}

            {/* Logout button */}
            <button
              type="button"
              onClick={handleLogout}
              className="w-full mt-4 flex items-center justify-center gap-2 p-3.5 rounded-2xl bg-red-50 text-red-700 border border-red-200 font-semibold text-sm active:bg-red-100 transition"
            >
              <LogOut size={18} />
              <span>Sign Out of Salesman App</span>
            </button>
          </div>
        </div>
      )}

      {/* Main Bottom Bar */}
      <nav className="fixed inset-x-0 bottom-0 z-40 bg-white/95 backdrop-blur-md border-t border-slate-200 pb-[env(safe-area-inset-bottom)]">
        <div className="flex items-center justify-around h-16 px-1 max-w-lg mx-auto">
          {/* Dashboard */}
          <NavLink to="/" end className={navItemClass}>
            <LayoutDashboard size={22} />
            <span className="text-[11px] mt-1">Dashboard</span>
          </NavLink>

          {/* Van Stock */}
          <NavLink to="/van-stock" className={navItemClass}>
            <Package size={22} />
            <span className="text-[11px] mt-1">Van Stock</span>
          </NavLink>

          {/* Center Prominent Button: New Direct Sale */}
          <NavLink
            to="/new-sale"
            className="flex flex-col items-center justify-center -mt-6 group focus:outline-hidden"
          >
            <div className="w-14 h-14 rounded-full bg-emerald-600 group-hover:bg-emerald-700 group-active:scale-95 text-white flex items-center justify-center shadow-lg shadow-emerald-600/30 transition-transform">
              <Zap size={26} className="fill-current" />
            </div>
            <span className="text-[11px] font-bold text-emerald-700 mt-1">New Sale</span>
          </NavLink>

          {/* Sales History & Invoices */}
          <NavLink to="/invoices" className={navItemClass}>
            <FileText size={22} />
            <span className="text-[11px] mt-1">Invoices</span>
          </NavLink>

          {/* More Menu */}
          <button
            type="button"
            onClick={() => setSheetOpen(true)}
            className="flex flex-col items-center justify-center flex-1 py-1 text-slate-500 hover:text-slate-800 transition-colors"
          >
            <Menu size={22} />
            <span className="text-[11px] mt-1">More</span>
          </button>
        </div>
      </nav>
    </>
  )
}
