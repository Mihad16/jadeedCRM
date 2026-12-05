/**
 * Stock Movement Ledger History Page for Jadeed Al Jazeera CRM — Day 4.
 *
 * Implements:
 *  - Complete immutable double-entry movement ledger
 *  - Search by reference number, product, batch, or notes
 *  - Filters by movement type, date range, and product
 *  - Role-scoped view (salesmen only see their van stock movements)
 *  - Pagination controls
 */
import { useState, useEffect, useCallback } from 'react'
import { inventoryApi } from '../api/inventory'
import { productApi } from '../api/products'
import { useAuth } from '../context/AuthContext'
import {
  Boxes,
  Search,
  RefreshCw,
  Loader2,
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  ArrowRight,
  RotateCcw,
} from 'lucide-react'

const MOVEMENT_TYPE_BADGES = {
  RECEIPT: { label: 'Receipt (Intake)', class: 'bg-green-50 text-green-700 border-green-200' },
  PRODUCTION_OUTPUT: { label: 'Production Output', class: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  TRANSFER: { label: 'Transfer to Van', class: 'bg-blue-50 text-blue-700 border-blue-200' },
  RETURN: { label: 'Return to Depot', class: 'bg-amber-50 text-amber-700 border-amber-200' },
  DAMAGE: { label: 'Damage Quarantine', class: 'bg-red-50 text-red-700 border-red-200' },
  ADJUSTMENT: { label: 'Audit Adjustment', class: 'bg-purple-50 text-purple-700 border-purple-200' },
  SALE: { label: 'Sales Outbound', class: 'bg-slate-100 text-slate-700 border-slate-200' },
  REVERSAL: { label: 'Cancellation Reversal', class: 'bg-rose-50 text-rose-700 border-rose-200' },
}

export default function StockMovementsPage() {
  const { isOwner, isManager } = useAuth()
  const canReverse = isOwner || isManager
  const [movements, setMovements] = useState([])
  const [products, setProducts] = useState([])
  const [totalCount, setTotalCount] = useState(0)
  const [page, setPage] = useState(1)
  const pageSize = 20

  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')

  // Filters
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedProduct, setSelectedProduct] = useState('')
  const [selectedType, setSelectedType] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')

  // Load products list for filter dropdown
  useEffect(() => {
    productApi.getProducts({ is_active: true }).then(setProducts).catch(() => {})
  }, [])

  // Load movements
  const loadMovements = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const params = {
        page,
        page_size: pageSize,
      }
      if (searchTerm.trim()) params.search = searchTerm.trim()
      if (selectedProduct) params.product = selectedProduct
      if (selectedType) params.movement_type = selectedType
      if (dateFrom) params.date_from = dateFrom
      if (dateTo) params.date_to = dateTo

      const data = await inventoryApi.getMovements(params)
      if (data.results) {
        setMovements(data.results)
        setTotalCount(data.count)
      } else {
        setMovements(data)
        setTotalCount(data.length)
      }
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load stock movements ledger.')
    } finally {
      setLoading(false)
    }
  }, [page, searchTerm, selectedProduct, selectedType, dateFrom, dateTo])

  useEffect(() => {
    loadMovements()
  }, [loadMovements])

  const totalPages = Math.ceil(totalCount / pageSize) || 1

  const handleResetFilters = () => {
    setSearchTerm('')
    setSelectedProduct('')
    setSelectedType('')
    setDateFrom('')
    setDateTo('')
    setPage(1)
  }

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2.5">
            <Boxes className="text-green-600" size={28} />
            Stock Movement Ledger
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Complete, immutable audit trail of every egg intake, transfer, return, and damage quarantine.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={loadMovements}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 shadow-sm transition-colors"
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            Refresh
          </button>
        </div>
      </div>

      {/* Notifications */}
      {errorMessage && (
        <div className="flex items-center gap-3 p-4 bg-red-50 border border-red-200 text-red-700 rounded-xl text-sm">
          <AlertCircle size={18} className="shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Filter and Search Bar */}
      <div className="bg-white rounded-xl border border-slate-100 p-4 shadow-sm space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {/* Search */}
          <div className="relative lg:col-span-2">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Search reference, batch, or notes…"
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value)
                setPage(1)
              }}
              className="w-full pl-9 pr-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
            />
          </div>

          {/* Product Filter */}
          <div>
            <select
              value={selectedProduct}
              onChange={(e) => {
                setSelectedProduct(e.target.value)
                setPage(1)
              }}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
            >
              <option value="">All Products</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>

          {/* Movement Type Filter */}
          <div>
            <select
              value={selectedType}
              onChange={(e) => {
                setSelectedType(e.target.value)
                setPage(1)
              }}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
            >
              <option value="">All Movement Types</option>
              <option value="RECEIPT">Receipt (Intake)</option>
              <option value="PRODUCTION_OUTPUT">Production Output</option>
              <option value="TRANSFER">Transfer to Salesman</option>
              <option value="RETURN">Salesman Return</option>
              <option value="DAMAGE">Damaged / Breakage</option>
              <option value="ADJUSTMENT">Audit Adjustment</option>
              <option value="SALE">Sales Outbound</option>
              <option value="REVERSAL">Cancellation Reversal</option>
            </select>
          </div>

          {/* Date range from */}
          <div>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value)
                setPage(1)
              }}
              placeholder="From Date"
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
            />
          </div>
        </div>

        {(searchTerm || selectedProduct || selectedType || dateFrom || dateTo) && (
          <div className="flex items-center justify-end pt-1">
            <button
              onClick={handleResetFilters}
              className="text-xs font-semibold text-slate-500 hover:text-slate-800 transition-colors"
            >
              Clear All Filters
            </button>
          </div>
        )}
      </div>

      {/* Movements Table */}
      <div className="bg-white rounded-xl border border-slate-100 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-400">
            <Loader2 size={32} className="animate-spin mx-auto text-green-600 mb-2" />
            <p className="text-sm">Querying movements ledger…</p>
          </div>
        ) : movements.length === 0 ? (
          <div className="p-12 text-center text-slate-400">
            <Boxes size={40} className="mx-auto text-slate-300 mb-2" />
            <p className="text-sm font-medium text-slate-600">No stock movements found.</p>
            <p className="text-xs text-slate-400 mt-1">Try relaxing search or filter criteria.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50/75 text-xs uppercase font-semibold text-slate-500 border-b border-slate-100">
                <tr>
                  <th className="px-5 py-3.5">Timestamp</th>
                  <th className="px-4 py-3.5">Type</th>
                  <th className="px-4 py-3.5">Product &amp; Batch / Traceability</th>
                  <th className="px-4 py-3.5">Double-Entry Route</th>
                  <th className="px-4 py-3.5 text-right">Entered Qty</th>
                  <th className="px-4 py-3.5 text-right">Base Eggs</th>
                  <th className="px-4 py-3.5">Reference / Notes</th>
                  <th className="px-5 py-3.5">Actor</th>
                  {canReverse && <th className="px-4 py-3.5 text-right">Action</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs">
                {movements.map((m) => {
                  const badge = MOVEMENT_TYPE_BADGES[m.movement_type] || {
                    label: m.movement_type_display,
                    class: 'bg-slate-100 text-slate-700',
                  }
                  const handleReverseRow = async () => {
                    const reason = window.prompt(
                      `Enter reason to reverse movement ${m.reference_number || m.id}:`,
                      ''
                    )
                    if (!reason || !reason.trim()) return
                    try {
                      await inventoryApi.reverseMovement(m.id, { reason: reason.trim() })
                      await loadMovements()
                    } catch (err) {
                      setErrorMessage(
                        err?.response?.data?.detail || 'Cannot reverse this movement.'
                      )
                    }
                  }
                  return (
                    <tr key={m.id} className={`hover:bg-slate-50/50 ${m.is_reversed ? 'opacity-65' : ''}`}>
                      <td className="px-5 py-3.5 font-mono text-slate-500 whitespace-nowrap">
                        {new Date(m.created_at).toLocaleString()}
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <span className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold border ${badge.class}`}>
                          {badge.label}
                        </span>
                        {m.is_reversed && (
                          <span className="ml-1.5 inline-flex items-center px-1.5 py-0.5 rounded bg-slate-200 text-slate-600 text-[10px] font-bold">
                            REVERSED
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="font-semibold text-slate-800">{m.product_name}</div>
                        {m.batch_number && (
                          <div className="text-[11px] text-slate-500 font-mono">
                            Batch: {m.batch_number}
                            {m.origin_supplier_name ? ` • ${m.origin_supplier_name}` : ''}
                            {m.country_of_origin_name ? ` (${m.country_of_origin_name})` : ''}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3.5 text-slate-700">
                        <div className="flex items-center gap-1.5 font-medium">
                          <span className="text-slate-500">{m.source_location_name || 'N/A'}</span>
                          <ArrowRight size={12} className="text-slate-400 shrink-0" />
                          <span className="text-slate-900">{m.destination_location_name || 'N/A'}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3.5 text-right font-medium text-slate-700 whitespace-nowrap">
                        {m.quantity} {m.packaging_unit_name || 'Units'}
                      </td>
                      <td className="px-4 py-3.5 text-right font-bold text-slate-900 whitespace-nowrap">
                        {m.base_quantity.toLocaleString()} eggs
                      </td>
                      <td className="px-4 py-3.5 max-w-xs">
                        {m.reference_number && (
                          <span className="font-mono text-[11px] font-bold text-slate-600 block">
                            {m.reference_number}
                          </span>
                        )}
                        {m.notes && <span className="text-[11px] text-slate-400 truncate block">{m.notes}</span>}
                      </td>
                      <td className="px-5 py-3.5 text-slate-500 whitespace-nowrap">{m.created_by_name}</td>
                      {canReverse && (
                        <td className="px-4 py-3.5 text-right whitespace-nowrap">
                          {!m.is_reversed && m.movement_type !== 'REVERSAL' && (
                            <button
                              type="button"
                              onClick={handleReverseRow}
                              className="inline-flex items-center gap-1 px-2 py-1 text-[11px] font-semibold text-red-700 bg-red-50 hover:bg-red-100 border border-red-200 rounded cursor-pointer"
                            >
                              <RotateCcw size={11} />
                              Reverse
                            </button>
                          )}
                        </td>
                      )}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination Bar */}
        {totalCount > pageSize && (
          <div className="p-4 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
            <div>
              Showing <span className="font-semibold text-slate-800">{(page - 1) * pageSize + 1}</span> to{' '}
              <span className="font-semibold text-slate-800">{Math.min(page * pageSize, totalCount)}</span> of{' '}
              <span className="font-semibold text-slate-800">{totalCount}</span> movements
            </div>
            <div className="flex items-center gap-1.5">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page === 1}
                className="p-1.5 border border-slate-200 rounded hover:bg-slate-50 disabled:opacity-40"
              >
                <ChevronLeft size={14} />
              </button>
              <span className="px-2 font-medium">
                Page {page} of {totalPages}
              </span>
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                className="p-1.5 border border-slate-200 rounded hover:bg-slate-50 disabled:opacity-40"
              >
                <ChevronRight size={14} />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
