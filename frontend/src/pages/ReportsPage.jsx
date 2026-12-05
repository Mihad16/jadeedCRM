/**
 * Financial Reports Hub — Day 6.
 *
 * Implements:
 *  - CSV download for Daily Payment Collections (with date filters)
 *  - CSV download for Customer Outstanding Receivables & Credit Balances
 *  - Quick links to Customer Statements and Executive Financial Dashboards
 */
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { paymentsApi } from '../api/payments'
import { salesApi } from '../api/sales'
import ConnectedInventoryReportsPanel from '../components/inventory/ConnectedInventoryReportsPanel'
import {
  Download,
  CreditCard,
  FileText,
  DollarSign,
  TrendingUp,
  Loader2,
  AlertCircle,
  CheckCircle2,
} from 'lucide-react'

export default function ReportsPage() {
  const [collectionsStart, setCollectionsStart] = useState('')
  const [collectionsEnd, setCollectionsEnd] = useState('')
  const [salesStart, setSalesStart] = useState('')
  const [salesEnd, setSalesEnd] = useState('')
  const [salesSource, setSalesSource] = useState('')
  const [salesPaymentMode, setSalesPaymentMode] = useState('')
  const [downloadingCollections, setDownloadingCollections] = useState(false)
  const [downloadingReceivables, setDownloadingReceivables] = useState(false)
  const [downloadingSales, setDownloadingSales] = useState(false)
  const [message, setMessage] = useState('')
  const [errorMessage, setErrorMessage] = useState('')

  const handleDownloadCollections = async () => {
    setDownloadingCollections(true)
    setMessage('')
    setErrorMessage('')
    try {
      const params = {}
      if (collectionsStart) params.start_date = collectionsStart
      if (collectionsEnd) params.end_date = collectionsEnd
      await paymentsApi.downloadCollectionsCsv(params)
      setMessage('Daily collections report downloaded successfully.')
      setTimeout(() => setMessage(''), 4000)
    } catch (err) {
      console.error(err)
      setErrorMessage('Failed to download collections report.')
    } finally {
      setDownloadingCollections(false)
    }
  }

  const handleDownloadReceivables = async () => {
    setDownloadingReceivables(true)
    setMessage('')
    setErrorMessage('')
    try {
      await paymentsApi.downloadReceivablesCsv()
      setMessage('Outstanding receivables report downloaded successfully.')
      setTimeout(() => setMessage(''), 4000)
    } catch (err) {
      console.error(err)
      setErrorMessage('Failed to download receivables report.')
    } finally {
      setDownloadingReceivables(false)
    }
  }

  const handleDownloadDailySales = async () => {
    setDownloadingSales(true)
    setMessage('')
    setErrorMessage('')
    try {
      const params = {}
      if (salesStart) params.start_date = salesStart
      if (salesEnd) params.end_date = salesEnd
      if (salesSource) params.source = salesSource
      if (salesPaymentMode) params.payment_mode = salesPaymentMode
      await salesApi.downloadDailySalesCsv(params)
      setMessage('Daily sales & tax invoice report downloaded successfully.')
      setTimeout(() => setMessage(''), 4000)
    } catch (err) {
      console.error(err)
      setErrorMessage('Failed to download daily sales report.')
    } finally {
      setDownloadingSales(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold text-gray-900">Financial Reports & Exports</h1>
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
              Audit & Compliance
            </span>
          </div>
          <p className="text-sm text-gray-500 mt-1">
            Export verified CSV and PDF financial statements, daily collections ledgers, and accounts receivable summaries.
          </p>
        </div>

        <Link
          to="/finance"
          className="inline-flex items-center gap-1.5 px-3.5 py-2 border border-emerald-300 rounded-lg text-sm font-semibold text-emerald-800 bg-emerald-50 hover:bg-emerald-100 shadow-sm transition-colors shrink-0"
        >
          <TrendingUp className="w-4 h-4 text-emerald-700" />
          Finance Overview
        </Link>
      </div>

      {/* Notifications */}
      {message && (
        <div className="p-4 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 flex items-start gap-3">
          <CheckCircle2 className="w-5 h-5 flex-shrink-0 mt-0.5" />
          <div className="text-sm font-medium">{message}</div>
        </div>
      )}

      {errorMessage && (
        <div className="p-4 rounded-lg bg-red-50 border border-red-200 text-red-700 flex items-start gap-3">
          <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
          <div className="text-sm font-medium">{errorMessage}</div>
        </div>
      )}

      {/* Report Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* 0. Daily Sales & Tax Invoices Report */}
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-6 space-y-4">
          <div className="flex items-start justify-between">
            <div className="w-10 h-10 rounded-xl bg-purple-50 text-purple-600 flex items-center justify-center">
              <FileText className="w-5 h-5" />
            </div>
            <span className="text-xs font-bold font-mono text-purple-700 bg-purple-50 px-2.5 py-1 rounded">
              CSV Format
            </span>
          </div>

          <div>
            <h3 className="text-lg font-bold text-gray-900">Daily Sales & Tax Invoices</h3>
            <p className="text-xs text-gray-500 mt-1">
              Complete UAE VAT sales register covering both Automatic and Manual tax invoices with Cash/Credit payment mode, paid &amp; outstanding balances.
            </p>
          </div>

          <div className="bg-gray-50 p-3 rounded-lg border border-gray-200 space-y-2.5">
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[11px] text-gray-500 mb-1">From Date</label>
                <input
                  type="date"
                  value={salesStart}
                  onChange={(e) => setSalesStart(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-gray-300 rounded text-xs bg-white focus:ring-2 focus:ring-purple-500"
                />
              </div>
              <div>
                <label className="block text-[11px] text-gray-500 mb-1">To Date</label>
                <input
                  type="date"
                  value={salesEnd}
                  onChange={(e) => setSalesEnd(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-gray-300 rounded text-xs bg-white focus:ring-2 focus:ring-purple-500"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[11px] text-gray-500 mb-1">Entry Source</label>
                <select
                  value={salesSource}
                  onChange={(e) => setSalesSource(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-gray-300 rounded text-xs bg-white focus:ring-2 focus:ring-purple-500"
                >
                  <option value="">All Sources</option>
                  <option value="AUTOMATIC">Automatic Only</option>
                  <option value="MANUAL">Manual Only</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] text-gray-500 mb-1">Payment Mode</label>
                <select
                  value={salesPaymentMode}
                  onChange={(e) => setSalesPaymentMode(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-gray-300 rounded text-xs bg-white focus:ring-2 focus:ring-purple-500"
                >
                  <option value="">All Modes (Cash + Credit)</option>
                  <option value="CASH">Cash Invoices Only</option>
                  <option value="CREDIT">Credit Invoices Only</option>
                  <option value="CARD">Card / POS Only</option>
                  <option value="BANK_TRANSFER">Bank Transfer Only</option>
                </select>
              </div>
            </div>
          </div>

          <button
            onClick={handleDownloadDailySales}
            disabled={downloadingSales}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-purple-600 hover:bg-purple-700 text-white rounded-lg text-sm font-semibold shadow-sm transition-colors disabled:opacity-50"
          >
            {downloadingSales ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Download className="w-4 h-4" />
            )}
            Download Daily Sales CSV
          </button>
        </div>

        {/* 1. Daily Collections Report */}
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-6 space-y-4">
          <div className="flex items-start justify-between">
            <div className="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <DollarSign className="w-5 h-5" />
            </div>
            <span className="text-xs font-bold font-mono text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded">
              CSV Format
            </span>
          </div>

          <div>
            <h3 className="text-lg font-bold text-gray-900">Daily Collections Report</h3>
            <p className="text-xs text-gray-500 mt-1">
              Itemized ledger of all customer payments (Cash, POS Card, Bank Wire) including collector details and invoice allocations.
            </p>
          </div>

          <div className="bg-gray-50 p-3 rounded-lg border border-gray-200 space-y-3">
            <span className="text-xs font-semibold text-gray-700 uppercase tracking-wider block">
              Optional Date Range Filter
            </span>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[11px] text-gray-500 mb-1">From Date</label>
                <input
                  type="date"
                  value={collectionsStart}
                  onChange={(e) => setCollectionsStart(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-gray-300 rounded text-xs bg-white focus:ring-2 focus:ring-emerald-500"
                />
              </div>
              <div>
                <label className="block text-[11px] text-gray-500 mb-1">To Date</label>
                <input
                  type="date"
                  value={collectionsEnd}
                  onChange={(e) => setCollectionsEnd(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-gray-300 rounded text-xs bg-white focus:ring-2 focus:ring-emerald-500"
                />
              </div>
            </div>
          </div>

          <button
            onClick={handleDownloadCollections}
            disabled={downloadingCollections}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-sm font-semibold shadow-sm transition-colors disabled:opacity-50"
          >
            {downloadingCollections ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Download className="w-4 h-4" />
            )}
            Download Collections CSV
          </button>
        </div>

        {/* 2. Customer Receivables Report */}
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-6 space-y-4">
          <div className="flex items-start justify-between">
            <div className="w-10 h-10 rounded-xl bg-rose-50 text-rose-600 flex items-center justify-center">
              <CreditCard className="w-5 h-5" />
            </div>
            <span className="text-xs font-bold font-mono text-rose-700 bg-rose-50 px-2.5 py-1 rounded">
              CSV Format
            </span>
          </div>

          <div>
            <h3 className="text-lg font-bold text-gray-900">Outstanding Receivables Aging</h3>
            <p className="text-xs text-gray-500 mt-1">
              Comprehensive debtor breakdown across all active customers, comparing invoiced totals against confirmed payments.
            </p>
          </div>

          <div className="bg-gray-50 p-4 rounded-lg border border-gray-200 text-xs text-gray-600 space-y-1">
            <div className="font-semibold text-gray-800">Includes Audit Data:</div>
            <div>• Customer Code & Trade Name</div>
            <div>• Credit Limit & Assigned Salesman</div>
            <div>• Total Invoiced vs Total Paid</div>
            <div>• Net Outstanding Balance & Open Invoices Count</div>
          </div>

          <button
            onClick={handleDownloadReceivables}
            disabled={downloadingReceivables}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-rose-600 hover:bg-rose-700 text-white rounded-lg text-sm font-semibold shadow-sm transition-colors disabled:opacity-50"
          >
            {downloadingReceivables ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Download className="w-4 h-4" />
            )}
            Download Receivables CSV
          </button>
        </div>
      </div>

      {/* Connected Inventory Traceability Reports (All 8 Reports + CSV Exports) */}
      <ConnectedInventoryReportsPanel />

      {/* Quick Navigation Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
        <Link
          to="/statement"
          className="bg-white p-5 rounded-xl border border-gray-200 shadow-sm hover:border-blue-400 hover:shadow-md transition-all flex items-center justify-between"
        >
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <h4 className="text-sm font-bold text-gray-900">Customer Statements of Account</h4>
              <p className="text-xs text-gray-500">Generate individual PDF or CSV running ledgers</p>
            </div>
          </div>
          <span className="text-xs font-semibold text-blue-600">&rarr;</span>
        </Link>

        <Link
          to="/dashboard/owner"
          className="bg-white p-5 rounded-xl border border-gray-200 shadow-sm hover:border-emerald-400 hover:shadow-md transition-all flex items-center justify-between"
        >
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <TrendingUp className="w-5 h-5" />
            </div>
            <div>
              <h4 className="text-sm font-bold text-gray-900">Owner Financial Dashboard</h4>
              <p className="text-xs text-gray-500">Live metrics: Sales vs Collections vs Receivables</p>
            </div>
          </div>
          <span className="text-xs font-semibold text-emerald-600">&rarr;</span>
        </Link>
      </div>
    </div>
  )
}
