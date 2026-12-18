/**
 * Credit Invoice Payment Collection Panel for Owner Dashboard.
 *
 * Displays all CREDIT invoices with search, status filters (Unpaid, Partially Paid, Paid),
 * invoice-specific payment history, and atomic partial/full payment collection.
 */
import { useState, useEffect, useCallback, useMemo } from 'react'
import { salesApi } from '../../api/sales'
import CollectInvoicePaymentModal from './CollectInvoicePaymentModal'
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

      {/* Universal Collect Payment & Receipt Printing Modal */}
      {selectedInvoice && (
        <CollectInvoicePaymentModal
          invoice={selectedInvoice}
          historyOnly={historyOnly}
          onClose={() => setSelectedInvoice(null)}
          onPaymentSaved={async () => {
            await loadCreditInvoices()
            onPaymentRecorded?.()
          }}
        />
      )}
    </div>
  )
}
