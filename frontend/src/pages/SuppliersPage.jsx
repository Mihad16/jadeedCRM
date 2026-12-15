/**
 * Supplier Management Page for Jadeed Al Jazeera CRM.
 *
 * Poultry farms, hatcheries, and feed/egg suppliers.
 */
import { useState, useEffect, useCallback } from 'react'
import { supplierApi } from '../api/suppliers'
import { useAuth } from '../context/AuthContext'
import {
  Truck,
  Plus,
  Search,
  Phone,
  Mail,
  MapPin,
  CheckCircle,
  XCircle,
  AlertCircle,
  Loader2,
  X,
  Edit2,
  Trash2,
  Eye,
  Building2,
} from 'lucide-react'

export default function SuppliersPage() {
  const { isOwner } = useAuth()
  const canManageSuppliers = isOwner
  const [suppliers, setSuppliers] = useState([])
  const [loading, setLoading] = useState(true)
  const [searchTerm, setSearchTerm] = useState('')
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Modals & Drawers
  const [isFormModalOpen, setIsFormModalOpen] = useState(false)
  const [isEditing, setIsEditing] = useState(false)
  const [viewingSupplier, setViewingSupplier] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  // Form State
  const [formData, setFormData] = useState({
    id: null,
    supplier_code: '',
    name: '',
    contact_person: '',
    phone: '',
    email: '',
    trn: '',
    city: '',
    country: 'United Arab Emirates',
    address: '',
    notes: '',
    is_active: true,
  })
  const [formErrors, setFormErrors] = useState({})
  const [modalError, setModalError] = useState('')

  // Load Suppliers
  const fetchSuppliers = useCallback(async () => {
    try {
      setLoading(true)
      const params = {}
      if (searchTerm.trim()) params.search = searchTerm.trim()
      if (statusFilter !== 'ALL') params.is_active = statusFilter === 'ACTIVE'

      const data = await supplierApi.getSuppliers(params)
      setSuppliers(data)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load suppliers.')
    } finally {
      setLoading(false)
    }
  }, [searchTerm, statusFilter])

  useEffect(() => {
    const delayDebounce = setTimeout(() => {
      fetchSuppliers()
    }, 250)
    return () => clearTimeout(delayDebounce)
  }, [fetchSuppliers])

  // Open Add Modal
  const handleOpenAdd = () => {
    setIsEditing(false)
    setFormData({
      id: null,
      supplier_code: '',
      name: '',
      contact_person: '',
      phone: '',
      email: '',
      trn: '',
      city: '',
      country: 'United Arab Emirates',
      address: '',
      notes: '',
      is_active: true,
    })
    setFormErrors({})
    setModalError('')
    setIsFormModalOpen(true)
    setErrorMessage('')
    setSuccessMessage('')
  }

  // Open Edit Modal
  const handleOpenEdit = (sup) => {
    setIsEditing(true)
    setFormData({
      id: sup.id,
      supplier_code: sup.supplier_code || '',
      name: sup.name || '',
      contact_person: sup.contact_person || '',
      phone: sup.phone || '',
      email: sup.email || '',
      trn: sup.trn || '',
      city: sup.city || '',
      country: sup.country || 'United Arab Emirates',
      address: sup.address || '',
      notes: sup.notes || '',
      is_active: sup.is_active,
    })
    setFormErrors({})
    setModalError('')
    setIsFormModalOpen(true)
    setErrorMessage('')
    setSuccessMessage('')
  }

  const updateField = (field, value) => {
    setFormData((prev) => ({ ...prev, [field]: value }))
    if (formErrors[field]) {
      setFormErrors((prev) => {
        const next = { ...prev }
        delete next[field]
        return next
      })
    }
    if (modalError) setModalError('')
  }

  // Handle Form Submit
  const handleFormSubmit = async (e) => {
    e.preventDefault()
    setErrorMessage('')
    setModalError('')

    const nextErrors = {}
    if (!formData.name.trim()) {
      nextErrors.name = 'Supplier name is required.'
    }
    if (!formData.phone.trim()) {
      nextErrors.phone = 'Phone number is required.'
    }
    if (!formData.city.trim()) {
      nextErrors.city = 'City is required.'
    }
    if (isEditing && !formData.supplier_code.trim()) {
      nextErrors.supplier_code = 'Supplier code cannot be blank.'
    }

    if (Object.keys(nextErrors).length > 0) {
      setFormErrors(nextErrors)
      setModalError('Please enter all required supplier fields before submitting.')
      return
    }

    setFormErrors({})
    setSubmitting(true)

    try {
      const payload = {
        name: formData.name.trim(),
        contact_person: formData.contact_person.trim(),
        phone: formData.phone.trim(),
        email: formData.email.trim(),
        trn: formData.trn.trim(),
        city: formData.city.trim(),
        country: formData.country.trim() || 'United Arab Emirates',
        address: formData.address.trim(),
        notes: formData.notes.trim(),
        is_active: formData.is_active,
      }
      const trimmedCode = formData.supplier_code.trim()
      if (trimmedCode) {
        payload.supplier_code = trimmedCode
      }

      if (isEditing) {
        await supplierApi.updateSupplier(formData.id, payload)
        setSuccessMessage(`Supplier "${payload.name}" updated successfully.`)
      } else {
        await supplierApi.createSupplier(payload)
        setSuccessMessage(`Supplier "${payload.name}" registered successfully.`)
      }
      setIsFormModalOpen(false)
      fetchSuppliers()
    } catch (err) {
      const data = err.response?.data
      let msg = 'Failed to save supplier.'
      const apiFieldErrors = {}
      if (data) {
        if (typeof data === 'string') {
          msg = data
        } else if (data.detail) {
          msg = data.detail
        } else {
          for (const [key, val] of Object.entries(data)) {
            apiFieldErrors[key] = Array.isArray(val) ? val[0] : String(val)
          }
          const firstKey = Object.keys(data)[0]
          msg = `${firstKey}: ${apiFieldErrors[firstKey]}`
        }
      }
      if (Object.keys(apiFieldErrors).length > 0) {
        setFormErrors(apiFieldErrors)
      }
      setModalError(msg)
    } finally {
      setSubmitting(false)
    }
  }

  // Handle Activate / Deactivate
  const handleToggleStatus = async (sup) => {
    setErrorMessage('')
    setSuccessMessage('')
    try {
      if (sup.is_active) {
        await supplierApi.deactivateSupplier(sup.id)
        setSuccessMessage(`Supplier "${sup.name}" deactivated. Historical records remain intact.`)
      } else {
        await supplierApi.activateSupplier(sup.id)
        setSuccessMessage(`Supplier "${sup.name}" activated.`)
      }
      if (viewingSupplier?.id === sup.id) {
        setViewingSupplier((prev) => (prev ? { ...prev, is_active: !sup.is_active } : null))
      }
      fetchSuppliers()
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to update supplier status.')
    }
  }

  // Handle Delete
  const handleDeleteSupplier = async (sup) => {
    const confirmMsg = sup.has_business_history
      ? `Supplier "${sup.name}" has historical transactions and will be deactivated rather than permanently deleted. Continue?`
      : `Are you sure you want to permanently delete supplier "${sup.name}"?`
    if (!confirm(confirmMsg)) {
      return
    }

    try {
      const res = await supplierApi.deleteSupplier(sup.id)
      setSuccessMessage(res?.detail || `Supplier "${sup.name}" removed successfully.`)
      if (viewingSupplier?.id === sup.id) setViewingSupplier(null)
      fetchSuppliers()
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to delete supplier.')
    }
  }

  return (
    <div className="p-4 sm:p-6 max-w-7xl mx-auto space-y-6">
      {/* Top Banner & Title */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <Truck className="text-green-600" size={24} />
            Suppliers & Poultry Farms
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Directory of source poultry farms and egg hatcheries delivering inventory.
          </p>
        </div>
        {canManageSuppliers && (
          <button
            onClick={handleOpenAdd}
            className="inline-flex items-center justify-center gap-2 px-4 py-2 bg-green-600 hover:bg-green-700 text-white text-sm font-semibold rounded-lg shadow-sm transition cursor-pointer"
          >
            <Plus size={16} /> Add Supplier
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

      {/* Search Bar */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col md:flex-row gap-3">
        <div className="relative flex-1">
          <Search size={16} className="absolute left-3 top-3 text-slate-400" />
          <input
            type="text"
            placeholder="Search by supplier farm name, contact person, code, city, country, TRN or phone..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-green-500"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 border border-slate-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-green-500"
        >
          <option value="ALL">All Statuses</option>
          <option value="ACTIVE">Active Only</option>
          <option value="INACTIVE">Inactive Only</option>
        </select>
      </div>

      {/* Supplier Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-500">
            <Loader2 size={24} className="animate-spin mx-auto mb-2 text-green-600" />
            <p className="text-sm">Loading supplier farms...</p>
          </div>
        ) : suppliers.length === 0 ? (
          <div className="p-12 text-center text-slate-500">
            <Building2 size={36} className="mx-auto mb-2 text-slate-300" />
            <p className="text-sm font-medium">No suppliers found</p>
            <p className="text-xs text-slate-400 mt-1">Add your poultry farms and egg providers.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                  <th className="px-5 py-3">Code & Supplier</th>
                  <th className="px-5 py-3">Contact Person</th>
                  <th className="px-5 py-3">Phone & Email</th>
                  <th className="px-5 py-3">City & Address</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {suppliers.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50 transition-colors">
                    <td className="px-5 py-3.5">
                      <div className="font-semibold text-slate-900">{s.name}</div>
                      <div className="text-xs font-mono text-slate-500">{s.supplier_code}</div>
                      {s.trn && (
                        <div className="text-[11px] font-mono text-slate-400">TRN: {s.trn}</div>
                      )}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-700">
                      {s.contact_person || <span className="text-slate-400">—</span>}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600">
                      <div className="flex items-center gap-1 font-mono text-slate-700">
                        <Phone size={11} className="text-slate-400" />
                        {s.phone}
                      </div>
                      {s.email && (
                        <div className="flex items-center gap-1 text-slate-500 mt-0.5">
                          <Mail size={11} className="text-slate-400" />
                          {s.email}
                        </div>
                      )}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600">
                      <div className="flex items-center gap-1 font-medium text-slate-700">
                        <MapPin size={11} className="text-green-600 shrink-0" />
                        <span>{s.city || '—'}</span>
                      </div>
                      {s.address && (
                        <div className="text-slate-400 truncate max-w-[200px] mt-0.5 pl-4">
                          {s.address}
                        </div>
                      )}
                    </td>
                    <td className="px-5 py-3.5">
                      {s.is_active ? (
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
                        onClick={() => setViewingSupplier(s)}
                        title="View Supplier Details"
                        className="text-slate-500 hover:text-slate-800 p-1.5 rounded-lg hover:bg-slate-100 transition cursor-pointer"
                      >
                        <Eye size={16} />
                      </button>
                      {canManageSuppliers && (
                        <>
                          <button
                            onClick={() => handleOpenEdit(s)}
                            title="Edit Supplier"
                            className="text-blue-600 hover:text-blue-800 p-1.5 rounded-lg hover:bg-blue-50 transition cursor-pointer"
                          >
                            <Edit2 size={16} />
                          </button>
                          <button
                            onClick={() => handleToggleStatus(s)}
                            title={s.is_active ? 'Deactivate Supplier' : 'Activate Supplier'}
                            className={`p-1.5 rounded-lg transition cursor-pointer ${
                              s.is_active
                                ? 'text-amber-600 hover:text-amber-800 hover:bg-amber-50'
                                : 'text-emerald-600 hover:text-emerald-800 hover:bg-emerald-50'
                            }`}
                          >
                            {s.is_active ? <XCircle size={16} /> : <CheckCircle size={16} />}
                          </button>
                          <button
                            onClick={() => handleDeleteSupplier(s)}
                            title="Delete Supplier"
                            className="text-red-500 hover:text-red-700 p-1.5 rounded-lg hover:bg-red-50 transition cursor-pointer"
                          >
                            <Trash2 size={16} />
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add / Edit Supplier Modal */}
      {isFormModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl shadow-xl max-w-lg w-full p-6 relative my-8">
            <button
              onClick={() => setIsFormModalOpen(false)}
              className="absolute top-4 right-4 text-slate-400 hover:text-slate-600 cursor-pointer"
            >
              <X size={20} />
            </button>
            <h2 className="text-lg font-bold text-slate-900 mb-1">
              {isEditing ? 'Edit Supplier Record' : 'Add New Supplier Farm'}
            </h2>
            <p className="text-xs text-slate-500 mb-4">
              Enter poultry farm or egg supplier contact and location information.
            </p>

            <form onSubmit={handleFormSubmit} noValidate className="space-y-4">
              {modalError && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs flex items-center gap-2">
                  <AlertCircle size={16} className="shrink-0" />
                  <span>{modalError}</span>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    {isEditing ? 'Supplier Code *' : 'Supplier Code (Optional)'}
                  </label>
                  <input
                    type="text"
                    value={formData.supplier_code}
                    onChange={(e) => updateField('supplier_code', e.target.value)}
                    placeholder="Auto-generated if blank (e.g. SUP-0001)"
                    className={`w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none ${
                      formErrors.supplier_code ? 'border-red-400 bg-red-50/30' : 'border-slate-300'
                    }`}
                  />
                  {formErrors.supplier_code && (
                    <p className="text-xs text-red-600 mt-1">{formErrors.supplier_code}</p>
                  )}
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Farm / Supplier Name *
                  </label>
                  <input
                    type="text"
                    required
                    value={formData.name}
                    onChange={(e) => updateField('name', e.target.value)}
                    placeholder="e.g. Al Ain Poultry Farms"
                    className={`w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none ${
                      formErrors.name ? 'border-red-400 bg-red-50/30' : 'border-slate-300'
                    }`}
                  />
                  {formErrors.name && (
                    <p className="text-xs text-red-600 mt-1">{formErrors.name}</p>
                  )}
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
                    onChange={(e) => updateField('contact_person', e.target.value)}
                    placeholder="e.g. Dr. Tariq"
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
                    onChange={(e) => updateField('phone', e.target.value)}
                    placeholder="+971 3 ..."
                    className={`w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none ${
                      formErrors.phone ? 'border-red-400 bg-red-50/30' : 'border-slate-300'
                    }`}
                  />
                  {formErrors.phone && (
                    <p className="text-xs text-red-600 mt-1">{formErrors.phone}</p>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    City *
                  </label>
                  <input
                    type="text"
                    required
                    value={formData.city}
                    onChange={(e) => updateField('city', e.target.value)}
                    placeholder="e.g. Al Ain, Dubai, Sharjah"
                    className={`w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none ${
                      formErrors.city ? 'border-red-400 bg-red-50/30' : 'border-slate-300'
                    }`}
                  />
                  {formErrors.city && (
                    <p className="text-xs text-red-600 mt-1">{formErrors.city}</p>
                  )}
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Email Address
                  </label>
                  <input
                    type="email"
                    value={formData.email}
                    onChange={(e) => updateField('email', e.target.value)}
                    placeholder="orders@alainpoultry.ae"
                    className={`w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none ${
                      formErrors.email ? 'border-red-400 bg-red-50/30' : 'border-slate-300'
                    }`}
                  />
                  {formErrors.email && (
                    <p className="text-xs text-red-600 mt-1">{formErrors.email}</p>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Country of Origin
                  </label>
                  <input
                    type="text"
                    value={formData.country}
                    onChange={(e) => updateField('country', e.target.value)}
                    placeholder="United Arab Emirates, Brazil, Turkey..."
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Supplier TRN (Optional — UAE VAT)
                  </label>
                  <input
                    type="text"
                    value={formData.trn}
                    onChange={(e) => updateField('trn', e.target.value)}
                    placeholder="15-digit UAE Tax Registration Number"
                    className={`w-full px-3 py-2 border rounded-lg text-sm font-mono focus:ring-2 focus:ring-green-500 focus:outline-none ${
                      formErrors.trn ? 'border-red-400 bg-red-50/30' : 'border-slate-300'
                    }`}
                  />
                  {formErrors.trn && (
                    <p className="text-xs text-red-600 mt-1">{formErrors.trn}</p>
                  )}
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Farm / Warehouse Address
                </label>
                <input
                  type="text"
                  value={formData.address}
                  onChange={(e) => updateField('address', e.target.value)}
                  placeholder="Al Hayer Road, Al Ain, UAE"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Notes
                </label>
                <textarea
                  rows={2}
                  value={formData.notes}
                  onChange={(e) => updateField('notes', e.target.value)}
                  placeholder="Internal notes, delivery schedule, or quality remarks..."
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                />
              </div>

              <div className="flex items-center gap-2 pt-1">
                <input
                  type="checkbox"
                  id="sup_is_active"
                  checked={formData.is_active}
                  onChange={(e) => setFormData({ ...formData, is_active: e.target.checked })}
                  className="rounded text-green-600 focus:ring-green-500"
                />
                <label htmlFor="sup_is_active" className="text-xs font-semibold text-slate-700">
                  Supplier is active for egg shipments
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
                  {isEditing ? 'Save Changes' : 'Create Supplier'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Supplier Detail Drawer */}
      {viewingSupplier && (
        <div className="fixed inset-0 z-50 flex items-center justify-end bg-black/40 p-0 sm:p-4">
          <div className="bg-white h-full sm:h-auto sm:max-h-[90vh] sm:rounded-2xl shadow-2xl max-w-lg w-full p-6 overflow-y-auto relative flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between pb-4 border-b border-slate-100">
                <div>
                  <h3 className="text-base font-bold text-slate-900">{viewingSupplier.name}</h3>
                  <span className="text-xs font-mono text-green-700 bg-green-50 px-2 py-0.5 rounded-md font-semibold">
                    {viewingSupplier.supplier_code}
                  </span>
                </div>
                <button
                  onClick={() => setViewingSupplier(null)}
                  className="text-slate-400 hover:text-slate-600 cursor-pointer"
                >
                  <X size={20} />
                </button>
              </div>

              <div className="py-4 space-y-4 text-xs">
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Contact Person</p>
                    <p className="text-sm font-medium text-slate-800">
                      {viewingSupplier.contact_person || '—'}
                    </p>
                  </div>
                  <div>
                    <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Phone Number</p>
                    <p className="text-sm font-mono font-medium text-slate-800">
                      {viewingSupplier.phone}
                    </p>
                  </div>
                </div>

                <div>
                  <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Email</p>
                  <p className="text-sm font-medium text-slate-800">
                    {viewingSupplier.email || '—'}
                  </p>
                </div>

                <div>
                  <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">UAE VAT TRN</p>
                  <p className="text-sm font-mono font-medium text-slate-800">
                    {viewingSupplier.trn || 'Not provided'}
                  </p>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Country of Origin</p>
                    <p className="text-sm font-medium text-slate-800">{viewingSupplier.country || '—'}</p>
                  </div>
                  <div>
                    <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">City</p>
                    <p className="text-sm font-medium text-slate-800">{viewingSupplier.city || '—'}</p>
                  </div>
                </div>

                <div>
                  <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Location / Address</p>
                  <p className="text-sm font-medium text-slate-800">{viewingSupplier.address || '—'}</p>
                </div>

                {viewingSupplier.notes && (
                  <div>
                    <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Notes</p>
                    <p className="text-sm text-slate-700 whitespace-pre-wrap">{viewingSupplier.notes}</p>
                  </div>
                )}

                <div className="grid grid-cols-2 gap-3 pt-2 text-[11px] text-slate-400 border-t border-slate-100">
                  <div>
                    <span>Registered: </span>
                    <span>{new Date(viewingSupplier.created_at).toLocaleDateString('en-AE')}</span>
                  </div>
                  <div>
                    <span>Last Updated: </span>
                    <span>{new Date(viewingSupplier.updated_at).toLocaleDateString('en-AE')}</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="pt-4 border-t border-slate-100 flex items-center justify-end gap-2">
              {canManageSuppliers && (
                <button
                  onClick={() => {
                    setViewingSupplier(null)
                    handleOpenEdit(viewingSupplier)
                  }}
                  className="px-3.5 py-1.5 bg-blue-50 text-blue-700 hover:bg-blue-100 rounded-lg text-xs font-semibold cursor-pointer"
                >
                  Edit Supplier
                </button>
              )}
              <button
                onClick={() => setViewingSupplier(null)}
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
