/**
 * Credit Invoice Payment Collection Panel for Owner Dashboard.
 *
 * Displays all CREDIT invoices with search, status filters (Unpaid, Partially Paid, Paid),
 * invoice-specific payment history, and atomic partial/full payment collection.
 */
import { useState, useEffect, useCallback, useMemo } from 'react'
import { salesApi } from '../../api/sales'
import { paymentsApi } from '../../api/payments'
import {
  CreditCard,
  Search,
  Loader2,
  AlertCircle,
  CheckCircle2,
  History,
  X,
  DollarSign,
} from 'lucide-react'

function getUaeToday() {
  try {
    return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dubai' }).format(new Date())
  } catch {
    return new Date().toISOString().split('T')[0]
  }
}

function generateIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `PAY-INV-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

const STATUS_BADGES = {
  ISSUED: { label: 'Unpaid', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
  PARTIALLY_PAID: { label: 'Partially Paid', cls: 'bg-blue-50 text-blue-800 border-blue-200' },
  PAID: { label: 'Paid', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
}

export default function CreditInvoicesCollectionPanel({ onPaymentRecorded }) {
  const [invoices, setInvoices] = useState([])
  const [loading, setLoading] = useState(true)
  const [searchTerm, setSearchTerm] = useState('')
  const [statusFilter, setStatusFilter] = useState('') // '' | 'ISSUED' | 'PARTIALLY_PAID' | 'PAID'
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Modal State (Record Payment & Payment History)
  const [selectedInvoice, setSelectedInvoice] = useState(null)
  const [historyOnly, setHistoryOnly] = useState(false)
  const [amount, setAmount] = useState('')
  const [paymentMethod, setPaymentMethod] = useState('CASH')
  const [paymentDate, setPaymentDate] = useState(getUaeToday)
  const [referenceNumber, setReferenceNumber] = useState('')
  const [notes, setNotes] = useState('')
  const [idempotencyKey, setIdempotencyKey] = useState(generateIdempotencyKey)
  const [submitting, setSubmitting] = useState(false)
  const [modalError, setModalError] = useState('')

  const loadCreditInvoices = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const params = {
        payment_mode: 'CREDIT',
        status: statusFilter || 'ISSUED,PARTIALLY_PAID,PAID',
      }
      if (searchTerm.trim()) {
        params.search = searchTerm.trim()
      }
      const res = await salesApi.getInvoices(params)
      const list = Array.isArray(res) ? res : res.results || []
      setInvoices(list)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load credit invoices.')
    } finally {
      setLoading(false)
    }
  }, [statusFilter, searchTerm])

  useEffect(() => {
    loadCreditInvoices()
  }, [loadCreditInvoices])

  const openModal = (invoice, viewHistoryOnly = false) => {
    setSelectedInvoice(invoice)
    setHistoryOnly(viewHistoryOnly)
    const out = Number(invoice.outstanding_balance || 0)
    setAmount(out > 0 ? out.toFixed(2) : '')
    setPaymentMethod('CASH')
    setPaymentDate(getUaeToday())
    setReferenceNumber('')
    setNotes('')
    setIdempotencyKey(generateIdempotencyKey())
    setModalError('')
  }

  const handleRecordPayment = async (e) => {
    e.preventDefault()
    if (!selectedInvoice || submitting) return

    const payNum = Number(amount)
    const outstanding = Number(selectedInvoice.outstanding_balance || 0)

    if (!payNum || payNum <= 0) {
      setModalError('Enter a payment amount greater than 0.00 AED.')
      return
    }
    if (payNum > outstanding + 0.001) {
      setModalError(
        `Payment (${payNum.toFixed(2)} AED) cannot exceed outstanding balance (${outstanding.toFixed(2)} AED).`
      )
      return
    }

    setSubmitting(true)
    setModalError('')
    setErrorMessage('')
    setSuccessMessage('')
    try {
      const formattedAmount = payNum.toFixed(2)
      await paymentsApi.createPayment({
        customer_id: selectedInvoice.customer,
        amount: formattedAmount,
        payment_method: paymentMethod,
        payment_date: paymentDate,
        reference_number: referenceNumber.trim(),
        notes: notes.trim() || `Collection for ${selectedInvoice.invoice_number}`,
        idempotency_key: idempotencyKey,
        allocations: [
          {
            invoice_id: selectedInvoice.id,
            amount: formattedAmount,
          },
        ],
      })
      const newRemaining = Math.max(0, outstanding - payNum).toFixed(2)
      setSuccessMessage(
        `Recorded ${formattedAmount} AED against ${selectedInvoice.invoice_number} (${selectedInvoice.customer_name}). Remaining balance: ${newRemaining} AED.`
      )
      setSelectedInvoice(null)
      await loadCreditInvoices()
      onPaymentRecorded?.()
    } catch (err) {
      const data = err.response?.data
      setModalError(
        data?.allocations ||
          data?.amount ||
          data?.detail ||
          (Array.isArray(data?.non_field_errors) ? data.non_field_errors[0] : null) ||
          'Failed to record payment.'
      )
    } finally {
      setSubmitting(false)
    }
  }

  const totalOutstanding = useMemo(
    () => invoices.reduce((sum, inv) => sum + Number(inv.outstanding_balance || 0), 0),
    [invoices]
  )

  return (
    <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-5 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-gray-100 pb-3">
        <div>
          <h2 className="text-base font-bold text-gray-900 flex items-center gap-2">
            <CreditCard className="w-5 h-5 text-emerald-600" />
            Credit Invoices &amp; Payment Collection
          </h2>
          <p className="text-xs text-gray-500 mt-0.5">
            Track unpaid and partially paid credit invoices and record partial or full collections.
          </p>
        </div>
        <div className="text-left sm:text-right">
          <span className="text-[11px] uppercase tracking-wider text-gray-400 font-semibold">
            Visible Outstanding
          </span>
          <p className="text-base font-extrabold text-amber-700">
            {totalOutstanding.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED
          </p>
        </div>
      </div>

      {errorMessage && (
        <div className="flex items-center gap-2 p-3 bg-red-50 border border-red-200 text-red-700 rounded-lg text-xs">
          <AlertCircle size={16} className="shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}
      {successMessage && (
        <div className="flex items-center gap-2 p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-lg text-xs">
          <CheckCircle2 size={16} className="shrink-0" />
          <span className="flex-1">{successMessage}</span>
          <button type="button" onClick={() => setSuccessMessage('')} className="cursor-pointer">
            <X size={14} />
          </button>
        </div>
      )}

      {/* Search & Status Filters */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {[
            { id: '', label: 'All Credit' },
            { id: 'ISSUED', label: 'Unpaid' },
            { id: 'PARTIALLY_PAID', label: 'Partially Paid' },
            { id: 'PAID', label: 'Fully Paid' },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setStatusFilter(tab.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                statusFilter === tab.id
                  ? 'bg-emerald-600 text-white shadow-xs'
                  : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="relative w-full md:w-72">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search invoice # or customer..."
            className="w-full pl-9 pr-3 py-2 bg-gray-50 border border-gray-200 rounded-lg text-xs text-gray-800 focus:outline-none focus:ring-2 focus:ring-emerald-500"
          />
        </div>
      </div>

      {/* Invoices List */}
      {loading ? (
        <div className="p-8 text-center text-gray-400">
          <Loader2 size={24} className="animate-spin mx-auto text-emerald-600 mb-2" />
          <p className="text-xs">Loading credit invoices...</p>
        </div>
      ) : invoices.length === 0 ? (
        <div className="p-8 text-center text-gray-400 text-xs">
          No credit invoices match the current filter.
        </div>
      ) : (
        <div className="overflow-x-auto border border-gray-100 rounded-xl">
          <table className="w-full text-left text-xs">
            <thead className="bg-gray-50 text-[11px] font-semibold text-gray-500 uppercase border-b border-gray-100">
              <tr>
                <th className="px-4 py-2.5">Invoice # &amp; Date</th>
                <th className="px-4 py-2.5">Customer &amp; Salesman</th>
                <th className="px-4 py-2.5 text-right">Original</th>
                <th className="px-4 py-2.5 text-right">Paid</th>
                <th className="px-4 py-2.5 text-right">Outstanding</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {invoices.map((inv) => {
                const badge = STATUS_BADGES[inv.status] || {
                  label: inv.status_display || inv.status,
                  cls: 'bg-gray-100 text-gray-700',
                }
                const out = Number(inv.outstanding_balance || 0)
                return (
                  <tr key={inv.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3">
                      <div className="font-mono font-bold text-gray-900">{inv.invoice_number}</div>
                      <div className="text-[11px] text-gray-500">{inv.invoice_date}</div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-gray-900">{inv.customer_name}</div>
                      <div className="text-[11px] text-gray-500">
                        Salesman: {inv.salesman_name || inv.stock_salesman_name || '—'}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-right font-medium text-gray-700">
                      {Number(inv.total_amount || 0).toFixed(2)} AED
                    </td>
                    <td className="px-4 py-3 text-right font-semibold text-emerald-700">
                      {Number(inv.total_paid || 0).toFixed(2)} AED
                    </td>
                    <td className="px-4 py-3 text-right font-bold text-amber-700">
                      {out.toFixed(2)} AED
                    </td>
                    <td className="px-4 py-3">
                      <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold border ${badge.cls}`}>
                        {badge.label}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        {out > 0 && (
                          <button
                            type="button"
                            onClick={() => openModal(inv, false)}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 text-[11px] font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg cursor-pointer"
                          >
                            <DollarSign size={12} />
                            Record Payment
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => openModal(inv, true)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 text-[11px] font-semibold text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-lg cursor-pointer"
                        >
                          <History size={12} />
                          History
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Record Payment & Payment History Modal */}
      {selectedInvoice && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg overflow-hidden max-h-[90vh] flex flex-col">
            <div className="p-5 border-b border-gray-100 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-gray-900">
                  {historyOnly ? 'Invoice Payment History' : 'Record Credit Invoice Payment'}
                </h3>
                <p className="text-xs text-gray-500 mt-0.5">
                  {selectedInvoice.invoice_number} &middot; {selectedInvoice.customer_name}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedInvoice(null)}
                className="text-gray-400 hover:text-gray-600 p-1 rounded-lg cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>

            <div className="p-5 space-y-4 overflow-y-auto">
              {/* Summary Card */}
              <div className="grid grid-cols-3 gap-2 p-3 bg-gray-50 border border-gray-200 rounded-xl text-center text-xs">
                <div>
                  <span className="text-gray-500 block text-[11px]">Original Amount</span>
                  <span className="font-bold text-gray-900">
                    {Number(selectedInvoice.total_amount || 0).toFixed(2)} AED
                  </span>
                </div>
                <div className="border-x border-gray-200">
                  <span className="text-gray-500 block text-[11px]">Previously Paid</span>
                  <span className="font-bold text-emerald-700">
                    {Number(selectedInvoice.total_paid || 0).toFixed(2)} AED
                  </span>
                </div>
                <div>
                  <span className="text-gray-500 block text-[11px]">Outstanding</span>
                  <span className="font-extrabold text-amber-700">
                    {Number(selectedInvoice.outstanding_balance || 0).toFixed(2)} AED
                  </span>
                </div>
              </div>

              {/* Payment History */}
              <div>
                <h4 className="text-xs font-bold text-gray-700 uppercase tracking-wider mb-2">
                  Payment History ({selectedInvoice.payment_allocations?.length || 0})
                </h4>
                {!selectedInvoice.payment_allocations || selectedInvoice.payment_allocations.length === 0 ? (
                  <p className="text-xs text-gray-400 bg-gray-50 rounded-lg p-3 text-center">
                    No payments recorded for this invoice yet.
                  </p>
                ) : (
                  <div className="space-y-1.5 max-h-40 overflow-y-auto">
                    {selectedInvoice.payment_allocations.map((alloc) => (
                      <div
                        key={alloc.id}
                        className="flex items-center justify-between p-2.5 bg-gray-50 border border-gray-100 rounded-lg text-xs"
                      >
                        <div>
                          <span className="font-mono font-bold text-gray-900">{alloc.payment_number}</span>
                          <span className="text-gray-500 ml-2">
                            {alloc.payment_date} &middot; {alloc.payment_method_display || alloc.payment_method}
                          </span>
                          {alloc.received_by_name && (
                            <div className="text-[11px] text-gray-500">Recorded by: {alloc.received_by_name}</div>
                          )}
                        </div>
                        <span className="font-bold text-emerald-700">
                          {Number(alloc.allocated_amount).toFixed(2)} AED
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Payment Entry Form */}
              {!historyOnly && Number(selectedInvoice.outstanding_balance || 0) > 0 && (
                <form onSubmit={handleRecordPayment} className="space-y-3 pt-2 border-t border-gray-100">
                  {modalError && (
                    <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                      {modalError}
                    </div>
                  )}

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold text-gray-700 mb-1">
                        Amount Received (AED) *
                      </label>
                      <input
                        type="number"
                        step="0.01"
                        min="0.01"
                        max={Number(selectedInvoice.outstanding_balance || 0)}
                        required
                        value={amount}
                        onChange={(e) => setAmount(e.target.value)}
                        className="w-full px-3 py-2 border border-emerald-300 rounded-lg text-sm font-bold text-gray-900"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-gray-700 mb-1">
                        Payment Method *
                      </label>
                      <select
                        value={paymentMethod}
                        onChange={(e) => setPaymentMethod(e.target.value)}
                        className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm bg-white"
                      >
                        <option value="CASH">Cash</option>
                        <option value="CARD">Card (POS)</option>
                        <option value="BANK_TRANSFER">Bank Transfer</option>
                      </select>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold text-gray-700 mb-1">
                        Payment Date *
                      </label>
                      <input
                        type="date"
                        required
                        value={paymentDate}
                        onChange={(e) => setPaymentDate(e.target.value)}
                        className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-gray-700 mb-1">
                        Reference # (Optional)
                      </label>
                      <input
                        type="text"
                        placeholder="Receipt / Transfer ref"
                        value={referenceNumber}
                        onChange={(e) => setReferenceNumber(e.target.value)}
                        className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-gray-700 mb-1">Notes (Optional)</label>
                    <input
                      type="text"
                      placeholder="Collection notes..."
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
                    />
                  </div>

                  <div className="flex justify-end gap-2 pt-2">
                    <button
                      type="button"
                      onClick={() => setSelectedInvoice(null)}
                      className="px-4 py-2 text-xs font-semibold text-gray-600 hover:bg-gray-100 rounded-lg cursor-pointer"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      disabled={submitting}
                      className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg shadow-xs disabled:opacity-50 cursor-pointer"
                    >
                      {submitting ? <Loader2 size={14} className="animate-spin" /> : <CheckCircle2 size={14} />}
                      {submitting ? 'Saving...' : 'Save Payment'}
                    </button>
                  </div>
                </form>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
