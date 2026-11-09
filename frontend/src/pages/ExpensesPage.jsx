/**
 * Operational Expenses Management Page — Day 6.
 *
 * Implements:
 *  - Expense records across categories: FUEL, PACKAGING, MAINTENANCE, TRANSPORT, SALARY, WAREHOUSE, OTHER
 *  - Two-step manager/owner approval workflow
 *  - Receipt references & audit history
 */
import { useState, useEffect, useCallback } from 'react'
import { paymentsApi } from '../api/payments'
import { useAuth } from '../context/AuthContext'
import {
  Receipt,
  Search,
  Plus,
  RefreshCw,
  Loader2,
  AlertCircle,
  CheckCircle2,
  XCircle,
  Fuel,
  Wrench,
  Package,
  Truck,
  Check,
  X,
  DollarSign,
  Clock,
} from 'lucide-react'

const CATEGORIES = [
  { value: 'FUEL', label: 'Fuel (Van / Transport)', icon: Fuel },
  { value: 'MAINTENANCE', label: 'Maintenance & Repairs', icon: Wrench },
  { value: 'PACKAGING', label: 'Packaging & Supplies', icon: Package },
  { value: 'TRANSPORT', label: 'Transport & Freight', icon: Truck },
  { value: 'WAREHOUSE', label: 'Warehouse Operations', icon: Package },
  { value: 'SALARY', label: 'Staff Salaries / Allowances', icon: DollarSign },
  { value: 'OTHER', label: 'Other Operational', icon: Receipt },
]

export default function ExpensesPage() {
  const { user } = useAuth()
  const isManagerOrOwner = ['OWNER', 'MANAGER', 'ACCOUNTANT'].includes(user?.role)

  const [expenses, setExpenses] = useState([])
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Filters
  const [searchTerm, setSearchTerm] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')

  // Modals
  const [showRecordModal, setShowRecordModal] = useState(false)
  const [showRejectModal, setShowRejectModal] = useState(false)
  const [selectedExpense, setSelectedExpense] = useState(null)
  const [rejectReason, setRejectReason] = useState('')
  const [submitting, setSubmitting] = useState(false)

  // Form State
  const [formData, setFormData] = useState({
    category: 'FUEL',
    description: '',
    amount: '',
    paymentMethod: 'CASH',
    receiptReference: '',
    expenseDate: new Date().toISOString().split('T')[0],
  })

  // Load Expenses
  const loadExpenses = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const params = {}
      if (searchTerm) params.search = searchTerm
      if (categoryFilter) params.category = categoryFilter
      if (statusFilter) params.status = statusFilter
      const data = await paymentsApi.getExpenses(params)
      setExpenses(Array.isArray(data) ? data : data.results || [])
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load expenses.')
    } finally {
      setLoading(false)
    }
  }, [searchTerm, categoryFilter, statusFilter])

  useEffect(() => {
    loadExpenses()
  }, [loadExpenses])

  // Open Record Modal
  const openRecordModal = () => {
    setShowRecordModal(true)
    setFormData({
      category: 'FUEL',
      description: '',
      amount: '',
      paymentMethod: 'CASH',
      receiptReference: '',
      expenseDate: new Date().toISOString().split('T')[0],
    })
  }

  // Handle Record Submit
  const handleRecordExpense = async (e) => {
    e.preventDefault()
    if (!formData.amount || Number(formData.amount) <= 0 || !formData.description) {
      setErrorMessage('Please enter a valid positive amount and a clear description.')
      return
    }

    setSubmitting(true)
    setErrorMessage('')
    try {
      const created = await paymentsApi.recordExpense({
        category: formData.category,
        description: formData.description,
        amount: Number(formData.amount).toFixed(2),
        payment_method: formData.paymentMethod,
        receipt_reference: formData.receiptReference,
        expense_date: formData.expenseDate,
      })
      setSuccessMessage(`Expense ${created.expense_number} recorded. Pending manager approval.`)
      setShowRecordModal(false)
      loadExpenses()
      setTimeout(() => setSuccessMessage(''), 5000)
    } catch (err) {
      setErrorMessage(err.response?.data?.error || 'Failed to record expense.')
    } finally {
      setSubmitting(false)
    }
  }

  // Approve Expense (Manager/Owner)
  const handleApprove = async (exp) => {
    setSubmitting(true)
    setErrorMessage('')
    try {
      await paymentsApi.approveExpense(exp.id)
      setSuccessMessage(`Expense ${exp.expense_number} approved.`)
      loadExpenses()
      setTimeout(() => setSuccessMessage(''), 5000)
    } catch (err) {
      setErrorMessage(err.response?.data?.error || 'Failed to approve expense.')
    } finally {
      setSubmitting(false)
    }
  }

  // Reject Expense (Manager/Owner)
  const handleReject = async () => {
    if (!selectedExpense) return
    setSubmitting(true)
    setErrorMessage('')
    try {
      await paymentsApi.rejectExpense(selectedExpense.id, { reason: rejectReason })
      setSuccessMessage(`Expense ${selectedExpense.expense_number} rejected.`)
      setShowRejectModal(false)
      setSelectedExpense(null)
      loadExpenses()
      setTimeout(() => setSuccessMessage(''), 5000)
    } catch (err) {
      setErrorMessage(err.response?.data?.error || 'Failed to reject expense.')
    } finally {
      setSubmitting(false)
    }
  }

  // KPI Calculations
  const approvedTotal = expenses
    .filter((e) => e.status === 'APPROVED')
    .reduce((acc, e) => acc + Number(e.amount), 0)

  const pendingTotal = expenses
    .filter((e) => e.status === 'PENDING')
    .reduce((acc, e) => acc + Number(e.amount), 0)

  const fuelTotal = expenses
    .filter((e) => e.category === 'FUEL' && e.status === 'APPROVED')
    .reduce((acc, e) => acc + Number(e.amount), 0)

  const maintTotal = expenses
    .filter((e) => e.category === 'MAINTENANCE' && e.status === 'APPROVED')
    .reduce((acc, e) => acc + Number(e.amount), 0)

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold text-gray-900">Operational Expenses</h1>
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-purple-100 text-purple-800">
              Audit Managed
            </span>
          </div>
          <p className="text-sm text-gray-500 mt-1">
            Track and authorize route fuel, vehicle repairs, and warehouse operational outlays.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={loadExpenses}
            className="inline-flex items-center gap-1.5 px-3 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 shadow-sm"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>

          <button
            onClick={openRecordModal}
            className="inline-flex items-center gap-1.5 px-4 py-2 border border-transparent rounded-lg text-sm font-medium text-white bg-purple-600 hover:bg-purple-700 shadow-sm"
          >
            <Plus className="w-4 h-4" />
            Record Expense
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm">
          <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Approved Outlays</span>
          <div className="mt-2 text-2xl font-bold text-gray-900">
            {approvedTotal.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED
          </div>
          <p className="text-xs text-emerald-600 mt-1 flex items-center gap-1">
            <CheckCircle2 className="w-3.5 h-3.5" /> Deducted from owner net revenue
          </p>
        </div>

        <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm">
          <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Pending Approval</span>
          <div className="mt-2 text-2xl font-bold text-amber-600">
            {pendingTotal.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED
          </div>
          <p className="text-xs text-amber-600 mt-1 flex items-center gap-1">
            <Clock className="w-3.5 h-3.5" /> Requires manager authorization
          </p>
        </div>

        <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm">
          <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Route Fuel (Diesel)</span>
          <div className="mt-2 text-2xl font-bold text-blue-600">
            {fuelTotal.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED
          </div>
          <p className="text-xs text-gray-500 mt-1">Van distribution fuel</p>
        </div>

        <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm">
          <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Vehicle Maintenance</span>
          <div className="mt-2 text-2xl font-bold text-indigo-600">
            {maintTotal.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED
          </div>
          <p className="text-xs text-gray-500 mt-1">Chiller repairs & servicing</p>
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

      {/* Filters */}
      <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-gray-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search description, expense #, or receipt..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-purple-500 focus:outline-none"
          />
        </div>

        <div className="flex gap-2">
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-purple-500 focus:outline-none"
          >
            <option value="">All Categories</option>
            {CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>{c.label}</option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-purple-500 focus:outline-none"
          >
            <option value="">All Statuses</option>
            <option value="PENDING">Pending</option>
            <option value="APPROVED">Approved</option>
            <option value="REJECTED">Rejected</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-gray-500">
            <Loader2 className="w-8 h-8 animate-spin mx-auto text-purple-600 mb-2" />
            Loading expenses ledger...
          </div>
        ) : expenses.length === 0 ? (
          <div className="p-12 text-center text-gray-500">
            <Receipt className="w-12 h-12 text-gray-300 mx-auto mb-3" />
            <h3 className="text-base font-semibold text-gray-900">No expenses recorded</h3>
            <p className="text-sm text-gray-500 mt-1">Record daily diesel, vehicle maintenance, or packaging bills.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="bg-gray-50 border-b border-gray-200 text-xs font-semibold text-gray-600 uppercase tracking-wider">
                  <th className="py-3 px-4">Expense #</th>
                  <th className="py-3 px-4">Date</th>
                  <th className="py-3 px-4">Category</th>
                  <th className="py-3 px-4">Description</th>
                  <th className="py-3 px-4">Receipt Ref</th>
                  <th className="py-3 px-4">Recorded By</th>
                  <th className="py-3 px-4 text-right">Amount (AED)</th>
                  <th className="py-3 px-4 text-center">Status</th>
                  <th className="py-3 px-4 text-center">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {expenses.map((exp) => (
                  <tr key={exp.id} className="hover:bg-gray-50 transition-colors">
                    <td className="py-3 px-4 font-mono font-medium text-purple-700">
                      {exp.expense_number}
                    </td>
                    <td className="py-3 px-4 text-gray-600 text-xs">{exp.expense_date}</td>
                    <td className="py-3 px-4">
                      <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-purple-50 text-purple-800">
                        {exp.category}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-gray-800 max-w-xs font-medium">
                      {exp.description}
                    </td>
                    <td className="py-3 px-4 text-gray-500 text-xs font-mono">
                      {exp.receipt_reference || '—'}
                    </td>
                    <td className="py-3 px-4 text-gray-600 text-xs">
                      {exp.recorded_by_name}
                    </td>
                    <td className="py-3 px-4 text-right font-bold text-gray-900 font-mono">
                      {Number(exp.amount).toFixed(2)}
                    </td>
                    <td className="py-3 px-4 text-center">
                      <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                        exp.status === 'APPROVED'
                          ? 'bg-emerald-100 text-emerald-800'
                          : exp.status === 'REJECTED'
                          ? 'bg-rose-100 text-rose-800'
                          : 'bg-amber-100 text-amber-800'
                      }`}>
                        {exp.status}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-center">
                      {isManagerOrOwner && exp.status === 'PENDING' ? (
                        <div className="flex items-center justify-center gap-1.5">
                          <button
                            title="Approve Expense"
                            onClick={() => handleApprove(exp)}
                            className="p-1.5 bg-emerald-50 hover:bg-emerald-100 text-emerald-700 rounded transition-colors"
                          >
                            <Check className="w-4 h-4" />
                          </button>
                          <button
                            title="Reject Expense"
                            onClick={() => {
                              setSelectedExpense(exp)
                              setRejectReason('')
                              setShowRejectModal(true)
                            }}
                            className="p-1.5 bg-rose-50 hover:bg-rose-100 text-rose-700 rounded transition-colors"
                          >
                            <X className="w-4 h-4" />
                          </button>
                        </div>
                      ) : (
                        <span className="text-xs text-gray-400">
                          {exp.approved_by_name ? `Approved by ${exp.approved_by_name}` : '—'}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* RECORD EXPENSE MODAL */}
      {showRecordModal && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h3 className="text-lg font-bold text-gray-900">Record Operational Expense</h3>
                <p className="text-xs text-gray-500">Submit fuel, maintenance, or packaging bills for approval.</p>
              </div>
              <button onClick={() => setShowRecordModal(false)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleRecordExpense} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                  Expense Category *
                </label>
                <select
                  value={formData.category}
                  onChange={(e) => setFormData({ ...formData, category: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-purple-500 focus:outline-none"
                >
                  {CATEGORIES.map((c) => (
                    <option key={c.value} value={c.value}>{c.label}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                  Description *
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Diesel fuel for Van #3, Oil filter replacement"
                  value={formData.description}
                  onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-purple-500 focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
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
                    onChange={(e) => setFormData({ ...formData, amount: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm font-bold focus:ring-2 focus:ring-purple-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                    Payment Method
                  </label>
                  <select
                    value={formData.paymentMethod}
                    onChange={(e) => setFormData({ ...formData, paymentMethod: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-purple-500 focus:outline-none"
                  >
                    <option value="CASH">Cash</option>
                    <option value="CARD">Card</option>
                    <option value="BANK_TRANSFER">Bank Wire</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                    Receipt / Invoice Ref
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. ADNOC-9982"
                    value={formData.receiptReference}
                    onChange={(e) => setFormData({ ...formData, receiptReference: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-purple-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                    Date
                  </label>
                  <input
                    type="date"
                    value={formData.expenseDate}
                    onChange={(e) => setFormData({ ...formData, expenseDate: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-purple-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-3 pt-2 border-t">
                <button
                  type="button"
                  onClick={() => setShowRecordModal(false)}
                  className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-1.5 px-5 py-2 rounded-lg text-sm font-medium text-white bg-purple-600 hover:bg-purple-700 disabled:opacity-50 shadow-sm"
                >
                  {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
                  Submit Expense
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* REJECT MODAL */}
      {showRejectModal && selectedExpense && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center gap-3 text-rose-600">
              <XCircle className="w-8 h-8 flex-shrink-0" />
              <div>
                <h3 className="text-lg font-bold text-gray-900">Reject Expense {selectedExpense.expense_number}?</h3>
                <p className="text-xs text-gray-500">{Number(selectedExpense.amount).toFixed(2)} AED — {selectedExpense.description}</p>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                Reason for Rejection
              </label>
              <textarea
                rows={2}
                placeholder="e.g. Missing valid tax invoice receipt..."
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-rose-500 focus:outline-none"
              />
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setShowRejectModal(false)}
                className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={handleReject}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium text-white bg-rose-600 hover:bg-rose-700 disabled:opacity-50 shadow-sm"
              >
                {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
                Confirm Rejection
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
