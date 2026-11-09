/**
 * Sales Dashboard Overview — Day 5.
 *
 * Displays:
 *  - Key sales KPIs (sales today, this month, tax collected, pending approvals)
 *  - Quick shortcuts to Order Creation, Direct Van Sales, Deliveries, and Invoices
 *  - Real-time orders breakdown by status
 *  - Recent sales orders list
 */
import { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router-dom'
import { salesApi } from '../api/sales'
import { useAuth } from '../context/AuthContext'
import {
  ShoppingCart,
  Truck,
  FileText,
  Clock,
  CheckCircle2,
  TrendingUp,
  RefreshCw,
  PlusCircle,
  Zap,
  ArrowRight,
  Loader2,
  AlertCircle,
  DollarSign,
} from 'lucide-react'

export default function SalesDashboardPage() {
  const { isOwner, isManager, isSalesman } = useAuth()
  const [summary, setSummary] = useState(null)
  const [recentOrders, setRecentOrders] = useState([])
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')

  const loadData = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const [sumData, ordersData] = await Promise.all([
        salesApi.getSalesSummary(),
        salesApi.getOrders({ page_size: 6 }),
      ])
      setSummary(sumData)
      const list = Array.isArray(ordersData) ? ordersData : ordersData.results || []
      setRecentOrders(list.slice(0, 6))
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load sales dashboard.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadData()
  }, [loadData])

  const getStatusBadge = (status) => {
    switch (status) {
      case 'PENDING':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-amber-100 text-amber-800">Pending</span>
      case 'APPROVED':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-blue-100 text-blue-800">Approved</span>
      case 'PREPARING':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-purple-100 text-purple-800">Preparing</span>
      case 'READY_FOR_DELIVERY':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-indigo-100 text-indigo-800">Ready</span>
      case 'PARTIALLY_DELIVERED':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-teal-100 text-teal-800">Partial</span>
      case 'DELIVERED':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-green-100 text-green-800">Delivered</span>
      case 'CANCELLED':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-red-100 text-red-800">Cancelled</span>
      default:
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-slate-100 text-slate-700">{status}</span>
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2.5">
            <ShoppingCart className="text-emerald-600" size={28} />
            Sales & Orders Hub
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Order lifecycle, instant van dispatch, physical deliveries, and UAE VAT invoices.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={loadData}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-50 transition shadow-sm"
          >
            <RefreshCw size={15} className={loading ? 'animate-spin' : ''} />
            Refresh
          </button>
          {(isOwner || isManager || isSalesman) && (
            <>
              <Link
                to="/direct-sales"
                className="inline-flex items-center gap-1.5 px-3.5 py-2 text-sm font-semibold text-white bg-amber-600 rounded-lg hover:bg-amber-700 transition shadow-sm"
              >
                <Zap size={16} />
                Direct Van Sale
              </Link>
              <Link
                to="/orders/new"
                className="inline-flex items-center gap-1.5 px-3.5 py-2 text-sm font-semibold text-white bg-emerald-600 rounded-lg hover:bg-emerald-700 transition shadow-sm"
              >
                <PlusCircle size={16} />
                Create Order
              </Link>
            </>
          )}
        </div>
      </div>

      {errorMessage && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 text-red-700 text-sm">
          <AlertCircle size={20} className="shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Sales Today</span>
            <div className="w-9 h-9 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <DollarSign size={20} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            AED {loading ? '...' : (summary?.sales_today || 0).toLocaleString(undefined, { minimumFractionDigits: 2 })}
          </div>
          <p className="text-xs text-slate-400 mt-1">Invoiced commercial sales</p>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Sales This Month</span>
            <div className="w-9 h-9 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <TrendingUp size={20} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            AED {loading ? '...' : (summary?.sales_this_month || 0).toLocaleString(undefined, { minimumFractionDigits: 2 })}
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Total Tax (5%): AED {(summary?.total_tax_collected || 0).toFixed(2)}
          </p>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Pending Orders</span>
            <div className="w-9 h-9 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
              <Clock size={20} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {loading ? '...' : summary?.pending_orders || 0}
          </div>
          <p className="text-xs text-slate-400 mt-1">
            {summary?.approved_orders || 0} approved, {summary?.preparing_orders || 0} preparing
          </p>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Delivered & Invoiced</span>
            <div className="w-9 h-9 rounded-lg bg-teal-50 text-teal-600 flex items-center justify-center">
              <CheckCircle2 size={20} />
            </div>
          </div>
          <div className="text-2xl font-bold text-slate-900">
            {loading ? '...' : summary?.delivered_orders || 0}
          </div>
          <p className="text-xs text-slate-400 mt-1">
            {summary?.direct_sales_count || 0} van spot sales
          </p>
        </div>
      </div>

      {/* Quick Navigation Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Link
          to="/orders"
          className="p-4 bg-white rounded-xl border border-slate-200 hover:border-emerald-300 hover:shadow-md transition group flex items-center justify-between"
        >
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center group-hover:scale-105 transition">
              <ShoppingCart size={22} />
            </div>
            <div>
              <div className="text-sm font-semibold text-slate-800">Order Management</div>
              <div className="text-xs text-slate-500">Approve, prepare & deliver</div>
            </div>
          </div>
          <ArrowRight size={18} className="text-slate-400 group-hover:text-emerald-600 transition" />
        </Link>

        <Link
          to="/direct-sales"
          className="p-4 bg-white rounded-xl border border-slate-200 hover:border-amber-300 hover:shadow-md transition group flex items-center justify-between"
        >
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center group-hover:scale-105 transition">
              <Zap size={22} />
            </div>
            <div>
              <div className="text-sm font-semibold text-slate-800">Direct Van Sales</div>
              <div className="text-xs text-slate-500">On-the-spot spot delivery</div>
            </div>
          </div>
          <ArrowRight size={18} className="text-slate-400 group-hover:text-amber-600 transition" />
        </Link>

        <Link
          to="/deliveries"
          className="p-4 bg-white rounded-xl border border-slate-200 hover:border-blue-300 hover:shadow-md transition group flex items-center justify-between"
        >
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center group-hover:scale-105 transition">
              <Truck size={22} />
            </div>
            <div>
              <div className="text-sm font-semibold text-slate-800">Delivery Slips</div>
              <div className="text-xs text-slate-500">Dispatch & tracking logs</div>
            </div>
          </div>
          <ArrowRight size={18} className="text-slate-400 group-hover:text-blue-600 transition" />
        </Link>

        <Link
          to="/invoices"
          className="p-4 bg-white rounded-xl border border-slate-200 hover:border-purple-300 hover:shadow-md transition group flex items-center justify-between"
        >
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center group-hover:scale-105 transition">
              <FileText size={22} />
            </div>
            <div>
              <div className="text-sm font-semibold text-slate-800">VAT Tax Invoices</div>
              <div className="text-xs text-slate-500">PDF prints & records</div>
            </div>
          </div>
          <ArrowRight size={18} className="text-slate-400 group-hover:text-purple-600 transition" />
        </Link>
      </div>

      {/* Recent Orders Section */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-5 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-800">Recent Sales Activity</h2>
            <p className="text-xs text-slate-500 mt-0.5">Most recent orders placed across customer accounts</p>
          </div>
          <Link
            to="/orders"
            className="text-xs font-medium text-emerald-600 hover:text-emerald-700 flex items-center gap-1"
          >
            View all orders
            <ArrowRight size={14} />
          </Link>
        </div>

        {loading ? (
          <div className="p-8 text-center text-slate-400 flex flex-col items-center justify-center gap-2">
            <Loader2 className="animate-spin text-emerald-600" size={24} />
            <span className="text-xs">Loading orders...</span>
          </div>
        ) : recentOrders.length === 0 ? (
          <div className="p-8 text-center text-slate-400 text-sm">
            No orders found. Create your first sales order or direct sale above.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50 text-slate-700 text-xs uppercase font-semibold border-b border-slate-100">
                <tr>
                  <th className="px-5 py-3">Order Number</th>
                  <th className="px-5 py-3">Customer</th>
                  <th className="px-5 py-3">Salesman</th>
                  <th className="px-5 py-3">Type</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Total Amount</th>
                  <th className="px-5 py-3 text-right">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {recentOrders.map((order) => (
                  <tr key={order.id} className="hover:bg-slate-50 transition">
                    <td className="px-5 py-3.5 font-medium text-slate-900">
                      <Link to={`/orders?search=${order.order_number}`} className="text-emerald-700 hover:underline">
                        {order.order_number}
                      </Link>
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="font-medium text-slate-800">{order.customer_name}</div>
                      <div className="text-xs text-slate-400">{order.customer_area || 'Dubai'}</div>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600">
                      {order.salesman_name || order.salesman_email || '—'}
                    </td>
                    <td className="px-5 py-3.5 text-xs">
                      {order.sales_type === 'DIRECT_SALE' ? (
                        <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-amber-100 text-amber-800">
                          Direct Van
                        </span>
                      ) : (
                        <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-slate-100 text-slate-700">
                          Order Based
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-3.5">{getStatusBadge(order.status)}</td>
                    <td className="px-5 py-3.5 text-right font-semibold text-slate-900">
                      AED {parseFloat(order.total_amount).toFixed(2)}
                    </td>
                    <td className="px-5 py-3.5 text-right text-xs text-slate-400">
                      {new Date(order.created_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
