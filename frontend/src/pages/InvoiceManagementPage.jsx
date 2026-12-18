/**
 * Commercial Tax Invoices & Manual Invoice Entry Page.
 *
 * Unified invoice center supporting:
 *  - Automatic invoices (Order deliveries & Direct van sales)
 *  - Manual Sales Invoice Entry (Handwritten / Offline / Reconciled invoices)
 *  - Configurable verified Company TRN & profile via /api/v1/sales/config/
 *  - Dynamic product catalogue + dynamic Country of Origin options
 *  - Explicit stock treatment (deduct once vs already deducted)
 *  - Single payment recording & allocation integration
 *  - Scenario C safe reconciliation onto existing invoices without duplication
 *  - Full audit log trail, PDF preview, download, and print
 */
import { useState, useEffect, useCallback, useMemo, useRef } from 'react'
import { Link } from 'react-router-dom'
import { salesApi } from '../api/sales'
import { customerApi } from '../api/customers'
import { CustomerSelect } from '../components/common/SearchableSelect'
import { productApi } from '../api/products'
import { inventoryApi } from '../api/inventory'
import { authApi } from '../api/auth'
import { paymentsApi } from '../api/payments'
import { useAuth } from '../context/AuthContext'
import { getPaymentModeMeta, printThermalInvoiceReceipt } from '../utils/invoicePrint'
import ThermalReceiptPreviewModal from '../components/invoices/ThermalReceiptPreviewModal'
import CollectInvoicePaymentModal from '../components/invoices/CollectInvoicePaymentModal'
import {
  FileText,
  Search,
  Download,
  Eye,
  X,
  Loader2,
  AlertCircle,
  Printer,
  ShieldCheck,
  RefreshCw,
  Plus,
  Zap,
  ShoppingCart,
  Trash2,
  CheckCircle2,
  Edit3,
  Link2,
  Settings,
  Paperclip,
  History,
  AlertTriangle,
  Banknote,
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

function round2(num) {
  return Math.round((Number(num || 0) + Number.EPSILON) * 100) / 100
}

function getStatusBadge(status, label) {
  switch (status) {
    case 'PAID':
      return (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-emerald-100 text-emerald-800">
          {label || 'Paid'}
        </span>
      )
    case 'PARTIALLY_PAID':
      return (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-amber-100 text-amber-800">
          {label || 'Partially Paid'}
        </span>
      )
    case 'CANCELLED':
      return (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-red-100 text-red-800">
          {label || 'Cancelled'}
        </span>
      )
    case 'DRAFT':
      return (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-slate-100 text-slate-700">
          {label || 'Draft'}
        </span>
      )
    default:
      return (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-blue-100 text-blue-800">
          {label || 'Issued'}
        </span>
      )
  }
}

function getSourceBadge(source, label) {
  if (source === 'MANUAL') {
    return (
      <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-amber-100 text-amber-900 border border-amber-200">
        {label || 'Manual'}
      </span>
    )
  }
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200">
      {label || 'Automatic'}
    </span>
  )
}

function getPaymentBadge(paymentMode, paymentModeDisplay) {
  const meta = getPaymentModeMeta(paymentMode, paymentModeDisplay)
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold ${meta.badgeClass}`}>
      {meta.label}
    </span>
  )
}

export default function InvoiceManagementPage() {
  const { user } = useAuth()
  const isOwner = user?.role === 'OWNER'
  const canManageManual = ['OWNER', 'MANAGER', 'ACCOUNTANT'].includes(user?.role)
  const canEditTaxConfig = ['OWNER', 'ACCOUNTANT'].includes(user?.role)
  const iframeRef = useRef(null)

  const [voidModalInvoice, setVoidModalInvoice] = useState(null)
  const [voidReason, setVoidReason] = useState('')
  const [voidSubmitting, setVoidSubmitting] = useState(false)
  const [voidError, setVoidError] = useState('')

  // Company tax profile
  const [salesConfig, setSalesConfig] = useState(null)

  // Invoice list & filters
  const [invoices, setInvoices] = useState([])
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const [searchTerm, setSearchTerm] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [sourceFilter, setSourceFilter] = useState('')
  const [paymentModeFilter, setPaymentModeFilter] = useState('')
  const [customerFilter, setCustomerFilter] = useState('')
  const [fromDate, setFromDate] = useState('')
  const [toDate, setToDate] = useState('')

  // Master data for manual entry & filters
  const [customers, setCustomers] = useState([])
  const [products, setProducts] = useState([])
  const [packagingUnits, setPackagingUnits] = useState([])
  const [productPrices, setProductPrices] = useState([])
  const [warehouses, setWarehouses] = useState([])
  const [salesmen, setSalesmen] = useState([])

  // View & PDF modals
  const [selectedInvoice, setSelectedInvoice] = useState(null)
  const [collectModalState, setCollectModalState] = useState(null)
  const [thermalPreviewInvoice, setThermalPreviewInvoice] = useState(null)
  const [pdfPreviewUrl, setPdfPreviewUrl] = useState(null)
  const [pdfLoading, setPdfLoading] = useState(false)
  const [downloadingId, setDownloadingId] = useState(null)
  const [attachmentLoading, setAttachmentLoading] = useState(false)

  // Company Tax Config modal
  const [showConfigModal, setShowConfigModal] = useState(false)
  const [configForm, setConfigForm] = useState({
    company_name: '',
    company_address: '',
    company_phone: '',
    company_email: '',
    company_trn: '',
    is_trn_verified: true,
  })
  const [savingConfig, setSavingConfig] = useState(false)

  // Manual Invoice Create / Edit modal state
  const [showManualModal, setShowManualModal] = useState(false)
  const [editingInvoice, setEditingInvoice] = useState(null)
  const [manualSubmitting, setManualSubmitting] = useState(false)
  const [manualError, setManualError] = useState('')
  const [numberCheckStatus, setNumberCheckStatus] = useState(null)
  const [customerOrders, setCustomerOrders] = useState([])
  const [customerUnallocatedPayments, setCustomerUnallocatedPayments] = useState([])

  const [manualForm, setManualForm] = useState({
    invoice_number: '',
    invoice_date: new Date().toISOString().split('T')[0],
    customer_id: '',
    manual_entry_reason: '',
    notes: '',
    customer_trn: '',
    attachment: null,
    stock_treatment: '',
    stock_source_type: 'WAREHOUSE',
    warehouse_id: '',
    salesman_id: '',
    sales_order_id: '',
    confirm_already_deducted: false,
    payment_mode: 'CREDIT',
    paid_amount: '',
    payment_date: new Date().toISOString().split('T')[0],
    payment_reference: '',
    existing_payment_id: '',
    edit_reason: '',
    idempotency_key: generateIdempotencyKey(),
  })
  const [manualItems, setManualItems] = useState([])

  // Reconcile modal (Scenario C)
  const [reconcileTarget, setReconcileTarget] = useState(null)
  const [reconcileForm, setReconcileForm] = useState({
    external_reference: '',
    reason: '',
    attachment: null,
  })
  const [reconcileSubmitting, setReconcileSubmitting] = useState(false)
  const [reconcileError, setReconcileError] = useState('')

  const loadConfig = useCallback(async () => {
    try {
      const cfg = await salesApi.getSalesConfig()
      setSalesConfig(cfg)
    } catch {
      // ignore non-fatal
    }
  }, [])

  const loadMasterData = useCallback(async () => {
    try {
      const [custRes, prodRes, pkgRes, priceRes, whRes] = await Promise.allSettled([
        customerApi.getCustomers({ is_active: true }),
        productApi.getProducts({ is_active: true }),
        productApi.getPackagingUnits(),
        productApi.getProductPrices({ is_active: true }),
        inventoryApi.getWarehouses({ is_active: true }),
      ])

      if (custRes.status === 'fulfilled') {
        const list = Array.isArray(custRes.value) ? custRes.value : custRes.value?.results || []
        setCustomers(list)
      }
      if (prodRes.status === 'fulfilled') {
        const list = Array.isArray(prodRes.value) ? prodRes.value : prodRes.value?.results || []
        setProducts(list)
      }
      if (pkgRes.status === 'fulfilled') {
        const list = Array.isArray(pkgRes.value) ? pkgRes.value : pkgRes.value?.results || []
        setPackagingUnits(list)
      }
      if (priceRes.status === 'fulfilled') {
        const list = Array.isArray(priceRes.value) ? priceRes.value : priceRes.value?.results || []
        setProductPrices(list)
      }
      if (whRes.status === 'fulfilled') {
        const list = Array.isArray(whRes.value) ? whRes.value : whRes.value?.results || []
        setWarehouses(list)
      }

      if (canManageManual) {
        const [usersRes, vanBalRes] = await Promise.allSettled([
          authApi.listUsers(),
          inventoryApi.getSalesmanBalances(),
        ])
        if (usersRes.status === 'fulfilled') {
          const uList = Array.isArray(usersRes.value) ? usersRes.value : usersRes.value?.results || []
          setSalesmen(uList.filter((u) => u.role === 'SALESMAN' && u.is_active))
        } else if (vanBalRes.status === 'fulfilled' && Array.isArray(vanBalRes.value)) {
          const map = new Map()
          vanBalRes.value.forEach((b) => {
            if (b.salesman_id && !map.has(b.salesman_id)) {
              map.set(b.salesman_id, {
                id: b.salesman_id,
                full_name: b.salesman_name,
                email: b.salesman_email,
              })
            }
          })
          setSalesmen(Array.from(map.values()))
        }
      }
    } catch {
      // handled per section
    }
  }, [canManageManual])

  const loadInvoices = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const params = {}
      if (searchTerm) params.search = searchTerm
      if (statusFilter) params.status = statusFilter
      if (sourceFilter) params.source = sourceFilter
      if (paymentModeFilter) params.payment_mode = paymentModeFilter
      if (customerFilter) params.customer_id = customerFilter
      if (fromDate) params.from_date = fromDate
      if (toDate) params.to_date = toDate

      const data = await salesApi.getInvoices(params)
      const list = Array.isArray(data) ? data : data.results || []
      setInvoices(list)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load tax invoices.')
    } finally {
      setLoading(false)
    }
  }, [searchTerm, statusFilter, sourceFilter, paymentModeFilter, customerFilter, fromDate, toDate])

  useEffect(() => {
    loadConfig()
    loadMasterData()
  }, [loadConfig, loadMasterData])

  useEffect(() => {
    loadInvoices()
  }, [loadInvoices])

  // Load customer sales orders & unallocated payments when customer changes in Manual Form
  useEffect(() => {
    if (!showManualModal || !manualForm.customer_id) {
      setCustomerOrders([])
      setCustomerUnallocatedPayments([])
      return
    }
    let cancelled = false
    Promise.allSettled([
      salesApi.getOrders({ customer_id: manualForm.customer_id }),
      paymentsApi.getPayments({ customer_id: manualForm.customer_id, status: 'CONFIRMED' }),
    ]).then(([ordersRes, payRes]) => {
      if (cancelled) return
      if (ordersRes.status === 'fulfilled') {
        const list = Array.isArray(ordersRes.value)
          ? ordersRes.value
          : ordersRes.value?.results || []
        setCustomerOrders(list.filter((o) => o.status !== 'CANCELLED'))
      }
      if (payRes.status === 'fulfilled') {
        const list = Array.isArray(payRes.value) ? payRes.value : payRes.value?.results || []
        setCustomerUnallocatedPayments(
          list.filter((p) => Number(p.unallocated_amount || 0) > 0)
        )
      }
    })
    return () => {
      cancelled = true
    }
  }, [showManualModal, manualForm.customer_id])

  // Check if selected SalesOrder already has an active invoice (Scenario C detection)
  const existingInvoiceForLinkedOrder = useMemo(() => {
    if (!manualForm.sales_order_id) return null
    return invoices.find(
      (inv) =>
        String(inv.sales_order) === String(manualForm.sales_order_id) &&
        inv.status !== 'CANCELLED'
    )
  }, [manualForm.sales_order_id, invoices])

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

  const handleCheckInvoiceNumber = async (val, excludeId = null) => {
    const clean = (val || '').trim()
    if (!clean) {
      setNumberCheckStatus(null)
      return
    }
    try {
      const res = await salesApi.checkInvoiceNumber(clean, excludeId)
      setNumberCheckStatus(res)
    } catch {
      setNumberCheckStatus(null)
    }
  }

  const openCreateManualModal = () => {
    setEditingInvoice(null)
    setManualError('')
    setNumberCheckStatus(null)
    const defaultCustId = customers[0]?.id || ''
    const defaultProdId = products[0]?.id || ''
    const defaultPkgId = packagingUnits[0]?.id || ''
    setManualForm({
      invoice_number: '',
      invoice_date: new Date().toISOString().split('T')[0],
      customer_id: defaultCustId,
      manual_entry_reason: '',
      notes: '',
      customer_trn: customers[0]?.trn || '',
      attachment: null,
      stock_treatment: '',
      stock_source_type: 'WAREHOUSE',
      warehouse_id: warehouses[0]?.id || '',
      salesman_id: salesmen[0]?.id || '',
      sales_order_id: '',
      confirm_already_deducted: false,
      payment_mode: 'CREDIT',
      paid_amount: '',
      payment_date: new Date().toISOString().split('T')[0],
      payment_reference: '',
      existing_payment_id: '',
      edit_reason: '',
      idempotency_key: generateIdempotencyKey(),
    })
    setManualItems([
      {
        product_id: defaultProdId,
        packaging_unit_id: defaultPkgId,
        quantity: 1,
        unit_price: lookupPrice(defaultProdId, defaultPkgId) || '',
        discount: '0.00',
        tax_rate: '5.00',
      },
    ])
    setShowManualModal(true)
  }

  const openEditManualModal = (inv) => {
    setEditingInvoice(inv)
    setManualError('')
    setNumberCheckStatus(null)
    setManualForm({
      invoice_number: inv.invoice_number,
      invoice_date: inv.invoice_date,
      customer_id: inv.customer,
      manual_entry_reason: inv.manual_entry_reason || '',
      notes: inv.notes || '',
      customer_trn: inv.customer_trn || '',
      attachment: null,
      stock_treatment: inv.stock_treatment,
      stock_source_type: inv.stock_salesman ? 'SALESMAN' : 'WAREHOUSE',
      warehouse_id: inv.stock_warehouse || '',
      salesman_id: inv.stock_salesman || '',
      sales_order_id: inv.sales_order || '',
      confirm_already_deducted: true,
      payment_mode: 'CREDIT',
      paid_amount: '',
      payment_date: inv.invoice_date,
      payment_reference: '',
      existing_payment_id: '',
      edit_reason: '',
      idempotency_key: generateIdempotencyKey(),
    })
    setManualItems(
      (inv.items || []).map((itm) => ({
        product_id: itm.product || '',
        packaging_unit_id: itm.packaging_unit || '',
        quantity: itm.quantity,
        unit_price: itm.unit_price,
        discount: itm.discount || '0.00',
        tax_rate: itm.tax_rate || '5.00',
      }))
    )
    setShowManualModal(true)
  }

  const handleManualItemChange = (index, field, value) => {
    setManualItems((prev) => {
      const updated = [...prev]
      const current = { ...updated[index], [field]: value }
      if (field === 'product_id' || field === 'packaging_unit_id') {
        const pId = field === 'product_id' ? value : current.product_id
        const uId = field === 'packaging_unit_id' ? value : current.packaging_unit_id
        const autoPrice = lookupPrice(pId, uId)
        if (autoPrice) {
          current.unit_price = autoPrice
        }
      }
      updated[index] = current
      return updated
    })
  }

  const handleAddManualItem = () => {
    const defaultProdId = products[0]?.id || ''
    const defaultPkgId = packagingUnits[0]?.id || ''
    setManualItems((prev) => [
      ...prev,
      {
        product_id: defaultProdId,
        packaging_unit_id: defaultPkgId,
        quantity: 1,
        unit_price: lookupPrice(defaultProdId, defaultPkgId) || '',
        discount: '0.00',
        tax_rate: '5.00',
      },
    ])
  }

  const handleRemoveManualItem = (index) => {
    if (manualItems.length <= 1) return
    setManualItems((prev) => prev.filter((_, i) => i !== index))
  }

  const manualComputedLines = useMemo(() => {
    return manualItems.map((item) => {
      const qty = parseInt(item.quantity, 10) || 0
      const price = parseFloat(item.unit_price) || 0
      const disc = parseFloat(item.discount) || 0
      const rate = item.tax_rate === '' || item.tax_rate === null ? 5.0 : parseFloat(item.tax_rate)

      const gross = round2(qty * price)
      const taxable = round2(Math.max(0, gross - disc))
      const tax = round2(taxable * (rate / 100))
      const total = round2(taxable + tax)

      const prod = products.find((p) => p.id === item.product_id)
      const pkg = packagingUnits.find((u) => u.id === item.packaging_unit_id)
      const eggsPerUnit = pkg ? pkg.eggs_per_unit : 1
      const baseEggs = qty * eggsPerUnit

      return {
        gross,
        discount: disc,
        taxable,
        tax,
        total,
        baseEggs,
        eggType: prod?.egg_type_display || '',
        eggSize: prod?.size_display || '',
      }
    })
  }, [manualItems, products, packagingUnits])

  const manualTotals = useMemo(() => {
    let subtotal = 0
    let discount = 0
    let taxable = 0
    let tax = 0
    let total = 0
    manualComputedLines.forEach((l) => {
      subtotal = round2(subtotal + l.gross)
      discount = round2(discount + l.discount)
      taxable = round2(taxable + l.taxable)
      tax = round2(tax + l.tax)
      total = round2(total + l.total)
    })
    return { subtotal, discount, taxable, tax, total }
  }, [manualComputedLines])

  const manualPaymentPreview = useMemo(() => {
    if (manualForm.payment_mode === 'CREDIT' || manualForm.payment_mode === 'UNPAID') {
      return { paid: 0, outstanding: manualTotals.total, statusLabel: 'Issued (Unpaid / Credit)' }
    }
    if (manualForm.payment_mode === 'ALREADY_RECORDED') {
      const selPay = customerUnallocatedPayments.find(
        (p) => String(p.id) === String(manualForm.existing_payment_id)
      )
      const avail = selPay ? Number(selPay.unallocated_amount || 0) : 0
      const paid = round2(Math.min(avail, manualTotals.total))
      const outstanding = round2(Math.max(0, manualTotals.total - paid))
      const statusLabel =
        paid <= 0 ? 'Issued' : outstanding === 0 ? 'Paid' : 'Partially Paid'
      return { paid, outstanding, statusLabel }
    }
    const rawPaid =
      manualForm.paid_amount === '' || manualForm.paid_amount === null
        ? manualTotals.total
        : parseFloat(manualForm.paid_amount) || 0
    const paid = round2(Math.max(0, rawPaid))
    const outstanding = round2(Math.max(0, manualTotals.total - paid))
    const statusLabel =
      paid <= 0 ? 'Issued' : outstanding === 0 ? 'Paid' : 'Partially Paid'
    return { paid, outstanding, statusLabel }
  }, [manualForm.payment_mode, manualForm.paid_amount, manualForm.existing_payment_id, manualTotals.total, customerUnallocatedPayments])

  const handleManualSubmit = async (e) => {
    e.preventDefault()
    setManualError('')

    if (!manualForm.invoice_number.trim()) {
      setManualError('Manual invoice number is required.')
      return
    }
    if (numberCheckStatus && numberCheckStatus.available === false) {
      setManualError(numberCheckStatus.message || 'Duplicate invoice number.')
      return
    }

    if (editingInvoice) {
      if (!manualForm.edit_reason.trim()) {
        setManualError('Please provide an audit reason for editing this manual invoice.')
        return
      }
      setManualSubmitting(true)
      try {
        const payload = new FormData()
        payload.append('invoice_number', manualForm.invoice_number.trim())
        payload.append('invoice_date', manualForm.invoice_date)
        payload.append('manual_entry_reason', manualForm.manual_entry_reason.trim())
        payload.append('notes', manualForm.notes.trim())
        payload.append('customer_trn', manualForm.customer_trn.trim())
        payload.append('edit_reason', manualForm.edit_reason.trim())
        if (editingInvoice.stock_treatment !== 'DEDUCT_NOW') {
          payload.append(
            'items',
            JSON.stringify(
              manualItems.map((i) => ({
                product_id: i.product_id,
                packaging_unit_id: i.packaging_unit_id || null,
                quantity: parseInt(i.quantity, 10),
                unit_price: parseFloat(i.unit_price).toFixed(2),
                discount: parseFloat(i.discount || 0).toFixed(2),
                tax_rate: parseFloat(i.tax_rate || 5.0).toFixed(2),
              }))
            )
          )
        }
        if (manualForm.attachment) {
          payload.append('attachment', manualForm.attachment)
        }

        const updated = await salesApi.updateManualInvoice(editingInvoice.id, payload)
        setShowManualModal(false)
        setSuccessMessage(`Manual invoice ${updated.invoice_number} updated with audit log.`)
        setTimeout(() => setSuccessMessage(''), 5000)
        loadInvoices()
      } catch (err) {
        const d = err.response?.data
        setManualError(
          d?.invoice_number?.[0] ||
            d?.edit_reason?.[0] ||
            d?.items?.[0] ||
            d?.detail ||
            (typeof d === 'object' ? JSON.stringify(d) : 'Failed to update manual invoice.')
        )
      } finally {
        setManualSubmitting(false)
      }
      return
    }

    // Create new manual invoice validation
    if (!manualForm.customer_id) {
      setManualError('Please select a customer.')
      return
    }
    if (!manualForm.manual_entry_reason.trim()) {
      setManualError('Please provide the reason for manual invoice entry.')
      return
    }
    if (!manualForm.stock_treatment) {
      setManualError(
        'Please explicitly select whether egg stock should be deducted now or was already deducted.'
      )
      return
    }
    if (manualForm.stock_treatment === 'DEDUCT_NOW') {
      if (manualForm.stock_source_type === 'WAREHOUSE' && !manualForm.warehouse_id) {
        setManualError('Please select a source warehouse for stock deduction.')
        return
      }
      if (manualForm.stock_source_type === 'SALESMAN' && !manualForm.salesman_id) {
        setManualError('Please select a salesman van for stock deduction.')
        return
      }
    } else {
      if (existingInvoiceForLinkedOrder) {
        setManualError(
          `Sales Order already has invoice ${existingInvoiceForLinkedOrder.invoice_number}. Click "Reconcile onto Existing Invoice" instead of creating a duplicate.`
        )
        return
      }
      if (!manualForm.sales_order_id && !manualForm.confirm_already_deducted) {
        setManualError(
          'Please confirm that stock was already deducted elsewhere or link an existing sales order.'
        )
        return
      }
    }
    if (manualItems.some((i) => !i.product_id)) {
      setManualError('Please select an egg product for every line item.')
      return
    }
    if (manualItems.some((i) => !i.unit_price || parseFloat(i.unit_price) <= 0)) {
      setManualError('Please enter a valid selling price (> 0) for every line item.')
      return
    }
    if (
      manualForm.payment_mode === 'ALREADY_RECORDED' &&
      !manualForm.existing_payment_id
    ) {
      setManualError('Please select the existing confirmed payment to allocate, or choose Credit / Unpaid.')
      return
    }

    setManualSubmitting(true)
    try {
      const payload = new FormData()
      payload.append('invoice_number', manualForm.invoice_number.trim())
      payload.append('invoice_date', manualForm.invoice_date)
      payload.append('customer_id', manualForm.customer_id)
      payload.append('manual_entry_reason', manualForm.manual_entry_reason.trim())
      payload.append('notes', manualForm.notes.trim())
      payload.append('stock_treatment', manualForm.stock_treatment)
      payload.append('idempotency_key', manualForm.idempotency_key)

      if (manualForm.stock_treatment === 'DEDUCT_NOW') {
        if (manualForm.stock_source_type === 'WAREHOUSE') {
          payload.append('warehouse_id', manualForm.warehouse_id)
        } else {
          payload.append('salesman_id', manualForm.salesman_id)
        }
      } else {
        if (manualForm.sales_order_id) {
          payload.append('sales_order_id', manualForm.sales_order_id)
        }
        payload.append(
          'confirm_already_deducted',
          manualForm.confirm_already_deducted ? 'true' : 'false'
        )
      }

      payload.append('payment_mode', manualForm.payment_mode)
      if (['CASH', 'CARD', 'BANK_TRANSFER'].includes(manualForm.payment_mode)) {
        const payVal =
          manualForm.paid_amount === '' ? manualTotals.total.toFixed(2) : parseFloat(manualForm.paid_amount).toFixed(2)
        payload.append('paid_amount', payVal)
        payload.append('payment_date', manualForm.payment_date || manualForm.invoice_date)
        if (manualForm.payment_reference.trim()) {
          payload.append('payment_reference', manualForm.payment_reference.trim())
        }
      } else if (manualForm.payment_mode === 'ALREADY_RECORDED' && manualForm.existing_payment_id) {
        payload.append('existing_payment_id', manualForm.existing_payment_id)
      }

      payload.append(
        'items',
        JSON.stringify(
          manualItems.map((i) => ({
            product_id: i.product_id,
            packaging_unit_id: i.packaging_unit_id || null,
            quantity: parseInt(i.quantity, 10),
            unit_price: parseFloat(i.unit_price).toFixed(2),
            discount: parseFloat(i.discount || 0).toFixed(2),
            tax_rate: parseFloat(i.tax_rate || 5.0).toFixed(2),
          }))
        )
      )

      if (manualForm.attachment) {
        payload.append('attachment', manualForm.attachment)
      }

      const created = await salesApi.createManualInvoice(payload)
      setShowManualModal(false)
      setSuccessMessage(`Manual Tax Invoice ${created.invoice_number} saved successfully.`)
      setTimeout(() => setSuccessMessage(''), 5000)
      loadInvoices()
    } catch (err) {
      const d = err.response?.data
      setManualError(
        d?.invoice_number?.[0] ||
          d?.sales_order_id?.[0] ||
          d?.stock_treatment?.[0] ||
          d?.confirm_already_deducted?.[0] ||
          d?.items?.[0] ||
          d?.paid_amount?.[0] ||
          d?.attachment?.[0] ||
          d?.detail ||
          (typeof d === 'object' ? JSON.stringify(d) : 'Failed to create manual invoice.')
      )
    } finally {
      setManualSubmitting(false)
    }
  }

  const openReconcileModal = (inv, prefillRef = '', prefillReason = '') => {
    setReconcileTarget(inv)
    setReconcileError('')
    setReconcileForm({
      external_reference: prefillRef || inv.external_reference || '',
      reason: prefillReason || 'Reconciled handwritten paper invoice onto existing CRM sale.',
      attachment: null,
    })
  }

  const handleReconcileSubmit = async (e) => {
    e.preventDefault()
    if (!reconcileTarget) return
    setReconcileError('')
    setReconcileSubmitting(true)
    try {
      const payload = new FormData()
      payload.append('external_reference', reconcileForm.external_reference.trim())
      payload.append('reason', reconcileForm.reason.trim())
      if (reconcileForm.attachment) {
        payload.append('attachment', reconcileForm.attachment)
      }
      const updated = await salesApi.reconcileManualInvoice(reconcileTarget.id, payload)
      setReconcileTarget(null)
      setShowManualModal(false)
      setSuccessMessage(
        `Handwritten reference '${updated.external_reference}' reconciled onto ${updated.invoice_number} without duplicating sales or stock.`
      )
      setTimeout(() => setSuccessMessage(''), 6000)
      loadInvoices()
    } catch (err) {
      const d = err.response?.data
      setReconcileError(
        d?.invoice_number?.[0] ||
          d?.external_reference?.[0] ||
          d?.reason?.[0] ||
          d?.detail ||
          (typeof d === 'object' ? JSON.stringify(d) : 'Failed to reconcile invoice.')
      )
    } finally {
      setReconcileSubmitting(false)
    }
  }

  // Download PDF
  const handleDownload = async (invoice) => {
    setDownloadingId(invoice.id)
    try {
      await salesApi.downloadInvoicePdf(invoice.id, invoice.invoice_number)
    } catch {
      alert('Failed to generate PDF. Please try again.')
    } finally {
      setDownloadingId(null)
    }
  }

  // Preview PDF in modal
  const handlePreviewPdf = async (invoice) => {
    setPdfLoading(true)
    try {
      const url = await salesApi.getInvoicePdfUrl(invoice.id)
      setPdfPreviewUrl({ url, invoiceNumber: invoice.invoice_number, id: invoice.id })
    } catch {
      alert('Failed to render PDF preview.')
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

  const handleOpenAttachment = async (invoice) => {
    setAttachmentLoading(true)
    try {
      const url = await salesApi.getInvoiceAttachmentUrl(invoice.id)
      window.open(url, '_blank', 'noopener,noreferrer')
    } catch {
      alert('Failed to open handwritten invoice attachment.')
    } finally {
      setAttachmentLoading(false)
    }
  }

  const openConfigModal = () => {
    setConfigForm({
      company_name: salesConfig?.company_name || '',
      company_address: salesConfig?.company_address || '',
      company_phone: salesConfig?.company_phone || '',
      company_email: salesConfig?.company_email || '',
      company_trn: salesConfig?.company_trn || '',
      is_trn_verified: salesConfig?.is_trn_verified ?? true,
    })
    setShowConfigModal(true)
  }

  const handleSaveConfig = async (e) => {
    e.preventDefault()
    setSavingConfig(true)
    try {
      const updated = await salesApi.updateSalesConfig(configForm)
      setSalesConfig(updated)
      setShowConfigModal(false)
      setSuccessMessage('Company tax profile and verified TRN updated.')
      setTimeout(() => setSuccessMessage(''), 4000)
    } catch (err) {
      alert(err.response?.data?.error || 'Failed to update company tax configuration.')
    } finally {
      setSavingConfig(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header & Two Creation Workflows */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2.5">
            <FileText className="text-purple-600" size={28} />
            Commercial Tax Invoices (UAE VAT)
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Unified invoice ledger for Automatic &amp; Manual UAE 5% VAT Tax Invoices —{' '}
            <span className="font-mono font-semibold text-slate-700">
              TRN: {salesConfig?.company_trn || 'Loading...'}
            </span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={loadInvoices}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-50 transition shadow-sm"
          >
            <RefreshCw size={15} className={loading ? 'animate-spin' : ''} />
            Refresh
          </button>

          {canManageManual && (
            <>
              <Link
                to="/direct-sales"
                className="inline-flex items-center gap-1.5 px-3.5 py-2 text-sm font-semibold text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-lg hover:bg-emerald-100 transition shadow-sm"
                title="Automatic Invoice via Direct Van Sale"
              >
                <Zap size={15} />
                Automatic: Van Sale
              </Link>

              <Link
                to="/orders"
                className="inline-flex items-center gap-1.5 px-3.5 py-2 text-sm font-semibold text-blue-800 bg-blue-50 border border-blue-200 rounded-lg hover:bg-blue-100 transition shadow-sm"
                title="Automatic Invoice via Order Delivery"
              >
                <ShoppingCart size={15} />
                Automatic: Orders
              </Link>

              <button
                onClick={openCreateManualModal}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-sm font-semibold text-white bg-purple-600 hover:bg-purple-700 rounded-lg transition shadow-sm cursor-pointer"
              >
                <Plus size={16} />
                Manual Invoice Entry
              </button>
            </>
          )}
        </div>
      </div>

      {errorMessage && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 text-red-700 text-sm">
          <AlertCircle size={20} className="shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {successMessage && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl flex items-center gap-3 text-emerald-800 text-sm">
          <CheckCircle2 size={20} className="shrink-0" />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Tax Compliance & Configurable TRN Banner */}
      <div className="p-4 bg-purple-50/70 border border-purple-200 rounded-xl flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-purple-900">
        <div className="flex items-center gap-3">
          <ShieldCheck size={20} className="text-purple-700 shrink-0" />
          <div>
            <span className="font-bold">{salesConfig?.company_name || 'Jadeed Al Jazeera Egg Trading LLC'}</span> —{' '}
            All automatic and manual invoices follow UAE 5% VAT rules with frozen line snapshots and full audit trails.
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <div className="font-mono font-semibold bg-white px-2.5 py-1 rounded border border-purple-200 flex items-center gap-1.5">
            <span>TRN: {salesConfig?.company_trn || '—'}</span>
            {salesConfig?.is_trn_verified ? (
              <span className="text-[10px] font-sans font-bold text-emerald-700 bg-emerald-50 px-1.5 py-0.5 rounded">
                Verified
              </span>
            ) : (
              <span className="text-[10px] font-sans font-bold text-amber-700 bg-amber-50 px-1.5 py-0.5 rounded">
                Unverified
              </span>
            )}
          </div>
          {canEditTaxConfig && (
            <button
              onClick={openConfigModal}
              className="inline-flex items-center gap-1 px-2.5 py-1 bg-white hover:bg-purple-100 border border-purple-200 rounded font-semibold text-purple-800 transition cursor-pointer"
            >
              <Settings size={13} />
              Verify TRN
            </button>
          )}
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm grid grid-cols-1 md:grid-cols-7 gap-3">
        <div className="relative md:col-span-2">
          <Search size={16} className="absolute left-3 top-3 text-slate-400" />
          <input
            type="text"
            placeholder="Search invoice #, paper ref, customer, order..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-purple-500"
          />
        </div>

        <select
          value={customerFilter}
          onChange={(e) => setCustomerFilter(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-purple-500"
        >
          <option value="">All Customers</option>
          {customers.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name} ({c.customer_code})
            </option>
          ))}
        </select>

        <select
          value={sourceFilter}
          onChange={(e) => setSourceFilter(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-purple-500"
        >
          <option value="">All Sources</option>
          <option value="AUTOMATIC">Automatic</option>
          <option value="MANUAL">Manual Entry</option>
        </select>

        <select
          value={paymentModeFilter}
          onChange={(e) => setPaymentModeFilter(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-purple-500"
        >
          <option value="">All Payment Modes</option>
          <option value="CASH">Cash</option>
          <option value="CREDIT">Credit</option>
          <option value="CARD">Card / POS</option>
          <option value="BANK_TRANSFER">Bank Transfer</option>
        </select>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-purple-500"
        >
          <option value="">All Statuses</option>
          <option value="ISSUED">Issued (Unpaid)</option>
          <option value="PARTIALLY_PAID">Partially Paid</option>
          <option value="PAID">Paid</option>
          <option value="CANCELLED">Cancelled</option>
        </select>

        <div className="flex items-center gap-1.5">
          <input
            type="date"
            value={fromDate}
            onChange={(e) => setFromDate(e.target.value)}
            title="From Date"
            className="w-full px-2 py-2 text-xs border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-purple-500"
          />
          <input
            type="date"
            value={toDate}
            onChange={(e) => setToDate(e.target.value)}
            title="To Date"
            className="w-full px-2 py-2 text-xs border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-purple-500"
          />
        </div>
      </div>

      {/* Invoices Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-500 flex flex-col items-center justify-center gap-2">
            <Loader2 className="animate-spin text-purple-600" size={28} />
            <span className="text-sm">Loading tax invoices...</span>
          </div>
        ) : invoices.length === 0 ? (
          <div className="p-12 text-center text-slate-400">
            No tax invoices found matching your filters.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50 text-slate-700 text-xs uppercase font-semibold border-b border-slate-100">
                <tr>
                  <th className="px-4 py-3.5">Tax Invoice</th>
                  <th className="px-4 py-3.5">Source</th>
                  <th className="px-4 py-3.5">Customer</th>
                  <th className="px-4 py-3.5">Payment / Status</th>
                  <th className="px-4 py-3.5 text-right">Taxable</th>
                  <th className="px-4 py-3.5 text-right">VAT 5%</th>
                  <th className="px-4 py-3.5 text-right">Total (AED)</th>
                  <th className="px-4 py-3.5 text-right">Paid / Due</th>
                  <th className="px-4 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {invoices.map((inv) => (
                  <tr key={inv.id} className="hover:bg-slate-50 transition">
                    <td className="px-4 py-3.5 font-semibold text-slate-900">
                      <div className="flex items-center gap-1.5">
                        <span>{inv.invoice_number}</span>
                        {inv.attachment && (
                          <Paperclip size={13} className="text-purple-600" title="Has handwritten attachment" />
                        )}
                      </div>
                      <div className="text-[11px] font-normal text-slate-400">
                        {inv.invoice_date}
                        {inv.order_number ? ` • ${inv.order_number}` : ''}
                      </div>
                      {inv.external_reference && (
                        <div className="text-[11px] font-mono text-amber-700">
                          Paper Ref: {inv.external_reference}
                        </div>
                      )}
                    </td>

                    <td className="px-4 py-3.5">
                      {getSourceBadge(inv.source, inv.source_display)}
                    </td>

                    <td className="px-4 py-3.5">
                      <div className="font-medium text-slate-800">{inv.customer_name}</div>
                      <div className="text-xs text-slate-400">
                        {inv.customer_phone || inv.customer_area}
                        {inv.customer_trn ? ` • TRN ${inv.customer_trn}` : ''}
                      </div>
                    </td>

                    <td className="px-4 py-3.5">
                      <div className="flex flex-col items-start gap-1">
                        {getPaymentBadge(inv.payment_mode, inv.payment_mode_display)}
                        {getStatusBadge(inv.status, inv.status_display)}
                      </div>
                    </td>

                    <td className="px-4 py-3.5 text-right text-xs text-slate-700 font-mono">
                      {parseFloat(inv.taxable_amount).toFixed(2)}
                    </td>

                    <td className="px-4 py-3.5 text-right text-xs text-slate-700 font-mono">
                      {parseFloat(inv.tax_amount).toFixed(2)}
                    </td>

                    <td className="px-4 py-3.5 text-right font-bold text-slate-900">
                      AED {parseFloat(inv.total_amount).toFixed(2)}
                    </td>

                    <td className="px-4 py-3.5 text-right text-xs">
                      <div className="text-emerald-700 font-semibold">
                        Paid: {parseFloat(inv.total_paid || 0).toFixed(2)}
                      </div>
                      <div className={Number(inv.outstanding_balance || 0) > 0 ? 'text-amber-700 font-semibold' : 'text-slate-400'}>
                        Due: {parseFloat(inv.outstanding_balance || 0).toFixed(2)}
                      </div>
                    </td>

                    <td className="px-4 py-3.5 text-right space-x-1.5 whitespace-nowrap">
                      <button
                        onClick={() => setSelectedInvoice(inv)}
                        className="inline-flex items-center gap-1 px-2 py-1 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded transition cursor-pointer"
                        title="Inspect details & audit log"
                      >
                        <Eye size={13} />
                        View
                      </button>

                      <button
                        onClick={() => handlePreviewPdf(inv)}
                        disabled={pdfLoading}
                        className="inline-flex items-center gap-1 px-2 py-1 text-xs font-medium text-purple-700 bg-purple-50 hover:bg-purple-100 rounded transition cursor-pointer"
                        title="Preview & Print PDF"
                      >
                        <Printer size={13} />
                        Print
                      </button>
                      {inv.status !== 'CANCELLED' &&
                        Number(inv.outstanding_balance) > 0 &&
                        ['OWNER', 'ACCOUNTANT', 'SALESMAN', 'MANAGER'].includes(user?.role) && (
                          <button
                            onClick={() => setCollectModalState({ invoice: inv, historyOnly: false })}
                            className="inline-flex items-center gap-1 px-2 py-1 text-xs font-semibold text-emerald-700 bg-emerald-50 hover:bg-emerald-100 rounded transition cursor-pointer"
                            title="Collect Payment"
                          >
                            <Banknote size={13} />
                            Collect
                          </button>
                        )}
                      {Number(inv.paid_amount || 0) > 0 &&
                        Number(inv.outstanding_balance) <= 0 &&
                        ['OWNER', 'ACCOUNTANT', 'SALESMAN', 'MANAGER'].includes(user?.role) && (
                          <button
                            onClick={() => setCollectModalState({ invoice: inv, historyOnly: true })}
                            className="inline-flex items-center gap-1 px-2 py-1 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded transition cursor-pointer"
                            title="Payment History & Reprint Receipt"
                          >
                            <Banknote size={13} />
                            Receipts
                          </button>
                        )}

                      <button
                        onClick={() => handleDownload(inv)}
                        disabled={downloadingId === inv.id}
                        className="inline-flex items-center gap-1 px-2 py-1 text-xs font-semibold text-white bg-purple-600 hover:bg-purple-700 rounded transition shadow-2xs cursor-pointer"
                        title="Download PDF"
                      >
                        {downloadingId === inv.id ? (
                          <Loader2 size={13} className="animate-spin" />
                        ) : (
                          <Download size={13} />
                        )}
                        PDF
                      </button>

                      {canManageManual && inv.source === 'MANUAL' && inv.status !== 'CANCELLED' && (
                        <button
                          onClick={() => openEditManualModal(inv)}
                          className="inline-flex items-center gap-1 px-2 py-1 text-xs font-medium text-amber-800 bg-amber-50 hover:bg-amber-100 rounded transition cursor-pointer"
                          title="Edit Manual Invoice"
                        >
                          <Edit3 size={13} />
                        </button>
                      )}

                      {canManageManual && inv.source === 'AUTOMATIC' && inv.status !== 'CANCELLED' && (
                        <button
                          onClick={() => openReconcileModal(inv)}
                          className="inline-flex items-center gap-1 px-2 py-1 text-xs font-medium text-blue-700 bg-blue-50 hover:bg-blue-100 rounded transition cursor-pointer"
                          title="Link / Reconcile handwritten reference"
                        >
                          <Link2 size={13} />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Inspect Invoice Snapshot & Audit Modal */}
      {selectedInvoice && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl max-w-3xl w-full p-6 space-y-5 shadow-2xl max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <div className="flex items-center gap-2 flex-wrap">
                  <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
                    <FileText size={20} className="text-purple-600" />
                    Tax Invoice: {selectedInvoice.invoice_number}
                  </h3>
                  {getSourceBadge(selectedInvoice.source, selectedInvoice.source_display)}
                  {getPaymentBadge(selectedInvoice.payment_mode, selectedInvoice.payment_mode_display)}
                  {getStatusBadge(selectedInvoice.status, selectedInvoice.status_display)}
                </div>
                <div className="text-xs text-slate-500 mt-1">
                  Invoice Date: {selectedInvoice.invoice_date}
                  {selectedInvoice.order_number ? ` • Order ${selectedInvoice.order_number}` : ''}
                  {selectedInvoice.external_reference ? ` • Paper Ref: ${selectedInvoice.external_reference}` : ''}
                </div>
              </div>
              <button
                onClick={() => setSelectedInvoice(null)}
                className="text-slate-400 hover:text-slate-600 p-1 cursor-pointer"
              >
                <X size={20} />
              </button>
            </div>

            {selectedInvoice.status === 'CANCELLED' && (
              <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-900 space-y-1">
                <div className="font-bold uppercase tracking-wider text-rose-700">
                  VOID / CANCELLED INVOICE
                </div>
                <div>
                  <strong>Cancelled By:</strong> {selectedInvoice.cancelled_by_name || 'Owner'}
                  {selectedInvoice.cancelled_at && (
                    <> • <strong>At:</strong> {new Date(selectedInvoice.cancelled_at).toLocaleString()}</>
                  )}
                </div>
                {selectedInvoice.cancellation_reason && (
                  <div>
                    <strong>Reason:</strong> {selectedInvoice.cancellation_reason}
                  </div>
                )}
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="p-3 bg-slate-50 rounded-lg">
                <span className="text-slate-400 block mb-0.5">Billed Customer:</span>
                <span className="font-semibold text-slate-800 text-sm block">
                  {selectedInvoice.customer_name}
                </span>
                <span className="text-slate-500 block">Phone: {selectedInvoice.customer_phone}</span>
                {selectedInvoice.customer_address && (
                  <span className="text-slate-500 block">{selectedInvoice.customer_address}</span>
                )}
                {selectedInvoice.customer_trn && (
                  <span className="text-slate-700 font-mono block mt-0.5">
                    Customer TRN: {selectedInvoice.customer_trn}
                  </span>
                )}
              </div>
              <div className="p-3 bg-slate-50 rounded-lg">
                <span className="text-slate-400 block mb-0.5">Issuer &amp; Audit Info:</span>
                <span className="font-semibold text-slate-800 text-sm block">
                  {selectedInvoice.company_name || salesConfig?.company_name}
                </span>
                <span className="text-slate-500 font-mono block">
                  TRN: {selectedInvoice.company_trn || salesConfig?.company_trn}
                </span>
                <span className="text-slate-500 block mt-0.5">
                  Created by: {selectedInvoice.created_by_name} • {new Date(selectedInvoice.created_at).toLocaleString()}
                </span>
                <span className="text-slate-500 block">
                  Stock: {selectedInvoice.stock_treatment_display}
                  {selectedInvoice.stock_warehouse_name ? ` (${selectedInvoice.stock_warehouse_name})` : ''}
                  {selectedInvoice.stock_salesman_name ? ` (${selectedInvoice.stock_salesman_name})` : ''}
                </span>
              </div>
            </div>

            {selectedInvoice.manual_entry_reason && (
              <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-900">
                <span className="font-bold">Manual / Reconciliation Reason:</span>{' '}
                {selectedInvoice.manual_entry_reason}
              </div>
            )}

            {selectedInvoice.attachment && (
              <div className="flex items-center justify-between p-3 bg-purple-50 border border-purple-200 rounded-lg text-xs">
                <div className="flex items-center gap-2 text-purple-900 font-medium">
                  <Paperclip size={15} />
                  <span>Handwritten Invoice Scan / Photo Attached</span>
                </div>
                <button
                  onClick={() => handleOpenAttachment(selectedInvoice)}
                  disabled={attachmentLoading}
                  className="px-3 py-1 bg-purple-600 text-white rounded font-semibold hover:bg-purple-700 cursor-pointer"
                >
                  {attachmentLoading ? 'Opening...' : 'View Attachment'}
                </button>
              </div>
            )}

            {/* Frozen snapshot line items */}
            <div className="space-y-2">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-700">
                Itemized Products &amp; Origin
              </h4>
              <div className="border border-slate-200 rounded-lg overflow-hidden">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-slate-700 font-semibold border-b border-slate-100">
                    <tr>
                      <th className="px-3 py-2">Product / Origin</th>
                      <th className="px-3 py-2 text-center">Unit</th>
                      <th className="px-3 py-2 text-center">Qty</th>
                      <th className="px-3 py-2 text-right">Price</th>
                      <th className="px-3 py-2 text-right">Disc</th>
                      <th className="px-3 py-2 text-right">VAT (5%)</th>
                      <th className="px-3 py-2 text-right">Total</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(selectedInvoice.items || []).map((item) => (
                      <tr key={item.id}>
                        <td className="px-3 py-2 font-medium text-slate-800">
                          {item.product_name}
                          <div className="text-[10px] text-slate-400">
                            {item.product_code}
                            {(item.egg_type || item.size) ? ` • ${[item.egg_type, item.size].filter(Boolean).join(' / ')}` : ''}
                            {item.country_of_origin_name ? ` • Origin: ${item.country_of_origin_name}` : ''}
                            {item.source_supplier_name ? ` • Supplier: ${item.source_supplier_name}` : ''}
                            {item.production_batch_number ? ` • Batch: ${item.production_batch_number}` : ''}
                          </div>
                        </td>
                        <td className="px-3 py-2 text-center text-slate-600">
                          {item.packaging_unit_name || 'Piece'}
                        </td>
                        <td className="px-3 py-2 text-center font-bold text-slate-900">
                          {item.quantity}
                          <div className="text-[10px] font-normal text-slate-400">
                            ({item.base_quantity?.toLocaleString()} eggs)
                          </div>
                        </td>
                        <td className="px-3 py-2 text-right">AED {parseFloat(item.unit_price).toFixed(2)}</td>
                        <td className="px-3 py-2 text-right text-emerald-600">
                          - {parseFloat(item.discount || 0).toFixed(2)}
                        </td>
                        <td className="px-3 py-2 text-right">AED {parseFloat(item.tax_amount).toFixed(2)}</td>
                        <td className="px-3 py-2 text-right font-bold text-slate-900">
                          AED {parseFloat(item.line_total).toFixed(2)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Financial & Payment summary */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="bg-slate-50 p-4 rounded-xl text-xs space-y-1.5">
                <div className="flex justify-between text-slate-600">
                  <span>Gross Subtotal:</span>
                  <span>AED {parseFloat(selectedInvoice.subtotal).toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>Discount:</span>
                  <span>- AED {parseFloat(selectedInvoice.discount_amount || 0).toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>Taxable Amount:</span>
                  <span>AED {parseFloat(selectedInvoice.taxable_amount).toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>UAE VAT (5%):</span>
                  <span>AED {parseFloat(selectedInvoice.tax_amount).toFixed(2)}</span>
                </div>
                <div className="border-t border-slate-200 pt-1.5 flex justify-between text-sm font-bold text-slate-900">
                  <span>Invoice Total:</span>
                  <span className="text-purple-700">AED {parseFloat(selectedInvoice.total_amount).toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-emerald-700 font-semibold">
                  <span>Total Paid:</span>
                  <span>AED {parseFloat(selectedInvoice.total_paid || 0).toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-amber-700 font-semibold">
                  <span>Balance Due:</span>
                  <span>AED {parseFloat(selectedInvoice.outstanding_balance || 0).toFixed(2)}</span>
                </div>
              </div>

              <div className="bg-slate-50 p-4 rounded-xl text-xs space-y-2">
                <h4 className="font-semibold text-slate-700 uppercase tracking-wider">Payment Allocations</h4>
                {(selectedInvoice.payment_allocations || []).length === 0 ? (
                  <p className="text-slate-400">No confirmed payment allocations yet.</p>
                ) : (
                  <div className="space-y-1.5">
                    {selectedInvoice.payment_allocations.map((al) => (
                      <div key={al.id} className="flex justify-between p-2 bg-white rounded border border-slate-200">
                        <div>
                          <div className="font-semibold text-slate-800">{al.payment_number}</div>
                          <div className="text-[10px] text-slate-400">
                            {al.payment_method_display} • {al.payment_date}
                          </div>
                        </div>
                        <div className="font-bold text-emerald-700">
                          AED {parseFloat(al.allocated_amount).toFixed(2)}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Audit Log Timeline */}
            {(selectedInvoice.audit_logs || []).length > 0 && (
              <div className="space-y-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-700 flex items-center gap-1.5">
                  <History size={14} /> Audit History
                </h4>
                <div className="space-y-1.5 max-h-40 overflow-y-auto">
                  {selectedInvoice.audit_logs.map((log) => (
                    <div key={log.id} className="p-2.5 bg-slate-50 border border-slate-200 rounded-lg text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-slate-800">
                          {log.action_display} by {log.actor_name}
                        </span>
                        <span className="text-[10px] text-slate-400">
                          {new Date(log.created_at).toLocaleString()}
                        </span>
                      </div>
                      {log.reason && <p className="text-slate-600 mt-0.5">{log.reason}</p>}
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="flex flex-wrap justify-end gap-2 pt-2">
              <button
                onClick={() => {
                  if (selectedInvoice) {
                    setThermalPreviewInvoice(selectedInvoice)
                  } else {
                    printThermalInvoiceReceipt(selectedInvoice)
                  }
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-slate-900 hover:bg-slate-800 rounded-lg transition cursor-pointer"
              >
                <Printer size={14} />
                Print Receipt (80mm)
              </button>
              {selectedInvoice.status !== 'CANCELLED' &&
                Number(selectedInvoice.outstanding_balance) > 0 &&
                ['OWNER', 'ACCOUNTANT', 'SALESMAN', 'MANAGER'].includes(user?.role) && (
                  <button
                    onClick={() => setCollectModalState({ invoice: selectedInvoice, historyOnly: false })}
                    className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg transition cursor-pointer"
                  >
                    <Banknote size={14} />
                    Collect Payment
                  </button>
                )}
              {Number(selectedInvoice.paid_amount || 0) > 0 &&
                Number(selectedInvoice.outstanding_balance) <= 0 &&
                ['OWNER', 'ACCOUNTANT', 'SALESMAN', 'MANAGER'].includes(user?.role) && (
                  <button
                    onClick={() => setCollectModalState({ invoice: selectedInvoice, historyOnly: true })}
                    className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition cursor-pointer"
                  >
                    <Banknote size={14} />
                    Payment History & Receipts
                  </button>
                )}
              <button
                onClick={() => handlePreviewPdf(selectedInvoice)}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-purple-700 bg-purple-50 hover:bg-purple-100 rounded-lg transition cursor-pointer"
              >
                <Printer size={14} />
                Preview / Print
              </button>
              <button
                onClick={() => handleDownload(selectedInvoice)}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-purple-600 hover:bg-purple-700 rounded-lg transition shadow-2xs cursor-pointer"
              >
                <Download size={14} />
                Download PDF
              </button>
              {isOwner && selectedInvoice.status !== 'CANCELLED' && (
                <button
                  onClick={() => {
                    setVoidReason('')
                    setVoidError('')
                    setVoidModalInvoice(selectedInvoice)
                  }}
                  className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-rose-600 hover:bg-rose-700 rounded-lg transition cursor-pointer"
                >
                  Void Invoice
                </button>
              )}
              <button
                onClick={() => setSelectedInvoice(null)}
                className="px-4 py-2 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Manual Sales Invoice Create / Edit Modal */}
      {showManualModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl max-w-5xl w-full p-6 space-y-5 shadow-2xl max-h-[92vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-lg font-bold text-slate-900">
                  {editingInvoice
                    ? `Edit Manual Invoice: ${editingInvoice.invoice_number}`
                    : 'Manual Sales Invoice Entry'}
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Record handwritten or offline sales invoices with UAE 5% VAT, duplicate check, and controlled stock &amp; payment treatment.
                </p>
              </div>
              <button
                onClick={() => setShowManualModal(false)}
                className="text-slate-400 hover:text-slate-600 p-1 cursor-pointer"
              >
                <X size={20} />
              </button>
            </div>

            {manualError && (
              <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700 flex items-start gap-2">
                <AlertCircle size={16} className="shrink-0 mt-0.5" />
                <span>{manualError}</span>
              </div>
            )}

            <form onSubmit={handleManualSubmit} className="space-y-5">
              {/* 1. Invoice Header Info */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 bg-slate-50 p-4 rounded-xl border border-slate-200">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Manual Invoice Number <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="text"
                    required
                    value={manualForm.invoice_number}
                    onChange={(e) => {
                      setManualForm({ ...manualForm, invoice_number: e.target.value })
                      setNumberCheckStatus(null)
                    }}
                    onBlur={() =>
                      handleCheckInvoiceNumber(manualForm.invoice_number, editingInvoice?.id || null)
                    }
                    placeholder="e.g. HW-2026-0145"
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white font-mono focus:ring-2 focus:ring-purple-500"
                  />
                  {numberCheckStatus && (
                    <p
                      className={`text-[11px] mt-1 font-medium ${
                        numberCheckStatus.available ? 'text-emerald-700' : 'text-red-600'
                      }`}
                    >
                      {numberCheckStatus.message}
                    </p>
                  )}
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Original Invoice Date <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="date"
                    required
                    value={manualForm.invoice_date}
                    onChange={(e) => setManualForm({ ...manualForm, invoice_date: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white focus:ring-2 focus:ring-purple-500"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Customer <span className="text-red-500">*</span>
                  </label>
                  <CustomerSelect
                    customers={customers}
                    disabled={!!editingInvoice}
                    value={manualForm.customer_id}
                    onChange={(val, c) => {
                      setManualForm({
                        ...manualForm,
                        customer_id: val,
                        customer_trn: c?.trn || '',
                        sales_order_id: '',
                        existing_payment_id: '',
                      })
                    }}
                    placeholder="Search & select active customer..."
                  />
                </div>

                <div className="md:col-span-2">
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Reason for Manual Entry <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="text"
                    required
                    value={manualForm.manual_entry_reason}
                    onChange={(e) => setManualForm({ ...manualForm, manual_entry_reason: e.target.value })}
                    placeholder="e.g. Handwritten van receipt during route / offline paper bill"
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white focus:ring-2 focus:ring-purple-500"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Handwritten Photo / PDF (Optional)
                  </label>
                  <input
                    type="file"
                    accept=".pdf,.jpg,.jpeg,.png,.webp"
                    onChange={(e) =>
                      setManualForm({ ...manualForm, attachment: e.target.files?.[0] || null })
                    }
                    className="w-full text-xs text-slate-600 file:mr-2 file:py-1.5 file:px-3 file:rounded file:border-0 file:text-xs file:font-semibold file:bg-purple-50 file:text-purple-700 hover:file:bg-purple-100"
                  />
                </div>

                {editingInvoice && (
                  <div className="md:col-span-3">
                    <label className="block text-xs font-semibold text-amber-800 mb-1">
                      Reason for Edit (Required Audit Log) <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="text"
                      required
                      value={manualForm.edit_reason}
                      onChange={(e) => setManualForm({ ...manualForm, edit_reason: e.target.value })}
                      placeholder="Explain what is being corrected and why..."
                      className="w-full px-3 py-2 text-sm border border-amber-300 rounded-lg bg-amber-50/50 focus:ring-2 focus:ring-amber-500"
                    />
                  </div>
                )}

                <div className="md:col-span-3">
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Invoice Notes (Optional)
                  </label>
                  <input
                    type="text"
                    value={manualForm.notes}
                    onChange={(e) => setManualForm({ ...manualForm, notes: e.target.value })}
                    placeholder="Additional invoice notes..."
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white focus:ring-2 focus:ring-purple-500"
                  />
                </div>
              </div>

              {/* 2. Stock & Existing Sale Treatment (Create Mode Only) */}
              {!editingInvoice && (
                <div className="bg-amber-50/60 border border-amber-200 p-4 rounded-xl space-y-3">
                  <div className="text-xs font-bold text-amber-950 uppercase tracking-wider flex items-center gap-1.5">
                    <AlertTriangle size={15} className="text-amber-600" />
                    Stock &amp; Existing Sale Confirmation (Required)
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <label
                      className={`p-3 rounded-lg border cursor-pointer flex items-start gap-2.5 text-xs ${
                        manualForm.stock_treatment === 'DEDUCT_NOW'
                          ? 'bg-white border-purple-500 ring-2 ring-purple-200'
                          : 'bg-white/70 border-slate-200'
                      }`}
                    >
                      <input
                        type="radio"
                        name="stock_treatment"
                        value="DEDUCT_NOW"
                        checked={manualForm.stock_treatment === 'DEDUCT_NOW'}
                        onChange={() =>
                          setManualForm({
                            ...manualForm,
                            stock_treatment: 'DEDUCT_NOW',
                            sales_order_id: '',
                            confirm_already_deducted: false,
                          })
                        }
                        className="mt-0.5"
                      />
                      <div>
                        <div className="font-bold text-slate-900">New Sale — Deduct Stock Now</div>
                        <div className="text-slate-500 mt-0.5">
                          Posts one StockMovement (SALE) from the selected Warehouse or Salesman Van.
                        </div>
                      </div>
                    </label>

                    <label
                      className={`p-3 rounded-lg border cursor-pointer flex items-start gap-2.5 text-xs ${
                        manualForm.stock_treatment === 'ALREADY_DEDUCTED'
                          ? 'bg-white border-purple-500 ring-2 ring-purple-200'
                          : 'bg-white/70 border-slate-200'
                      }`}
                    >
                      <input
                        type="radio"
                        name="stock_treatment"
                        value="ALREADY_DEDUCTED"
                        checked={manualForm.stock_treatment === 'ALREADY_DEDUCTED'}
                        onChange={() =>
                          setManualForm({
                            ...manualForm,
                            stock_treatment: 'ALREADY_DEDUCTED',
                          })
                        }
                        className="mt-0.5"
                      />
                      <div>
                        <div className="font-bold text-slate-900">
                          Already Recorded / Deducted — Do Not Deduct Again
                        </div>
                        <div className="text-slate-500 mt-0.5">
                          No stock movement posted. Optionally link an existing sale or confirm prior deduction.
                        </div>
                      </div>
                    </label>
                  </div>

                  {manualForm.stock_treatment === 'DEDUCT_NOW' && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">
                          Deduct From
                        </label>
                        <select
                          value={manualForm.stock_source_type}
                          onChange={(e) =>
                            setManualForm({ ...manualForm, stock_source_type: e.target.value })
                          }
                          className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                        >
                          <option value="WAREHOUSE">Central Warehouse</option>
                          <option value="SALESMAN">Salesman Van Stock</option>
                        </select>
                      </div>

                      {manualForm.stock_source_type === 'WAREHOUSE' ? (
                        <div>
                          <label className="block text-xs font-semibold text-slate-700 mb-1">
                            Select Warehouse <span className="text-red-500">*</span>
                          </label>
                          <select
                            value={manualForm.warehouse_id}
                            onChange={(e) =>
                              setManualForm({ ...manualForm, warehouse_id: e.target.value })
                            }
                            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                          >
                            <option value="">Choose warehouse...</option>
                            {warehouses.map((wh) => (
                              <option key={wh.id} value={wh.id}>
                                {wh.name} ({wh.location})
                              </option>
                            ))}
                          </select>
                        </div>
                      ) : (
                        <div>
                          <label className="block text-xs font-semibold text-slate-700 mb-1">
                            Select Salesman Van <span className="text-red-500">*</span>
                          </label>
                          <select
                            value={manualForm.salesman_id}
                            onChange={(e) =>
                              setManualForm({ ...manualForm, salesman_id: e.target.value })
                            }
                            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                          >
                            <option value="">Choose salesman...</option>
                            {salesmen.map((s) => (
                              <option key={s.id} value={s.id}>
                                {s.full_name || s.email}
                              </option>
                            ))}
                          </select>
                        </div>
                      )}
                    </div>
                  )}

                  {manualForm.stock_treatment === 'ALREADY_DEDUCTED' && (
                    <div className="space-y-3 pt-1">
                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">
                          Link to Existing Customer Sale / Order (Optional — Scenario C)
                        </label>
                        <select
                          value={manualForm.sales_order_id}
                          onChange={(e) =>
                            setManualForm({ ...manualForm, sales_order_id: e.target.value })
                          }
                          className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                        >
                          <option value="">No linked CRM order (already deducted separately)</option>
                          {customerOrders.map((o) => (
                            <option key={o.id} value={o.id}>
                              {o.order_number} • {o.order_date} • AED {parseFloat(o.total_amount).toFixed(2)} ({o.status_display})
                            </option>
                          ))}
                        </select>
                      </div>

                      {existingInvoiceForLinkedOrder ? (
                        <div className="p-3 bg-blue-50 border border-blue-200 rounded-lg text-xs text-blue-900 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                          <div>
                            <strong>Existing Invoice Detected ({existingInvoiceForLinkedOrder.invoice_number}):</strong>{' '}
                            This sale already has an invoice in the CRM. Reconciling attaches your handwritten number &amp; photo without duplicating sales, stock, or payments.
                          </div>
                          <button
                            type="button"
                            onClick={() =>
                              openReconcileModal(
                                existingInvoiceForLinkedOrder,
                                manualForm.invoice_number,
                                manualForm.manual_entry_reason
                              )
                            }
                            className="px-3 py-1.5 bg-blue-600 text-white rounded-lg font-semibold hover:bg-blue-700 shrink-0 cursor-pointer"
                          >
                            Reconcile onto {existingInvoiceForLinkedOrder.invoice_number}
                          </button>
                        </div>
                      ) : !manualForm.sales_order_id && (
                        <label className="flex items-center gap-2 text-xs text-slate-800 font-medium cursor-pointer">
                          <input
                            type="checkbox"
                            checked={manualForm.confirm_already_deducted}
                            onChange={(e) =>
                              setManualForm({
                                ...manualForm,
                                confirm_already_deducted: e.target.checked,
                              })
                            }
                          />
                          <span>
                            I confirm physical egg stock for this sale was already deducted and must not be deducted again.
                          </span>
                        </label>
                      )}
                    </div>
                  )}
                </div>
              )}

              {/* 3. Egg Products Line Items */}
              <div className="border border-slate-200 rounded-xl p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-bold text-slate-800 uppercase tracking-wider">
                    Egg Products
                  </h4>
                  {(!editingInvoice || editingInvoice.stock_treatment !== 'DEDUCT_NOW') && (
                    <button
                      type="button"
                      onClick={handleAddManualItem}
                      className="inline-flex items-center gap-1 px-3 py-1 text-xs font-semibold text-purple-700 bg-purple-50 hover:bg-purple-100 rounded-lg cursor-pointer"
                    >
                      <Plus size={14} /> Add Line
                    </button>
                  )}
                </div>

                {editingInvoice?.stock_treatment === 'DEDUCT_NOW' && (
                  <p className="text-xs text-amber-700 bg-amber-50 p-2 rounded">
                    Line items are locked because this manual invoice already posted a stock deduction movement.
                  </p>
                )}

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 text-slate-700 font-semibold border-b border-slate-200">
                      <tr>
                        <th className="px-2 py-2">Egg Product (Variety / Type / Size)</th>
                        <th className="px-2 py-2 w-32">Packaging</th>
                        <th className="px-2 py-2 w-20">Qty</th>
                        <th className="px-2 py-2 w-24">Price</th>
                        <th className="px-2 py-2 w-20">Disc</th>
                        <th className="px-2 py-2 text-right w-24">VAT 5%</th>
                        <th className="px-2 py-2 text-right w-28">Line Total</th>
                        <th className="px-2 py-2 w-8"></th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {manualItems.map((item, idx) => {
                        const line = manualComputedLines[idx]
                        const lockedLines = editingInvoice?.stock_treatment === 'DEDUCT_NOW'
                        return (
                          <tr key={idx}>
                            <td className="px-2 py-2">
                              <select
                                disabled={lockedLines}
                                value={item.product_id}
                                onChange={(e) => handleManualItemChange(idx, 'product_id', e.target.value)}
                                className="w-full px-2 py-1.5 border border-slate-300 rounded bg-white disabled:bg-slate-100"
                              >
                                <option value="">Select egg product...</option>
                                {products.map((p) => (
                                  <option key={p.id} value={p.id}>
                                    {p.name} ({p.egg_type_display} • {p.size_display})
                                  </option>
                                ))}
                              </select>
                            </td>
                            <td className="px-2 py-2">
                              <select
                                disabled={lockedLines}
                                value={item.packaging_unit_id}
                                onChange={(e) =>
                                  handleManualItemChange(idx, 'packaging_unit_id', e.target.value)
                                }
                                className="w-full px-2 py-1.5 border border-slate-300 rounded bg-white disabled:bg-slate-100"
                              >
                                <option value="">Piece (1)</option>
                                {packagingUnits.map((u) => (
                                  <option key={u.id} value={u.id}>
                                    {u.name_display || u.name} ({u.eggs_per_unit})
                                  </option>
                                ))}
                              </select>
                            </td>
                            <td className="px-2 py-2">
                              <input
                                type="number"
                                min="1"
                                disabled={lockedLines}
                                value={item.quantity}
                                onChange={(e) => handleManualItemChange(idx, 'quantity', e.target.value)}
                                className="w-full px-2 py-1.5 border border-slate-300 rounded disabled:bg-slate-100"
                              />
                            </td>
                            <td className="px-2 py-2">
                              <input
                                type="number"
                                step="0.01"
                                min="0.01"
                                disabled={lockedLines}
                                value={item.unit_price}
                                onChange={(e) => handleManualItemChange(idx, 'unit_price', e.target.value)}
                                className="w-full px-2 py-1.5 border border-slate-300 rounded disabled:bg-slate-100"
                              />
                            </td>
                            <td className="px-2 py-2">
                              <input
                                type="number"
                                step="0.01"
                                min="0.00"
                                disabled={lockedLines}
                                value={item.discount}
                                onChange={(e) => handleManualItemChange(idx, 'discount', e.target.value)}
                                className="w-full px-2 py-1.5 border border-slate-300 rounded disabled:bg-slate-100"
                              />
                            </td>
                            <td className="px-2 py-2 text-right font-mono text-slate-600">
                              {line.tax.toFixed(2)}
                            </td>
                            <td className="px-2 py-2 text-right font-bold text-slate-900">
                              AED {line.total.toFixed(2)}
                            </td>
                            <td className="px-2 py-2 text-center">
                              {!lockedLines && manualItems.length > 1 && (
                                <button
                                  type="button"
                                  onClick={() => handleRemoveManualItem(idx)}
                                  className="text-slate-400 hover:text-red-600 p-1 cursor-pointer"
                                >
                                  <Trash2 size={14} />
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

              {/* 4. Payment & Totals Summary */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {!editingInvoice ? (
                  <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 space-y-3 text-xs">
                    <h4 className="font-bold text-slate-800 uppercase tracking-wider">
                      Payment Recording
                    </h4>
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="block font-semibold text-slate-700 mb-1">Payment Method</label>
                        <select
                          value={manualForm.payment_mode}
                          onChange={(e) => setManualForm({ ...manualForm, payment_mode: e.target.value })}
                          className="w-full px-2.5 py-2 border border-slate-300 rounded-lg bg-white text-sm"
                        >
                          <option value="CREDIT">Credit / Unpaid</option>
                          <option value="CASH">Cash</option>
                          <option value="CARD">Card / POS</option>
                          <option value="BANK_TRANSFER">Bank Transfer</option>
                          {customerUnallocatedPayments.length > 0 && (
                            <option value="ALREADY_RECORDED">Link Existing Payment</option>
                          )}
                        </select>
                      </div>

                      {['CASH', 'CARD', 'BANK_TRANSFER'].includes(manualForm.payment_mode) && (
                        <div>
                          <label className="block font-semibold text-slate-700 mb-1">
                            Paid Amount (AED)
                          </label>
                          <input
                            type="number"
                            step="0.01"
                            min="0.01"
                            max={manualTotals.total}
                            placeholder={manualTotals.total.toFixed(2)}
                            value={manualForm.paid_amount}
                            onChange={(e) => setManualForm({ ...manualForm, paid_amount: e.target.value })}
                            className="w-full px-2.5 py-2 border border-slate-300 rounded-lg bg-white text-sm"
                          />
                        </div>
                      )}
                    </div>

                    {['CASH', 'CARD', 'BANK_TRANSFER'].includes(manualForm.payment_mode) && (
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="block font-semibold text-slate-700 mb-1">Payment Date</label>
                          <input
                            type="date"
                            value={manualForm.payment_date}
                            onChange={(e) => setManualForm({ ...manualForm, payment_date: e.target.value })}
                            className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
                          />
                        </div>
                        <div>
                          <label className="block font-semibold text-slate-700 mb-1">Reference</label>
                          <input
                            type="text"
                            value={manualForm.payment_reference}
                            onChange={(e) =>
                              setManualForm({ ...manualForm, payment_reference: e.target.value })
                            }
                            placeholder="Receipt / Transfer Ref"
                            className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
                          />
                        </div>
                      </div>
                    )}

                    {manualForm.payment_mode === 'ALREADY_RECORDED' && (
                      <div>
                        <label className="block font-semibold text-slate-700 mb-1">
                          Select Unallocated Customer Payment
                        </label>
                        <select
                          value={manualForm.existing_payment_id}
                          onChange={(e) =>
                            setManualForm({ ...manualForm, existing_payment_id: e.target.value })
                          }
                          className="w-full px-2.5 py-2 border border-slate-300 rounded-lg bg-white text-xs"
                        >
                          <option value="">Choose payment...</option>
                          {customerUnallocatedPayments.map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.payment_number} • {p.payment_date} • Unallocated AED{' '}
                              {parseFloat(p.unallocated_amount).toFixed(2)}
                            </option>
                          ))}
                        </select>
                      </div>
                    )}

                    <div className="pt-2 border-t border-slate-200 flex justify-between text-slate-700">
                      <span>Paid: <strong>AED {manualPaymentPreview.paid.toFixed(2)}</strong></span>
                      <span>Outstanding: <strong>AED {manualPaymentPreview.outstanding.toFixed(2)}</strong></span>
                      <span className="font-semibold text-purple-700">{manualPaymentPreview.statusLabel}</span>
                    </div>
                  </div>
                ) : (
                  <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 text-xs text-slate-600 space-y-1.5">
                    <div className="font-bold text-slate-800 uppercase">Existing Payment Status</div>
                    <div>Paid: <strong>AED {parseFloat(editingInvoice.total_paid || 0).toFixed(2)}</strong></div>
                    <div>Status: <strong>{editingInvoice.status_display}</strong></div>
                    <p className="text-[11px] text-slate-400">
                      To record additional collections or reversals, use the Payments &amp; Collections module.
                    </p>
                  </div>
                )}

                <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 space-y-1.5 text-xs">
                  <div className="flex justify-between text-slate-600">
                    <span>Subtotal (Before Discount):</span>
                    <span>AED {manualTotals.subtotal.toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-slate-600">
                    <span>Discount:</span>
                    <span>- AED {manualTotals.discount.toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-slate-600">
                    <span>Taxable Value:</span>
                    <span>AED {manualTotals.taxable.toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-slate-600">
                    <span>UAE VAT (5%):</span>
                    <span>AED {manualTotals.tax.toFixed(2)}</span>
                  </div>
                  <div className="border-t border-slate-200 pt-2 flex justify-between text-base font-bold text-slate-900">
                    <span>Grand Total (Incl. VAT):</span>
                    <span className="text-purple-700">AED {manualTotals.total.toFixed(2)}</span>
                  </div>
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowManualModal(false)}
                  className="px-4 py-2 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={manualSubmitting}
                  className="inline-flex items-center gap-1.5 px-5 py-2 text-xs font-semibold text-white bg-purple-600 hover:bg-purple-700 rounded-lg shadow-sm disabled:opacity-50 cursor-pointer"
                >
                  {manualSubmitting && <Loader2 size={14} className="animate-spin" />}
                  {editingInvoice ? 'Save Manual Invoice Changes' : 'Save Manual Tax Invoice'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Scenario C: Reconcile Handwritten Reference onto Existing Invoice Modal */}
      {reconcileTarget && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Link2 size={18} className="text-blue-600" />
                  Reconcile Handwritten Reference
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Attach paper reference &amp; scan onto {reconcileTarget.invoice_number} without creating duplicate sales, stock, or payments.
                </p>
              </div>
              <button
                onClick={() => setReconcileTarget(null)}
                className="text-slate-400 hover:text-slate-600 p-1 cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>

            {reconcileError && (
              <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">
                {reconcileError}
              </div>
            )}

            <form onSubmit={handleReconcileSubmit} className="space-y-4 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">
                  Handwritten / Paper Invoice Number <span className="text-red-500">*</span>
                </label>
                <input
                  type="text"
                  required
                  value={reconcileForm.external_reference}
                  onChange={(e) =>
                    setReconcileForm({ ...reconcileForm, external_reference: e.target.value })
                  }
                  placeholder="e.g. HW-2026-0145"
                  className="w-full px-3 py-2 text-sm font-mono border border-slate-300 rounded-lg"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">
                  Reconciliation Reason <span className="text-red-500">*</span>
                </label>
                <textarea
                  rows="2"
                  required
                  value={reconcileForm.reason}
                  onChange={(e) => setReconcileForm({ ...reconcileForm, reason: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">
                  Optional Handwritten Photo / PDF Scan
                </label>
                <input
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png,.webp"
                  onChange={(e) =>
                    setReconcileForm({ ...reconcileForm, attachment: e.target.files?.[0] || null })
                  }
                  className="w-full text-xs text-slate-600"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setReconcileTarget(null)}
                  className="px-4 py-2 font-medium text-slate-700 bg-slate-100 rounded-lg cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={reconcileSubmitting}
                  className="inline-flex items-center gap-1.5 px-4 py-2 font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-lg cursor-pointer"
                >
                  {reconcileSubmitting && <Loader2 size={14} className="animate-spin" />}
                  Confirm Reconciliation
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Company Tax Settings Modal */}
      {showConfigModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-bold text-slate-900">Company Tax Profile &amp; Verified TRN</h3>
              <button
                onClick={() => setShowConfigModal(false)}
                className="text-slate-400 hover:text-slate-600 p-1 cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleSaveConfig} className="space-y-3 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Company Legal Name</label>
                <input
                  type="text"
                  required
                  value={configForm.company_name}
                  onChange={(e) => setConfigForm({ ...configForm, company_name: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Verified UAE VAT TRN (15 digits)</label>
                <input
                  type="text"
                  required
                  value={configForm.company_trn}
                  onChange={(e) => setConfigForm({ ...configForm, company_trn: e.target.value })}
                  className="w-full px-3 py-2 text-sm font-mono border border-slate-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Company Address</label>
                <input
                  type="text"
                  value={configForm.company_address}
                  onChange={(e) => setConfigForm({ ...configForm, company_address: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Phone</label>
                  <input
                    type="text"
                    value={configForm.company_phone}
                    onChange={(e) => setConfigForm({ ...configForm, company_phone: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Email</label>
                  <input
                    type="email"
                    value={configForm.company_email}
                    onChange={(e) => setConfigForm({ ...configForm, company_email: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                  />
                </div>
              </div>
              <label className="flex items-center gap-2 font-medium text-slate-700 cursor-pointer pt-1">
                <input
                  type="checkbox"
                  checked={configForm.is_trn_verified}
                  onChange={(e) => setConfigForm({ ...configForm, is_trn_verified: e.target.checked })}
                />
                <span>Mark this TRN as verified for official UAE Tax Invoices</span>
              </label>
              <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowConfigModal(false)}
                  className="px-4 py-2 font-medium text-slate-700 bg-slate-100 rounded-lg cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingConfig}
                  className="px-4 py-2 font-semibold text-white bg-purple-600 hover:bg-purple-700 rounded-lg cursor-pointer"
                >
                  {savingConfig ? 'Saving...' : 'Save Tax Profile'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {thermalPreviewInvoice && (
        <ThermalReceiptPreviewModal
          invoice={thermalPreviewInvoice}
          onClose={() => setThermalPreviewInvoice(null)}
        />
      )}

      {/* Owner-only Void Invoice Confirmation Modal */}
      {voidModalInvoice && isOwner && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-bold text-rose-700">Void Tax Invoice</h3>
              <button
                type="button"
                onClick={() => setVoidModalInvoice(null)}
                className="text-slate-400 hover:text-slate-600 cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>

            <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 text-xs space-y-1">
              <div><span className="text-slate-500">Invoice #:</span> <strong className="font-mono text-slate-900">{voidModalInvoice.invoice_number}</strong></div>
              <div><span className="text-slate-500">Customer:</span> <strong className="text-slate-900">{voidModalInvoice.customer_name}</strong></div>
              <div><span className="text-slate-500">Amount:</span> <strong className="text-slate-900">AED {parseFloat(voidModalInvoice.total_amount || 0).toFixed(2)}</strong></div>
            </div>

            <p className="text-xs text-slate-600">
              Voiding keeps the invoice permanently in the database as <strong>CANCELLED</strong>, reverses any deducted stock movements, and excludes it from sales totals and customer receivables.
            </p>

            {voidError && (
              <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs font-medium">
                {voidError}
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Cancellation Reason *
              </label>
              <textarea
                rows={3}
                required
                placeholder="Enter reason for voiding this invoice (e.g., wrong quantity or duplicate entry)..."
                value={voidReason}
                onChange={(e) => setVoidReason(e.target.value)}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-rose-500 focus:outline-none"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setVoidModalInvoice(null)}
                className="px-4 py-2 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={voidSubmitting || voidReason.trim().length < 3}
                onClick={async () => {
                  setVoidSubmitting(true)
                  setVoidError('')
                  try {
                    const updated = await salesApi.voidInvoice(voidModalInvoice.id, voidReason.trim())
                    setVoidModalInvoice(null)
                    setSelectedInvoice(updated)
                    setSuccessMessage(`Invoice ${updated.invoice_number} has been voided and marked CANCELLED.`)
                    loadInvoices()
                  } catch (err) {
                    const d = err.response?.data
                    setVoidError(d?.detail || d?.error || d?.reason?.[0] || 'Failed to void invoice.')
                  } finally {
                    setVoidSubmitting(false)
                  }
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-rose-600 hover:bg-rose-700 disabled:opacity-50 rounded-lg cursor-pointer"
              >
                {voidSubmitting && <Loader2 size={14} className="animate-spin" />}
                Confirm Void Invoice
              </button>
            </div>
          </div>
        </div>
      )}

      {/* PDF Viewer & Print Modal */}
      {pdfPreviewUrl && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs">
          <div className="bg-white rounded-2xl max-w-4xl w-full h-[88vh] flex flex-col p-4 shadow-2xl">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <FileText size={18} className="text-purple-600" />
                Tax Invoice PDF Preview: {pdfPreviewUrl.invoiceNumber}
              </h3>
              <div className="flex items-center gap-2">
                <button
                  onClick={handlePrintPreview}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-white bg-purple-600 hover:bg-purple-700 rounded-lg cursor-pointer"
                >
                  <Printer size={14} />
                  Print Now
                </button>
                <button
                  onClick={handleClosePreview}
                  className="text-slate-400 hover:text-slate-600 p-1 cursor-pointer"
                >
                  <X size={20} />
                </button>
              </div>
            </div>

            <div className="flex-1 mt-3 rounded-lg overflow-hidden border border-slate-200 bg-slate-100">
              <iframe
                ref={iframeRef}
                src={pdfPreviewUrl.url}
                title="Invoice PDF"
                className="w-full h-full"
              />
            </div>

            <div className="flex justify-end gap-2 pt-3">
              <button
                onClick={handleClosePreview}
                className="px-4 py-2 text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition cursor-pointer"
              >
                Close Preview
              </button>
            </div>
          </div>
        </div>
      )}

      {collectModalState && (
        <CollectInvoicePaymentModal
          invoice={collectModalState.invoice}
          historyOnly={collectModalState.historyOnly}
          onClose={() => setCollectModalState(null)}
          onPaymentSaved={async () => {
            await loadInvoices()
            if (selectedInvoice?.id === collectModalState.invoice?.id) {
              try {
                const updated = await salesApi.getInvoice(selectedInvoice.id)
                setSelectedInvoice(updated)
              } catch {
                // ignore refresh failure
              }
            }
          }}
        />
      )}
    </div>
  )
}
