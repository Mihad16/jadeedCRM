/**
 * Salesman Stock Allocation & Mobile Van Inventory Page for Jadeed Al Jazeera CRM — Day 4.
 *
 * Implements:
 *  - Individual salesman on-hand stock inspection
 *  - Product-wise balances with tray and carton conversions
 *  - Stock issue/transfer workflow modal (Warehouse -> Salesman van)
 *  - Unsold stock return initiation modal
 *  - Mobile van movement history log
 */
import { useState, useEffect, useCallback } from 'react'
import { inventoryApi } from '../api/inventory'
import { productApi } from '../api/products'
import { authApi } from '../api/auth'
import { useAuth } from '../context/AuthContext'
import { SearchableSelect } from '../components/common/SearchableSelect'
import {
  Truck,
  Package,
  RotateCcw,
  Loader2,
  AlertCircle,
  CheckCircle,
  X,
  ArrowLeftRight,
  User,
  History,
  ShieldCheck,
} from 'lucide-react'

export default function SalesmanInventoryPage() {
  const { user, isSalesman, isOwner, isManager, isWarehouse } = useAuth()
  const canIssue = isOwner || isManager || isWarehouse

  const [salesmen, setSalesmen] = useState([])
  const [selectedSalesmanId, setSelectedSalesmanId] = useState('')
  const [allVanRows, setAllVanRows] = useState([])
  const [balances, setBalances] = useState([])
  const [movements, setMovements] = useState([])
  const [products, setProducts] = useState([])
  const [warehouses, setWarehouses] = useState([])
  const [packagingUnits, setPackagingUnits] = useState([])

  const [loading, setLoading] = useState(true)
  const [activeTab, setActiveTab] = useState('BALANCES') // 'BALANCES' | 'HISTORY'
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Transfer / Issue Modal State
  const [isIssueModalOpen, setIsIssueModalOpen] = useState(false)
  const [issueSubmitting, setIssueSubmitting] = useState(false)
  const [availableStockInSource, setAvailableStockInSource] = useState(null)
  const [availableBatchesInSource, setAvailableBatchesInSource] = useState([])
  const [checkingStock, setCheckingStock] = useState(false)
  const [issueForm, setIssueForm] = useState({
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

  // Return Request Modal State
  const [isReturnModalOpen, setIsReturnModalOpen] = useState(false)
  const [returnSubmitting, setReturnSubmitting] = useState(false)
  const [returnForm, setReturnForm] = useState({
    warehouse_id: '',
    product_id: '',
    quantity: '',
    packaging_unit_id: '',
    reason: '',
  })

  // Load dependencies
  const loadDependencies = useCallback(async () => {
    try {
      const [whList, prodList, unitList] = await Promise.all([
        inventoryApi.getWarehouses({ is_active: true }),
        productApi.getProducts({ is_active: true }),
        productApi.getPackagingUnits(),
      ])
      setWarehouses(whList)
      setProducts(prodList)
      setPackagingUnits(unitList)

      if (isSalesman) {
        setSelectedSalesmanId(String(user.id))
      } else {
        const usersResp = await authApi.listUsers()
        const salesStaff = (usersResp.results || usersResp).filter((u) => u.role === 'SALESMAN' && u.is_active)
        setSalesmen(salesStaff)
        if (salesStaff.length > 0) {
          setSelectedSalesmanId((prev) => prev || String(salesStaff[0].id))
        }
      }
    } catch (err) {
      setErrorMessage(
        err.response?.data?.detail ||
        err.message ||
        'Failed to load initial salesman distribution dependencies.'
      )
    }
  }, [isSalesman, user])

  // Load stock balances for the selected salesman
  const loadSalesmanData = useCallback(async () => {
    if (!selectedSalesmanId && !isSalesman) return
    setLoading(true)
    setErrorMessage('')
    try {
      const targetId = isSalesman ? user.id : selectedSalesmanId
      const [balData, movData, allVansData] = await Promise.all([
        inventoryApi.getSalesmanBalances({ salesman_id: targetId }),
        inventoryApi.getMovements({ salesman: targetId }),
        isSalesman ? Promise.resolve([]) : inventoryApi.getSalesmanBalances().catch(() => []),
      ])
      setBalances(balData)
      setMovements(movData.results || movData)
      if (!isSalesman) setAllVanRows(Array.isArray(allVansData) ? allVansData : [])
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load salesman stock balances.')
    } finally {
      setLoading(false)
    }
  }, [isSalesman, user, selectedSalesmanId])

  useEffect(() => {
    loadDependencies()
  }, [loadDependencies])

  useEffect(() => {
    if (selectedSalesmanId || isSalesman) {
      loadSalesmanData()
    }
  }, [selectedSalesmanId, isSalesman, loadSalesmanData])

  // Check available warehouse stock whenever warehouse, product, or batch changes in Issue Modal
  useEffect(() => {
    const checkStock = async () => {
      if (!isIssueModalOpen || !issueForm.warehouse_id || !issueForm.product_id) {
        setAvailableStockInSource(null)
        setAvailableBatchesInSource([])
        return
      }
      setCheckingStock(true)
      try {
        const whBalances = await inventoryApi.getWarehouseBalances({
          warehouse_id: issueForm.warehouse_id,
          product_id: issueForm.product_id,
        })
        const match = whBalances.find((b) => b.product_id === issueForm.product_id)
        const batches = match?.batches || []
        setAvailableBatchesInSource(batches)
        if (issueForm.batch_id) {
          const bMatch = batches.find((bt) => bt.batch_id === issueForm.batch_id)
          setAvailableStockInSource(bMatch ? bMatch.balance_eggs : 0)
        } else {
          setAvailableStockInSource(match ? match.balance_eggs : 0)
        }
      } catch {
        setAvailableStockInSource(null)
        setAvailableBatchesInSource([])
      } finally {
        setCheckingStock(false)
      }
    }
    checkStock()
  }, [isIssueModalOpen, issueForm.warehouse_id, issueForm.product_id, issueForm.batch_id])

  // Live conversion for issue form
  const selectedUnitForIssue = packagingUnits.find((u) => u.id === issueForm.packaging_unit_id)
  const issueBaseEggs =
    issueForm.quantity && Number(issueForm.quantity) > 0
      ? Number(issueForm.quantity) * (selectedUnitForIssue ? selectedUnitForIssue.eggs_per_unit : 1)
      : 0

  const handleOpenIssueModal = () => {
    const ikey =
      typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
        ? crypto.randomUUID()
        : `TRF-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
    setIssueForm({
      salesman_id: selectedSalesmanId || salesmen[0]?.id || '',
      warehouse_id: warehouses[0]?.id || '',
      product_id: products[0]?.id || '',
      batch_id: '',
      quantity: '',
      packaging_unit_id: packagingUnits.find((u) => u.name === 'CARTON')?.id || packagingUnits[0]?.id || '',
      transfer_date: new Date().toISOString().split('T')[0],
      reference_number: `DISPATCH-${new Date().toISOString().slice(2, 10).replace(/-/g, '')}`,
      notes: '',
      idempotency_key: ikey,
    })
    setIsIssueModalOpen(true)
  }

  const handleIssueSubmit = async (e) => {
    e.preventDefault()
    if (availableStockInSource !== null && issueBaseEggs > availableStockInSource) {
      setErrorMessage(`Cannot transfer ${issueBaseEggs} eggs. Only ${availableStockInSource} eggs available in source warehouse.`)
      return
    }

    setIssueSubmitting(true)
    setErrorMessage('')
    setSuccessMessage('')
    try {
      const result = await inventoryApi.issueStock({
        ...issueForm,
        batch_id: issueForm.batch_id || null,
      })
      const whEggs = result.warehouse_balance?.balance_eggs
      const vanEggs = result.van_balance?.balance_eggs
      if (whEggs !== undefined && vanEggs !== undefined) {
        setSuccessMessage(
          `Transferred ${result.quantity} ${result.packaging_unit_name || 'units'} (${result.base_quantity.toLocaleString()} eggs) to ${result.van_balance.salesman_name}. ` +
            `Updated Warehouse (${result.warehouse_balance.warehouse_name}): ${whEggs.toLocaleString()} eggs (${result.warehouse_balance.cartons} cartons) | ` +
            `Updated Van Balance: ${vanEggs.toLocaleString()} eggs (${result.van_balance.cartons} cartons).`
        )
      } else {
        setSuccessMessage('Egg stock successfully transferred to salesman van.')
      }
      setIsIssueModalOpen(false)
      if (String(issueForm.salesman_id) !== String(selectedSalesmanId)) {
        setSelectedSalesmanId(String(issueForm.salesman_id))
      } else {
        await loadSalesmanData()
      }
    } catch (err) {
      const detail = err.response?.data
      if (typeof detail === 'object') {
        const firstError = Object.values(detail)[0]
        setErrorMessage(Array.isArray(firstError) ? firstError[0] : String(firstError))
      } else {
        setErrorMessage('Failed to transfer stock to salesman.')
      }
    } finally {
      setIssueSubmitting(false)
    }
  }

  const handleOpenReturnModal = () => {
    setReturnForm({
      warehouse_id: warehouses[0]?.id || '',
      product_id: balances[0]?.product_id || products[0]?.id || '',
      quantity: '',
      packaging_unit_id: packagingUnits.find((u) => u.name === 'CARTON')?.id || packagingUnits[0]?.id || '',
      reason: '',
    })
    setIsReturnModalOpen(true)
  }

  const handleReturnSubmit = async (e) => {
    e.preventDefault()
    setReturnSubmitting(true)
    setErrorMessage('')
    setSuccessMessage('')
    try {
      const payload = {
        ...returnForm,
        salesman_id: isSalesman ? user.id : selectedSalesmanId,
      }
      await inventoryApi.createReturnRequest(payload)
      setSuccessMessage('Return request submitted. Unsold stock will return to warehouse once confirmed by staff.')
      setIsReturnModalOpen(false)
      loadSalesmanData()
    } catch (err) {
      const detail = err.response?.data
      if (typeof detail === 'object') {
        const firstError = Object.values(detail)[0]
        setErrorMessage(Array.isArray(firstError) ? firstError[0] : String(firstError))
      } else {
        setErrorMessage('Failed to submit return request.')
      }
    } finally {
      setReturnSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2.5">
            <Truck className="text-green-600" size={28} />
            Salesman Van Inventory
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Mobile van stock tracking, vehicle stock allocation, and unsold return management.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleOpenReturnModal}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 shadow-sm transition-colors"
          >
            <RotateCcw size={14} />
            Return Unsold Stock
          </button>

          {canIssue && (
            <button
              onClick={handleOpenIssueModal}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg shadow-sm transition-colors"
            >
              <ArrowLeftRight size={15} />
              Issue Stock to Van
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

      {/* Van-wise Total Stock Overview Cards (Owner / Manager / Warehouse) */}
      {!isSalesman && salesmen.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {salesmen.map((s) => {
            const vanRows = allVanRows.filter((r) => String(r.salesman_id) === String(s.id) && Number(r.balance_eggs) > 0)
            const totalEggs = vanRows.reduce((acc, r) => acc + Number(r.balance_eggs || 0), 0)
            const isSelected = String(selectedSalesmanId) === String(s.id)
            return (
              <button
                key={s.id}
                type="button"
                onClick={() => setSelectedSalesmanId(String(s.id))}
                className={`text-left p-3.5 rounded-xl border transition cursor-pointer ${
                  isSelected
                    ? 'bg-green-50 border-green-500 ring-2 ring-green-500/20'
                    : 'bg-white border-slate-200 hover:border-slate-300'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-slate-800 truncate">{s.full_name}</span>
                  <Truck size={14} className={isSelected ? 'text-green-600' : 'text-slate-400'} />
                </div>
                <div className="text-lg font-black text-slate-900 mt-1">
                  {totalEggs.toLocaleString()} <span className="text-xs font-normal text-slate-500">eggs</span>
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">
                  {vanRows.length} active product{vanRows.length === 1 ? '' : 's'}
                </div>
              </button>
            )
          })}
        </div>
      )}

      {/* Top Filter / Salesman Selector Bar */}
      <div className="bg-white rounded-xl border border-slate-100 p-4 shadow-sm flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-3 w-full sm:w-auto">
          <User size={18} className="text-slate-400" />
          <span className="text-xs font-semibold text-slate-600 uppercase tracking-wide">
            {isSalesman ? 'My Van Profile:' : 'Select Salesman:'}
          </span>
          {isSalesman ? (
            <span className="text-sm font-bold text-slate-800 bg-slate-100 px-3 py-1.5 rounded-lg">
              {user.full_name} ({user.email})
            </span>
          ) : (
            <div className="w-full sm:w-72">
              <SearchableSelect
                value={selectedSalesmanId}
                onChange={(val) => setSelectedSalesmanId(val)}
                options={salesmen}
                getOptionValue={(s) => String(s.id)}
                getOptionLabel={(s) => {
                  const vanEggs = allVanRows
                    .filter((r) => String(r.salesman_id) === String(s.id))
                    .reduce((acc, r) => acc + Number(r.balance_eggs || 0), 0)
                  return `${s.full_name} — ${vanEggs.toLocaleString()} eggs`
                }}
                getOptionSubtext={(s) => s.email}
                placeholder="Search & select van / salesman..."
              />
            </div>
          )}
        </div>

        {/* View Switcher: Balances vs History */}
        <div className="flex items-center bg-slate-100 p-1 rounded-lg text-xs font-semibold">
          <button
            onClick={() => setActiveTab('BALANCES')}
            className={`px-3 py-1.5 rounded-md transition-all ${
              activeTab === 'BALANCES' ? 'bg-white text-slate-800 shadow-xs' : 'text-slate-500 hover:text-slate-700'
            }`}
          >
            On-Hand Van Stock
          </button>
          <button
            onClick={() => setActiveTab('HISTORY')}
            className={`px-3 py-1.5 rounded-md transition-all ${
              activeTab === 'HISTORY' ? 'bg-white text-slate-800 shadow-xs' : 'text-slate-500 hover:text-slate-700'
            }`}
          >
            Van Movement Log ({movements.length})
          </button>
        </div>
      </div>

      {/* Main Tab Content */}
      {activeTab === 'BALANCES' ? (
        <div className="bg-white rounded-xl border border-slate-100 shadow-sm overflow-hidden">
          {loading ? (
            <div className="p-12 text-center text-slate-400">
              <Loader2 size={32} className="animate-spin mx-auto text-green-600 mb-2" />
              <p className="text-sm">Calculating van stock balances…</p>
            </div>
          ) : balances.length === 0 ? (
            <div className="p-12 text-center text-slate-400">
              <Package size={40} className="mx-auto text-slate-300 mb-2" />
              <p className="text-sm font-medium text-slate-600">No egg stock currently on this salesman van.</p>
              <p className="text-xs text-slate-400 mt-1">Issue stock from a warehouse depot to populate van inventory.</p>
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {balances.map((item) => (
                <div key={item.product_id} className="p-5 hover:bg-slate-50/50 transition-colors space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="flex items-center gap-2">
                        <h4 className="text-base font-bold text-slate-800">{item.product_name}</h4>
                        <span className="text-xs font-mono text-slate-400 px-2 py-0.5 bg-slate-100 rounded">
                          {item.product_code}
                        </span>
                      </div>
                      <p className="text-xs text-slate-500 mt-1">
                        {item.egg_type_display} • Grade: {item.size_display}
                        {item.eggs_per_piece && item.pieces_per_carton
                          ? ` • Pack: ${item.eggs_per_piece} eggs/pc × ${item.pieces_per_carton} pcs/ctn = ${item.eggs_per_carton} eggs/ctn`
                          : ''}
                      </p>
                    </div>

                    <div className="text-right">
                      <div className="flex items-center justify-end gap-2">
                        <span className="px-2 py-0.5 rounded bg-emerald-50 border border-emerald-200 text-[10px] font-bold text-emerald-800 uppercase">
                          Saleable Stock
                        </span>
                        <div className="text-xl font-black text-slate-900">
                          {Number(item.balance_eggs || 0).toLocaleString()}{' '}
                          <span className="text-xs font-semibold text-slate-500">eggs</span>
                        </div>
                      </div>
                      <div className="text-xs text-emerald-700 font-semibold mt-0.5">
                        Equivalent:{' '}
                        {Number(item.pieces ?? item.trays ?? 0).toLocaleString()} pieces
                        {item.remaining_stock?.remainder_eggs > 0
                          ? ` + ${item.remaining_stock.remainder_eggs} eggs`
                          : ''}
                      </div>
                      <div className="text-[11px] text-slate-500 mt-0.5">
                        Carton equivalent:{' '}
                        {item.remaining_stock?.cartons_decimal ?? item.cartons_decimal ?? item.cartons} cartons
                        {item.cartons > 0 &&
                        (item.remaining_stock?.remainder_pieces > 0 || item.remaining_stock?.remainder_eggs > 0)
                          ? ` (${item.cartons} ctn + ${item.remaining_stock.remainder_pieces} pcs${
                              item.remaining_stock.remainder_eggs > 0
                                ? ` + ${item.remaining_stock.remainder_eggs} eggs`
                                : ''
                            })`
                          : ''}
                      </div>
                    </div>
                  </div>

                  {/* Salesman Stock Dashboard: Opening / Received / Sold / Returned / Damaged / Saleable Balance */}
                  {item.remaining_stock && (
                    <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2 text-xs">
                      {[
                        { label: 'Opening', data: item.opening_stock, cls: 'bg-slate-50 border-slate-200 text-slate-800' },
                        { label: 'From Production', data: item.received_from_production, cls: 'bg-emerald-50 border-emerald-200 text-emerald-900' },
                        { label: 'Extra Received', data: item.additional_received, cls: 'bg-blue-50 border-blue-200 text-blue-900' },
                        { label: 'Sold', data: item.sold_stock, cls: 'bg-indigo-50 border-indigo-200 text-indigo-900' },
                        { label: 'Good Returns', data: item.good_returns, cls: 'bg-teal-50 border-teal-200 text-teal-900' },
                        { label: 'Damaged (Quarantine)', data: item.damaged_stock, cls: 'bg-red-50 border-red-200 text-red-900' },
                        { label: 'Saleable Balance', data: item.remaining_stock, cls: 'bg-amber-50 border-amber-300 text-amber-950 font-semibold' },
                      ].map((col) => {
                        const d = col.data || { cartons: 0, cartons_decimal: 0, pieces: 0, eggs: 0, remainder_eggs: 0 }
                        const ctnText =
                          d.remainder_pieces > 0 || d.remainder_eggs > 0 ? d.cartons_decimal : d.cartons
                        return (
                          <div key={col.label} className={`rounded-lg border p-2 ${col.cls}`}>
                            <div className="text-[10px] uppercase tracking-wide opacity-75">{col.label}</div>
                            <div className="text-sm font-black mt-0.5">
                              {Number(d.eggs || 0).toLocaleString()} <span className="text-[10px] font-semibold">eggs</span>
                            </div>
                            <div className="text-[11px] opacity-85">
                              {Number(d.pieces || 0).toLocaleString()} pcs
                              {d.remainder_eggs > 0 ? ` + ${d.remainder_eggs}e` : ''} &middot; {ctnText} ctn
                            </div>
                          </div>
                        )
                      })}
                    </div>
                  )}

                  {item.batches?.length > 0 && (
                    <div className="overflow-x-auto rounded-lg border border-slate-200/80">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-slate-50 text-[10px] uppercase font-semibold text-slate-500">
                          <tr>
                            <th className="px-3 py-1.5">Production / Batch</th>
                            <th className="px-3 py-1.5">Country</th>
                            <th className="px-3 py-1.5">Source Supplier</th>
                            <th className="px-3 py-1.5 text-right">Qty / Eggs</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 bg-white">
                          {item.batches.map((b, idx) => {
                            const epu = b.eggs_per_pack || item.eggs_per_pack || 1
                            const packs = Math.floor((b.balance_eggs || 0) / epu)
                            return (
                              <tr key={b.batch_id || `legacy-${idx}`}>
                                <td className="px-3 py-1.5 font-mono font-semibold text-slate-800">
                                  {b.production_number || b.batch_number}
                                  {b.is_legacy && (
                                    <span className="ml-1.5 px-1.5 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200 text-[10px]">
                                      Legacy
                                    </span>
                                  )}
                                </td>
                                <td className="px-3 py-1.5 text-slate-700">
                                  {b.country_of_origin_name || (b.is_legacy ? 'Legacy Unassigned' : '—')}
                                </td>
                                <td className="px-3 py-1.5 text-slate-700">
                                  {b.origin_supplier_name || (b.is_legacy ? 'Legacy Stock' : '—')}
                                </td>
                                <td className="px-3 py-1.5 text-right font-bold text-green-700">
                                  {packs > 0 ? `${packs} pk ` : ''}({Number(b.balance_eggs || 0).toLocaleString()} eggs)
                                </td>
                              </tr>
                            )
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      ) : (
        /* Van Movement History Tab */
        <div className="bg-white rounded-xl border border-slate-100 shadow-sm overflow-hidden">
          {loading ? (
            <div className="p-12 text-center text-slate-400">
              <Loader2 size={32} className="animate-spin mx-auto text-green-600 mb-2" />
              <p className="text-sm">Loading van movements…</p>
            </div>
          ) : movements.length === 0 ? (
            <div className="p-12 text-center text-slate-400">
              <History size={40} className="mx-auto text-slate-300 mb-2" />
              <p className="text-sm font-medium text-slate-600">No stock movements recorded for this van.</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-600">
                <thead className="bg-slate-50/75 text-xs uppercase font-semibold text-slate-500 border-b border-slate-100">
                  <tr>
                    <th className="px-5 py-3.5">Date / Time</th>
                    <th className="px-4 py-3.5">Type</th>
                    <th className="px-4 py-3.5">Product</th>
                    <th className="px-4 py-3.5">Route</th>
                    <th className="px-4 py-3.5 text-right">Quantity</th>
                    <th className="px-4 py-3.5 text-right">Base Eggs</th>
                    <th className="px-4 py-3.5">Reference</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {movements.map((m) => (
                    <tr key={m.id} className="hover:bg-slate-50/50">
                      <td className="px-5 py-3 font-mono text-slate-500 whitespace-nowrap">
                        {new Date(m.created_at).toLocaleString()}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold ${
                            m.movement_type === 'TRANSFER'
                              ? 'bg-blue-50 text-blue-700'
                              : m.movement_type === 'RETURN'
                              ? 'bg-amber-50 text-amber-700'
                              : m.movement_type === 'DAMAGE'
                              ? 'bg-red-50 text-red-700'
                              : 'bg-slate-100 text-slate-700'
                          }`}
                        >
                          {m.movement_type_display}
                        </span>
                      </td>
                      <td className="px-4 py-3 font-medium text-slate-800">
                        <div>{m.product_name}</div>
                        {m.batch_number && (
                          <div className="text-[11px] font-mono text-slate-400">
                            {m.batch_number}
                            {m.origin_supplier_name ? ` • ${m.origin_supplier_name}` : ''}
                            {m.country_of_origin_name ? ` (${m.country_of_origin_name})` : ''}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3 text-slate-500">
                        {m.source_location_name} → {m.destination_location_name}
                      </td>
                      <td className="px-4 py-3 text-right font-medium text-slate-700">
                        {m.quantity} {m.packaging_unit_name}
                      </td>
                      <td className="px-4 py-3 text-right font-bold text-slate-900">
                        {m.base_quantity.toLocaleString()}
                      </td>
                      <td className="px-4 py-3 font-mono text-slate-400">{m.reference_number || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* ------------------------------------------------------------------- */}
      {/* Issue Stock to Salesman Modal */}
      {/* ------------------------------------------------------------------- */}
      {isIssueModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg overflow-hidden animate-in fade-in zoom-in-95 duration-150">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-800">Issue Stock to Salesman Van</h3>
                <p className="text-xs text-slate-400 mt-0.5">Deduct from warehouse and credit to salesman van.</p>
              </div>
              <button
                onClick={() => setIsIssueModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg hover:bg-slate-100"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleIssueSubmit} className="p-5 space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Target Salesman *</label>
                  <select
                    value={issueForm.salesman_id}
                    onChange={(e) => setIssueForm({ ...issueForm, salesman_id: e.target.value })}
                    required
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 font-semibold focus:outline-none focus:ring-2 focus:ring-green-500"
                  >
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
                    value={issueForm.warehouse_id}
                    onChange={(e) => setIssueForm({ ...issueForm, warehouse_id: e.target.value })}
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
                  value={issueForm.product_id}
                  onChange={(e) => setIssueForm({ ...issueForm, product_id: e.target.value, batch_id: '' })}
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

              {availableBatchesInSource.length > 0 && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Warehouse Production Batch {availableBatchesInSource.some((b) => !b.is_legacy) ? '*' : '(Legacy Optional)'}
                  </label>
                  <select
                    required={availableBatchesInSource.some((b) => !b.is_legacy)}
                    value={issueForm.batch_id}
                    onChange={(e) => setIssueForm({ ...issueForm, batch_id: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  >
                    <option value="">
                      {availableBatchesInSource.some((b) => !b.is_legacy)
                        ? 'Select Exact Production / Supplier Batch...'
                        : 'Legacy Unbatched Pool'}
                    </option>
                    {availableBatchesInSource
                      .filter((b) => b.batch_id)
                      .map((b) => (
                        <option key={b.batch_id} value={b.batch_id}>
                          {b.production_number || b.batch_number} — {b.origin_supplier_name || 'Supplier'} ({b.country_of_origin_name || 'Origin'}) — {b.balance_eggs.toLocaleString()} eggs
                        </option>
                      ))}
                  </select>
                </div>
              )}

              {/* Source Stock Availability Check */}
              <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-xs flex items-center justify-between">
                <span className="text-slate-600 font-medium">Available in Source Warehouse:</span>
                <span className="font-bold text-slate-900">
                  {checkingStock ? (
                    <Loader2 size={13} className="animate-spin inline" />
                  ) : availableStockInSource !== null ? (
                    `${availableStockInSource.toLocaleString()} eggs`
                  ) : (
                    '—'
                  )}
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Packaging Unit *</label>
                  <select
                    value={issueForm.packaging_unit_id}
                    onChange={(e) => setIssueForm({ ...issueForm, packaging_unit_id: e.target.value })}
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
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Quantity to Issue *</label>
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={issueForm.quantity}
                    onChange={(e) => setIssueForm({ ...issueForm, quantity: e.target.value })}
                    required
                    placeholder="e.g. 10"
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  />
                </div>
              </div>

              {/* Live Conversion Preview */}
              {issueBaseEggs > 0 && (
                <div
                  className={`p-3 rounded-lg text-xs flex items-center justify-between border ${
                    availableStockInSource !== null && issueBaseEggs > availableStockInSource
                      ? 'bg-red-50 text-red-800 border-red-200'
                      : 'bg-green-50 text-green-800 border-green-200'
                  }`}
                >
                  <span className="font-medium">Total Converted Base Quantity:</span>
                  <span className="font-bold text-sm">{issueBaseEggs.toLocaleString()} Eggs</span>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Transfer Date *</label>
                  <input
                    type="date"
                    required
                    value={issueForm.transfer_date}
                    onChange={(e) => setIssueForm({ ...issueForm, transfer_date: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Dispatch / Delivery Reference</label>
                  <input
                    type="text"
                    value={issueForm.reference_number}
                    onChange={(e) => setIssueForm({ ...issueForm, reference_number: e.target.value })}
                    placeholder="e.g. DISPATCH-VAN-01"
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Notes</label>
                <textarea
                  rows="2"
                  value={issueForm.notes}
                  onChange={(e) => setIssueForm({ ...issueForm, notes: e.target.value })}
                  placeholder="Van allocation details, assigned route..."
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsIssueModalOpen(false)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={issueSubmitting || (availableStockInSource !== null && issueBaseEggs > availableStockInSource)}
                  className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-green-600 hover:bg-green-700 rounded-lg transition-colors shadow-sm disabled:opacity-50"
                >
                  {issueSubmitting ? <Loader2 size={14} className="animate-spin" /> : <ShieldCheck size={14} />}
                  Confirm Stock Allocation
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------------- */}
      {/* Return Unsold Stock Modal */}
      {/* ------------------------------------------------------------------- */}
      {isReturnModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg overflow-hidden animate-in fade-in zoom-in-95 duration-150">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-800">Return Unsold Stock to Warehouse</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Stock increases in warehouse only after confirmation by warehouse staff.
                </p>
              </div>
              <button
                onClick={() => setIsReturnModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg hover:bg-slate-100"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleReturnSubmit} className="p-5 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Return to Warehouse *</label>
                <select
                  value={returnForm.warehouse_id}
                  onChange={(e) => setReturnForm({ ...returnForm, warehouse_id: e.target.value })}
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
                  value={returnForm.product_id}
                  onChange={(e) => setReturnForm({ ...returnForm, product_id: e.target.value })}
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
                    value={returnForm.packaging_unit_id}
                    onChange={(e) => setReturnForm({ ...returnForm, packaging_unit_id: e.target.value })}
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
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Quantity *</label>
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={returnForm.quantity}
                    onChange={(e) => setReturnForm({ ...returnForm, quantity: e.target.value })}
                    required
                    placeholder="e.g. 2"
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Reason for Return *</label>
                <textarea
                  rows="2"
                  value={returnForm.reason}
                  onChange={(e) => setReturnForm({ ...returnForm, reason: e.target.value })}
                  required
                  placeholder="Unsold stock at end of delivery route, customer order cancelled..."
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-green-500"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsReturnModalOpen(false)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={returnSubmitting}
                  className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-amber-600 hover:bg-amber-700 rounded-lg transition-colors shadow-sm disabled:opacity-50"
                >
                  {returnSubmitting ? <Loader2 size={14} className="animate-spin" /> : <RotateCcw size={14} />}
                  Submit Return Request
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
