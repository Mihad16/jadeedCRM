/**
 * Vendor Bills & Accounts Payable Page.
 * Jadeed Al Jazeera Egg Trading LLC.
 *
 * Implements:
 *  - 9 Bill Categories (Supplier Purchase, Rent, Utilities, Telecom, Fuel, Maintenance, Salary, Packaging, Other)
 *  - Automated UAE VAT Calculation (Pre-VAT + VAT = Total)
 *  - Partial and Full Payments with audit trail
 *  - KPI Summary: Total, Paid, Outstanding, Overdue
 *  - Overdue tracking & filtering
 *  - Supplier & PO/GRN linking
 *  - Role-based control: Owner & Accountant full control; Manager read-only.
 */

import { useState, useEffect, useCallback, useMemo } from 'react'
import { billsApi } from '../api/bills'
import { supplierApi } from '../api/suppliers'
import { purchaseApi } from '../api/purchases'
import { useAuth } from '../context/AuthContext'
import { usePWA } from '../context/PWAContext'
import {
  Receipt,
  Search,
  Plus,
  RefreshCw,
  Loader2,
  AlertCircle,
  CheckCircle2,
  FileText,
  Clock,
  ArrowUpRight,
  CreditCard,
  Building,
  Zap,
  Phone,
  Fuel,
  Wrench,
  UserCheck,
  Package,
  Layers,
  ChevronDown,
  ChevronUp,
  X,
  ExternalLink,
  Download,
  Paperclip,
} from 'lucide-react'

const BILL_CATEGORIES = [
  { value: 'SUPPLIER_PURCHASE', label: 'Supplier Purchase Bill', icon: Building, color: 'text-indigo-600 bg-indigo-50 border-indigo-200' },
  { value: 'RENT', label: 'Warehouse Rent', icon: Building, color: 'text-blue-600 bg-blue-50 border-blue-200' },
  { value: 'UTILITIES', label: 'Electricity & Water', icon: Zap, color: 'text-amber-600 bg-amber-50 border-amber-200' },
  { value: 'INTERNET_PHONE', label: 'Internet & Telephone', icon: Phone, color: 'text-cyan-600 bg-cyan-50 border-cyan-200' },
  { value: 'FUEL', label: 'Fuel (Vans & Fleet)', icon: Fuel, color: 'text-orange-600 bg-orange-50 border-orange-200' },
  { value: 'MAINTENANCE', label: 'Vehicle Maintenance', icon: Wrench, color: 'text-red-600 bg-red-50 border-red-200' },
  { value: 'SALARY', label: 'Staff Salary & Wages', icon: UserCheck, color: 'text-emerald-600 bg-emerald-50 border-emerald-200' },
  { value: 'PACKAGING', label: 'Packaging Materials', icon: Package, color: 'text-purple-600 bg-purple-50 border-purple-200' },
  { value: 'OTHER', label: 'Other Operating Expenses', icon: Layers, color: 'text-slate-600 bg-slate-50 border-slate-200' },
]

const PAYMENT_METHODS = [
  { value: 'CASH', label: 'Cash' },
  { value: 'BANK_TRANSFER', label: 'Bank Transfer' },
  { value: 'CARD', label: 'Card Payment' },
  { value: 'CHEQUE', label: 'Cheque' },
]

function formatAED(amount) {
  const num = parseFloat(amount || 0)
  return new Intl.NumberFormat('en-AE', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num)
}

export default function BillsPage() {
  const { user } = useAuth()
  const { isOnline } = usePWA()
  const canManageBills = ['OWNER', 'ACCOUNTANT'].includes(user?.role)

  // State
  const [bills, setBills] = useState([])
  const [summary, setSummary] = useState(null)
  const [suppliers, setSuppliers] = useState([])
  const [purchaseOrders, setPurchaseOrders] = useState([])
  const [loading, setLoading] = useState(true)
  const [summaryLoading, setSummaryLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Filters
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [categoryFilter, setCategoryFilter] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [fromDate, setFromDate] = useState('')
  const [toDate, setToDate] = useState('')

  // Modals & Drawers
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false)
  const [isPayModalOpen, setIsPayModalOpen] = useState(false)
  const [selectedBillForPay, setSelectedBillForPay] = useState(null)
  const [expandedBillId, setExpandedBillId] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [downloadingBillId, setDownloadingBillId] = useState(null)
  const [downloadingAttId, setDownloadingAttId] = useState(null)
  const [downloadError, setDownloadError] = useState('')

  const handleDownloadPdf = async (billId, billNumber) => {
    try {
      setDownloadingBillId(billId)
      setDownloadError('')
      const blob = await billsApi.downloadBillPdf(billId)
      const url = window.URL.createObjectURL(new Blob([blob], { type: 'application/pdf' }))
      const a = document.createElement('a')
      a.href = url
      a.download = `${billNumber || 'vendor-bill'}.pdf`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      window.URL.revokeObjectURL(url)
    } catch (err) {
      console.error('Failed to download Bill PDF:', err)
      setDownloadError('Failed to generate or download Vendor Bill PDF.')
    } finally {
      setDownloadingBillId(null)
    }
  }

  const handleDownloadAttachment = async (billId, billNumber, attachmentUrl) => {
    try {
      setDownloadingAttId(billId)
      setDownloadError('')
      const blob = await billsApi.downloadAttachment(billId)
      let ext = 'pdf'
      if (attachmentUrl) {
        const parts = attachmentUrl.split('.')
        if (parts.length > 1) {
          ext = parts.pop().split('?')[0].split('#')[0] || 'pdf'
        }
      }
      const url = window.URL.createObjectURL(new Blob([blob]))
      const a = document.createElement('a')
      a.href = url
      a.download = `${billNumber}_invoice.${ext}`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      window.URL.revokeObjectURL(url)
    } catch (err) {
      console.error('Failed to download invoice attachment:', err)
      setDownloadError('Failed to download original supplier invoice attachment.')
    } finally {
      setDownloadingAttId(null)
    }
  }

  // Create Bill Form State
  const [newBill, setNewBill] = useState({
    category: 'SUPPLIER_PURCHASE',
    supplier_id: '',
    vendor_name: '',
    vendor_trn: '',
    bill_date: new Date().toISOString().split('T')[0],
    due_date: '',
    description: '',
    amount_before_vat: '',
    vat_rate: '5.00',
    purchase_order_id: '',
    notes: '',
    attachment: null,
  })

  // Pay Bill Form State
  const [paymentForm, setPaymentForm] = useState({
    amount: '',
    payment_method: 'BANK_TRANSFER',
    payment_date: new Date().toISOString().split('T')[0],
    reference_number: '',
    notes: '',
  })

  // Fetch KPI Summary
  const fetchSummary = useCallback(async () => {
    try {
      setSummaryLoading(true)
      const data = await billsApi.getBillSummary()
      setSummary(data)
    } catch {
      // Non-critical, fallback to list calculations
    } finally {
      setSummaryLoading(false)
    }
  }, [])

  // Fetch Bills List
  const fetchBills = useCallback(async () => {
    try {
      setLoading(true)
      setErrorMessage('')
      const params = {}
      if (statusFilter !== 'ALL') {
        if (statusFilter === 'OVERDUE') {
          params.overdue = 'true'
        } else {
          params.status = statusFilter
        }
      }
      if (categoryFilter) params.category = categoryFilter
      if (searchQuery.trim()) params.search = searchQuery.trim()
      if (fromDate) params.from_date = fromDate
      if (toDate) params.to_date = toDate

      const data = await billsApi.getBills(params)
      setBills(Array.isArray(data) ? data : (data?.results || []))
    } catch (err) {
      setErrorMessage(err?.response?.data?.error || 'Failed to load bills. Please try again.')
    } finally {
      setLoading(false)
    }
  }, [statusFilter, categoryFilter, searchQuery, fromDate, toDate])

  // Load auxiliary data for create form (Suppliers and POs)
  useEffect(() => {
    fetchSummary()
    fetchBills()

    // Preload suppliers and POs for dropdown
    supplierApi.getSuppliers().then(res => {
      setSuppliers(Array.isArray(res) ? res : (res?.results || []))
    }).catch(() => {})

    purchaseApi.getPurchases().then(res => {
      setPurchaseOrders(Array.isArray(res) ? res : (res?.results || []))
    }).catch(() => {})
  }, [fetchSummary, fetchBills])

  // Live VAT calculation in Create Modal
  const calculatedVAT = useMemo(() => {
    const net = parseFloat(newBill.amount_before_vat || 0)
    const rate = parseFloat(newBill.vat_rate || 0)
    if (isNaN(net) || net <= 0) return { vat: 0, total: 0 }
    const vat = Math.round((net * rate) / 100 * 100) / 100
    const total = Math.round((net + vat) * 100) / 100
    return { vat, total }
  }, [newBill.amount_before_vat, newBill.vat_rate])

  // Handle Supplier Selection in Create Form
  const handleSupplierChange = (e) => {
    const sId = e.target.value
    const found = suppliers.find(s => String(s.id) === String(sId))
    setNewBill(prev => ({
      ...prev,
      supplier_id: sId,
      vendor_name: found ? found.name : prev.vendor_name,
      vendor_trn: found?.trn || prev.vendor_trn,
    }))
  }

  // Handle Create Bill Submit
  const handleCreateBill = async (e) => {
    e.preventDefault()
    if (!newBill.amount_before_vat || parseFloat(newBill.amount_before_vat) <= 0) {
      setErrorMessage('Please enter a valid amount before VAT.')
      return
    }
    if (!newBill.vendor_name.trim() && !newBill.supplier_id) {
      setErrorMessage('Please provide a vendor or supplier name.')
      return
    }

    try {
      setSubmitting(true)
      setErrorMessage('')
      
      let payload
      if (newBill.attachment) {
        const formData = new FormData()
        formData.append('category', newBill.category)
        formData.append('vendor_name', newBill.vendor_name.trim())
        if (newBill.supplier_id) formData.append('supplier_id', newBill.supplier_id)
        if (newBill.vendor_trn.trim()) formData.append('vendor_trn', newBill.vendor_trn.trim())
        formData.append('bill_date', newBill.bill_date)
        if (newBill.due_date) formData.append('due_date', newBill.due_date)
        if (newBill.description.trim()) formData.append('description', newBill.description.trim())
        formData.append('amount_before_vat', newBill.amount_before_vat)
        formData.append('vat_rate', newBill.vat_rate || '5.00')
        if (newBill.purchase_order_id) formData.append('purchase_order_id', newBill.purchase_order_id)
        if (newBill.notes.trim()) formData.append('notes', newBill.notes.trim())
        formData.append('attachment', newBill.attachment)
        payload = formData
      } else {
        payload = {
          category: newBill.category,
          vendor_name: newBill.vendor_name.trim(),
          ...(newBill.supplier_id ? { supplier_id: newBill.supplier_id } : {}),
          vendor_trn: newBill.vendor_trn.trim(),
          bill_date: newBill.bill_date,
          ...(newBill.due_date ? { due_date: newBill.due_date } : {}),
          description: newBill.description.trim(),
          amount_before_vat: newBill.amount_before_vat,
          vat_rate: newBill.vat_rate || '5.00',
          ...(newBill.purchase_order_id ? { purchase_order_id: newBill.purchase_order_id } : {}),
          notes: newBill.notes.trim(),
        }
      }

      await billsApi.createBill(payload)
      setSuccessMessage('Bill recorded successfully!')
      setIsCreateModalOpen(false)
      // Reset form
      setNewBill({
        category: 'SUPPLIER_PURCHASE',
        supplier_id: '',
        vendor_name: '',
        vendor_trn: '',
        bill_date: new Date().toISOString().split('T')[0],
        due_date: '',
        description: '',
        amount_before_vat: '',
        vat_rate: '5.00',
        purchase_order_id: '',
        notes: '',
        attachment: null,
      })
      fetchBills()
      fetchSummary()
    } catch (err) {
      const respErr = err?.response?.data
      if (typeof respErr === 'object') {
        const firstKey = Object.keys(respErr)[0]
        setErrorMessage(`${firstKey}: ${respErr[firstKey]}`)
      } else {
        setErrorMessage(respErr || 'Failed to create bill. Please check inputs.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  // Open Pay Modal
  const openPayModal = (bill) => {
    setSelectedBillForPay(bill)
    setPaymentForm({
      amount: String(bill.outstanding_amount || bill.total_amount),
      payment_method: 'BANK_TRANSFER',
      payment_date: new Date().toISOString().split('T')[0],
      reference_number: '',
      notes: '',
    })
    setIsPayModalOpen(true)
  }

  // Handle Record Payment Submit
  const handleRecordPayment = async (e) => {
    e.preventDefault()
    if (!selectedBillForPay) return

    const payAmt = parseFloat(paymentForm.amount)
    const outstanding = parseFloat(selectedBillForPay.outstanding_amount)

    if (isNaN(payAmt) || payAmt <= 0) {
      setErrorMessage('Please enter a valid payment amount.')
      return
    }
    if (payAmt > outstanding) {
      setErrorMessage(`Payment (${payAmt} AED) cannot exceed remaining balance (${outstanding} AED).`)
      return
    }

    try {
      setSubmitting(true)
      setErrorMessage('')
      await billsApi.payBill(selectedBillForPay.id, paymentForm)
      setSuccessMessage(`Payment of ${formatAED(payAmt)} AED recorded for Bill ${selectedBillForPay.bill_number}!`)
      setIsPayModalOpen(false)
      setSelectedBillForPay(null)
      fetchBills()
      fetchSummary()
    } catch (err) {
      const respErr = err?.response?.data
      setErrorMessage(respErr?.amount || respErr?.error || 'Payment recording failed.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-6 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-indigo-50 border border-indigo-100 rounded-xl text-indigo-600 shadow-sm">
              <Receipt className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Vendor Bills & Accounts Payable</h1>
              <p className="text-sm text-slate-500">
                Record supplier inventory invoices, utilities, rent, and operational bills with auto-calculated UAE VAT.
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => { fetchSummary(); fetchBills() }}
            disabled={loading}
            className="inline-flex items-center gap-2 px-3.5 py-2 border border-slate-200 rounded-lg text-sm font-medium text-slate-700 bg-white hover:bg-slate-50 transition-colors shadow-sm disabled:opacity-50"
            title="Refresh bills"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>

          {canManageBills && (
            <button
              onClick={() => setIsCreateModalOpen(true)}
              className="inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-medium transition-colors shadow-sm shadow-indigo-200"
            >
              <Plus className="w-4 h-4" />
              Record Bill
            </button>
          )}
        </div>
      </div>

      {/* Notifications */}
      {errorMessage && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl text-sm text-red-800 flex items-start justify-between gap-3 shadow-sm">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="w-5 h-5 text-red-600 flex-shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Action Required</p>
              <p>{errorMessage}</p>
            </div>
          </div>
          <button onClick={() => setErrorMessage('')} className="text-red-500 hover:text-red-700">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {downloadError && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl text-sm text-red-800 flex items-start justify-between gap-3 shadow-sm">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="w-5 h-5 text-red-600 flex-shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Download Error</p>
              <p>{downloadError}</p>
            </div>
          </div>
          <button onClick={() => setDownloadError('')} className="text-red-500 hover:text-red-700">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {successMessage && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl text-sm text-emerald-800 flex items-start justify-between gap-3 shadow-sm">
          <div className="flex items-start gap-2.5">
            <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Success</p>
              <p>{successMessage}</p>
            </div>
          </div>
          <button onClick={() => setSuccessMessage('')} className="text-emerald-500 hover:text-emerald-700">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* KPI Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Total Incurred Bills */}
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-sm mb-1">
            <span>Total Bills Recorded</span>
            <Receipt className="w-4 h-4 text-slate-400" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-slate-900">
              {summaryLoading ? '...' : `${formatAED(summary?.total_amount)} AED`}
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            {summaryLoading ? '...' : `${summary?.total_count || 0} bills across all categories`}
          </p>
        </div>

        {/* Total Settled / Paid */}
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-emerald-600 text-sm mb-1">
            <span>Total Paid Out</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-500" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-emerald-600">
              {summaryLoading ? '...' : `${formatAED(summary?.total_paid)} AED`}
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            {summaryLoading ? '...' : `${summary?.paid_count || 0} fully settled bills`}
          </p>
        </div>

        {/* Outstanding Balance */}
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-indigo-600 text-sm mb-1">
            <span>Accounts Payable</span>
            <Clock className="w-4 h-4 text-indigo-500" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-indigo-600">
              {summaryLoading ? '...' : `${formatAED(summary?.total_outstanding)} AED`}
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            {summaryLoading ? '...' : `${(summary?.unpaid_count || 0) + (summary?.partially_paid_count || 0)} pending bills`}
          </p>
        </div>

        {/* Overdue Amount */}
        <div className={`bg-white border rounded-xl p-4 shadow-sm ${parseFloat(summary?.overdue_amount || 0) > 0 ? 'border-red-200 bg-red-50/30' : 'border-slate-200'}`}>
          <div className="flex items-center justify-between text-red-600 text-sm mb-1">
            <span>Overdue Payables</span>
            <AlertCircle className="w-4 h-4 text-red-500" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className={`text-2xl font-bold ${parseFloat(summary?.overdue_amount || 0) > 0 ? 'text-red-600' : 'text-slate-900'}`}>
              {summaryLoading ? '...' : `${formatAED(summary?.overdue_amount)} AED`}
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            {summaryLoading ? '...' : `${summary?.overdue_count || 0} bills past payment due date`}
          </p>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-4">
        {/* Status Filter Tabs */}
        <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 pb-3">
          {[
            { id: 'ALL', label: 'All Bills' },
            { id: 'UNPAID', label: 'Unpaid' },
            { id: 'PARTIALLY_PAID', label: 'Partially Paid' },
            { id: 'PAID', label: 'Fully Paid' },
            { id: 'OVERDUE', label: 'Overdue Only' },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setStatusFilter(tab.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                statusFilter === tab.id
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Search & Select Filters */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          {/* Search Input */}
          <div className="relative">
            <Search className="w-4 h-4 absolute left-3 top-3 text-slate-400" />
            <input
              type="text"
              placeholder="Search bill #, vendor, TRN, notes..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-9 pr-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          {/* Category Dropdown */}
          <div>
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white"
            >
              <option value="">All Categories (9)</option>
              {BILL_CATEGORIES.map((cat) => (
                <option key={cat.value} value={cat.value}>
                  {cat.label}
                </option>
              ))}
            </select>
          </div>

          {/* From Date */}
          <div>
            <input
              type="date"
              value={fromDate}
              onChange={(e) => setFromDate(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
              title="From Bill Date"
            />
          </div>

          {/* To Date */}
          <div className="flex gap-2">
            <input
              type="date"
              value={toDate}
              onChange={(e) => setToDate(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
              title="To Bill Date"
            />
            {(categoryFilter || searchQuery || fromDate || toDate) && (
              <button
                onClick={() => {
                  setCategoryFilter('')
                  setSearchQuery('')
                  setFromDate('')
                  setToDate('')
                }}
                className="px-2.5 py-2 text-xs font-medium text-slate-500 hover:text-slate-800 border border-slate-200 rounded-lg bg-slate-50"
                title="Clear filters"
              >
                Clear
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Bills Data Table */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        {loading ? (
          <div className="py-20 flex flex-col items-center justify-center text-slate-400 gap-3">
            <Loader2 className="w-8 h-8 animate-spin text-indigo-600" />
            <p className="text-sm">Loading bills ledger...</p>
          </div>
        ) : bills.length === 0 ? (
          <div className="py-16 text-center text-slate-400">
            <Receipt className="w-12 h-12 mx-auto mb-3 opacity-30 text-indigo-600" />
            <p className="text-base font-semibold text-slate-700">No Bills Found</p>
            <p className="text-sm mt-1">There are no vendor bills matching the selected criteria.</p>
            {canManageBills && (
              <button
                onClick={() => setIsCreateModalOpen(true)}
                className="mt-4 inline-flex items-center gap-2 px-3.5 py-2 bg-indigo-600 text-white rounded-lg text-xs font-semibold hover:bg-indigo-700 transition"
              >
                <Plus className="w-4 h-4" />
                Record First Bill
              </button>
            )}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-700 uppercase tracking-wider">
                <tr>
                  <th className="py-3 px-4">Bill # / Date</th>
                  <th className="py-3 px-4">Category</th>
                  <th className="py-3 px-4">Vendor / Supplier</th>
                  <th className="py-3 px-4 text-right">Pre-VAT</th>
                  <th className="py-3 px-4 text-right">VAT (5%)</th>
                  <th className="py-3 px-4 text-right">Total</th>
                  <th className="py-3 px-4 text-right">Outstanding</th>
                  <th className="py-3 px-4 text-center">Status</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {bills.map((bill) => {
                  const catConfig = BILL_CATEGORIES.find(c => c.value === bill.category) || BILL_CATEGORIES[8]
                  const CatIcon = catConfig.icon
                  const isExpanded = expandedBillId === bill.id
                  const isOverdue = bill.is_overdue

                  return (
                    <tr key={bill.id} className="hover:bg-slate-50/80 transition-colors">
                      {/* Bill # and Date */}
                      <td className="py-3.5 px-4 font-mono font-medium text-slate-900">
                        <div>{bill.bill_number}</div>
                        <div className="text-xs text-slate-400 font-sans mt-0.5">{bill.bill_date}</div>
                        {bill.due_date && (
                          <div className={`text-xs mt-0.5 font-sans ${isOverdue ? 'text-red-600 font-semibold' : 'text-slate-400'}`}>
                            Due: {bill.due_date}
                          </div>
                        )}
                      </td>

                      {/* Category Badge */}
                      <td className="py-3.5 px-4">
                        <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium border ${catConfig.color}`}>
                          <CatIcon className="w-3.5 h-3.5" />
                          {bill.category_display || catConfig.label}
                        </span>
                        {bill.purchase_order_number && (
                          <div className="text-xs text-indigo-600 font-mono mt-1">
                            PO: {bill.purchase_order_number}
                          </div>
                        )}
                      </td>

                      {/* Vendor & TRN */}
                      <td className="py-3.5 px-4">
                        <div className="font-semibold text-slate-800">{bill.vendor_name}</div>
                        {bill.vendor_trn && (
                          <div className="text-xs text-slate-400 font-mono mt-0.5">TRN: {bill.vendor_trn}</div>
                        )}
                        {bill.description && (
                          <div className="text-xs text-slate-500 italic mt-0.5 max-w-xs truncate" title={bill.description}>
                            {bill.description}
                          </div>
                        )}
                      </td>

                      {/* Pre-VAT Amount */}
                      <td className="py-3.5 px-4 text-right font-mono">
                        {formatAED(bill.amount_before_vat)}
                      </td>

                      {/* VAT Amount */}
                      <td className="py-3.5 px-4 text-right font-mono text-slate-500">
                        {formatAED(bill.vat_amount)}
                        <span className="text-xs text-slate-400 ml-1">({bill.vat_rate}%)</span>
                      </td>

                      {/* Total Amount */}
                      <td className="py-3.5 px-4 text-right font-mono font-bold text-slate-900">
                        {formatAED(bill.total_amount)}
                      </td>

                      {/* Outstanding Amount */}
                      <td className="py-3.5 px-4 text-right font-mono font-bold">
                        <span className={parseFloat(bill.outstanding_amount) > 0 ? (isOverdue ? 'text-red-600' : 'text-indigo-600') : 'text-emerald-600'}>
                          {formatAED(bill.outstanding_amount)}
                        </span>
                      </td>

                      {/* Status Badge */}
                      <td className="py-3.5 px-4 text-center">
                        <div className="flex flex-col items-center gap-1">
                          <span
                            className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold ${
                              bill.status === 'PAID'
                                ? 'bg-emerald-100 text-emerald-800'
                                : bill.status === 'PARTIALLY_PAID'
                                ? 'bg-blue-100 text-blue-800'
                                : bill.status === 'CANCELLED'
                                ? 'bg-slate-100 text-slate-600'
                                : 'bg-amber-100 text-amber-800'
                            }`}
                          >
                            {bill.status_display || bill.status}
                          </span>
                          {isOverdue && (
                            <span className="inline-flex items-center px-1.5 py-0.2 rounded text-[10px] font-bold bg-red-100 text-red-700">
                              OVERDUE
                            </span>
                          )}
                        </div>
                      </td>

                      {/* Actions */}
                      <td className="py-3.5 px-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          {/* Pay Button */}
                          {canManageBills && parseFloat(bill.outstanding_amount) > 0 && bill.status !== 'CANCELLED' && (
                            <button
                              onClick={() => openPayModal(bill)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-semibold shadow-sm transition"
                              title="Record payment for this bill"
                            >
                              <CreditCard className="w-3.5 h-3.5" />
                              Pay
                            </button>
                          )}

                          {/* Download Bill PDF */}
                          <button
                            onClick={() => handleDownloadPdf(bill.id, bill.bill_number)}
                            disabled={downloadingBillId === bill.id}
                            className="p-1 text-slate-400 hover:text-indigo-600 border border-slate-200 rounded hover:bg-slate-50 transition disabled:opacity-50"
                            title="Download Bill PDF"
                          >
                            {downloadingBillId === bill.id ? (
                              <Loader2 className="w-3.5 h-3.5 animate-spin text-indigo-600" />
                            ) : (
                              <Download className="w-3.5 h-3.5" />
                            )}
                          </button>

                          {/* Download Original Attachment if available */}
                          {bill.attachment && (
                            <button
                              onClick={() => handleDownloadAttachment(bill.id, bill.bill_number, bill.attachment)}
                              disabled={downloadingAttId === bill.id}
                              className="p-1 text-slate-400 hover:text-amber-600 border border-slate-200 rounded hover:bg-slate-50 transition disabled:opacity-50"
                              title="Download Original Supplier Tax Invoice Attachment"
                            >
                              {downloadingAttId === bill.id ? (
                                <Loader2 className="w-3.5 h-3.5 animate-spin text-amber-600" />
                              ) : (
                                <Paperclip className="w-3.5 h-3.5" />
                              )}
                            </button>
                          )}

                          {/* Expand details / payments */}
                          <button
                            onClick={() => setExpandedBillId(isExpanded ? null : bill.id)}
                            className="p-1 text-slate-400 hover:text-slate-600 border border-slate-200 rounded hover:bg-slate-100 transition"
                            title="View payments & attachments"
                          >
                            {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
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
      </div>

      {/* Expandable Payment History Panel */}
      {expandedBillId && (() => {
        const expandedBill = bills.find(b => b.id === expandedBillId)
        if (!expandedBill) return null
        const payments = expandedBill.payments || []

        return (
          <div className="bg-slate-50 border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between border-b border-slate-200 pb-3 gap-2">
              <div className="flex items-center gap-2">
                <FileText className="w-5 h-5 text-indigo-600 shrink-0" />
                <h3 className="font-bold text-slate-800 text-sm">
                  Payment History & Details for Bill {expandedBill.bill_number} ({expandedBill.vendor_name})
                </h3>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleDownloadPdf(expandedBill.id, expandedBill.bill_number)}
                  disabled={downloadingBillId === expandedBill.id}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 rounded-lg text-xs font-semibold transition disabled:opacity-50"
                  title="Download Generated Bill PDF"
                >
                  {downloadingBillId === expandedBill.id ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Download className="w-3.5 h-3.5" />
                  )}
                  <span>Download Bill PDF</span>
                </button>
                {expandedBill.attachment && (
                  <button
                    onClick={() => handleDownloadAttachment(expandedBill.id, expandedBill.bill_number, expandedBill.attachment)}
                    disabled={downloadingAttId === expandedBill.id}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-amber-50 hover:bg-amber-100 text-amber-700 border border-amber-200 rounded-lg text-xs font-semibold transition disabled:opacity-50"
                    title="Download Original Physical Supplier Tax Invoice File"
                  >
                    {downloadingAttId === expandedBill.id ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Paperclip className="w-3.5 h-3.5" />
                    )}
                    <span>Original Invoice File</span>
                  </button>
                )}
                <button
                  onClick={() => setExpandedBillId(null)}
                  className="text-slate-400 hover:text-slate-600 p-1"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs text-slate-600">
              <div>
                <span className="text-slate-400">Total Billed:</span>{' '}
                <span className="font-semibold text-slate-800 font-mono">{formatAED(expandedBill.total_amount)} AED</span>
              </div>
              <div>
                <span className="text-slate-400">Paid to Date:</span>{' '}
                <span className="font-semibold text-emerald-600 font-mono">{formatAED(expandedBill.paid_amount)} AED</span>
              </div>
              <div>
                <span className="text-slate-400">Remaining Balance:</span>{' '}
                <span className="font-semibold text-indigo-600 font-mono">{formatAED(expandedBill.outstanding_amount)} AED</span>
              </div>
            </div>

            {/* Attachment preview link */}
            {expandedBill.attachment && (
              <div className="pt-2">
                <a
                  href={expandedBill.attachment}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 text-xs text-indigo-600 hover:text-indigo-800 font-semibold underline"
                >
                  <ExternalLink className="w-3.5 h-3.5" />
                  View Tax Invoice Attachment / Receipt
                </a>
              </div>
            )}

            {/* Payments List */}
            <div className="pt-2">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">Disbursement Payments</h4>
              {payments.length === 0 ? (
                <p className="text-xs text-slate-400 italic">No payments recorded against this bill yet.</p>
              ) : (
                <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-slate-100 text-slate-600 font-semibold">
                      <tr>
                        <th className="py-2 px-3">Payment #</th>
                        <th className="py-2 px-3">Date</th>
                        <th className="py-2 px-3">Method</th>
                        <th className="py-2 px-3">Reference</th>
                        <th className="py-2 px-3 text-right">Amount</th>
                        <th className="py-2 px-3">Paid By</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {payments.map(p => (
                        <tr key={p.id}>
                          <td className="py-2 px-3 font-mono font-medium text-slate-800">{p.payment_number}</td>
                          <td className="py-2 px-3">{p.payment_date}</td>
                          <td className="py-2 px-3">
                            <span className="px-1.5 py-0.5 rounded bg-slate-100 font-mono text-[11px]">
                              {p.payment_method_display || p.payment_method}
                            </span>
                          </td>
                          <td className="py-2 px-3 text-slate-500">{p.reference_number || '—'}</td>
                          <td className="py-2 px-3 text-right font-mono font-bold text-emerald-600">
                            {formatAED(p.amount)} AED
                          </td>
                          <td className="py-2 px-3 text-slate-500">{p.paid_by_name || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )
      })()}

      {/* RECORD BILL MODAL */}
      {isCreateModalOpen && (
        <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full shadow-2xl border border-slate-200 overflow-hidden transform transition-all">
            {/* Modal Header */}
            <div className="px-6 py-4 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="p-2 bg-indigo-50 border border-indigo-100 rounded-lg text-indigo-600">
                  <Receipt className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-bold text-slate-900 text-lg">Record Vendor / Operational Bill</h3>
                  <p className="text-xs text-slate-500">Auto-calculates UAE VAT (5%) and tracks accounts payable.</p>
                </div>
              </div>
              <button
                onClick={() => setIsCreateModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Modal Form */}
            <form onSubmit={handleCreateBill} className="p-6 space-y-4">
              {/* Category */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Bill Category <span className="text-red-500">*</span>
                </label>
                <select
                  value={newBill.category}
                  onChange={(e) => setNewBill({ ...newBill, category: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500 bg-white"
                  required
                >
                  {BILL_CATEGORIES.map(c => (
                    <option key={c.value} value={c.value}>{c.label}</option>
                  ))}
                </select>
                <p className="text-[11px] text-slate-400 mt-1">
                  {newBill.category === 'SUPPLIER_PURCHASE'
                    ? 'Note: Supplier inventory bills are grouped into purchase costs, preventing duplicate operating expense counts.'
                    : 'Classified under monthly operating expenditure.'}
                </p>
              </div>

              {/* Vendor & Supplier Selection */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {newBill.category === 'SUPPLIER_PURCHASE' ? (
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                      Select Supplier
                    </label>
                    <select
                      value={newBill.supplier_id}
                      onChange={handleSupplierChange}
                      className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500 bg-white"
                    >
                      <option value="">-- Choose Existing Supplier --</option>
                      {suppliers.map(s => (
                        <option key={s.id} value={s.id}>{s.name} ({s.code || 'SUP'})</option>
                      ))}
                    </select>
                  </div>
                ) : (
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                      Vendor / Payee Name <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="text"
                      placeholder="e.g. DEWA, Etisalat, ADNOC, Landlord"
                      value={newBill.vendor_name}
                      onChange={(e) => setNewBill({ ...newBill, vendor_name: e.target.value })}
                      className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
                      required
                    />
                  </div>
                )}

                <div>
                  <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                    Vendor TRN (Optional)
                  </label>
                  <input
                    type="text"
                    placeholder="15-digit UAE TRN"
                    value={newBill.vendor_trn}
                    onChange={(e) => setNewBill({ ...newBill, vendor_trn: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500 font-mono"
                  />
                </div>
              </div>

              {/* Supplier Purchase Extra: Link to PO */}
              {newBill.category === 'SUPPLIER_PURCHASE' && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                    Link Purchase Order (Optional)
                  </label>
                  <select
                    value={newBill.purchase_order_id}
                    onChange={(e) => setNewBill({ ...newBill, purchase_order_id: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500 bg-white font-mono"
                  >
                    <option value="">-- No PO Linked / Direct Bill --</option>
                    {purchaseOrders.map(po => (
                      <option key={po.id} value={po.id}>
                        {po.po_number} — {po.supplier_name} ({po.total_amount} AED)
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Dates */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                    Bill / Tax Invoice Date <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="date"
                    value={newBill.bill_date}
                    onChange={(e) => setNewBill({ ...newBill, bill_date: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                    Payment Due Date (Optional)
                  </label>
                  <input
                    type="date"
                    value={newBill.due_date}
                    onChange={(e) => setNewBill({ ...newBill, due_date: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
              </div>

              {/* Financial Amounts with Live Calculation */}
              <div className="p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-3">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-bold text-slate-800 uppercase tracking-wider mb-1">
                      Pre-VAT Amount (AED) <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      placeholder="0.00"
                      value={newBill.amount_before_vat}
                      onChange={(e) => setNewBill({ ...newBill, amount_before_vat: e.target.value })}
                      className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500 font-mono font-bold"
                      required
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-bold text-slate-800 uppercase tracking-wider mb-1">
                      VAT Rate %
                    </label>
                    <select
                      value={newBill.vat_rate}
                      onChange={(e) => setNewBill({ ...newBill, vat_rate: e.target.value })}
                      className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500 bg-white font-mono"
                    >
                      <option value="5.00">5.00% (Standard UAE VAT)</option>
                      <option value="0.00">0.00% (Zero-Rated / Exempt)</option>
                    </select>
                  </div>
                </div>

                {/* Auto Calculated Summary Row */}
                <div className="pt-2 border-t border-slate-200 flex items-center justify-between text-xs">
                  <div>
                    <span className="text-slate-500">Auto VAT (5%):</span>{' '}
                    <span className="font-mono font-bold text-slate-800">{formatAED(calculatedVAT.vat)} AED</span>
                  </div>
                  <div>
                    <span className="text-slate-500">Total Payable:</span>{' '}
                    <span className="font-mono font-bold text-indigo-700 text-sm">{formatAED(calculatedVAT.total)} AED</span>
                  </div>
                </div>
              </div>

              {/* Description & Attachment */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                    Description / Purpose
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. October warehouse lease, Fleet diesel"
                    value={newBill.description}
                    onChange={(e) => setNewBill({ ...newBill, description: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                    Tax Invoice Attachment (PDF/Image)
                  </label>
                  <input
                    type="file"
                    accept="image/*,application/pdf"
                    onChange={(e) => setNewBill({ ...newBill, attachment: e.target.files[0] })}
                    className="w-full text-xs text-slate-500 file:mr-2 file:py-2 file:px-3 file:rounded-md file:border-0 file:text-xs file:font-semibold file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100"
                  />
                </div>
              </div>

              {/* Submit Buttons */}
              <div className="pt-4 border-t border-slate-200 flex items-center justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setIsCreateModalOpen(false)}
                  className="px-4 py-2 text-sm font-medium text-slate-600 hover:text-slate-800 border border-slate-200 rounded-lg hover:bg-slate-50 transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting || !isOnline}
                  className="inline-flex items-center gap-2 px-5 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-semibold shadow-sm transition disabled:opacity-50"
                >
                  {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
                  Save Vendor Bill
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* RECORD PAYMENT MODAL */}
      {isPayModalOpen && selectedBillForPay && (
        <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full shadow-2xl border border-slate-200 overflow-hidden transform transition-all">
            {/* Modal Header */}
            <div className="px-6 py-4 bg-emerald-50 border-b border-emerald-100 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="p-2 bg-emerald-100 rounded-lg text-emerald-700">
                  <CreditCard className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-bold text-slate-900 text-base">Record Bill Disbursement</h3>
                  <p className="text-xs text-slate-500 font-mono">Bill {selectedBillForPay.bill_number}</p>
                </div>
              </div>
              <button
                onClick={() => setIsPayModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Bill Summary Banner */}
            <div className="p-4 bg-slate-50 border-b border-slate-200 text-xs space-y-1">
              <div className="flex justify-between">
                <span className="text-slate-500">Payee:</span>
                <span className="font-semibold text-slate-800">{selectedBillForPay.vendor_name}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Total Bill Amount:</span>
                <span className="font-mono text-slate-800">{formatAED(selectedBillForPay.total_amount)} AED</span>
              </div>
              <div className="flex justify-between font-bold">
                <span className="text-slate-700">Remaining Balance:</span>
                <span className="font-mono text-indigo-700">{formatAED(selectedBillForPay.outstanding_amount)} AED</span>
              </div>
            </div>

            {/* Payment Form */}
            <form onSubmit={handleRecordPayment} className="p-6 space-y-4">
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-semibold text-slate-700 uppercase tracking-wider">
                    Disbursement Amount (AED) <span className="text-red-500">*</span>
                  </label>
                  <button
                    type="button"
                    onClick={() => setPaymentForm(prev => ({ ...prev, amount: String(selectedBillForPay.outstanding_amount) }))}
                    className="text-[11px] text-indigo-600 hover:underline font-semibold"
                  >
                    Pay Full Balance
                  </button>
                </div>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  max={selectedBillForPay.outstanding_amount}
                  value={paymentForm.amount}
                  onChange={(e) => setPaymentForm({ ...paymentForm, amount: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-emerald-500 font-mono font-bold"
                  required
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Payment Method <span className="text-red-500">*</span>
                </label>
                <select
                  value={paymentForm.payment_method}
                  onChange={(e) => setPaymentForm({ ...paymentForm, payment_method: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-emerald-500 bg-white"
                  required
                >
                  {PAYMENT_METHODS.map(m => (
                    <option key={m.value} value={m.value}>{m.label}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Payment Date <span className="text-red-500">*</span>
                </label>
                <input
                  type="date"
                  value={paymentForm.payment_date}
                  onChange={(e) => setPaymentForm({ ...paymentForm, payment_date: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-emerald-500"
                  required
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Reference / Cheque # / Wire Ref
                </label>
                <input
                  type="text"
                  placeholder="e.g. TR-99482, Cheque #00124"
                  value={paymentForm.reference_number}
                  onChange={(e) => setPaymentForm({ ...paymentForm, reference_number: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-emerald-500 font-mono"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Notes
                </label>
                <input
                  type="text"
                  placeholder="Optional internal remarks"
                  value={paymentForm.notes}
                  onChange={(e) => setPaymentForm({ ...paymentForm, notes: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-emerald-500"
                />
              </div>

              {/* Action Buttons */}
              <div className="pt-4 border-t border-slate-200 flex items-center justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setIsPayModalOpen(false)}
                  className="px-4 py-2 text-sm font-medium text-slate-600 hover:text-slate-800 border border-slate-200 rounded-lg hover:bg-slate-50 transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting || !isOnline}
                  className="inline-flex items-center gap-2 px-5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-sm font-semibold shadow-sm transition disabled:opacity-50"
                >
                  {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <ArrowUpRight className="w-4 h-4" />}
                  Confirm Payment
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
