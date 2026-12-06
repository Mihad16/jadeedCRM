/**
 * Payments & Collections Management Page — Day 6.
 *
 * Implements:
 *  - Collection records for Cash, Card (POS), and Bank Transfer
 *  - Multi-invoice payment allocation & FIFO auto-allocation
 *  - Overpayment prevention & unallocated balance tracking
 *  - Reverse payment audit trail
 *  - Idempotency protection against duplicate network requests
 */
import { useState, useEffect, useCallback } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { paymentsApi } from '../api/payments'
import { customersApi } from '../api/customers'
import { salesApi } from '../api/sales'
import { useAuth } from '../context/AuthContext'
import { usePWA } from '../context/PWAContext'
import {
  CreditCard,
  Search,
  Plus,
  RefreshCw,
  Loader2,
  AlertCircle,
  CheckCircle2,
  FileText,
  DollarSign,
  ArrowUpRight,
  ShieldAlert,
  RotateCcw,
  X,
  Eye,
} from 'lucide-react'

function getUaeTodayString() {
  try {
    return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dubai' }).format(new Date())
  } catch {
    return new Date().toISOString().split('T')[0]
  }
}

export default function PaymentsPage() {
  const { user } = useAuth()
  const { isOnline } = usePWA()
  const [searchParams, setSearchParams] = useSearchParams()
  const isManagerOrOwner = ['OWNER', 'MANAGER', 'ACCOUNTANT'].includes(user?.role)

  const [payments, setPayments] = useState([])
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Filters
  const [searchTerm, setSearchTerm] = useState('')
  const [methodFilter, setMethodFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')

  // Modal States
  const [showRecordModal, setShowRecordModal] = useState(false)
  const [showDetailsModal, setShowDetailsModal] = useState(false)
  const [showReverseModal, setShowReverseModal] = useState(false)
  const [selectedPayment, setSelectedPayment] = useState(null)

  // Record Payment Form State
  const [customers, setCustomers] = useState([])
  const [customerInvoices, setCustomerInvoices] = useState([])
  const [customerBalance, setCustomerBalance] = useState(null)
  const [invoicesLoading, setInvoicesLoading] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  const [selectedInvoiceId, setSelectedInvoiceId] = useState('')
  const [formData, setFormData] = useState({
    customerId: '',
    amount: '',
    paymentMethod: 'CASH',
    referenceNumber: '',
    paymentDate: getUaeTodayString(),
    notes: '',
    autoAllocate: true,
    allocations: {},
    idempotencyKey: '',
  })

  // Load Payments
  const loadPayments = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const params = {}
      if (searchTerm) params.search = searchTerm
      if (methodFilter) params.payment_method = methodFilter
      if (statusFilter) params.status = statusFilter
      const data = await paymentsApi.getPayments(params)
      setPayments(Array.isArray(data) ? data : data.results || [])
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load payments.')
    } finally {
      setLoading(false)
    }
  }, [searchTerm, methodFilter, statusFilter])

  useEffect(() => {
    loadPayments()
  }, [loadPayments])

  // Load active customers for modal
  const openRecordModal = useCallback(async (preselectedCustomerId = '') => {
    setShowRecordModal(true)
    setSelectedInvoiceId('')
    setFormData({
      customerId: preselectedCustomerId,
      amount: '',
      paymentMethod: 'CASH',
      referenceNumber: '',
      paymentDate: getUaeTodayString(),
      notes: '',
      autoAllocate: true,
      allocations: {},
      idempotencyKey: `PAY-UI-${Date.now()}-${Math.random().toString(36).substring(2, 8)}`,
    })
    setCustomerInvoices([])
    setCustomerBalance(null)
    try {
      const res = await customersApi.getCustomers({ is_active: true })
      setCustomers(Array.isArray(res) ? res : res.results || [])
    } catch (err) {
      console.error('Failed to load customers:', err)
    }
  }, [])

  // When customer changes, load their balance and previous unpaid / partially paid invoices
  const handleCustomerChange = useCallback(async (cId) => {
    setSelectedInvoiceId('')
    setFormData((prev) => ({ ...prev, customerId: cId, allocations: {} }))
    if (!cId) {
      setCustomerInvoices([])
      setCustomerBalance(null)
      return
    }
    setInvoicesLoading(true)
    try {
      const [invRes, balRes] = await Promise.all([
        salesApi.getInvoices({ customer: cId, status: 'ISSUED,PARTIALLY_PAID' }),
        paymentsApi.getCustomerBalance(cId),
      ])
      const openFromBal = Array.isArray(balRes?.open_invoices) ? balRes.open_invoices : null
      const list = openFromBal || (Array.isArray(invRes) ? invRes : invRes.results || [])
      const openOnly = list
        .filter((inv) => Number(inv.outstanding_balance) > 0)
        .sort((a, b) => String(a.invoice_date).localeCompare(String(b.invoice_date)))
      setCustomerInvoices(openOnly)
      setCustomerBalance(balRes)
    } catch (err) {
      console.error('Failed to load customer balance or open invoices:', err)
    } finally {
      setInvoicesLoading(false)
    }
  }, [])

  // Auto-open Record Modal if ?customer=<id> is passed
  useEffect(() => {
    const preselect = searchParams.get('customer')
    if (preselect) {
      openRecordModal(preselect).then(() => handleCustomerChange(preselect))
      setSearchParams({}, { replace: true })
    }
  }, [searchParams, setSearchParams, openRecordModal, handleCustomerChange])

  const handleSelectOriginalInvoice = (invoice) => {
    const due = Number(invoice.outstanding_balance)
    const currentAmt = Number(formData.amount || 0)
    const nextAmt = currentAmt > 0 ? Math.min(currentAmt, due) : due
    setSelectedInvoiceId(invoice.id)
    setFormData((prev) => ({
      ...prev,
      amount: currentAmt > 0 ? prev.amount : due.toFixed(2),
      autoAllocate: false,
      allocations: { [invoice.id]: nextAmt.toFixed(2) },
    }))
  }

  const handleAmountChange = (val) => {
    const num = Number(val || 0)
    setFormData((prev) => {
      if (!prev.autoAllocate && selectedInvoiceId) {
        const inv = customerInvoices.find((i) => i.id === selectedInvoiceId)
        if (inv) {
          const alloc = num > 0 ? Math.min(num, Number(inv.outstanding_balance)).toFixed(2) : ''
          return { ...prev, amount: val, allocations: { [selectedInvoiceId]: alloc } }
        }
      }
      return { ...prev, amount: val }
    })
  }

  const handleManualAllocationChange = (invoiceId, val) => {
    setSelectedInvoiceId('')
    setFormData((prev) => ({
      ...prev,
      autoAllocate: false,
      allocations: {
        ...prev.allocations,
        [invoiceId]: val,
      },
    }))
  }

  const handleMaxAllocation = (invoice) => {
    const balance = Number(invoice.outstanding_balance)
    setSelectedInvoiceId(invoice.id)
    setFormData((prev) => ({
      ...prev,
      autoAllocate: false,
      allocations: {
        ...prev.allocations,
        [invoice.id]: balance.toFixed(2),
      },
    }))
  }

  // Submit Payment Record
  const handleRecordPayment = async (e) => {
    e.preventDefault()
    if (!formData.customerId || !formData.amount || Number(formData.amount) <= 0) {
      setErrorMessage('Please select a customer and enter a valid positive payment amount.')
      return
    }

    setSubmitting(true)
    setErrorMessage('')
    try {
      const payload = {
        customer_id: formData.customerId,
        amount: Number(formData.amount).toFixed(2),
        payment_method: formData.paymentMethod,
        reference_number: formData.referenceNumber,
        payment_date: formData.paymentDate,
        notes: formData.notes,
        idempotency_key: formData.idempotencyKey,
        auto_allocate: formData.autoAllocate,
      }

      if (!formData.autoAllocate) {
        const allocList = Object.entries(formData.allocations)
          .filter(([, amt]) => Number(amt) > 0)
          .map(([invId, amt]) => ({
            invoice_id: invId,
            amount: Number(amt).toFixed(2),
          }))
        if (allocList.length > 0) {
          payload.allocations = allocList
        }
      }

      const created = await paymentsApi.recordPayment(payload)
      setSuccessMessage(`Payment ${created.payment_number} (${created.amount} AED) successfully recorded.`)
      setShowRecordModal(false)
      loadPayments()
      setTimeout(() => setSuccessMessage(''), 5000)
    } catch (err) {
      const resData = err.response?.data
      const msg = resData ? JSON.stringify(resData) : 'Failed to record payment.'
      setErrorMessage(msg)
    } finally {
      setSubmitting(false)
    }
  }

  // Reversal
  const handleReversePayment = async () => {
    if (!selectedPayment) return
    setSubmitting(true)
    setErrorMessage('')
    try {
      await paymentsApi.reversePayment(selectedPayment.id, {
        reason: 'Payment reversed upon customer dispute / return verification.',
      })
      setSuccessMessage(`Payment ${selectedPayment.payment_number} successfully reversed. Outstanding balances restored.`)
      setShowReverseModal(false)
      setSelectedPayment(null)
      loadPayments()
      setTimeout(() => setSuccessMessage(''), 5000)
    } catch (err) {
      setErrorMessage(err.response?.data?.error || 'Failed to reverse payment.')
    } finally {
      setSubmitting(false)
    }
  }

  // Calculations for summary pills
  const totalAmount = payments.reduce((acc, p) => p.status === 'CONFIRMED' ? acc + Number(p.amount) : acc, 0)
  const cashAmount = payments.filter((p) => p.payment_method === 'CASH' && p.status === 'CONFIRMED').reduce((acc, p) => acc + Number(p.amount), 0)
  const cardAmount = payments.filter((p) => p.payment_method === 'CARD' && p.status === 'CONFIRMED').reduce((acc, p) => acc + Number(p.amount), 0)
  const bankAmount = payments.filter((p) => p.payment_method === 'BANK_TRANSFER' && p.status === 'CONFIRMED').reduce((acc, p) => acc + Number(p.amount), 0)

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold text-gray-900">Payments & Collections</h1>
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
              Day 6 Verified
            </span>
          </div>
          <p className="text-sm text-gray-500 mt-1">
            Record customer collections, allocate to commercial tax invoices, and track unallocated balances.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={loadPayments}
            className="inline-flex items-center gap-1.5 px-3 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 shadow-sm"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>

          <button
            onClick={() => openRecordModal()}
            className="inline-flex items-center gap-1.5 px-4 py-2 border border-transparent rounded-lg text-sm font-medium text-white bg-emerald-600 hover:bg-emerald-700 shadow-sm"
          >
            <Plus className="w-4 h-4" />
            Record Collection
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Total Collections</span>
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <DollarSign className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-2 text-2xl font-bold text-gray-900">{totalAmount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED</div>
          <p className="text-xs text-emerald-600 mt-1 flex items-center gap-1">
            <CheckCircle2 className="w-3.5 h-3.5" /> Confirmed Collections
          </p>
        </div>

        <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Cash on Hand</span>
            <div className="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
              <DollarSign className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-2 text-2xl font-bold text-amber-600">{cashAmount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED</div>
          <p className="text-xs text-gray-500 mt-1">Requires cash handover slip</p>
        </div>

        <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Card (POS Terminal)</span>
            <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <CreditCard className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-2 text-2xl font-bold text-blue-600">{cardAmount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED</div>
          <p className="text-xs text-gray-500 mt-1">Direct merchant settlement</p>
        </div>

        <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Bank Direct Transfers</span>
            <div className="w-8 h-8 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center">
              <ArrowUpRight className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-2 text-2xl font-bold text-purple-600">{bankAmount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED</div>
          <p className="text-xs text-gray-500 mt-1">Corporate bank credits</p>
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

      {/* Filters & Search */}
      <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-gray-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search by Payment #, Customer name, or Reference..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-emerald-500 focus:outline-none"
          />
        </div>

        <div className="flex gap-2">
          <select
            value={methodFilter}
            onChange={(e) => setMethodFilter(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-emerald-500 focus:outline-none"
          >
            <option value="">All Methods</option>
            <option value="CASH">Cash</option>
            <option value="CARD">Card (POS)</option>
            <option value="BANK_TRANSFER">Bank Transfer</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-emerald-500 focus:outline-none"
          >
            <option value="">All Statuses</option>
            <option value="CONFIRMED">Confirmed</option>
            <option value="PENDING">Pending</option>
            <option value="REVERSED">Reversed</option>
          </select>
        </div>
      </div>

      {/* Payments Table */}
      <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-gray-500">
            <Loader2 className="w-8 h-8 animate-spin mx-auto text-emerald-600 mb-2" />
            Loading payments and collection ledgers...
          </div>
        ) : payments.length === 0 ? (
          <div className="p-12 text-center text-gray-500">
            <CreditCard className="w-12 h-12 text-gray-300 mx-auto mb-3" />
            <h3 className="text-base font-semibold text-gray-900">No payment collections found</h3>
            <p className="text-sm text-gray-500 mt-1">Record collections when deliveries are made or bank transfers arrive.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="bg-gray-50 border-b border-gray-200 text-xs font-semibold text-gray-600 uppercase tracking-wider">
                  <th className="py-3 px-4">Payment #</th>
                  <th className="py-3 px-4">Date</th>
                  <th className="py-3 px-4">Customer</th>
                  <th className="py-3 px-4">Collected By</th>
                  <th className="py-3 px-4">Method</th>
                  <th className="py-3 px-4">Reference</th>
                  <th className="py-3 px-4 text-right">Amount (AED)</th>
                  <th className="py-3 px-4 text-right">Allocated</th>
                  <th className="py-3 px-4 text-right">Unallocated</th>
                  <th className="py-3 px-4 text-center">Status</th>
                  <th className="py-3 px-4 text-center">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {payments.map((p) => {
                  const unalloc = Number(p.unallocated_amount || 0)
                  return (
                    <tr key={p.id} className="hover:bg-gray-50 transition-colors">
                      <td className="py-3 px-4 font-mono font-medium text-emerald-700">
                        {p.payment_number}
                      </td>
                      <td className="py-3 px-4 text-gray-600">{p.payment_date}</td>
                      <td className="py-3 px-4">
                        <div className="font-medium text-gray-900">{p.customer_name}</div>
                        <div className="text-xs text-gray-400">{p.customer_code}</div>
                      </td>
                      <td className="py-3 px-4 text-xs text-gray-700 font-medium">
                        {p.received_by_name || '—'}
                      </td>
                      <td className="py-3 px-4">
                        <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold ${
                          p.payment_method === 'CASH'
                            ? 'bg-amber-100 text-amber-800'
                            : p.payment_method === 'CARD'
                            ? 'bg-blue-100 text-blue-800'
                            : 'bg-purple-100 text-purple-800'
                        }`}>
                          {p.payment_method}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-gray-600 text-xs">
                        {p.reference_number || '—'}
                      </td>
                      <td className="py-3 px-4 text-right font-bold text-gray-900">
                        {Number(p.amount).toFixed(2)}
                      </td>
                      <td className="py-3 px-4 text-right text-gray-600">
                        {Number(p.allocated_amount || 0).toFixed(2)}
                      </td>
                      <td className="py-3 px-4 text-right">
                        {unalloc > 0 ? (
                          <span className="font-semibold text-emerald-600">
                            {unalloc.toFixed(2)}
                          </span>
                        ) : (
                          <span className="text-gray-400">0.00</span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-center">
                        <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${
                          p.status === 'CONFIRMED'
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                            : p.status === 'REVERSED'
                            ? 'bg-rose-50 text-rose-700 border border-rose-200'
                            : 'bg-amber-50 text-amber-700 border border-amber-200'
                        }`}>
                          {p.status}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-center">
                        <div className="flex items-center justify-center gap-1.5">
                          <button
                            title="View Allocations"
                            onClick={() => {
                              setSelectedPayment(p)
                              setShowDetailsModal(true)
                            }}
                            className="p-1.5 text-gray-600 hover:text-emerald-600 hover:bg-emerald-50 rounded"
                          >
                            <Eye className="w-4 h-4" />
                          </button>

                          <Link
                            title="View Customer Statement"
                            to={`/statement?customer=${p.customer}`}
                            className="p-1.5 text-gray-600 hover:text-blue-600 hover:bg-blue-50 rounded"
                          >
                            <FileText className="w-4 h-4" />
                          </Link>

                          {isManagerOrOwner && p.status === 'CONFIRMED' && (
                            <button
                              title="Reverse Payment"
                              onClick={() => {
                                setSelectedPayment(p)
                                setShowReverseModal(true)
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

      {/* RECORD PAYMENT MODAL */}
      {showRecordModal && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl max-w-2xl w-full p-6 shadow-2xl space-y-5 my-8">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h3 className="text-lg font-bold text-gray-900">Record Payment Collection</h3>
                <p className="text-xs text-gray-500">Collect funds and allocate to commercial tax invoices.</p>
              </div>
              <button onClick={() => setShowRecordModal(false)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleRecordPayment} className="space-y-4">
              {/* Customer Selection */}
              <div>
                <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                  Customer *
                </label>
                <select
                  required
                  value={formData.customerId}
                  onChange={(e) => handleCustomerChange(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-emerald-500 focus:outline-none"
                >
                  <option value="">Select Customer...</option>
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.customer_code}) — {c.area}
                      {Number(c.outstanding_balance || 0) > 0 ? ` [Due: AED ${Number(c.outstanding_balance).toFixed(2)}]` : ''}
                    </option>
                  ))}
                </select>
              </div>

              {/* Customer Credit Balance Banner */}
              {formData.customerId && customerBalance && (
                <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl grid grid-cols-3 gap-3 text-xs">
                  <div>
                    <span className="text-gray-500 block">Credit Sales</span>
                    <span className="font-bold text-gray-900">
                      AED {Number(customerBalance.total_credit_sales ?? customerBalance.total_invoiced ?? 0).toFixed(2)}
                    </span>
                  </div>
                  <div>
                    <span className="text-gray-500 block">Payments Received</span>
                    <span className="font-bold text-emerald-700">
                      AED {Number(customerBalance.total_payments ?? 0).toFixed(2)}
                    </span>
                  </div>
                  <div>
                    <span className="text-gray-500 block">Outstanding Balance</span>
                    <span className={`font-bold ${Number(customerBalance.outstanding_balance ?? customerBalance.outstanding_receivables ?? 0) > 0 ? 'text-rose-600' : 'text-emerald-700'}`}>
                      AED {Number(customerBalance.outstanding_balance ?? customerBalance.outstanding_receivables ?? 0).toFixed(2)}
                    </span>
                  </div>
                </div>
              )}

              {/* Amount & Method */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                    Amount (AED) *
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    required
                    placeholder="0.00"
                    value={formData.amount}
                    onChange={(e) => handleAmountChange(e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-emerald-500 focus:outline-none font-bold"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                    Payment Method *
                  </label>
                  <select
                    value={formData.paymentMethod}
                    onChange={(e) => setFormData({ ...formData, paymentMethod: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-emerald-500 focus:outline-none"
                  >
                    <option value="CASH">Cash</option>
                    <option value="CARD">Card (Mobile POS)</option>
                    <option value="BANK_TRANSFER">Bank Wire / Transfer</option>
                  </select>
                </div>
              </div>

              {/* Date & Reference */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                    Payment Date
                  </label>
                  <input
                    type="date"
                    value={formData.paymentDate}
                    onChange={(e) => setFormData({ ...formData, paymentDate: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-emerald-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                    Reference / POS TID
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. POS-9821, ENBD-WIRE-8891"
                    value={formData.referenceNumber}
                    onChange={(e) => setFormData({ ...formData, referenceNumber: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-emerald-500 focus:outline-none"
                  />
                </div>
              </div>

              {/* Allocation Mode */}
              <div className="pt-2 border-t">
                <div className="flex items-center justify-between mb-2">
                  <label className="text-xs font-semibold text-gray-700 uppercase tracking-wider">
                    Unpaid &amp; Partially Paid Invoices ({customerInvoices.length})
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer text-xs font-medium text-emerald-700">
                    <input
                      type="checkbox"
                      checked={formData.autoAllocate}
                      onChange={(e) => {
                        const checked = e.target.checked
                        if (checked) setSelectedInvoiceId('')
                        setFormData({ ...formData, autoAllocate: checked })
                      }}
                      className="rounded text-emerald-600 focus:ring-emerald-500"
                    />
                    FIFO Auto-allocate (Oldest Invoices First)
                  </label>
                </div>

                {formData.customerId && (
                  <div className="bg-gray-50 p-3 rounded-lg border border-gray-200 space-y-2">
                    <div className="text-xs text-gray-600">
                      {formData.autoAllocate
                        ? 'Auto-allocate is ON (oldest unpaid invoices settled first). Click "Select" on any invoice below to allocate to a specific invoice:'
                        : 'Select an original invoice or enter the exact amount to allocate:'}
                    </div>
                    {invoicesLoading ? (
                      <div className="text-center py-4 text-xs text-gray-400">Loading unpaid invoices...</div>
                    ) : customerInvoices.length === 0 ? (
                      <div className="text-center py-3 text-xs text-gray-500 italic">
                        No outstanding issued invoices for this customer. Payment will be held as unallocated credit balance.
                      </div>
                    ) : (
                      <div className="space-y-2 max-h-52 overflow-y-auto">
                        {customerInvoices.map((inv) => {
                          const isSelected = !formData.autoAllocate && selectedInvoiceId === inv.id
                          return (
                            <div
                              key={inv.id}
                              className={`flex flex-col sm:flex-row sm:items-center justify-between p-2.5 rounded border text-xs gap-2 ${
                                isSelected
                                  ? 'bg-emerald-50 border-emerald-400'
                                  : 'bg-white border-gray-200'
                              }`}
                            >
                              <div>
                                <div className="flex items-center gap-2">
                                  <span className="font-mono font-bold text-gray-900">{inv.invoice_number}</span>
                                  <span className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                                    inv.status === 'PARTIALLY_PAID'
                                      ? 'bg-amber-100 text-amber-800'
                                      : 'bg-blue-100 text-blue-800'
                                  }`}>
                                    {inv.status_display || inv.status}
                                  </span>
                                </div>
                                <div className="text-gray-500 mt-0.5">
                                  Date: {inv.invoice_date} | Total: {Number(inv.total_amount).toFixed(2)} | Paid: {Number(inv.total_paid || 0).toFixed(2)} | <strong className="text-rose-600">Due: {Number(inv.outstanding_balance).toFixed(2)} AED</strong>
                                </div>
                              </div>
                              <div className="flex items-center gap-1.5 shrink-0">
                                <button
                                  type="button"
                                  onClick={() => handleSelectOriginalInvoice(inv)}
                                  className={`px-2.5 py-1 rounded font-semibold text-[11px] cursor-pointer ${
                                    isSelected
                                      ? 'bg-emerald-600 text-white'
                                      : 'bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-200'
                                  }`}
                                >
                                  {isSelected ? 'Selected' : 'Select'}
                                </button>
                                {!formData.autoAllocate && (
                                  <>
                                    <input
                                      type="number"
                                      step="0.01"
                                      placeholder="0.00"
                                      max={Number(inv.outstanding_balance)}
                                      value={formData.allocations[inv.id] || ''}
                                      onChange={(e) => handleManualAllocationChange(inv.id, e.target.value)}
                                      className="w-24 px-2 py-1 border border-gray-300 rounded text-right font-medium bg-white"
                                    />
                                    <button
                                      type="button"
                                      onClick={() => handleMaxAllocation(inv)}
                                      className="px-2 py-1 bg-gray-100 hover:bg-gray-200 text-gray-700 rounded font-semibold text-[10px] cursor-pointer"
                                    >
                                      Max
                                    </button>
                                  </>
                                )}
                              </div>
                            </div>
                          )
                        })}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Notes */}
              <div>
                <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                  Notes / Receipt Remark
                </label>
                <textarea
                  rows={2}
                  placeholder="Optional delivery or collection notes..."
                  value={formData.notes}
                  onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-emerald-500 focus:outline-none"
                />
              </div>

              {/* Actions */}
              <div className="flex justify-end gap-3 pt-3 border-t">
                <button
                  type="button"
                  onClick={() => setShowRecordModal(false)}
                  className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting || !isOnline}
                  className="inline-flex items-center gap-1.5 px-5 py-2 rounded-lg text-sm font-medium text-white bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 shadow-sm"
                >
                  {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
                  Confirm Payment
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* VIEW DETAILS / ALLOCATIONS MODAL */}
      {showDetailsModal && selectedPayment && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h3 className="text-lg font-bold text-gray-900">{selectedPayment.payment_number}</h3>
                <p className="text-xs text-gray-500">Collected on {selectedPayment.payment_date} via {selectedPayment.payment_method}</p>
              </div>
              <button onClick={() => setShowDetailsModal(false)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="bg-gray-50 p-4 rounded-xl border border-gray-200 grid grid-cols-2 gap-3 text-xs">
              <div>
                <span className="text-gray-400 block">Customer</span>
                <span className="font-semibold text-gray-900">{selectedPayment.customer_name}</span>
              </div>
              <div>
                <span className="text-gray-400 block">Collected By (Salesman)</span>
                <span className="font-semibold text-gray-900">{selectedPayment.received_by_name || '—'}</span>
              </div>
              <div>
                <span className="text-gray-400 block">Total Amount</span>
                <span className="font-bold text-gray-900 text-sm">{Number(selectedPayment.amount).toFixed(2)} AED</span>
              </div>
              <div>
                <span className="text-gray-400 block">Allocated Amount</span>
                <span className="font-semibold text-emerald-700">{Number(selectedPayment.allocated_amount || 0).toFixed(2)} AED</span>
              </div>
              <div>
                <span className="text-gray-400 block">Unallocated Amount</span>
                <span className="font-semibold text-gray-900">{Number(selectedPayment.unallocated_amount || 0).toFixed(2)} AED</span>
              </div>
              {selectedPayment.reference_number && (
                <div className="col-span-2">
                  <span className="text-gray-400 block">Transaction Reference</span>
                  <span className="font-mono text-gray-800">{selectedPayment.reference_number}</span>
                </div>
              )}
            </div>

            {/* Allocations breakdown */}
            <div>
              <h4 className="text-xs font-semibold text-gray-700 uppercase tracking-wider mb-2">
                Settled Commercial Invoices
              </h4>
              {(!selectedPayment.allocations || selectedPayment.allocations.length === 0) ? (
                <div className="p-4 bg-gray-50 border border-gray-200 rounded-lg text-xs text-gray-500 text-center">
                  No invoice allocations. Entire amount is currently unallocated credit.
                </div>
              ) : (
                <div className="border border-gray-200 rounded-lg overflow-hidden divide-y divide-gray-100 text-xs">
                  {selectedPayment.allocations.map((a) => (
                    <div key={a.id} className="p-2.5 flex items-center justify-between bg-white hover:bg-gray-50">
                      <div>
                        <span className="font-bold font-mono text-gray-800">{a.invoice_number}</span>
                        <span className="text-gray-400 ml-2">Total: {Number(a.invoice_total).toFixed(2)} AED</span>
                      </div>
                      <span className="font-bold text-emerald-700">+{Number(a.allocated_amount).toFixed(2)} AED</span>
                    </div>
                  ))}
                </div>
              )}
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

      {/* REVERSAL MODAL */}
      {showReverseModal && selectedPayment && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center gap-3 text-rose-600">
              <ShieldAlert className="w-8 h-8 flex-shrink-0" />
              <div>
                <h3 className="text-lg font-bold text-gray-900">Reverse Payment {selectedPayment.payment_number}?</h3>
                <p className="text-xs text-gray-500">Audit trail reversal with balance restitution.</p>
              </div>
            </div>

            <p className="text-sm text-gray-600 bg-rose-50 border border-rose-200 p-3 rounded-lg">
              Reversing this payment of <strong>{Number(selectedPayment.amount).toFixed(2)} AED</strong> will immediately release all invoice allocations and reopen the settled invoices back to outstanding balance.
            </p>

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setShowReverseModal(false)}
                className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={handleReversePayment}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium text-white bg-rose-600 hover:bg-rose-700 disabled:opacity-50 shadow-sm"
              >
                {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
                Confirm Reversal
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
