/**
 * Returns & Damage Management Page for Jadeed Al Jazeera CRM — Day 4.
 *
 * Implements:
 *  - Salesman unsold stock returns review & confirmation workflow
 *  - Damaged / broken egg quarantine tracking
 *  - Damage report form with strict sellable stock deduction
 */
import { useState, useEffect, useCallback } from 'react'
import { inventoryApi } from '../api/inventory'
import { productApi } from '../api/products'
import { authApi } from '../api/auth'
import { useAuth } from '../context/AuthContext'
import VanReturnsPanel from '../components/inventory/VanReturnsPanel'
import {
  RotateCcw,
  ShieldAlert,
  CheckCircle,
  AlertCircle,
  Loader2,
  X,
  Check,
  Truck,
} from 'lucide-react'

export default function ReturnsAndDamagePage() {
  const { isSalesman, isOwner, isManager, isWarehouse } = useAuth()
  const canConfirmReturn = isOwner || isManager || isWarehouse

  const [activeTab, setActiveTab] = useState('VAN_RETURNS') // 'VAN_RETURNS' | 'RETURNS' | 'DAMAGE'
  const [returnRequests, setReturnRequests] = useState([])
  const [damageRecords, setDamageRecords] = useState([])
  const [products, setProducts] = useState([])
  const [warehouses, setWarehouses] = useState([])
  const [packagingUnits, setPackagingUnits] = useState([])
  const [salesmen, setSalesmen] = useState([])

  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Report Damage Modal State
  const [isDamageModalOpen, setIsDamageModalOpen] = useState(false)
  const [damageSubmitting, setDamageSubmitting] = useState(false)
  const [damageForm, setDamageForm] = useState({
    product_id: '',
    location_id: '',
    quantity: '',
    packaging_unit_id: '',
    reason: 'Cracked during road transit / handling',
    notes: '',
  })

  // Action processing IDs
  const [actionInProgressId, setActionInProgressId] = useState(null)

  // Load Data
  const loadData = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const [retData, dmgData, prodList, whList, unitList] = await Promise.all([
        inventoryApi.getReturnRequests(),
        inventoryApi.getDamageRecords(),
        productApi.getProducts({ is_active: true }),
        inventoryApi.getWarehouses({ is_active: true }),
        productApi.getPackagingUnits(),
      ])

      setReturnRequests(retData.results || retData)
      setDamageRecords(dmgData.results || dmgData)
      setProducts(prodList)
      setWarehouses(whList)
      setPackagingUnits(unitList)

      if (!isSalesman) {
        const usersResp = await authApi.listUsers()
        const salesStaff = (usersResp.results || usersResp).filter((u) => u.role === 'SALESMAN' && u.is_active)
        setSalesmen(salesStaff)
      }
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load returns and damage data.')
    } finally {
      setLoading(false)
    }
  }, [isSalesman])

  useEffect(() => {
    loadData()
  }, [loadData])

  // Confirm Return Action
  const handleConfirmReturn = async (id) => {
    setActionInProgressId(id)
    setErrorMessage('')
    setSuccessMessage('')
    try {
      await inventoryApi.confirmReturnRequest(id)
      setSuccessMessage('Return confirmed! Stock has been credited to warehouse depot.')
      loadData()
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || err.response?.data?.non_field_errors?.[0] || 'Failed to confirm return.')
    } finally {
      setActionInProgressId(null)
    }
  }

  // Reject Return Action
  const handleRejectReturn = async (id) => {
    setActionInProgressId(id)
    setErrorMessage('')
    setSuccessMessage('')
    try {
      await inventoryApi.rejectReturnRequest(id)
      setSuccessMessage('Return request marked rejected.')
      loadData()
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to reject return request.')
    } finally {
      setActionInProgressId(null)
    }
  }

  // Open Damage Modal
  const handleOpenDamageModal = () => {
    setDamageForm({
      product_id: products[0]?.id || '',
      location_id: '',
      quantity: '',
      packaging_unit_id: packagingUnits.find((u) => u.name === 'TRAY')?.id || packagingUnits[0]?.id || '',
      reason: 'Cracked during transport / speed bumps',
      notes: '',
    })
    setIsDamageModalOpen(true)
  }

  // Submit Damage Report
  const handleDamageSubmit = async (e) => {
    e.preventDefault()
    setDamageSubmitting(true)
    setErrorMessage('')
    setSuccessMessage('')
    try {
      await inventoryApi.reportDamage(damageForm)
      setSuccessMessage('Damage recorded. Broken eggs have been moved to quarantine and excluded from sellable stock.')
      setIsDamageModalOpen(false)
      loadData()
    } catch (err) {
      const detail = err.response?.data
      if (typeof detail === 'object') {
        const firstError = Object.values(detail)[0]
        setErrorMessage(Array.isArray(firstError) ? firstError[0] : String(firstError))
      } else {
        setErrorMessage('Failed to report damage.')
      }
    } finally {
      setDamageSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2.5">
            <RotateCcw className="text-green-600" size={28} />
            Returns & Damage Management
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Salesman unsold stock returns approval, breakage write-offs, and quarantine tracking.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleOpenDamageModal}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-red-600 hover:bg-red-700 rounded-lg shadow-sm transition-colors"
          >
            <ShieldAlert size={15} />
            Report Damaged Eggs
          </button>
        </div>
      </div>

      {/* Notifications */}
      {errorMessage && (
        <div className="flex items-center gap-3 p-4 bg-red-50 border border-red-200 text-red-700 rounded-xl text-sm">
          <AlertCircle size={18} className="shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}
      {successMessage && (
        <div className="flex items-center gap-3 p-4 bg-green-50 border border-green-200 text-green-700 rounded-xl text-sm">
          <CheckCircle size={18} className="shrink-0" />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Tabs Header */}
      <div className="flex flex-wrap border-b border-slate-200 text-sm font-semibold">
        <button
          onClick={() => setActiveTab('VAN_RETURNS')}
          className={`pb-3 px-4 border-b-2 transition-all flex items-center gap-2 cursor-pointer ${
            activeTab === 'VAN_RETURNS'
              ? 'border-green-600 text-green-700'
              : 'border-transparent text-slate-500 hover:text-slate-700'
          }`}
        >
          <Truck size={16} />
          Van GRV &amp; Damaged Returns
        </button>
        <button
          onClick={() => setActiveTab('RETURNS')}
          className={`pb-3 px-4 border-b-2 transition-all flex items-center gap-2 cursor-pointer ${
            activeTab === 'RETURNS'
              ? 'border-green-600 text-green-700'
              : 'border-transparent text-slate-500 hover:text-slate-700'
          }`}
        >
          <RotateCcw size={16} />
          Unsold Stock Returns ({returnRequests.length})
        </button>
        <button
          onClick={() => setActiveTab('DAMAGE')}
          className={`pb-3 px-4 border-b-2 transition-all flex items-center gap-2 ${
            activeTab === 'DAMAGE'
              ? 'border-red-600 text-red-700'
              : 'border-transparent text-slate-500 hover:text-slate-700'
          }`}
        >
          <ShieldAlert size={16} />
          Damaged / Quarantine Stock ({damageRecords.length})
        </button>
      </div>

      {/* TAB 0: VAN GRV & DAMAGED RETURNS (Verification & Owner Approval) */}
      {activeTab === 'VAN_RETURNS' && <VanReturnsPanel onReturnChanged={loadData} />}

      {/* ------------------------------------------------------------------- */}
      {/* Tab 1: Unsold Stock Returns */}
      {/* ------------------------------------------------------------------- */}
      {activeTab === 'RETURNS' && (
        <div className="bg-white rounded-xl border border-slate-100 shadow-sm overflow-hidden">
          {loading ? (
            <div className="p-12 text-center text-slate-400">
              <Loader2 size={32} className="animate-spin mx-auto text-green-600 mb-2" />
              <p className="text-sm">Loading return requests…</p>
            </div>
          ) : returnRequests.length === 0 ? (
            <div className="p-12 text-center text-slate-400">
              <RotateCcw size={40} className="mx-auto text-slate-300 mb-2" />
              <p className="text-sm font-medium text-slate-600">No return requests on file.</p>
              <p className="text-xs text-slate-400 mt-1">Unsold van stock returned by salesmen will appear here.</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-600">
                <thead className="bg-slate-50/75 text-xs uppercase font-semibold text-slate-500 border-b border-slate-100">
                  <tr>
                    <th className="px-5 py-3.5">Return #</th>
                    <th className="px-4 py-3.5">Date</th>
                    <th className="px-4 py-3.5">Salesman</th>
                    <th className="px-4 py-3.5">Destination Warehouse</th>
                    <th className="px-4 py-3.5">Product</th>
                    <th className="px-4 py-3.5 text-right">Quantity</th>
                    <th className="px-4 py-3.5 text-right">Base Eggs</th>
                    <th className="px-4 py-3.5">Reason</th>
                    <th className="px-4 py-3.5 text-center">Status</th>
                    {canConfirmReturn && <th className="px-5 py-3.5 text-center">Actions</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {returnRequests.map((r) => (
                    <tr key={r.id} className="hover:bg-slate-50/50">
                      <td className="px-5 py-3.5 font-mono text-xs font-semibold text-emerald-700 whitespace-nowrap">
                        {r.return_number || '—'}
                      </td>
                      <td className="px-4 py-3.5 text-xs text-slate-500 whitespace-nowrap">
                        {new Date(r.created_at).toLocaleDateString()}
                      </td>
                      <td className="px-4 py-3.5 font-medium text-slate-800">{r.salesman_name}</td>
                      <td className="px-4 py-3.5 text-slate-600">{r.warehouse_name}</td>
                      <td className="px-4 py-3.5 font-medium text-slate-800">{r.product_name}</td>
                      <td className="px-4 py-3.5 text-right font-medium text-slate-700">
                        {r.quantity} {r.packaging_unit_name}
                      </td>
                      <td className="px-4 py-3.5 text-right font-bold text-slate-900">
                        {r.base_quantity.toLocaleString()}
                      </td>
                      <td className="px-4 py-3.5 text-xs text-slate-500 max-w-xs truncate">{r.reason}</td>
                      <td className="px-4 py-3.5 text-center">
                        <span
                          className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold ${
                            r.status === 'CONFIRMED'
                              ? 'bg-green-50 text-green-700 border border-green-200'
                              : r.status === 'PENDING'
                              ? 'bg-amber-50 text-amber-700 border border-amber-200'
                              : 'bg-red-50 text-red-700 border border-red-200'
                          }`}
                        >
                          {r.status_display}
                        </span>
                      </td>
                      {canConfirmReturn && (
                        <td className="px-5 py-3.5 text-center">
                          {r.status === 'PENDING' ? (
                            <div className="flex items-center justify-center gap-1.5">
                              <button
                                onClick={() => handleConfirmReturn(r.id)}
                                disabled={actionInProgressId === r.id}
                                className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-md shadow-xs transition-colors disabled:opacity-50"
                              >
                                {actionInProgressId === r.id ? (
                                  <Loader2 size={12} className="animate-spin" />
                                ) : (
                                  <Check size={12} />
                                )}
                                Confirm
                              </button>
                              <button
                                onClick={() => handleRejectReturn(r.id)}
                                disabled={actionInProgressId === r.id}
                                className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 rounded-md transition-colors disabled:opacity-50"
                              >
                                Reject
                              </button>
                            </div>
                          ) : (
                            <span className="text-xs text-slate-400 font-mono">Completed</span>
                          )}
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* ------------------------------------------------------------------- */}
      {/* Tab 2: Damaged / Quarantine Stock */}
      {/* ------------------------------------------------------------------- */}
      {activeTab === 'DAMAGE' && (
        <div className="bg-white rounded-xl border border-slate-100 shadow-sm overflow-hidden">
          {loading ? (
            <div className="p-12 text-center text-slate-400">
              <Loader2 size={32} className="animate-spin mx-auto text-red-600 mb-2" />
              <p className="text-sm">Loading damage quarantine audit records…</p>
            </div>
          ) : damageRecords.length === 0 ? (
            <div className="p-12 text-center text-slate-400">
              <ShieldAlert size={40} className="mx-auto text-slate-300 mb-2" />
              <p className="text-sm font-medium text-slate-600">No damaged stock recorded.</p>
              <p className="text-xs text-slate-400 mt-1">
                Report transit breakage or spoilage to quarantine eggs from sellable stock.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-600">
                <thead className="bg-slate-50/75 text-xs uppercase font-semibold text-slate-500 border-b border-slate-100">
                  <tr>
                    <th className="px-5 py-3.5">Damage #</th>
                    <th className="px-4 py-3.5">Date / Time</th>
                    <th className="px-4 py-3.5">Product</th>
                    <th className="px-4 py-3.5">Location Found</th>
                    <th className="px-4 py-3.5 text-right">Quantity</th>
                    <th className="px-4 py-3.5 text-right">Quarantined Eggs</th>
                    <th className="px-4 py-3.5">Reason for Damage</th>
                    <th className="px-4 py-3.5">Reported By</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {damageRecords.map((d) => (
                    <tr key={d.id} className="hover:bg-slate-50/50">
                      <td className="px-5 py-3.5 font-mono text-xs font-semibold text-rose-700 whitespace-nowrap">
                        {d.damage_number || '—'}
                      </td>
                      <td className="px-4 py-3.5 font-mono text-slate-500 whitespace-nowrap">
                        {new Date(d.created_at).toLocaleString()}
                      </td>
                      <td className="px-4 py-3.5 font-medium text-slate-800">{d.product_name}</td>
                      <td className="px-4 py-3.5 text-slate-600">{d.location_name}</td>
                      <td className="px-4 py-3.5 text-right font-medium text-slate-700">
                        {d.quantity} {d.packaging_unit_name}
                      </td>
                      <td className="px-4 py-3.5 text-right font-bold text-red-700">
                        {d.base_quantity.toLocaleString()}
                      </td>
                      <td className="px-4 py-3.5 text-slate-700 font-medium">{d.reason}</td>
                      <td className="px-4 py-3.5 text-slate-500">{d.reported_by_name}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* ------------------------------------------------------------------- */}
      {/* Report Damage Modal */}
      {/* ------------------------------------------------------------------- */}
      {isDamageModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg overflow-hidden animate-in fade-in zoom-in-95 duration-150">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-800">Report Damaged Eggs</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Quarantined eggs are immediately removed from sellable inventory.
                </p>
              </div>
              <button
                onClick={() => setIsDamageModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg hover:bg-slate-100"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleDamageSubmit} className="p-5 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Product *</label>
                <select
                  value={damageForm.product_id}
                  onChange={(e) => setDamageForm({ ...damageForm, product_id: e.target.value })}
                  required
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-red-500"
                >
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>

              {!isSalesman && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Location of Damage *</label>
                  <select
                    value={damageForm.location_id}
                    onChange={(e) => setDamageForm({ ...damageForm, location_id: e.target.value })}
                    required
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-red-500"
                  >
                    <option value="">Select Location...</option>
                    <optgroup label="Warehouses">
                      {warehouses.map((wh) => (
                        <option key={wh.id} value={wh.id}>
                          Warehouse: {wh.name}
                        </option>
                      ))}
                    </optgroup>
                    <optgroup label="Salesman Vans">
                      {salesmen.map((s) => (
                        <option key={s.id} value={s.id}>
                          Van: {s.full_name}
                        </option>
                      ))}
                    </optgroup>
                  </select>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Packaging Unit *</label>
                  <select
                    value={damageForm.packaging_unit_id}
                    onChange={(e) => setDamageForm({ ...damageForm, packaging_unit_id: e.target.value })}
                    required
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-red-500"
                  >
                    {packagingUnits.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.name} ({u.eggs_per_unit} eggs)
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Quantity *</label>
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={damageForm.quantity}
                    onChange={(e) => setDamageForm({ ...damageForm, quantity: e.target.value })}
                    required
                    placeholder="e.g. 1"
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-red-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Reason for Damage *</label>
                <select
                  value={damageForm.reason}
                  onChange={(e) => setDamageForm({ ...damageForm, reason: e.target.value })}
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-red-500 mb-2"
                >
                  <option value="Cracked during road transit / handling">Cracked during road transit / handling</option>
                  <option value="Pallet drop / forklift impact">Pallet drop / forklift impact</option>
                  <option value="Collapsed carton / defective packaging">Collapsed carton / defective packaging</option>
                  <option value="Spoilage / temperature breach">Spoilage / temperature breach</option>
                  <option value="Other / Unspecified">Other / Unspecified</option>
                </select>
                <input
                  type="text"
                  value={damageForm.reason}
                  onChange={(e) => setDamageForm({ ...damageForm, reason: e.target.value })}
                  placeholder="Or enter custom reason..."
                  required
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-red-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Additional Notes</label>
                <textarea
                  rows="2"
                  value={damageForm.notes}
                  onChange={(e) => setDamageForm({ ...damageForm, notes: e.target.value })}
                  placeholder="Incident details, photos taken, van route..."
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-red-500"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsDamageModalOpen(false)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={damageSubmitting}
                  className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-red-600 hover:bg-red-700 rounded-lg transition-colors shadow-sm disabled:opacity-50"
                >
                  {damageSubmitting ? <Loader2 size={14} className="animate-spin" /> : <ShieldAlert size={14} />}
                  Quarantine Damaged Stock
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
