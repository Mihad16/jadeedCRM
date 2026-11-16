/**
 * Create / Edit Purchase Order Page — Phase 1.
 *
 * Implements:
 *  - Supplier selection with contact and code details
 *  - Destination warehouse depot selection
 *  - Configurable VAT rate (default 5.00% UAE VAT) & overall PO discount
 *  - Multi-product dynamic line items with live packaging unit conversions
 *  - Exact integer minor-unit arithmetic matching backend Decimal ROUND_HALF_UP
 *  - Save as Draft or Direct Submission for Manager/Owner approval
 */
import { useState, useEffect, useCallback, useMemo } from 'react'
import { useNavigate, useParams, Link } from 'react-router-dom'
import { purchaseApi } from '../api/purchases'
import { supplierApi } from '../api/suppliers'
import { inventoryApi } from '../api/inventory'
import { productApi } from '../api/products'
import { useAuth } from '../context/AuthContext'
import { usePWA } from '../context/PWAContext'
import {
  ShoppingBag,
  Plus,
  Trash2,
  ArrowLeft,
  Loader2,
  AlertCircle,
  CheckCircle2,
  Building2,
  Egg,
  Send,
  Save,
} from 'lucide-react'

// Exact decimal-to-integer minor-unit helpers matching backend Decimal ROUND_HALF_UP
function toScaledInt(val, scale = 2) {
  if (val === null || val === undefined || val === '') return 0
  const str = String(val).trim()
  if (!str || isNaN(Number(str))) return 0
  const negative = str.startsWith('-')
  const absStr = negative ? str.slice(1) : str
  const [intPart = '0', fracPart = ''] = absStr.split('.')
  const padded = fracPart.padEnd(scale + 1, '0')
  const mainFrac = padded.slice(0, scale)
  const nextDigit = Number(padded[scale] || '0')
  let scaled = Number(intPart || '0') * 10 ** scale + Number(mainFrac || '0')
  if (nextDigit >= 5) scaled += 1
  return negative ? -scaled : scaled
}

function divRoundHalfUp(num, den) {
  if (den === 0) return 0
  const negative = (num < 0) !== (den < 0)
  const absNum = Math.abs(num)
  const absDen = Math.abs(den)
  const q = Math.floor(absNum / absDen)
  const r = absNum % absDen
  const rounded = r * 2 >= absDen ? q + 1 : q
  return negative ? -rounded : rounded
}

export default function CreatePurchaseOrderPage() {
  const navigate = useNavigate()
  const { id } = useParams()
  const isEditing = Boolean(id)
  const { isSalesman } = useAuth()
  const { isOnline } = usePWA()

  // Master Data
  const [suppliers, setSuppliers] = useState([])
  const [warehouses, setWarehouses] = useState([])
  const [products, setProducts] = useState([])
  const [packagingUnits, setPackagingUnits] = useState([])
  const [productPrices, setProductPrices] = useState([])
  const [pageLoading, setPageLoading] = useState(true)

  // Form State
  const [supplierId, setSupplierId] = useState('')
  const [warehouseId, setWarehouseId] = useState('')
  const [purchaseDate, setPurchaseDate] = useState(new Date().toISOString().split('T')[0])
  const [expectedDeliveryDate, setExpectedDeliveryDate] = useState('')
  const [vatRate, setVatRate] = useState('5.00')
  const [poDiscount, setPoDiscount] = useState('0.00')
  const [notes, setNotes] = useState('')
  const [poNumber, setPoNumber] = useState('')

  // Line items state
  const [items, setItems] = useState([
    {
      productId: '',
      packagingUnitId: '',
      description: '',
      quantity: 1,
      unitPrice: '',
      discount: '0.00',
      vatRate: '5.00',
    },
  ])

  // UI state
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Load master data and existing PO if editing
  const loadInitialData = useCallback(async () => {
    setPageLoading(true)
    setErrorMessage('')
    try {
      const [supData, whData, prodData, pkgData, priceData] = await Promise.all([
        supplierApi.getSuppliers(),
        inventoryApi.getWarehouses(),
        productApi.getProducts(),
        productApi.getPackagingUnits(),
        productApi.getProductPrices().catch(() => []),
      ])

      const sups = Array.isArray(supData) ? supData : supData.results || []
      const whs = Array.isArray(whData) ? whData : whData.results || []
      const prods = Array.isArray(prodData) ? prodData : prodData.results || []
      const pkgs = Array.isArray(pkgData) ? pkgData : pkgData.results || []
      const prices = Array.isArray(priceData) ? priceData : priceData.results || []

      setSuppliers(sups.filter((s) => s.is_active))
      setWarehouses(whs.filter((w) => w.is_active))
      setProducts(prods.filter((p) => p.is_active))
      setPackagingUnits(pkgs.filter((u) => u.is_active))
      setProductPrices(prices)

      // Set defaults for new orders
      if (!isEditing) {
        if (sups.length > 0) setSupplierId((prev) => prev || sups[0].id)
        if (whs.length > 0) setWarehouseId((prev) => prev || whs[0].id)
      } else {
        // Load existing PO
        const existingPo = await purchaseApi.getPurchase(id)
        if (existingPo.status !== 'DRAFT') {
          setErrorMessage(`Cannot edit purchase order in ${existingPo.status} status. Only DRAFT orders are editable.`)
          return
        }
        setPoNumber(existingPo.po_number)
        setSupplierId(existingPo.supplier)
        setWarehouseId(existingPo.warehouse)
        setPurchaseDate(existingPo.purchase_date || '')
        setExpectedDeliveryDate(existingPo.expected_delivery_date || '')
        setVatRate(String(existingPo.vat_rate ?? '5.00'))
        setPoDiscount(String(existingPo.discount || '0.00'))
        setNotes(existingPo.notes || '')

        if (existingPo.items && existingPo.items.length > 0) {
          setItems(
            existingPo.items.map((it) => ({
              productId: it.product,
              packagingUnitId: it.packaging_unit || '',
              description: it.description || '',
              quantity: it.quantity,
              unitPrice: String(it.unit_price),
              discount: String(it.discount || '0.00'),
              vatRate: String(it.vat_rate ?? existingPo.vat_rate ?? '5.00'),
            }))
          )
        }
      }
    } catch (err) {
      console.error('Failed to load initial data:', err)
      setErrorMessage(err.response?.data?.detail || 'Failed to initialize purchase order form.')
    } finally {
      setPageLoading(false)
    }
  }, [id, isEditing])

  useEffect(() => {
    loadInitialData()
  }, [loadInitialData])

  // Selected supplier details
  const selectedSupplier = useMemo(() => {
    return suppliers.find((s) => s.id === supplierId)
  }, [suppliers, supplierId])

  // Handle line item change
  const handleItemChange = (index, field, value) => {
    const updated = [...items]
    updated[index][field] = value

    // When product changes, attempt to pre-populate purchase price from catalog if available
    if (field === 'productId') {
      const matchedPrice = productPrices.find(
        (p) => p.product === value && (updated[index].packagingUnitId ? p.packaging_unit === updated[index].packagingUnitId : true)
      )
      if (matchedPrice && matchedPrice.purchase_price) {
        updated[index].unitPrice = String(matchedPrice.purchase_price)
      }
    }

    // When packaging unit changes
    if (field === 'packagingUnitId') {
      const matchedPrice = productPrices.find(
        (p) => p.product === updated[index].productId && p.packaging_unit === value
      )
      if (matchedPrice && matchedPrice.purchase_price) {
        updated[index].unitPrice = String(matchedPrice.purchase_price)
      }
    }

    setItems(updated)
  }

  // Add line item
  const handleAddItem = () => {
    setItems([
      ...items,
      {
        productId: '',
        packagingUnitId: '',
        description: '',
        quantity: 1,
        unitPrice: '',
        discount: '0.00',
        vatRate: vatRate !== '' ? vatRate : '5.00',
      },
    ])
  }

  // Remove line item
  const handleRemoveItem = (index) => {
    if (items.length <= 1) return
    setItems(items.filter((_, i) => i !== index))
  }

  // Exact minor-unit financial calculations matching backend Decimal ROUND_HALF_UP
  const calculated = useMemo(() => {
    let itemsGrossCents = 0
    let itemsDiscountCents = 0
    let itemsSubtotalCents = 0
    let itemsVatCents = 0
    const lineMeta = []

    const lines = items.map((item) => {
      const qty = Math.max(0, Math.trunc(Number(item.quantity) || 0))
      const priceCents = toScaledInt(item.unitPrice, 2)
      const discCents = toScaledInt(item.discount, 2)
      const effectiveVatStr = item.vatRate !== '' && item.vatRate !== undefined ? item.vatRate : vatRate
      const vatBps = Math.max(0, toScaledInt(effectiveVatStr, 2))

      const grossCents = qty * priceCents
      const subtotalCents = Math.max(0, grossCents - discCents)
      const vatCents = divRoundHalfUp(subtotalCents * vatBps, 10000)
      const totalCents = subtotalCents + vatCents

      const unit = packagingUnits.find((u) => u.id === item.packagingUnitId)
      const baseEggs = qty * (unit ? unit.eggs_per_unit : 1)

      itemsGrossCents += grossCents
      itemsDiscountCents += discCents
      itemsSubtotalCents += subtotalCents
      itemsVatCents += vatCents
      lineMeta.push({ subtotalCents, vatBps })

      return {
        gross: grossCents / 100,
        subtotal: subtotalCents / 100,
        vat: vatCents / 100,
        total: totalCents / 100,
        baseEggs,
      }
    })

    const headerDiscCents = Math.max(0, toScaledInt(poDiscount, 2))
    const taxableSubtotalCents = Math.max(0, itemsSubtotalCents - headerDiscCents)

    // Allocate order-level discount proportionally across items for mixed VAT rates
    let orderVatCents = itemsVatCents
    if (headerDiscCents > 0 && itemsSubtotalCents > 0 && lineMeta.length > 0) {
      let remainingDisc = headerDiscCents
      orderVatCents = 0
      const lastIdx = lineMeta.length - 1
      lineMeta.forEach((meta, idx) => {
        let allocatedDisc
        if (idx === lastIdx) {
          allocatedDisc = remainingDisc
        } else {
          allocatedDisc = divRoundHalfUp(headerDiscCents * meta.subtotalCents, itemsSubtotalCents)
          allocatedDisc = Math.min(allocatedDisc, meta.subtotalCents, remainingDisc)
        }
        remainingDisc -= allocatedDisc
        const taxableLineCents = Math.max(0, meta.subtotalCents - allocatedDisc)
        const lineVatCents = divRoundHalfUp(taxableLineCents * meta.vatBps, 10000)
        orderVatCents += lineVatCents
      })
    }

    const grandTotalCents = taxableSubtotalCents + orderVatCents

    return {
      lines,
      itemsGross: itemsGrossCents / 100,
      itemsDiscount: itemsDiscountCents / 100,
      itemsSubtotal: itemsSubtotalCents / 100,
      headerDisc: headerDiscCents / 100,
      taxableSubtotal: taxableSubtotalCents / 100,
      orderVat: orderVatCents / 100,
      grandTotal: grandTotalCents / 100,
    }
  }, [items, poDiscount, vatRate, packagingUnits])

  // Save or submit
  const handleSave = async (autoSubmit = false) => {
    setErrorMessage('')
    setSuccessMessage('')

    if (!supplierId) {
      setErrorMessage('Please select a supplier.')
      return
    }

    if (!warehouseId) {
      setErrorMessage('Please select a destination warehouse.')
      return
    }

    if (!items || items.length === 0) {
      setErrorMessage('At least one line item is required.')
      return
    }

    for (let i = 0; i < items.length; i++) {
      const item = items[i]
      if (!item.productId) {
        setErrorMessage(`Item #${i + 1} has no product selected.`)
        return
      }
      if (!item.quantity || Number(item.quantity) <= 0) {
        setErrorMessage(`Item #${i + 1} quantity must be greater than zero.`)
        return
      }
      if (item.unitPrice === '' || Number(item.unitPrice) < 0) {
        setErrorMessage(`Item #${i + 1} unit price cannot be negative.`)
        return
      }
    }

    setSubmitting(true)
    try {
      const defaultVat = vatRate !== '' ? vatRate : '5.00'
      const payload = {
        supplier_id: supplierId,
        warehouse_id: warehouseId,
        purchase_date: purchaseDate,
        expected_delivery_date: expectedDeliveryDate || null,
        discount: poDiscount || '0.00',
        vat_rate: defaultVat,
        notes: notes || '',
        items: items.map((it) => ({
          product_id: it.productId,
          packaging_unit_id: it.packagingUnitId || null,
          description: it.description || '',
          quantity: Number(it.quantity),
          unit_price: String(it.unitPrice),
          discount: String(it.discount || '0.00'),
          vat_rate: String(it.vatRate !== '' && it.vatRate !== undefined ? it.vatRate : defaultVat),
        })),
      }

      let poResult
      if (isEditing) {
        poResult = await purchaseApi.updatePurchase(id, payload)
        setSuccessMessage(`Purchase Order ${poResult.po_number} successfully updated.`)
      } else {
        poResult = await purchaseApi.createPurchase(payload)
        setSuccessMessage(`Purchase Order ${poResult.po_number} created as draft.`)
      }

      // If user clicked "Save & Submit", trigger submit action
      if (autoSubmit && poResult && poResult.id) {
        await purchaseApi.submitPurchase(poResult.id)
        setSuccessMessage(`Purchase Order ${poResult.po_number} created and submitted for approval!`)
      }

      setTimeout(() => {
        navigate('/purchases')
      }, 1000)
    } catch (err) {
      console.error('Failed to save purchase order:', err)
      const errData = err.response?.data
      if (errData) {
        if (typeof errData === 'string') {
          setErrorMessage(errData)
        } else if (errData.detail) {
          setErrorMessage(errData.detail)
        } else if (errData.items) {
          setErrorMessage(Array.isArray(errData.items) ? errData.items.join(', ') : String(errData.items))
        } else {
          setErrorMessage(Object.entries(errData).map(([k, v]) => `${k}: ${v}`).join('; '))
        }
      } else {
        setErrorMessage('Failed to save purchase order.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  // Guard for Salesman
  if (isSalesman) {
    return (
      <div className="p-8 text-center max-w-lg mx-auto">
        <AlertCircle size={48} className="mx-auto text-rose-500 mb-4" />
        <h2 className="text-xl font-bold text-slate-900 dark:text-white mb-2">Access Denied</h2>
        <p className="text-slate-600 dark:text-slate-400 mb-4">
          Sales personnel cannot create or edit purchase orders.
        </p>
        <Link to="/" className="text-emerald-600 hover:underline font-medium">
          Return to Dashboard
        </Link>
      </div>
    )
  }

  if (pageLoading) {
    return (
      <div className="p-16 flex flex-col items-center justify-center text-slate-400">
        <Loader2 className="animate-spin mb-3" size={36} />
        <p className="text-sm">Initializing purchase order catalog...</p>
      </div>
    )
  }

  return (
    <div className="max-w-6xl mx-auto space-y-6 pb-12">
      {/* Top Breadcrumb & Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link
            to="/purchases"
            className="p-2 text-slate-500 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors"
          >
            <ArrowLeft size={20} />
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <ShoppingBag className="text-emerald-600" size={26} />
              {isEditing ? `Edit Purchase Order (${poNumber})` : 'New Purchase Order Requisition'}
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Procurement order for poultry farm stock, cartons, or hatchery batches.
            </p>
          </div>
        </div>
      </div>

      {/* Feedback Alerts */}
      {errorMessage && (
        <div className="p-4 bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 rounded-xl text-sm flex items-center gap-2 shadow-sm">
          <AlertCircle size={18} />
          <span>{errorMessage}</span>
        </div>
      )}

      {successMessage && (
        <div className="p-4 bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 rounded-xl text-sm flex items-center gap-2 shadow-sm">
          <CheckCircle2 size={18} />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Main Form Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left 2 Cols: Order Details & Line Items */}
        <div className="lg:col-span-2 space-y-6">
          {/* Header Card: Supplier, Destination, Dates */}
          <div className="bg-white dark:bg-slate-800 p-5 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-4">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white uppercase tracking-wider flex items-center gap-2">
              <Building2 size={16} className="text-emerald-600" />
              Supplier & Depot Destination
            </h2>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {/* Supplier Dropdown */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Supplier / Farm *
                </label>
                <select
                  value={supplierId}
                  onChange={(e) => setSupplierId(e.target.value)}
                  className="w-full py-2 px-3 bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 rounded-lg text-sm text-slate-900 dark:text-white focus:ring-2 focus:ring-emerald-500"
                >
                  <option value="">Select Supplier</option>
                  {suppliers.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.supplier_code})
                    </option>
                  ))}
                </select>
                {selectedSupplier && (
                  <div className="mt-1.5 text-xs text-slate-500 space-y-0.5">
                    {selectedSupplier.contact_person && <p>Contact: {selectedSupplier.contact_person}</p>}
                    {selectedSupplier.phone && <p>Phone: {selectedSupplier.phone}</p>}
                  </div>
                )}
              </div>

              {/* Destination Warehouse */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Destination Warehouse *
                </label>
                <select
                  value={warehouseId}
                  onChange={(e) => setWarehouseId(e.target.value)}
                  className="w-full py-2 px-3 bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 rounded-lg text-sm text-slate-900 dark:text-white focus:ring-2 focus:ring-emerald-500"
                >
                  <option value="">Select Warehouse Depot</option>
                  {warehouses.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name} ({w.location})
                    </option>
                  ))}
                </select>
              </div>

              {/* Purchase Date */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Purchase Date *
                </label>
                <input
                  type="date"
                  value={purchaseDate}
                  onChange={(e) => setPurchaseDate(e.target.value)}
                  className="w-full py-2 px-3 bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 rounded-lg text-sm text-slate-900 dark:text-white"
                />
              </div>

              {/* Expected Delivery Date */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Expected Delivery Date
                </label>
                <input
                  type="date"
                  value={expectedDeliveryDate}
                  onChange={(e) => setExpectedDeliveryDate(e.target.value)}
                  className="w-full py-2 px-3 bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 rounded-lg text-sm text-slate-900 dark:text-white"
                />
              </div>
            </div>
          </div>

          {/* Line Items Card */}
          <div className="bg-white dark:bg-slate-800 p-5 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-slate-900 dark:text-white uppercase tracking-wider flex items-center gap-2">
                <Egg size={16} className="text-emerald-600" />
                Product Line Items ({items.length})
              </h2>
              <button
                type="button"
                onClick={handleAddItem}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-emerald-50 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300 rounded-lg text-xs font-semibold hover:bg-emerald-100 transition-colors"
              >
                <Plus size={14} /> Add Product
              </button>
            </div>

            <div className="space-y-4">
              {items.map((item, index) => {
                const lineCalc = calculated.lines[index] || {}

                return (
                  <div
                    key={index}
                    className="p-4 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-900/40 space-y-3"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">
                        Item #{index + 1}
                      </span>
                      {items.length > 1 && (
                        <button
                          type="button"
                          onClick={() => handleRemoveItem(index)}
                          className="text-rose-500 hover:text-rose-700 p-1 rounded-md"
                          title="Remove item"
                        >
                          <Trash2 size={16} />
                        </button>
                      )}
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
                      {/* Product Selector */}
                      <div className="sm:col-span-5">
                        <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                          Product *
                        </label>
                        <select
                          value={item.productId}
                          onChange={(e) => handleItemChange(index, 'productId', e.target.value)}
                          className="w-full py-2 px-2.5 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-lg text-xs sm:text-sm text-slate-900 dark:text-white"
                        >
                          <option value="">Select Egg Product</option>
                          {products.map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.name} ({p.product_code})
                            </option>
                          ))}
                        </select>
                      </div>

                      {/* Packaging Unit */}
                      <div className="sm:col-span-4">
                        <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                          Packaging Unit
                        </label>
                        <select
                          value={item.packagingUnitId}
                          onChange={(e) => handleItemChange(index, 'packagingUnitId', e.target.value)}
                          className="w-full py-2 px-2.5 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-lg text-xs sm:text-sm text-slate-900 dark:text-white"
                        >
                          <option value="">Piece (Individual Eggs)</option>
                          {packagingUnits.map((u) => (
                            <option key={u.id} value={u.id}>
                              {u.name} ({u.eggs_per_unit} eggs)
                            </option>
                          ))}
                        </select>
                      </div>

                      {/* Quantity */}
                      <div className="sm:col-span-3">
                        <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                          Quantity *
                        </label>
                        <input
                          type="number"
                          min="1"
                          value={item.quantity}
                          onChange={(e) => handleItemChange(index, 'quantity', e.target.value)}
                          className="w-full py-2 px-2.5 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-lg text-xs sm:text-sm text-slate-900 dark:text-white"
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 items-end">
                      {/* Unit Price */}
                      <div className="sm:col-span-3">
                        <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                          Unit Price (AED) *
                        </label>
                        <input
                          type="number"
                          step="0.01"
                          min="0"
                          placeholder="0.00"
                          value={item.unitPrice}
                          onChange={(e) => handleItemChange(index, 'unitPrice', e.target.value)}
                          className="w-full py-2 px-2.5 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-lg text-xs sm:text-sm text-slate-900 dark:text-white font-mono"
                        />
                      </div>

                      {/* Line Discount */}
                      <div className="sm:col-span-2">
                        <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                          Discount (AED)
                        </label>
                        <input
                          type="number"
                          step="0.01"
                          min="0"
                          value={item.discount}
                          onChange={(e) => handleItemChange(index, 'discount', e.target.value)}
                          className="w-full py-2 px-2.5 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-lg text-xs sm:text-sm text-slate-900 dark:text-white font-mono"
                        />
                      </div>

                      {/* Item VAT Rate */}
                      <div className="sm:col-span-2">
                        <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                          VAT (%)
                        </label>
                        <input
                          type="number"
                          step="0.01"
                          min="0"
                          value={item.vatRate}
                          onChange={(e) => handleItemChange(index, 'vatRate', e.target.value)}
                          className="w-full py-2 px-2.5 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-lg text-xs sm:text-sm text-slate-900 dark:text-white font-mono"
                        />
                      </div>

                      {/* Line Total Preview */}
                      <div className="sm:col-span-5 bg-white dark:bg-slate-800 p-2.5 rounded-lg border border-slate-200 dark:border-slate-700 flex justify-between items-center text-xs">
                        <div>
                          <span className="text-slate-400 block">Base Egg Count:</span>
                          <span className="font-bold text-slate-700 dark:text-slate-300">
                            {lineCalc.baseEggs?.toLocaleString() || 0} eggs
                          </span>
                        </div>
                        <div className="text-right">
                          <span className="text-slate-400 block">Line Total (inc. VAT):</span>
                          <span className="font-bold text-emerald-600 dark:text-emerald-400 text-sm">
                            {Number(lineCalc.total || 0).toFixed(2)} AED
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>

            <button
              type="button"
              onClick={handleAddItem}
              className="w-full py-2.5 border-2 border-dashed border-slate-300 dark:border-slate-700 hover:border-emerald-500 rounded-xl text-slate-600 dark:text-slate-400 hover:text-emerald-600 font-medium text-xs flex items-center justify-center gap-1.5 transition-colors"
            >
              <Plus size={16} /> Add Another Product Line
            </button>
          </div>

          {/* Notes Card */}
          <div className="bg-white dark:bg-slate-800 p-5 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-2">
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
              Procurement Notes & Delivery Terms
            </label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. Special temperature requirements, pallet instructions..."
              className="w-full p-3 bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 rounded-lg text-sm text-slate-900 dark:text-white"
            />
          </div>
        </div>

        {/* Right 1 Col: Summary & Actions Card */}
        <div className="space-y-6">
          <div className="bg-white dark:bg-slate-800 p-5 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-5 sticky top-6">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white uppercase tracking-wider border-b border-slate-200 dark:border-slate-700 pb-3">
              Purchase Summary
            </h2>

            {/* Configurable VAT and PO-Level Discount */}
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Input VAT Rate (%)
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={vatRate}
                  onChange={(e) => setVatRate(e.target.value)}
                  className="w-full py-2 px-3 bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 rounded-lg text-sm text-slate-900 dark:text-white font-mono"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Overall PO Discount (AED)
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={poDiscount}
                  onChange={(e) => setPoDiscount(e.target.value)}
                  className="w-full py-2 px-3 bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 rounded-lg text-sm text-slate-900 dark:text-white font-mono"
                />
              </div>
            </div>

            {/* Real-time Calculation Breakdown */}
            <div className="bg-slate-50 dark:bg-slate-900/50 p-4 rounded-xl border border-slate-200 dark:border-slate-700/60 space-y-2 text-sm">
              <div className="flex justify-between text-slate-600 dark:text-slate-400">
                <span>Items Subtotal:</span>
                <span className="font-medium text-slate-900 dark:text-white">
                  {calculated.itemsSubtotal.toFixed(2)} AED
                </span>
              </div>
              {calculated.headerDisc > 0 && (
                <div className="flex justify-between text-rose-600 dark:text-rose-400">
                  <span>PO Discount:</span>
                  <span className="font-medium">-{calculated.headerDisc.toFixed(2)} AED</span>
                </div>
              )}
              <div className="flex justify-between text-slate-600 dark:text-slate-400">
                <span>Taxable Amount:</span>
                <span className="font-medium text-slate-900 dark:text-white">
                  {calculated.taxableSubtotal.toFixed(2)} AED
                </span>
              </div>
              <div className="flex justify-between text-slate-600 dark:text-slate-400">
                <span>VAT ({vatRate}%):</span>
                <span className="font-medium text-slate-900 dark:text-white">
                  {calculated.orderVat.toFixed(2)} AED
                </span>
              </div>
              <div className="pt-2 border-t border-slate-200 dark:border-slate-700 flex justify-between text-lg font-bold text-slate-900 dark:text-white">
                <span>Total Amount:</span>
                <span className="text-emerald-600 dark:text-emerald-400">
                  {calculated.grandTotal.toFixed(2)} AED
                </span>
              </div>
            </div>

            {/* Action Buttons */}
            <div className="space-y-3 pt-2">
              <button
                type="button"
                disabled={submitting || !isOnline}
                onClick={() => handleSave(false)}
                className="w-full py-2.5 px-4 bg-slate-800 hover:bg-slate-900 dark:bg-slate-700 dark:hover:bg-slate-600 text-white font-medium rounded-xl text-sm inline-flex items-center justify-center gap-2 transition-colors shadow-sm disabled:opacity-50"
              >
                {submitting ? <Loader2 size={16} className="animate-spin" /> : <Save size={16} />}
                {isEditing ? 'Save Changes' : 'Save as Draft'}
              </button>

              <button
                type="button"
                disabled={submitting || !isOnline}
                onClick={() => handleSave(true)}
                className="w-full py-2.5 px-4 bg-emerald-600 hover:bg-emerald-700 text-white font-medium rounded-xl text-sm inline-flex items-center justify-center gap-2 transition-colors shadow-sm disabled:opacity-50"
              >
                {submitting ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}
                Save & Submit for Approval
              </button>

              <Link
                to="/purchases"
                className="block text-center py-2 text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 text-xs font-medium"
              >
                Discard & Return
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
