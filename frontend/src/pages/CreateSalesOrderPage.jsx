/**
 * Create Sales Order Page — Day 5.
 *
 * Provides:
 *  - Customer selection with live address, phone, and credit limit
 *  - Salesman assignment
 *  - Dynamic line items with live packaging unit conversions
 *  - Auto price retrieval from product catalog
 *  - Salesman discount policy guard (warns if >10%)
 *  - Real-time arithmetic: Gross, Discount, 5% UAE VAT, Grand Total
 */
import { useState, useEffect, useCallback, useMemo } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { salesApi } from '../api/sales'
import { customerApi } from '../api/customers'
import { productApi } from '../api/products'
import { useAuth } from '../context/AuthContext'
import { usePWA } from '../context/PWAContext'
import {
  ShoppingCart,
  Plus,
  Trash2,
  ArrowLeft,
  Loader2,
  AlertCircle,
  CheckCircle2,
  User,
  Egg,
  Info,
} from 'lucide-react'

function generateIdempotencyKey() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID()
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0
    const v = c === 'x' ? r : (r & 0x3) | 0x8
    return v.toString(16)
  })
}

export default function CreateSalesOrderPage() {
  const navigate = useNavigate()
  const { user, isSalesman } = useAuth()
  const { isOnline } = usePWA()

  // Master data
  const [customers, setCustomers] = useState([])
  const [products, setProducts] = useState([])
  const [packagingUnits, setPackagingUnits] = useState([])
  const [productPrices, setProductPrices] = useState([])
  const [pageLoading, setPageLoading] = useState(true)

  // Form state
  const [idempotencyKey] = useState(generateIdempotencyKey)
  const [customerId, setCustomerId] = useState('')
  const [notes, setNotes] = useState('')
  const [items, setItems] = useState([
    {
      productId: '',
      packagingUnitId: '',
      quantity: 1,
      unitPrice: '',
      discount: '0.00',
      taxRate: '5.00',
    },
  ])

  // Feedback state
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Load prerequisites
  useEffect(() => {
    async function loadInitialData() {
      setPageLoading(true)
      try {
        const [custRes, prodRes, pkgRes, priceRes] = await Promise.all([
          customerApi.getCustomers({ is_active: true }),
          productApi.getProducts({ is_active: true }),
          productApi.getPackagingUnits(),
          productApi.getProductPrices({ is_active: true }),
        ])

        const custList = Array.isArray(custRes) ? custRes : custRes.results || []
        const prodList = Array.isArray(prodRes) ? prodRes : prodRes.results || []
        const pkgList = Array.isArray(pkgRes) ? pkgRes : pkgRes.results || []
        const priceList = Array.isArray(priceRes) ? priceRes : priceRes.results || []

        setCustomers(custList)
        setProducts(prodList)
        setPackagingUnits(pkgList)
        setProductPrices(priceList)

        // Pre-select first customer if available
        if (custList.length > 0) {
          setCustomerId(custList[0].id)
        }
      } catch (err) {
        setErrorMessage(err.response?.data?.detail || 'Failed to load catalog data.')
      } finally {
        setPageLoading(false)
      }
    }
    loadInitialData()
  }, [])

  const selectedCustomer = useMemo(() => {
    return customers.find((c) => c.id === customerId)
  }, [customers, customerId])

  // Lookup default price for a product + packaging unit
  const lookupPrice = useCallback(
    (productId, packagingUnitId) => {
      if (!productId) return ''
      const match = productPrices.find(
        (p) =>
          p.product === productId &&
          (packagingUnitId ? p.packaging_unit === packagingUnitId : !p.packaging_unit)
      )
      return match ? match.selling_price : ''
    },
    [productPrices]
  )

  // Handle line item field change
  const handleItemChange = (index, field, value) => {
    setItems((prev) => {
      const updated = [...prev]
      const current = { ...updated[index], [field]: value }

      // Auto-update price when product or packaging changes
      if (field === 'productId' || field === 'packagingUnitId') {
        const pId = field === 'productId' ? value : current.productId
        const uId = field === 'packagingUnitId' ? value : current.packagingUnitId
        const autoPrice = lookupPrice(pId, uId)
        if (autoPrice) {
          current.unitPrice = autoPrice
        }
      }

      updated[index] = current
      return updated
    })
  }

  // Add line item
  const handleAddItem = () => {
    setItems((prev) => [
      ...prev,
      {
        productId: products[0]?.id || '',
        packagingUnitId: packagingUnits[0]?.id || '',
        quantity: 1,
        unitPrice: lookupPrice(products[0]?.id, packagingUnits[0]?.id) || '',
        discount: '0.00',
        taxRate: '5.00',
      },
    ])
  }

  // Remove line item
  const handleRemoveItem = (index) => {
    if (items.length <= 1) return
    setItems((prev) => prev.filter((_, i) => i !== index))
  }

  // Computed lines financial breakdown
  const computedLines = useMemo(() => {
    return items.map((item) => {
      const qty = parseInt(item.quantity, 10) || 0
      const price = parseFloat(item.unitPrice) || 0
      const disc = parseFloat(item.discount) || 0
      const rate = parseFloat(item.taxRate) || 5.0

      const gross = qty * price
      const taxable = Math.max(0, gross - disc)
      const tax = taxable * (rate / 100)
      const total = taxable + tax

      // Packaging conversion info
      const pkg = packagingUnits.find((u) => u.id === item.packagingUnitId)
      const eggsPerUnit = pkg ? pkg.eggs_per_unit : 1
      const baseEggs = qty * eggsPerUnit

      // Salesman max discount warning (> 10%)
      const discountPct = gross > 0 ? (disc / gross) * 100 : 0
      const isSalesmanDiscountExceeded = isSalesman && discountPct > 10.01

      return {
        gross,
        discount: disc,
        taxable,
        tax,
        total,
        baseEggs,
        eggsPerUnit,
        discountPct,
        isSalesmanDiscountExceeded,
      }
    })
  }, [items, packagingUnits, isSalesman])

  // Computed Order Totals
  const orderTotals = useMemo(() => {
    let subtotal = 0
    let discountAmount = 0
    let taxableAmount = 0
    let taxAmount = 0
    let totalAmount = 0
    let totalEggs = 0

    computedLines.forEach((l) => {
      subtotal += l.gross
      discountAmount += l.discount
      taxableAmount += l.taxable
      taxAmount += l.tax
      totalAmount += l.total
      totalEggs += l.baseEggs
    })

    return {
      subtotal,
      discountAmount,
      taxableAmount,
      taxAmount,
      totalAmount,
      totalEggs,
    }
  }, [computedLines])

  // Form Submission
  const handleSubmit = async (e) => {
    e.preventDefault()
    setErrorMessage('')
    setSuccessMessage('')

    if (!customerId) {
      setErrorMessage('Please select a customer.')
      return
    }

    if (items.some((i) => !i.productId)) {
      setErrorMessage('Please select a product for all line items.')
      return
    }

    if (items.some((i) => !i.unitPrice || parseFloat(i.unitPrice) <= 0)) {
      setErrorMessage('Please ensure all items have a valid selling price.')
      return
    }

    // Check salesman discount policy
    if (computedLines.some((l) => l.isSalesmanDiscountExceeded)) {
      setErrorMessage('Salesmen cannot apply a discount exceeding 10% of line total.')
      return
    }

    setSubmitting(true)
    try {
      const payload = {
        customer_id: customerId,
        notes,
        idempotency_key: idempotencyKey,
        items: items.map((i) => ({
          product_id: i.productId,
          packaging_unit_id: i.packagingUnitId || null,
          quantity: parseInt(i.quantity, 10),
          unit_price: parseFloat(i.unitPrice).toFixed(2),
          discount: parseFloat(i.discount || 0).toFixed(2),
          tax_rate: parseFloat(i.taxRate || 5.0).toFixed(2),
        })),
      }

      const created = await salesApi.createOrder(payload)
      setSuccessMessage(`Order ${created.order_number} created successfully!`)
      setTimeout(() => {
        navigate('/orders')
      }, 1200)
    } catch (err) {
      const data = err.response?.data
      const msg =
        data?.detail ||
        data?.error ||
        (data?.customer && `Customer error: ${data.customer}`) ||
        (data?.items && `Item error: ${JSON.stringify(data.items)}`) ||
        'Failed to create sales order.'
      setErrorMessage(msg)
    } finally {
      setSubmitting(false)
    }
  }

  if (pageLoading) {
    return (
      <div className="p-12 text-center text-slate-500 flex flex-col items-center justify-center gap-3">
        <Loader2 className="animate-spin text-emerald-600" size={32} />
        <span className="text-sm">Loading product catalog and customer accounts...</span>
      </div>
    )
  }

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Top Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link
            to="/orders"
            className="p-2 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded-lg transition"
          >
            <ArrowLeft size={20} />
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2">
              <ShoppingCart className="text-emerald-600" size={26} />
              New Sales Order
            </h1>
            <p className="text-xs text-slate-500 mt-0.5">
              Draft or submit an order for warehouse dispatch & commercial tax invoice.
            </p>
          </div>
        </div>
      </div>

      {errorMessage && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 text-red-700 text-sm">
          <AlertCircle size={20} className="shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {successMessage && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl flex items-center gap-3 text-emerald-700 text-sm">
          <CheckCircle2 size={20} className="shrink-0" />
          <span>{successMessage}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Customer Information Card */}
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
          <h2 className="text-sm font-semibold text-slate-800 uppercase tracking-wider flex items-center gap-2">
            <User size={16} className="text-emerald-600" />
            Customer & Account Details
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Select Customer <span className="text-red-500">*</span>
              </label>
              <select
                value={customerId}
                onChange={(e) => setCustomerId(e.target.value)}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-emerald-500 bg-white"
                required
              >
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.customer_code} — {c.name} ({c.area || 'Dubai'})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Order Notes / Special Delivery Instructions
              </label>
              <input
                type="text"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="e.g. Deliver before 10 AM, check expiry dates"
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-emerald-500"
              />
            </div>
          </div>

          {selectedCustomer && (
            <div className="p-3 bg-slate-50 border border-slate-100 rounded-lg text-xs text-slate-600 grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div>
                <span className="text-slate-400 block">Contact Phone:</span>
                <span className="font-medium text-slate-800">{selectedCustomer.phone || '—'}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Address / Area:</span>
                <span className="font-medium text-slate-800">
                  {selectedCustomer.address || selectedCustomer.area || 'Dubai'}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Credit Limit:</span>
                <span className="font-medium text-slate-800">
                  AED {parseFloat(selectedCustomer.credit_limit || 0).toLocaleString()}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Assigned Salesman:</span>
                <span className="font-medium text-slate-800">
                  {selectedCustomer.assigned_salesman_name || user?.first_name || 'Direct'}
                </span>
              </div>
            </div>
          )}
        </div>

        {/* Product Items Table */}
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-800 uppercase tracking-wider flex items-center gap-2">
              <Egg size={16} className="text-emerald-600" />
              Egg Product Lines
            </h2>
            <button
              type="button"
              onClick={handleAddItem}
              className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold text-emerald-700 bg-emerald-50 rounded-lg hover:bg-emerald-100 transition"
            >
              <Plus size={14} />
              Add Product Line
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50 text-slate-700 text-xs uppercase font-semibold">
                <tr>
                  <th className="px-3 py-2.5">Product</th>
                  <th className="px-3 py-2.5 w-36">Unit</th>
                  <th className="px-3 py-2.5 w-24">Qty</th>
                  <th className="px-3 py-2.5 w-28">Unit Price</th>
                  <th className="px-3 py-2.5 w-24">Discount</th>
                  <th className="px-3 py-2.5 w-20 text-center">VAT</th>
                  <th className="px-3 py-2.5 text-right w-28">Line Total</th>
                  <th className="px-2 py-2.5 w-10"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((item, index) => {
                  const line = computedLines[index]
                  return (
                    <tr key={index} className="hover:bg-slate-50/80 transition">
                      <td className="px-3 py-2.5">
                        <select
                          value={item.productId}
                          onChange={(e) => handleItemChange(index, 'productId', e.target.value)}
                          className="w-full px-2.5 py-1.5 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-1 focus:ring-emerald-500 bg-white"
                          required
                        >
                          <option value="">Select Egg Product...</option>
                          {products.map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.name} ({p.egg_type} - {p.size})
                            </option>
                          ))}
                        </select>
                      </td>

                      <td className="px-3 py-2.5">
                        <select
                          value={item.packagingUnitId}
                          onChange={(e) => handleItemChange(index, 'packagingUnitId', e.target.value)}
                          className="w-full px-2.5 py-1.5 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-1 focus:ring-emerald-500 bg-white"
                        >
                          <option value="">Piece / None</option>
                          {packagingUnits.map((u) => (
                            <option key={u.id} value={u.id}>
                              {u.name} ({u.eggs_per_unit} eggs)
                            </option>
                          ))}
                        </select>
                        <div className="text-[11px] text-slate-400 mt-0.5">
                          = {line.baseEggs.toLocaleString()} eggs
                        </div>
                      </td>

                      <td className="px-3 py-2.5">
                        <input
                          type="number"
                          min="1"
                          value={item.quantity}
                          onChange={(e) => handleItemChange(index, 'quantity', e.target.value)}
                          className="w-full px-2.5 py-1.5 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-1 focus:ring-emerald-500"
                          required
                        />
                      </td>

                      <td className="px-3 py-2.5">
                        <div className="relative">
                          <input
                            type="number"
                            step="0.01"
                            min="0.01"
                            value={item.unitPrice}
                            onChange={(e) => handleItemChange(index, 'unitPrice', e.target.value)}
                            placeholder="0.00"
                            className="w-full px-2.5 py-1.5 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-1 focus:ring-emerald-500"
                            required
                          />
                        </div>
                      </td>

                      <td className="px-3 py-2.5">
                        <input
                          type="number"
                          step="0.01"
                          min="0.00"
                          value={item.discount}
                          onChange={(e) => handleItemChange(index, 'discount', e.target.value)}
                          className={`w-full px-2.5 py-1.5 text-sm border rounded-md focus:outline-none focus:ring-1 ${
                            line.isSalesmanDiscountExceeded
                              ? 'border-red-400 bg-red-50 text-red-700'
                              : 'border-slate-300 focus:ring-emerald-500'
                          }`}
                        />
                        {line.isSalesmanDiscountExceeded && (
                          <div className="text-[10px] text-red-600 mt-0.5 font-medium">Max 10%!</div>
                        )}
                      </td>

                      <td className="px-3 py-2.5 text-center text-xs text-slate-500">
                        5%
                      </td>

                      <td className="px-3 py-2.5 text-right font-semibold text-slate-900">
                        AED {line.total.toFixed(2)}
                      </td>

                      <td className="px-2 py-2.5 text-center">
                        {items.length > 1 && (
                          <button
                            type="button"
                            onClick={() => handleRemoveItem(index)}
                            className="text-slate-400 hover:text-red-600 p-1 rounded transition"
                          >
                            <Trash2 size={16} />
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

        {/* Totals Summary and Actions */}
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
          <div className="flex items-center gap-3 text-xs text-slate-500">
            <Info size={16} className="text-emerald-600 shrink-0" />
            <span>
              Prices include 5% UAE VAT conforming to Federal Tax Authority regulations.
              Submitting this order reserves no stock until approved and dispatched.
            </span>
          </div>

          <div className="w-full md:w-80 bg-slate-50 p-4 rounded-xl border border-slate-200 space-y-2 shrink-0">
            <div className="flex justify-between text-xs text-slate-600">
              <span>Gross Subtotal:</span>
              <span>AED {orderTotals.subtotal.toFixed(2)}</span>
            </div>
            {orderTotals.discountAmount > 0 && (
              <div className="flex justify-between text-xs text-emerald-600">
                <span>Total Discount:</span>
                <span>- AED {orderTotals.discountAmount.toFixed(2)}</span>
              </div>
            )}
            <div className="flex justify-between text-xs text-slate-600">
              <span>Taxable Amount:</span>
              <span>AED {orderTotals.taxableAmount.toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-xs text-slate-600">
              <span>UAE VAT (5%):</span>
              <span>AED {orderTotals.taxAmount.toFixed(2)}</span>
            </div>
            <div className="border-t border-slate-200 pt-2 flex justify-between font-bold text-base text-slate-900">
              <span>Grand Total:</span>
              <span className="text-emerald-700">AED {orderTotals.totalAmount.toFixed(2)}</span>
            </div>
            <div className="text-[11px] text-slate-400 text-right">
              Total volume: {orderTotals.totalEggs.toLocaleString()} eggs
            </div>
          </div>
        </div>

        <div className="flex justify-end gap-3">
          <Link
            to="/orders"
            className="px-5 py-2.5 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-50 transition"
          >
            Cancel
          </Link>
          <button
            type="submit"
            disabled={submitting || !isOnline}
            className="inline-flex items-center gap-2 px-6 py-2.5 text-sm font-semibold text-white bg-emerald-600 rounded-lg hover:bg-emerald-700 transition shadow-sm disabled:opacity-50"
          >
            {submitting ? (
              <>
                <Loader2 size={16} className="animate-spin" />
                Creating Order...
              </>
            ) : (
              <>
                <CheckCircle2 size={16} />
                Submit Sales Order
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  )
}
