/**
 * Production Panel: Convert Raw Supplier Eggs -> Finished Catalogue Products.
 * Preserves supplier, country of origin, and batch traceability across single or multi-batch runs.
 */
import { useState, useEffect, useCallback, useMemo } from 'react'
import { inventoryApi } from '../../api/inventory'
import { originStockApi } from '../../api/originStock'
import { productApi } from '../../api/products'
import { authApi } from '../../api/auth'
import { useAuth } from '../../context/AuthContext'
import { SearchableSelect } from '../common/SearchableSelect'
import {
  Factory,
  Plus,
  Trash2,
  Loader2,
  AlertCircle,
  CheckCircle,
  RotateCcw,
  X,
  Layers,
  Truck,
} from 'lucide-react'

function generateIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `prod-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

function extractError(err, fallback) {
  const data = err?.response?.data
  if (!data) return fallback
  if (typeof data === 'string') return data
  if (data.detail) return data.detail
  if (data.allocations) {
    return Array.isArray(data.allocations) ? data.allocations[0] : String(data.allocations)
  }
  const firstKey = Object.keys(data)[0]
  if (!firstKey) return fallback
  const val = data[firstKey]
  if (Array.isArray(val)) return `${firstKey}: ${val[0]}`
  return String(val)
}

export default function ProductionPanel({
  warehouses = [],
  selectedWarehouseId = '',
  preselectedReceiptId = '',
  onProductionComplete,
}) {
  const { isOwner, isManager, isWarehouse } = useAuth()
  const canProduce = isOwner || isManager || isWarehouse
  const canReverse = isOwner || isManager

  const [loading, setLoading] = useState(true)
  const [products, setProducts] = useState([])
  const [packagingUnits, setPackagingUnits] = useState([])
  const [salesmen, setSalesmen] = useState([])
  const [selectedVanCurrentEggs, setSelectedVanCurrentEggs] = useState(null)
  const [rawBatches, setRawBatches] = useState([])
  const [productions, setProductions] = useState([])

  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const [form, setForm] = useState({
    warehouse_id: selectedWarehouseId || '',
    product_id: '',
    quantity_produced: '',
    packaging_unit_id: '',
    eggs_per_pack: '',
    production_date: new Date().toISOString().split('T')[0],
    expiry_date: '',
    destination_type: 'SALESMAN',
    destination_salesman_id: '',
    notes: '',
    idempotency_key: generateIdempotencyKey(),
  })

  // Array of { source_receipt_id, eggs_consumed }
  const [allocations, setAllocations] = useState([{ source_receipt_id: '', eggs_consumed: '' }])

  // Reverse modal state
  const [reversingProd, setReversingProd] = useState(null)
  const [reverseReason, setReverseReason] = useState('')
  const [reverseError, setReverseError] = useState('')
  const [reverseSubmitting, setReverseSubmitting] = useState(false)

  const loadData = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const [prodList, unitList, originBal, prodRunList, salesmanList] = await Promise.all([
        productApi.getProducts({ is_active: true }),
        productApi.getPackagingUnits(),
        originStockApi.getBalances(form.warehouse_id ? { warehouse_id: form.warehouse_id } : {}),
        inventoryApi.getProductions(form.warehouse_id ? { warehouse_id: form.warehouse_id } : {}),
        authApi.listUsers({ role: 'SALESMAN', is_active: true }).catch(() => []),
      ])
      setProducts(prodList || [])
      setPackagingUnits(unitList || [])
      const rawSalesmen = Array.isArray(salesmanList) ? salesmanList : salesmanList?.results || []
      setSalesmen(rawSalesmen.filter((s) => s.role === 'SALESMAN' && s.is_active !== false))
      const availableRaw = (originBal?.raw_batches || []).filter(
        (r) => !r.is_reversed && Number(r.remaining_eggs) > 0
      )
      setRawBatches(availableRaw)
      setProductions(prodRunList || [])

      setForm((prev) => {
        const next = { ...prev }
        if (!next.warehouse_id) {
          next.warehouse_id = selectedWarehouseId || warehouses.find((w) => w.is_active)?.id || ''
        }
        if (!next.product_id && prodList?.length > 0) {
          next.product_id = prodList[0].id
        }
        return next
      })
    } catch (err) {
      setErrorMessage(extractError(err, 'Failed to load production & raw batch data.'))
    } finally {
      setLoading(false)
    }
  }, [form.warehouse_id, selectedWarehouseId, warehouses])

  useEffect(() => {
    loadData()
  }, [loadData])

  useEffect(() => {
    if (selectedWarehouseId && !form.warehouse_id) {
      setForm((prev) => ({ ...prev, warehouse_id: selectedWarehouseId }))
    }
  }, [selectedWarehouseId, form.warehouse_id])

  useEffect(() => {
    if (preselectedReceiptId) {
      setAllocations((prev) => {
        if (prev.length === 1 && !prev[0].source_receipt_id) {
          return [{ source_receipt_id: preselectedReceiptId, eggs_consumed: '' }]
        }
        return prev
      })
    }
  }, [preselectedReceiptId])

  useEffect(() => {
    if (!form.destination_salesman_id || !form.product_id) {
      setSelectedVanCurrentEggs(null)
      return
    }
    let cancelled = false
    inventoryApi
      .getSalesmanBalances({
        salesman_id: form.destination_salesman_id,
        product_id: form.product_id,
      })
      .then((rows) => {
        if (cancelled) return
        const row = Array.isArray(rows) ? rows[0] : null
        setSelectedVanCurrentEggs(row ? Number(row.balance_eggs || 0) : 0)
      })
      .catch(() => {
        if (!cancelled) setSelectedVanCurrentEggs(null)
      })
    return () => {
      cancelled = true
    }
  }, [form.destination_salesman_id, form.product_id])

  const selectedProduct = useMemo(
    () => products.find((p) => p.id === form.product_id) || null,
    [products, form.product_id]
  )

  const resolvedEggsPerPack = useMemo(() => {
    if (form.eggs_per_pack && Number(form.eggs_per_pack) > 0) {
      return Number(form.eggs_per_pack)
    }
    if (form.packaging_unit_id) {
      const u = packagingUnits.find((pu) => pu.id === form.packaging_unit_id)
      if (u?.eggs_per_unit) return Number(u.eggs_per_unit)
    }
    if (selectedProduct?.resolved_eggs_per_pack) {
      return Number(selectedProduct.resolved_eggs_per_pack)
    }
    if (selectedProduct?.eggs_per_pack) {
      return Number(selectedProduct.eggs_per_pack)
    }
    return 1
  }, [form.eggs_per_pack, form.packaging_unit_id, packagingUnits, selectedProduct])

  const totalEggsRequired = useMemo(() => {
    const qty = Number(form.quantity_produced)
    if (!qty || qty <= 0) return 0
    return qty * resolvedEggsPerPack
  }, [form.quantity_produced, resolvedEggsPerPack])

  const totalEggsAllocated = useMemo(
    () => allocations.reduce((sum, a) => sum + (Number(a.eggs_consumed) || 0), 0),
    [allocations]
  )

  const handleAddAllocation = () => {
    setAllocations((prev) => [...prev, { source_receipt_id: '', eggs_consumed: '' }])
  }

  const handleRemoveAllocation = (index) => {
    if (allocations.length <= 1) return
    setAllocations((prev) => prev.filter((_, idx) => idx !== index))
  }

  const handleAutoFillSingle = () => {
    if (totalEggsRequired <= 0 || allocations.length === 0) return
    if (allocations.length === 1) {
      const receiptId =
        allocations[0].source_receipt_id ||
        rawBatches[0]?.receipt_id ||
        rawBatches[0]?.id ||
        ''
      setAllocations([{ source_receipt_id: receiptId, eggs_consumed: String(totalEggsRequired) }])
      return
    }
    // Sequential fill across selected rows up to each batch remaining_eggs
    let remainingNeeded = totalEggsRequired
    const next = allocations.map((row) => {
      const batch = rawBatches.find((r) => (r.receipt_id || r.id) === row.source_receipt_id)
      const cap = batch ? Number(batch.remaining_eggs) : 0
      const take = Math.min(remainingNeeded, cap)
      remainingNeeded -= take
      return { ...row, eggs_consumed: take > 0 ? String(take) : '' }
    })
    setAllocations(next)
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setErrorMessage('')
    setSuccessMessage('')

    if (!form.warehouse_id) {
      setErrorMessage('Please select a warehouse.')
      return
    }
    if (!form.product_id) {
      setErrorMessage('Please select a finished product.')
      return
    }

    const validAllocations = allocations
      .filter((a) => a.source_receipt_id && Number(a.eggs_consumed) > 0)
      .map((a) => ({
        source_receipt_id: a.source_receipt_id,
        eggs_consumed: Number(a.eggs_consumed),
      }))

    if (validAllocations.length === 0) {
      setErrorMessage('Select at least one raw egg batch and enter eggs to consume.')
      return
    }
    if (totalEggsRequired <= 0 || totalEggsAllocated !== totalEggsRequired) {
      setErrorMessage(
        `Allocated raw eggs (${totalEggsAllocated.toLocaleString()}) must exactly equal total eggs required (${totalEggsRequired.toLocaleString()}).`
      )
      return
    }

    // Validate duplicate source rows cleanly
    const receiptIds = validAllocations.map((a) => a.source_receipt_id)
    if (new Set(receiptIds).size !== receiptIds.length) {
      setErrorMessage('Combine duplicate rows for the same raw source batch into a single line.')
      return
    }

    if (!form.destination_salesman_id) {
      setErrorMessage('Select the destination salesman / van to receive the finished stock.')
      return
    }

    setSubmitting(true)
    try {
      const payload = {
        warehouse_id: form.warehouse_id,
        product_id: form.product_id,
        quantity_produced: Number(form.quantity_produced),
        packaging_unit_id: form.packaging_unit_id || selectedProduct?.default_packaging_unit || null,
        eggs_per_pack: resolvedEggsPerPack,
        destination_type: 'SALESMAN',
        destination_salesman_id: Number(form.destination_salesman_id),
        production_date: form.production_date,
        expiry_date: form.expiry_date || null,
        notes: form.notes,
        idempotency_key: form.idempotency_key,
        allocations: validAllocations,
      }
      const created = await inventoryApi.createProduction(payload)
      setSuccessMessage(
        `Production ${created.production_number} completed: ${created.quantity_produced} x ${created.product_name} (${created.total_eggs_required.toLocaleString()} eggs) allocated directly to ${created.destination_salesman_name || 'selected van'} across ${created.finished_batches?.length || validAllocations.length} traceable batch(es).`
      )
      setForm((prev) => ({
        ...prev,
        quantity_produced: '',
        eggs_per_pack: '',
        expiry_date: '',
        destination_type: 'SALESMAN',
        destination_salesman_id: '',
        notes: '',
        idempotency_key: generateIdempotencyKey(),
      }))
      setAllocations([{ source_receipt_id: '', eggs_consumed: '' }])
      await loadData()
      onProductionComplete?.()
    } catch (err) {
      setErrorMessage(extractError(err, 'Failed to record production run.'))
    } finally {
      setSubmitting(false)
    }
  }

  const handleReverseSubmit = async (e) => {
    e.preventDefault()
    if (!reversingProd) return
    setReverseSubmitting(true)
    setReverseError('')
    try {
      await inventoryApi.reverseProduction(reversingProd.id, { reason: reverseReason })
      setSuccessMessage(`Production ${reversingProd.production_number} reversed and raw eggs restored.`)
      setReversingProd(null)
      setReverseReason('')
      await loadData()
      onProductionComplete?.()
    } catch (err) {
      setReverseError(extractError(err, 'Cannot reverse production batch.'))
    } finally {
      setReverseSubmitting(false)
    }
  }

  return (
    <div className="space-y-5">
      {errorMessage && (
        <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm flex items-center gap-2">
          <AlertCircle size={18} className="shrink-0" />
          <span className="flex-1">{errorMessage}</span>
          <button type="button" onClick={() => setErrorMessage('')} className="cursor-pointer">
            <X size={16} />
          </button>
        </div>
      )}
      {successMessage && (
        <div className="p-3.5 rounded-xl bg-green-50 border border-green-200 text-green-700 text-sm flex items-center gap-2">
          <CheckCircle size={18} className="shrink-0" />
          <span className="flex-1">{successMessage}</span>
          <button type="button" onClick={() => setSuccessMessage('')} className="cursor-pointer">
            <X size={16} />
          </button>
        </div>
      )}

      {/* Production Form */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 bg-slate-50/70 flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Factory size={18} className="text-green-600" />
              Create Finished Product (Production)
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Deduct exact raw supplier batch(es) and add traceable finished products to warehouse inventory. Multi-batch sources stay separated by supplier and origin.
            </p>
          </div>
        </div>

        {!canProduce ? (
          <div className="p-8 text-center text-slate-600 text-sm">
            Production entry is restricted to OWNER, MANAGER, and WAREHOUSE roles.
          </div>
        ) : loading ? (
          <div className="p-10 text-center text-slate-500">
            <Loader2 size={24} className="animate-spin mx-auto mb-2 text-green-600" />
            <p className="text-sm">Loading raw batches and catalogue products...</p>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="p-6 space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Warehouse *</label>
                <select
                  required
                  value={form.warehouse_id}
                  onChange={(e) => setForm({ ...form, warehouse_id: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                >
                  <option value="">Select Warehouse...</option>
                  {warehouses
                    .filter((w) => w.is_active)
                    .map((w) => (
                      <option key={w.id} value={w.id}>
                        {w.name}
                      </option>
                    ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Finished Product *</label>
                <SearchableSelect
                  value={form.product_id}
                  onChange={(val) =>
                    setForm({ ...form, product_id: val, eggs_per_pack: '', packaging_unit_id: '' })
                  }
                  options={products}
                  getOptionValue={(p) => p.id}
                  getOptionLabel={(p) => p.name}
                  getOptionSubtext={(p) =>
                    `${p.product_code || ''} · ${p.resolved_eggs_per_pack || p.eggs_per_pack || 1} eggs/pack`
                  }
                  getSearchText={(p) => `${p.name || ''} ${p.product_code || ''}`}
                  placeholder="Search & select finished product..."
                  searchPlaceholder="Search product name or code..."
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Production Quantity (Packs) *</label>
                <input
                  type="number"
                  required
                  min="1"
                  step="1"
                  placeholder="e.g. 20"
                  value={form.quantity_produced}
                  onChange={(e) => setForm({ ...form, quantity_produced: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm font-semibold"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Eggs Per Pack (Configured: {selectedProduct?.resolved_eggs_per_pack || 1})</label>
                <input
                  type="number"
                  min="1"
                  step="1"
                  placeholder={String(resolvedEggsPerPack)}
                  value={form.eggs_per_pack}
                  onChange={(e) => setForm({ ...form, eggs_per_pack: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-slate-50"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Production Date *</label>
                <input
                  type="date"
                  required
                  value={form.production_date}
                  onChange={(e) => setForm({ ...form, production_date: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Finished Expiry Date (Optional)</label>
                <input
                  type="date"
                  value={form.expiry_date}
                  onChange={(e) => setForm({ ...form, expiry_date: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Notes (Optional)</label>
                <input
                  type="text"
                  placeholder="Shift, packer, grading notes..."
                  value={form.notes}
                  onChange={(e) => setForm({ ...form, notes: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
            </div>

            {/* Required vs Allocated Banner */}
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="text-xs space-y-1">
                <div className="font-semibold text-slate-700">
                  Raw Eggs Required:{' '}
                  <span className="text-base font-black text-slate-900">
                    {totalEggsRequired.toLocaleString()} eggs
                  </span>{' '}
                  <span className="text-slate-500">
                    ({form.quantity_produced || 0} cartons &times; {resolvedEggsPerPack} eggs/carton ={' '}
                    {selectedProduct?.resolved_eggs_per_piece
                      ? `${Math.floor(totalEggsRequired / selectedProduct.resolved_eggs_per_piece).toLocaleString()} pieces`
                      : `${Math.floor(totalEggsRequired / 30).toLocaleString()} trays`}{' '}
                    /{' '}
                    {(totalEggsRequired / (resolvedEggsPerPack || 360)).toFixed(2).replace(/\.00$/, '')} cartons)
                  </span>
                </div>
                <div className="text-slate-600">
                  Allocated from Selected Supplier Batches:{' '}
                  <span
                    className={`font-bold ${
                      totalEggsRequired > 0 && totalEggsAllocated === totalEggsRequired
                        ? 'text-emerald-700'
                        : 'text-amber-700'
                    }`}
                  >
                    {totalEggsAllocated.toLocaleString()} / {totalEggsRequired.toLocaleString()} eggs
                  </span>
                  {totalEggsRequired > 0 && totalEggsAllocated !== totalEggsRequired && (
                    <span className="ml-2 text-amber-700 font-medium">
                      ({totalEggsAllocated < totalEggsRequired
                        ? `${(totalEggsRequired - totalEggsAllocated).toLocaleString()} more needed`
                        : `${(totalEggsAllocated - totalEggsRequired).toLocaleString()} over-allocated`})
                    </span>
                  )}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleAutoFillSingle}
                  disabled={totalEggsRequired <= 0 || rawBatches.length === 0}
                  className="px-3 py-1.5 text-xs font-semibold bg-white border border-slate-300 rounded-lg hover:bg-slate-100 disabled:opacity-50 cursor-pointer"
                >
                  Auto-Fill Required Eggs
                </button>
                <button
                  type="button"
                  onClick={handleAddAllocation}
                  className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200 rounded-lg hover:bg-blue-100 cursor-pointer"
                >
                  <Plus size={13} />
                  Add Source Batch
                </button>
              </div>
            </div>

            {/* Source Batch Allocations */}
            {rawBatches.length === 0 ? (
              <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs">
                No remaining raw egg stock batches in this warehouse. Receive raw eggs first before running production.
              </div>
            ) : (
              <div className="space-y-2.5">
                {allocations.map((alloc, idx) => {
                  const selectedBatch = rawBatches.find((r) => (r.receipt_id || r.id) === alloc.source_receipt_id)
                  const exceeds = selectedBatch && Number(alloc.eggs_consumed) > Number(selectedBatch.remaining_eggs)
                  return (
                    <div
                      key={idx}
                      className="grid grid-cols-1 md:grid-cols-12 gap-3 items-center p-3 rounded-xl border border-slate-200 bg-white"
                    >
                      <div className="md:col-span-7">
                        <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                          Source Supplier Batch #{idx + 1} *
                        </label>
                        <SearchableSelect
                          value={alloc.source_receipt_id}
                          onChange={(val) => {
                            const next = [...allocations]
                            next[idx] = { ...next[idx], source_receipt_id: val }
                            setAllocations(next)
                          }}
                          options={rawBatches}
                          getOptionValue={(rb) => rb.receipt_id || rb.id}
                          getOptionLabel={(rb) =>
                            `[${rb.batch_reference}] ${rb.supplier_name} (${rb.country_name})`
                          }
                          getOptionSubtext={(rb) =>
                            `Available: ${Number(rb.remaining_eggs).toLocaleString()} eggs (${Math.floor(
                              Number(rb.remaining_eggs) / 30
                            ).toLocaleString()} trays) · Received ${rb.receipt_date}`
                          }
                          getSearchText={(rb) =>
                            `${rb.batch_reference || ''} ${rb.supplier_name || ''} ${rb.country_name || ''} ${rb.receipt_number || ''}`
                          }
                          placeholder="Search & select supplier raw batch..."
                          searchPlaceholder="Search batch, supplier, or country..."
                          triggerClassName="py-2 text-xs"
                        />
                        {selectedBatch && (
                          <p className="mt-1 text-[11px] text-slate-500">
                            Available in batch:{' '}
                            <span className="font-bold text-emerald-700">
                              {Number(selectedBatch.remaining_eggs).toLocaleString()} eggs
                            </span>{' '}
                            ({Math.floor(Number(selectedBatch.remaining_eggs) / 30).toLocaleString()} trays)
                          </p>
                        )}
                      </div>

                      <div className="md:col-span-4">
                        <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                          Eggs to Deduct {selectedBatch ? `(Max ${Number(selectedBatch.remaining_eggs).toLocaleString()})` : ''} *
                        </label>
                        <input
                          type="number"
                          required
                          min="1"
                          max={selectedBatch ? selectedBatch.remaining_eggs : undefined}
                          value={alloc.eggs_consumed}
                          onChange={(e) => {
                            const next = [...allocations]
                            next[idx] = { ...next[idx], eggs_consumed: e.target.value }
                            setAllocations(next)
                          }}
                          placeholder="Eggs from this batch"
                          className={`w-full px-3 py-2 border rounded-lg text-xs font-semibold ${
                            exceeds ? 'border-red-400 bg-red-50 text-red-700' : 'border-slate-300'
                          }`}
                        />
                      </div>

                      <div className="md:col-span-1 flex justify-end pt-4 md:pt-0">
                        {allocations.length > 1 && (
                          <button
                            type="button"
                            onClick={() => handleRemoveAllocation(idx)}
                            className="p-2 text-slate-400 hover:text-red-600 rounded-lg hover:bg-red-50 cursor-pointer"
                            title="Remove batch line"
                          >
                            <Trash2 size={15} />
                          </button>
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>
            )}

            {/* Direct Destination Van Selector & Conversion Preview */}
            <div className="p-4 rounded-xl bg-amber-50/70 border border-amber-200 space-y-3">
              <div className="flex items-center gap-2 text-xs font-bold text-amber-900 uppercase tracking-wider">
                <Truck size={15} className="text-amber-700" />
                Destination Salesman *
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Select Salesman *
                  </label>
                  <SearchableSelect
                    value={form.destination_salesman_id}
                    onChange={(val) => setForm({ ...form, destination_salesman_id: val })}
                    options={salesmen}
                    getOptionValue={(s) => String(s.id)}
                    getOptionLabel={(s) =>
                      `${s.first_name || ''} ${s.last_name || ''}`.trim() || s.email
                    }
                    getOptionSubtext={(s) => s.email}
                    placeholder="Select salesman..."
                  />
                  {selectedProduct && (
                    <div className="mt-1.5 text-[11px] text-slate-600">
                      Packaging:{' '}
                      <strong>
                        {selectedProduct.eggs_per_piece && selectedProduct.pieces_per_carton
                          ? `${selectedProduct.eggs_per_piece} eggs/pc × ${selectedProduct.pieces_per_carton} pcs/ctn = ${resolvedEggsPerPack} eggs/ctn`
                          : `${resolvedEggsPerPack} eggs/pack`}
                      </strong>
                    </div>
                  )}
                </div>
                <div className="p-3 rounded-lg bg-white border border-amber-200 text-xs space-y-1">
                  <div className="font-bold text-amber-900">Direct Van Allocation Preview</div>
                  <div className="text-slate-700">
                    Product: <strong>{selectedProduct?.name || '—'}</strong>
                  </div>
                  <div className="text-amber-900 font-semibold">
                    Producing: {Number(form.quantity_produced || 0).toLocaleString()} cartons ={' '}
                    {selectedProduct?.resolved_eggs_per_piece
                      ? Math.floor(totalEggsRequired / selectedProduct.resolved_eggs_per_piece).toLocaleString()
                      : Number(form.quantity_produced || 0).toLocaleString()}{' '}
                    pieces = {totalEggsRequired.toLocaleString()} eggs
                  </div>
                  {selectedVanCurrentEggs !== null && (
                    <div className="text-emerald-800 font-semibold pt-1 border-t border-amber-100">
                      Van After Allocation:{' '}
                      {(selectedVanCurrentEggs + totalEggsRequired).toLocaleString()} eggs (
                      {((selectedVanCurrentEggs + totalEggsRequired) / (resolvedEggsPerPack || 1))
                        .toFixed(2)
                        .replace(/\.00$/, '')}{' '}
                      cartons)
                    </div>
                  )}
                </div>
              </div>
            </div>

            <div className="flex justify-end pt-2 border-t border-slate-100">
              <button
                type="submit"
                disabled={
                  submitting ||
                  rawBatches.length === 0 ||
                  totalEggsRequired <= 0 ||
                  totalEggsAllocated !== totalEggsRequired
                }
                className="inline-flex items-center gap-2 px-5 py-2.5 text-xs font-semibold bg-green-600 hover:bg-green-700 text-white rounded-lg shadow-sm disabled:opacity-50 cursor-pointer"
              >
                {submitting ? <Loader2 size={14} className="animate-spin" /> : <Factory size={14} />}
                {submitting ? 'Producing...' : 'Complete Production Run'}
              </button>
            </div>
          </form>
        )}
      </div>

      {/* Production History Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Layers size={16} className="text-green-600" />
            Production Runs &amp; Source Traceability
          </h3>
          <span className="text-xs text-slate-500">{productions.length} run(s)</span>
        </div>

        {productions.length === 0 ? (
          <div className="p-8 text-center text-slate-400 text-xs">No production runs recorded yet.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider">
                  <th className="px-4 py-3">Production # &amp; Date</th>
                  <th className="px-4 py-3">Product &amp; Qty</th>
                  <th className="px-4 py-3">Source Supplier Batches Consumed</th>
                  <th className="px-4 py-3">Output Traceable Batches</th>
                  <th className="px-4 py-3">Status</th>
                  {canReverse && <th className="px-4 py-3 text-right">Action</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {productions.map((pb) => (
                  <tr key={pb.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <div className="font-mono font-bold text-slate-900">{pb.production_number}</div>
                      <div className="text-slate-500">{pb.production_date}</div>
                      <div className="text-[11px] text-slate-400">{pb.warehouse_name}</div>
                      {pb.destination_type === 'SALESMAN' && pb.destination_salesman_name ? (
                        <span className="inline-flex items-center gap-1 mt-1 px-1.5 py-0.5 rounded bg-amber-50 border border-amber-200 text-[10px] font-semibold text-amber-800">
                          <Truck size={10} /> Direct &rarr; {pb.destination_salesman_name}
                        </span>
                      ) : (
                        <span className="inline-flex items-center mt-1 px-1.5 py-0.5 rounded bg-slate-100 text-[10px] font-medium text-slate-600">
                          Sales Warehouse
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{pb.product_name}</div>
                      <div className="text-slate-600">
                        {pb.quantity_produced} packs &times; {pb.eggs_per_pack} ={' '}
                        <span className="font-bold">{Number(pb.total_eggs_required).toLocaleString()} eggs</span>
                      </div>
                    </td>
                    <td className="px-4 py-3 space-y-1">
                      {pb.consumptions?.map((c) => (
                        <div key={c.id} className="bg-slate-50 border border-slate-200 rounded px-2 py-1">
                          <span className="font-semibold text-slate-800">{c.origin_supplier_name}</span>{' '}
                          <span className="text-slate-500">({c.country_of_origin_name})</span>{' '}
                          <span className="font-mono text-[11px] bg-white px-1 rounded border border-slate-200">
                            {c.raw_batch_reference}
                          </span>
                          <span className="ml-1 font-bold text-green-700">
                            {Number(c.eggs_consumed).toLocaleString()} eggs
                          </span>
                        </div>
                      ))}
                    </td>
                    <td className="px-4 py-3 space-y-1">
                      {pb.finished_batches?.map((fb) => (
                        <div key={fb.id} className="font-mono text-[11px] text-slate-700">
                          {fb.batch_number} ({fb.origin_supplier_name} / {fb.country_of_origin_name})
                        </div>
                      ))}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                          pb.status === 'COMPLETED'
                            ? 'bg-emerald-50 text-emerald-700'
                            : 'bg-slate-100 text-slate-500 line-through'
                        }`}
                      >
                        {pb.status_display || pb.status}
                      </span>
                    </td>
                    {canReverse && (
                      <td className="px-4 py-3 text-right">
                        {pb.status === 'COMPLETED' && (
                          <button
                            type="button"
                            onClick={() => {
                              setReversingProd(pb)
                              setReverseReason('')
                              setReverseError('')
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-semibold text-red-700 bg-red-50 hover:bg-red-100 border border-red-200 rounded-lg cursor-pointer"
                          >
                            <RotateCcw size={12} />
                            Reverse
                          </button>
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

      {/* Reverse Production Modal */}
      {reversingProd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">Reverse Production {reversingProd.production_number}</h3>
              <button type="button" onClick={() => setReversingProd(null)} className="text-slate-400 hover:text-slate-600 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleReverseSubmit} className="p-5 space-y-4">
              {reverseError && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                  {reverseError}
                </div>
              )}
              <p className="text-xs text-slate-600">
                Reversing restores consumed raw eggs back to the exact supplier batch(es) and creates compensating reversal stock movements. Only allowed if output warehouse stock has not yet been transferred or sold.
              </p>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Reversal Reason *</label>
                <input
                  type="text"
                  required
                  value={reverseReason}
                  onChange={(e) => setReverseReason(e.target.value)}
                  placeholder="e.g. Wrong product selected"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setReversingProd(null)} className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer">
                  Cancel
                </button>
                <button type="submit" disabled={reverseSubmitting} className="px-4 py-2 text-xs font-semibold bg-red-600 hover:bg-red-700 text-white rounded-lg disabled:opacity-50 cursor-pointer">
                  {reverseSubmitting ? 'Reversing...' : 'Confirm Reversal'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
