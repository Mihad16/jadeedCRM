/**
 * Sidebar navigation for Jadeed Al Jazeera CRM.
 *
 * Nav items are grouped by section and filtered based on the current user's role.
 */
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import {
  LayoutDashboard,
  Users,
  Package,
  Warehouse,
  ShoppingCart,
  Truck,
  FileText,
  CreditCard,
  BarChart3,
  Receipt,
  ChevronRight,
  X,
  Egg,
  UserCheck,
  LogOut,
  Shield,
  Boxes,
  RotateCcw,
  ShoppingBag,
  TrendingUp,
  DollarSign,
  FileCheck,
  User,
  Download,
} from 'lucide-react'
import { usePWA } from '../../context/PWAContext'

// Defined navigation links with required role authorization
const ALL_NAV_SECTIONS = [
  {
    label: 'Main',
    items: [
      { to: '/', icon: LayoutDashboard, label: 'Dashboard', salesmanLabel: 'Salesman Dashboard', roles: ['OWNER', 'MANAGER', 'SALESMAN', 'WAREHOUSE', 'ACCOUNTANT'] },
      { to: '/dashboard/owner', icon: TrendingUp, label: 'Owner Financials', roles: ['OWNER', 'MANAGER', 'ACCOUNTANT'] },
    ],
  },
  {
    label: 'People',
    items: [
      { to: '/customers', icon: Users, label: 'Customers', salesmanLabel: 'My Customers', roles: ['OWNER', 'MANAGER', 'SALESMAN', 'ACCOUNTANT'] },
      { to: '/suppliers', icon: Truck, label: 'Suppliers', roles: ['OWNER', 'MANAGER', 'ACCOUNTANT', 'WAREHOUSE'] },
    ],
  },
  {
    label: 'Procurement',
    items: [
      { to: '/purchases', icon: ShoppingBag, label: 'Purchase Orders', roles: ['OWNER', 'MANAGER', 'ACCOUNTANT', 'WAREHOUSE'] },
    ],
  },
  {
    label: 'Inventory',
    items: [
      { to: '/inventory', icon: Boxes, label: 'Inventory Overview', roles: ['OWNER', 'MANAGER', 'WAREHOUSE', 'ACCOUNTANT'] },
      { to: '/products', icon: Egg, label: 'Egg Products', roles: ['OWNER', 'MANAGER', 'WAREHOUSE', 'ACCOUNTANT'] },
      { to: '/warehouse', icon: Warehouse, label: 'Warehouse Stock', roles: ['OWNER', 'MANAGER', 'WAREHOUSE', 'ACCOUNTANT'] },
      { to: '/salesman-stock', icon: Package, label: 'Salesman Stock', salesmanLabel: 'My Van Inventory', roles: ['OWNER', 'MANAGER', 'SALESMAN', 'WAREHOUSE'] },
      { to: '/returns-damage', icon: RotateCcw, label: 'Returns & Damage', roles: ['OWNER', 'MANAGER', 'WAREHOUSE'] },
      { to: '/movements', icon: Boxes, label: 'Movement Ledger', roles: ['OWNER', 'MANAGER', 'WAREHOUSE', 'ACCOUNTANT'] },
    ],
  },
  {
    label: 'Sales',
    items: [
      { to: '/sales', icon: ShoppingCart, label: 'Sales Hub', roles: ['OWNER', 'MANAGER', 'ACCOUNTANT'] },
      { to: '/orders', icon: Package, label: 'Sales Orders', salesmanLabel: 'Sales Orders', roles: ['OWNER', 'MANAGER', 'SALESMAN', 'WAREHOUSE'] },
      { to: '/direct-sales', icon: Receipt, label: 'Direct Van Sales', salesmanLabel: 'Direct Sales', roles: ['OWNER', 'MANAGER', 'SALESMAN'] },
      { to: '/deliveries', icon: Truck, label: 'Deliveries', salesmanLabel: 'My Deliveries', roles: ['OWNER', 'MANAGER', 'SALESMAN', 'WAREHOUSE'] },
    ],
  },
  {
    label: 'Finance',
    items: [
      { to: '/financial-management', icon: DollarSign, label: 'Financial Management', roles: ['OWNER', 'ACCOUNTANT'] },
      { to: '/finance', icon: LayoutDashboard, label: 'Finance Overview', roles: ['OWNER', 'MANAGER', 'ACCOUNTANT'] },
      { to: '/bills', icon: Receipt, label: 'Bills (AP)', roles: ['OWNER', 'MANAGER', 'ACCOUNTANT'] },
      { to: '/invoices', icon: FileText, label: 'Invoices', salesmanLabel: 'My Invoices', roles: ['OWNER', 'MANAGER', 'ACCOUNTANT', 'SALESMAN'] },
      { to: '/payments', icon: CreditCard, label: 'Payments & Collections', salesmanLabel: 'My Collections', roles: ['OWNER', 'MANAGER', 'SALESMAN', 'ACCOUNTANT'] },
      { to: '/statement', icon: FileText, label: 'Statement of Account', roles: ['OWNER', 'MANAGER', 'SALESMAN', 'ACCOUNTANT'] },
      { to: '/cash-handovers', icon: DollarSign, label: 'Cash Handovers', roles: ['OWNER', 'MANAGER', 'ACCOUNTANT'] },
      { to: '/expenses', icon: Receipt, label: 'Expenses', salesmanLabel: 'My Expenses', roles: ['OWNER', 'MANAGER', 'SALESMAN', 'ACCOUNTANT'] },
      { to: '/daily-closings', icon: FileCheck, label: 'Daily Closings', salesmanLabel: 'Daily Closing', roles: ['OWNER', 'MANAGER', 'SALESMAN', 'ACCOUNTANT'] },
    ],
  },
  {
    label: 'Reports',
    items: [
      { to: '/reports', icon: BarChart3, label: 'Financial Reports', roles: ['OWNER', 'MANAGER', 'ACCOUNTANT'] },
    ],
  },
  {
    label: 'Account',
    items: [
      { to: '/profile', icon: User, label: 'My Profile', roles: ['OWNER', 'MANAGER', 'SALESMAN', 'WAREHOUSE', 'ACCOUNTANT'] },
      { to: '/users', icon: UserCheck, label: 'Staff Management', roles: ['OWNER', 'MANAGER'] },
    ],
  },
]

export default function Sidebar({ isOpen, onClose }) {
  const location = useLocation()
  const navigate = useNavigate()
  const { user, logout } = useAuth()
  const { installApp, isInstalled } = usePWA()

  const handleLogout = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  // Filter sections and items based on the user's role
  const filteredSections = ALL_NAV_SECTIONS.map((section) => ({
    ...section,
    items: section.items.filter(
      (item) => !item.roles || (user && item.roles.includes(user.role))
    ),
  })).filter((section) => section.items.length > 0)

  return (
    <>
      {/* Mobile backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-20 bg-black/40 lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      {/* Sidebar panel */}
      <aside
        className={[
          'fixed top-0 left-0 z-30 h-full w-64 flex flex-col',
          'bg-[#0f172a] text-slate-300',
          'transform transition-transform duration-200 ease-in-out',
          'lg:static lg:translate-x-0',
          isOpen ? 'translate-x-0' : '-translate-x-full',
        ].join(' ')}
      >
        {/* Logo */}
        <div className="flex items-center gap-3 px-5 py-5 border-b border-slate-700/80">
          <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-green-600 shadow-md shadow-green-600/30">
            <Egg size={18} className="text-white" />
          </div>
          <div className="leading-tight">
            <p className="text-sm font-semibold text-white">Jadeed Al Jazeera</p>
            <p className="text-xs text-slate-400">Egg Trading LLC</p>
          </div>
          {/* Mobile close button */}
          <button
            className="ml-auto lg:hidden text-slate-400 hover:text-white cursor-pointer"
            onClick={onClose}
            aria-label="Close sidebar"
          >
            <X size={18} />
          </button>
        </div>

        {/* Navigation */}
        <nav className="flex-1 overflow-y-auto py-4 px-3 space-y-5">
          {filteredSections.map((section) => (
            <div key={section.label}>
              <p className="px-3 mb-1 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                {section.label}
              </p>
              <ul className="space-y-0.5">
                {section.items.map(({ to, icon: Icon, label, salesmanLabel }) => {
                  const displayLabel = user?.role === 'SALESMAN' && salesmanLabel ? salesmanLabel : label
                  return (
                    <li key={to}>
                      <NavLink
                        to={to}
                        end={to === '/'}
                        className={({ isActive }) =>
                          [
                            'flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors',
                            isActive
                              ? 'bg-green-700/30 text-green-400 font-semibold'
                              : 'text-slate-300 hover:bg-slate-800 hover:text-white',
                          ].join(' ')
                        }
                        onClick={onClose}
                      >
                        <Icon size={16} className="shrink-0" />
                        <span className="flex-1">{displayLabel}</span>
                        {location.pathname === to && (
                          <ChevronRight size={14} className="text-green-500" />
                        )}
                      </NavLink>
                    </li>
                  )
                })}
              </ul>
            </div>
          ))}
        </nav>

        {/* User Status & Logout Footer */}
        <div className="p-3 border-t border-slate-800 bg-slate-950/40">
          {!isInstalled && (
            <button
              onClick={() => {
                onClose?.()
                installApp()
              }}
              className="w-full mb-2 flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/30 text-xs font-semibold transition cursor-pointer"
            >
              <Download size={14} className="text-emerald-400" />
              <span>Install Jadeed App</span>
            </button>
          )}
          {user && (
            <div className="flex items-center justify-between p-2 rounded-lg bg-slate-900 border border-slate-800 mb-2">
              <div className="min-w-0 pr-2">
                <p className="text-xs font-semibold text-white truncate">
                  {user.full_name}
                </p>
                <div className="flex items-center gap-1 mt-0.5">
                  <Shield size={10} className="text-green-400" />
                  <span className="text-[10px] font-bold text-green-400 uppercase tracking-wider">
                    {user.role_display || user.role}
                  </span>
                </div>
              </div>
              <button
                onClick={handleLogout}
                title="Log out"
                className="p-1.5 rounded-md text-slate-400 hover:text-red-400 hover:bg-slate-800 transition cursor-pointer"
              >
                <LogOut size={16} />
              </button>
            </div>
          )}
          <div className="flex items-center justify-between px-2 text-[10px] text-slate-500">
            <span>UAE · Asia/Dubai</span>

          </div>
        </div>
      </aside>
    </>
  )
}
