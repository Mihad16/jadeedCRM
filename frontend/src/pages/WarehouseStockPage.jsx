/**
 * Warehouse Stock & Stock Receiving Page for Jadeed Al Jazeera CRM — Day 4.
 *
 * Implements:
 *  - Warehouse stock inspection by product and batch
 *  - Live packaging conversion display (eggs / trays / cartons)
 *  - Stock intake / receiving modal workflow (External -> Warehouse)
 *  - Audit adjustment modal for Owner & Manager
 */
import { useState, useEffect, useCallback } from 'react'
import { inventoryApi } from '../api/inventory'
import { productApi } from '../api/products'
import { useAuth } from '../context/AuthContext'
import {
  Warehouse,
  PlusCircle,
  Search,
  Loader2,
  AlertCircle,
  CheckCircle,
  X,
  SlidersHorizontal,
  Egg,
  Layers,
  Building,
} from 'lucide-react'

export default function WarehouseStockPage() {
  const { isOwner, isManager, isWarehouse } = useAuth()
  const canReceive = isOwner || isManager || isWarehouse
  const canAdjust = isOwner || isManager

  const [warehouses, setWarehouses] = useState([])
  const [selectedWarehouseId, setSelectedWarehouseId] = useState('')
  const [balances, setBalances] = useState([])
  const [products, setProducts] = useState([])
  const [packagingUnits, setPackagingUnits] = useState([])

  const [loading, setLoading] = useState(true)
  const [searchTerm, setSearchTerm] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Receive Modal State
  const [isReceiveModalOpen, setIsReceiveModalOpen] = useState(false)
  const [receiveSubmitting, setReceiveSubmitting] = useState(false)
  const [receiveForm, setReceiveForm] = useState({
    product_id: '',
    warehouse_id: '',
    batch_number: '',
    quantity: '',
    packaging_unit_id: '',
    received_date: new Date().toISOString().split('T')[0],
    expiry_date: '',
    reference_number: '',
    notes: '',
  })

  // Adjustment Modal State
  const [isAdjustModalOpen, setIsAdjustModalOpen] = useState(false)
  const [adjustSubmitting, setAdjustSubmitting] = useState(false)
  const [adjustForm, setAdjustForm] = useState({
    product_id: '',
    warehouse_id: '',
    batch_id: '',
    quantity: '',
    packaging_unit_id: '',
    adjustment_type: 'INCREASE',
    reason: '',
    notes: '',
  })

  // Load initial dropdown data
  const loadInitialData = useCallback(async () => {
    try {
      const [whList, prodList, unitList] = await Promise.all([
        inventoryApi.getWarehouses(),
        productApi.getProducts({ is_active: true }),
        productApi.getPackagingUnits(),
      ])
      setWarehouses(whList)
      setProducts(prodList)
      setPackagingUnits(unitList)

      if (whList.length > 0 && !selectedWarehouseId) {
        setSelectedWarehouseId(whList[0].id)
      }
    } catch {
      setErrorMessage('Failed to load initial warehouse dependencies.')
    }
  }, [selectedWarehouseId])

  // Load warehouse balances
  const loadBalances = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const params = selectedWarehouseId ? { warehouse_id: selectedWarehouseId } : {}
      const data = await inventoryApi.getWarehouseBalances(params)
      setBalances(data)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load warehouse stock balances.')
    } finally {
      setLoading(false)
    }
  }, [selectedWarehouseId])

  useEffect(() => {
    loadInitialData()
  }, [loadInitialData])

  useEffect(() => {
    if (selectedWarehouseId || warehouses.length === 0) {
      loadBalances()
    }
  }, [selectedWarehouseId, warehouses.length, loadBalances])

  // Filter balances
  const filteredBalances = balances.filter((b) => {
    if (!searchTerm) return true
    const term = searchTerm.toLowerCase()
    return (
      b.product_name.toLowerCase().includes(term) ||
      b.product_code.toLowerCase().includes(term) ||
      b.batches.some((bt) => bt.batch_number.toLowerCase().includes(term))
    )
  })

  // Live conversion for Receive Form
  const selectedUnitForReceive = packagingUnits.find((u) => u.id === receiveForm.packaging_unit_id)
  const receiveBaseQuantity =
    receiveForm.quantity && Number(receiveForm.quantity) > 0
      ? Number(receiveForm.quantity) * (selectedUnitForReceive ? selectedUnitForReceive.eggs_per_unit : 1)
      : 0

  const handleOpenReceiveModal = () => {
    setReceiveForm({
      product_id: products[0]?.id || '',
      warehouse_id: selectedWarehouseId || warehouses[0]?.id || '',
      batch_number: `BATCH-${new Date().toISOString().slice(2, 10).replace(/-/g, '')}-${Math.floor(1000 + Math.random() * 9000)}`,
      quantity: '',
      packaging_unit_id: packagingUnits.find((u) => u.name === 'CARTON')?.id || packagingUnits[0]?.id || '',
      received_date: new Date().toISOString().split('T')[0],
      expiry_date: '',
      reference_number: '',
      notes: '',
    })
    setIsReceiveModalOpen(true)
  }

  const handleReceiveSubmit = async (e) => {
    e.preventDefault()
    setReceiveSubmitting(true)
    setErrorMessage('')
    setSuccessMessage('')
    try {
      await inventoryApi.receiveStock(receiveForm)
      setSuccessMessage('Stock shipment successfully received and added to warehouse ledger.')
      setIsReceiveModalOpen(false)
      loadBalances()
    } catch (err) {
      const detail = err.response?.data
      if (typeof detail === 'object') {
        const firstError = Object.values(detail)[0]
        setErrorMessage(Array.isArray(firstError) ? firstError[0] : String(firstError))
      } else {
        setErrorMessage('Failed to receive stock.')
      }
    } finally {
      setReceiveSubmitting(false)
    }
  }

  const handleOpenAdjustModal = () => {
    setAdjustForm({
      product_id: products[0]?.id || '',
      warehouse_id: selectedWarehouseId || warehouses[0]?.id || '',
      batch_id: '',
      quantity: '',
      packaging_unit_id: packagingUnits.find((u) => u.name === 'TRAY')?.id || packagingUnits[0]?.id || '',
      adjustment_type: 'INCREASE',
      reason: '',
      notes: '',
    })
    setIsAdjustModalOpen(true)
  }

  const handleAdjustSubmit = async (e) => {
    e.preventDefault()
    setAdjustSubmitting(true)
    setErrorMessage('')
    setSuccessMessage('')
    try {
      await inventoryApi.adjustStock(adjustForm)
      setSuccessMessage('Stock adjustment logged successfully.')
      setIsAdjustModalOpen(false)
      loadBalances()
    } catch (err) {
      const detail = err.response?.data
      if (typeof detail === 'object') {
        const firstError = Object.values(detail)[0]
        setErrorMessage(Array.isArray(firstError) ? firstError[0] : String(firstError))
      } else {
        setErrorMessage('Failed to adjust stock.')
      }
    } finally {
      setAdjustSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2.5">
            <Warehouse className="text-green-600" size={28} />
            Warehouse Depot Stock
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Physical stock balances, batch traceability, and receiving intake workflows.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canAdjust && (
            <button
              onClick={handleOpenAdjustModal}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 shadow-sm transition-colors"
            >
              <SlidersHorizontal size={14} />
              Stock Audit Adjust
            </button>
          )}

          {canReceive && (
            <button
              onClick={handleOpenReceiveModal}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg shadow-sm transition-colors"
            >
              <PlusCircle size={15} />
              Receive New Shipment
            </button>
          )}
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

      {/* Filters and Warehouse Selector */}
      <div className="bg-white rounded-xl border border-slate-100 p-4 shadow-sm flex flex-col md:flex-row items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3 w-full md:w-auto">
          <div className="flex items-center gap-2">
            <Building size={16} className="text-slate-400" />
            <span className="text-xs font-semibold text-slate-600 uppercase tracking-wide">Warehouse:</span>
          </div>
          <select
            value={selectedWarehouseId}
            onChange={(e) => setSelectedWarehouseId(e.target.value)}
            className="px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
          >
            {warehouses.map((wh) => (
              <option key={wh.id} value={wh.id}>
                {wh.name}
              </option>
            ))}
          </select>
        </div>

        <div className="relative w-full md:w-72">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            placeholder="Search product or batch…"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
          />
        </div>
      </div>

      {/* Warehouse Balances List */}
      <div className="bg-white rounded-xl border border-slate-100 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-400">
            <Loader2 size={32} className="animate-spin mx-auto text-green-600 mb-2" />
            <p className="text-sm">Loading warehouse depot inventory…</p>
          </div>
        ) : filteredBalances.length === 0 ? (
          <div className="p-12 text-center text-slate-400">
            <Egg size={40} className="mx-auto text-slate-300 mb-2" />
            <p className="text-sm font-medium text-slate-600">No stock in this warehouse depot.</p>
            <p className="text-xs text-slate-400 mt-1">Receive shipments to establish inventory.</p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {filteredBalances.map((item) => (
              <div key={`${item.warehouse_id}-${item.product_id}`} className="p-5 hover:bg-slate-50/50 transition-colors">
                <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <h4 className="text-base font-bold text-slate-800">{item.product_name}</h4>
                      <span className="text-xs font-mono text-slate-400 px-2 py-0.5 bg-slate-100 rounded">
                        {item.product_code}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 mt-1">
                      {item.egg_type_display} • Grade: {item.size_display}
                    </p>
                  </div>

                  <div className="flex items-center gap-6 self-start lg:self-auto">
                    <div className="text-right">
                      <div className="text-xl font-black text-slate-900">
                        {item.balance_eggs.toLocaleString()}{' '}
                        <span className="text-xs font-normal text-slate-500">Eggs</span>
                      </div>
                      <div className="text-xs text-slate-400 font-medium">
                        {item.cartons} Cartons ({item.trays} Trays)
                      </div>
                    </div>
                  </div>
                </div>

                {/* Batch Breakdown Sub-table */}
                {item.batches?.length > 0 && (
                  <div className="mt-4 pt-4 border-t border-slate-100/80">
                    <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                      <Layers size={13} />
                      Batch Breakdown
                    </p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5">
                      {item.batches.map((b) => (
                        <div
                          key={b.batch_id}
                          className="bg-slate-50 rounded-lg p-3 border border-slate-200/60 text-xs flex items-center justify-between"
                        >
                          <div>
                            <p className="font-semibold text-slate-800 font-mono">{b.batch_number}</p>
                            <p className="text-slate-400 text-[11px] mt-0.5">
                              Rec: {b.received_date} {b.expiry_date && `• Exp: ${b.expiry_date}`}
                            </p>
                          </div>
                          <div className="text-right">
                            <p className="font-bold text-green-700">{b.balance_eggs.toLocaleString()} eggs</p>
                            <p className="text-slate-400 text-[11px]">{b.cartons} cartons</p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* ------------------------------------------------------------------- */}
      {/* Receive Stock Modal */}
      {/* ------------------------------------------------------------------- */}
      {isReceiveModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg overflow-hidden animate-in fade-in zoom-in-95 duration-150">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-800">Receive Stock Shipment</h3>
                <p className="text-xs text-slate-400 mt-0.5">Record incoming egg shipment into warehouse depot.</p>
              </div>
              <button
                onClick={() => setIsReceiveModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg hover:bg-slate-100"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleReceiveSubmit} className="p-5 space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Target Warehouse *</label>
                  <select
                    value={receiveForm.warehouse_id}
                    onChange={(e) => setReceiveForm({ ...receiveForm, warehouse_id: e.target.value })}
                    required
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  >
                    {warehouses.map((wh) => (
                      <option key={wh.id} value={wh.id}>
                        {wh.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Product *</label>
                  <select
                    value={receiveForm.product_id}
                    onChange={(e) => setReceiveForm({ ...receiveForm, product_id: e.target.value })}
                    required
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  >
                    {products.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.product_code})
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Batch Number *</label>
                <input
                  type="text"
                  value={receiveForm.batch_number}
                  onChange={(e) => setReceiveForm({ ...receiveForm, batch_number: e.target.value })}
                  placeholder="e.g. BATCH-2026-WM-001"
                  required
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 font-mono focus:outline-none focus:ring-2 focus:ring-green-500"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Packaging Unit *</label>
                  <select
                    value={receiveForm.packaging_unit_id}
                    onChange={(e) => setReceiveForm({ ...receiveForm, packaging_unit_id: e.target.value })}
                    required
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  >
                    {packagingUnits.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.name} ({u.eggs_per_unit} eggs)
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Quantity Received *</label>
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={receiveForm.quantity}
                    onChange={(e) => setReceiveForm({ ...receiveForm, quantity: e.target.value })}
                    placeholder="e.g. 50"
                    required
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  />
                </div>
              </div>

              {/* Live Conversion Preview */}
              {receiveBaseQuantity > 0 && (
                <div className="p-3 bg-green-50 border border-green-200 rounded-lg text-xs flex items-center justify-between text-green-800">
                  <span className="font-medium">Total Converted Base Quantity:</span>
                  <span className="font-bold text-sm">{receiveBaseQuantity.toLocaleString()} Eggs</span>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Received Date</label>
                  <input
                    type="date"
                    value={receiveForm.received_date}
                    onChange={(e) => setReceiveForm({ ...receiveForm, received_date: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Expiry Date (Optional)</label>
                  <input
                    type="date"
                    value={receiveForm.expiry_date}
                    onChange={(e) => setReceiveForm({ ...receiveForm, expiry_date: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Supplier PO / Invoice Ref</label>
                <input
                  type="text"
                  value={receiveForm.reference_number}
                  onChange={(e) => setReceiveForm({ ...receiveForm, reference_number: e.target.value })}
                  placeholder="e.g. PO-SUPP-1001"
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Intake Notes</label>
                <textarea
                  rows="2"
                  value={receiveForm.notes}
                  onChange={(e) => setReceiveForm({ ...receiveForm, notes: e.target.value })}
                  placeholder="Inspection notes, cold chain verification, delivery temperature..."
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsReceiveModalOpen(false)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={receiveSubmitting}
                  className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg transition-colors shadow-sm disabled:opacity-50"
                >
                  {receiveSubmitting ? <Loader2 size={14} className="animate-spin" /> : <PlusCircle size={14} />}
                  Confirm Stock Receipt
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------------- */}
      {/* Inventory Adjustment Modal */}
      {/* ------------------------------------------------------------------- */}
      {isAdjustModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg overflow-hidden animate-in fade-in zoom-in-95 duration-150">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-800">Physical Stock Audit Adjustment</h3>
                <p className="text-xs text-slate-400 mt-0.5">Cycle count reconciliation (Owner & Manager only).</p>
              </div>
              <button
                onClick={() => setIsAdjustModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg hover:bg-slate-100"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleAdjustSubmit} className="p-5 space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Adjustment Type *</label>
                  <select
                    value={adjustForm.adjustment_type}
                    onChange={(e) => setAdjustForm({ ...adjustForm, adjustment_type: e.target.value })}
                    required
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 font-semibold focus:outline-none focus:ring-2 focus:ring-green-500"
                  >
                    <option value="INCREASE">INCREASE (+ Physical count higher)</option>
                    <option value="DECREASE">DECREASE (- Physical count lower)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Warehouse *</label>
                  <select
                    value={adjustForm.warehouse_id}
                    onChange={(e) => setAdjustForm({ ...adjustForm, warehouse_id: e.target.value })}
                    required
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  >
                    {warehouses.map((wh) => (
                      <option key={wh.id} value={wh.id}>
                        {wh.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Product *</label>
                <select
                  value={adjustForm.product_id}
                  onChange={(e) => setAdjustForm({ ...adjustForm, product_id: e.target.value })}
                  required
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                >
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Packaging Unit *</label>
                  <select
                    value={adjustForm.packaging_unit_id}
                    onChange={(e) => setAdjustForm({ ...adjustForm, packaging_unit_id: e.target.value })}
                    required
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  >
                    {packagingUnits.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.name} ({u.eggs_per_unit} eggs)
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Adjustment Quantity *</label>
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={adjustForm.quantity}
                    onChange={(e) => setAdjustForm({ ...adjustForm, quantity: e.target.value })}
                    required
                    placeholder="e.g. 2"
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Audit Justification Reason *</label>
                <input
                  type="text"
                  value={adjustForm.reason}
                  onChange={(e) => setAdjustForm({ ...adjustForm, reason: e.target.value })}
                  required
                  placeholder="e.g. Month-end physical count mismatch reconciliation"
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Internal Notes</label>
                <textarea
                  rows="2"
                  value={adjustForm.notes}
                  onChange={(e) => setAdjustForm({ ...adjustForm, notes: e.target.value })}
                  placeholder="Additional context or count sheets reference..."
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsAdjustModalOpen(false)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={adjustSubmitting}
                  className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-slate-800 hover:bg-slate-900 rounded-lg transition-colors shadow-sm disabled:opacity-50"
                >
                  {adjustSubmitting ? <Loader2 size={14} className="animate-spin" /> : <SlidersHorizontal size={14} />}
                  Save Audit Adjustment
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
