/**
 * Executive Financial Command Dashboard — Day 6.
 *
 * Implements:
 *  - Strict financial separation:
 *      Sales Revenue != Collections != Receivables != Expenses
 *  - Date-filtered analytics: Today, Yesterday, 7 Days, Month, Custom
 *  - Route handover discrepancy monitor
 *  - Top debtor accounts and salesman collection rankings
 *  - Inventory stock valuation (AED)
 */
import { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router-dom'
import { paymentsApi } from '../api/payments'
import VanReturnsPanel from '../components/inventory/VanReturnsPanel'
import CreditInvoicesCollectionPanel from '../components/invoices/CreditInvoicesCollectionPanel'
import {
  TrendingUp,
  DollarSign,
  CreditCard,
  Receipt,
  Egg,
  Users,
  RefreshCw,
  Loader2,
  AlertCircle,
  ShieldAlert,
  FileSpreadsheet,
  FileCheck,
  Package,
} from 'lucide-react'

export default function OwnerDashboardPage() {
  const [period, setPeriod] = useState('today')
  const [customStart, setCustomStart] = useState('')
  const [customEnd, setCustomEnd] = useState('')
  const [metrics, setMetrics] = useState(null)
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')

  const loadMetrics = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const params = { period }
      if (period === 'custom') {
        if (customStart) params.start_date = customStart
        if (customEnd) params.end_date = customEnd
      }
      const data = await paymentsApi.getOwnerDashboardMetrics(params)
      setMetrics(data)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load executive financial metrics.')
    } finally {
      setLoading(false)
    }
  }, [period, customStart, customEnd])

  useEffect(() => {
    loadMetrics()
  }, [loadMetrics])

  const collections = metrics?.collections || {}
  const sales = metrics?.sales || {}
  const receivables = metrics?.receivables || {}
  const expenses = metrics?.expenses || {}
  const inventory = metrics?.inventory || {}

  // Net operating cashflow: Collections - Expenses
  const totalCollections = Number(collections.total || 0)
  const totalExpenses = Number(expenses.total_approved || 0)
  const netCashflow = totalCollections - totalExpenses

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold text-gray-900">Owner Financial Dashboard</h1>
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
              Executive View
            </span>
          </div>
          <p className="text-sm text-gray-500 mt-1">
            Real-time financial command center: Sales revenue vs. collections vs. receivables vs. expenses.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={loadMetrics}
            className="inline-flex items-center gap-1.5 px-3 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 shadow-sm"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>

          <Link
            to="/finance"
            className="inline-flex items-center gap-1.5 px-3 py-2 border border-emerald-300 rounded-lg text-sm font-semibold text-emerald-800 bg-emerald-50 hover:bg-emerald-100 shadow-sm"
          >
            <TrendingUp className="w-4 h-4 text-emerald-700" />
            Finance Overview
          </Link>

          <Link
            to="/reports"
            className="inline-flex items-center gap-1.5 px-3 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 shadow-sm"
          >
            <FileSpreadsheet className="w-4 h-4 text-emerald-600" />
            Financial Reports
          </Link>
        </div>
      </div>

      {/* Period Filter Selector */}
      <div className="bg-white p-3 rounded-xl border border-gray-200 shadow-sm flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5 text-sm">
          {[
            { key: 'today', label: 'Today' },
            { key: 'yesterday', label: 'Yesterday' },
            { key: '7days', label: 'Last 7 Days' },
            { key: 'month', label: 'This Month' },
            { key: 'custom', label: 'Custom Range' },
          ].map((btn) => (
            <button
              key={btn.key}
              onClick={() => setPeriod(btn.key)}
              className={`px-3 py-1.5 rounded-lg font-medium transition-colors ${
                period === btn.key
                  ? 'bg-emerald-600 text-white shadow-sm'
                  : 'text-gray-600 hover:bg-gray-100'
              }`}
            >
              {btn.label}
            </button>
          ))}
        </div>

        {period === 'custom' && (
          <div className="flex items-center gap-2 text-xs">
            <input
              type="date"
              value={customStart}
              onChange={(e) => setCustomStart(e.target.value)}
              className="px-2.5 py-1.5 border border-gray-300 rounded-lg focus:ring-2 focus:ring-emerald-500"
            />
            <span className="text-gray-400">to</span>
            <input
              type="date"
              value={customEnd}
              onChange={(e) => setCustomEnd(e.target.value)}
              className="px-2.5 py-1.5 border border-gray-300 rounded-lg focus:ring-2 focus:ring-emerald-500"
            />
            <button
              onClick={loadMetrics}
              className="px-3 py-1.5 bg-gray-100 hover:bg-gray-200 rounded-lg font-semibold text-gray-700"
            >
              Apply
            </button>
          </div>
        )}
      </div>

      {/* Error notification */}
      {errorMessage && (
        <div className="p-4 rounded-lg bg-red-50 border border-red-200 text-red-700 flex items-start gap-3">
          <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
          <div className="text-sm font-medium">{errorMessage}</div>
        </div>
      )}

      {loading ? (
        <div className="p-16 text-center text-gray-500 bg-white rounded-xl border border-gray-200">
          <Loader2 className="w-8 h-8 animate-spin mx-auto text-emerald-600 mb-2" />
          Aggregating financial statements and warehouse inventory...
        </div>
      ) : (
        <>
          {/* Top 4 Primary Pillars */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {/* 1. Sales Revenue */}
            <div className="bg-white p-5 rounded-xl border border-gray-200 shadow-sm relative overflow-hidden">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">
                  Sales Revenue (Invoiced)
                </span>
                <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
                  <TrendingUp className="w-4 h-4" />
                </div>
              </div>
              <div className="mt-2 text-2xl font-bold text-blue-700">
                {Number(sales.total_invoiced || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED
              </div>
              <div className="text-xs text-gray-500 mt-2 flex items-center justify-between">
                <span>{sales.invoices_count || 0} Invoices Issued</span>
                <span className="text-blue-600 font-medium">VAT: {Number(sales.tax_collected || 0).toFixed(2)} AED</span>
              </div>
              <div className="text-[11px] text-gray-500 mt-1 flex items-center justify-between">
                <span>Cash: {Number(sales.cash_invoices_total || 0).toFixed(0)} ({sales.cash_invoices_count || 0})</span>
                <span>Credit: {Number(sales.credit_invoices_total || 0).toFixed(0)} ({sales.credit_invoices_count || 0})</span>
              </div>
            </div>

            {/* 2. Collections */}
            <div className="bg-white p-5 rounded-xl border border-gray-200 shadow-sm relative overflow-hidden">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">
                  Confirmed Collections
                </span>
                <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
                  <DollarSign className="w-4 h-4" />
                </div>
              </div>
              <div className="mt-2 text-2xl font-bold text-emerald-700">
                {totalCollections.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED
              </div>
              <div className="text-xs text-gray-500 mt-2 flex items-center justify-between">
                <span>Cash: {Number(collections.cash || 0).toFixed(0)}</span>
                <span>Card: {Number(collections.card || 0).toFixed(0)}</span>
                <span>Bank: {Number(collections.bank_transfer || 0).toFixed(0)}</span>
              </div>
            </div>

            {/* 3. Receivables */}
            <div className="bg-white p-5 rounded-xl border border-gray-200 shadow-sm relative overflow-hidden">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">
                  Total Receivables
                </span>
                <div className="w-8 h-8 rounded-lg bg-rose-50 text-rose-600 flex items-center justify-center">
                  <CreditCard className="w-4 h-4" />
                </div>
              </div>
              <div className="mt-2 text-2xl font-bold text-rose-600">
                {Number(receivables.total_outstanding || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED
              </div>
              <div className="text-xs text-gray-500 mt-2 flex items-center justify-between">
                <span>{receivables.accounts_with_balance || 0} Accounts Due</span>
                <Link to="/reports" className="text-rose-600 font-medium hover:underline">
                  View Aging
                </Link>
              </div>
            </div>

            {/* 4. Expenses */}
            <div className="bg-white p-5 rounded-xl border border-gray-200 shadow-sm relative overflow-hidden">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">
                  Operational Expenses
                </span>
                <div className="w-8 h-8 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center">
                  <Receipt className="w-4 h-4" />
                </div>
              </div>
              <div className="mt-2 text-2xl font-bold text-purple-700">
                {totalExpenses.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED
              </div>
              <div className="text-xs text-gray-500 mt-2 flex items-center justify-between">
                <span>Pending: {Number(expenses.total_pending || 0).toFixed(2)} AED</span>
                <Link to="/expenses" className="text-purple-600 font-medium hover:underline">
                  Review
                </Link>
              </div>
            </div>
          </div>

          {/* Secondary Stats: Net Cashflow & Egg Stock Valuation */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-gradient-to-br from-emerald-600 to-teal-700 rounded-xl p-5 text-white shadow-md flex items-center justify-between">
              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-emerald-100">
                  Period Net Cashflow (Collections - Outlays)
                </span>
                <div className="mt-1 text-3xl font-black">
                  {netCashflow.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED
                </div>
                <p className="text-xs text-emerald-100 mt-1">
                  Cash collected minus approved operational expenses.
                </p>
              </div>
              <div className="p-3 bg-white/10 rounded-xl">
                <DollarSign className="w-8 h-8 text-white" />
              </div>
            </div>

            <div className="bg-gradient-to-br from-amber-500 to-amber-700 rounded-xl p-5 text-white shadow-md flex items-center justify-between">
              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-amber-100">
                  Total Egg Stock Valuation (Cost Basis)
                </span>
                <div className="mt-1 text-3xl font-black">
                  {Number(inventory.estimated_stock_value || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED
                </div>
                <p className="text-xs text-amber-100 mt-1">
                  {(inventory.total_eggs_in_stock || 0).toLocaleString()} eggs in central warehouse & salesman vans.
                </p>
              </div>
              <div className="p-3 bg-white/10 rounded-xl">
                <Egg className="w-8 h-8 text-white" />
              </div>
            </div>
          </div>

          {/* Handover Discrepancies Alerts */}
          {metrics?.handover_alerts && metrics.handover_alerts.length > 0 && (
            <div className="bg-rose-50 border border-rose-200 rounded-xl p-4">
              <div className="flex items-center gap-2 text-rose-800 font-bold text-sm mb-2">
                <ShieldAlert className="w-5 h-5 text-rose-600" />
                Active Route Cash Handover Discrepancies ({metrics.handover_alerts.length})
              </div>
              <div className="space-y-2">
                {metrics.handover_alerts.map((al) => (
                  <div key={al.id} className="bg-white p-3 rounded-lg border border-rose-200 flex items-center justify-between text-xs">
                    <div>
                      <span className="font-mono font-bold text-gray-900">{al.handover_number}</span>
                      <span className="text-gray-500 ml-2">Salesman: <strong>{al.salesman}</strong></span>
                      <span className="text-gray-400 ml-2">Date: {al.date}</span>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="text-gray-600">Expected: {Number(al.expected_cash).toFixed(2)} AED</span>
                      <span className="text-gray-900 font-bold">Actual: {Number(al.actual_cash).toFixed(2)} AED</span>
                      <span className="font-bold text-rose-600 bg-rose-50 px-2 py-0.5 rounded">
                        {Number(al.difference).toFixed(2)} AED
                      </span>
                      <Link
                        to="/cash-handovers"
                        className="text-xs font-semibold text-rose-700 hover:underline"
                      >
                        Reconcile &rarr;
                      </Link>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Bottom Grid: Top Debtors & Salesman Performance */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Top Debtors */}
            <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-5 space-y-4">
              <div className="flex items-center justify-between border-b pb-3">
                <h3 className="text-base font-bold text-gray-900 flex items-center gap-2">
                  <Users className="w-4 h-4 text-rose-600" />
                  Top Outstanding Debtor Accounts
                </h3>
                <Link to="/customers" className="text-xs text-rose-600 font-medium hover:underline">
                  All Customers
                </Link>
              </div>

              {!receivables.top_debtors || receivables.top_debtors.length === 0 ? (
                <div className="text-center py-8 text-xs text-gray-400">
                  No accounts currently carry an outstanding balance.
                </div>
              ) : (
                <div className="space-y-2">
                  {receivables.top_debtors.map((c) => (
                    <div key={c.id} className="flex items-center justify-between p-2.5 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors">
                      <div>
                        <div className="font-semibold text-xs text-gray-900">{c.name}</div>
                        <div className="text-[11px] text-gray-400">{c.code} — {c.area}</div>
                      </div>
                      <div className="text-right">
                        <div className="font-bold font-mono text-sm text-rose-600">
                          {Number(c.balance).toFixed(2)} AED
                        </div>
                        <Link
                          to={`/statement?customer=${c.id}`}
                          className="text-[10px] text-blue-600 font-medium hover:underline"
                        >
                          View Statement
                        </Link>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Salesman Collections */}
            <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-5 space-y-4">
              <div className="flex items-center justify-between border-b pb-3">
                <h3 className="text-base font-bold text-gray-900 flex items-center gap-2">
                  <TrendingUp className="w-4 h-4 text-emerald-600" />
                  Salesman Collection Performance
                </h3>
                <Link to="/payments" className="text-xs text-emerald-600 font-medium hover:underline">
                  All Collections
                </Link>
              </div>

              {!collections.by_salesman || collections.by_salesman.length === 0 ? (
                <div className="text-center py-8 text-xs text-gray-400">
                  No salesman collections logged for this period.
                </div>
              ) : (
                <div className="space-y-2">
                  {collections.by_salesman.map((s, idx) => (
                    <div key={idx} className="flex items-center justify-between p-2.5 bg-gray-50 rounded-lg">
                      <div className="flex items-center gap-3">
                        <div className="w-6 h-6 rounded-full bg-emerald-100 text-emerald-800 font-bold text-xs flex items-center justify-center">
                          {idx + 1}
                        </div>
                        <div>
                          <div className="font-semibold text-xs text-gray-900">{s.salesman}</div>
                          <div className="text-[11px] text-gray-400">{s.count} receipts collected</div>
                        </div>
                      </div>
                      <div className="text-right font-mono font-bold text-sm text-emerald-700">
                        {Number(s.amount).toFixed(2)} AED
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Day 7: Salesman Closing Status & Top Selling Products */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Salesman Closing Status */}
            <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-5 space-y-4">
              <div className="flex items-center justify-between border-b pb-3">
                <h3 className="text-base font-bold text-gray-900 flex items-center gap-2">
                  <FileCheck className="w-4 h-4 text-emerald-600" />
                  Route Daily Closing Status
                </h3>
                <Link to="/daily-closings" className="text-xs text-emerald-600 font-medium hover:underline">
                  View All Closings
                </Link>
              </div>

              {!metrics?.closings_status || metrics.closings_status.length === 0 ? (
                <div className="text-center py-6 text-xs text-gray-400">
                  No active salesmen registered.
                </div>
              ) : (
                <div className="space-y-2">
                  {metrics.closings_status.map((sm) => {
                    const diff = Number(sm.cash_difference || 0)
                    return (
                      <div key={sm.salesman_id} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                        <div>
                          <div className="font-semibold text-xs text-gray-900">{sm.salesman_name}</div>
                          <div className="text-[11px] text-gray-400">
                            {sm.has_closing ? `Closing #${sm.closing_number}` : 'No report submitted yet'}
                          </div>
                        </div>
                        <div className="text-right flex items-center gap-2">
                          {sm.has_closing && diff !== 0 && (
                            <span className="text-[10px] font-bold text-rose-600 bg-rose-50 px-1.5 py-0.5 rounded">
                              {diff < 0 ? `Short ${diff.toFixed(2)}` : `Excess +${diff.toFixed(2)}`}
                            </span>
                          )}
                          <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold ${
                            sm.status === 'APPROVED'
                              ? 'bg-emerald-100 text-emerald-800'
                              : sm.status === 'SUBMITTED'
                              ? 'bg-blue-100 text-blue-800'
                              : sm.status === 'UNDER_REVIEW'
                              ? 'bg-purple-100 text-purple-800'
                              : sm.status === 'REJECTED'
                              ? 'bg-rose-100 text-rose-800'
                              : 'bg-amber-100 text-amber-800'
                          }`}>
                            {sm.status}
                          </span>
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>

            {/* Top-Selling Products */}
            <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-5 space-y-4">
              <div className="flex items-center justify-between border-b pb-3">
                <h3 className="text-base font-bold text-gray-900 flex items-center gap-2">
                  <Package className="w-4 h-4 text-amber-600" />
                  Top-Selling Products (Volume & Revenue)
                </h3>
                <Link to="/products" className="text-xs text-amber-600 font-medium hover:underline">
                  Catalog
                </Link>
              </div>

              {!metrics?.top_products || metrics.top_products.length === 0 ? (
                <div className="text-center py-6 text-xs text-gray-400">
                  No products delivered for this period.
                </div>
              ) : (
                <div className="space-y-2">
                  {metrics.top_products.map((p, idx) => (
                    <div key={p.product_id} className="flex items-center justify-between p-2.5 bg-gray-50 rounded-lg">
                      <div className="flex items-center gap-2.5">
                        <span className="w-5 h-5 rounded-full bg-amber-100 text-amber-800 font-bold text-[11px] flex items-center justify-center">
                          {idx + 1}
                        </span>
                        <div>
                          <div className="font-semibold text-xs text-gray-900">{p.product_name}</div>
                          <div className="text-[10px] text-gray-400">{p.egg_type} — {p.size}</div>
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="font-mono font-bold text-xs text-gray-900">
                          {p.total_eggs_sold.toLocaleString()} eggs
                        </div>
                        <div className="font-mono text-[11px] text-emerald-700">
                          {Number(p.total_revenue).toFixed(2)} AED
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Stock Discrepancy Alerts if any */}
          {metrics?.stock_discrepancies && metrics.stock_discrepancies.length > 0 && (
            <div className="bg-amber-50 border border-amber-200 rounded-xl p-4">
              <div className="flex items-center gap-2 text-amber-900 font-bold text-sm mb-2">
                <ShieldAlert className="w-5 h-5 text-amber-600" />
                Physical Stock Discrepancy Alerts ({metrics.stock_discrepancies.length})
              </div>
              <div className="space-y-2">
                {metrics.stock_discrepancies.map((sd, i) => (
                  <div key={i} className="bg-white p-3 rounded-lg border border-amber-200 flex items-center justify-between text-xs">
                    <div>
                      <span className="font-mono font-bold text-gray-900">{sd.closing_number}</span>
                      <span className="text-gray-500 ml-2">Salesman: <strong>{sd.salesman_name}</strong></span>
                      <span className="text-gray-600 ml-2">Product: <strong>{sd.product_name}</strong></span>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="text-gray-500">Expected: {sd.closing_stock} eggs</span>
                      <span className="text-gray-900 font-bold">Counted: {sd.actual_stock} eggs</span>
                      <span className="font-bold text-rose-600 bg-rose-50 px-2 py-0.5 rounded">
                        Diff: {sd.difference > 0 ? `+${sd.difference}` : sd.difference} eggs
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {/* Credit Invoices & Partial Payment Collection */}
      <CreditInvoicesCollectionPanel onPaymentRecorded={loadMetrics} />

      {/* Van GRV & Damaged Returns Verification & Owner Approval */}
      <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-gray-100 pb-3">
          <div>
            <h2 className="text-base font-bold text-gray-900">Van GRV &amp; Damaged Returns</h2>
            <p className="text-xs text-gray-500 mt-0.5">
              Review warehouse-verified van returns, approve or reject submissions, or record a direct owner return.
            </p>
          </div>
          <Link
            to="/returns-damage"
            className="text-xs font-semibold text-emerald-700 hover:underline self-start sm:self-auto"
          >
            Open Full Returns Page &rarr;
          </Link>
        </div>
        <VanReturnsPanel onReturnChanged={loadMetrics} />
      </div>
    </div>
  )
}
