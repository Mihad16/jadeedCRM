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
import ProductionPanel from '../components/inventory/ProductionPanel'
import { SearchableSelect } from '../components/common/SearchableSelect'
import {
  Warehouse,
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
  PackagePlus,
  ArrowLeftRight,
  Truck,
  Factory,
  ChevronRight,
  Settings2,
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
  const [activeTab, setActiveTab] = useState('balances')
  const [showOriginSettings, setShowOriginSettings] = useState(false)
  const [preselectedProductionReceiptId, setPreselectedProductionReceiptId] = useState('')
  const [originOverview, setOriginOverview] = useState(null)

  const ORIGIN_SUB_TABS = [
    'balances',
    'receive',
    'history',
    'countries',
    'suppliers',
    'brands',
    'grades',
    'units',
    'adjustments',
  ]
  const activeOperation =
    activeTab === 'production'
      ? 'production'
      : activeTab === 'overview'
      ? 'sales_warehouse'
      : activeTab === 'van_allocation'
      ? 'van_allocation'
      : 'origin'

  const handleOriginSummaryLoaded = useCallback((summaryObj) => {
    setOriginOverview(summaryObj)
  }, [])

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

  // Issue Stock to Salesman Van State (Inline Van Allocation Operation)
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
      b.batches.some(
        (bt) =>
          (bt.batch_number || '').toLowerCase().includes(term) ||
          (bt.origin_supplier_name || '').toLowerCase().includes(term) ||
          (bt.country_of_origin_name || '').toLowerCase().includes(term)
      )
    )
  })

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

  // Check live source warehouse availability for Van Allocation
  useEffect(() => {
    const checkTransferStock = async () => {
      if (activeTab !== 'van_allocation' || !transferForm.warehouse_id || !transferForm.product_id) {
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
  }, [activeTab, transferForm.warehouse_id, transferForm.product_id, transferForm.batch_id])

  // Ensure Van Allocation defaults are populated when opening the tab
  useEffect(() => {
    if (activeTab !== 'van_allocation') return
    setTransferForm((prev) => ({
      ...prev,
      warehouse_id: prev.warehouse_id || selectedWarehouseId || warehouses[0]?.id || '',
      packaging_unit_id:
        prev.packaging_unit_id ||
        packagingUnits.find((u) => u.name === 'TRAY')?.id ||
        packagingUnits[0]?.id ||
        '',
      idempotency_key:
        prev.idempotency_key ||
        (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
          ? crypto.randomUUID()
          : `TRF-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`),
    }))
  }, [activeTab, selectedWarehouseId, warehouses, packagingUnits])

  const selectedUnitForTransfer = packagingUnits.find((u) => u.id === transferForm.packaging_unit_id)
  const selectedProductForTransfer = products.find((p) => p.id === transferForm.product_id)
  const transferCartonEggs = packagingUnits.find((u) => u.name === 'CARTON')?.eggs_per_unit || 360
  const transferTrayEggs = packagingUnits.find((u) => u.name === 'TRAY')?.eggs_per_unit || 30
  const transferPackEggs =
    selectedProductForTransfer?.resolved_eggs_per_pack ||
    selectedProductForTransfer?.eggs_per_pack ||
    null
  const transferBaseEggs =
    transferForm.quantity && Number(transferForm.quantity) > 0
      ? Number(transferForm.quantity) * (selectedUnitForTransfer ? selectedUnitForTransfer.eggs_per_unit : 1)
      : 0

  const handleOpenTransferModal = (item = null, batchId = '') => {
    const ikey =
      typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
        ? crypto.randomUUID()
        : `TRF-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
    const defaultBatchId = batchId || (item?.batches?.length === 1 ? item.batches[0].batch_id || '' : '')
    setTransferForm({
      salesman_id: salesmen[0]?.id ? String(salesmen[0].id) : '',
      warehouse_id: selectedWarehouseId || warehouses[0]?.id || '',
      product_id: item?.product_id || products[0]?.id || '',
      batch_id: defaultBatchId,
      quantity: '',
      packaging_unit_id:
        packagingUnits.find((u) => u.name === 'TRAY')?.id || packagingUnits[0]?.id || '',
      transfer_date: new Date().toISOString().split('T')[0],
      reference_number: `DISPATCH-${new Date().toISOString().slice(2, 10).replace(/-/g, '')}`,
      notes: '',
      idempotency_key: ikey,
    })
    setTransferModalError('')
    setSuccessMessage('')
    setErrorMessage('')
    setActiveTab('van_allocation')
  }

  const handleTransferSubmit = async (e) => {
    e.preventDefault()
    if (!transferForm.salesman_id) {
      setTransferModalError('Please select a salesman / van.')
      return
    }
    if (!transferForm.product_id) {
      setTransferModalError('Please select a finished product.')
      return
    }
    if (transferBaseEggs <= 0) {
      setTransferModalError('Please enter a valid quantity greater than 0.')
      return
    }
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
      const nextKey =
        typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
          ? crypto.randomUUID()
          : `TRF-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
      setTransferForm((prev) => ({
        ...prev,
        quantity: '',
        notes: '',
        idempotency_key: nextKey,
      }))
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
            Warehouse Operations
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Follow the 4-step warehouse workflow: receive raw eggs, convert to finished products, check stock, and load vans.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canAdjust && (
            <button
              type="button"
              onClick={handleOpenAdjustModal}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 shadow-sm transition-colors cursor-pointer"
            >
              <SlidersHorizontal size={14} />
              Sales Depot Adjust
            </button>
          )}
        </div>
      </div>

      {/* 4 Clear Warehouse Operations */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
        {[
          {
            op: 'origin',
            step: '1',
            title: 'Origin Stock',
            subtitle: 'View & receive raw eggs by supplier and country',
            icon: Layers,
            onClick: () => {
              if (!ORIGIN_SUB_TABS.includes(activeTab)) {
                setActiveTab('balances')
              }
            },
            badge:
              originOverview?.summary?.total_current_eggs !== undefined
                ? `${Number(originOverview.summary.total_current_eggs || 0).toLocaleString()} eggs`
                : null,
          },
          {
            op: 'production',
            step: '2',
            title: 'Production Conversion',
            subtitle: 'Convert raw egg batches into finished products',
            icon: Factory,
            onClick: () => setActiveTab('production'),
            badge: 'Raw → Finished',
          },
          {
            op: 'sales_warehouse',
            step: '3',
            title: 'Sales Warehouse',
            subtitle: 'View available finished products ready for vans',
            icon: Warehouse,
            onClick: () => setActiveTab('overview'),
            badge: `${balances.reduce((acc, b) => acc + (b.balance_eggs || 0), 0).toLocaleString()} eggs`,
          },
          {
            op: 'van_allocation',
            step: '4',
            title: 'Van Allocation',
            subtitle: 'Issue finished products from warehouse to vans',
            icon: Truck,
            onClick: () => handleOpenTransferModal(),
            badge: 'Warehouse → Van',
          },
        ].map((card) => {
          const Icon = card.icon
          const isActive = activeOperation === card.op
          return (
            <button
              key={card.op}
              type="button"
              onClick={card.onClick}
              className={`text-left p-4 rounded-xl border transition-all cursor-pointer flex flex-col justify-between gap-2 ${
                isActive
                  ? 'bg-green-600 text-white border-green-600 shadow-md shadow-green-600/15'
                  : 'bg-white text-slate-800 border-slate-200 hover:border-green-300 hover:bg-green-50/30 shadow-xs'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span
                    className={`w-6 h-6 rounded-full text-xs font-bold flex items-center justify-center ${
                      isActive ? 'bg-white text-green-700' : 'bg-green-100 text-green-700'
                    }`}
                  >
                    {card.step}
                  </span>
                  <span className="font-bold text-sm">{card.title}</span>
                </div>
                <Icon size={18} className={isActive ? 'text-green-100' : 'text-green-600'} />
              </div>
              <p className={`text-xs leading-snug ${isActive ? 'text-green-50' : 'text-slate-500'}`}>
                {card.subtitle}
              </p>
              {card.badge && (
                <div
                  className={`text-[11px] font-semibold pt-1 flex items-center justify-between ${
                    isActive ? 'text-green-100' : 'text-slate-600'
                  }`}
                >
                  <span>{card.badge}</span>
                  <ChevronRight size={14} />
                </div>
              )}
            </button>
          )
        })}
      </div>

      {/* Sub-navigation for Operation 1: Origin Stock */}
      {activeOperation === 'origin' && (
        <div className="bg-white rounded-xl border border-slate-200 p-3 shadow-xs space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setActiveTab('balances')}
                className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold transition cursor-pointer ${
                  activeTab === 'balances'
                    ? 'bg-green-600 text-white shadow-xs'
                    : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                }`}
              >
                <Layers size={14} />
                <span>Raw Egg Stock</span>
              </button>
              {canReceive && (
                <button
                  type="button"
                  onClick={() => setActiveTab('receive')}
                  className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold transition cursor-pointer ${
                    activeTab === 'receive'
                      ? 'bg-green-600 text-white shadow-xs'
                      : 'bg-emerald-50 text-emerald-800 border border-emerald-200 hover:bg-emerald-100'
                  }`}
                >
                  <PackagePlus size={14} />
                  <span>Receive Raw Stock</span>
                </button>
              )}
              <button
                type="button"
                onClick={() => setActiveTab('history')}
                className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold transition cursor-pointer ${
                  activeTab === 'history'
                    ? 'bg-slate-800 text-white'
                    : 'bg-slate-50 text-slate-600 border border-slate-200 hover:bg-slate-100'
                }`}
              >
                <History size={14} />
                <span>Raw Receipt History</span>
              </button>
            </div>

            <button
              type="button"
              onClick={() => setShowOriginSettings((prev) => !prev)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-600 bg-slate-50 border border-slate-200 hover:bg-slate-100 cursor-pointer"
            >
              <Settings2 size={14} />
              <span>{showOriginSettings ? 'Hide Setup & Adjustments' : 'Setup & Adjustments'}</span>
            </button>
          </div>

          {(showOriginSettings ||
            ['countries', 'suppliers', 'brands', 'grades', 'units', 'adjustments'].includes(activeTab)) && (
            <div className="flex flex-wrap gap-1.5 pt-2 border-t border-slate-100">
              {[
                { id: 'countries', label: 'Country of Origin' },
                { id: 'suppliers', label: 'Suppliers' },
                { id: 'brands', label: 'Labels' },
                { id: 'grades', label: 'Egg Grades' },
                { id: 'units', label: 'Packaging Units' },
                { id: 'adjustments', label: 'Adjustments' },
              ].map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                    activeTab === tab.id
                      ? 'bg-slate-800 text-white'
                      : 'bg-slate-50 text-slate-600 border border-slate-200 hover:bg-slate-100'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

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
                  Finished Stock (Sales Warehouse)
                </span>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700">
                  Catalogue Products
                </span>
              </div>
              <p className="text-2xl font-black text-slate-900 mt-2">
                {balances.reduce((acc, b) => acc + (b.balance_eggs || 0), 0).toLocaleString()}{' '}
                <span className="text-xs font-normal text-slate-500">eggs</span>
              </p>
              <p className="text-xs text-slate-500 mt-1">
                {balances.filter((b) => (b.balance_eggs || 0) > 0).length} active product SKU(s) available for van dispatch
              </p>
            </div>

            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Raw Egg Stock Inventory
                </span>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-blue-50 text-blue-700">
                  Supplier Batches
                </span>
              </div>
              <p className="text-2xl font-black text-slate-900 mt-2">
                {(originOverview?.summary?.total_current_eggs || 0).toLocaleString()}{' '}
                <span className="text-xs font-normal text-slate-500">eggs remaining</span>
              </p>
              <div className="flex items-center justify-between mt-1">
                <p className="text-xs text-slate-500">
                  {originOverview?.activeCountries ?? 0} countries &middot; {originOverview?.activeSuppliers ?? 0} suppliers &middot; Consumed: {(originOverview?.summary?.total_consumed_eggs || 0).toLocaleString()} eggs
                </p>
                <button
                  type="button"
                  onClick={() => setActiveTab('balances')}
                  className="text-xs font-semibold text-green-700 hover:underline cursor-pointer"
                >
                  View Raw Stock &rarr;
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

                {/* Traceable Production / Origin Batch Breakdown Table */}
                {item.batches?.length > 0 && (
                  <div className="mt-4 pt-4 border-t border-slate-100/80">
                    <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                      <Layers size={13} />
                      Separate Batch Traceability (Origin &amp; Supplier Preserved)
                    </p>
                    <div className="overflow-x-auto rounded-lg border border-slate-200/80">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-slate-50 text-[11px] font-semibold text-slate-500 uppercase">
                          <tr>
                            <th className="px-3 py-2">Production / Batch</th>
                            <th className="px-3 py-2">Country of Origin</th>
                            <th className="px-3 py-2">Source Supplier</th>
                            <th className="px-3 py-2 text-right">Qty Available</th>
                            <th className="px-3 py-2 text-right">Egg Equivalent</th>
                            <th className="px-3 py-2 text-right">Action</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 bg-white">
                          {item.batches.map((b, idx) => {
                            const epu = b.eggs_per_pack || item.eggs_per_pack || 1
                            const packs = Math.floor((b.balance_eggs || 0) / epu)
                            return (
                              <tr key={b.batch_id || `legacy-${idx}`} className="hover:bg-slate-50">
                                <td className="px-3 py-2">
                                  <span className="font-mono font-bold text-slate-800">{b.production_number || b.batch_number}</span>
                                  {b.is_legacy && (
                                    <span className="ml-1.5 px-1.5 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-800 text-[10px] font-semibold">
                                      Legacy Unbatched
                                    </span>
                                  )}
                                  {b.raw_batch_reference && (
                                    <div className="text-[10px] text-slate-400">Raw Ref: {b.raw_batch_reference}</div>
                                  )}
                                </td>
                                <td className="px-3 py-2 font-medium text-slate-700">
                                  {b.country_of_origin_name || (b.is_legacy ? 'Legacy Unassigned' : '—')}
                                </td>
                                <td className="px-3 py-2 font-medium text-slate-700">
                                  {b.origin_supplier_name || (b.is_legacy ? 'Legacy Stock' : '—')}
                                </td>
                                <td className="px-3 py-2 text-right font-semibold text-slate-900">
                                  {packs.toLocaleString()} pack(s) <span className="text-[10px] text-slate-400">({epu} eggs)</span>
                                </td>
                                <td className="px-3 py-2 text-right font-bold text-green-700">
                                  {Number(b.balance_eggs || 0).toLocaleString()} eggs
                                </td>
                                <td className="px-3 py-2 text-right space-x-2">
                                  {canReceive && b.balance_eggs > 0 && b.batch_id && (
                                    <button
                                      type="button"
                                      onClick={() => handleOpenTransferModal(item, b.batch_id)}
                                      className="text-blue-700 hover:underline font-semibold text-[11px] cursor-pointer"
                                    >
                                      Issue to Van
                                    </button>
                                  )}
                                  {canAdjust && b.batch_id && (
                                    <button
                                      type="button"
                                      onClick={() => handleOpenReconModal(item, b)}
                                      className="text-purple-700 hover:underline font-semibold text-[11px] cursor-pointer"
                                    >
                                      Adjust
                                    </button>
                                  )}
                                </td>
                              </tr>
                            )
                          })}
                        </tbody>
                      </table>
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

      {/* PRODUCTION TAB */}
      {activeTab === 'production' && (
        <ProductionPanel
          warehouses={warehouses}
          selectedWarehouseId={selectedWarehouseId}
          preselectedReceiptId={preselectedProductionReceiptId}
          onProductionComplete={() => {
            setPreselectedProductionReceiptId('')
            loadBalances()
          }}
        />
      )}

      {/* VAN ALLOCATION TAB (Inline Warehouse -> Salesman Van) */}
      {activeTab === 'van_allocation' && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200 bg-slate-50/70 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Truck size={18} className="text-green-600" />
                Issue Finished Stock to Van
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Select a salesman van, choose a finished product and batch, check available stock, and confirm transfer.
              </p>
            </div>
            <Link
              to="/salesman-stock"
              className="text-xs font-semibold text-green-700 hover:underline self-start sm:self-auto"
            >
              View Van Balances &rarr;
            </Link>
          </div>

          {!canReceive ? (
            <div className="p-8 text-center text-slate-600 text-sm">
              Van allocation is restricted to OWNER, MANAGER, and WAREHOUSE roles.
            </div>
          ) : (
            <form onSubmit={handleTransferSubmit} className="p-6 space-y-5">
              {transferModalError && (
                <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs flex items-center gap-2">
                  <AlertCircle size={16} className="shrink-0" />
                  <span>{transferModalError}</span>
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    1. Select Salesman / Van *
                  </label>
                  <SearchableSelect
                    value={transferForm.salesman_id}
                    onChange={(val) => setTransferForm({ ...transferForm, salesman_id: val })}
                    options={salesmen}
                    getOptionValue={(s) => String(s.id)}
                    getOptionLabel={(s) => s.full_name}
                    getOptionSubtext={(s) => s.username || s.phone || 'Salesman Van'}
                    getSearchText={(s) => `${s.full_name || ''} ${s.username || ''} ${s.phone || ''}`}
                    placeholder="Search & select salesman van..."
                    searchPlaceholder="Search salesman name..."
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    2. Source Warehouse *
                  </label>
                  <select
                    value={transferForm.warehouse_id}
                    onChange={(e) =>
                      setTransferForm({ ...transferForm, warehouse_id: e.target.value, batch_id: '' })
                    }
                    required
                    className="w-full px-3 py-2.5 bg-white border border-slate-300 rounded-lg text-sm text-slate-800"
                  >
                    {warehouses.map((wh) => (
                      <option key={wh.id} value={wh.id}>
                        {wh.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    3. Finished Product *
                  </label>
                  <SearchableSelect
                    value={transferForm.product_id}
                    onChange={(val) =>
                      setTransferForm({ ...transferForm, product_id: val, batch_id: '' })
                    }
                    options={products}
                    getOptionValue={(p) => p.id}
                    getOptionLabel={(p) => `${p.name} (${p.product_code})`}
                    getOptionSubtext={(p) => {
                      const bal = balances.find((b) => b.product_id === p.id)
                      return bal
                        ? `Available: ${bal.balance_eggs.toLocaleString()} eggs (${bal.cartons} cartons / ${bal.trays} trays)`
                        : 'No stock in selected warehouse'
                    }}
                    getSearchText={(p) => `${p.name || ''} ${p.product_code || ''}`}
                    placeholder="Search & select finished product..."
                    searchPlaceholder="Search product name or code..."
                  />
                </div>

                {transferAvailableBatches.length > 0 && (
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      4. Source Production Batch {transferAvailableBatches.some((b) => !b.is_legacy) ? '*' : '(Legacy Optional)'}
                    </label>
                    <select
                      required={transferAvailableBatches.some((b) => !b.is_legacy)}
                      value={transferForm.batch_id}
                      onChange={(e) => setTransferForm({ ...transferForm, batch_id: e.target.value })}
                      className="w-full px-3 py-2.5 bg-white border border-slate-300 rounded-lg text-sm text-slate-800"
                    >
                      <option value="">
                        {transferAvailableBatches.some((b) => !b.is_legacy)
                          ? 'Select Exact Production / Supplier Batch...'
                          : 'Legacy Unbatched Pool'}
                      </option>
                      {transferAvailableBatches
                        .filter((b) => b.batch_id)
                        .map((b) => (
                          <option key={b.batch_id} value={b.batch_id}>
                            {b.production_number || b.batch_number} — {b.origin_supplier_name || 'Supplier'} ({b.country_of_origin_name || 'Origin'}) — {b.balance_eggs.toLocaleString()} eggs
                          </option>
                        ))}
                    </select>
                  </div>
                )}
              </div>

              {/* Live Available Stock Card */}
              <div className="p-4 bg-slate-50 border border-slate-200 rounded-xl flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <span className="text-xs font-semibold text-slate-600 uppercase tracking-wide">
                    Available in Source Warehouse
                  </span>
                  <p className="text-[11px] text-slate-500 mt-0.5">
                    Verified live balance before confirming van issue
                  </p>
                </div>
                <div className="text-left sm:text-right">
                  {transferCheckingStock ? (
                    <Loader2 size={16} className="animate-spin text-green-600 inline" />
                  ) : transferAvailableEggs !== null ? (
                    <div>
                      <span className="text-lg font-black text-slate-900">
                        {transferAvailableEggs.toLocaleString()} eggs
                      </span>
                      <div className="text-xs text-slate-600 font-medium">
                        {transferPackEggs ? (
                          <>
                            {Math.floor(transferAvailableEggs / transferPackEggs).toLocaleString()} packs (
                            {transferPackEggs} eggs/pack) &middot;{' '}
                          </>
                        ) : null}
                        {Math.floor(transferAvailableEggs / transferCartonEggs).toLocaleString()} cartons &middot;{' '}
                        {Math.floor(transferAvailableEggs / transferTrayEggs).toLocaleString()} trays
                      </div>
                    </div>
                  ) : (
                    <span className="text-sm text-slate-400">Select a product to check stock</span>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Packaging Unit *</label>
                  <select
                    value={transferForm.packaging_unit_id}
                    onChange={(e) => setTransferForm({ ...transferForm, packaging_unit_id: e.target.value })}
                    required
                    className="w-full px-3 py-2.5 bg-white border border-slate-300 rounded-lg text-sm text-slate-800"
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
                    className="w-full px-3 py-2.5 bg-white border border-slate-300 rounded-lg text-sm font-semibold text-slate-900"
                  />
                </div>
              </div>

              {transferBaseEggs > 0 && (
                <div
                  className={`p-3.5 rounded-xl text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-1 border ${
                    transferAvailableEggs !== null && transferBaseEggs > transferAvailableEggs
                      ? 'bg-red-50 text-red-800 border-red-200'
                      : 'bg-emerald-50 text-emerald-800 border-emerald-200'
                  }`}
                >
                  <span className="font-semibold">
                    {transferAvailableEggs !== null && transferBaseEggs > transferAvailableEggs
                      ? 'Insufficient Stock — Quantity exceeds available warehouse balance:'
                      : 'Total Converted Quantity to Issue:'}
                  </span>
                  <span className="font-bold text-sm">
                    {transferBaseEggs.toLocaleString()} eggs (
                    {transferPackEggs
                      ? `${(transferBaseEggs / transferPackEggs).toFixed(2).replace(/\.00$/, '')} packs · `
                      : ''}
                    {Math.floor(transferBaseEggs / transferTrayEggs).toLocaleString()} trays /{' '}
                    {(transferBaseEggs / transferCartonEggs).toFixed(2).replace(/\.00$/, '')} cartons)
                  </span>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Transfer Date *</label>
                  <input
                    type="date"
                    required
                    value={transferForm.transfer_date}
                    onChange={(e) => setTransferForm({ ...transferForm, transfer_date: e.target.value })}
                    className="w-full px-3 py-2 bg-white border border-slate-300 rounded-lg text-sm text-slate-800"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Dispatch Reference</label>
                  <input
                    type="text"
                    value={transferForm.reference_number}
                    onChange={(e) => setTransferForm({ ...transferForm, reference_number: e.target.value })}
                    className="w-full px-3 py-2 bg-white border border-slate-300 rounded-lg text-sm text-slate-800"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Notes (Optional)</label>
                  <input
                    type="text"
                    placeholder="Driver or route notes..."
                    value={transferForm.notes}
                    onChange={(e) => setTransferForm({ ...transferForm, notes: e.target.value })}
                    className="w-full px-3 py-2 bg-white border border-slate-300 rounded-lg text-sm text-slate-800"
                  />
                </div>
              </div>

              <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setActiveTab('overview')}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer"
                >
                  Back to Sales Warehouse
                </button>
                <button
                  type="submit"
                  disabled={
                    transferSubmitting ||
                    transferBaseEggs <= 0 ||
                    (transferAvailableEggs !== null && transferBaseEggs > transferAvailableEggs)
                  }
                  className="inline-flex items-center gap-1.5 px-5 py-2.5 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg shadow-sm disabled:opacity-50 cursor-pointer"
                >
                  {transferSubmitting ? <Loader2 size={14} className="animate-spin" /> : <ArrowLeftRight size={14} />}
                  {transferSubmitting ? 'Issuing Stock...' : 'Confirm Van Allocation'}
                </button>
              </div>
            </form>
          )}
        </div>
      )}

      {/* ORIGIN STOCK TABS (receive, balances, history, countries, suppliers, brands, grades, units, adjustments) */}
      <div className={activeTab === 'overview' || activeTab === 'production' || activeTab === 'van_allocation' ? 'hidden' : ''}>
        <OriginStockPanel
          activeTab={activeTab}
          setActiveTab={setActiveTab}
          warehouses={warehouses}
          onOpenSalesAdjust={handleOpenAdjustModal}
          onSummaryLoaded={handleOriginSummaryLoaded}
          onStartProductionFromBatch={(rb) => {
            setPreselectedProductionReceiptId(rb.receipt_id || rb.id)
            setActiveTab('production')
          }}
          onOriginDataChanged={loadBalances}
        />
      </div>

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

    </div>
  )
}
