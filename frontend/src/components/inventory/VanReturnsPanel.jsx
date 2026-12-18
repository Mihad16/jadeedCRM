/**
 * Van GRV & Damaged Stock Return Panel.
 *
 * Supports:
 *  - Salesman submitting Good GRV & Damaged quantities for verification
 *  - Owner creating (and optionally directly approving) returns for any salesman van
 *  - Warehouse / Accountant physical verification with discrepancy detection & reason
 *  - Owner-only final approval, rejection, and audited reversal
 */
import { useState, useEffect, useCallback, useMemo } from 'react'
import { inventoryApi } from '../../api/inventory'
import { productApi } from '../../api/products'
import { authApi } from '../../api/auth'
import { useAuth } from '../../context/AuthContext'
import {
  RotateCcw,
  Plus,
  Trash2,
  Loader2,
  AlertCircle,
  CheckCircle2,
  ClipboardCheck,
  ShieldCheck,
  X,
  AlertTriangle,
  Truck,
} from 'lucide-react'

function generateKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `vret-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

const STATUS_META = {
  PENDING_VERIFICATION: {
    label: 'Waiting for Physical Verification',
    cls: 'bg-amber-50 text-amber-800 border-amber-200',
  },
  PENDING_APPROVAL: {
    label: 'Waiting for Owner Approval',
    cls: 'bg-blue-50 text-blue-800 border-blue-200',
  },
  APPROVED: {
    label: 'Approved',
    cls: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  },
  REJECTED: {
    label: 'Rejected',
    cls: 'bg-red-50 text-red-800 border-red-200',
  },
  REVERSED: {
    label: 'Reversed / Corrected',
    cls: 'bg-slate-100 text-slate-600 border-slate-300',
  },
}

export default function VanReturnsPanel({ onReturnChanged }) {
  const { user, isOwner, isSalesman, isWarehouse, isAccountant } = useAuth()
  const canCreate = isSalesman || isOwner
  const canVerify = isWarehouse || isAccountant || isOwner
  const canApprove = isOwner

  const [returnsList, setReturnsList] = useState([])
  const [warehouses, setWarehouses] = useState([])
  const [packagingUnits, setPackagingUnits] = useState([])
  const [salesmen, setSalesmen] = useState([])
  const [vanBalances, setVanBalances] = useState([])
  const [loading, setLoading] = useState(true)
  const [statusFilter, setStatusFilter] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Submit / Direct Create Form
  const [showCreateForm, setShowCreateForm] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [form, setForm] = useState({
    salesman_id: '',
    warehouse_id: '',
    notes: '',
    auto_approve: false,
    idempotency_key: generateKey(),
  })
  const [items, setItems] = useState([
    { product_id: '', batch_id: '', packaging_unit_id: '', reported_good_qty: '', reported_damaged_qty: '' },
  ])

  // Verification Modal State
  const [verifyingReturn, setVerifyingReturn] = useState(null)
  const [verifyItems, setVerifyItems] = useState([])
  const [verifyReason, setVerifyReason] = useState('')
  const [verifyNotes, setVerifyNotes] = useState('')
  const [verifySubmitting, setVerifySubmitting] = useState(false)
  const [verifyError, setVerifyError] = useState('')

  // Reject / Reverse Modal State
  const [actionModal, setActionModal] = useState(null) // { type: 'reject' | 'reverse', vr }
  const [actionReason, setActionReason] = useState('')
  const [actionSubmitting, setActionSubmitting] = useState(false)
  const [approvingId, setApprovingId] = useState(null)

  const loadData = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const [vrRes, whRes, unitRes] = await Promise.all([
        inventoryApi.getVanReturns(),
        inventoryApi.getWarehouses({ is_active: true }),
        productApi.getPackagingUnits(),
      ])
      setReturnsList(Array.isArray(vrRes) ? vrRes : vrRes.results || [])
      const whList = Array.isArray(whRes) ? whRes : whRes.results || []
      setWarehouses(whList)
      const unitList = Array.isArray(unitRes) ? unitRes : unitRes.results || []
      setPackagingUnits(unitList)

      if (isOwner) {
        const usersResp = await authApi.listUsers()
        const salesStaff = (usersResp.results || usersResp).filter(
          (u) => u.role === 'SALESMAN' && u.is_active
        )
        setSalesmen(salesStaff)
        setForm((prev) => ({
          ...prev,
          salesman_id: prev.salesman_id || (salesStaff[0]?.id ? String(salesStaff[0].id) : ''),
          warehouse_id: prev.warehouse_id || whList[0]?.id || '',
        }))
      } else {
        setForm((prev) => ({
          ...prev,
          salesman_id: user?.id ? String(user.id) : '',
          warehouse_id: prev.warehouse_id || whList[0]?.id || '',
        }))
      }
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load van returns.')
    } finally {
      setLoading(false)
    }
  }, [isOwner, user?.id])

  useEffect(() => {
    loadData()
  }, [loadData])

  // Load van stock for selected salesman whenever create form is open or salesman changes
  useEffect(() => {
    const targetSalesmanId = isSalesman ? user?.id : form.salesman_id
    if (!showCreateForm || !targetSalesmanId) return
    inventoryApi
      .getSalesmanBalances({ salesman_id: targetSalesmanId })
      .then((data) => setVanBalances(Array.isArray(data) ? data : []))
      .catch(() => setVanBalances([]))
  }, [showCreateForm, isSalesman, user?.id, form.salesman_id])

  const defaultUnitId = useMemo(
    () => packagingUnits.find((u) => u.name === 'TRAY')?.id || packagingUnits[0]?.id || '',
    [packagingUnits]
  )

  const handleAddLine = () => {
    setItems((prev) => [
      ...prev,
      {
        product_id: '',
        batch_id: '',
        packaging_unit_id: defaultUnitId,
        reported_good_qty: '',
        reported_damaged_qty: '',
      },
    ])
  }

  const handleRemoveLine = (idx) => {
    if (items.length <= 1) return
    setItems((prev) => prev.filter((_, i) => i !== idx))
  }

  const handleCreateSubmit = async (e) => {
    e.preventDefault()
    setErrorMessage('')
    setSuccessMessage('')

    const prepared = items
      .filter((it) => it.product_id && (Number(it.reported_good_qty) > 0 || Number(it.reported_damaged_qty) > 0))
      .map((it) => ({
        product_id: it.product_id,
        batch_id: it.batch_id || null,
        packaging_unit_id: it.packaging_unit_id || defaultUnitId || null,
        reported_good_qty: Number(it.reported_good_qty) || 0,
        reported_damaged_qty: Number(it.reported_damaged_qty) || 0,
      }))

    if (prepared.length === 0) {
      setErrorMessage('Select at least one product and enter Good GRV or Damaged quantity.')
      return
    }

    setSubmitting(true)
    try {
      const payload = {
        warehouse_id: form.warehouse_id,
        notes: form.notes,
        idempotency_key: form.idempotency_key,
        items: prepared,
      }
      if (isOwner) {
        payload.salesman_id = form.salesman_id
        payload.auto_approve = Boolean(form.auto_approve)
      }
      const created = await inventoryApi.createVanReturn(payload)
      setSuccessMessage(
        created.status === 'APPROVED'
          ? `Van Return ${created.return_number} created and approved directly. Stock balances updated.`
          : `Van Return ${created.return_number} submitted for physical verification.`
      )
      setShowCreateForm(false)
      setForm((prev) => ({
        ...prev,
        notes: '',
        auto_approve: false,
        idempotency_key: generateKey(),
      }))
      setItems([
        { product_id: '', batch_id: '', packaging_unit_id: defaultUnitId, reported_good_qty: '', reported_damaged_qty: '' },
      ])
      await loadData()
      onReturnChanged?.()
    } catch (err) {
      const data = err.response?.data
      const msg =
        data?.detail ||
        (Array.isArray(data?.items) ? data.items[0] : data?.items) ||
        data?.salesman_id ||
        'Failed to submit van return.'
      setErrorMessage(String(msg))
    } finally {
      setSubmitting(false)
    }
  }

  const openVerifyModal = (vr) => {
    setVerifyingReturn(vr)
    setVerifyItems(
      vr.items.map((it) => ({
        item_id: it.id,
        product_name: it.product_name,
        batch_number: it.batch_number,
        unit_name: it.packaging_unit_name || 'Units',
        reported_good_qty: it.reported_good_qty,
        reported_damaged_qty: it.reported_damaged_qty,
        verified_good_qty: String(it.reported_good_qty),
        verified_damaged_qty: String(it.reported_damaged_qty),
      }))
    )
    setVerifyReason('')
    setVerifyNotes('')
    setVerifyError('')
  }

  const verifyHasDiscrepancy = useMemo(
    () =>
      verifyItems.some(
        (it) =>
          Number(it.verified_good_qty) !== Number(it.reported_good_qty) ||
          Number(it.verified_damaged_qty) !== Number(it.reported_damaged_qty)
      ),
    [verifyItems]
  )

  const handleVerifySubmit = async (e) => {
    e.preventDefault()
    if (!verifyingReturn) return
    if (verifyHasDiscrepancy && !verifyReason.trim()) {
      setVerifyError('A discrepancy reason is required when physically received quantities differ from reported.')
      return
    }
    setVerifySubmitting(true)
    setVerifyError('')
    try {
      const updated = await inventoryApi.verifyVanReturn(verifyingReturn.id, {
        discrepancy_reason: verifyReason.trim(),
        notes: verifyNotes.trim(),
        items: verifyItems.map((it) => ({
          item_id: it.item_id,
          verified_good_qty: Number(it.verified_good_qty) || 0,
          verified_damaged_qty: Number(it.verified_damaged_qty) || 0,
        })),
      })
      setSuccessMessage(
        `Verification recorded for ${updated.return_number}. Waiting for Owner final approval.`
      )
      setVerifyingReturn(null)
      await loadData()
      onReturnChanged?.()
    } catch (err) {
      const data = err.response?.data
      setVerifyError(
        data?.discrepancy_reason ||
          data?.detail ||
          (Array.isArray(data?.items) ? data.items[0] : data?.items) ||
          'Failed to record physical verification.'
      )
    } finally {
      setVerifySubmitting(false)
    }
  }

  const handleApprove = async (vr) => {
    if (approvingId) return
    setApprovingId(vr.id)
    setErrorMessage('')
    setSuccessMessage('')
    try {
      const updated = await inventoryApi.approveVanReturn(vr.id, {})
      setSuccessMessage(
        `Van Return ${updated.return_number} approved by Owner. Good GRV returned to warehouse and damaged stock quarantined.`
      )
      await loadData()
      onReturnChanged?.()
    } catch (err) {
      const data = err.response?.data
      setErrorMessage(
        data?.detail ||
          (Array.isArray(data?.items) ? data.items[0] : data?.items) ||
          'Failed to approve van return.'
      )
    } finally {
      setApprovingId(null)
    }
  }

  const handleActionSubmit = async (e) => {
    e.preventDefault()
    if (!actionModal || !actionReason.trim()) return
    setActionSubmitting(true)
    setErrorMessage('')
    try {
      if (actionModal.type === 'reject') {
        await inventoryApi.rejectVanReturn(actionModal.vr.id, { rejection_reason: actionReason.trim() })
        setSuccessMessage(`Van Return ${actionModal.vr.return_number} rejected. No stock was moved.`)
      } else {
        await inventoryApi.reverseVanReturn(actionModal.vr.id, { reason: actionReason.trim() })
        setSuccessMessage(`Van Return ${actionModal.vr.return_number} reversed with compensating audit movements.`)
      }
      setActionModal(null)
      setActionReason('')
      await loadData()
      onReturnChanged?.()
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || err.response?.data?.reason || 'Action failed.')
    } finally {
      setActionSubmitting(false)
    }
  }

  const filteredReturns = useMemo(
    () => (statusFilter ? returnsList.filter((r) => r.status === statusFilter) : returnsList),
    [returnsList, statusFilter]
  )

  const counts = useMemo(
    () => ({
      all: returnsList.length,
      PENDING_VERIFICATION: returnsList.filter((r) => r.status === 'PENDING_VERIFICATION').length,
      PENDING_APPROVAL: returnsList.filter((r) => r.status === 'PENDING_APPROVAL').length,
      APPROVED: returnsList.filter((r) => r.status === 'APPROVED').length,
      REJECTED: returnsList.filter((r) => r.status === 'REJECTED').length,
    }),
    [returnsList]
  )

  return (
    <div className="space-y-5">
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

      {/* Top Action & Filter Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {[
            { id: '', label: `All (${counts.all})` },
            { id: 'PENDING_VERIFICATION', label: `Pending Verification (${counts.PENDING_VERIFICATION})` },
            { id: 'PENDING_APPROVAL', label: `Waiting Owner Approval (${counts.PENDING_APPROVAL})` },
            { id: 'APPROVED', label: `Approved (${counts.APPROVED})` },
            { id: 'REJECTED', label: `Rejected (${counts.REJECTED})` },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setStatusFilter(tab.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                statusFilter === tab.id
                  ? 'bg-green-600 text-white shadow-xs'
                  : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {canCreate && (
          <button
            type="button"
            onClick={() => setShowCreateForm((prev) => !prev)}
            className="inline-flex items-center justify-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg shadow-sm cursor-pointer shrink-0"
          >
            <Plus size={15} />
            {isOwner ? 'Record Van Return (Owner)' : 'Submit Van Return'}
          </button>
        )}
      </div>

      {/* Create Van Return Form (Salesman or Owner Direct) */}
      {showCreateForm && canCreate && (
        <form
          onSubmit={handleCreateSubmit}
          className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4"
        >
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Truck size={16} className="text-green-600" />
                {isOwner ? 'Direct Owner Van Return Entry' : 'Submit Van Good GRV & Damaged Return'}
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Enter Good GRV and Damaged quantities separately. Stock only moves after Owner approval.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setShowCreateForm(false)}
              className="text-slate-400 hover:text-slate-600 cursor-pointer"
            >
              <X size={18} />
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {isOwner && (
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Salesman / Van *</label>
                <select
                  required
                  value={form.salesman_id}
                  onChange={(e) => setForm({ ...form, salesman_id: e.target.value })}
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm"
                >
                  <option value="">Select Salesman...</option>
                  {salesmen.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.full_name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Return Warehouse *</label>
              <select
                required
                value={form.warehouse_id}
                onChange={(e) => setForm({ ...form, warehouse_id: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm"
              >
                {warehouses.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Product Lines */}
          <div className="space-y-3">
            {items.map((line, idx) => {
              const balObj = vanBalances.find((b) => b.product_id === line.product_id)
              const batches = (balObj?.batches || []).filter((bt) => bt.batch_id && bt.balance_eggs > 0)
              return (
                <div
                  key={idx}
                  className="p-3.5 rounded-xl border border-slate-200 bg-slate-50/50 grid grid-cols-1 md:grid-cols-12 gap-3 items-end"
                >
                  <div className="md:col-span-4">
                    <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                      Product on Van *
                    </label>
                    <select
                      required
                      value={line.product_id}
                      onChange={(e) => {
                        const next = [...items]
                        next[idx] = {
                          ...next[idx],
                          product_id: e.target.value,
                          batch_id: '',
                          packaging_unit_id: next[idx].packaging_unit_id || defaultUnitId,
                        }
                        setItems(next)
                      }}
                      className="w-full px-3 py-2 bg-white border border-slate-200 rounded-lg text-xs font-medium"
                    >
                      <option value="">Select Product...</option>
                      {vanBalances
                        .filter((b) => b.balance_eggs > 0)
                        .map((b) => (
                          <option key={b.product_id} value={b.product_id}>
                            {b.product_name} ({b.balance_eggs.toLocaleString()} eggs)
                          </option>
                        ))}
                    </select>
                  </div>

                  <div className="md:col-span-2">
                    <label className="block text-[11px] font-semibold text-slate-600 mb-1">Batch</label>
                    <select
                      value={line.batch_id}
                      onChange={(e) => {
                        const next = [...items]
                        next[idx] = { ...next[idx], batch_id: e.target.value }
                        setItems(next)
                      }}
                      className="w-full px-2.5 py-2 bg-white border border-slate-200 rounded-lg text-xs"
                    >
                      <option value="">Any / Auto</option>
                      {batches.map((bt) => (
                        <option key={bt.batch_id} value={bt.batch_id}>
                          {bt.batch_number} ({bt.balance_eggs} eggs)
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="md:col-span-2">
                    <label className="block text-[11px] font-semibold text-slate-600 mb-1">Unit *</label>
                    <select
                      value={line.packaging_unit_id || defaultUnitId}
                      onChange={(e) => {
                        const next = [...items]
                        next[idx] = { ...next[idx], packaging_unit_id: e.target.value }
                        setItems(next)
                      }}
                      className="w-full px-2.5 py-2 bg-white border border-slate-200 rounded-lg text-xs"
                    >
                      {packagingUnits.map((u) => (
                        <option key={u.id} value={u.id}>
                          {u.name} ({u.eggs_per_unit})
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="md:col-span-2">
                    <label className="block text-[11px] font-semibold text-emerald-700 mb-1">
                      Good GRV Qty
                    </label>
                    <input
                      type="number"
                      min="0"
                      step="1"
                      placeholder="0"
                      value={line.reported_good_qty}
                      onChange={(e) => {
                        const next = [...items]
                        next[idx] = { ...next[idx], reported_good_qty: e.target.value }
                        setItems(next)
                      }}
                      className="w-full px-3 py-2 bg-white border border-emerald-300 rounded-lg text-xs font-bold"
                    />
                  </div>

                  <div className="md:col-span-2 flex items-end gap-1.5">
                    <div className="flex-1">
                      <label className="block text-[11px] font-semibold text-red-700 mb-1">
                        Damaged Qty
                      </label>
                      <input
                        type="number"
                        min="0"
                        step="1"
                        placeholder="0"
                        value={line.reported_damaged_qty}
                        onChange={(e) => {
                          const next = [...items]
                          next[idx] = { ...next[idx], reported_damaged_qty: e.target.value }
                          setItems(next)
                        }}
                        className="w-full px-3 py-2 bg-white border border-red-300 rounded-lg text-xs font-bold"
                      />
                    </div>
                    {items.length > 1 && (
                      <button
                        type="button"
                        onClick={() => handleRemoveLine(idx)}
                        className="p-2 text-slate-400 hover:text-red-600 cursor-pointer"
                        title="Remove line"
                      >
                        <Trash2 size={15} />
                      </button>
                    )}
                  </div>
                </div>
              )
            })}

            <button
              type="button"
              onClick={handleAddLine}
              className="inline-flex items-center gap-1 text-xs font-semibold text-green-700 hover:underline cursor-pointer"
            >
              <Plus size={14} /> Add Another Product
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Notes (Optional)</label>
              <input
                type="text"
                placeholder="End-of-route return notes..."
                value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm"
              />
            </div>

            {isOwner && (
              <label className="flex items-center gap-2 text-xs font-semibold text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-lg p-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.auto_approve}
                  onChange={(e) => setForm({ ...form, auto_approve: e.target.checked })}
                  className="rounded text-green-600"
                />
                <span>Verify &amp; Approve Immediately (Post stock movements now)</span>
              </label>
            )}
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setShowCreateForm(false)}
              className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 px-5 py-2 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg shadow-sm disabled:opacity-50 cursor-pointer"
            >
              {submitting ? <Loader2 size={14} className="animate-spin" /> : <RotateCcw size={14} />}
              {form.auto_approve ? 'Confirm & Approve Return' : 'Submit for Verification'}
            </button>
          </div>
        </form>
      )}

      {/* Van Returns List */}
      <div className="space-y-3">
        {loading ? (
          <div className="bg-white rounded-xl border border-slate-200 p-10 text-center text-slate-400">
            <Loader2 size={28} className="animate-spin mx-auto text-green-600 mb-2" />
            <p className="text-xs">Loading van returns...</p>
          </div>
        ) : filteredReturns.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 p-10 text-center text-slate-400 text-xs">
            No van returns found for this filter.
          </div>
        ) : (
          filteredReturns.map((vr) => {
            const meta = STATUS_META[vr.status] || { label: vr.status_display, cls: 'bg-slate-100 text-slate-700' }
            return (
              <div key={vr.id} className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
                {/* Header */}
                <div className="px-4 py-3 bg-slate-50/80 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono font-bold text-sm text-slate-900">{vr.return_number}</span>
                    <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold border ${meta.cls}`}>
                      {meta.label}
                    </span>
                    {vr.is_direct_owner_entry && (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-purple-50 text-purple-700 border border-purple-200">
                        Owner Direct
                      </span>
                    )}
                    {vr.has_discrepancy && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-amber-100 text-amber-800">
                        <AlertTriangle size={11} /> Discrepancy
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-slate-500">
                    Van: <strong className="text-slate-800">{vr.salesman_name}</strong> &rarr;{' '}
                    <strong className="text-slate-800">{vr.warehouse_name}</strong> &middot;{' '}
                    {new Date(vr.created_at).toLocaleString()}
                  </div>
                </div>

                {/* Items Comparison Table */}
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 text-[11px] font-semibold text-slate-500 uppercase border-b border-slate-100">
                      <tr>
                        <th className="px-4 py-2">Product &amp; Batch</th>
                        <th className="px-4 py-2 text-right">Reported Good GRV</th>
                        <th className="px-4 py-2 text-right">Verified Good GRV</th>
                        <th className="px-4 py-2 text-right">Reported Damaged</th>
                        <th className="px-4 py-2 text-right">Verified Damaged</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {vr.items.map((it) => (
                        <tr key={it.id}>
                          <td className="px-4 py-2.5">
                            <div className="font-semibold text-slate-900">{it.product_name}</div>
                            <div className="text-[11px] text-slate-500">
                              {it.packaging_unit_name || 'Units'} ({it.eggs_per_unit} eggs)
                              {it.batch_number ? ` · Batch: ${it.batch_number}` : ''}
                              {it.origin_country_name ? ` · ${it.origin_country_name}` : ''}
                            </div>
                          </td>
                          <td className="px-4 py-2.5 text-right font-semibold text-emerald-700">
                            {it.reported_good_qty}
                          </td>
                          <td className="px-4 py-2.5 text-right font-bold">
                            {it.verified_good_qty !== null ? (
                              <span className={it.good_diff_qty !== 0 ? 'text-amber-700' : 'text-emerald-700'}>
                                {it.verified_good_qty}
                                {it.good_diff_qty !== 0 && ` (${it.good_diff_qty > 0 ? '+' : ''}${it.good_diff_qty})`}
                              </span>
                            ) : (
                              <span className="text-slate-400">—</span>
                            )}
                          </td>
                          <td className="px-4 py-2.5 text-right font-semibold text-red-700">
                            {it.reported_damaged_qty}
                          </td>
                          <td className="px-4 py-2.5 text-right font-bold">
                            {it.verified_damaged_qty !== null ? (
                              <span className={it.damaged_diff_qty !== 0 ? 'text-amber-700' : 'text-red-700'}>
                                {it.verified_damaged_qty}
                                {it.damaged_diff_qty !== 0 && ` (${it.damaged_diff_qty > 0 ? '+' : ''}${it.damaged_diff_qty})`}
                              </span>
                            ) : (
                              <span className="text-slate-400">—</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {/* Audit Metadata & Actions */}
                <div className="px-4 py-3 bg-slate-50/40 border-t border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
                  <div className="space-y-0.5 text-slate-500">
                    {vr.verified_by_name && (
                      <div>
                        Verified by <strong className="text-slate-700">{vr.verified_by_name}</strong>{' '}
                        {vr.verified_at ? `on ${new Date(vr.verified_at).toLocaleString()}` : ''}
                      </div>
                    )}
                    {vr.discrepancy_reason && (
                      <div className="text-amber-800 font-medium">
                        Discrepancy Reason: {vr.discrepancy_reason}
                      </div>
                    )}
                    {vr.approved_by_name && (
                      <div className="text-emerald-700">
                        Approved by <strong>{vr.approved_by_name}</strong>{' '}
                        {vr.approved_at ? `on ${new Date(vr.approved_at).toLocaleString()}` : ''}
                      </div>
                    )}
                    {vr.rejection_reason && (
                      <div className="text-red-700">Rejected: {vr.rejection_reason}</div>
                    )}
                    {vr.reversal_reason && (
                      <div className="text-slate-700">Reversed: {vr.reversal_reason}</div>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    {canVerify && vr.status === 'PENDING_VERIFICATION' && (
                      <button
                        type="button"
                        onClick={() => openVerifyModal(vr)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-blue-700 bg-blue-50 hover:bg-blue-100 border border-blue-200 rounded-lg cursor-pointer"
                      >
                        <ClipboardCheck size={14} />
                        Verify Physical Count
                      </button>
                    )}

                    {canApprove && ['PENDING_VERIFICATION', 'PENDING_APPROVAL'].includes(vr.status) && (
                      <>
                        <button
                          type="button"
                          disabled={approvingId === vr.id}
                          onClick={() => handleApprove(vr)}
                          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg shadow-xs disabled:opacity-50 cursor-pointer"
                        >
                          {approvingId === vr.id ? (
                            <Loader2 size={14} className="animate-spin" />
                          ) : (
                            <ShieldCheck size={14} />
                          )}
                          Approve Return
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setActionModal({ type: 'reject', vr })
                            setActionReason('')
                          }}
                          className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold text-red-700 bg-red-50 hover:bg-red-100 border border-red-200 rounded-lg cursor-pointer"
                        >
                          <X size={14} />
                          Reject
                        </button>
                      </>
                    )}

                    {canApprove && vr.status === 'APPROVED' && (
                      <button
                        type="button"
                        onClick={() => {
                          setActionModal({ type: 'reverse', vr })
                          setActionReason('')
                        }}
                        className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg cursor-pointer"
                      >
                        <RotateCcw size={13} />
                        Reverse / Correct
                      </button>
                    )}
                  </div>
                </div>
              </div>
            )
          })
        )}
      </div>

      {/* Physical Verification Modal */}
      {verifyingReturn && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-2xl overflow-hidden max-h-[90vh] flex flex-col">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  Verify Physical Return — {verifyingReturn.return_number}
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Compare salesman reported quantities against physically received Good GRV &amp; Damaged stock.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setVerifyingReturn(null)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleVerifySubmit} className="p-5 space-y-4 overflow-y-auto">
              {verifyError && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                  {verifyError}
                </div>
              )}

              <div className="overflow-x-auto border border-slate-200 rounded-xl">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-[11px] font-semibold text-slate-500 uppercase">
                    <tr>
                      <th className="px-3 py-2">Product</th>
                      <th className="px-3 py-2 text-right">Reported Good</th>
                      <th className="px-3 py-2 text-right">Received Good</th>
                      <th className="px-3 py-2 text-right">Reported Damaged</th>
                      <th className="px-3 py-2 text-right">Received Damaged</th>
                      <th className="px-3 py-2 text-right">Diff</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {verifyItems.map((it, idx) => {
                      const gDiff = Number(it.verified_good_qty || 0) - Number(it.reported_good_qty)
                      const dDiff = Number(it.verified_damaged_qty || 0) - Number(it.reported_damaged_qty)
                      return (
                        <tr key={it.item_id}>
                          <td className="px-3 py-2.5 font-semibold text-slate-900">
                            {it.product_name}
                            <div className="text-[10px] text-slate-400">{it.unit_name}</div>
                          </td>
                          <td className="px-3 py-2.5 text-right font-medium text-slate-600">
                            {it.reported_good_qty}
                          </td>
                          <td className="px-3 py-2.5 text-right">
                            <input
                              type="number"
                              min="0"
                              required
                              value={it.verified_good_qty}
                              onChange={(e) => {
                                const next = [...verifyItems]
                                next[idx] = { ...next[idx], verified_good_qty: e.target.value }
                                setVerifyItems(next)
                              }}
                              className="w-20 px-2 py-1 border border-slate-300 rounded text-right font-bold"
                            />
                          </td>
                          <td className="px-3 py-2.5 text-right font-medium text-slate-600">
                            {it.reported_damaged_qty}
                          </td>
                          <td className="px-3 py-2.5 text-right">
                            <input
                              type="number"
                              min="0"
                              required
                              value={it.verified_damaged_qty}
                              onChange={(e) => {
                                const next = [...verifyItems]
                                next[idx] = { ...next[idx], verified_damaged_qty: e.target.value }
                                setVerifyItems(next)
                              }}
                              className="w-20 px-2 py-1 border border-slate-300 rounded text-right font-bold"
                            />
                          </td>
                          <td className="px-3 py-2.5 text-right font-bold">
                            {gDiff !== 0 || dDiff !== 0 ? (
                              <span className="text-amber-700">
                                G:{gDiff >= 0 ? `+${gDiff}` : gDiff} / D:{dDiff >= 0 ? `+${dDiff}` : dDiff}
                              </span>
                            ) : (
                              <span className="text-emerald-600">Match</span>
                            )}
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>

              {verifyHasDiscrepancy && (
                <div>
                  <label className="block text-xs font-semibold text-amber-800 mb-1">
                    Discrepancy Reason (Required) *
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="Explain why physically received quantities differ from reported..."
                    value={verifyReason}
                    onChange={(e) => setVerifyReason(e.target.value)}
                    className="w-full px-3 py-2 border border-amber-300 bg-amber-50/40 rounded-lg text-sm"
                  />
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Verification Notes (Optional)
                </label>
                <input
                  type="text"
                  placeholder="Count notes..."
                  value={verifyNotes}
                  onChange={(e) => setVerifyNotes(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm"
                />
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setVerifyingReturn(null)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={verifySubmitting}
                  className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-lg cursor-pointer disabled:opacity-50"
                >
                  {verifySubmitting ? <Loader2 size={14} className="animate-spin" /> : <ClipboardCheck size={14} />}
                  Save Verification (Send to Owner)
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Reject / Reverse Reason Modal */}
      {actionModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">
                {actionModal.type === 'reject'
                  ? `Reject ${actionModal.vr.return_number}`
                  : `Reverse ${actionModal.vr.return_number}`}
              </h3>
              <button
                type="button"
                onClick={() => setActionModal(null)}
                className="text-slate-400 hover:text-slate-600 cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleActionSubmit} className="p-5 space-y-4">
              <p className="text-xs text-slate-600">
                {actionModal.type === 'reject'
                  ? 'Rejecting will close this return without moving any stock.'
                  : 'Reversing creates compensating reversal movements and preserves the original audit record.'}
              </p>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Reason *</label>
                <input
                  type="text"
                  required
                  value={actionReason}
                  onChange={(e) => setActionReason(e.target.value)}
                  placeholder="Enter reason..."
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setActionModal(null)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={actionSubmitting}
                  className="px-4 py-2 text-xs font-semibold text-white bg-red-600 hover:bg-red-700 rounded-lg cursor-pointer disabled:opacity-50"
                >
                  {actionSubmitting ? 'Processing...' : 'Confirm'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
