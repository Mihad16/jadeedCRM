/**
 * Mobile Bottom Navigation Bar for Salesmen — Jadeed Al Jazeera CRM.
 *
 * Provides instant 1-tap thumb navigation for the core daily sales actions:
 *  - Home / Salesman Dashboard
 *  - Sales Orders
 *  - Direct Van Sale (Prominent center action button)
 *  - Van Stock Inventory
 *  - More Menu (Bottom Sheet drawer for Customers, Deliveries, Collections, Expenses, Closings & Profile)
 */
import { useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import {
  LayoutDashboard,
  ShoppingCart,
  Receipt,
  Package,
  Menu,
  X,
  Users,
  Truck,
  DollarSign,
  FileCheck,
  User,
  LogOut,
  ChevronRight,
} from 'lucide-react'

export default function SalesmanBottomNav() {
  const [sheetOpen, setSheetOpen] = useState(false)
  const navigate = useNavigate()
  const { logout, user } = useAuth()

  const handleLogout = async () => {
    setSheetOpen(false)
    await logout()
    navigate('/login', { replace: true })
  }

  const moreModules = [
    { to: '/customers', icon: Users, label: 'My Customers', desc: 'Route contact directory' },
    { to: '/deliveries', icon: Truck, label: 'My Deliveries', desc: 'Confirm dispatched orders' },
    { to: '/payments', icon: DollarSign, label: 'My Collections', desc: 'Record cash & card collections' },
    { to: '/expenses', icon: Receipt, label: 'My Expenses', desc: 'Fuel, toll & route costs' },
    { to: '/daily-closings', icon: FileCheck, label: 'Daily Closing', desc: 'End of day sales & cash summary' },
    { to: '/profile', icon: User, label: 'My Profile', desc: 'Account details & settings' },
  ]

  return (
    <>
      {/* Slide-up "More" Bottom Sheet Backdrop */}
      {sheetOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs transition-opacity md:hidden"
          onClick={() => setSheetOpen(false)}
        />
      )}

      {/* Slide-up "More" Action Sheet */}
      <div
        className={`fixed left-0 right-0 bottom-0 z-50 bg-white rounded-t-3xl shadow-2xl border-t border-slate-200 transition-transform duration-300 ease-out md:hidden max-h-[85vh] overflow-y-auto ${
          sheetOpen ? 'translate-y-0' : 'translate-y-full'
        }`}
      >
        <div className="p-4 border-b border-slate-100 flex items-center justify-between sticky top-0 bg-white">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-full bg-green-100 text-green-700 flex items-center justify-center font-bold text-xs">
              {user?.first_name ? user.first_name[0] : 'S'}
            </div>
            <div>
              <p className="text-sm font-bold text-slate-900 leading-tight">
                {user?.full_name || 'Sales Staff'}
              </p>
              <p className="text-[11px] text-green-700 font-semibold uppercase">Authorized Modules</p>
            </div>
          </div>
          <button
            onClick={() => setSheetOpen(false)}
            className="p-1.5 rounded-full text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition"
            aria-label="Close menu"
          >
            <X size={20} />
          </button>
        </div>

        <div className="p-3 divide-y divide-slate-100 space-y-1">
          {moreModules.map(({ to, icon: Icon, label, desc }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setSheetOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3.5 p-3 rounded-xl transition ${
                  isActive ? 'bg-green-50 text-green-800' : 'text-slate-700 hover:bg-slate-50'
                }`
              }
            >
              <div className="w-9 h-9 rounded-lg bg-slate-100 text-slate-600 flex items-center justify-center shrink-0">
                <Icon size={18} />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-semibold leading-tight">{label}</p>
                <p className="text-xs text-slate-400 truncate mt-0.5">{desc}</p>
              </div>
              <ChevronRight size={16} className="text-slate-300" />
            </NavLink>
          ))}
        </div>

        <div className="p-4 border-t border-slate-100 bg-slate-50">
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 py-3 px-4 rounded-xl bg-red-50 hover:bg-red-100 text-red-600 font-semibold text-sm transition"
          >
            <LogOut size={16} /> Log Out
          </button>
        </div>
      </div>

      {/* Persistent Bottom Bar */}
      <nav
        aria-label="Salesman Mobile Navigation"
        className="fixed bottom-0 left-0 right-0 z-40 bg-white/95 backdrop-blur-md border-t border-slate-200 shadow-lg md:hidden safe-area-pb"
      >
        <div className="grid grid-cols-5 items-center h-16 px-1">
          {/* 1. Dashboard */}
          <NavLink
            to="/"
            end
            className={({ isActive }) =>
              `flex flex-col items-center justify-center h-full text-[10px] font-semibold transition ${
                isActive ? 'text-green-600' : 'text-slate-500 hover:text-slate-900'
              }`
            }
          >
            <LayoutDashboard size={20} className="mb-0.5" />
            <span>Home</span>
          </NavLink>

          {/* 2. Sales Orders */}
          <NavLink
            to="/orders"
            className={({ isActive }) =>
              `flex flex-col items-center justify-center h-full text-[10px] font-semibold transition ${
                isActive ? 'text-green-600' : 'text-slate-500 hover:text-slate-900'
              }`
            }
          >
            <ShoppingCart size={20} className="mb-0.5" />
            <span>Orders</span>
          </NavLink>

          {/* 3. Direct Sale — Primary Action in Center */}
          <NavLink
            to="/direct-sales"
            className="flex flex-col items-center justify-center -mt-4"
          >
            <div className="flex items-center justify-center w-12 h-12 rounded-full bg-gradient-to-tr from-green-700 to-emerald-500 text-white shadow-lg shadow-green-600/30 active:scale-95 transition">
              <Receipt size={22} />
            </div>
            <span className="text-[10px] font-bold text-slate-800 mt-0.5">Sell</span>
          </NavLink>

          {/* 4. Van Stock */}
          <NavLink
            to="/salesman-stock"
            className={({ isActive }) =>
              `flex flex-col items-center justify-center h-full text-[10px] font-semibold transition ${
                isActive ? 'text-green-600' : 'text-slate-500 hover:text-slate-900'
              }`
            }
          >
            <Package size={20} className="mb-0.5" />
            <span>Van Stock</span>
          </NavLink>

          {/* 5. More Menu */}
          <button
            onClick={() => setSheetOpen(true)}
            className={`flex flex-col items-center justify-center h-full text-[10px] font-semibold transition ${
              sheetOpen ? 'text-green-600' : 'text-slate-500 hover:text-slate-900'
            }`}
          >
            <Menu size={20} className="mb-0.5" />
            <span>More</span>
          </button>
        </div>
      </nav>
    </>
  )
}
