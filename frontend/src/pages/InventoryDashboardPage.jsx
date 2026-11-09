/**
 * Inventory Dashboard Page for Jadeed Al Jazeera CRM — Day 4.
 *
 * Shows:
 *  - High-level KPIs: Total sellable stock, Warehouse stock, Salesman van stock, Damaged quarantine stock
 *  - Low-stock warning banner and reorder indicators
 *  - Product-level stock summary with base egg count, trays, and cartons
 *  - Direct shortcuts to receive stock, transfer to van, and log returns/damage
 */
import { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router-dom'
import { inventoryApi } from '../api/inventory'
import { useAuth } from '../context/AuthContext'
import {
  Boxes,
  Warehouse,
  Truck,
  AlertTriangle,
  ShieldAlert,
  ArrowRight,
  RefreshCw,
  PlusCircle,
  ArrowLeftRight,
  Egg,
  TrendingDown,
  Loader2,
  AlertCircle,
  RotateCcw,
} from 'lucide-react'

export default function InventoryDashboardPage() {
  const { isOwner, isManager, isWarehouse } = useAuth()
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')

  const loadSummary = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const data = await inventoryApi.getInventorySummary()
      setSummary(data)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load inventory summary metrics.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadSummary()
  }, [loadSummary])

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2.5">
            <Boxes className="text-green-600" size={28} />
            Inventory & Stock Management
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Traceable double-entry stock ledger, warehouse balances, and mobile van distribution.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={loadSummary}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-600 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors shadow-sm"
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            Refresh Balances
          </button>
        </div>
      </div>

      {/* Error alert */}
      {errorMessage && (
        <div className="flex items-center gap-3 p-4 bg-red-50 border border-red-200 text-red-700 rounded-xl text-sm">
          <AlertCircle size={18} className="shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Low-stock Warning Banner */}
      {summary?.low_stock_count > 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-sm">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-amber-100 text-amber-700 flex items-center justify-center shrink-0">
              <AlertTriangle size={20} />
            </div>
            <div>
              <p className="text-sm font-bold text-amber-900">
                Low Stock Alert: {summary.low_stock_count} {summary.low_stock_count === 1 ? 'Product' : 'Products'} Below Threshold
              </p>
              <p className="text-xs text-amber-700 mt-0.5">
                Sellable inventory is under 10 Cartons (3,600 eggs). Procurement or farm replenishment advised.
              </p>
            </div>
          </div>
          <Link
            to="/warehouse"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold rounded-lg transition-colors shrink-0 shadow-sm"
          >
            Receive Stock
            <ArrowRight size={14} />
          </Link>
        </div>
      )}

      {/* Top Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Total Sellable Stock */}
        <div className="bg-white rounded-xl border border-slate-100 p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Total Sellable Stock</span>
            <div className="w-9 h-9 rounded-lg bg-green-50 text-green-600 flex items-center justify-center">
              <Egg size={18} />
            </div>
          </div>
          <p className="text-2xl font-bold text-slate-800 mt-2">
            {loading ? <Loader2 size={24} className="animate-spin text-slate-300" /> : `${summary?.total_sellable_stock_eggs?.toLocaleString() || 0} Eggs`}
          </p>
          <div className="flex items-center gap-2 mt-1 text-xs text-slate-500">
            <span className="font-medium text-green-700">{summary?.total_sellable_cartons || 0} Cartons</span>
            <span>•</span>
            <span>{summary?.total_sellable_trays || 0} Trays</span>
          </div>
        </div>

        {/* Warehouse Depots */}
        <div className="bg-white rounded-xl border border-slate-100 p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Warehouse Depots</span>
            <div className="w-9 h-9 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <Warehouse size={18} />
            </div>
          </div>
          <p className="text-2xl font-bold text-slate-800 mt-2">
            {loading ? <Loader2 size={24} className="animate-spin text-slate-300" /> : `${summary?.total_warehouse_stock_eggs?.toLocaleString() || 0} Eggs`}
          </p>
          <p className="text-xs text-slate-400 mt-1">Central Al Aweer & Sharjah Stores</p>
        </div>

        {/* Salesman Van Stock */}
        <div className="bg-white rounded-xl border border-slate-100 p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Mobile Van Stock</span>
            <div className="w-9 h-9 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
              <Truck size={18} />
            </div>
          </div>
          <p className="text-2xl font-bold text-slate-800 mt-2">
            {loading ? <Loader2 size={24} className="animate-spin text-slate-300" /> : `${summary?.total_salesman_stock_eggs?.toLocaleString() || 0} Eggs`}
          </p>
          <p className="text-xs text-slate-400 mt-1">Dispatched for daily distribution</p>
        </div>

        {/* Damaged Quarantine */}
        <div className="bg-white rounded-xl border border-slate-100 p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Damaged / Quarantine</span>
            <div className="w-9 h-9 rounded-lg bg-red-50 text-red-600 flex items-center justify-center">
              <ShieldAlert size={18} />
            </div>
          </div>
          <p className="text-2xl font-bold text-red-700 mt-2">
            {loading ? <Loader2 size={24} className="animate-spin text-slate-300" /> : `${summary?.total_damaged_stock_eggs?.toLocaleString() || 0} Eggs`}
          </p>
          <p className="text-xs text-slate-400 mt-1">Strictly excluded from sellable stock</p>
        </div>
      </div>

      {/* Quick Action Navigation Tiles */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {(isOwner || isManager || isWarehouse) && (
          <Link
            to="/warehouse"
            className="group flex items-center gap-3 p-4 bg-white border border-slate-100 rounded-xl shadow-sm hover:border-green-300 hover:shadow-md transition-all"
          >
            <div className="w-10 h-10 rounded-lg bg-green-50 text-green-700 flex items-center justify-center shrink-0">
              <PlusCircle size={20} />
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold text-slate-800 group-hover:text-green-700 transition-colors">
                Receive Stock
              </p>
              <p className="text-xs text-slate-400 truncate">Intake shipment from farms</p>
            </div>
            <ArrowRight size={16} className="text-slate-300 group-hover:text-green-600 transition-colors" />
          </Link>
        )}

        {(isOwner || isManager || isWarehouse) && (
          <Link
            to="/salesman-stock"
            className="group flex items-center gap-3 p-4 bg-white border border-slate-100 rounded-xl shadow-sm hover:border-blue-300 hover:shadow-md transition-all"
          >
            <div className="w-10 h-10 rounded-lg bg-blue-50 text-blue-700 flex items-center justify-center shrink-0">
              <ArrowLeftRight size={20} />
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold text-slate-800 group-hover:text-blue-700 transition-colors">
                Issue to Salesman
              </p>
              <p className="text-xs text-slate-400 truncate">Allocate egg cartons to van</p>
            </div>
            <ArrowRight size={16} className="text-slate-300 group-hover:text-blue-600 transition-colors" />
          </Link>
        )}

        <Link
          to="/returns-damage"
          className="group flex items-center gap-3 p-4 bg-white border border-slate-100 rounded-xl shadow-sm hover:border-amber-300 hover:shadow-md transition-all"
        >
          <div className="w-10 h-10 rounded-lg bg-amber-50 text-amber-700 flex items-center justify-center shrink-0">
            <RotateCcw size={20} />
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold text-slate-800 group-hover:text-amber-700 transition-colors">
              Returns & Damage
            </p>
            <p className="text-xs text-slate-400 truncate">Log returns & write off breakages</p>
          </div>
          <ArrowRight size={16} className="text-slate-300 group-hover:text-amber-600 transition-colors" />
        </Link>

        <Link
          to="/movements"
          className="group flex items-center gap-3 p-4 bg-white border border-slate-100 rounded-xl shadow-sm hover:border-purple-300 hover:shadow-md transition-all"
        >
          <div className="w-10 h-10 rounded-lg bg-purple-50 text-purple-700 flex items-center justify-center shrink-0">
            <Boxes size={20} />
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold text-slate-800 group-hover:text-purple-700 transition-colors">
              Movement Ledger
            </p>
            <p className="text-xs text-slate-400 truncate">Audit trail of all egg moves</p>
          </div>
          <ArrowRight size={16} className="text-slate-300 group-hover:text-purple-600 transition-colors" />
        </Link>
      </div>

      {/* Product-wise Stock Summary Table */}
      <div className="bg-white rounded-xl border border-slate-100 shadow-sm overflow-hidden">
        <div className="p-4 sm:p-5 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h3 className="text-base font-semibold text-slate-800">Product-Wise Stock Balances</h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Live balances derived directly from the double-entry movement ledger.
            </p>
          </div>
        </div>

        {loading ? (
          <div className="p-12 text-center text-slate-400">
            <Loader2 size={32} className="animate-spin mx-auto text-green-600 mb-2" />
            <p className="text-sm">Calculating stock ledger balances…</p>
          </div>
        ) : summary?.product_summaries?.length === 0 ? (
          <div className="p-12 text-center text-slate-400">
            <Egg size={36} className="mx-auto text-slate-300 mb-2" />
            <p className="text-sm">No products found in the catalog.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50/75 text-xs uppercase font-semibold text-slate-500 border-b border-slate-100">
                <tr>
                  <th className="px-5 py-3.5">Product</th>
                  <th className="px-4 py-3.5">Egg Type & Size</th>
                  <th className="px-4 py-3.5 text-right">Warehouse</th>
                  <th className="px-4 py-3.5 text-right">Van Stock</th>
                  <th className="px-4 py-3.5 text-right">Damaged</th>
                  <th className="px-4 py-3.5 text-right">Total Sellable</th>
                  <th className="px-5 py-3.5 text-center">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-normal">
                {summary?.product_summaries?.map((item) => (
                  <tr key={item.product_id} className="hover:bg-slate-50/50 transition-colors">
                    <td className="px-5 py-3.5">
                      <div className="font-semibold text-slate-800">{item.product_name}</div>
                      <div className="text-xs text-slate-400">{item.product_code}</div>
                    </td>
                    <td className="px-4 py-3.5">
                      <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-slate-100 text-slate-700">
                        {item.egg_type_display} • {item.size_display}
                      </span>
                    </td>
                    <td className="px-4 py-3.5 text-right font-medium text-slate-700">
                      {item.warehouse_stock_eggs.toLocaleString()} eggs
                    </td>
                    <td className="px-4 py-3.5 text-right font-medium text-slate-700">
                      {item.salesman_stock_eggs.toLocaleString()} eggs
                    </td>
                    <td className="px-4 py-3.5 text-right font-medium text-red-600">
                      {item.damaged_stock_eggs > 0 ? `${item.damaged_stock_eggs.toLocaleString()} eggs` : '—'}
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <div className="font-bold text-slate-900">
                        {item.sellable_stock_eggs.toLocaleString()} eggs
                      </div>
                      <div className="text-xs text-slate-400">
                        {item.sellable_cartons} Cartons ({item.sellable_trays} Trays)
                      </div>
                    </td>
                    <td className="px-5 py-3.5 text-center">
                      {item.is_low_stock ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200">
                          <TrendingDown size={12} />
                          Low Stock
                        </span>
                      ) : (
                        <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-green-50 text-green-700 border border-green-200">
                          Adequate
                        </span>
                      )}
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
