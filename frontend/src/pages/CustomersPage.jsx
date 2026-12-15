/**
 * Customer Management Page for Jadeed Al Jazeera CRM.
 *
 * Supports search, customer type filters, detail drawers, creation and editing modals.
 * Respects salesman assignment boundaries.
 */
import { useState, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { customerApi } from '../api/customers'
import { paymentsApi } from '../api/payments'
import { authApi } from '../api/auth'
import { useAuth } from '../context/AuthContext'
import {
  Users,
  UserPlus,
  Search,
  Filter,
  Phone,
  MapPin,
  CreditCard,
  UserCheck,
  CheckCircle,
  XCircle,
  AlertCircle,
  Loader2,
  X,
  Edit2,
  Trash2,
  Eye,
  Building2,
  Store,
  Utensils,
  Package,
  FileText,
  DollarSign,
} from 'lucide-react'

const CUSTOMER_TYPE_LABELS = {
  SHOP: 'Shop / Grocery',
  SUPERMARKET: 'Supermarket',
  RESTAURANT: 'Restaurant',
  WHOLESALER: 'Wholesaler',
  OTHER: 'Other',
}

const CUSTOMER_TYPE_ICONS = {
  SHOP: Store,
  SUPERMARKET: Building2,
  RESTAURANT: Utensils,
  WHOLESALER: Package,
  OTHER: Users,
}

export default function CustomersPage() {
  const navigate = useNavigate()
  const { isSalesman, isOwner } = useAuth()
  const canManageCustomers = isOwner
  const [customers, setCustomers] = useState([])
  const [salesmen, setSalesmen] = useState([])
  const [loading, setLoading] = useState(true)
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedType, setSelectedType] = useState('ALL')
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Modals & Drawers
  const [isFormModalOpen, setIsFormModalOpen] = useState(false)
  const [isEditing, setIsEditing] = useState(false)
  const [viewingCustomer, setViewingCustomer] = useState(null)
  const [customerBalance, setCustomerBalance] = useState(null)
  const [customerStatement, setCustomerStatement] = useState(null)
  const [ledgerLoading, setLedgerLoading] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  // Form State
  const [formData, setFormData] = useState({
    id: null,
    customer_code: '',
    name: '',
    contact_person: '',
    phone: '',
    email: '',
    trn: '',
    address: '',
    area: '',
    customer_type: 'SHOP',
    credit_limit: '0.00',
    payment_terms: '',
    notes: '',
    assigned_salesman: '',
    is_active: true,
  })

  // Load Salesmen for assignment dropdown (Owner only)
  useEffect(() => {
    if (isOwner) {
      authApi.listUsers().then((users) => {
        const salesStaff = users.filter((u) => u.role === 'SALESMAN' && u.is_active)
        setSalesmen(salesStaff)
      }).catch(() => {})
    }
  }, [isOwner])

  // Load Customers
  const fetchCustomers = useCallback(async () => {
    try {
      setLoading(true)
      const params = {}
      if (searchTerm.trim()) params.search = searchTerm.trim()
      if (selectedType !== 'ALL') params.customer_type = selectedType
      if (statusFilter !== 'ALL') params.is_active = statusFilter === 'ACTIVE'

      const data = await customerApi.getCustomers(params)
      setCustomers(data)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load customers.')
    } finally {
      setLoading(false)
    }
  }, [searchTerm, selectedType, statusFilter])

  useEffect(() => {
    const delayDebounce = setTimeout(() => {
      fetchCustomers()
    }, 250)
    return () => clearTimeout(delayDebounce)
  }, [fetchCustomers])

  // Load customer credit balance & transaction history when drawer opens
  useEffect(() => {
    if (!viewingCustomer?.id) {
      setCustomerBalance(null)
      setCustomerStatement(null)
      return
    }
    let cancelled = false
    async function loadCustomerLedger() {
      setLedgerLoading(true)
      try {
        const [balData, stmtData] = await Promise.all([
          paymentsApi.getCustomerBalance(viewingCustomer.id),
          paymentsApi.getCustomerStatement(viewingCustomer.id),
        ])
        if (!cancelled) {
          setCustomerBalance(balData)
          setCustomerStatement(stmtData)
        }
      } catch (err) {
        console.error('Failed to load customer ledger:', err)
      } finally {
        if (!cancelled) setLedgerLoading(false)
      }
    }
    loadCustomerLedger()
    return () => {
      cancelled = true
    }
  }, [viewingCustomer])

  // Open Add Modal
  const handleOpenAdd = () => {
    setIsEditing(false)
    setFormData({
      id: null,
      customer_code: '',
      name: '',
      contact_person: '',
      phone: '',
      email: '',
      trn: '',
      address: '',
      area: '',
      customer_type: 'SHOP',
      credit_limit: '0.00',
      payment_terms: '',
      notes: '',
      assigned_salesman: '',
      is_active: true,
    })
    setIsFormModalOpen(true)
    setErrorMessage('')
    setSuccessMessage('')
  }

  // Open Edit Modal
  const handleOpenEdit = (customer) => {
    setIsEditing(true)
    setFormData({
      id: customer.id,
      customer_code: customer.customer_code,
      name: customer.name,
      contact_person: customer.contact_person || '',
      phone: customer.phone,
      email: customer.email || '',
      trn: customer.trn || '',
      address: customer.address || '',
      area: customer.area,
      customer_type: customer.customer_type,
      credit_limit: customer.credit_limit || '0.00',
      payment_terms: customer.payment_terms || '',
      notes: customer.notes || '',
      assigned_salesman: customer.assigned_salesman || '',
      is_active: customer.is_active,
    })
    setIsFormModalOpen(true)
    setErrorMessage('')
    setSuccessMessage('')
  }

  // Handle Form Submit
  const handleFormSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    setErrorMessage('')

    try {
      const payload = { ...formData }
      if (!payload.assigned_salesman) {
        delete payload.assigned_salesman
      }
      if (!payload.customer_code) {
        delete payload.customer_code
      }

      if (isEditing) {
        await customerApi.updateCustomer(formData.id, payload)
        setSuccessMessage(`Customer "${formData.name}" updated successfully.`)
      } else {
        await customerApi.createCustomer(payload)
        setSuccessMessage(`Customer "${formData.name}" created successfully.`)
      }
      setIsFormModalOpen(false)
      fetchCustomers()
    } catch (err) {
      const data = err.response?.data
      let msg = 'Failed to save customer.'
      if (data) {
        if (typeof data === 'string') msg = data
        else if (data.detail) msg = data.detail
        else {
          const firstKey = Object.keys(data)[0]
          msg = `${firstKey}: ${Array.isArray(data[firstKey]) ? data[firstKey][0] : data[firstKey]}`
        }
      }
      setErrorMessage(msg)
    } finally {
      setSubmitting(false)
    }
  }

  // Handle Activate / Deactivate
  const handleToggleStatus = async (cust) => {
    setErrorMessage('')
    setSuccessMessage('')
    try {
      if (cust.is_active) {
        await customerApi.deactivateCustomer(cust.id)
        setSuccessMessage(`Customer "${cust.name}" deactivated. Historical records remain intact.`)
      } else {
        await customerApi.activateCustomer(cust.id)
        setSuccessMessage(`Customer "${cust.name}" activated.`)
      }
      if (viewingCustomer?.id === cust.id) {
        setViewingCustomer((prev) => (prev ? { ...prev, is_active: !cust.is_active } : null))
      }
      fetchCustomers()
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to update customer status.')
    }
  }

  // Handle Delete / Deactivation
  const handleDeleteCustomer = async (cust) => {
    const confirmMsg = cust.has_business_history
      ? `Customer "${cust.name}" has historical transactions and will be deactivated rather than permanently deleted. Continue?`
      : `Are you sure you want to permanently delete customer "${cust.name}"?`
    if (!confirm(confirmMsg)) {
      return
    }

    try {
      const res = await customerApi.deleteCustomer(cust.id)
      if (res && res.detail) {
        setSuccessMessage(res.detail)
      } else {
        setSuccessMessage(`Customer "${cust.name}" removed successfully.`)
      }
      if (viewingCustomer?.id === cust.id) setViewingCustomer(null)
      fetchCustomers()
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to delete customer.')
    }
  }

  return (
    <div className="p-4 sm:p-6 max-w-7xl mx-auto space-y-6">
      {/* Top Banner & Title */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <Users className="text-green-600" size={24} />
            Customer Accounts
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            {isSalesman
              ? 'Viewing your assigned accounts and route delivery locations.'
              : 'Company-wide directory of grocery shops, supermarkets, and wholesale accounts.'}
          </p>
        </div>
        {canManageCustomers && (
          <button
            onClick={handleOpenAdd}
            className="inline-flex items-center justify-center gap-2 px-4 py-2 bg-green-600 hover:bg-green-700 text-white text-sm font-semibold rounded-lg shadow-sm transition cursor-pointer"
          >
            <UserPlus size={16} /> Add Customer
          </button>
        )}
      </div>

      {/* Notifications */}
      {errorMessage && (
        <div className="p-3.5 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm flex items-center gap-2">
          <AlertCircle size={18} className="shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}
      {successMessage && (
        <div className="p-3.5 rounded-lg bg-green-50 border border-green-200 text-green-700 text-sm flex items-center gap-2">
          <CheckCircle size={18} className="shrink-0" />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Filter and Search Bar */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col md:flex-row gap-3">
        <div className="relative flex-1">
          <Search size={16} className="absolute left-3 top-3 text-slate-400" />
          <input
            type="text"
            placeholder="Search by customer name, phone, code or area..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-green-500"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 text-xs text-slate-500">
            <Filter size={14} />
            <span>Type:</span>
          </div>
          <select
            value={selectedType}
            onChange={(e) => setSelectedType(e.target.value)}
            className="border border-slate-200 rounded-lg text-xs px-2.5 py-2 bg-white focus:outline-none focus:ring-2 focus:ring-green-500"
          >
            <option value="ALL">All Types</option>
            <option value="SHOP">Shop / Grocery</option>
            <option value="SUPERMARKET">Supermarket</option>
            <option value="RESTAURANT">Restaurant</option>
            <option value="WHOLESALER">Wholesaler</option>
            <option value="OTHER">Other</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="border border-slate-200 rounded-lg text-xs px-2.5 py-2 bg-white focus:outline-none focus:ring-2 focus:ring-green-500"
          >
            <option value="ALL">All Status</option>
            <option value="ACTIVE">Active Only</option>
            <option value="INACTIVE">Inactive Only</option>
          </select>
        </div>
      </div>

      {/* Customer Data Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-500">
            <Loader2 size={24} className="animate-spin mx-auto mb-2 text-green-600" />
            <p className="text-sm">Loading customer accounts...</p>
          </div>
        ) : customers.length === 0 ? (
          <div className="p-12 text-center text-slate-500">
            <Users size={36} className="mx-auto mb-2 text-slate-300" />
            <p className="text-sm font-medium">No customers found</p>
            <p className="text-xs text-slate-400 mt-1">
              Try adjusting your search criteria or add a new customer account.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                  <th className="px-5 py-3">Code & Name</th>
                  <th className="px-5 py-3">Type</th>
                  <th className="px-5 py-3">Phone & Area</th>
                  <th className="px-5 py-3">Credit Limit</th>
                  <th className="px-5 py-3">Outstanding Balance</th>
                  <th className="px-5 py-3">Assigned Salesman</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {customers.map((c) => {
                  const TypeIcon = CUSTOMER_TYPE_ICONS[c.customer_type] || Store

                  return (
                    <tr key={c.id} className="hover:bg-slate-50 transition-colors">
                      <td className="px-5 py-3.5">
                        <div className="font-semibold text-slate-900">{c.name}</div>
                        <div className="text-xs font-mono text-slate-500">{c.customer_code}</div>
                        {c.contact_person && (
                          <div className="text-xs text-slate-400">Attn: {c.contact_person}</div>
                        )}
                      </td>
                      <td className="px-5 py-3.5">
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-700">
                          <TypeIcon size={12} className="text-slate-500" />
                          {CUSTOMER_TYPE_LABELS[c.customer_type] || c.customer_type}
                        </span>
                      </td>
                      <td className="px-5 py-3.5 text-xs text-slate-600">
                        <div className="flex items-center gap-1 font-mono text-slate-700">
                          <Phone size={11} className="text-slate-400" />
                          {c.phone}
                        </div>
                        <div className="flex items-center gap-1 text-slate-500 mt-0.5">
                          <MapPin size={11} className="text-slate-400" />
                          {c.area}
                        </div>
                      </td>
                      <td className="px-5 py-3.5 text-xs font-semibold text-slate-800">
                        AED {parseFloat(c.credit_limit || 0).toLocaleString('en-AE', { minimumFractionDigits: 2 })}
                      </td>
                      <td className="px-5 py-3.5 text-xs">
                        {parseFloat(c.outstanding_balance || 0) > 0 ? (
                          <span className="font-bold text-rose-600">
                            AED {parseFloat(c.outstanding_balance || 0).toLocaleString('en-AE', { minimumFractionDigits: 2 })}
                          </span>
                        ) : (
                          <span className="font-medium text-emerald-600">AED 0.00</span>
                        )}
                        {parseFloat(c.total_credit_sales || 0) > 0 && (
                          <div className="text-[11px] text-slate-400">
                            Credit: AED {parseFloat(c.total_credit_sales || 0).toLocaleString('en-AE', { minimumFractionDigits: 2 })}
                          </div>
                        )}
                      </td>
                      <td className="px-5 py-3.5 text-xs">
                        {c.assigned_salesman_detail ? (
                          <div className="flex items-center gap-1 text-slate-700">
                            <UserCheck size={13} className="text-green-600 shrink-0" />
                            <span className="font-medium truncate max-w-[130px]">
                              {c.assigned_salesman_detail.full_name}
                            </span>
                          </div>
                        ) : (
                          <span className="text-slate-400 italic">Unassigned</span>
                        )}
                      </td>
                      <td className="px-5 py-3.5">
                        {c.is_active ? (
                          <span className="inline-flex items-center gap-1 text-xs text-emerald-700 font-medium">
                            <CheckCircle size={13} className="text-emerald-500" /> Active
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-xs text-slate-400 font-medium">
                            <XCircle size={13} className="text-slate-400" /> Inactive
                          </span>
                        )}
                      </td>
                      <td className="px-5 py-3.5 text-right space-x-1">
                        <button
                          onClick={() => setViewingCustomer(c)}
                          title="View Details"
                          className="text-slate-500 hover:text-slate-800 p-1.5 rounded-lg hover:bg-slate-100 transition cursor-pointer"
                        >
                          <Eye size={16} />
                        </button>
                        {canManageCustomers && (
                          <>
                            <button
                              onClick={() => handleOpenEdit(c)}
                              title="Edit Customer"
                              className="text-blue-600 hover:text-blue-800 p-1.5 rounded-lg hover:bg-blue-50 transition cursor-pointer"
                            >
                              <Edit2 size={16} />
                            </button>
                            <button
                              onClick={() => handleToggleStatus(c)}
                              title={c.is_active ? 'Deactivate Customer' : 'Activate Customer'}
                              className={`p-1.5 rounded-lg transition cursor-pointer ${
                                c.is_active
                                  ? 'text-amber-600 hover:text-amber-800 hover:bg-amber-50'
                                  : 'text-emerald-600 hover:text-emerald-800 hover:bg-emerald-50'
                              }`}
                            >
                              {c.is_active ? <XCircle size={16} /> : <CheckCircle size={16} />}
                            </button>
                            <button
                              onClick={() => handleDeleteCustomer(c)}
                              title="Delete or Deactivate Customer"
                              className="text-red-500 hover:text-red-700 p-1.5 rounded-lg hover:bg-red-50 transition cursor-pointer"
                            >
                              <Trash2 size={16} />
                            </button>
                          </>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add / Edit Customer Modal */}
      {isFormModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl shadow-xl max-w-xl w-full p-6 relative my-8">
            <button
              onClick={() => setIsFormModalOpen(false)}
              className="absolute top-4 right-4 text-slate-400 hover:text-slate-600 cursor-pointer"
            >
              <X size={20} />
            </button>
            <h2 className="text-lg font-bold text-slate-900 mb-1">
              {isEditing ? 'Edit Customer Account' : 'Add New Customer'}
            </h2>
            <p className="text-xs text-slate-500 mb-4">
              Enter the client shop, supermarket, or cafeteria account details.
            </p>

            <form onSubmit={handleFormSubmit} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Customer Code (Optional)
                  </label>
                  <input
                    type="text"
                    value={formData.customer_code}
                    onChange={(e) => setFormData({ ...formData, customer_code: e.target.value })}
                    placeholder="Auto-generated if blank (e.g. CUST-0001)"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Business / Shop Name *
                  </label>
                  <input
                    type="text"
                    required
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                    placeholder="e.g. Al Madina Supermarket"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Contact Person
                  </label>
                  <input
                    type="text"
                    value={formData.contact_person}
                    onChange={(e) => setFormData({ ...formData, contact_person: e.target.value })}
                    placeholder="Manager / Owner name"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Phone Number (UAE) *
                  </label>
                  <input
                    type="text"
                    required
                    value={formData.phone}
                    onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                    placeholder="+971 50 ..."
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Customer Type
                  </label>
                  <select
                    value={formData.customer_type}
                    onChange={(e) => setFormData({ ...formData, customer_type: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-green-500 focus:outline-none"
                  >
                    <option value="SHOP">Shop / Grocery</option>
                    <option value="SUPERMARKET">Supermarket</option>
                    <option value="RESTAURANT">Restaurant / Cafeteria</option>
                    <option value="WHOLESALER">Wholesaler</option>
                    <option value="OTHER">Other</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Area / Delivery Zone *
                  </label>
                  <input
                    type="text"
                    required
                    value={formData.area}
                    onChange={(e) => setFormData({ ...formData, area: e.target.value })}
                    placeholder="e.g. Deira, Al Barsha, Sharjah"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Customer TRN (Optional — UAE VAT)
                </label>
                <input
                  type="text"
                  value={formData.trn}
                  onChange={(e) => setFormData({ ...formData, trn: e.target.value })}
                  placeholder="15-digit UAE Tax Registration Number"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm font-mono focus:ring-2 focus:ring-green-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Full Delivery Address
                </label>
                <input
                  type="text"
                  value={formData.address}
                  onChange={(e) => setFormData({ ...formData, address: e.target.value })}
                  placeholder="Building name, shop number, landmark..."
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Credit Limit (AED)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={formData.credit_limit}
                    onChange={(e) => setFormData({ ...formData, credit_limit: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Payment Terms
                  </label>
                  <input
                    type="text"
                    value={formData.payment_terms}
                    onChange={(e) => setFormData({ ...formData, payment_terms: e.target.value })}
                    placeholder="e.g. Cash on Delivery, Net 15, Net 30"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Assigned Salesman
                </label>
                <select
                  value={formData.assigned_salesman}
                  onChange={(e) => setFormData({ ...formData, assigned_salesman: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-green-500 focus:outline-none"
                >
                  <option value="">-- Unassigned --</option>
                  {salesmen.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.full_name} ({s.email})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Notes
                </label>
                <textarea
                  rows={2}
                  value={formData.notes}
                  onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
                  placeholder="Delivery instructions, credit remarks, or shop notes..."
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                />
              </div>

              <div className="flex items-center gap-2 pt-1">
                <input
                  type="checkbox"
                  id="is_active"
                  checked={formData.is_active}
                  onChange={(e) => setFormData({ ...formData, is_active: e.target.checked })}
                  className="rounded text-green-600 focus:ring-green-500"
                />
                <label htmlFor="is_active" className="text-xs font-semibold text-slate-700">
                  Account is active and eligible for egg orders
                </label>
              </div>

              <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsFormModalOpen(false)}
                  className="px-4 py-2 border border-slate-300 text-slate-700 rounded-lg text-sm hover:bg-slate-50 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-2 bg-green-600 hover:bg-green-700 text-white rounded-lg text-sm font-semibold flex items-center gap-2 disabled:opacity-50 cursor-pointer"
                >
                  {submitting && <Loader2 size={16} className="animate-spin" />}
                  {isEditing ? 'Save Changes' : 'Create Customer'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Customer Detail Drawer */}
      {viewingCustomer && (
        <div className="fixed inset-0 z-50 flex items-center justify-end bg-black/40 p-0 sm:p-4">
          <div className="bg-white h-full sm:h-auto sm:max-h-[90vh] sm:rounded-2xl shadow-2xl max-w-lg w-full p-6 overflow-y-auto relative flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between pb-4 border-b border-slate-100">
                <div>
                  <h3 className="text-base font-bold text-slate-900">{viewingCustomer.name}</h3>
                  <span className="text-xs font-mono text-green-700 bg-green-50 px-2 py-0.5 rounded-md font-semibold">
                    {viewingCustomer.customer_code}
                  </span>
                </div>
                <button
                  onClick={() => setViewingCustomer(null)}
                  className="text-slate-400 hover:text-slate-600 cursor-pointer"
                >
                  <X size={20} />
                </button>
              </div>

              <div className="py-4 space-y-4 text-xs">
                <div>
                  <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Category & Type</p>
                  <p className="text-sm font-medium text-slate-800">
                    {CUSTOMER_TYPE_LABELS[viewingCustomer.customer_type] || viewingCustomer.customer_type}
                  </p>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Contact Person</p>
                    <p className="text-sm font-medium text-slate-800">
                      {viewingCustomer.contact_person || '—'}
                    </p>
                  </div>
                  <div>
                    <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Phone Number</p>
                    <p className="text-sm font-mono font-medium text-slate-800">
                      {viewingCustomer.phone}
                    </p>
                  </div>
                </div>

                <div>
                  <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">UAE VAT TRN</p>
                  <p className="text-sm font-mono font-medium text-slate-800">
                    {viewingCustomer.trn || 'Not provided'}
                  </p>
                </div>

                <div>
                  <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Delivery Route & Area</p>
                  <p className="text-sm font-medium text-slate-800">{viewingCustomer.area || '—'}</p>
                  {viewingCustomer.address && (
                    <p className="text-xs text-slate-500 mt-0.5">{viewingCustomer.address}</p>
                  )}
                </div>

                {viewingCustomer.payment_terms && (
                  <div>
                    <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Payment Terms</p>
                    <p className="text-sm font-medium text-slate-800">{viewingCustomer.payment_terms}</p>
                  </div>
                )}

                {viewingCustomer.notes && (
                  <div>
                    <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Notes</p>
                    <p className="text-sm text-slate-700 whitespace-pre-wrap">{viewingCustomer.notes}</p>
                  </div>
                )}

                <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-200 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-700 flex items-center gap-1">
                      <CreditCard size={14} className="text-green-600" />
                      Credit & Balance Summary
                    </span>
                    <span className="text-[11px] text-slate-500">
                      Limit: AED {parseFloat(viewingCustomer.credit_limit || 0).toLocaleString('en-AE', { minimumFractionDigits: 2 })}
                    </span>
                  </div>

                  {ledgerLoading ? (
                    <div className="py-3 text-center text-slate-400 flex items-center justify-center gap-1.5">
                      <Loader2 size={14} className="animate-spin" /> Loading credit ledger...
                    </div>
                  ) : (
                    <div className="grid grid-cols-3 gap-2 pt-1">
                      <div className="bg-white p-2.5 rounded-lg border border-slate-200">
                        <p className="text-[10px] font-semibold text-slate-500 uppercase">Credit Sales</p>
                        <p className="text-xs font-bold text-slate-900 mt-0.5">
                          AED {Number(customerBalance?.total_credit_sales ?? viewingCustomer.total_credit_sales ?? 0).toLocaleString('en-AE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                        </p>
                      </div>
                      <div className="bg-white p-2.5 rounded-lg border border-slate-200">
                        <p className="text-[10px] font-semibold text-slate-500 uppercase">Payments Received</p>
                        <p className="text-xs font-bold text-emerald-700 mt-0.5">
                          AED {Number(customerBalance?.total_payments ?? viewingCustomer.total_payments ?? 0).toLocaleString('en-AE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                        </p>
                      </div>
                      <div className="bg-white p-2.5 rounded-lg border border-slate-200">
                        <p className="text-[10px] font-semibold text-slate-500 uppercase">Outstanding</p>
                        <p className={`text-xs font-bold mt-0.5 ${Number(customerBalance?.outstanding_balance ?? viewingCustomer.outstanding_balance ?? 0) > 0 ? 'text-rose-600' : 'text-emerald-700'}`}>
                          AED {Number(customerBalance?.outstanding_balance ?? viewingCustomer.outstanding_balance ?? 0).toLocaleString('en-AE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                        </p>
                      </div>
                    </div>
                  )}
                </div>

                {/* Transaction History */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <p className="font-semibold text-slate-500 uppercase tracking-wider">
                      Transaction History ({customerStatement?.transactions?.length || 0})
                    </p>
                  </div>
                  {ledgerLoading ? null : !customerStatement || customerStatement.transactions.length === 0 ? (
                    <div className="p-3 bg-slate-50 rounded-lg border border-slate-200 text-slate-500 text-center">
                      No invoices or payments recorded yet.
                    </div>
                  ) : (
                    <div className="border border-slate-200 rounded-xl overflow-hidden max-h-56 overflow-y-auto divide-y divide-slate-100">
                      {customerStatement.transactions.map((tx, idx) => (
                        <div key={idx} className="p-2.5 bg-white flex items-center justify-between gap-2">
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5">
                              <span className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                                tx.type === 'INVOICE'
                                  ? 'bg-blue-100 text-blue-800'
                                  : 'bg-emerald-100 text-emerald-800'
                              }`}>
                                {tx.type === 'INVOICE' ? 'Sale' : 'Payment'}
                              </span>
                              <span className="font-mono font-semibold text-slate-800">{tx.reference}</span>
                              <span className="text-slate-400">{tx.date}</span>
                            </div>
                            <p className="text-[11px] text-slate-500 truncate mt-0.5">{tx.description}</p>
                          </div>
                          <div className="text-right shrink-0">
                            {Number(tx.debit) > 0 ? (
                              <div className="font-mono font-semibold text-blue-700">
                                +{Number(tx.debit).toFixed(2)}
                              </div>
                            ) : (
                              <div className="font-mono font-semibold text-emerald-700">
                                -{Number(tx.credit).toFixed(2)}
                              </div>
                            )}
                            <div className="text-[10px] font-mono text-slate-400">
                              Bal: {Number(tx.running_balance ?? tx.balance ?? 0).toFixed(2)}
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div>
                  <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Assigned Salesman</p>
                  <p className="text-sm font-medium text-slate-800">
                    {viewingCustomer.assigned_salesman_detail?.full_name || 'Unassigned (House Account)'}
                  </p>
                </div>

                <div className="grid grid-cols-2 gap-3 pt-2 text-[11px] text-slate-400 border-t border-slate-100">
                  <div>
                    <span>Created: </span>
                    <span>{new Date(viewingCustomer.created_at).toLocaleDateString('en-AE')}</span>
                  </div>
                  <div>
                    <span>Last Updated: </span>
                    <span>{new Date(viewingCustomer.updated_at).toLocaleDateString('en-AE')}</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="pt-4 border-t border-slate-100 flex flex-wrap items-center justify-end gap-2">
              <button
                onClick={() => {
                  const cid = viewingCustomer.id
                  setViewingCustomer(null)
                  navigate(`/payments?customer=${cid}`)
                }}
                className="inline-flex items-center gap-1 px-3.5 py-1.5 bg-emerald-600 text-white hover:bg-emerald-700 rounded-lg text-xs font-semibold cursor-pointer"
              >
                <DollarSign size={13} /> Collect Payment
              </button>
              <button
                onClick={() => {
                  const cid = viewingCustomer.id
                  setViewingCustomer(null)
                  navigate(`/statement?customer=${cid}`)
                }}
                className="inline-flex items-center gap-1 px-3.5 py-1.5 bg-slate-100 text-slate-700 hover:bg-slate-200 rounded-lg text-xs font-semibold cursor-pointer"
              >
                <FileText size={13} /> Statement
              </button>
              {canManageCustomers && (
                <button
                  onClick={() => {
                    setViewingCustomer(null)
                    handleOpenEdit(viewingCustomer)
                  }}
                  className="px-3.5 py-1.5 bg-blue-50 text-blue-700 hover:bg-blue-100 rounded-lg text-xs font-semibold cursor-pointer"
                >
                  Edit Account
                </button>
              )}
              <button
                onClick={() => setViewingCustomer(null)}
                className="px-3.5 py-1.5 bg-slate-100 text-slate-700 hover:bg-slate-200 rounded-lg text-xs font-semibold cursor-pointer"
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
