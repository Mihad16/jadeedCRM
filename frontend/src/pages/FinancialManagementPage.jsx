/**
 * Unified Financial Management Page — OWNER & ACCOUNTANT Only.
 *
 * Brings together:
 *  - Section A: Customer Account Overview
 *  - Section B: Invoice Management & Audited Corrections
 *  - Section C: Credit Invoice & Payment Collection
 *  - Section D: Customer Returns & Credit Notes
 *  - Section E: Financial Activity History (Paginated)
 */
import { useState, useEffect, useCallback, useMemo } from 'react'
import { financialManagementApi } from '../api/financialManagement'
import { salesApi } from '../api/sales'
import { paymentsApi } from '../api/payments'
import { inventoryApi } from '../api/inventory'
import { useAuth } from '../context/AuthContext'
import { SearchableSelect } from '../components/common/SearchableSelect'
import CreditInvoicesCollectionPanel from '../components/invoices/CreditInvoicesCollectionPanel'
import {
  Landmark,
  User,
  FileText,
  CreditCard,
  RotateCcw,
  History,
  Search,
  Loader2,
  AlertCircle,
  CheckCircle2,
  Download,
  Edit3,
  DollarSign,
  Plus,
  ClipboardCheck,
  ShieldCheck,
  X,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react'

function getUaeToday() {
  try {
    return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dubai' }).format(new Date())
  } catch {
    return new Date().toISOString().split('T')[0]
  }
}

function genKey(prefix = 'FM') {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`
}

export default function FinancialManagementPage() {
  const { isOwner } = useAuth()

  const [selectedCustomerId, setSelectedCustomerId] = useState('')
  const [overview, setOverview] = useState(null)
  const [overviewLoading, setOverviewLoading] = useState(false)
  const [activeSection, setActiveSection] = useState('account') // account | invoices | collection | returns | history
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Section B: Global / Customer Invoice Search
  const [invSearch, setInvSearch] = useState('')
  const [invStatus, setInvStatus] = useState('')
  const [invDate, setInvDate] = useState('')
  const [invoiceResults, setInvoiceResults] = useState([])
  const [invLoading, setInvLoading] = useState(false)
  const [selectedInvoice, setSelectedInvoice] = useState(null)

  // Invoice Correction Modal
  const [correctingInvoice, setCorrectingInvoice] = useState(null)
  const [correctForm, setCorrectForm] = useState({ edit_reason: '', notes: '', customer_trn: '' })
  const [correctSubmitting, setCorrectSubmitting] = useState(false)

  // Section C: Quick Record Payment Modal
  const [payingInvoice, setPayingInvoice] = useState(null)
  const [payAmount, setPayAmount] = useState('')
  const [payMethod, setPayMethod] = useState('CASH')
  const [payDate, setPayDate] = useState(getUaeToday)
  const [payRef, setPayRef] = useState('')
  const [payNotes, setPayNotes] = useState('')
  const [payKey, setPayKey] = useState(() => genKey('PAY'))
  const [paySubmitting, setPaySubmitting] = useState(false)

  // Section D: Customer Return Form & Actions
  const [warehouses, setWarehouses] = useState([])
  const [showReturnForm, setShowReturnForm] = useState(false)
  const [retInvoiceId, setRetInvoiceId] = useState('')
  const [retWarehouseId, setRetWarehouseId] = useState('')
  const [retReason, setRetReason] = useState('')
  const [retItems, setRetItems] = useState([])
  const [retSubmitting, setRetSubmitting] = useState(false)
  const [rejectModalCr, setRejectModalCr] = useState(null)
  const [rejectReason, setRejectReason] = useState('')
  const [reverseModalCr, setReverseModalCr] = useState(null)
  const [reverseReason, setReverseReason] = useState('')
  const [allocModalCr, setAllocModalCr] = useState(null)
  const [allocInvoiceId, setAllocInvoiceId] = useState('')
  const [allocAmount, setAllocAmount] = useState('')
  const [refundModalCr, setRefundModalCr] = useState(null)
  const [refundAmount, setRefundAmount] = useState('')
  const [refundMethod, setRefundMethod] = useState('CASH')

  // Section E: Pagination
  const [historyPage, setHistoryPage] = useState(1)
  const historyPageSize = 15

  const fetchCustomerOptions = useCallback(async (query) => {
    return await financialManagementApi.searchCustomers(query)
  }, [])

  const loadCustomerOverview = useCallback(async (custId) => {
    if (!custId) {
      setOverview(null)
      return
    }
    setOverviewLoading(true)
    setErrorMessage('')
    try {
      const data = await financialManagementApi.getCustomerOverview(custId)
      setOverview(data)
      setHistoryPage(1)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load customer financial overview.')
    } finally {
      setOverviewLoading(false)
    }
  }, [])

  useEffect(() => {
    if (selectedCustomerId) {
      loadCustomerOverview(selectedCustomerId)
    } else {
      setOverview(null)
    }
  }, [selectedCustomerId, loadCustomerOverview])

  useEffect(() => {
    inventoryApi
      .getWarehouses({ is_active: true })
      .then((list) => {
        const arr = Array.isArray(list) ? list : list.results || []
        setWarehouses(arr)
        if (arr[0]?.id) setRetWarehouseId(arr[0].id)
      })
      .catch(() => {})
  }, [])

  const loadGlobalInvoices = useCallback(async () => {
    setInvLoading(true)
    try {
      const params = {}
      if (invSearch.trim()) params.search = invSearch.trim()
      if (invStatus) params.status = invStatus
      if (invDate) params.invoice_date = invDate
      const data = await financialManagementApi.searchInvoices(params)
      setInvoiceResults(Array.isArray(data) ? data : [])
    } catch {
      setInvoiceResults([])
    } finally {
      setInvLoading(false)
    }
  }, [invSearch, invStatus, invDate])

  useEffect(() => {
    if (activeSection === 'invoices') {
      loadGlobalInvoices()
    }
  }, [activeSection, loadGlobalInvoices])

  const customerSummary = useMemo(() => {
    if (!overview) return null
    const invs = overview.invoices || []
    const unpaidCount = invs.filter((i) => i.status === 'ISSUED').length
    const partialCount = invs.filter((i) => i.status === 'PARTIALLY_PAID').length
    const returnsTotal = Number(overview.balance?.total_credit_notes || 0)
    const unappliedCredit = Number(overview.balance?.unapplied_customer_credit || 0)
    return {
      creditSales: Number(overview.balance?.total_credit_sales || 0),
      paymentsReceived: Number(overview.balance?.total_payments || 0),
      outstanding: Number(overview.balance?.outstanding_balance || 0),
      unpaidCount,
      partialCount,
      returnsTotal,
      unappliedCredit,
    }
  }, [overview])

  const handleOpenPayModal = (inv) => {
    setPayingInvoice(inv)
    setPayAmount(Number(inv.outstanding_balance || 0).toFixed(2))
    setPayMethod('CASH')
    setPayDate(getUaeToday())
    setPayRef('')
    setPayNotes('')
    setPayKey(genKey('PAY'))
    setErrorMessage('')
  }

  const handlePaySubmit = async (e) => {
    e.preventDefault()
    if (!payingInvoice || paySubmitting) return
    const num = Number(payAmount)
    const out = Number(payingInvoice.outstanding_balance || 0)
    if (!num || num <= 0 || num > out + 0.001) {
      setErrorMessage(`Enter a valid amount between 0.01 and ${out.toFixed(2)} AED.`)
      return
    }
    setPaySubmitting(true)
    setErrorMessage('')
    setSuccessMessage('')
    try {
      await paymentsApi.createPayment({
        customer_id: payingInvoice.customer,
        amount: num.toFixed(2),
        payment_method: payMethod,
        payment_date: payDate,
        reference_number: payRef.trim(),
        notes: payNotes.trim() || `Collection for ${payingInvoice.invoice_number}`,
        idempotency_key: payKey,
        allocations: [{ invoice_id: payingInvoice.id, amount: num.toFixed(2) }],
      })
      setSuccessMessage(`Recorded ${num.toFixed(2)} AED against ${payingInvoice.invoice_number}.`)
      setPayingInvoice(null)
      if (selectedCustomerId) await loadCustomerOverview(selectedCustomerId)
      if (activeSection === 'invoices') await loadGlobalInvoices()
    } catch (err) {
      const d = err.response?.data
      setErrorMessage(d?.allocations || d?.amount || d?.detail || 'Failed to record payment.')
    } finally {
      setPaySubmitting(false)
    }
  }

  const handleCorrectSubmit = async (e) => {
    e.preventDefault()
    if (!correctingInvoice) return
    setCorrectSubmitting(true)
    setErrorMessage('')
    setSuccessMessage('')
    try {
      await financialManagementApi.correctInvoice(correctingInvoice.id, {
        edit_reason: correctForm.edit_reason.trim(),
        notes: correctForm.notes,
        customer_trn: correctForm.customer_trn,
      })
      setSuccessMessage(`Audited correction saved for ${correctingInvoice.invoice_number}.`)
      setCorrectingInvoice(null)
      if (selectedCustomerId) await loadCustomerOverview(selectedCustomerId)
      if (activeSection === 'invoices') await loadGlobalInvoices()
    } catch (err) {
      const d = err.response?.data
      setErrorMessage(d?.detail || d?.edit_reason || 'Cannot apply invoice correction.')
    } finally {
      setCorrectSubmitting(false)
    }
  }

  const handleSelectReturnInvoice = (invId) => {
    setRetInvoiceId(invId)
    const inv = (overview?.invoices || []).find((i) => i.id === invId)
    if (inv?.items) {
      setRetItems(
        inv.items.map((it) => ({
          invoice_item_id: it.id,
          product_name: it.product_name,
          max_qty: it.quantity,
          unit_price: it.unit_price,
          good_quantity: 0,
          damaged_quantity: 0,
        }))
      )
    } else {
      setRetItems([])
    }
  }

  const handleCreateReturn = async (e) => {
    e.preventDefault()
    const validLines = retItems
      .filter((it) => Number(it.good_quantity) > 0 || Number(it.damaged_quantity) > 0)
      .map((it) => ({
        invoice_item_id: it.invoice_item_id,
        good_quantity: Number(it.good_quantity) || 0,
        damaged_quantity: Number(it.damaged_quantity) || 0,
      }))
    if (validLines.length === 0) {
      setErrorMessage('Enter at least 1 good or damaged unit to return.')
      return
    }
    setRetSubmitting(true)
    setErrorMessage('')
    setSuccessMessage('')
    try {
      const created = await financialManagementApi.createCustomerReturn({
        customer_id: selectedCustomerId,
        invoice_id: retInvoiceId,
        warehouse_id: retWarehouseId,
        reason: retReason.trim(),
        idempotency_key: genKey('CRET'),
        items: validLines,
      })
      setSuccessMessage(`Customer Return ${created.return_number} created (${created.credit_total_amount} AED).`)
      setShowReturnForm(false)
      setRetReason('')
      setRetInvoiceId('')
      setRetItems([])
      await loadCustomerOverview(selectedCustomerId)
    } catch (err) {
      const d = err.response?.data
      setErrorMessage(
        d?.detail || (Array.isArray(d?.items) ? d.items[0] : d?.items) || d?.reason || 'Failed to create return.'
      )
    } finally {
      setRetSubmitting(false)
    }
  }

  const handleVerifyReturn = async (cr) => {
    setErrorMessage('')
    setSuccessMessage('')
    try {
      await financialManagementApi.verifyCustomerReturn(cr.id, {})
      setSuccessMessage(`Customer Return ${cr.return_number} marked physically verified.`)
      await loadCustomerOverview(selectedCustomerId)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to verify customer return.')
    }
  }

  const handleApproveReturn = async (cr) => {
    if (!window.confirm(`Approve ${cr.return_number} and issue Credit Note (${cr.credit_total_amount} AED)?`)) return
    setErrorMessage('')
    setSuccessMessage('')
    try {
      const res = await financialManagementApi.approveCustomerReturn(cr.id, {})
      setSuccessMessage(
        `Credit Note ${res.credit_note_number} approved (${res.credit_total_amount} AED). Stock and customer balance updated.`
      )
      await loadCustomerOverview(selectedCustomerId)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to approve customer return.')
    }
  }

  const handleRejectReturn = async (e) => {
    e.preventDefault()
    if (!rejectModalCr) return
    setErrorMessage('')
    try {
      await financialManagementApi.rejectCustomerReturn(rejectModalCr.id, { rejection_reason: rejectReason })
      setSuccessMessage(`Customer Return ${rejectModalCr.return_number} rejected.`)
      setRejectModalCr(null)
      setRejectReason('')
      await loadCustomerOverview(selectedCustomerId)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to reject customer return.')
    }
  }

  const handleReverseReturn = async (e) => {
    e.preventDefault()
    if (!reverseModalCr) return
    setErrorMessage('')
    try {
      await financialManagementApi.reverseCustomerReturn(reverseModalCr.id, { reason: reverseReason })
      setSuccessMessage(`Customer Return ${reverseModalCr.return_number} reversed.`)
      setReverseModalCr(null)
      setReverseReason('')
      await loadCustomerOverview(selectedCustomerId)
    } catch (err) {
      const d = err.response?.data
      setErrorMessage(
        d?.detail || d?.status || (Array.isArray(d?.non_field_errors) ? d.non_field_errors[0] : null) || 'Failed to reverse customer return.'
      )
    }
  }

  const handleAllocateCredit = async (e) => {
    e.preventDefault()
    if (!allocModalCr) return
    setErrorMessage('')
    try {
      await financialManagementApi.allocateCustomerCredit(allocModalCr.id, {
        invoice_id: allocInvoiceId,
        amount: allocAmount,
        idempotency_key: genKey('CAL'),
      })
      setSuccessMessage(`Allocated ${allocAmount} AED credit from ${allocModalCr.credit_note_number}.`)
      setAllocModalCr(null)
      await loadCustomerOverview(selectedCustomerId)
    } catch (err) {
      const d = err.response?.data
      setErrorMessage(d?.amount || d?.invoice_id || d?.detail || 'Failed to allocate credit.')
    }
  }

  const handleRefundCredit = async (e) => {
    e.preventDefault()
    if (!refundModalCr) return
    setErrorMessage('')
    try {
      await financialManagementApi.refundCustomerCredit(refundModalCr.id, {
        amount: refundAmount,
        payment_method: refundMethod,
        idempotency_key: genKey('REF'),
      })
      setSuccessMessage(`Refunded ${refundAmount} AED for ${refundModalCr.credit_note_number}.`)
      setRefundModalCr(null)
      await loadCustomerOverview(selectedCustomerId)
    } catch (err) {
      const d = err.response?.data
      setErrorMessage(d?.amount || d?.detail || 'Failed to record refund.')
    }
  }

  const statementLines = overview?.statement?.transactions || []
  const totalHistoryPages = Math.max(1, Math.ceil(statementLines.length / historyPageSize))
  const pagedLines = statementLines.slice((historyPage - 1) * historyPageSize, historyPage * historyPageSize)

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2.5">
            <Landmark className="text-green-600" size={28} />
            Financial Management
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Unified customer accounts, credit invoices, payment collections, returns &amp; credit notes, and audit history.
          </p>
        </div>
      </div>

      {/* Top Customer / Invoice Search */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs space-y-3">
        <label className="block text-xs font-bold uppercase tracking-wider text-slate-500">
          Search customer name, phone, customer code or invoice number
        </label>
        <SearchableSelect
          value={selectedCustomerId}
          onChange={(val) => setSelectedCustomerId(val)}
          fetchOptions={fetchCustomerOptions}
          getOptionValue={(c) => c.id}
          getOptionLabel={(c) => `${c.name} (${c.customer_code})`}
          getOptionSubtext={(c) => `${c.phone || ''} · Outstanding: ${Number(c.outstanding_balance || 0).toFixed(2)} AED`}
          placeholder="Search customer name, phone, customer code or invoice number..."
          searchPlaceholder="Type customer name, phone, code, or INV-..."
          allowClear
        />
      </div>

      {errorMessage && (
        <div className="flex items-center gap-3 p-4 bg-red-50 border border-red-200 text-red-700 rounded-xl text-sm">
          <AlertCircle size={18} className="shrink-0" />
          <span className="flex-1">{errorMessage}</span>
          <button type="button" onClick={() => setErrorMessage('')} className="cursor-pointer">
            <X size={16} />
          </button>
        </div>
      )}
      {successMessage && (
        <div className="flex items-center gap-3 p-4 bg-green-50 border border-green-200 text-green-700 rounded-xl text-sm">
          <CheckCircle2 size={18} className="shrink-0" />
          <span className="flex-1">{successMessage}</span>
          <button type="button" onClick={() => setSuccessMessage('')} className="cursor-pointer">
            <X size={16} />
          </button>
        </div>
      )}

      {/* Section Navigation Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-2">
        {[
          { id: 'account', label: 'A. Customer Account', icon: User },
          { id: 'invoices', label: 'B. Invoice Management', icon: FileText },
          { id: 'collection', label: 'C. Credit Collection', icon: CreditCard },
          { id: 'returns', label: 'D. Customer Returns & Credit Notes', icon: RotateCcw },
          { id: 'history', label: 'E. Financial Activity History', icon: History },
        ].map((tab) => {
          const Icon = tab.icon
          const active = activeSection === tab.id
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveSection(tab.id)}
              className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold transition cursor-pointer ${
                active
                  ? 'bg-green-600 text-white shadow-xs'
                  : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
              }`}
            >
              <Icon size={14} />
              <span>{tab.label}</span>
            </button>
          )
        })}
      </div>

      {/* Customer Summary Cards (only shown when customer selected) */}
      {selectedCustomerId && customerSummary && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <div className="bg-white rounded-xl border border-slate-200 p-3.5">
            <span className="text-[11px] font-semibold text-slate-500 uppercase">Total Credit Sales</span>
            <p className="text-lg font-extrabold text-slate-900 mt-1">{customerSummary.creditSales.toFixed(2)} AED</p>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-3.5">
            <span className="text-[11px] font-semibold text-slate-500 uppercase">Payments Received</span>
            <p className="text-lg font-extrabold text-emerald-700 mt-1">
              {customerSummary.paymentsReceived.toFixed(2)} AED
            </p>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-3.5">
            <span className="text-[11px] font-semibold text-slate-500 uppercase">Current Outstanding</span>
            <p className="text-lg font-extrabold text-amber-700 mt-1">{customerSummary.outstanding.toFixed(2)} AED</p>
          </div>
          {customerSummary.unpaidCount > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-3.5">
              <span className="text-[11px] font-semibold text-slate-500 uppercase">Unpaid Invoices</span>
              <p className="text-lg font-extrabold text-slate-900 mt-1">{customerSummary.unpaidCount}</p>
            </div>
          )}
          {customerSummary.partialCount > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-3.5">
              <span className="text-[11px] font-semibold text-slate-500 uppercase">Partially Paid</span>
              <p className="text-lg font-extrabold text-blue-700 mt-1">{customerSummary.partialCount}</p>
            </div>
          )}
          {customerSummary.returnsTotal > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-3.5">
              <span className="text-[11px] font-semibold text-slate-500 uppercase">Credit Notes</span>
              <p className="text-lg font-extrabold text-purple-700 mt-1">
                {customerSummary.returnsTotal.toFixed(2)} AED
              </p>
            </div>
          )}
          {customerSummary.unappliedCredit > 0 && (
            <div className="bg-emerald-50 rounded-xl border border-emerald-200 p-3.5">
              <span className="text-[11px] font-semibold text-emerald-700 uppercase">Unapplied Credit</span>
              <p className="text-lg font-extrabold text-emerald-800 mt-1">
                {customerSummary.unappliedCredit.toFixed(2)} AED
              </p>
            </div>
          )}
        </div>
      )}

      {/* SECTION A: CUSTOMER ACCOUNT */}
      {activeSection === 'account' && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-5">
          {!selectedCustomerId ? (
            <div className="p-10 text-center text-slate-400 text-sm">
              Select a customer from the search bar above to view their financial account, open invoices, and payments.
            </div>
          ) : overviewLoading ? (
            <div className="p-10 text-center text-slate-400">
              <Loader2 size={28} className="animate-spin mx-auto text-green-600 mb-2" />
              <p className="text-xs">Loading customer account...</p>
            </div>
          ) : (
            overview && (
              <>
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-4">
                  <div>
                    <h2 className="text-lg font-bold text-slate-900">{overview.customer.name}</h2>
                    <p className="text-xs text-slate-500">
                      Code: <strong className="font-mono">{overview.customer.customer_code}</strong> &middot; Phone:{' '}
                      {overview.customer.phone || '—'} &middot; Area: {overview.customer.area || '—'}
                    </p>
                  </div>
                  <div className="text-left sm:text-right">
                    <span className="text-[11px] text-slate-400 uppercase font-semibold">Outstanding Balance</span>
                    <p className="text-xl font-black text-amber-700">
                      {Number(overview.balance?.outstanding_balance || 0).toFixed(2)} AED
                    </p>
                  </div>
                </div>

                <div>
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">
                    Open Invoices (Unpaid &amp; Partially Paid)
                  </h3>
                  {(overview.invoices || []).filter((i) => Number(i.outstanding_balance) > 0).length === 0 ? (
                    <p className="text-xs text-slate-400 py-4">No open invoices for this customer.</p>
                  ) : (
                    <div className="overflow-x-auto border border-slate-100 rounded-xl">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-slate-50 text-[11px] font-semibold text-slate-500 uppercase">
                          <tr>
                            <th className="px-3 py-2">Invoice #</th>
                            <th className="px-3 py-2">Date</th>
                            <th className="px-3 py-2 text-right">Original</th>
                            <th className="px-3 py-2 text-right">Paid</th>
                            <th className="px-3 py-2 text-right">Outstanding</th>
                            <th className="px-3 py-2 text-right">Action</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {overview.invoices
                            .filter((i) => Number(i.outstanding_balance) > 0)
                            .map((inv) => (
                              <tr key={inv.id}>
                                <td className="px-3 py-2 font-mono font-bold text-slate-900">{inv.invoice_number}</td>
                                <td className="px-3 py-2 text-slate-600">{inv.invoice_date}</td>
                                <td className="px-3 py-2 text-right">{Number(inv.total_amount).toFixed(2)} AED</td>
                                <td className="px-3 py-2 text-right text-emerald-700 font-semibold">
                                  {Number(inv.total_paid).toFixed(2)} AED
                                </td>
                                <td className="px-3 py-2 text-right text-amber-700 font-bold">
                                  {Number(inv.outstanding_balance).toFixed(2)} AED
                                </td>
                                <td className="px-3 py-2 text-right">
                                  <button
                                    type="button"
                                    onClick={() => handleOpenPayModal(inv)}
                                    className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-semibold bg-green-600 hover:bg-green-700 text-white rounded-lg cursor-pointer"
                                  >
                                    <DollarSign size={12} /> Record Payment
                                  </button>
                                </td>
                              </tr>
                            ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </>
            )
          )}
        </div>
      )}

      {/* SECTION B: INVOICE MANAGEMENT */}
      {activeSection === 'invoices' && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="relative">
              <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={invSearch}
                onChange={(e) => setInvSearch(e.target.value)}
                placeholder="Search invoice #, customer name or code..."
                className="w-full pl-9 pr-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs"
              />
            </div>
            <select
              value={invStatus}
              onChange={(e) => setInvStatus(e.target.value)}
              className="px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs"
            >
              <option value="">All Payment Statuses</option>
              <option value="ISSUED">Unpaid</option>
              <option value="PARTIALLY_PAID">Partially Paid</option>
              <option value="PAID">Fully Paid</option>
            </select>
            <input
              type="date"
              value={invDate}
              onChange={(e) => setInvDate(e.target.value)}
              className="px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs"
            />
          </div>

          {invLoading ? (
            <div className="p-8 text-center text-slate-400 text-xs">
              <Loader2 size={22} className="animate-spin mx-auto text-green-600 mb-2" /> Loading invoices...
            </div>
          ) : (
            <div className="overflow-x-auto border border-slate-100 rounded-xl">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-[11px] font-semibold text-slate-500 uppercase">
                  <tr>
                    <th className="px-3 py-2">Invoice # &amp; Date</th>
                    <th className="px-3 py-2">Customer</th>
                    <th className="px-3 py-2">Mode</th>
                    <th className="px-3 py-2 text-right">Total (VAT)</th>
                    <th className="px-3 py-2 text-right">Outstanding</th>
                    <th className="px-3 py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {invoiceResults.map((inv) => (
                    <tr key={inv.id} className="hover:bg-slate-50">
                      <td className="px-3 py-2.5">
                        <div className="font-mono font-bold text-slate-900">{inv.invoice_number}</div>
                        <div className="text-[11px] text-slate-500">{inv.invoice_date}</div>
                      </td>
                      <td className="px-3 py-2.5 font-medium text-slate-800">{inv.customer_name}</td>
                      <td className="px-3 py-2.5">
                        <span className="px-2 py-0.5 rounded bg-slate-100 text-[11px] font-semibold">
                          {inv.payment_mode}
                        </span>
                      </td>
                      <td className="px-3 py-2.5 text-right font-semibold">
                        {Number(inv.total_amount).toFixed(2)} AED
                        <div className="text-[10px] text-slate-400">VAT: {Number(inv.tax_amount).toFixed(2)}</div>
                      </td>
                      <td className="px-3 py-2.5 text-right font-bold text-amber-700">
                        {Number(inv.outstanding_balance).toFixed(2)} AED
                      </td>
                      <td className="px-3 py-2.5 text-right space-x-1.5">
                        <button
                          type="button"
                          onClick={() => setSelectedInvoice(inv)}
                          className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 rounded text-[11px] font-semibold cursor-pointer"
                        >
                          Details
                        </button>
                        <button
                          type="button"
                          onClick={() => salesApi.downloadInvoicePdf(inv.id, inv.invoice_number)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 bg-blue-50 text-blue-700 hover:bg-blue-100 rounded text-[11px] font-semibold cursor-pointer"
                        >
                          <Download size={11} /> PDF
                        </button>
                        {inv.source === 'MANUAL' && inv.status !== 'PAID' && inv.status !== 'CANCELLED' && (
                          <button
                            type="button"
                            onClick={() => {
                              setCorrectingInvoice(inv)
                              setCorrectForm({ edit_reason: '', notes: inv.notes || '', customer_trn: inv.customer_trn || '' })
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1 bg-amber-50 text-amber-800 hover:bg-amber-100 rounded text-[11px] font-semibold cursor-pointer"
                          >
                            <Edit3 size={11} /> Correct
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* SECTION C: CREDIT INVOICE & PAYMENT COLLECTION */}
      {activeSection === 'collection' && (
        <CreditInvoicesCollectionPanel
          onPaymentRecorded={() => {
            if (selectedCustomerId) loadCustomerOverview(selectedCustomerId)
          }}
        />
      )}

      {/* SECTION D: CUSTOMER RETURNS & CREDIT NOTES */}
      {activeSection === 'returns' && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-base font-bold text-slate-900">Customer Returns &amp; Credit Notes</h2>
              <p className="text-xs text-slate-500">
                Customer sales returns linked to original invoices. Good stock returns to warehouse; damaged stock is quarantined.
              </p>
            </div>
            {selectedCustomerId && (
              <button
                type="button"
                onClick={() => setShowReturnForm((prev) => !prev)}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg cursor-pointer self-start"
              >
                <Plus size={14} /> New Customer Return
              </button>
            )}
          </div>

          {!selectedCustomerId ? (
            <p className="text-xs text-slate-400 text-center py-8">
              Select a customer above to create or review customer returns and credit notes.
            </p>
          ) : (
            <>
              {showReturnForm && (
                <form onSubmit={handleCreateReturn} className="p-4 rounded-xl border border-slate-200 bg-slate-50 space-y-3">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Original Invoice *</label>
                      <select
                        required
                        value={retInvoiceId}
                        onChange={(e) => handleSelectReturnInvoice(e.target.value)}
                        className="w-full px-3 py-2 bg-white border border-slate-200 rounded-lg text-xs"
                      >
                        <option value="">Select Invoice...</option>
                        {(overview?.invoices || [])
                          .filter((i) => i.status !== 'CANCELLED')
                          .map((i) => (
                            <option key={i.id} value={i.id}>
                              {i.invoice_number} ({i.invoice_date}) — {Number(i.total_amount).toFixed(2)} AED
                            </option>
                          ))}
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Return Warehouse *</label>
                      <select
                        required
                        value={retWarehouseId}
                        onChange={(e) => setRetWarehouseId(e.target.value)}
                        className="w-full px-3 py-2 bg-white border border-slate-200 rounded-lg text-xs"
                      >
                        {warehouses.map((w) => (
                          <option key={w.id} value={w.id}>
                            {w.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  {retItems.length > 0 && (
                    <div className="overflow-x-auto border border-slate-200 rounded-lg bg-white">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-slate-50 text-[11px] font-semibold text-slate-500 uppercase">
                          <tr>
                            <th className="px-3 py-2">Product</th>
                            <th className="px-3 py-2 text-right">Invoiced Qty</th>
                            <th className="px-3 py-2 text-right">Good Return</th>
                            <th className="px-3 py-2 text-right">Damaged Return</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {retItems.map((it, idx) => (
                            <tr key={it.invoice_item_id}>
                              <td className="px-3 py-2 font-medium text-slate-900">{it.product_name}</td>
                              <td className="px-3 py-2 text-right text-slate-500">{it.max_qty}</td>
                              <td className="px-3 py-2 text-right">
                                <input
                                  type="number"
                                  min="0"
                                  max={it.max_qty}
                                  value={it.good_quantity}
                                  onChange={(e) => {
                                    const next = [...retItems]
                                    next[idx] = { ...next[idx], good_quantity: e.target.value }
                                    setRetItems(next)
                                  }}
                                  className="w-20 px-2 py-1 border border-emerald-300 rounded text-right font-bold"
                                />
                              </td>
                              <td className="px-3 py-2 text-right">
                                <input
                                  type="number"
                                  min="0"
                                  max={it.max_qty}
                                  value={it.damaged_quantity}
                                  onChange={(e) => {
                                    const next = [...retItems]
                                    next[idx] = { ...next[idx], damaged_quantity: e.target.value }
                                    setRetItems(next)
                                  }}
                                  className="w-20 px-2 py-1 border border-red-300 rounded text-right font-bold"
                                />
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Return Reason *</label>
                    <input
                      type="text"
                      required
                      placeholder="e.g. Damaged on delivery / Customer over-ordered"
                      value={retReason}
                      onChange={(e) => setRetReason(e.target.value)}
                      className="w-full px-3 py-2 bg-white border border-slate-200 rounded-lg text-xs"
                    />
                  </div>

                  <div className="flex justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => setShowReturnForm(false)}
                      className="px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-200 rounded-lg cursor-pointer"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      disabled={retSubmitting}
                      className="px-4 py-1.5 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg cursor-pointer disabled:opacity-50"
                    >
                      {retSubmitting ? 'Submitting...' : 'Submit Customer Return'}
                    </button>
                  </div>
                </form>
              )}

              {(overview?.customer_returns || []).length === 0 ? (
                <p className="text-xs text-slate-400 text-center py-6">No customer returns recorded for this customer.</p>
              ) : (
                <div className="space-y-2.5">
                  {overview.customer_returns.map((cr) => (
                    <div key={cr.id} className="p-4 border border-slate-200 rounded-xl space-y-2 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-bold text-slate-900">{cr.return_number}</span>
                          {cr.credit_note_number && (
                            <span className="font-mono px-2 py-0.5 bg-purple-50 text-purple-800 border border-purple-200 rounded font-bold">
                              {cr.credit_note_number}
                            </span>
                          )}
                          <span className="px-2 py-0.5 rounded-full bg-slate-100 font-semibold text-[11px]">
                            {cr.status_display}
                          </span>
                        </div>
                        <span className="font-bold text-slate-900">
                          Credit: {Number(cr.credit_total_amount).toFixed(2)} AED (VAT: {Number(cr.credit_tax_amount).toFixed(2)})
                        </span>
                      </div>
                      <p className="text-slate-600">
                        Invoice: <strong>{cr.invoice_number}</strong> &middot; Reason: {cr.reason}
                      </p>
                      <div className="flex flex-wrap gap-2 pt-1">
                        {cr.status === 'PENDING_VERIFICATION' && (
                          <button
                            type="button"
                            onClick={() => handleVerifyReturn(cr)}
                            className="inline-flex items-center gap-1 px-3 py-1 bg-blue-50 text-blue-700 border border-blue-200 rounded-lg font-semibold cursor-pointer"
                          >
                            <ClipboardCheck size={13} /> Verify Physical Return
                          </button>
                        )}
                        {isOwner && ['PENDING_VERIFICATION', 'PENDING_APPROVAL'].includes(cr.status) && (
                          <>
                            <button
                              type="button"
                              onClick={() => handleApproveReturn(cr)}
                              className="inline-flex items-center gap-1 px-3 py-1 bg-green-600 text-white rounded-lg font-semibold cursor-pointer"
                            >
                              <ShieldCheck size={13} /> Approve &amp; Issue Credit Note
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setRejectModalCr(cr)
                                setRejectReason('')
                              }}
                              className="inline-flex items-center gap-1 px-3 py-1 bg-red-50 text-red-700 border border-red-200 rounded-lg font-semibold cursor-pointer"
                            >
                              <X size={13} /> Reject
                            </button>
                          </>
                        )}
                        {cr.status === 'APPROVED' && Number(cr.remaining_unapplied_credit || 0) > 0 && (
                          <>
                            <button
                              type="button"
                              onClick={() => {
                                setAllocModalCr(cr)
                                setAllocInvoiceId('')
                                setAllocAmount(Number(cr.remaining_unapplied_credit).toFixed(2))
                              }}
                              className="inline-flex items-center gap-1 px-3 py-1 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded-lg font-semibold cursor-pointer"
                            >
                              <DollarSign size={13} /> Allocate Credit ({Number(cr.remaining_unapplied_credit).toFixed(2)} AED)
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setRefundModalCr(cr)
                                setRefundAmount(Number(cr.remaining_unapplied_credit).toFixed(2))
                                setRefundMethod('CASH')
                              }}
                              className="inline-flex items-center gap-1 px-3 py-1 bg-purple-50 text-purple-700 border border-purple-200 rounded-lg font-semibold cursor-pointer"
                            >
                              <CreditCard size={13} /> Refund Payout
                            </button>
                          </>
                        )}
                        {isOwner && cr.status === 'APPROVED' && (
                          <button
                            type="button"
                            onClick={() => {
                              setReverseModalCr(cr)
                              setReverseReason('')
                            }}
                            className="inline-flex items-center gap-1 px-3 py-1 bg-slate-100 text-slate-700 rounded-lg font-semibold cursor-pointer"
                          >
                            <RotateCcw size={13} /> Reverse
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* SECTION E: FINANCIAL ACTIVITY HISTORY */}
      {activeSection === 'history' && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
          {!selectedCustomerId ? (
            <p className="text-xs text-slate-400 text-center py-8">
              Select a customer above to view their chronological financial activity history.
            </p>
          ) : statementLines.length === 0 ? (
            <p className="text-xs text-slate-400 text-center py-8">No financial activity recorded yet.</p>
          ) : (
            <>
              <div className="overflow-x-auto border border-slate-100 rounded-xl">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-[11px] font-semibold text-slate-500 uppercase">
                    <tr>
                      <th className="px-3 py-2">Date</th>
                      <th className="px-3 py-2">Type &amp; Ref</th>
                      <th className="px-3 py-2">Description</th>
                      <th className="px-3 py-2">Recorded By</th>
                      <th className="px-3 py-2 text-right">Debit</th>
                      <th className="px-3 py-2 text-right">Credit</th>
                      <th className="px-3 py-2 text-right">Balance</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {pagedLines.map((line, i) => (
                      <tr key={`${line.reference}-${i}`}>
                        <td className="px-3 py-2 text-slate-600">{line.date}</td>
                        <td className="px-3 py-2">
                          <span className="font-mono font-bold text-slate-900">{line.reference}</span>
                          <div className="text-[10px] text-slate-400">{line.category}</div>
                        </td>
                        <td className="px-3 py-2 text-slate-700">{line.description}</td>
                        <td className="px-3 py-2 text-slate-500">{line.recorded_by || '—'}</td>
                        <td className="px-3 py-2 text-right font-medium text-slate-800">
                          {Number(line.debit) > 0 ? `${Number(line.debit).toFixed(2)}` : '—'}
                        </td>
                        <td className="px-3 py-2 text-right font-semibold text-emerald-700">
                          {Number(line.credit) > 0 ? `${Number(line.credit).toFixed(2)}` : '—'}
                        </td>
                        <td className="px-3 py-2 text-right font-bold text-slate-900">
                          {Number(line.balance).toFixed(2)} AED
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {totalHistoryPages > 1 && (
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>
                    Page {historyPage} of {totalHistoryPages} ({statementLines.length} entries)
                  </span>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      disabled={historyPage <= 1}
                      onClick={() => setHistoryPage((p) => p - 1)}
                      className="p-1.5 rounded border border-slate-200 disabled:opacity-40 cursor-pointer"
                    >
                      <ChevronLeft size={14} />
                    </button>
                    <button
                      type="button"
                      disabled={historyPage >= totalHistoryPages}
                      onClick={() => setHistoryPage((p) => p + 1)}
                      className="p-1.5 rounded border border-slate-200 disabled:opacity-40 cursor-pointer"
                    >
                      <ChevronRight size={14} />
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Invoice Details Modal */}
      {selectedInvoice && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg overflow-hidden max-h-[90vh] flex flex-col">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">{selectedInvoice.invoice_number}</h3>
                <p className="text-xs text-slate-500">
                  {selectedInvoice.customer_name} &middot; {selectedInvoice.invoice_date} &middot;{' '}
                  {selectedInvoice.payment_mode}
                </p>
              </div>
              <button type="button" onClick={() => setSelectedInvoice(null)} className="text-slate-400 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <div className="p-5 space-y-4 overflow-y-auto text-xs">
              <div className="grid grid-cols-3 gap-2 p-3 bg-slate-50 rounded-xl text-center">
                <div>
                  <span className="text-slate-400 block">Original</span>
                  <strong className="text-slate-900">{Number(selectedInvoice.total_amount).toFixed(2)} AED</strong>
                </div>
                <div>
                  <span className="text-slate-400 block">Paid</span>
                  <strong className="text-emerald-700">{Number(selectedInvoice.total_paid).toFixed(2)} AED</strong>
                </div>
                <div>
                  <span className="text-slate-400 block">Outstanding</span>
                  <strong className="text-amber-700">{Number(selectedInvoice.outstanding_balance).toFixed(2)} AED</strong>
                </div>
              </div>
              <div>
                <h4 className="font-bold text-slate-700 uppercase mb-1.5">Items</h4>
                <div className="space-y-1">
                  {(selectedInvoice.items || []).map((it) => (
                    <div key={it.id} className="flex justify-between p-2 bg-slate-50 rounded">
                      <span>
                        {it.product_name} &times; {it.quantity}
                      </span>
                      <span className="font-bold">{Number(it.line_total).toFixed(2)} AED</span>
                    </div>
                  ))}
                </div>
              </div>
              <div>
                <h4 className="font-bold text-slate-700 uppercase mb-1.5">Payment History</h4>
                {(selectedInvoice.payment_allocations || []).length === 0 ? (
                  <p className="text-slate-400">No payments allocated yet.</p>
                ) : (
                  <div className="space-y-1">
                    {selectedInvoice.payment_allocations.map((a) => (
                      <div key={a.id} className="flex justify-between p-2 bg-slate-50 rounded">
                        <span>
                          {a.payment_number} ({a.payment_date})
                        </span>
                        <span className="font-bold text-emerald-700">{Number(a.allocated_amount).toFixed(2)} AED</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Quick Record Payment Modal */}
      {payingInvoice && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">Record Payment — {payingInvoice.invoice_number}</h3>
              <button type="button" onClick={() => setPayingInvoice(null)} className="text-slate-400 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handlePaySubmit} className="p-5 space-y-3 text-xs">
              <div className="p-3 bg-slate-50 rounded-lg flex justify-between">
                <span>Outstanding Balance:</span>
                <strong className="text-amber-700">{Number(payingInvoice.outstanding_balance).toFixed(2)} AED</strong>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Amount Received (AED) *</label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  max={Number(payingInvoice.outstanding_balance)}
                  required
                  value={payAmount}
                  onChange={(e) => setPayAmount(e.target.value)}
                  className="w-full px-3 py-2 border border-emerald-300 rounded-lg text-sm font-bold"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Method *</label>
                  <select
                    value={payMethod}
                    onChange={(e) => setPayMethod(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white"
                  >
                    <option value="CASH">Cash</option>
                    <option value="CARD">Card (POS)</option>
                    <option value="BANK_TRANSFER">Bank Transfer</option>
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Date *</label>
                  <input
                    type="date"
                    required
                    value={payDate}
                    onChange={(e) => setPayDate(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg"
                  />
                </div>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Reference (Optional)</label>
                <input
                  type="text"
                  value={payRef}
                  onChange={(e) => setPayRef(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setPayingInvoice(null)} className="px-4 py-2 text-slate-600 cursor-pointer">
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={paySubmitting}
                  className="px-4 py-2 bg-green-600 text-white font-semibold rounded-lg cursor-pointer disabled:opacity-50"
                >
                  {paySubmitting ? 'Saving...' : 'Save Payment'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Invoice Audited Correction Modal */}
      {correctingInvoice && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">
                Audited Correction — {correctingInvoice.invoice_number}
              </h3>
              <button type="button" onClick={() => setCorrectingInvoice(null)} className="text-slate-400 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleCorrectSubmit} className="p-5 space-y-3 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Correction Reason *</label>
                <input
                  type="text"
                  required
                  value={correctForm.edit_reason}
                  onChange={(e) => setCorrectForm({ ...correctForm, edit_reason: e.target.value })}
                  placeholder="Documented reason for audit log..."
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Customer TRN</label>
                <input
                  type="text"
                  value={correctForm.customer_trn}
                  onChange={(e) => setCorrectForm({ ...correctForm, customer_trn: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Invoice Notes</label>
                <textarea
                  rows={2}
                  value={correctForm.notes}
                  onChange={(e) => setCorrectForm({ ...correctForm, notes: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setCorrectingInvoice(null)} className="px-4 py-2 text-slate-600 cursor-pointer">
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={correctSubmitting}
                  className="px-4 py-2 bg-amber-600 text-white font-semibold rounded-lg cursor-pointer disabled:opacity-50"
                >
                  {correctSubmitting ? 'Saving...' : 'Save Correction'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Reject Customer Return Modal */}
      {rejectModalCr && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">Reject {rejectModalCr.return_number}</h3>
              <button type="button" onClick={() => setRejectModalCr(null)} className="text-slate-400 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleRejectReturn} className="p-5 space-y-3 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Rejection Reason *</label>
                <input
                  type="text"
                  required
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setRejectModalCr(null)} className="px-4 py-2 text-slate-600 cursor-pointer">
                  Cancel
                </button>
                <button type="submit" className="px-4 py-2 bg-red-600 text-white font-semibold rounded-lg cursor-pointer">
                  Confirm Reject
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
      {/* Reverse Customer Return Modal (OWNER only) */}
      {reverseModalCr && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">Reverse {reverseModalCr.return_number}</h3>
              <button type="button" onClick={() => setReverseModalCr(null)} className="text-slate-400 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleReverseReturn} className="p-5 space-y-3 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Reversal Reason *</label>
                <input
                  type="text"
                  required
                  value={reverseReason}
                  onChange={(e) => setReverseReason(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setReverseModalCr(null)} className="px-4 py-2 text-slate-600 cursor-pointer">
                  Cancel
                </button>
                <button type="submit" className="px-4 py-2 bg-red-600 text-white font-semibold rounded-lg cursor-pointer">
                  Confirm Reverse
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Allocate Unapplied Credit Modal */}
      {allocModalCr && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">Allocate Credit — {allocModalCr.credit_note_number}</h3>
              <button type="button" onClick={() => setAllocModalCr(null)} className="text-slate-400 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleAllocateCredit} className="p-5 space-y-3 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Target Open Invoice *</label>
                <select
                  required
                  value={allocInvoiceId}
                  onChange={(e) => setAllocInvoiceId(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white"
                >
                  <option value="">Select Invoice...</option>
                  {(overview?.invoices || [])
                    .filter((i) => Number(i.outstanding_balance) > 0)
                    .map((i) => (
                      <option key={i.id} value={i.id}>
                        {i.invoice_number} — Outstanding: {Number(i.outstanding_balance).toFixed(2)} AED
                      </option>
                    ))}
                </select>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Amount to Allocate (AED) *</label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  max={Number(allocModalCr.remaining_unapplied_credit)}
                  required
                  value={allocAmount}
                  onChange={(e) => setAllocAmount(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg font-bold"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setAllocModalCr(null)} className="px-4 py-2 text-slate-600 cursor-pointer">
                  Cancel
                </button>
                <button type="submit" className="px-4 py-2 bg-green-600 text-white font-semibold rounded-lg cursor-pointer">
                  Allocate Credit
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Refund Unapplied Credit Modal */}
      {refundModalCr && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">Refund Credit — {refundModalCr.credit_note_number}</h3>
              <button type="button" onClick={() => setRefundModalCr(null)} className="text-slate-400 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleRefundCredit} className="p-5 space-y-3 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Refund Amount (AED) *</label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  max={Number(refundModalCr.remaining_unapplied_credit)}
                  required
                  value={refundAmount}
                  onChange={(e) => setRefundAmount(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg font-bold"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Refund Method *</label>
                <select
                  value={refundMethod}
                  onChange={(e) => setRefundMethod(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white"
                >
                  <option value="CASH">Cash</option>
                  <option value="BANK_TRANSFER">Bank Transfer</option>
                  <option value="CARD">Card</option>
                </select>
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setRefundModalCr(null)} className="px-4 py-2 text-slate-600 cursor-pointer">
                  Cancel
                </button>
                <button type="submit" className="px-4 py-2 bg-purple-600 text-white font-semibold rounded-lg cursor-pointer">
                  Confirm Refund
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
