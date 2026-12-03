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
import { Link } from 'react-router-dom'
import { inventoryApi } from '../api/inventory'
import { productApi } from '../api/products'
import { authApi } from '../api/auth'
import { useAuth } from '../context/AuthContext'
import OriginStockPanel from '../components/inventory/OriginStockPanel'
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
  Scale,
  History,
  TrendingUp,
  TrendingDown,
  Globe,
  Building2,
  Tag,
  Box,
  ClipboardList,
  PackagePlus,
  ArrowLeftRight,
  Truck,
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
  const [salesmen, setSalesmen] = useState([])

  const [loading, setLoading] = useState(true)
  const [searchTerm, setSearchTerm] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const [activeTab, setActiveTab] = useState('overview')
  const [originOverview, setOriginOverview] = useState(null)

  const handleOriginSummaryLoaded = useCallback((summaryObj) => {
    setOriginOverview(summaryObj)
  }, [])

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

  // Row-Level Physical Stock Count Reconciliation Modal State
  const [isReconModalOpen, setIsReconModalOpen] = useState(false)
  const [reconSubmitting, setReconSubmitting] = useState(false)
  const [selectedProductForRecon, setSelectedProductForRecon] = useState(null)
  const [reconForm, setReconForm] = useState({
    actual_quantity: '',
    packaging_unit_id: '',
    batch_id: '',
    reason: 'Physical Cycle Count Discrepancy',
    custom_reason: '',
    notes: '',
  })

  // Issue Stock to Salesman Van Modal State
  const [isTransferModalOpen, setIsTransferModalOpen] = useState(false)
  const [transferSubmitting, setTransferSubmitting] = useState(false)
  const [transferModalError, setTransferModalError] = useState('')
  const [transferForm, setTransferForm] = useState({
    salesman_id: '',
    warehouse_id: '',
    product_id: '',
    batch_id: '',
    quantity: '',
    packaging_unit_id: '',
    transfer_date: new Date().toISOString().split('T')[0],
    reference_number: '',
    notes: '',
    idempotency_key: '',
  })
  const [transferAvailableEggs, setTransferAvailableEggs] = useState(null)
  const [transferAvailableBatches, setTransferAvailableBatches] = useState([])
  const [transferCheckingStock, setTransferCheckingStock] = useState(false)

  // Load initial dropdown data
  const loadInitialData = useCallback(async () => {
    try {
      const [whList, prodList, unitList, usersResp] = await Promise.all([
        inventoryApi.getWarehouses(),
        productApi.getProducts({ is_active: true }),
        productApi.getPackagingUnits(),
        authApi.listUsers(),
      ])
      setWarehouses(whList)
      setProducts(prodList)
      setPackagingUnits(unitList)
      const salesStaff = (usersResp.results || usersResp).filter(
        (u) => u.role === 'SALESMAN' && u.is_active
      )
      setSalesmen(salesStaff)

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

  // Check live source warehouse availability for Transfer Modal
  useEffect(() => {
    const checkTransferStock = async () => {
      if (!isTransferModalOpen || !transferForm.warehouse_id || !transferForm.product_id) {
        setTransferAvailableEggs(null)
        setTransferAvailableBatches([])
        return
      }
      setTransferCheckingStock(true)
      try {
        const whBal = await inventoryApi.getWarehouseBalances({
          warehouse_id: transferForm.warehouse_id,
          product_id: transferForm.product_id,
        })
        const match = whBal.find((b) => b.product_id === transferForm.product_id)
        const batches = match?.batches || []
        setTransferAvailableBatches(batches)
        if (transferForm.batch_id) {
          const bMatch = batches.find((bt) => bt.batch_id === transferForm.batch_id)
          setTransferAvailableEggs(bMatch ? bMatch.balance_eggs : 0)
        } else {
          setTransferAvailableEggs(match ? match.balance_eggs : 0)
        }
      } catch {
        setTransferAvailableEggs(null)
        setTransferAvailableBatches([])
      } finally {
        setTransferCheckingStock(false)
      }
    }
    checkTransferStock()
  }, [isTransferModalOpen, transferForm.warehouse_id, transferForm.product_id, transferForm.batch_id])

  const selectedUnitForTransfer = packagingUnits.find((u) => u.id === transferForm.packaging_unit_id)
  const transferBaseEggs =
    transferForm.quantity && Number(transferForm.quantity) > 0
      ? Number(transferForm.quantity) * (selectedUnitForTransfer ? selectedUnitForTransfer.eggs_per_unit : 1)
      : 0

  const handleOpenTransferModal = (item = null) => {
    const ikey =
      typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
        ? crypto.randomUUID()
        : `TRF-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
    setTransferForm({
      salesman_id: salesmen[0]?.id ? String(salesmen[0].id) : '',
      warehouse_id: selectedWarehouseId || warehouses[0]?.id || '',
      product_id: item?.product_id || products[0]?.id || '',
      batch_id: '',
      quantity: '',
      packaging_unit_id:
        packagingUnits.find((u) => u.name === 'CARTON')?.id || packagingUnits[0]?.id || '',
      transfer_date: new Date().toISOString().split('T')[0],
      reference_number: `DISPATCH-${new Date().toISOString().slice(2, 10).replace(/-/g, '')}`,
      notes: '',
      idempotency_key: ikey,
    })
    setTransferModalError('')
    setIsTransferModalOpen(true)
  }

  const handleTransferSubmit = async (e) => {
    e.preventDefault()
    if (transferAvailableEggs !== null && transferBaseEggs > transferAvailableEggs) {
      setTransferModalError(
        `Insufficient warehouse stock. Requested ${transferBaseEggs.toLocaleString()} eggs, available ${transferAvailableEggs.toLocaleString()} eggs.`
      )
      return
    }
    setTransferSubmitting(true)
    setTransferModalError('')
    setErrorMessage('')
    setSuccessMessage('')
    try {
      const result = await inventoryApi.issueStock({
        ...transferForm,
        batch_id: transferForm.batch_id || null,
      })
      const whEggs = result.warehouse_balance?.balance_eggs
      const vanEggs = result.van_balance?.balance_eggs
      if (whEggs !== undefined && vanEggs !== undefined) {
        setSuccessMessage(
          `Issued ${result.quantity} ${result.packaging_unit_name || 'units'} (${result.base_quantity.toLocaleString()} eggs) to ${result.van_balance.salesman_name}. ` +
            `Updated Warehouse Balance: ${whEggs.toLocaleString()} eggs (${result.warehouse_balance.cartons} cartons) | ` +
            `Updated Van Balance: ${vanEggs.toLocaleString()} eggs (${result.van_balance.cartons} cartons).`
        )
      } else {
        setSuccessMessage('Stock successfully issued to salesman van.')
      }
      setIsTransferModalOpen(false)
      await loadBalances()
    } catch (err) {
      const detail = err.response?.data
      if (detail && typeof detail === 'object') {
        const firstError = Object.values(detail)[0]
        setTransferModalError(Array.isArray(firstError) ? firstError[0] : String(firstError))
      } else {
        setTransferModalError('Failed to transfer stock to salesman van.')
      }
    } finally {
      setTransferSubmitting(false)
    }
  }

  // Open Row-Level Physical Stock Reconciliation Modal
  const handleOpenReconModal = (item, batch = null) => {
    setSelectedProductForRecon(item)
    const defaultUnit = packagingUnits.find((u) => u.name === 'TRAY') || packagingUnits[0]
    const defaultUnitId = defaultUnit?.id || ''
    const eggsPerUnit = defaultUnit?.eggs_per_unit || 30
    const targetBalanceEggs = batch ? batch.balance_eggs : item.balance_eggs
    const initialUnitCount = Math.floor(targetBalanceEggs / eggsPerUnit)

    setReconForm({
      actual_quantity: String(initialUnitCount),
      packaging_unit_id: defaultUnitId,
      batch_id: batch ? batch.batch_id : '',
      reason: 'Physical Cycle Count Discrepancy',
      custom_reason: '',
      notes: '',
    })
    setIsReconModalOpen(true)
    setErrorMessage('')
    setSuccessMessage('')
  }

  // Submit Row-Level Physical Stock Reconciliation
  const handleReconSubmit = async (e) => {
    e.preventDefault()
    if (!selectedProductForRecon) return

    setReconSubmitting(true)
    setErrorMessage('')
    setSuccessMessage('')

    const finalReason =
      reconForm.reason === 'Other (Specify Below)'
        ? reconForm.custom_reason.trim() || 'Manual Audit Count Correction'
        : reconForm.reason

    const idempotencyKey = `RECON-${Date.now()}-${Math.random().toString(36).substring(2, 8).toUpperCase()}`

    try {
      await inventoryApi.adjustStock({
        warehouse_id: selectedWarehouseId,
        product_id: selectedProductForRecon.product_id,
        batch_id: reconForm.batch_id || null,
        actual_quantity: Number(reconForm.actual_quantity),
        packaging_unit_id: reconForm.packaging_unit_id,
        reason: finalReason,
        notes: reconForm.notes,
        idempotency_key: idempotencyKey,
      })
      const unitObj = packagingUnits.find((u) => u.id === reconForm.packaging_unit_id)
      const unitLabel = unitObj?.name || 'Units'
      setSuccessMessage(
        `Physical stock count for "${selectedProductForRecon.product_name}" successfully reconciled. New balance: ${reconForm.actual_quantity} ${unitLabel}.`
      )
      setIsReconModalOpen(false)
      loadBalances()
    } catch (err) {
      const detail = err.response?.data
      if (typeof detail === 'object') {
        const firstError = Object.values(detail)[0]
        setErrorMessage(Array.isArray(firstError) ? firstError[0] : String(firstError))
      } else {
        setErrorMessage('Failed to reconcile physical stock.')
      }
    } finally {
      setReconSubmitting(false)
    }
  }

  // Live calculations for Row-Level Physical Stock Reconciliation Modal
  const reconSelectedUnit = packagingUnits.find((u) => u.id === reconForm.packaging_unit_id)
  const reconEggsPerUnit = reconSelectedUnit ? reconSelectedUnit.eggs_per_unit : 30
  const reconUnitDisplay = reconSelectedUnit?.name || 'Tray'

  const reconSelectedBatch = selectedProductForRecon?.batches?.find((b) => b.batch_id === reconForm.batch_id)
  const reconSystemEggs = reconSelectedBatch
    ? reconSelectedBatch.balance_eggs
    : selectedProductForRecon?.balance_eggs || 0
  const reconSystemUnits = Math.floor(reconSystemEggs / reconEggsPerUnit)

  const reconActualUnits =
    reconForm.actual_quantity !== '' && !isNaN(reconForm.actual_quantity)
      ? Number(reconForm.actual_quantity)
      : null
  const reconActualEggs = reconActualUnits !== null ? reconActualUnits * reconEggsPerUnit : null

  const reconDiffUnits = reconActualUnits !== null ? reconActualUnits - reconSystemUnits : 0
  const reconDiffEggs = reconActualEggs !== null ? reconActualEggs - reconSystemEggs : 0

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
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 shadow-sm transition-colors cursor-pointer"
            >
              <SlidersHorizontal size={14} />
              Sales Depot Adjust
            </button>
          )}

          {canReceive && (
            <button
              onClick={() => handleOpenTransferModal()}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold text-blue-700 bg-blue-50 hover:bg-blue-100 border border-blue-200 rounded-lg shadow-sm transition-colors cursor-pointer"
            >
              <ArrowLeftRight size={14} />
              Issue to Van
            </button>
          )}

          {canReceive && (
            <button
              onClick={handleOpenReceiveModal}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 shadow-sm transition-colors cursor-pointer"
            >
              <PlusCircle size={14} />
              Receive Sales Depot Stock
            </button>
          )}

          {canReceive && (
            <button
              onClick={() => setActiveTab('receive')}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg shadow-sm transition-colors cursor-pointer"
            >
              <PackagePlus size={15} />
              Receive Origin Stock
            </button>
          )}
        </div>
      </div>

      {/* Unified Warehouse Stock Navigation Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-2">
        {[
          { id: 'overview', label: 'Stock Overview', icon: Warehouse },
          { id: 'receive', label: 'Receive New Stock', icon: PackagePlus },
          { id: 'balances', label: 'Stock Balances', icon: Layers },
          { id: 'history', label: 'Stock History', icon: History },
          { id: 'countries', label: 'Country of Origin', icon: Globe },
          { id: 'suppliers', label: 'Origin Suppliers', icon: Building2 },
          { id: 'brands', label: 'Egg Brand / Product', icon: Tag },
          { id: 'grades', label: 'Egg Sizes / Grades', icon: Egg },
          { id: 'units', label: 'Packaging Units', icon: Box },
          { id: 'adjustments', label: 'Stock Adjustments', icon: ClipboardList },
        ].map((tab) => {
          const Icon = tab.icon
          const isActive = activeTab === tab.id
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold transition cursor-pointer ${
                isActive
                  ? 'bg-green-600 text-white shadow-sm'
                  : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
              }`}
            >
              <Icon size={14} />
              <span>{tab.label}</span>
            </button>
          )
        })}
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

      {/* TAB 1: STOCK OVERVIEW (Separate Sales Depot Inventory + Independent Origin Stock Summary) */}
      {activeTab === 'overview' && (
        <div className="space-y-5">
          {/* Two Independent Stock Ledgers Overview Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Sales Warehouse Inventory (Catalogue Ledger)
                </span>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700">
                  Sales / Van Linked
                </span>
              </div>
              <p className="text-2xl font-black text-slate-900 mt-2">
                {balances.reduce((acc, b) => acc + (b.balance_eggs || 0), 0).toLocaleString()}{' '}
                <span className="text-xs font-normal text-slate-500">eggs</span>
              </p>
              <p className="text-xs text-slate-500 mt-1">
                {balances.length} active catalogue product line(s) in selected depot
              </p>
            </div>

            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Origin Stock Inventory (Independent Ledger)
                </span>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-blue-50 text-blue-700">
                  Independent
                </span>
              </div>
              <p className="text-2xl font-black text-slate-900 mt-2">
                {(originOverview?.summary?.total_current_eggs || 0).toLocaleString()}{' '}
                <span className="text-xs font-normal text-slate-500">eggs</span>
              </p>
              <div className="flex items-center justify-between mt-1">
                <p className="text-xs text-slate-500">
                  {originOverview?.activeCountries ?? 0} countries &middot; {originOverview?.activeSuppliers ?? 0} suppliers &middot;{' '}
                  {originOverview?.summary?.total_receipts ?? 0} shipments
                </p>
                <button
                  type="button"
                  onClick={() => setActiveTab('balances')}
                  className="text-xs font-semibold text-green-700 hover:underline cursor-pointer"
                >
                  View Origin Balances &rarr;
                </button>
              </div>
            </div>
          </div>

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

                  <div className="flex flex-wrap sm:flex-nowrap items-center gap-3.5 self-start lg:self-auto">
                    <div className="text-left sm:text-right">
                      <div className="text-xl font-black text-slate-900">
                        {item.balance_eggs.toLocaleString()}{' '}
                        <span className="text-xs font-normal text-slate-500">Eggs</span>
                      </div>
                      <div className="text-xs text-slate-400 font-medium">
                        {item.cartons} Cartons ({item.trays} Trays)
                      </div>
                    </div>

                    <div className="flex items-center gap-1.5 shrink-0 mt-1 sm:mt-0">
                      {canReceive && item.balance_eggs > 0 && (
                        <button
                          type="button"
                          onClick={() => handleOpenTransferModal(item)}
                          className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-blue-700 bg-blue-50 hover:bg-blue-100 border border-blue-200/80 rounded-lg shadow-2xs transition-colors cursor-pointer"
                          title="Issue Product Stock to Salesman Van"
                        >
                          <Truck size={14} className="shrink-0" />
                          <span>Issue to Van</span>
                        </button>
                      )}

                      {canAdjust && (
                        <button
                          type="button"
                          onClick={() => handleOpenReconModal(item)}
                          className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-purple-700 bg-purple-50 hover:bg-purple-100 border border-purple-200/80 rounded-lg shadow-2xs transition-colors"
                          title="Count & Correct Physical Stock"
                        >
                          <Scale size={14} className="shrink-0" />
                          <span>Adjust Stock</span>
                        </button>
                      )}

                      <Link
                        to={`/movements?product=${item.product_id}&warehouse=${selectedWarehouseId}`}
                        className="inline-flex items-center gap-1.5 px-2.5 py-2 text-xs font-medium text-slate-600 bg-slate-100 hover:bg-slate-200 rounded-lg transition-colors"
                        title="View Ledger Movement History"
                      >
                        <History size={14} className="shrink-0" />
                        <span className="hidden sm:inline">History</span>
                      </Link>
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
                            {canAdjust && (
                              <button
                                type="button"
                                onClick={() => handleOpenReconModal(item, b)}
                                className="text-purple-700 hover:text-purple-900 font-semibold text-[10px] mt-0.5 underline block ml-auto"
                              >
                                Adjust Batch
                              </button>
                            )}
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
        </div>
      )}

      {/* ORIGIN STOCK TABS (receive, balances, history, countries, suppliers, brands, grades, units, adjustments) */}
      <div className={activeTab === 'overview' ? 'hidden' : ''}>
        <OriginStockPanel
          activeTab={activeTab}
          setActiveTab={setActiveTab}
          warehouses={warehouses}
          onOpenSalesAdjust={handleOpenAdjustModal}
          onSummaryLoaded={handleOriginSummaryLoaded}
        />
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

      {/* ------------------------------------------------------------------- */}
      {/* Row-Level Physical Stock Count Reconciliation Modal */}
      {/* ------------------------------------------------------------------- */}
      {isReconModalOpen && selectedProductForRecon && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-black/50 backdrop-blur-xs overflow-y-auto">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg overflow-hidden animate-in fade-in zoom-in-95 duration-150 my-auto max-h-[92vh] flex flex-col">
            {/* Modal Header */}
            <div className="p-4 sm:p-5 border-b border-slate-100 flex items-center justify-between bg-slate-50/60 shrink-0">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-purple-100 text-purple-700 flex items-center justify-center shrink-0">
                  <Scale size={20} />
                </div>
                <div>
                  <h3 className="text-base font-bold text-slate-900">Adjust Physical Stock</h3>
                  <p className="text-xs text-slate-500 mt-0.5 truncate max-w-xs sm:max-w-sm">
                    Reconcile physical egg count for {selectedProductForRecon.product_name}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setIsReconModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1.5 rounded-lg hover:bg-slate-100 transition-colors"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleReconSubmit} className="p-4 sm:p-5 space-y-4 overflow-y-auto grow">
              {/* Warehouse & Product Info Card */}
              <div className="bg-slate-50 rounded-xl p-3.5 border border-slate-200/70 text-xs space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">Warehouse Depot:</span>
                  <span className="font-semibold text-slate-800">
                    {warehouses.find((w) => w.id === selectedWarehouseId)?.name || 'Selected Warehouse'}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">Product / SKU:</span>
                  <span className="font-semibold text-slate-800">
                    {selectedProductForRecon.product_name} ({selectedProductForRecon.product_code})
                  </span>
                </div>
                {reconForm.batch_id && (
                  <div className="flex items-center justify-between text-purple-700">
                    <span>Target Batch:</span>
                    <span className="font-mono font-semibold">
                      {selectedProductForRecon.batches?.find((b) => b.batch_id === reconForm.batch_id)?.batch_number}
                    </span>
                  </div>
                )}
                <div className="flex items-center justify-between pt-1 border-t border-slate-200/60 font-medium">
                  <span className="text-slate-600">Current System Balance:</span>
                  <span className="text-slate-900 font-bold">
                    {reconSystemUnits.toLocaleString()} {reconUnitDisplay} ({reconSystemEggs.toLocaleString()} Eggs)
                  </span>
                </div>
              </div>

              {/* Packaging Unit & Actual Count Input */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Counting Packaging Unit *
                  </label>
                  <select
                    value={reconForm.packaging_unit_id}
                    onChange={(e) => setReconForm({ ...reconForm, packaging_unit_id: e.target.value })}
                    required
                    className="w-full px-3 py-2.5 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-purple-500 font-medium"
                  >
                    {packagingUnits.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.name} ({u.eggs_per_unit} eggs)
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Actual Physical Count ({reconUnitDisplay}) *
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="1"
                    value={reconForm.actual_quantity}
                    onChange={(e) => setReconForm({ ...reconForm, actual_quantity: e.target.value })}
                    required
                    placeholder={`e.g. ${reconSystemUnits}`}
                    className="w-full px-3 py-2.5 bg-white border border-purple-300 rounded-lg text-base sm:text-sm font-bold text-slate-900 focus:outline-none focus:ring-2 focus:ring-purple-500 shadow-2xs"
                  />
                </div>
              </div>

              {/* Batch Selector (if product has batches) */}
              {selectedProductForRecon.batches?.length > 0 && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Batch Allocation (Optional)
                  </label>
                  <select
                    value={reconForm.batch_id}
                    onChange={(e) => setReconForm({ ...reconForm, batch_id: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-purple-500"
                  >
                    <option value="">All Batches (Depot Product Balance)</option>
                    {selectedProductForRecon.batches.map((b) => (
                      <option key={b.batch_id} value={b.batch_id}>
                        Batch: {b.batch_number} ({b.balance_eggs.toLocaleString()} eggs / {b.trays} trays)
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Live Automatic Difference Card */}
              <div className="rounded-xl border p-3.5 transition-all text-xs">
                <div className="flex items-center justify-between mb-2">
                  <span className="font-semibold text-slate-600 uppercase tracking-wider text-[11px]">
                    Automatic Difference Calculation
                  </span>
                  {reconActualUnits !== null && reconDiffEggs !== 0 && (
                    <span
                      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-bold ${
                        reconDiffEggs > 0
                          ? 'bg-green-100 text-green-800'
                          : 'bg-amber-100 text-amber-800'
                      }`}
                    >
                      {reconDiffEggs > 0 ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
                      {reconDiffEggs > 0 ? 'Stock Increase (+)' : 'Stock Decrease (-)'}
                    </span>
                  )}
                </div>

                <div className="grid grid-cols-3 gap-2 text-center py-2 bg-white rounded-lg border border-slate-100">
                  <div>
                    <p className="text-[11px] text-slate-400">System Count</p>
                    <p className="text-sm font-bold text-slate-700">
                      {reconSystemUnits} <span className="text-[10px] font-normal">{reconUnitDisplay}</span>
                    </p>
                  </div>
                  <div className="border-x border-slate-100">
                    <p className="text-[11px] text-slate-400">Actual Count</p>
                    <p className="text-sm font-bold text-slate-900">
                      {reconActualUnits !== null ? reconActualUnits : '—'}{' '}
                      <span className="text-[10px] font-normal">{reconUnitDisplay}</span>
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] text-slate-400">Difference</p>
                    <p
                      className={`text-sm font-black ${
                        reconDiffUnits > 0
                          ? 'text-green-600'
                          : reconDiffUnits < 0
                          ? 'text-red-600'
                          : 'text-slate-400'
                      }`}
                    >
                      {reconActualUnits !== null
                        ? `${reconDiffUnits > 0 ? '+' : ''}${reconDiffUnits} ${reconUnitDisplay}`
                        : '—'}
                    </p>
                  </div>
                </div>

                <div className="mt-2 text-[11px] flex items-center justify-between text-slate-500">
                  <span>Base Egg Count Impact:</span>
                  <span className="font-mono font-bold text-slate-800">
                    {reconActualUnits !== null
                      ? `${reconDiffEggs > 0 ? '+' : ''}${reconDiffEggs.toLocaleString()} Eggs`
                      : '—'}
                  </span>
                </div>

                {reconActualUnits !== null && reconDiffEggs === 0 && (
                  <p className="text-slate-500 mt-2 text-center text-[11px]">
                    Physical count matches current system balance. No adjustment movement required.
                  </p>
                )}
              </div>

              {/* Correction Reason (Mandatory) */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Correction Reason *
                </label>
                <select
                  value={reconForm.reason}
                  onChange={(e) => setReconForm({ ...reconForm, reason: e.target.value })}
                  required
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-purple-500 font-medium"
                >
                  <option value="Physical Cycle Count Discrepancy">
                    Physical Cycle Count Discrepancy
                  </option>
                  <option value="Breakage / Handling Spoilage Found in Depot">
                    Breakage / Handling Spoilage Found in Depot
                  </option>
                  <option value="Supplier Intake Miscount Discovered Post-Receipt">
                    Supplier Intake Miscount Discovered Post-Receipt
                  </option>
                  <option value="Van Return Unload Discrepancy">
                    Van Return Unload Discrepancy
                  </option>
                  <option value="Packaging / Unit Conversion Reconciliation">
                    Packaging / Unit Conversion Reconciliation
                  </option>
                  <option value="Other (Specify Below)">Other (Specify Below)</option>
                </select>
              </div>

              {reconForm.reason === 'Other (Specify Below)' && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Specify Custom Reason *
                  </label>
                  <input
                    type="text"
                    value={reconForm.custom_reason}
                    onChange={(e) => setReconForm({ ...reconForm, custom_reason: e.target.value })}
                    required
                    placeholder="Enter audit justification reason..."
                    className="w-full px-3 py-2 bg-white border border-slate-200 rounded-lg text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-purple-500"
                  />
                </div>
              )}

              {/* Internal Notes */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Audit Notes (Optional)
                </label>
                <textarea
                  rows="2"
                  value={reconForm.notes}
                  onChange={(e) => setReconForm({ ...reconForm, notes: e.target.value })}
                  placeholder="e.g. Verified against count sheet #24B, auditor initials..."
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-purple-500"
                />
              </div>

              {/* Modal Actions */}
              <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100 shrink-0">
                <button
                  type="button"
                  onClick={() => setIsReconModalOpen(false)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={
                    reconSubmitting ||
                    reconActualUnits === null ||
                    reconDiffEggs === 0 ||
                    reconActualUnits < 0
                  }
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 text-xs font-semibold text-white bg-purple-700 hover:bg-purple-800 rounded-lg transition-colors shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {reconSubmitting ? (
                    <Loader2 size={14} className="animate-spin" />
                  ) : (
                    <Scale size={14} />
                  )}
                  <span>
                    {reconDiffEggs === 0
                      ? 'No Difference to Adjust'
                      : `Confirm & Apply ${reconDiffUnits > 0 ? '+' : ''}${reconDiffUnits} ${reconUnitDisplay}`}
                  </span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------------- */}
      {/* Issue Stock to Salesman Van Modal */}
      {/* ------------------------------------------------------------------- */}
      {isTransferModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg overflow-hidden">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-800">Issue Stock to Salesman Van</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Atomically deduct from selling warehouse inventory and credit salesman van ledger.
                </p>
              </div>
              <button
                onClick={() => setIsTransferModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg hover:bg-slate-100 cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleTransferSubmit} className="p-5 space-y-4 max-h-[85vh] overflow-y-auto">
              {transferModalError && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                  {transferModalError}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Target Salesman *</label>
                  <select
                    value={transferForm.salesman_id}
                    onChange={(e) => setTransferForm({ ...transferForm, salesman_id: e.target.value })}
                    required
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 font-semibold"
                  >
                    <option value="">Select Salesman...</option>
                    {salesmen.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.full_name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Source Warehouse *</label>
                  <select
                    value={transferForm.warehouse_id}
                    onChange={(e) =>
                      setTransferForm({ ...transferForm, warehouse_id: e.target.value, batch_id: '' })
                    }
                    required
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800"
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
                  value={transferForm.product_id}
                  onChange={(e) =>
                    setTransferForm({ ...transferForm, product_id: e.target.value, batch_id: '' })
                  }
                  required
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800"
                >
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.product_code})
                    </option>
                  ))}
                </select>
              </div>

              {transferAvailableBatches.length > 0 && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Batch (Optional)</label>
                  <select
                    value={transferForm.batch_id}
                    onChange={(e) => setTransferForm({ ...transferForm, batch_id: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-800"
                  >
                    <option value="">Any Available Batch (Total Warehouse Product Balance)</option>
                    {transferAvailableBatches.map((b) => (
                      <option key={b.batch_id} value={b.batch_id}>
                        {b.batch_number} — {b.balance_eggs.toLocaleString()} eggs ({b.cartons} cartons)
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-xs flex items-center justify-between">
                <span className="text-slate-600 font-medium">Available in Source Warehouse:</span>
                <span className="font-bold text-slate-900">
                  {transferCheckingStock ? (
                    <Loader2 size={13} className="animate-spin inline" />
                  ) : transferAvailableEggs !== null ? (
                    `${transferAvailableEggs.toLocaleString()} eggs (${Math.floor(transferAvailableEggs / 360)} cartons)`
                  ) : (
                    '—'
                  )}
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Packaging Unit *</label>
                  <select
                    value={transferForm.packaging_unit_id}
                    onChange={(e) => setTransferForm({ ...transferForm, packaging_unit_id: e.target.value })}
                    required
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800"
                  >
                    {packagingUnits.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.name} ({u.eggs_per_unit} eggs)
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Quantity to Issue *</label>
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={transferForm.quantity}
                    onChange={(e) => setTransferForm({ ...transferForm, quantity: e.target.value })}
                    required
                    placeholder="e.g. 20"
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800"
                  />
                </div>
              </div>

              {transferBaseEggs > 0 && (
                <div
                  className={`p-3 rounded-lg text-xs flex items-center justify-between border ${
                    transferAvailableEggs !== null && transferBaseEggs > transferAvailableEggs
                      ? 'bg-red-50 text-red-800 border-red-200'
                      : 'bg-green-50 text-green-800 border-green-200'
                  }`}
                >
                  <span className="font-medium">Total Converted Base Quantity:</span>
                  <span className="font-bold text-sm">{transferBaseEggs.toLocaleString()} Eggs</span>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Transfer Date *</label>
                  <input
                    type="date"
                    required
                    value={transferForm.transfer_date}
                    onChange={(e) => setTransferForm({ ...transferForm, transfer_date: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Dispatch Reference</label>
                  <input
                    type="text"
                    value={transferForm.reference_number}
                    onChange={(e) => setTransferForm({ ...transferForm, reference_number: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Notes</label>
                <textarea
                  rows="2"
                  value={transferForm.notes}
                  onChange={(e) => setTransferForm({ ...transferForm, notes: e.target.value })}
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsTransferModalOpen(false)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={
                    transferSubmitting ||
                    (transferAvailableEggs !== null && transferBaseEggs > transferAvailableEggs)
                  }
                  className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg shadow-sm disabled:opacity-50 cursor-pointer"
                >
                  {transferSubmitting ? <Loader2 size={14} className="animate-spin" /> : <ArrowLeftRight size={14} />}
                  Confirm Stock Transfer
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
