/**
 * Connected Inventory Reports Panel — all 8 traceability reports + CSV downloads.
 */
import { useState, useEffect, useCallback } from 'react'
import { inventoryApi } from '../../api/inventory'
import { Download, Loader2, RefreshCw, Layers, AlertCircle } from 'lucide-react'

const REPORT_TABS = [
  { id: 'supplier-purchases', label: 'Supplier-wise Purchases' },
  { id: 'country-raw-stock', label: 'Country-wise Raw Stock' },
  { id: 'production-consumption', label: 'Raw Eggs Consumed' },
  { id: 'finished-products', label: 'Finished Products Available' },
  { id: 'warehouse-stock', label: 'Warehouse Stock (Batches)' },
  { id: 'van-stock', label: 'Van-wise Stock (Batches)' },
  { id: 'sales-and-remaining', label: 'Sales & Remaining' },
  { id: 'batch-history', label: 'Complete Batch History' },
]

export default function ConnectedInventoryReportsPanel() {
  const [activeReport, setActiveReport] = useState('supplier-purchases')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [batchQuery, setBatchQuery] = useState('')

  const [loading, setLoading] = useState(true)
  const [exporting, setExporting] = useState(false)
  const [error, setError] = useState('')
  const [data, setData] = useState(null)

  const loadReports = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const params = {}
      if (dateFrom) params.date_from = dateFrom
      if (dateTo) params.date_to = dateTo
      if (batchQuery.trim()) params.batch = batchQuery.trim()
      const res = await inventoryApi.getInventoryReports(params)
      setData(res)
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to load connected inventory reports.')
    } finally {
      setLoading(false)
    }
  }, [dateFrom, dateTo, batchQuery])

  useEffect(() => {
    const t = setTimeout(loadReports, 200)
    return () => clearTimeout(t)
  }, [loadReports])

  const handleDownloadCsv = async () => {
    setExporting(true)
    setError('')
    try {
      const params = {}
      if (dateFrom) params.date_from = dateFrom
      if (dateTo) params.date_to = dateTo
      if (batchQuery.trim()) params.batch = batchQuery.trim()
      const blob = await inventoryApi.downloadInventoryReportCsv(activeReport, params)
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `jadeed-${activeReport}.csv`
      document.body.appendChild(a)
      a.click()
      a.remove()
      window.URL.revokeObjectURL(url)
    } catch {
      setError('Failed to export inventory report CSV.')
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
      <div className="p-6 border-b border-gray-200 flex flex-col lg:flex-row lg:items-center justify-between gap-4 bg-slate-50/70">
        <div>
          <h2 className="text-lg font-bold text-gray-900 flex items-center gap-2">
            <Layers className="w-5 h-5 text-emerald-600" />
            Connected Inventory &amp; Batch Traceability Reports
          </h2>
          <p className="text-xs text-gray-500 mt-0.5">
            Supplier purchases, country-wise raw stock, production consumption, warehouse &amp; van batches, sales, and complete movement history.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="px-2.5 py-1.5 text-xs border border-gray-300 rounded-lg bg-white"
            title="From Date"
          />
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="px-2.5 py-1.5 text-xs border border-gray-300 rounded-lg bg-white"
            title="To Date"
          />
          <input
            type="text"
            placeholder="Search batch..."
            value={batchQuery}
            onChange={(e) => setBatchQuery(e.target.value)}
            className="px-2.5 py-1.5 text-xs border border-gray-300 rounded-lg bg-white w-36"
          />
          <button
            type="button"
            onClick={loadReports}
            className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <button
            type="button"
            onClick={handleDownloadCsv}
            disabled={exporting || loading}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg disabled:opacity-50 cursor-pointer"
          >
            {exporting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />}
            Export CSV
          </button>
        </div>
      </div>

      {/* Report Tab Pills */}
      <div className="px-6 py-3 border-b border-gray-200 flex flex-wrap gap-1.5 bg-white">
        {REPORT_TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setActiveReport(t.id)}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
              activeReport === t.id
                ? 'bg-emerald-600 text-white shadow-xs'
                : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {error && (
        <div className="m-4 p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading || !data ? (
        <div className="p-10 text-center text-gray-500 text-xs">
          <Loader2 className="w-6 h-6 animate-spin mx-auto mb-2 text-emerald-600" />
          Generating connected inventory report...
        </div>
      ) : (
        <div className="overflow-x-auto">
          {activeReport === 'supplier-purchases' && (
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-gray-50 border-b border-gray-200 text-gray-600 uppercase font-semibold">
                <tr>
                  <th className="px-4 py-3">Supplier</th>
                  <th className="px-4 py-3">Country</th>
                  <th className="px-4 py-3 text-right">Shipments</th>
                  <th className="px-4 py-3 text-right">Purchased Eggs</th>
                  <th className="px-4 py-3 text-right">Adjustments</th>
                  <th className="px-4 py-3 text-right">Consumed in Production</th>
                  <th className="px-4 py-3 text-right">Remaining Eggs</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {(data.supplier_purchases || []).map((r, idx) => (
                  <tr key={`${r.supplier_id}-${idx}`} className="hover:bg-gray-50">
                    <td className="px-4 py-3 font-semibold text-gray-900">{r.supplier_name} <span className="text-gray-400 font-mono">({r.supplier_code})</span></td>
                    <td className="px-4 py-3 text-gray-700">{r.country_name}</td>
                    <td className="px-4 py-3 text-right">{r.receipt_count}</td>
                    <td className="px-4 py-3 text-right font-medium">{Number(r.received_eggs || 0).toLocaleString()}</td>
                    <td className="px-4 py-3 text-right">{Number(r.adjusted_eggs || 0).toLocaleString()}</td>
                    <td className="px-4 py-3 text-right font-semibold text-blue-700">{Number(r.consumed_eggs || 0).toLocaleString()}</td>
                    <td className="px-4 py-3 text-right font-bold text-emerald-700">{Number(r.remaining_eggs || 0).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {activeReport === 'country-raw-stock' && (
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-gray-50 border-b border-gray-200 text-gray-600 uppercase font-semibold">
                <tr>
                  <th className="px-4 py-3">Country</th>
                  <th className="px-4 py-3 text-right">Suppliers</th>
                  <th className="px-4 py-3 text-right">Shipments</th>
                  <th className="px-4 py-3 text-right">Purchased Eggs</th>
                  <th className="px-4 py-3 text-right">Adjustments</th>
                  <th className="px-4 py-3 text-right">Consumed Eggs</th>
                  <th className="px-4 py-3 text-right">Remaining Eggs</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {(data.country_raw_stock || []).map((r, idx) => (
                  <tr key={`${r.country_id}-${idx}`} className="hover:bg-gray-50">
                    <td className="px-4 py-3 font-semibold text-gray-900">{r.country_name} {r.country_code ? `(${r.country_code})` : ''}</td>
                    <td className="px-4 py-3 text-right">{r.supplier_count ?? 0}</td>
                    <td className="px-4 py-3 text-right">{r.receipt_count}</td>
                    <td className="px-4 py-3 text-right font-medium">{Number(r.received_eggs || 0).toLocaleString()}</td>
                    <td className="px-4 py-3 text-right">{Number(r.adjusted_eggs || 0).toLocaleString()}</td>
                    <td className="px-4 py-3 text-right font-semibold text-blue-700">{Number(r.consumed_eggs || 0).toLocaleString()}</td>
                    <td className="px-4 py-3 text-right font-bold text-emerald-700">{Number(r.remaining_eggs || 0).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {activeReport === 'production-consumption' && (
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-gray-50 border-b border-gray-200 text-gray-600 uppercase font-semibold">
                <tr>
                  <th className="px-4 py-3">Production # &amp; Date</th>
                  <th className="px-4 py-3">Product</th>
                  <th className="px-4 py-3 text-right">Packs Produced</th>
                  <th className="px-4 py-3 text-right">Total Eggs Consumed</th>
                  <th className="px-4 py-3">Source Raw Batches</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {(data.production_consumption || []).map((r) => (
                  <tr key={r.production_id} className="hover:bg-gray-50">
                    <td className="px-4 py-3">
                      <div className="font-mono font-bold text-gray-900">{r.production_number}</div>
                      <div className="text-gray-500">{r.production_date}</div>
                    </td>
                    <td className="px-4 py-3 font-medium text-gray-800">{r.product_name}</td>
                    <td className="px-4 py-3 text-right">{r.quantity_produced} &times; {r.eggs_per_pack}</td>
                    <td className="px-4 py-3 text-right font-bold text-blue-700">{Number(r.total_eggs_required).toLocaleString()}</td>
                    <td className="px-4 py-3 space-y-1">
                      {(r.sources || []).map((s, i) => (
                        <div key={i}>
                          {s.supplier_name} ({s.country_name}) [{s.raw_batch_reference}]: <strong>{Number(s.eggs_consumed).toLocaleString()}</strong> eggs
                        </div>
                      ))}
                    </td>
                    <td className="px-4 py-3 font-semibold">{r.status_display || r.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {activeReport === 'finished-products' && (
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-gray-50 border-b border-gray-200 text-gray-600 uppercase font-semibold">
                <tr>
                  <th className="px-4 py-3">Product</th>
                  <th className="px-4 py-3 text-right">Eggs / Pack</th>
                  <th className="px-4 py-3 text-right">Warehouse Eggs (Packs)</th>
                  <th className="px-4 py-3 text-right">Van Eggs (Packs)</th>
                  <th className="px-4 py-3 text-right">Damaged</th>
                  <th className="px-4 py-3 text-right">Total Sellable Eggs</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {(data.finished_products_available || []).map((r) => (
                  <tr key={r.product_id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 font-semibold text-gray-900">{r.product_name} <span className="text-gray-400 font-mono">({r.product_code})</span></td>
                    <td className="px-4 py-3 text-right">{r.eggs_per_pack}</td>
                    <td className="px-4 py-3 text-right">{Number(r.warehouse_eggs).toLocaleString()} ({r.warehouse_packs})</td>
                    <td className="px-4 py-3 text-right">{Number(r.van_eggs).toLocaleString()} ({r.van_packs})</td>
                    <td className="px-4 py-3 text-right text-red-600">{Number(r.damaged_eggs).toLocaleString()}</td>
                    <td className="px-4 py-3 text-right font-bold text-emerald-700">{Number(r.total_sellable_eggs).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {activeReport === 'warehouse-stock' && (
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-gray-50 border-b border-gray-200 text-gray-600 uppercase font-semibold">
                <tr>
                  <th className="px-4 py-3">Warehouse</th>
                  <th className="px-4 py-3">Product</th>
                  <th className="px-4 py-3">Country</th>
                  <th className="px-4 py-3">Source Supplier</th>
                  <th className="px-4 py-3">Production Batch</th>
                  <th className="px-4 py-3 text-right">Qty Available</th>
                  <th className="px-4 py-3 text-right">Egg Equivalent</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {(data.warehouse_stock || []).map((r, idx) => (
                  <tr key={`${r.warehouse_id}-${r.product_id}-${r.batch_id || idx}`} className="hover:bg-gray-50">
                    <td className="px-4 py-3 text-gray-700">{r.warehouse_name}</td>
                    <td className="px-4 py-3 font-semibold text-gray-900">{r.product_name}</td>
                    <td className="px-4 py-3">{r.country_of_origin_name}</td>
                    <td className="px-4 py-3">{r.origin_supplier_name}</td>
                    <td className="px-4 py-3 font-mono">{r.production_number}</td>
                    <td className="px-4 py-3 text-right font-semibold">{r.quantity_available} packs</td>
                    <td className="px-4 py-3 text-right font-bold text-emerald-700">{Number(r.egg_equivalent).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {activeReport === 'van-stock' && (
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-gray-50 border-b border-gray-200 text-gray-600 uppercase font-semibold">
                <tr>
                  <th className="px-4 py-3">Van / Salesman</th>
                  <th className="px-4 py-3">Product</th>
                  <th className="px-4 py-3">Country</th>
                  <th className="px-4 py-3">Source Supplier</th>
                  <th className="px-4 py-3">Production Batch</th>
                  <th className="px-4 py-3 text-right">Qty Available</th>
                  <th className="px-4 py-3 text-right">Egg Equivalent</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {(data.van_stock || []).map((r, idx) => (
                  <tr key={`${r.salesman_id}-${r.product_id}-${r.batch_id || idx}`} className="hover:bg-gray-50">
                    <td className="px-4 py-3 font-semibold text-gray-900">{r.salesman_name}</td>
                    <td className="px-4 py-3">{r.product_name}</td>
                    <td className="px-4 py-3">{r.country_of_origin_name}</td>
                    <td className="px-4 py-3">{r.origin_supplier_name}</td>
                    <td className="px-4 py-3 font-mono">{r.production_number}</td>
                    <td className="px-4 py-3 text-right font-semibold">{r.quantity_available} packs</td>
                    <td className="px-4 py-3 text-right font-bold text-blue-700">{Number(r.egg_equivalent).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {activeReport === 'sales-and-remaining' && (
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-gray-50 border-b border-gray-200 text-gray-600 uppercase font-semibold">
                <tr>
                  <th className="px-4 py-3">Product</th>
                  <th className="px-4 py-3">Country &amp; Supplier</th>
                  <th className="px-4 py-3">Batch</th>
                  <th className="px-4 py-3 text-right">Sold Eggs</th>
                  <th className="px-4 py-3 text-right">Sold Amount</th>
                  <th className="px-4 py-3 text-right">Warehouse Rem.</th>
                  <th className="px-4 py-3 text-right">Van Rem.</th>
                  <th className="px-4 py-3 text-right">Total Rem.</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {(data.sales_and_remaining || []).map((r, idx) => (
                  <tr key={`${r.product_id}-${r.batch_id || idx}`} className="hover:bg-gray-50">
                    <td className="px-4 py-3 font-semibold text-gray-900">{r.product_name}</td>
                    <td className="px-4 py-3">{r.country_of_origin_name} / {r.source_supplier_name}</td>
                    <td className="px-4 py-3 font-mono">{r.batch_number}</td>
                    <td className="px-4 py-3 text-right font-semibold">{Number(r.sold_eggs).toLocaleString()}</td>
                    <td className="px-4 py-3 text-right font-medium">AED {Number(r.sold_amount || 0).toFixed(2)}</td>
                    <td className="px-4 py-3 text-right">{Number(r.warehouse_remaining_eggs).toLocaleString()}</td>
                    <td className="px-4 py-3 text-right">{Number(r.van_remaining_eggs).toLocaleString()}</td>
                    <td className="px-4 py-3 text-right font-bold text-emerald-700">{Number(r.total_remaining_eggs).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {activeReport === 'batch-history' && (
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-gray-50 border-b border-gray-200 text-gray-600 uppercase font-semibold">
                <tr>
                  <th className="px-4 py-3">Date / Time</th>
                  <th className="px-4 py-3">Stage</th>
                  <th className="px-4 py-3">Reference &amp; Batch</th>
                  <th className="px-4 py-3">Product / Grade</th>
                  <th className="px-4 py-3">Origin &amp; Supplier</th>
                  <th className="px-4 py-3">Flow</th>
                  <th className="px-4 py-3 text-right">Eggs</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {(data.batch_history || []).map((r, idx) => (
                  <tr key={`${r.stage}-${r.reference}-${idx}`} className={`hover:bg-gray-50 ${r.is_reversed ? 'opacity-60 line-through' : ''}`}>
                    <td className="px-4 py-3 font-mono text-gray-500 whitespace-nowrap">{r.timestamp.slice(0, 19).replace('T', ' ')}</td>
                    <td className="px-4 py-3 font-semibold">{r.stage_label}</td>
                    <td className="px-4 py-3 font-mono">{r.reference} &middot; {r.batch_number}</td>
                    <td className="px-4 py-3">{r.product_name}</td>
                    <td className="px-4 py-3">{r.country_name || '—'} / {r.supplier_name || '—'}</td>
                    <td className="px-4 py-3 text-gray-600">{r.source_location} &rarr; {r.destination_location}</td>
                    <td className="px-4 py-3 text-right font-bold">{Number(r.eggs).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  )
}
