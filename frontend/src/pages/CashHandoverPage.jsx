/**
 * Cash Handover & Route Cash Reconciliation Page — Day 6.
 *
 * Implements:
 *  - Salesman cash collection reconciliation at end of delivery route
 *  - Expected cash vs Actual cash tally with discrepancy flags
 *  - Manager confirmation workflow
 *  - Anti-double handover protection (linked Payment.handover)
 */
import { useState, useEffect, useCallback } from 'react'
import { paymentsApi } from '../api/payments'
import { useAuth } from '../context/AuthContext'
import {
  DollarSign,
  CheckCircle2,
  Plus,
  RefreshCw,
  Loader2,
  AlertCircle,
  ShieldCheck,
  X,
  Eye,
} from 'lucide-react'

export default function CashHandoverPage() {
  const { user } = useAuth()
  const isManagerOrOwner = ['OWNER', 'MANAGER', 'ACCOUNTANT'].includes(user?.role)

  const [handovers, setHandovers] = useState([])
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Modals
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [showConfirmModal, setShowConfirmModal] = useState(false)
  const [showDetailsModal, setShowDetailsModal] = useState(false)
  const [selectedHandover, setSelectedHandover] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  // Create Handover Form State
  const [unhandedPayments, setUnhandedPayments] = useState([])
  const [selectedPaymentIds, setSelectedPaymentIds] = useState([])
  const [actualCash, setActualCash] = useState('')
  const [notes, setNotes] = useState('')
  const [managerConfirmNotes, setManagerConfirmNotes] = useState('')

  // Load Handovers
  const loadHandovers = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const data = await paymentsApi.getCashHandovers()
      setHandovers(Array.isArray(data) ? data : data.results || [])
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load cash handovers.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadHandovers()
  }, [loadHandovers])

  // Open Create Handover Modal: fetch unhanded cash payments
  const openCreateModal = async () => {
    setShowCreateModal(true)
    setActualCash('')
    setNotes('')
    setSelectedPaymentIds([])
    try {
      const payments = await paymentsApi.getPayments({
        payment_method: 'CASH',
        status: 'CONFIRMED',
        handover__isnull: true,
      })
      const list = Array.isArray(payments) ? payments : payments.results || []
      // Filter out any already linked to handovers
      const available = list.filter((p) => !p.handover)
      setUnhandedPayments(available)
      // By default select all unhanded payments
      setSelectedPaymentIds(available.map((p) => p.id))
      const totalExp = available.reduce((acc, p) => acc + Number(p.amount), 0)
      setActualCash(totalExp > 0 ? totalExp.toFixed(2) : '')
    } catch (err) {
      console.error('Failed to load unhanded cash payments:', err)
    }
  }

  // Toggle payment selection in create modal
  const togglePaymentSelection = (id) => {
    setSelectedPaymentIds((prev) => {
      const next = prev.includes(id) ? prev.filter((pId) => pId !== id) : [...prev, id]
      const selPayments = unhandedPayments.filter((p) => next.includes(p.id))
      const total = selPayments.reduce((acc, p) => acc + Number(p.amount), 0)
      setActualCash(total > 0 ? total.toFixed(2) : '')
      return next
    })
  }

  const expectedCashForSelected = unhandedPayments
    .filter((p) => selectedPaymentIds.includes(p.id))
    .reduce((acc, p) => acc + Number(p.amount), 0)

  const diffForSelected = Number(actualCash || 0) - expectedCashForSelected

  // Submit Create Handover
  const handleCreateHandover = async (e) => {
    e.preventDefault()
    if (selectedPaymentIds.length === 0) {
      setErrorMessage('Please select at least one cash collection to include in this handover.')
      return
    }

    setSubmitting(true)
    setErrorMessage('')
    try {
      const created = await paymentsApi.createCashHandover({
        payment_ids: selectedPaymentIds,
        actual_cash: Number(actualCash).toFixed(2),
        notes,
      })
      setSuccessMessage(`Cash handover ${created.handover_number} submitted successfully.`)
      setShowCreateModal(false)
      loadHandovers()
      setTimeout(() => setSuccessMessage(''), 5000)
    } catch (err) {
      setErrorMessage(err.response?.data?.error || 'Failed to submit cash handover.')
    } finally {
      setSubmitting(false)
    }
  }

  // Confirm Handover (Manager action)
  const handleConfirmHandover = async () => {
    if (!selectedHandover) return
    setSubmitting(true)
    setErrorMessage('')
    try {
      await paymentsApi.confirmCashHandover(selectedHandover.id, {
        notes: managerConfirmNotes,
      })
      setSuccessMessage(`Cash handover ${selectedHandover.handover_number} confirmed by manager. Cash stored in safe.`)
      setShowConfirmModal(false)
      setSelectedHandover(null)
      loadHandovers()
      setTimeout(() => setSuccessMessage(''), 5000)
    } catch (err) {
      setErrorMessage(err.response?.data?.error || 'Failed to confirm cash handover.')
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
            <h1 className="text-2xl font-bold text-gray-900">Cash Handovers</h1>
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800">
              Reconciliation
            </span>
          </div>
          <p className="text-sm text-gray-500 mt-1">
            Reconcile daily route cash collections against expected physical cash to catch shortages or discrepancies.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={loadHandovers}
            className="inline-flex items-center gap-1.5 px-3 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 shadow-sm"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>

          <button
            onClick={openCreateModal}
            className="inline-flex items-center gap-1.5 px-4 py-2 border border-transparent rounded-lg text-sm font-medium text-white bg-amber-600 hover:bg-amber-700 shadow-sm"
          >
            <Plus className="w-4 h-4" />
            Submit Cash Handover
          </button>
        </div>
      </div>

      {/* Messages */}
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

      {/* Handover Records Table */}
      <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-gray-500">
            <Loader2 className="w-8 h-8 animate-spin mx-auto text-amber-600 mb-2" />
            Loading cash handovers...
          </div>
        ) : handovers.length === 0 ? (
          <div className="p-12 text-center text-gray-500">
            <DollarSign className="w-12 h-12 text-gray-300 mx-auto mb-3" />
            <h3 className="text-base font-semibold text-gray-900">No cash handovers on record</h3>
            <p className="text-sm text-gray-500 mt-1">Salesmen submit handovers when delivering physical cash collections to the office.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="bg-gray-50 border-b border-gray-200 text-xs font-semibold text-gray-600 uppercase tracking-wider">
                  <th className="py-3 px-4">Handover #</th>
                  <th className="py-3 px-4">Date</th>
                  <th className="py-3 px-4">Salesman</th>
                  <th className="py-3 px-4 text-right">Expected (AED)</th>
                  <th className="py-3 px-4 text-right">Actual Handed (AED)</th>
                  <th className="py-3 px-4 text-right">Difference</th>
                  <th className="py-3 px-4 text-center">Status</th>
                  <th className="py-3 px-4">Received / Safe By</th>
                  <th className="py-3 px-4 text-center">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {handovers.map((h) => {
                  const diff = Number(h.difference || 0)
                  return (
                    <tr key={h.id} className="hover:bg-gray-50 transition-colors">
                      <td className="py-3 px-4 font-mono font-medium text-amber-700">
                        {h.handover_number}
                      </td>
                      <td className="py-3 px-4 text-gray-600 text-xs">{h.handover_date}</td>
                      <td className="py-3 px-4 font-medium text-gray-900">{h.salesman_name}</td>
                      <td className="py-3 px-4 text-right font-mono text-gray-800">
                        {Number(h.expected_cash).toFixed(2)}
                      </td>
                      <td className="py-3 px-4 text-right font-mono font-bold text-gray-900">
                        {Number(h.actual_cash).toFixed(2)}
                      </td>
                      <td className="py-3 px-4 text-right font-mono">
                        {diff === 0 ? (
                          <span className="text-emerald-600 font-semibold">0.00</span>
                        ) : diff < 0 ? (
                          <span className="text-rose-600 font-bold bg-rose-50 px-1.5 py-0.5 rounded">
                            {diff.toFixed(2)} (Short)
                          </span>
                        ) : (
                          <span className="text-blue-600 font-bold bg-blue-50 px-1.5 py-0.5 rounded">
                            +{diff.toFixed(2)} (Excess)
                          </span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-center">
                        <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                          h.status === 'CONFIRMED'
                            ? 'bg-emerald-100 text-emerald-800'
                            : h.status === 'DISCREPANCY'
                            ? 'bg-rose-100 text-rose-800'
                            : 'bg-amber-100 text-amber-800'
                        }`}>
                          {h.status}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-xs text-gray-600">
                        {h.received_by_name || '— Pending —'}
                      </td>
                      <td className="py-3 px-4 text-center">
                        <div className="flex items-center justify-center gap-1.5">
                          <button
                            title="View Payments Breakdown"
                            onClick={() => {
                              setSelectedHandover(h)
                              setShowDetailsModal(true)
                            }}
                            className="p-1.5 text-gray-600 hover:text-amber-600 hover:bg-amber-50 rounded"
                          >
                            <Eye className="w-4 h-4" />
                          </button>

                          {isManagerOrOwner && h.status === 'PENDING' && (
                            <button
                              title="Accept & Confirm Cash Handover"
                              onClick={() => {
                                setSelectedHandover(h)
                                setManagerConfirmNotes('')
                                setShowConfirmModal(true)
                              }}
                              className="px-2.5 py-1 text-xs font-medium bg-emerald-600 hover:bg-emerald-700 text-white rounded shadow-sm"
                            >
                              Confirm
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

      {/* CREATE HANDOVER MODAL */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl max-w-xl w-full p-6 shadow-2xl space-y-4 my-8">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h3 className="text-lg font-bold text-gray-900">Submit Cash Handover</h3>
                <p className="text-xs text-gray-500">Select collected cash receipts and submit physical cash.</p>
              </div>
              <button onClick={() => setShowCreateModal(false)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleCreateHandover} className="space-y-4">
              {/* Cash Collections List */}
              <div>
                <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                  Cash Collections to Hand Over ({selectedPaymentIds.length} of {unhandedPayments.length} selected)
                </label>
                {unhandedPayments.length === 0 ? (
                  <div className="p-4 bg-gray-50 border border-gray-200 rounded-lg text-xs text-gray-500 text-center">
                    No unhanded cash collections found for your user.
                  </div>
                ) : (
                  <div className="border border-gray-200 rounded-lg max-h-48 overflow-y-auto divide-y divide-gray-100">
                    {unhandedPayments.map((p) => {
                      const isSel = selectedPaymentIds.includes(p.id)
                      return (
                        <div
                          key={p.id}
                          onClick={() => togglePaymentSelection(p.id)}
                          className={`p-2.5 flex items-center justify-between cursor-pointer text-xs transition-colors ${
                            isSel ? 'bg-amber-50/70 hover:bg-amber-100/50' : 'bg-white hover:bg-gray-50'
                          }`}
                        >
                          <div className="flex items-center gap-2">
                            <input
                              type="checkbox"
                              checked={isSel}
                              onChange={() => {}}
                              className="rounded text-amber-600 focus:ring-amber-500"
                            />
                            <div>
                              <span className="font-mono font-medium text-gray-900">{p.payment_number}</span>
                              <span className="text-gray-400 ml-2">{p.customer_name}</span>
                            </div>
                          </div>
                          <span className="font-bold text-gray-900">{Number(p.amount).toFixed(2)} AED</span>
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>

              {/* Tally Summary Box */}
              <div className="bg-gray-50 p-3 rounded-xl border border-gray-200 grid grid-cols-2 gap-3 text-xs">
                <div>
                  <span className="text-gray-400 block">Expected System Cash</span>
                  <span className="font-bold text-gray-900 text-sm font-mono">
                    {expectedCashForSelected.toFixed(2)} AED
                  </span>
                </div>
                <div>
                  <span className="text-gray-400 block">Difference</span>
                  <span className={`font-bold font-mono text-sm ${
                    diffForSelected === 0
                      ? 'text-emerald-600'
                      : diffForSelected < 0
                      ? 'text-rose-600'
                      : 'text-blue-600'
                  }`}>
                    {diffForSelected.toFixed(2)} AED
                  </span>
                </div>
              </div>

              {/* Actual Cash Input */}
              <div>
                <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                  Actual Physical Cash Handed Over (AED) *
                </label>
                <input
                  type="number"
                  step="0.01"
                  required
                  placeholder="0.00"
                  value={actualCash}
                  onChange={(e) => setActualCash(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm font-bold focus:ring-2 focus:ring-amber-500 focus:outline-none"
                />
              </div>

              {/* Notes */}
              <div>
                <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                  Notes / Explanation
                </label>
                <textarea
                  rows={2}
                  placeholder="Required if there is a shortage or excess..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-amber-500 focus:outline-none"
                />
              </div>

              {/* Actions */}
              <div className="flex justify-end gap-3 pt-2 border-t">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting || selectedPaymentIds.length === 0}
                  className="inline-flex items-center gap-1.5 px-5 py-2 rounded-lg text-sm font-medium text-white bg-amber-600 hover:bg-amber-700 disabled:opacity-50 shadow-sm"
                >
                  {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
                  Submit Handover
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* CONFIRM HANDOVER MODAL (Manager) */}
      {showConfirmModal && selectedHandover && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center gap-3 text-emerald-600">
              <ShieldCheck className="w-8 h-8 flex-shrink-0" />
              <div>
                <h3 className="text-lg font-bold text-gray-900">Confirm Cash Handover</h3>
                <p className="text-xs text-gray-500">{selectedHandover.handover_number}</p>
              </div>
            </div>

            <div className="bg-gray-50 p-3 rounded-lg border border-gray-200 space-y-1 text-xs">
              <div className="flex justify-between">
                <span className="text-gray-500">Salesman:</span>
                <span className="font-semibold text-gray-800">{selectedHandover.salesman_name}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Expected Cash:</span>
                <span className="font-mono font-medium text-gray-800">{Number(selectedHandover.expected_cash).toFixed(2)} AED</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Actual Cash:</span>
                <span className="font-mono font-bold text-emerald-700">{Number(selectedHandover.actual_cash).toFixed(2)} AED</span>
              </div>
              {Number(selectedHandover.difference) !== 0 && (
                <div className="flex justify-between text-rose-600 font-bold">
                  <span>Discrepancy:</span>
                  <span>{Number(selectedHandover.difference).toFixed(2)} AED</span>
                </div>
              )}
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                Safe Verification Notes
              </label>
              <input
                type="text"
                placeholder="e.g. Verified into main office safe"
                value={managerConfirmNotes}
                onChange={(e) => setManagerConfirmNotes(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-emerald-500 focus:outline-none"
              />
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setShowConfirmModal(false)}
                className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={handleConfirmHandover}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium text-white bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 shadow-sm"
              >
                {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
                Confirm & Accept
              </button>
            </div>
          </div>
        </div>
      )}

      {/* DETAILS BREAKDOWN MODAL */}
      {showDetailsModal && selectedHandover && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h3 className="text-lg font-bold text-gray-900">{selectedHandover.handover_number}</h3>
                <p className="text-xs text-gray-500">Submitted by {selectedHandover.salesman_name} on {selectedHandover.handover_date}</p>
              </div>
              <button onClick={() => setShowDetailsModal(false)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="bg-gray-50 p-3 rounded-lg border border-gray-200 space-y-1 text-xs">
              <div className="flex justify-between">
                <span className="text-gray-500">Status:</span>
                <span className="font-semibold text-gray-900">{selectedHandover.status}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Expected:</span>
                <span className="font-mono">{Number(selectedHandover.expected_cash).toFixed(2)} AED</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Actual:</span>
                <span className="font-mono font-bold">{Number(selectedHandover.actual_cash).toFixed(2)} AED</span>
              </div>
              {selectedHandover.notes && (
                <div className="pt-1 text-gray-600 italic">
                  &quot;{selectedHandover.notes}&quot;
                </div>
              )}
            </div>

            <div>
              <h4 className="text-xs font-semibold text-gray-700 uppercase tracking-wider mb-2">
                Linked Cash Collections ({selectedHandover.payments?.length || 0})
              </h4>
              <div className="border border-gray-200 rounded-lg max-h-48 overflow-y-auto divide-y divide-gray-100 text-xs">
                {selectedHandover.payments && selectedHandover.payments.length > 0 ? (
                  selectedHandover.payments.map((p) => (
                    <div key={p.id} className="p-2.5 flex items-center justify-between bg-white hover:bg-gray-50">
                      <div>
                        <span className="font-mono font-bold text-gray-900">{p.payment_number}</span>
                        <span className="text-gray-400 ml-2">{p.customer_name}</span>
                      </div>
                      <span className="font-bold text-gray-900">{Number(p.amount).toFixed(2)} AED</span>
                    </div>
                  ))
                ) : (
                  <div className="p-3 text-center text-gray-400">No linked payments recorded.</div>
                )}
              </div>
            </div>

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
