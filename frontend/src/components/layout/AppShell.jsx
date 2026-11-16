/**
 * Root application shell — Jadeed Al Jazeera CRM.
 *
 * Responsive Architecture:
 *  - For SALESMAN on mobile screens (< 768px):
 *      Dedicated compact header + full-bleed touch content + persistent thumb-friendly bottom nav.
 *      Avoids desktop sidebar drawer completely for an optimized Android/iOS sales route experience.
 *  - For SALESMAN on desktop (>= 768px):
 *      Standard sidebar with authorized modules + topbar + main content.
 *  - For OWNER, MANAGER, WAREHOUSE, ACCOUNTANT:
 *      Preserves existing full ERP desktop shell and mobile drawer navigation.
 */
import { useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import Sidebar from './Sidebar'
import Topbar from './Topbar'
import SalesmanBottomNav from './SalesmanBottomNav'
import SalesmanMobileHeader from './SalesmanMobileHeader'

/** Route titles mapping */
const DEFAULT_TITLES = {
  '/': 'Dashboard',
  '/dashboard/owner': 'Owner Financials',
  '/customers': 'Customers & Suppliers',
  '/suppliers': 'Suppliers Registry',
  '/purchases': 'Purchase Orders',
  '/purchases/new': 'New Purchase Order',
  '/products': 'Egg Products',
  '/inventory': 'Inventory Overview',
  '/warehouse': 'Warehouse Stock',
  '/salesman-stock': 'Salesman Stock',
  '/returns-damage': 'Returns & Damage',
  '/movements': 'Movement Ledger',
  '/sales': 'Sales Hub',
  '/orders': 'Sales Orders',
  '/orders/new': 'New Sales Order',
  '/direct-sales': 'Direct Van Sales',
  '/deliveries': 'Deliveries',
  '/finance': 'Finance Overview',
  '/finance/overview': 'Finance Overview',
  '/bills': 'Vendor Bills (AP)',
  '/invoices': 'Invoices',
  '/payments': 'Payments',
  '/statement': 'Customer Statement',
  '/cash-handovers': 'Cash Handovers',
  '/expenses': 'Expenses',
  '/daily-closings': 'Daily Closings',
  '/reports': 'Daily Reports',
  '/users': 'Staff Management',
  '/profile': 'My Profile',
}

const SALESMAN_TITLES = {
  '/': 'Salesman Dashboard',
  '/customers': 'My Customers',
  '/orders': 'Sales Orders',
  '/orders/new': 'New Sales Order',
  '/direct-sales': 'Direct Sales',
  '/deliveries': 'My Deliveries',
  '/salesman-stock': 'My Van Inventory',
  '/payments': 'My Collections',
  '/expenses': 'My Expenses',
  '/daily-closings': 'Daily Closing',
  '/profile': 'My Profile',
}

export default function AppShell() {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const location = useLocation()
  const { isSalesman } = useAuth()

  const titleMap = isSalesman ? SALESMAN_TITLES : DEFAULT_TITLES
  const title = titleMap[location.pathname] ?? 'Jadeed CRM'

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 w-full max-w-full">
      {/* 
        Desktop Sidebar:
        Always available for non-salesmen (mobile drawer + desktop).
        For salesmen, only visible on desktop screens (hidden on mobile md:hidden).
      */}
      <div className={isSalesman ? 'hidden md:flex shrink-0' : 'contents'}>
        <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      </div>

      {/* Main content wrapper */}
      <div className="flex flex-col flex-1 min-w-0 overflow-hidden w-full max-w-full">
        {/* Header selection:
            If salesman on mobile (< md), render SalesmanMobileHeader.
            On desktop or other roles, render standard Topbar.
        */}
        {isSalesman ? (
          <>
            <SalesmanMobileHeader title={title} />
            <div className="hidden md:block">
              <Topbar onMenuClick={() => setSidebarOpen(true)} title={title} />
            </div>
          </>
        ) : (
          <Topbar onMenuClick={() => setSidebarOpen(true)} title={title} />
        )}

        {/* Scrollable page body */}
        <main
          className={[
            'flex-1 overflow-y-auto overflow-x-hidden w-full max-w-full',
            isSalesman ? 'p-3 sm:p-4 lg:p-6 pb-24 md:pb-6' : 'p-4 lg:p-6',
          ].join(' ')}
        >
          <Outlet />
        </main>

        {/* Mobile bottom navigation for Salesman (screen width < 768px) */}
        {isSalesman && <SalesmanBottomNav />}
      </div>
    </div>
  )
}
