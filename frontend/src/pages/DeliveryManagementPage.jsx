/**
 * Delivery Management Page — Day 5.
 *
 * Displays all completed and dispatched delivery slips:
 *  - Delivery number, order reference, customer account, warehouse/salesman
 *  - Line items with actual delivered quantities and converted base egg count
 *  - Traceable audit reference linking directly to StockMovement SALE ledger
 */
import { useState, useEffect, useCallback } from 'react'
import { salesApi } from '../api/sales'
import {
  Truck,
  Search,
  Eye,
  X,
  Loader2,
  AlertCircle,
  CheckCircle2,
  RefreshCw,
} from 'lucide-react'

export default function DeliveryManagementPage() {
  const [deliveries, setDeliveries] = useState([])
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedDelivery, setSelectedDelivery] = useState(null)

  const loadDeliveries = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const params = {}
      if (searchTerm) params.search = searchTerm
      const data = await salesApi.getDeliveries(params)
      const list = Array.isArray(data) ? data : data.results || []
      setDeliveries(list)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load delivery slips.')
    } finally {
      setLoading(false)
    }
  }, [searchTerm])

  useEffect(() => {
    loadDeliveries()
  }, [loadDeliveries])

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2.5">
            <Truck className="text-blue-600" size={28} />
            Delivery Slips & Dispatch Log
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Physical egg distribution records linked to double-entry SALE stock movements.
          </p>
        </div>
        <button
          onClick={loadDeliveries}
          className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-50 transition shadow-sm self-start sm:self-auto"
        >
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      {errorMessage && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 text-red-700 text-sm">
          <AlertCircle size={20} className="shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Search Input */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex items-center gap-3">
        <div className="relative flex-1">
          <Search size={16} className="absolute left-3 top-3 text-slate-400" />
          <input
            type="text"
            placeholder="Search by delivery number (DEL-...), order number, or customer name..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>
      </div>

      {/* Deliveries Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-500 flex flex-col items-center justify-center gap-2">
            <Loader2 className="animate-spin text-blue-600" size={28} />
            <span className="text-sm">Loading delivery records...</span>
          </div>
        ) : deliveries.length === 0 ? (
          <div className="p-12 text-center text-slate-400">
            No delivery slips found. Complete an order delivery or direct sale to view logs.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50 text-slate-700 text-xs uppercase font-semibold border-b border-slate-100">
                <tr>
                  <th className="px-5 py-3.5">Delivery Slip</th>
                  <th className="px-5 py-3.5">Sales Order</th>
                  <th className="px-5 py-3.5">Customer</th>
                  <th className="px-5 py-3.5">Salesman / Driver</th>
                  <th className="px-5 py-3.5">Source Depot</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5 text-right">Dispatch Date</th>
                  <th className="px-5 py-3.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {deliveries.map((del) => (
                  <tr key={del.id} className="hover:bg-slate-50 transition">
                    <td className="px-5 py-4 font-semibold text-slate-900">
                      {del.delivery_number}
                    </td>
                    <td className="px-5 py-4 font-medium text-emerald-700">
                      {del.order_number}
                    </td>
                    <td className="px-5 py-4 font-medium text-slate-800">
                      {del.customer_name}
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-600">
                      {del.salesman_name || '—'}
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-600">
                      {del.warehouse_name || 'Salesman Van'}
                    </td>
                    <td className="px-5 py-4">
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-emerald-100 text-emerald-800">
                        <CheckCircle2 size={12} />
                        {del.status_display || 'Delivered'}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-right text-xs text-slate-500">
                      {del.delivery_date}
                    </td>
                    <td className="px-5 py-4 text-right">
                      <button
                        onClick={() => setSelectedDelivery(del)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded transition"
                      >
                        <Eye size={13} />
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Delivery Inspection Modal */}
      {selectedDelivery && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl max-w-xl w-full p-6 space-y-5 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
                  <Truck size={20} className="text-blue-600" />
                  Delivery Slip: {selectedDelivery.delivery_number}
                </h3>
                <div className="text-xs text-slate-500 mt-0.5">
                  Order Reference: {selectedDelivery.order_number}
                </div>
              </div>
              <button
                onClick={() => setSelectedDelivery(null)}
                className="text-slate-400 hover:text-slate-600 p-1"
              >
                <X size={20} />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 bg-slate-50 rounded-lg">
                <span className="text-slate-400 block mb-0.5">Recipient Customer:</span>
                <span className="font-semibold text-slate-800 text-sm block">
                  {selectedDelivery.customer_name}
                </span>
                <span className="text-slate-500">Date: {selectedDelivery.delivery_date}</span>
              </div>
              <div className="p-3 bg-slate-50 rounded-lg">
                <span className="text-slate-400 block mb-0.5">Dispatched By:</span>
                <span className="font-semibold text-slate-800 text-sm block">
                  {selectedDelivery.delivered_by_name || selectedDelivery.salesman_name}
                </span>
                <span className="text-slate-500">
                  Location: {selectedDelivery.warehouse_name || 'Salesman Van'}
                </span>
              </div>
            </div>

            {/* Delivered items */}
            <div className="space-y-2">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-700">
                Delivered Inventory Lines
              </h4>
              <div className="border border-slate-200 rounded-lg overflow-hidden">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-slate-700 font-semibold border-b border-slate-100">
                    <tr>
                      <th className="px-3 py-2">Product</th>
                      <th className="px-3 py-2 text-center">Packaging Qty</th>
                      <th className="px-3 py-2 text-right">Base Eggs</th>
                      <th className="px-3 py-2 text-right">Movement Reference</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(selectedDelivery.items || []).map((item) => (
                      <tr key={item.id}>
                        <td className="px-3 py-2 font-medium text-slate-800">
                          {item.product_name}
                          <div className="text-[10px] text-slate-400">
                            {item.packaging_unit_name || 'Individual Piece'}
                          </div>
                        </td>
                        <td className="px-3 py-2 text-center font-bold text-slate-900">
                          {item.quantity_delivered}
                        </td>
                        <td className="px-3 py-2 text-right text-emerald-700 font-semibold">
                          {item.base_quantity_delivered?.toLocaleString()} eggs
                        </td>
                        <td className="px-3 py-2 text-right text-slate-400 font-mono text-[11px]">
                          {item.movement_id ? `MV-${item.movement_id.slice(0, 8)}` : 'Recorded'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {selectedDelivery.notes && (
              <div className="text-xs text-slate-500 p-2.5 bg-slate-50 rounded-lg">
                <span className="font-semibold text-slate-700">Dispatch Notes:</span>{' '}
                {selectedDelivery.notes}
              </div>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setSelectedDelivery(null)}
                className="px-4 py-2 text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
