/**
 * Salesman Mobile-First Dashboard — Jadeed Al Jazeera CRM.
 *
 * Dedicated dashboard for mobile sales routes:
 *  - Live van stock levels (Eggs, Trays, Cartons)
 *  - Real-time orders, deliveries, and cash collections
 *  - Large touch targets for fast OTC van sales, orders, and payment collection
 *  - Assigned route customer quick contacts
 *  - End-of-day closing summary
 */
import { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router-dom'
import {
  Package,
  Truck,
  DollarSign,
  Plus,
  Receipt,
  FileCheck,
  Users,
  ChevronRight,
  Phone,
  RefreshCw,
  Loader2,
  Sparkles,
} from 'lucide-react'
import { inventoryApi } from '../api/inventory'
import { salesApi } from '../api/sales'
import { paymentsApi } from '../api/payments'
import { customerApi } from '../api/customers'
import { closingsApi } from '../api/closings'
import { useAuth } from '../context/AuthContext'

export default function SalesmanDashboard() {
  const { user } = useAuth()

  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [vanStock, setVanStock] = useState({ eggs: 0, trays: 0, cartons: 0, items: [] })
  const [openOrdersCount, setOpenOrdersCount] = useState(0)
  const [deliveriesCount, setDeliveriesCount] = useState(0)
  const [collectionsToday, setCollectionsToday] = useState(0)
  const [assignedCustomers, setAssignedCustomers] = useState([])
  const [closingPreview, setClosingPreview] = useState(null)

  const loadSalesmanData = useCallback(async () => {
    try {
      const todayStr = new Date().toISOString().split('T')[0]

      const [balancesRes, ordersRes, deliveriesRes, paymentsRes, customersRes, closingRes] =
        await Promise.allSettled([
          inventoryApi.getSalesmanBalances(),
          salesApi.getOrders(),
          salesApi.getDeliveries(),
          paymentsApi.getPayments({ payment_date: todayStr }),
          customerApi.getCustomers({ is_active: true }),
          closingsApi.getDailyClosingPreview(),
        ])

      // Van Stock
      if (balancesRes.status === 'fulfilled' && Array.isArray(balancesRes.value)) {
        const balances = balancesRes.value
        const totalEggs = balances.reduce((acc, b) => acc + (b.balance_eggs || 0), 0)
        setVanStock({
          eggs: totalEggs,
          trays: Math.floor(totalEggs / 30),
          cartons: Math.floor(totalEggs / 360),
          items: balances,
        })
      }

      // Orders
      if (ordersRes.status === 'fulfilled') {
        const list = Array.isArray(ordersRes.value) ? ordersRes.value : ordersRes.value?.results || []
        const active = list.filter((o) => ['PENDING', 'APPROVED', 'PREPARING'].includes(o.status))
        setOpenOrdersCount(active.length)
      }

      // Deliveries
      if (deliveriesRes.status === 'fulfilled') {
        const list = Array.isArray(deliveriesRes.value)
          ? deliveriesRes.value
          : deliveriesRes.value?.results || []
        setDeliveriesCount(list.length)
      }

      // Collections today
      if (paymentsRes.status === 'fulfilled') {
        const list = Array.isArray(paymentsRes.value)
          ? paymentsRes.value
          : paymentsRes.value?.results || []
        const total = list.reduce((acc, p) => acc + Number(p.amount || 0), 0)
        setCollectionsToday(total)
      }

      // Customers
      if (customersRes.status === 'fulfilled') {
        const list = Array.isArray(customersRes.value)
          ? customersRes.value
          : customersRes.value?.results || []
        setAssignedCustomers(list.slice(0, 5))
      }

      // Daily closing
      if (closingRes.status === 'fulfilled') {
        setClosingPreview(closingRes.value)
      }
    } catch (err) {
      console.error('Failed to load salesman dashboard data:', err)
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    loadSalesmanData()
  }, [loadSalesmanData])

  const handleRefresh = () => {
    setRefreshing(true)
    loadSalesmanData()
  }

  return (
    <div className="max-w-4xl mx-auto space-y-4 sm:space-y-6 pb-20 md:pb-6">
      {/* Salesman Welcome Header */}
      <div className="bg-gradient-to-r from-emerald-900 via-slate-900 to-slate-950 rounded-2xl p-4 sm:p-6 text-white shadow-sm border border-emerald-900/30">
        <div className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <span className="inline-flex items-center gap-1 bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full">
                <Sparkles size={10} /> Active Route
              </span>
              <span className="text-xs text-slate-300 hidden sm:inline">Dubai & Northern Emirates</span>
            </div>
            <h2 className="text-lg sm:text-2xl font-bold truncate">
              {user?.first_name ? `Welcome, ${user.first_name}` : 'Sales Route Dashboard'} 👋
            </h2>
            <p className="text-xs text-slate-300 mt-0.5">
              Egg van distribution & instant customer invoicing
            </p>
          </div>

          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="flex items-center justify-center w-9 h-9 rounded-xl bg-white/10 hover:bg-white/20 text-white transition cursor-pointer shrink-0"
            title="Refresh dashboard"
          >
            <RefreshCw size={16} className={refreshing ? 'animate-spin' : ''} />
          </button>
        </div>

        {/* Quick status bar */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mt-4 pt-3 border-t border-white/10 text-xs">
          <div>
            <span className="text-slate-400 block text-[10px] uppercase font-semibold">Van Stock</span>
            <span className="text-sm font-bold text-white">
              {loading ? '...' : `${vanStock.trays.toLocaleString()} Trays`}
            </span>
          </div>
          <div>
            <span className="text-slate-400 block text-[10px] uppercase font-semibold">Open Orders</span>
            <span className="text-sm font-bold text-white">
              {loading ? '...' : `${openOrdersCount} Pending`}
            </span>
          </div>
          <div>
            <span className="text-slate-400 block text-[10px] uppercase font-semibold">Today Collected</span>
            <span className="text-sm font-bold text-emerald-400">
              {loading ? '...' : `AED ${collectionsToday.toFixed(2)}`}
            </span>
          </div>
          <div>
            <span className="text-slate-400 block text-[10px] uppercase font-semibold">Daily Closing</span>
            <span className="text-sm font-bold text-amber-300">
              {closingPreview?.status_display || 'Ready'}
            </span>
          </div>
        </div>
      </div>

      {/* Primary Mobile Quick Actions — Large Touch Targets (Minimum 56px height) */}
      <section>
        <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2.5 px-0.5">
          Priority Actions
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {/* Direct OTC Van Sale (Most frequent action) */}
          <Link
            to="/direct-sales"
            className="flex items-center gap-3.5 p-4 rounded-2xl bg-gradient-to-r from-emerald-600 to-green-600 text-white shadow-md shadow-green-600/20 hover:from-emerald-700 hover:to-green-700 active:scale-[0.98] transition-all"
          >
            <div className="flex items-center justify-center w-12 h-12 rounded-xl bg-white/20 text-white shrink-0">
              <Receipt size={24} />
            </div>
            <div className="min-w-0 flex-1">
              <span className="text-xs font-bold uppercase tracking-wider text-green-100 block">
                Instant Van Sale
              </span>
              <p className="text-base font-bold leading-tight">Direct OTC Sale</p>
              <p className="text-xs text-green-100 truncate mt-0.5">
                Sell van crates with instant VAT invoice
              </p>
            </div>
            <ChevronRight size={20} className="text-green-200 shrink-0" />
          </Link>

          {/* New Sales Order */}
          <Link
            to="/orders/new"
            className="flex items-center gap-3.5 p-4 rounded-2xl bg-white border border-slate-200 shadow-sm hover:border-blue-300 hover:shadow-md active:scale-[0.98] transition-all"
          >
            <div className="flex items-center justify-center w-12 h-12 rounded-xl bg-blue-50 text-blue-600 shrink-0">
              <Plus size={24} />
            </div>
            <div className="min-w-0 flex-1">
              <span className="text-xs font-bold uppercase tracking-wider text-blue-600 block">
                Pre-Orders
              </span>
              <p className="text-base font-bold text-slate-900 leading-tight">Create Sales Order</p>
              <p className="text-xs text-slate-500 truncate mt-0.5">
                Book delivery order for assigned customer
              </p>
            </div>
            <ChevronRight size={20} className="text-slate-300 shrink-0" />
          </Link>
        </div>
      </section>

      {/* Grid of secondary actions */}
      <section className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
        <Link
          to="/deliveries"
          className="flex flex-col p-3.5 rounded-xl bg-white border border-slate-200 hover:border-slate-300 shadow-sm active:bg-slate-50 transition"
        >
          <div className="flex items-center justify-between mb-2">
            <div className="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
              <Truck size={17} />
            </div>
            <span className="text-xs font-bold text-slate-700">{deliveriesCount}</span>
          </div>
          <span className="text-xs font-bold text-slate-900">My Deliveries</span>
          <span className="text-[11px] text-slate-400 mt-0.5">Route fulfillment</span>
        </Link>

        <Link
          to="/salesman-stock"
          className="flex flex-col p-3.5 rounded-xl bg-white border border-slate-200 hover:border-slate-300 shadow-sm active:bg-slate-50 transition"
        >
          <div className="flex items-center justify-between mb-2">
            <div className="w-8 h-8 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center">
              <Package size={17} />
            </div>
            <span className="text-xs font-bold text-slate-700">{vanStock.trays}</span>
          </div>
          <span className="text-xs font-bold text-slate-900">Van Inventory</span>
          <span className="text-[11px] text-slate-400 mt-0.5">Crates & Trays</span>
        </Link>

        <Link
          to="/payments"
          className="flex flex-col p-3.5 rounded-xl bg-white border border-slate-200 hover:border-slate-300 shadow-sm active:bg-slate-50 transition"
        >
          <div className="flex items-center justify-between mb-2">
            <div className="w-8 h-8 rounded-lg bg-teal-50 text-teal-600 flex items-center justify-center">
              <DollarSign size={17} />
            </div>
            <span className="text-xs font-bold text-teal-600">AED</span>
          </div>
          <span className="text-xs font-bold text-slate-900">My Collections</span>
          <span className="text-[11px] text-slate-400 mt-0.5">Record payments</span>
        </Link>

        <Link
          to="/daily-closings"
          className="flex flex-col p-3.5 rounded-xl bg-white border border-slate-200 hover:border-slate-300 shadow-sm active:bg-slate-50 transition"
        >
          <div className="flex items-center justify-between mb-2">
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <FileCheck size={17} />
            </div>
            <span className="text-[10px] font-bold uppercase text-emerald-600">EOD</span>
          </div>
          <span className="text-xs font-bold text-slate-900">Daily Closing</span>
          <span className="text-[11px] text-slate-400 mt-0.5">Reconciliation</span>
        </Link>
      </section>

      {/* Current Van Inventory Summary Card */}
      <section className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
        <div className="flex items-center justify-between mb-3 border-b border-slate-100 pb-2.5">
          <div className="flex items-center gap-2">
            <Package size={18} className="text-green-600" />
            <h3 className="text-sm font-bold text-slate-900">Current Van Stock On Hand</h3>
          </div>
          <Link
            to="/salesman-stock"
            className="text-xs font-semibold text-green-700 hover:text-green-800 inline-flex items-center gap-1"
          >
            Details <ChevronRight size={14} />
          </Link>
        </div>

        {loading ? (
          <div className="py-6 flex items-center justify-center text-slate-400 text-xs">
            <Loader2 size={16} className="animate-spin mr-2" /> Loading van inventory...
          </div>
        ) : vanStock.items.length === 0 ? (
          <div className="py-6 text-center text-slate-400 text-xs">
            No stock currently allocated to this van. Request an allocation from Central Warehouse.
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {vanStock.items.map((item) => (
              <div key={item.product_id} className="py-2.5 flex items-center justify-between text-xs">
                <div>
                  <p className="font-semibold text-slate-800">{item.product_name}</p>
                  <p className="text-[11px] text-slate-400">
                    {item.egg_type_display} · {item.size_display}
                  </p>
                </div>
                <div className="text-right">
                  <p className="font-bold text-slate-900">{item.trays} Trays</p>
                  <p className="text-[10px] text-slate-400">({item.balance_eggs} eggs)</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Assigned Route Customers Quick Contacts */}
      <section className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
        <div className="flex items-center justify-between mb-3 border-b border-slate-100 pb-2.5">
          <div className="flex items-center gap-2">
            <Users size={18} className="text-blue-600" />
            <h3 className="text-sm font-bold text-slate-900">My Route Customers</h3>
          </div>
          <Link
            to="/customers"
            className="text-xs font-semibold text-blue-700 hover:text-blue-800 inline-flex items-center gap-1"
          >
            All Customers <ChevronRight size={14} />
          </Link>
        </div>

        {loading ? (
          <div className="py-6 flex items-center justify-center text-slate-400 text-xs">
            <Loader2 size={16} className="animate-spin mr-2" /> Loading route customers...
          </div>
        ) : assignedCustomers.length === 0 ? (
          <div className="py-6 text-center text-slate-400 text-xs">
            No customers assigned to your route yet.
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {assignedCustomers.map((cust) => (
              <div key={cust.id} className="py-2.5 flex items-center justify-between gap-3 text-xs">
                <div className="min-w-0 flex-1">
                  <p className="font-semibold text-slate-800 truncate">{cust.name}</p>
                  <p className="text-[11px] text-slate-400 truncate">
                    {cust.area || 'Dubai'} {cust.contact_person ? `· ${cust.contact_person}` : ''}
                  </p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {cust.phone && (
                    <a
                      href={`tel:${cust.phone}`}
                      className="p-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 transition"
                      title="Call customer"
                    >
                      <Phone size={14} />
                    </a>
                  )}
                  <Link
                    to="/direct-sales"
                    state={{ customerId: cust.id }}
                    className="px-2.5 py-1.5 rounded-lg bg-green-50 hover:bg-green-100 text-green-700 font-semibold text-xs transition"
                  >
                    Sell
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
