/**
 * Universal Invoice Payment Collection & Receipt Modal.
 *
 * Works with:
 *  - Manual & Automatic invoices
 *  - Credit & Partially Paid invoices
 *  - OWNER, ACCOUNTANT, and assigned SALESMAN roles
 *
 * Displays Payment History with Reprint (80mm Thermal & PDF) for every payment.
 */
import { useState, useEffect } from 'react'
import { paymentsApi } from '../../api/payments'
import { salesApi } from '../../api/sales'
import { useAuth } from '../../context/AuthContext'
import { printPaymentReceipt } from '../../utils/paymentReceiptPrint'
import {
  X,
  Loader2,
  CheckCircle2,
  AlertCircle,
  Printer,
  Download,
  DollarSign,
  History,
} from 'lucide-react'

function getUaeToday() {
  try {
    return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dubai' }).format(new Date())
  } catch {
    return new Date().toISOString().split('T')[0]
  }
}

function generateKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `PAY-UI-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`
}

export default function CollectInvoicePaymentModal({
  invoice,
  historyOnly = false,
  onClose,
  onPaymentSaved,
}) {
  const { user } = useAuth()
  const [liveInvoice, setLiveInvoice] = useState(invoice)
  const [amount, setAmount] = useState('')
  const [paymentMethod, setPaymentMethod] = useState('CASH')
  const [paymentDate, setPaymentDate] = useState(getUaeToday)
  const [referenceNumber, setReferenceNumber] = useState('')
  const [notes, setNotes] = useState('')
  const [idempotencyKey, setIdempotencyKey] = useState(generateKey)
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [completedReceipt, setCompletedReceipt] = useState(null)

  useEffect(() => {
    setLiveInvoice(invoice)
    const rem = Number(invoice?.outstanding_balance || 0)
    setAmount(rem > 0 ? rem.toFixed(2) : '')
    setIdempotencyKey(generateKey())
    setCompletedReceipt(null)
    setErrorMessage('')
    if (invoice?.id) {
      salesApi
        .getInvoice(invoice.id)
        .then((fresh) => {
          setLiveInvoice(fresh)
          const freshRem = Number(fresh?.outstanding_balance || 0)
          setAmount(freshRem > 0 ? freshRem.toFixed(2) : '')
        })
        .catch(() => {})
    }
  }, [invoice])

  if (!liveInvoice) return null

  const invoiceAmount = Number(liveInvoice.total_amount || 0)
  const alreadyPaid = Number(liveInvoice.total_paid || 0)
  const previouslyCredited = Number(liveInvoice.total_credited || 0)
  const remainingAmount = Number(liveInvoice.outstanding_balance || 0)

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (submitting) return

    const payNum = Number(amount)
    if (!payNum || payNum <= 0) {
      setErrorMessage('Amount Received must be greater than 0.00 AED.')
      return
    }
    if (payNum > remainingAmount + 0.001) {
      setErrorMessage(
        `Amount Received (${payNum.toFixed(2)} AED) cannot exceed Remaining Amount (${remainingAmount.toFixed(2)} AED).`
      )
      return
    }

    setSubmitting(true)
    setErrorMessage('')
    try {
      const formatted = payNum.toFixed(2)
      const savedPayment = await paymentsApi.createPayment({
        customer_id: liveInvoice.customer,
        amount: formatted,
        payment_method: paymentMethod,
        payment_date: paymentDate,
        reference_number: referenceNumber.trim(),
        notes: notes.trim() || `Collection for ${liveInvoice.invoice_number}`,
        idempotency_key: idempotencyKey,
        allocations: [{ invoice_id: liveInvoice.id, amount: formatted }],
      })

      const newRemaining = Math.max(0, remainingAmount - payNum)
      setCompletedReceipt({
        paymentId: savedPayment.id,
        companyName: liveInvoice.company_name || 'Jadeed Al Jazeera Egg Trading LLC',
        companyTrn: liveInvoice.company_trn || '',
        receiptNumber: savedPayment.payment_number,
        invoiceNumber: liveInvoice.invoice_number,
        customerName: liveInvoice.customer_name,
        customerTrn: liveInvoice.customer_trn || '',
        paymentDateTime: savedPayment.created_at
          ? new Date(savedPayment.created_at).toLocaleString()
          : paymentDate,
        paymentMethod: savedPayment.payment_method_display || paymentMethod,
        referenceNumber: referenceNumber.trim(),
        invoiceAmount,
        previouslyPaid: alreadyPaid,
        amountReceivedNow: payNum,
        remainingBalance: newRemaining,
        receivedBy: savedPayment.received_by_name || user?.full_name || user?.email || '',
      })

      const refreshed = await salesApi.getInvoice(liveInvoice.id).catch(() => null)
      if (refreshed) {
        setLiveInvoice(refreshed)
      }
      onPaymentSaved?.(savedPayment, refreshed)
    } catch (err) {
      const d = err.response?.data
      setErrorMessage(
        d?.allocations ||
          d?.amount ||
          d?.customer ||
          d?.detail ||
          (Array.isArray(d?.non_field_errors) ? d.non_field_errors[0] : null) ||
          'Failed to save payment.'
      )
    } finally {
      setSubmitting(false)
    }
  }

  const handlePrintHistorical = (alloc) => {
    printPaymentReceipt({
      companyName: liveInvoice.company_name || 'Jadeed Al Jazeera Egg Trading LLC',
      companyTrn: liveInvoice.company_trn || '',
      receiptNumber: alloc.payment_number,
      invoiceNumber: liveInvoice.invoice_number,
      customerName: liveInvoice.customer_name,
      customerTrn: liveInvoice.customer_trn || '',
      paymentDateTime: alloc.payment_date || '',
      paymentMethod: alloc.payment_method_display || alloc.payment_method,
      referenceNumber: alloc.reference_number || '',
      invoiceAmount,
      previouslyPaid: Number(alloc.previously_paid ?? 0),
      amountReceivedNow: Number(alloc.allocated_amount || 0),
      remainingBalance: Number(alloc.remaining_balance_after ?? 0),
      receivedBy: alloc.received_by_name || '',
    })
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-black/50 backdrop-blur-xs">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg overflow-hidden max-h-[92vh] flex flex-col">
        {/* Header */}
        <div className="p-4 sm:p-5 border-b border-slate-100 flex items-center justify-between bg-slate-50/70">
          <div>
            <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <DollarSign size={18} className="text-green-600" />
              {historyOnly ? 'Payment History & Receipts' : 'Collect Invoice Payment'}
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              {liveInvoice.invoice_number} &middot; {liveInvoice.customer_name}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-slate-400 hover:text-slate-600 p-1.5 rounded-lg hover:bg-slate-100 cursor-pointer"
          >
            <X size={18} />
          </button>
        </div>

        <div className="p-4 sm:p-5 space-y-4 overflow-y-auto">
          {/* Summary Cards */}
          <div className="grid grid-cols-3 gap-2 p-3 bg-slate-50 border border-slate-200 rounded-xl text-center text-xs">
            <div>
              <span className="text-slate-500 block text-[11px]">Invoice Amount</span>
              <span className="font-bold text-slate-900">{invoiceAmount.toFixed(2)} AED</span>
            </div>
            <div className="border-x border-slate-200">
              <span className="text-slate-500 block text-[11px]">Already Paid</span>
              <span className="font-bold text-emerald-700">{alreadyPaid.toFixed(2)} AED</span>
              {previouslyCredited > 0 && (
                <span className="block text-[10px] text-purple-700">
                  Credited: {previouslyCredited.toFixed(2)}
                </span>
              )}
            </div>
            <div>
              <span className="text-slate-500 block text-[11px]">Remaining Amount</span>
              <span className="font-extrabold text-amber-700">{remainingAmount.toFixed(2)} AED</span>
            </div>
          </div>

          {/* Success Receipt Banner */}
          {completedReceipt && (
            <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl space-y-3 text-xs">
              <div className="flex items-center gap-2 text-emerald-800 font-bold text-sm">
                <CheckCircle2 size={18} />
                <span>Payment Saved — {completedReceipt.receiptNumber}</span>
              </div>
              <div className="grid grid-cols-2 gap-1 text-emerald-900">
                <span>Amount Received:</span>
                <strong className="text-right">{completedReceipt.amountReceivedNow.toFixed(2)} AED</strong>
                <span>Remaining Balance:</span>
                <strong className="text-right">{completedReceipt.remainingBalance.toFixed(2)} AED</strong>
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => printPaymentReceipt(completedReceipt)}
                  className="inline-flex items-center gap-1.5 px-3 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold rounded-lg cursor-pointer"
                >
                  <Printer size={14} />
                  Print Receipt
                </button>
                <button
                  type="button"
                  onClick={() =>
                    paymentsApi.downloadPaymentReceiptPdf(
                      completedReceipt.paymentId,
                      completedReceipt.receiptNumber
                    )
                  }
                  className="inline-flex items-center gap-1.5 px-3 py-2 bg-white border border-emerald-300 text-emerald-800 hover:bg-emerald-100 font-semibold rounded-lg cursor-pointer"
                >
                  <Download size={14} />
                  Download PDF Receipt
                </button>
              </div>
            </div>
          )}

          {/* Payment Entry Form */}
          {!historyOnly && !completedReceipt && remainingAmount > 0 && (
            <form onSubmit={handleSubmit} className="space-y-3">
              {errorMessage && (
                <div className="flex items-center gap-2 p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                  <AlertCircle size={16} className="shrink-0" />
                  <span>{errorMessage}</span>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Amount Received (AED) *
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    max={remainingAmount}
                    required
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    className="w-full px-3 py-2.5 border border-green-300 rounded-lg text-sm font-bold text-slate-900"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Payment Method *
                  </label>
                  <select
                    value={paymentMethod}
                    onChange={(e) => setPaymentMethod(e.target.value)}
                    className="w-full px-3 py-2.5 border border-slate-300 rounded-lg text-sm bg-white"
                  >
                    <option value="CASH">Cash</option>
                    <option value="CARD">Card (POS)</option>
                    <option value="BANK_TRANSFER">Bank Transfer</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Payment Date *
                  </label>
                  <input
                    type="date"
                    required
                    value={paymentDate}
                    onChange={(e) => setPaymentDate(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Reference # (Optional)
                  </label>
                  <input
                    type="text"
                    placeholder="Receipt / Transfer ref"
                    value={referenceNumber}
                    onChange={(e) => setReferenceNumber(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Notes (Optional)</label>
                <input
                  type="text"
                  placeholder="Collection notes..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={onClose}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-1.5 px-5 py-2.5 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg shadow-xs disabled:opacity-50 cursor-pointer"
                >
                  {submitting ? <Loader2 size={14} className="animate-spin" /> : <CheckCircle2 size={14} />}
                  {submitting ? 'Saving...' : 'Save Payment'}
                </button>
              </div>
            </form>
          )}

          {/* Payment History with Reprint Receipt */}
          <div className="pt-2 border-t border-slate-100">
            <h4 className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-2 flex items-center gap-1.5">
              <History size={13} />
              Payment History ({liveInvoice.payment_allocations?.length || 0})
            </h4>
            {!liveInvoice.payment_allocations || liveInvoice.payment_allocations.length === 0 ? (
              <p className="text-xs text-slate-400 bg-slate-50 rounded-lg p-3 text-center">
                No payments recorded for this invoice yet.
              </p>
            ) : (
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {liveInvoice.payment_allocations.map((alloc) => (
                  <div
                    key={alloc.id}
                    className="p-2.5 bg-slate-50 border border-slate-200 rounded-lg text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                  >
                    <div>
                      <div className="font-mono font-bold text-slate-900">{alloc.payment_number}</div>
                      <div className="text-[11px] text-slate-500">
                        {alloc.payment_date} &middot; {alloc.payment_method_display || alloc.payment_method}
                        {alloc.received_by_name ? ` · By: ${alloc.received_by_name}` : ''}
                      </div>
                      {alloc.remaining_balance_after !== undefined && (
                        <div className="text-[11px] text-slate-600">
                          Remaining after payment: <strong>{Number(alloc.remaining_balance_after).toFixed(2)} AED</strong>
                        </div>
                      )}
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span className="font-bold text-emerald-700">
                        {Number(alloc.allocated_amount).toFixed(2)} AED
                      </span>
                      <button
                        type="button"
                        onClick={() => handlePrintHistorical(alloc)}
                        title="Print Thermal Receipt"
                        className="p-1.5 bg-white border border-slate-200 hover:bg-slate-100 rounded text-slate-700 cursor-pointer"
                      >
                        <Printer size={13} />
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          paymentsApi.downloadPaymentReceiptPdf(alloc.payment, alloc.payment_number)
                        }
                        title="Download PDF Receipt"
                        className="p-1.5 bg-white border border-slate-200 hover:bg-slate-100 rounded text-slate-700 cursor-pointer"
                      >
                        <Download size={13} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
