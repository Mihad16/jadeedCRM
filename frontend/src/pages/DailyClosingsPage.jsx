/**
 * Daily Closing & End-of-Day Reconciliation Page — Day 7.
 *
 * Implements:
 *  - Salesman daily closing generation with automated ledger reconciliation
 *  - Confirmed payments & cash balancing against approved route expenses
 *  - Double-entry stock ledger verification (Opening + In - Sold - Returned - Damaged = Remaining)
 *  - Physical count mismatch & shortage/excess detection
 *  - Manager multi-tier review workflow (Approve, Reject, Under Review, Reopen)
 */
import { useState, useEffect, useCallback } from 'react'
import { closingsApi } from '../api/closings'
import { useAuth } from '../context/AuthContext'
import {
  FileCheck,
  CheckCircle2,
  RotateCcw,
  RefreshCw,
  Loader2,
  AlertCircle,
  X,
  Egg,
  DollarSign,
  TrendingUp,
  Eye,
  Plus,
} from 'lucide-react'

export default function DailyClosingsPage() {
  const { user } = useAuth()
  const isManagerOrOwner = ['OWNER', 'MANAGER', 'ACCOUNTANT'].includes(user?.role)
  const isOwnerOrManager = ['OWNER', 'MANAGER'].includes(user?.role)

  const [closings, setClosings] = useState([])
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Filters
  const [statusFilter, setStatusFilter] = useState('')
  const [dateFilter, setDateFilter] = useState('')
  const [searchTerm, setSearchTerm] = useState('')

  // Preview & Active Generation State
  const [previewData, setPreviewData] = useState(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [showGenerateModal, setShowGenerateModal] = useState(false)
  const [showReviewModal, setShowReviewModal] = useState(false)
  const [showReopenModal, setShowReopenModal] = useState(false)
  const [showDetailsModal, setShowDetailsModal] = useState(false)
  const [selectedClosing, setSelectedClosing] = useState(null)

  // Form states
  const [actualCashInput, setActualCashInput] = useState('')
  const [actualStockCounts, setActualStockCounts] = useState({})
  const [closingNotes, setClosingNotes] = useState('')
  const [reviewNotes, setReviewNotes] = useState('')
  const [reviewAction, setReviewAction] = useState('APPROVE')
  const [reopenReason, setReopenReason] = useState('')
  const [submitting, setSubmitting] = useState(false)

  // Load closings list
  const loadClosings = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const params = {}
      if (statusFilter) params.status = statusFilter
      if (dateFilter) params.closing_date = dateFilter
      if (searchTerm) params.search = searchTerm
      const data = await closingsApi.getDailyClosings(params)
      setClosings(Array.isArray(data) ? data : data.results || [])
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load daily closings.')
    } finally {
      setLoading(false)
    }
  }, [statusFilter, dateFilter, searchTerm])

  useEffect(() => {
    loadClosings()
  }, [loadClosings])

  // Load Preview for Today
  const loadTodayPreview = async () => {
    setPreviewLoading(true)
    try {
      const preview = await closingsApi.getDailyClosingPreview()
      setPreviewData(preview)
      setActualCashInput(preview?.payments?.expected_cash || '0.00')
      // Default stock counts to expected closing
      const counts = {}
      if (preview?.stock?.items) {
        preview.stock.items.forEach((item) => {
          counts[item.product_id] = item.closing_stock
        })
      }
      setActualStockCounts(counts)
    } catch (err) {
      console.error('Failed to load preview:', err)
    } finally {
      setPreviewLoading(false)
    }
  }

  const openGenerateModal = async () => {
    await loadTodayPreview()
    setShowGenerateModal(true)
  }

  // Handle Save / Submit Closing
  const handleSaveClosing = async (autoSubmit = false) => {
    setSubmitting(true)
    setErrorMessage('')
    try {
      const payload = {
        closing_date: previewData?.closing_date,
        actual_cash_handed_over: Number(actualCashInput).toFixed(2),
        actual_stock_counts: actualStockCounts,
        closing_notes: closingNotes,
        auto_submit: autoSubmit,
      }
      const saved = await closingsApi.createDailyClosing(payload)
      setSuccessMessage(
        autoSubmit
          ? `Daily closing ${saved.closing_number} submitted for manager review.`
          : `Daily closing ${saved.closing_number} saved as draft.`
      )
      setShowGenerateModal(false)
      loadClosings()
      setTimeout(() => setSuccessMessage(''), 5000)
    } catch (err) {
      const errData = err.response?.data
      setErrorMessage(errData ? JSON.stringify(errData) : 'Failed to save daily closing.')
    } finally {
      setSubmitting(false)
    }
  }

  // Handle Direct Submit
  const handleSubmitClosing = async (closingId) => {
    setSubmitting(true)
    setErrorMessage('')
    try {
      await closingsApi.submitDailyClosing(closingId)
      setSuccessMessage('Closing report submitted for manager review.')
      loadClosings()
      setTimeout(() => setSuccessMessage(''), 5000)
    } catch (err) {
      setErrorMessage(err.response?.data?.error || 'Failed to submit report.')
    } finally {
      setSubmitting(false)
    }
  }

  // Handle Review
  const handleReviewClosing = async () => {
    if (!selectedClosing) return
    setSubmitting(true)
    setErrorMessage('')
    try {
      await closingsApi.reviewDailyClosing(selectedClosing.id, {
        action: reviewAction,
        review_notes: reviewNotes,
      })
      setSuccessMessage(`Closing ${selectedClosing.closing_number} updated to ${reviewAction}.`)
      setShowReviewModal(false)
      setSelectedClosing(null)
      loadClosings()
      setTimeout(() => setSuccessMessage(''), 5000)
    } catch (err) {
      setErrorMessage(err.response?.data?.error || 'Failed to review closing.')
    } finally {
      setSubmitting(false)
    }
  }

  // Handle Reopen
  const handleReopenClosing = async () => {
    if (!selectedClosing || !reopenReason.trim()) {
      setErrorMessage('Please provide an authorized reason for reopening this report.')
      return
    }
    setSubmitting(true)
    setErrorMessage('')
    try {
      await closingsApi.reopenDailyClosing(selectedClosing.id, { reason: reopenReason })
      setSuccessMessage(`Closing ${selectedClosing.closing_number} reopened for corrections.`)
      setShowReopenModal(false)
      setSelectedClosing(null)
      loadClosings()
      setTimeout(() => setSuccessMessage(''), 5000)
    } catch (err) {
      setErrorMessage(err.response?.data?.error || 'Failed to reopen closing.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold text-gray-900">Daily Closing & Reconciliations</h1>
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
              Day 7 Final
            </span>
          </div>
          <p className="text-sm text-gray-500 mt-1">
            End-of-day multi-tier audit: Sales reconciliation, payment collections, cash handover, and stock ledger verification.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={loadClosings}
            className="inline-flex items-center gap-1.5 px-3 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 shadow-sm"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>

          <button
            onClick={openGenerateModal}
            className="inline-flex items-center gap-1.5 px-4 py-2 border border-transparent rounded-lg text-sm font-medium text-white bg-emerald-600 hover:bg-emerald-700 shadow-sm"
          >
            <Plus className="w-4 h-4" />
            Generate Closing Report
          </button>
        </div>
      </div>

      {/* Notifications */}
      {errorMessage && (
        <div className="p-4 rounded-lg bg-red-50 border border-red-200 text-red-700 flex items-start gap-3">
          <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
          <div className="text-sm font-medium">{errorMessage}</div>
        </div>
      )}

      {successMessage && (
        <div className="p-4 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 flex items-start gap-3">
          <CheckCircle2 className="w-5 h-5 flex-shrink-0 mt-0.5" />
          <div className="text-sm font-medium">{successMessage}</div>
        </div>
      )}

      {/* Filters Bar */}
      <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <input
            type="text"
            placeholder="Search by closing # or salesman name..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-emerald-500 focus:outline-none"
          />
        </div>

        <div className="flex gap-2">
          <input
            type="date"
            value={dateFilter}
            onChange={(e) => setDateFilter(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-emerald-500 focus:outline-none"
          />

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-emerald-500 focus:outline-none"
          >
            <option value="">All Statuses</option>
            <option value="DRAFT">Draft</option>
            <option value="SUBMITTED">Submitted</option>
            <option value="UNDER_REVIEW">Under Review</option>
            <option value="APPROVED">Approved</option>
            <option value="REJECTED">Rejected</option>
          </select>
        </div>
      </div>

      {/* Closings Table */}
      <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-gray-500">
            <Loader2 className="w-8 h-8 animate-spin mx-auto text-emerald-600 mb-2" />
            Loading daily closings ledger...
          </div>
        ) : closings.length === 0 ? (
          <div className="p-12 text-center text-gray-500">
            <FileCheck className="w-12 h-12 text-gray-300 mx-auto mb-3" />
            <h3 className="text-base font-semibold text-gray-900">No daily closings recorded</h3>
            <p className="text-sm text-gray-500 mt-1">Generate an end-of-day closing to reconcile route collections and egg inventory.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="bg-gray-50 border-b border-gray-200 text-xs font-semibold text-gray-600 uppercase tracking-wider">
                  <th className="py-3 px-4">Closing #</th>
                  <th className="py-3 px-4">Date</th>
                  <th className="py-3 px-4">Salesman</th>
                  <th className="py-3 px-4 text-right">Total Sales</th>
                  <th className="py-3 px-4 text-right">Cash Handover</th>
                  <th className="py-3 px-4 text-right">Cash Diff</th>
                  <th className="py-3 px-4 text-right">Sold (Eggs)</th>
                  <th className="py-3 px-4 text-center">Status</th>
                  <th className="py-3 px-4 text-center">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {closings.map((c) => {
                  const cashDiff = Number(c.cash_difference || 0)
                  return (
                    <tr key={c.id} className="hover:bg-gray-50 transition-colors">
                      <td className="py-3 px-4 font-mono font-medium text-emerald-700">
                        {c.closing_number || 'DRAFT'}
                      </td>
                      <td className="py-3 px-4 text-gray-600 text-xs">{c.closing_date}</td>
                      <td className="py-3 px-4 font-medium text-gray-900">{c.salesman_name}</td>
                      <td className="py-3 px-4 text-right font-mono text-gray-900 font-bold">
                        {Number(c.total_sales).toFixed(2)} AED
                      </td>
                      <td className="py-3 px-4 text-right font-mono text-gray-800">
                        {Number(c.actual_cash_handed_over).toFixed(2)} AED
                      </td>
                      <td className="py-3 px-4 text-right font-mono">
                        {cashDiff === 0 ? (
                          <span className="text-emerald-600 font-medium">0.00</span>
                        ) : cashDiff < 0 ? (
                          <span className="text-rose-600 font-bold bg-rose-50 px-1.5 py-0.5 rounded">
                            {cashDiff.toFixed(2)} (Short)
                          </span>
                        ) : (
                          <span className="text-blue-600 font-bold bg-blue-50 px-1.5 py-0.5 rounded">
                            +{cashDiff.toFixed(2)} (Excess)
                          </span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-right font-mono text-gray-800">
                        {c.stock_sold.toLocaleString()}
                      </td>
                      <td className="py-3 px-4 text-center">
                        <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                          c.status === 'APPROVED'
                            ? 'bg-emerald-100 text-emerald-800'
                            : c.status === 'REJECTED'
                            ? 'bg-rose-100 text-rose-800'
                            : c.status === 'UNDER_REVIEW'
                            ? 'bg-purple-100 text-purple-800'
                            : c.status === 'SUBMITTED'
                            ? 'bg-blue-100 text-blue-800'
                            : 'bg-amber-100 text-amber-800'
                        }`}>
                          {c.status}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-center">
                        <div className="flex items-center justify-center gap-1.5">
                          <button
                            title="View Reconciliation Audit"
                            onClick={() => {
                              setSelectedClosing(c)
                              setShowDetailsModal(true)
                            }}
                            className="p-1.5 text-gray-600 hover:text-emerald-600 hover:bg-emerald-50 rounded"
                          >
                            <Eye className="w-4 h-4" />
                          </button>

                          {c.status === 'DRAFT' && user?.id === c.salesman && (
                            <button
                              title="Submit for Manager Review"
                              onClick={() => handleSubmitClosing(c.id)}
                              className="px-2 py-1 text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white rounded"
                            >
                              Submit
                            </button>
                          )}

                          {isManagerOrOwner && ['SUBMITTED', 'UNDER_REVIEW'].includes(c.status) && (
                            <button
                              title="Review Closing"
                              onClick={() => {
                                setSelectedClosing(c)
                                setReviewAction('APPROVE')
                                setReviewNotes('')
                                setShowReviewModal(true)
                              }}
                              className="px-2.5 py-1 text-xs font-semibold bg-blue-600 hover:bg-blue-700 text-white rounded"
                            >
                              Review
                            </button>
                          )}

                          {isOwnerOrManager && c.status === 'APPROVED' && (
                            <button
                              title="Reopen for Corrections"
                              onClick={() => {
                                setSelectedClosing(c)
                                setReopenReason('')
                                setShowReopenModal(true)
                              }}
                              className="p-1.5 text-gray-600 hover:text-rose-600 hover:bg-rose-50 rounded"
                            >
                              <RotateCcw className="w-4 h-4" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* GENERATE / PREVIEW CLOSING MODAL */}
      {showGenerateModal && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl max-w-4xl w-full p-6 shadow-2xl space-y-6 my-8 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h3 className="text-lg font-bold text-gray-900">Daily Closing Report Generator</h3>
                <p className="text-xs text-gray-500">
                  Business Date: <strong>{previewData?.closing_date}</strong> | Salesman: <strong>{previewData?.salesman_name}</strong>
                </p>
              </div>
              <button onClick={() => setShowGenerateModal(false)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            {previewLoading ? (
              <div className="py-12 text-center text-gray-500">
                <Loader2 className="w-8 h-8 animate-spin mx-auto text-emerald-600 mb-2" />
                Aggregating day movements, issued invoices, and physical payments...
              </div>
            ) : !previewData ? (
              <div className="text-center py-6 text-sm text-gray-500">No preview data available.</div>
            ) : (
              <div className="space-y-6">
                {/* 1. Sales & Revenue Summary */}
                <div className="bg-gray-50 p-4 rounded-xl border border-gray-200">
                  <h4 className="text-xs font-bold text-gray-700 uppercase tracking-wider mb-3 flex items-center gap-1.5">
                    <TrendingUp className="w-4 h-4 text-blue-600" />
                    1. Sales & Commercial Invoicing
                  </h4>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                    <div>
                      <span className="text-gray-400 block">Total Invoiced Sales</span>
                      <span className="font-bold text-gray-900 text-sm font-mono">{previewData.sales.total_sales} AED</span>
                    </div>
                    <div>
                      <span className="text-gray-400 block">Credit Balance (Unpaid)</span>
                      <span className="font-bold text-rose-600 text-sm font-mono">{previewData.sales.credit_sales} AED</span>
                    </div>
                    <div>
                      <span className="text-gray-400 block">Invoices Issued</span>
                      <span className="font-bold text-gray-900 text-sm">{previewData.sales.invoices_count}</span>
                    </div>
                    <div>
                      <span className="text-gray-400 block">Deliveries Completed</span>
                      <span className="font-bold text-gray-900 text-sm">{previewData.sales.deliveries_count}</span>
                    </div>
                  </div>
                  {previewData.sales.invoices && previewData.sales.invoices.length > 0 && (
                    <div className="mt-3 pt-3 border-t border-gray-200 space-y-1">
                      <div className="text-[11px] font-semibold text-gray-600">
                        Invoices Breakdown (Cash: {previewData.sales.cash_invoices_total || '0.00'} AED • Credit: {previewData.sales.credit_invoices_total || '0.00'} AED)
                      </div>
                      <div className="max-h-28 overflow-y-auto space-y-1">
                        {previewData.sales.invoices.map((inv) => (
                          <div key={inv.id} className="flex items-center justify-between text-[11px] bg-white px-2.5 py-1 rounded border border-gray-200">
                            <span className="font-mono font-semibold text-gray-800">{inv.invoice_number}</span>
                            <span className="text-gray-600 truncate max-w-[160px]">{inv.customer_name}</span>
                            <span className={`px-1.5 py-0.5 rounded font-semibold ${
                              inv.payment_mode === 'CASH' ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
                            }`}>
                              {inv.payment_mode_display || inv.payment_mode || 'Credit'}
                            </span>
                            <span className="font-mono font-bold text-gray-900">{inv.total_amount} AED</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>

                {/* 2. Collections & Cash Reconciliation */}
                <div className="bg-gray-50 p-4 rounded-xl border border-gray-200">
                  <h4 className="text-xs font-bold text-gray-700 uppercase tracking-wider mb-3 flex items-center gap-1.5">
                    <DollarSign className="w-4 h-4 text-emerald-600" />
                    2. Payment Collections & Physical Cash Balancing
                  </h4>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs mb-3">
                    <div>
                      <span className="text-gray-400 block">Cash Collected</span>
                      <span className="font-bold text-gray-900 text-sm font-mono">{previewData.payments.cash_collected} AED</span>
                    </div>
                    <div>
                      <span className="text-gray-400 block">Card (POS Terminal)</span>
                      <span className="font-bold text-blue-700 text-sm font-mono">{previewData.payments.card_collected} AED</span>
                    </div>
                    <div>
                      <span className="text-gray-400 block">Bank Wire</span>
                      <span className="font-bold text-purple-700 text-sm font-mono">{previewData.payments.bank_transfer_collected} AED</span>
                    </div>
                    <div>
                      <span className="text-gray-400 block">Approved Fuel/Expenses</span>
                      <span className="font-bold text-gray-900 text-sm font-mono">-{previewData.payments.approved_cash_expenses} AED</span>
                    </div>
                  </div>

                  {/* Cash Handover Input */}
                  <div className="pt-3 border-t grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <span className="text-xs text-gray-500 block mb-1">Expected Physical Cash on Desk:</span>
                      <span className="text-base font-black font-mono text-emerald-700">
                        {previewData.payments.expected_cash} AED
                      </span>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-gray-700 mb-1">
                        Actual Physical Cash Handed Over (AED) *
                      </label>
                      <input
                        type="number"
                        step="0.01"
                        value={actualCashInput}
                        onChange={(e) => setActualCashInput(e.target.value)}
                        className="w-full px-3 py-1.5 border border-gray-300 rounded text-sm font-bold font-mono focus:ring-2 focus:ring-emerald-500"
                      />
                    </div>
                  </div>
                </div>

                {/* 3. Product Stock Ledger Reconciliation */}
                <div className="bg-gray-50 p-4 rounded-xl border border-gray-200">
                  <h4 className="text-xs font-bold text-gray-700 uppercase tracking-wider mb-3 flex items-center gap-1.5">
                    <Egg className="w-4 h-4 text-amber-600" />
                    3. Double-Entry Stock Ledger Reconciliation (Base Eggs / Pieces)
                  </h4>
                  {previewData.stock.items.length === 0 ? (
                    <div className="text-xs text-gray-400 text-center py-3">No stock movements recorded for this date.</div>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs bg-white border border-gray-200 rounded-lg overflow-hidden">
                        <thead className="bg-gray-100 text-gray-600 font-semibold uppercase">
                          <tr>
                            <th className="py-2 px-3">Product</th>
                            <th className="py-2 px-3 text-right">Opening</th>
                            <th className="py-2 px-3 text-right">Received</th>
                            <th className="py-2 px-3 text-right">Sold</th>
                            <th className="py-2 px-3 text-right">Returned</th>
                            <th className="py-2 px-3 text-right">Damaged</th>
                            <th className="py-2 px-3 text-right">Expected Closing</th>
                            <th className="py-2 px-3 text-right">Actual Count</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100">
                          {previewData.stock.items.map((it) => (
                            <tr key={it.product_id}>
                              <td className="py-2 px-3 font-medium text-gray-900">{it.product_name}</td>
                              <td className="py-2 px-3 text-right font-mono">{it.opening_stock}</td>
                              <td className="py-2 px-3 text-right font-mono text-emerald-600">+{it.received_stock}</td>
                              <td className="py-2 px-3 text-right font-mono text-blue-600">-{it.sold_stock}</td>
                              <td className="py-2 px-3 text-right font-mono text-gray-600">-{it.returned_stock}</td>
                              <td className="py-2 px-3 text-right font-mono text-rose-600">-{it.damaged_stock}</td>
                              <td className="py-2 px-3 text-right font-mono font-bold text-gray-900">{it.closing_stock}</td>
                              <td className="py-2 px-3 text-right">
                                <input
                                  type="number"
                                  value={actualStockCounts[it.product_id] !== undefined ? actualStockCounts[it.product_id] : it.closing_stock}
                                  onChange={(e) => setActualStockCounts({ ...actualStockCounts, [it.product_id]: e.target.value })}
                                  className="w-20 px-2 py-0.5 border border-gray-300 rounded text-right font-mono font-bold text-xs"
                                />
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                {/* Notes */}
                <div>
                  <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                    Route Closing Notes
                  </label>
                  <textarea
                    rows={2}
                    placeholder="Enter details on route completion or discrepancies..."
                    value={closingNotes}
                    onChange={(e) => setClosingNotes(e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-emerald-500 focus:outline-none"
                  />
                </div>

                {/* Action Buttons */}
                <div className="flex justify-end gap-3 pt-3 border-t">
                  <button
                    type="button"
                    onClick={() => setShowGenerateModal(false)}
                    className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => handleSaveClosing(false)}
                    className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 bg-white hover:bg-gray-50"
                  >
                    Save as Draft
                  </button>
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => handleSaveClosing(true)}
                    className="inline-flex items-center gap-1.5 px-5 py-2 rounded-lg text-sm font-medium text-white bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 shadow-sm"
                  >
                    {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
                    Submit Report
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* REVIEW MODAL (Manager) */}
      {showReviewModal && selectedClosing && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h3 className="text-lg font-bold text-gray-900">Review Daily Closing</h3>
                <p className="text-xs text-gray-500">Closing #{selectedClosing.closing_number} — {selectedClosing.salesman_name}</p>
              </div>
              <button onClick={() => setShowReviewModal(false)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="bg-gray-50 p-3 rounded-lg border border-gray-200 text-xs space-y-1">
              <div className="flex justify-between">
                <span className="text-gray-500">Total Sales:</span>
                <span className="font-mono font-bold">{Number(selectedClosing.total_sales).toFixed(2)} AED</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Expected Cash:</span>
                <span className="font-mono">{Number(selectedClosing.expected_cash).toFixed(2)} AED</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Actual Cash Handed Over:</span>
                <span className="font-mono font-bold text-emerald-700">{Number(selectedClosing.actual_cash_handed_over).toFixed(2)} AED</span>
              </div>
              {Number(selectedClosing.cash_difference) !== 0 && (
                <div className="flex justify-between text-rose-600 font-bold">
                  <span>Cash Difference:</span>
                  <span>{Number(selectedClosing.cash_difference).toFixed(2)} AED</span>
                </div>
              )}
            </div>

            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                  Review Action *
                </label>
                <div className="grid grid-cols-3 gap-2">
                  {[
                    { id: 'APPROVE', label: 'Approve', color: 'emerald' },
                    { id: 'UNDER_REVIEW', label: 'Under Review', color: 'purple' },
                    { id: 'REJECT', label: 'Reject', color: 'rose' },
                  ].map((act) => (
                    <button
                      key={act.id}
                      type="button"
                      onClick={() => setReviewAction(act.id)}
                      className={`py-2 text-xs font-bold rounded-lg border transition-colors ${
                        reviewAction === act.id
                          ? 'border-emerald-600 bg-emerald-50 text-emerald-800'
                          : 'border-gray-200 bg-white text-gray-600'
                      }`}
                    >
                      {act.label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                  Manager Feedback / Audit Notes
                </label>
                <textarea
                  rows={3}
                  placeholder="Notes explaining approval, rejection, or required corrections..."
                  value={reviewNotes}
                  onChange={(e) => setReviewNotes(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
                />
              </div>
            </div>

            <div className="flex justify-end gap-3 pt-2 border-t">
              <button
                type="button"
                onClick={() => setShowReviewModal(false)}
                className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={handleReviewClosing}
                className="inline-flex items-center gap-1.5 px-5 py-2 rounded-lg text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 disabled:opacity-50 shadow-sm"
              >
                {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
                Confirm Review
              </button>
            </div>
          </div>
        </div>
      )}

      {/* REOPEN MODAL (Owner/Manager) */}
      {showReopenModal && selectedClosing && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center gap-3 text-rose-600">
              <RotateCcw className="w-8 h-8 flex-shrink-0" />
              <div>
                <h3 className="text-lg font-bold text-gray-900">Reopen Closing {selectedClosing.closing_number}?</h3>
                <p className="text-xs text-gray-500">Authorized correction and audit logging.</p>
              </div>
            </div>

            <p className="text-xs text-gray-600 bg-amber-50 border border-amber-200 p-3 rounded-lg">
              Reopening will transition this report back to <strong>DRAFT</strong> status so the salesman can adjust tray counts or cash tallies.
            </p>

            <div>
              <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                Documented Reason for Reopening *
              </label>
              <textarea
                rows={2}
                required
                placeholder="e.g. Salesman reported 2 missing trays found in depot"
                value={reopenReason}
                onChange={(e) => setReopenReason(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-rose-500 focus:outline-none"
              />
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setShowReopenModal(false)}
                className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={handleReopenClosing}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium text-white bg-rose-600 hover:bg-rose-700 disabled:opacity-50 shadow-sm"
              >
                {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
                Confirm Reopening
              </button>
            </div>
          </div>
        </div>
      )}

      {/* DETAILS / AUDIT INSPECTOR MODAL */}
      {showDetailsModal && selectedClosing && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-3xl w-full p-6 shadow-2xl space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h3 className="text-lg font-bold text-gray-900">{selectedClosing.closing_number}</h3>
                <p className="text-xs text-gray-500">Salesman: {selectedClosing.salesman_name} | Date: {selectedClosing.closing_date}</p>
              </div>
              <button onClick={() => setShowDetailsModal(false)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-gray-50 p-3 rounded-xl border border-gray-200 text-xs">
              <div>
                <span className="text-gray-400 block">Total Sales</span>
                <span className="font-bold text-gray-900 font-mono">{Number(selectedClosing.total_sales).toFixed(2)} AED</span>
              </div>
              <div>
                <span className="text-gray-400 block">Cash Collected</span>
                <span className="font-bold text-emerald-700 font-mono">{Number(selectedClosing.cash_collected).toFixed(2)} AED</span>
              </div>
              <div>
                <span className="text-gray-400 block">Card (POS)</span>
                <span className="font-bold text-blue-700 font-mono">{Number(selectedClosing.card_collected).toFixed(2)} AED</span>
              </div>
              <div>
                <span className="text-gray-400 block">Bank Transfer</span>
                <span className="font-bold text-purple-700 font-mono">{Number(selectedClosing.bank_transfer_collected).toFixed(2)} AED</span>
              </div>
            </div>

            {/* Stock Breakdown */}
            <div>
              <h4 className="text-xs font-semibold text-gray-700 uppercase tracking-wider mb-2">
                Product Stock Ledger Breakdown (Base Eggs)
              </h4>
              <div className="border border-gray-200 rounded-lg overflow-hidden divide-y divide-gray-100 text-xs">
                {selectedClosing.stock_items && selectedClosing.stock_items.length > 0 ? (
                  selectedClosing.stock_items.map((it) => (
                    <div key={it.id} className="p-2.5 flex items-center justify-between bg-white hover:bg-gray-50">
                      <div>
                        <span className="font-bold text-gray-900">{it.product_name}</span>
                        <div className="text-[11px] text-gray-400">
                          Opening: {it.opening_stock} | In: {it.received_stock} | Sold: {it.sold_stock} | Returned: {it.returned_stock} | Damaged: {it.damaged_stock}
                        </div>
                      </div>
                      <div className="text-right">
                        <span className="font-bold text-gray-900">Remaining: {it.closing_stock} eggs</span>
                        {it.difference !== 0 && (
                          <div className="text-rose-600 font-bold text-[10px]">Diff: {it.difference} eggs</div>
                        )}
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="p-3 text-center text-gray-400">No stock item entries recorded.</div>
                )}
              </div>
            </div>

            {selectedClosing.review_notes && (
              <div className="bg-blue-50 border border-blue-200 p-3 rounded-lg text-xs text-blue-900">
                <strong>Review Feedback:</strong> {selectedClosing.review_notes}
              </div>
            )}

            <div className="flex justify-end pt-2">
              <button
                onClick={() => setShowDetailsModal(false)}
                className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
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
