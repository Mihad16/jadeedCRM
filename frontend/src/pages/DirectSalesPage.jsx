/**
 * Direct Van Sales Page — Day 5.
 *
 * Fast on-the-spot van distribution:
 *  - Displays live physical stock on the salesman's van
 *  - Validates stock sufficiency in real time before checkout
 *  - Atomically creates DELIVERED Sales Order, Delivery, and Tax Invoice
 *  - Instant PDF invoice generation & print
 */
import { useState, useEffect, useCallback, useMemo, useRef } from 'react'
import { salesApi } from '../api/sales'
import { customerApi } from '../api/customers'
import { CustomerSelect } from '../components/common/SearchableSelect'
import { productApi } from '../api/products'
import { inventoryApi } from '../api/inventory'
import { useAuth } from '../context/AuthContext'
import { usePWA } from '../context/PWAContext'
import { getPaymentModeMeta, printThermalInvoiceReceipt } from '../utils/invoicePrint'
import ThermalReceiptPreviewModal from '../components/invoices/ThermalReceiptPreviewModal'
import {
  Zap,
  Plus,
  Trash2,
  Loader2,
  AlertCircle,
  CheckCircle2,
  Download,
  Truck,
  Egg,
  RefreshCw,
  ShieldAlert,
  Printer,
  Banknote,
  Clock,
  FileText,
  X,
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

export default function DirectSalesPage() {
  const { user } = useAuth()
  const { isOnline } = usePWA()

  // Master data
  const [customers, setCustomers] = useState([])
  const [products, setProducts] = useState([])
  const [packagingUnits, setPackagingUnits] = useState([])
  const [productPrices, setProductPrices] = useState([])
  const [vanBalances, setVanBalances] = useState([])
  const [pageLoading, setPageLoading] = useState(true)

  // Form state
  const [customerId, setCustomerId] = useState('')
  const [paymentMode, setPaymentMode] = useState('')
  const [notes, setNotes] = useState('')
  const [items, setItems] = useState([
    {
      productId: '',
      batchId: '',
      packagingUnitId: '',
      quantity: 1,
      unitPrice: '',
      discount: '0.00',
      taxRate: '5.00',
    },
  ])

  // Process / Result state
  const [idempotencyKey, setIdempotencyKey] = useState(generateIdempotencyKey)
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [completedResult, setCompletedResult] = useState(null)
  const [downloadingPdf, setDownloadingPdf] = useState(false)
  const [pdfPreviewUrl, setPdfPreviewUrl] = useState(null)
  const [thermalPreviewInvoice, setThermalPreviewInvoice] = useState(null)
  const [pdfLoading, setPdfLoading] = useState(false)
  const iframeRef = useRef(null)

  // Load van balances & prerequisites
  const loadInitialData = useCallback(async () => {
    setPageLoading(true)
    setErrorMessage('')
    try {
      const [custRes, prodRes, pkgRes, priceRes, balRes] = await Promise.all([
        customerApi.getCustomers({ is_active: true }),
        productApi.getProducts({ is_active: true }),
        productApi.getPackagingUnits(),
        productApi.getProductPrices({ is_active: true }),
        inventoryApi.getSalesmanBalances(),
      ])

      const custList = Array.isArray(custRes) ? custRes : custRes.results || []
      const prodList = Array.isArray(prodRes) ? prodRes : prodRes.results || []
      const pkgList = Array.isArray(pkgRes) ? pkgRes : pkgRes.results || []
      const priceList = Array.isArray(priceRes) ? priceRes : priceRes.results || []

      setCustomers(custList)
      setProducts(prodList)
      setPackagingUnits(pkgList)
      setProductPrices(priceList)
      setVanBalances(balRes || [])

      if (custList.length > 0 && !customerId) {
        setCustomerId(custList[0].id)
      }
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load van inventory and customer accounts.')
    } finally {
      setPageLoading(false)
    }
  }, [customerId])

  useEffect(() => {
    loadInitialData()
  }, [loadInitialData])

  // Lookup price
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

  // Handle line change
  const handleItemChange = (index, field, value) => {
    setItems((prev) => {
      const updated = [...prev]
      const current = { ...updated[index], [field]: value }

      if (field === 'productId' || field === 'packagingUnitId') {
        const pId = field === 'productId' ? value : current.productId
        const uId = field === 'packagingUnitId' ? value : current.packagingUnitId
        const autoPrice = lookupPrice(pId, uId)
        if (autoPrice) {
          current.unitPrice = autoPrice
        }
        if (field === 'productId') {
          const vRec = vanBalances.find((b) => b.product_id === pId)
          const tBatches = (vRec?.batches || []).filter((bt) => bt.batch_id)
          current.batchId = tBatches.length === 1 ? tBatches[0].batch_id : ''
        }
      }

      updated[index] = current
      return updated
    })
  }

  const handleAddItem = () => {
    setItems((prev) => [
      ...prev,
      {
        productId: products[0]?.id || '',
        batchId: '',
        packagingUnitId: packagingUnits[0]?.id || '',
        quantity: 1,
        unitPrice: lookupPrice(products[0]?.id, packagingUnits[0]?.id) || '',
        discount: '0.00',
        taxRate: '5.00',
      },
    ])
  }

  const handleRemoveItem = (index) => {
    if (items.length <= 1) return
    setItems((prev) => prev.filter((_, i) => i !== index))
  }

  // Stock check & financial calculations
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

      const vanRecord = vanBalances.find((b) => b.product_id === item.productId)
      const pkg = packagingUnits.find((u) => u.id === item.packagingUnitId)
      let eggsPerUnit = pkg ? pkg.eggs_per_unit : 1
      if (pkg && vanRecord?.eggs_per_piece && vanRecord?.pieces_per_carton) {
        if (pkg.name === 'CARTON') eggsPerUnit = vanRecord.eggs_per_carton || pkg.eggs_per_unit
        else if (pkg.name === 'PIECE') eggsPerUnit = vanRecord.eggs_per_piece || pkg.eggs_per_unit
      }
      const baseEggs = qty * eggsPerUnit

      // Check available van stock (scoped by selected batch when chosen)
      const tracedBatches = (vanRecord?.batches || []).filter((bt) => bt.batch_id)
      const selectedBatch = item.batchId
        ? tracedBatches.find((bt) => bt.batch_id === item.batchId)
        : null
      const availableEggs = selectedBatch
        ? selectedBatch.balance_eggs
        : vanRecord
        ? vanRecord.balance_eggs
        : 0
      const needsBatchSelection = tracedBatches.length > 0 && !item.batchId
      const isStockSufficient = !needsBatchSelection && availableEggs >= baseEggs

      return {
        gross,
        discount: disc,
        taxable,
        tax,
        total,
        baseEggs,
        eggsPerUnit,
        availableEggs,
        tracedBatches,
        needsBatchSelection,
        isStockSufficient,
      }
    })
  }, [items, packagingUnits, vanBalances])

  // Order Totals
  const orderTotals = useMemo(() => {
    let subtotal = 0
    let discountAmount = 0
    let taxableAmount = 0
    let taxAmount = 0
    let totalAmount = 0

    computedLines.forEach((l) => {
      subtotal += l.gross
      discountAmount += l.discount
      taxableAmount += l.taxable
      taxAmount += l.tax
      totalAmount += l.total
    })

    return {
      subtotal,
      discountAmount,
      taxableAmount,
      taxAmount,
      totalAmount,
    }
  }, [computedLines])

  const anyStockInsufficient = computedLines.some((l) => !l.isStockSufficient)

  // Submit Direct Sale
  const handleSubmit = async (e) => {
    e.preventDefault()
    setErrorMessage('')

    if (!customerId) {
      setErrorMessage('Please select a customer.')
      return
    }

    if (!paymentMode) {
      setErrorMessage('Please select a payment mode (Cash or Credit) before final submission.')
      return
    }

    if (items.some((i) => !i.productId)) {
      setErrorMessage('Please choose a product for each line.')
      return
    }

    if (items.some((i) => !i.unitPrice || parseFloat(i.unitPrice) <= 0)) {
      setErrorMessage('Please enter a valid selling price greater than zero for each line.')
      return
    }

    if (computedLines.some((l) => l.needsBatchSelection)) {
      setErrorMessage('Please select the exact supplier/production van batch for each product line.')
      return
    }

    if (anyStockInsufficient) {
      setErrorMessage('Cannot complete sale: requested quantity exceeds physical van stock on hand.')
      return
    }

    setSubmitting(true)
    try {
      const payload = {
        customer_id: customerId,
        payment_mode: paymentMode,
        notes,
        idempotency_key: idempotencyKey,
        items: items.map((i) => ({
          product_id: i.productId,
          batch_id: i.batchId || null,
          packaging_unit_id: i.packagingUnitId || null,
          quantity: parseInt(i.quantity, 10),
          unit_price: parseFloat(i.unitPrice).toFixed(2),
          discount: parseFloat(i.discount || 0).toFixed(2),
          tax_rate: parseFloat(i.taxRate || 5.0).toFixed(2),
        })),
      }

      const res = await salesApi.createDirectSale(payload)
      setCompletedResult(res)
    } catch (err) {
      const data = err.response?.data
      setErrorMessage(
        data?.detail || data?.error || (data?.items && JSON.stringify(data.items)) || 'Direct sale failed.'
      )
    } finally {
      setSubmitting(false)
    }
  }

  const handleDownloadPdf = async () => {
    if (!completedResult?.invoice) return
    setDownloadingPdf(true)
    try {
      await salesApi.downloadInvoicePdf(
        completedResult.invoice.id,
        completedResult.invoice.invoice_number
      )
    } catch {
      alert('Failed to generate PDF. Please try again.')
    } finally {
      setDownloadingPdf(false)
    }
  }

  const handlePreviewPdf = async () => {
    if (!completedResult?.invoice) return
    setPdfLoading(true)
    try {
      const url = await salesApi.getInvoicePdfUrl(completedResult.invoice.id)
      setPdfPreviewUrl({
        url,
        invoiceNumber: completedResult.invoice.invoice_number,
      })
    } catch {
      alert('Failed to load PDF preview. Please try again.')
    } finally {
      setPdfLoading(false)
    }
  }

  const handlePrintPreview = () => {
    if (iframeRef.current?.contentWindow) {
      iframeRef.current.contentWindow.focus()
      iframeRef.current.contentWindow.print()
    }
  }

  const handleClosePreview = () => {
    if (pdfPreviewUrl?.url) {
      window.URL.revokeObjectURL(pdfPreviewUrl.url)
    }
    setPdfPreviewUrl(null)
  }

  const handleThermalPrint = () => {
    if (!completedResult?.invoice) {
      printThermalInvoiceReceipt(completedResult?.invoice)
      return
    }
    setThermalPreviewInvoice(completedResult.invoice)
  }

  const handleResetForNewSale = () => {
    handleClosePreview()
    setCompletedResult(null)
    setPaymentMode('')
    setIdempotencyKey(generateIdempotencyKey())
    setItems([
      {
        productId: products[0]?.id || '',
        batchId: '',
        packagingUnitId: packagingUnits[0]?.id || '',
        quantity: 1,
        unitPrice: lookupPrice(products[0]?.id, packagingUnits[0]?.id) || '',
        discount: '0.00',
        taxRate: '5.00',
      },
    ])
    setNotes('')
    loadInitialData()
  }

  if (pageLoading) {
    return (
      <div className="p-12 text-center text-slate-500 flex flex-col items-center justify-center gap-3">
        <Loader2 className="animate-spin text-amber-600" size={32} />
        <span className="text-sm">Connecting to salesman mobile van stock...</span>
      </div>
    )
  }

  // Success Confirmation Screen
  if (completedResult) {
    const { order, delivery, invoice } = completedResult
    const modeMeta = getPaymentModeMeta(invoice.payment_mode, invoice.payment_mode_display)
    const isPaid = invoice.status === 'PAID'
    return (
      <div className="max-w-2xl mx-auto space-y-6 pt-6 px-4">
        <div className="bg-white p-6 sm:p-8 rounded-2xl border border-emerald-200 shadow-md text-center space-y-5">
          <div className="w-16 h-16 rounded-full bg-emerald-100 text-emerald-600 flex items-center justify-center mx-auto">
            <CheckCircle2 size={36} />
          </div>

          <div>
            <h2 className="text-2xl font-bold text-slate-900">Direct Van Sale Completed!</h2>
            <p className="text-sm text-slate-500 mt-1">
              Stock deducted atomically from van inventory. Tax invoice issued conforming to UAE VAT.
            </p>
          </div>

          <div className="bg-slate-50 p-5 rounded-xl border border-slate-200 text-left text-sm space-y-2">
            <div className="flex justify-between">
              <span className="text-slate-500">Invoice Number:</span>
              <span className="font-bold text-slate-900">{invoice.invoice_number}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Sales Order:</span>
              <span className="font-semibold text-slate-800">{order.order_number}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Delivery Slip:</span>
              <span className="font-semibold text-slate-800">{delivery.delivery_number}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Customer:</span>
              <span className="font-medium text-slate-800">{invoice.customer_name}</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-slate-500">Payment Method:</span>
              <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold ${modeMeta.badgeClass}`}>
                {modeMeta.label}
              </span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-slate-500">Payment Status:</span>
              <span
                className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold ${
                  isPaid ? 'bg-emerald-100 text-emerald-800' : 'bg-blue-100 text-blue-800'
                }`}
              >
                {(invoice.status_display || invoice.status).toUpperCase()}
              </span>
            </div>
            <div className="border-t border-slate-200 pt-2 flex justify-between font-bold text-base">
              <span>Invoice Total:</span>
              <span className="text-emerald-700">AED {parseFloat(invoice.total_amount).toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-xs text-emerald-700 font-semibold">
              <span>Paid:</span>
              <span>AED {parseFloat(invoice.total_paid || 0).toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-xs font-semibold text-amber-700">
              <span>Balance Due ({invoice.status_display || invoice.status}):</span>
              <span>AED {parseFloat(invoice.outstanding_balance ?? invoice.total_amount).toFixed(2)}</span>
            </div>
            <div className="text-xs text-slate-400 text-right">
              Includes AED {parseFloat(invoice.tax_amount).toFixed(2)} UAE 5% VAT
            </div>
          </div>

          <div className="flex flex-col sm:flex-row flex-wrap items-center justify-center gap-3 pt-2">
            <button
              type="button"
              onClick={handleThermalPrint}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-semibold text-white bg-slate-900 rounded-lg hover:bg-slate-800 transition shadow-sm"
            >
              <Printer size={16} />
              Print Receipt (80mm / BT)
            </button>

            <button
              type="button"
              onClick={handlePreviewPdf}
              disabled={pdfLoading}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-semibold text-purple-700 bg-purple-50 border border-purple-200 rounded-lg hover:bg-purple-100 transition"
            >
              {pdfLoading ? <Loader2 size={16} className="animate-spin" /> : <FileText size={16} />}
              Preview &amp; Print PDF
            </button>

            <button
              type="button"
              onClick={handleDownloadPdf}
              disabled={downloadingPdf}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-semibold text-white bg-emerald-600 rounded-lg hover:bg-emerald-700 transition shadow-sm"
            >
              {downloadingPdf ? <Loader2 size={16} className="animate-spin" /> : <Download size={16} />}
              Download Tax Invoice (PDF)
            </button>

            <button
              type="button"
              onClick={handleResetForNewSale}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-50 transition"
            >
              <Plus size={16} />
              New Van Sale
            </button>
          </div>
        </div>

        {thermalPreviewInvoice && (
          <ThermalReceiptPreviewModal
            invoice={thermalPreviewInvoice}
            onClose={() => setThermalPreviewInvoice(null)}
          />
        )}

        {/* PDF Preview & Print Modal */}
        {pdfPreviewUrl && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs">
            <div className="bg-white rounded-2xl max-w-4xl w-full h-[85vh] flex flex-col p-4 shadow-2xl">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <FileText size={18} className="text-purple-600" />
                  Tax Invoice PDF Preview: {pdfPreviewUrl.invoiceNumber}
                </h3>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={handlePrintPreview}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-white bg-purple-600 hover:bg-purple-700 rounded-lg"
                  >
                    <Printer size={14} />
                    Print Now
                  </button>
                  <button
                    type="button"
                    onClick={handleClosePreview}
                    className="text-slate-400 hover:text-slate-600 p-1"
                  >
                    <X size={20} />
                  </button>
                </div>
              </div>
              <div className="flex-1 mt-3 rounded-lg overflow-hidden border border-slate-200 bg-slate-100">
                <iframe
                  ref={iframeRef}
                  src={pdfPreviewUrl.url}
                  title="Direct Sale Invoice PDF"
                  className="w-full h-full"
                />
              </div>
            </div>
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2.5">
            <Zap className="text-amber-600" size={28} />
            Direct Van Sales (Over-The-Counter)
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Instant point-of-delivery sale with live van inventory deduction & immediate invoice.
          </p>
        </div>
        <button
          onClick={loadInitialData}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-50 transition shadow-sm self-start"
        >
          <RefreshCw size={14} />
          Sync Van Stock
        </button>
      </div>

      {errorMessage && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 text-red-700 text-sm">
          <AlertCircle size={20} className="shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Live Van Stock Banner */}
      <div className="bg-amber-50/70 border border-amber-200 p-4 rounded-xl flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-amber-100 text-amber-700 flex items-center justify-center shrink-0">
            <Truck size={22} />
          </div>
          <div>
            <div className="text-sm font-bold text-slate-900">
              {user?.first_name ? `${user.first_name}'s Van Stock` : 'Active Van Stock'}
            </div>
            <div className="text-xs text-slate-600 mt-0.5">
              Physical inventory currently available on the vehicle
            </div>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 text-xs">
          {vanBalances.length === 0 ? (
            <span className="text-amber-800 font-medium">Van has 0 loaded inventory.</span>
          ) : (
            vanBalances.map((b) => (
              <div
                key={b.product_id}
                className="px-3 py-1.5 bg-white border border-amber-200 rounded-lg shadow-2xs"
              >
                <span className="font-semibold text-slate-800">{b.product_name}:</span>{' '}
                <span className="text-amber-700 font-bold">{b.balance_eggs.toLocaleString()} eggs</span>{' '}
                <span className="text-slate-400">({b.cartons} ctns)</span>
              </div>
            ))
          )}
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Customer Select */}
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
          <label className="block text-xs font-semibold text-slate-700">
            Select Customer Account <span className="text-red-500">*</span>
          </label>
          <CustomerSelect
            customers={customers}
            value={customerId}
            onChange={(val) => setCustomerId(val)}
            placeholder="Search & select active customer..."
          />
        </div>

        {/* Payment Mode Selection (Required) */}
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-800">
              Payment Mode <span className="text-red-500">*</span>
            </label>
            {!paymentMode && (
              <span className="text-[11px] font-semibold text-amber-700 bg-amber-50 px-2 py-0.5 rounded">
                Selection required before submitting
              </span>
            )}
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => {
                setPaymentMode('CASH')
                setErrorMessage('')
              }}
              aria-pressed={paymentMode === 'CASH'}
              className={`p-4 rounded-xl border-2 text-left transition flex items-start gap-3 cursor-pointer ${
                paymentMode === 'CASH'
                  ? 'border-emerald-600 bg-emerald-50 ring-2 ring-emerald-200'
                  : 'border-slate-200 bg-slate-50/60 hover:border-slate-300'
              }`}
            >
              <div
                className={`w-10 h-10 rounded-lg flex items-center justify-center shrink-0 ${
                  paymentMode === 'CASH'
                    ? 'bg-emerald-600 text-white'
                    : 'bg-white text-slate-500 border border-slate-200'
                }`}
              >
                <Banknote size={20} />
              </div>
              <div>
                <div className="text-sm font-bold text-slate-900">Cash Sale (Paid Now)</div>
                <div className="text-xs text-slate-600 mt-0.5">
                  Records immediate cash collection, updates daily cash closing, and marks invoice PAID.
                </div>
              </div>
            </button>

            <button
              type="button"
              onClick={() => {
                setPaymentMode('CREDIT')
                setErrorMessage('')
              }}
              aria-pressed={paymentMode === 'CREDIT'}
              className={`p-4 rounded-xl border-2 text-left transition flex items-start gap-3 cursor-pointer ${
                paymentMode === 'CREDIT'
                  ? 'border-amber-600 bg-amber-50 ring-2 ring-amber-200'
                  : 'border-slate-200 bg-slate-50/60 hover:border-slate-300'
              }`}
            >
              <div
                className={`w-10 h-10 rounded-lg flex items-center justify-center shrink-0 ${
                  paymentMode === 'CREDIT'
                    ? 'bg-amber-600 text-white'
                    : 'bg-white text-slate-500 border border-slate-200'
                }`}
              >
                <Clock size={20} />
              </div>
              <div>
                <div className="text-sm font-bold text-slate-900">Credit Sale (Pay Later)</div>
                <div className="text-xs text-slate-600 mt-0.5">
                  Adds full amount to customer outstanding receivable without recording a cash collection.
                </div>
              </div>
            </button>
          </div>
        </div>

        {/* Line Items */}
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-800 uppercase tracking-wider flex items-center gap-2">
              <Egg size={16} className="text-amber-600" />
              Egg Quantities to Deliver
            </h2>
            <button
              type="button"
              onClick={handleAddItem}
              className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold text-amber-700 bg-amber-50 rounded-lg hover:bg-amber-100 transition"
            >
              <Plus size={14} />
              Add Product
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
                  <th className="px-3 py-2.5 w-36 text-center">Van Availability</th>
                  <th className="px-3 py-2.5 text-right w-28">Line Total</th>
                  <th className="px-2 py-2.5 w-10"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((item, index) => {
                  const line = computedLines[index]
                  return (
                    <tr key={index} className="hover:bg-slate-50/80 transition">
                      <td className="px-3 py-2.5 space-y-1.5">
                        <select
                          value={item.productId}
                          onChange={(e) => handleItemChange(index, 'productId', e.target.value)}
                          className="w-full px-2.5 py-1.5 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-1 focus:ring-amber-500 bg-white"
                          required
                        >
                          <option value="">Select Egg Product...</option>
                          {products.map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.name}
                            </option>
                          ))}
                        </select>
                        {line.tracedBatches?.length > 0 && (
                          <select
                            required
                            value={item.batchId || ''}
                            onChange={(e) => handleItemChange(index, 'batchId', e.target.value)}
                            className="w-full px-2 py-1 text-xs border border-amber-300 bg-amber-50/40 rounded-md focus:outline-none focus:ring-1 focus:ring-amber-500 text-slate-800"
                          >
                            <option value="">Select Source Batch (Supplier / Origin)...</option>
                            {line.tracedBatches.map((bt) => (
                              <option key={bt.batch_id} value={bt.batch_id}>
                                {bt.production_number || bt.batch_number} — {bt.origin_supplier_name || 'Supplier'} ({bt.country_of_origin_name || 'Origin'}) [{bt.balance_eggs} eggs]
                              </option>
                            ))}
                          </select>
                        )}
                      </td>

                      <td className="px-3 py-2.5">
                        <select
                          value={item.packagingUnitId}
                          onChange={(e) => handleItemChange(index, 'packagingUnitId', e.target.value)}
                          className="w-full px-2.5 py-1.5 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-1 focus:ring-amber-500 bg-white"
                        >
                          <option value="">Piece / None</option>
                          {packagingUnits.map((u) => {
                            const vanRec = vanBalances.find((b) => b.product_id === item.productId)
                            let unitEggs = u.eggs_per_unit
                            if (vanRec?.eggs_per_piece && vanRec?.pieces_per_carton) {
                              if (u.name === 'CARTON') unitEggs = vanRec.eggs_per_carton || u.eggs_per_unit
                              else if (u.name === 'PIECE') unitEggs = vanRec.eggs_per_piece || u.eggs_per_unit
                            }
                            return (
                              <option key={u.id} value={u.id}>
                                {u.name} ({unitEggs} eggs)
                              </option>
                            )
                          })}
                        </select>
                      </td>

                      <td className="px-3 py-2.5">
                        <input
                          type="number"
                          min="1"
                          value={item.quantity}
                          onChange={(e) => handleItemChange(index, 'quantity', e.target.value)}
                          className="w-full px-2.5 py-1.5 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-1 focus:ring-amber-500"
                          required
                        />
                      </td>

                      <td className="px-3 py-2.5">
                        <input
                          type="number"
                          step="0.01"
                          min="0.01"
                          value={item.unitPrice}
                          onChange={(e) => handleItemChange(index, 'unitPrice', e.target.value)}
                          className="w-full px-2.5 py-1.5 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-1 focus:ring-amber-500"
                          required
                        />
                      </td>

                      <td className="px-3 py-2.5">
                        <input
                          type="number"
                          step="0.01"
                          min="0.00"
                          value={item.discount}
                          onChange={(e) => handleItemChange(index, 'discount', e.target.value)}
                          className="w-full px-2.5 py-1.5 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-1 focus:ring-amber-500"
                        />
                      </td>

                      {/* Live Van Stock Check */}
                      <td className="px-3 py-2.5 text-center">
                        {line.needsBatchSelection ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold bg-amber-100 text-amber-800">
                            Select Batch
                          </span>
                        ) : line.isStockSufficient ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-emerald-100 text-emerald-800">
                            <CheckCircle2 size={12} />
                            In Stock ({line.availableEggs} eggs)
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold bg-red-100 text-red-800">
                            <ShieldAlert size={12} />
                            Short: {line.baseEggs} vs {line.availableEggs}
                          </span>
                        )}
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

        {/* Totals & Submit */}
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
          <div className="text-xs text-slate-500 space-y-1">
            <div>
              Direct sales generate an immediate tax invoice, deliver goods to the customer, and deduct
              the stock from your van.
            </div>
            {paymentMode && (
              <div className="font-semibold text-slate-700">
                Selected Payment Mode:{' '}
                <span className={paymentMode === 'CASH' ? 'text-emerald-700' : 'text-amber-700'}>
                  {paymentMode === 'CASH' ? 'Cash (Immediate Collection)' : 'Credit (Outstanding Receivable)'}
                </span>
              </div>
            )}
          </div>

          <div className="w-full md:w-80 bg-slate-50 p-4 rounded-xl border border-slate-200 space-y-1.5 shrink-0">
            <div className="flex justify-between text-xs text-slate-600">
              <span>Gross:</span>
              <span>AED {orderTotals.subtotal.toFixed(2)}</span>
            </div>
            {orderTotals.discountAmount > 0 && (
              <div className="flex justify-between text-xs text-emerald-600">
                <span>Discount:</span>
                <span>- AED {orderTotals.discountAmount.toFixed(2)}</span>
              </div>
            )}
            <div className="flex justify-between text-xs text-slate-600">
              <span>UAE VAT (5%):</span>
              <span>AED {orderTotals.taxAmount.toFixed(2)}</span>
            </div>
            <div className="border-t border-slate-200 pt-2 flex justify-between font-bold text-base text-slate-900">
              <span>{paymentMode === 'CASH' ? 'Cash to Collect:' : 'Invoice Total:'}</span>
              <span className="text-amber-700">AED {orderTotals.totalAmount.toFixed(2)}</span>
            </div>
          </div>
        </div>

        <div className="flex justify-end gap-3">
          <button
            type="submit"
            disabled={submitting || anyStockInsufficient || !isOnline || !paymentMode}
            className="inline-flex items-center gap-2 px-6 py-2.5 text-sm font-semibold text-white bg-amber-600 rounded-lg hover:bg-amber-700 transition shadow-sm disabled:opacity-50"
          >
            {submitting ? (
              <>
                <Loader2 size={16} className="animate-spin" />
                Executing Van Sale...
              </>
            ) : (
              <>
                <Zap size={16} />
                {paymentMode === 'CASH'
                  ? 'Confirm Cash Sale & Issue Invoice'
                  : paymentMode === 'CREDIT'
                  ? 'Confirm Credit Sale & Issue Invoice'
                  : 'Select Cash / Credit to Issue Invoice'}
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  )
}
