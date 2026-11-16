/**
 * Purchase Orders Management Page — Phase 1.
 *
 * Full lifecycle tracking for procurement from egg farms and hatcheries:
 *  - Filter by Status (Draft, Submitted, Approved, Partially Received, Completed, Rejected, Cancelled)
 *  - Filter by Supplier & Warehouse
 *  - Search by PO number, supplier name, notes
 *  - Detailed line items and financial summaries
 *  - Audit trail (created, submitted, approved, rejected, cancelled with reasons)
 *  - Action workflows:
 *      * Accountant/Manager/Owner: Create, Edit Drafts, Submit for Approval
 *      * Manager/Owner: Approve or Reject (with mandatory reason)
 *      * Cancel with audit reason
 */
import { useState, useEffect, useCallback, useMemo } from 'react'
import { Link } from 'react-router-dom'
import { purchaseApi } from '../api/purchases'
import { supplierApi } from '../api/suppliers'
import { inventoryApi } from '../api/inventory'
import { useAuth } from '../context/AuthContext'
import {
  ShoppingBag,
  PlusCircle,
  Search,
  Eye,
  CheckCircle2,
  XCircle,
  Clock,
  Ban,
  FileText,
  Building2,
  Warehouse as WarehouseIcon,
  AlertCircle,
  Loader2,
  X,
  Send,
  Edit,
  ShieldAlert,
  Download,
} from 'lucide-react'

const STATUS_CONFIG = {
  DRAFT: {
    label: 'Draft',
    bg: 'bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700',
    icon: FileText,
  },
  SUBMITTED: {
    label: 'Submitted (Pending)',
    bg: 'bg-blue-100 text-blue-800 border-blue-300 dark:bg-blue-950 dark:text-blue-300 dark:border-blue-800',
    icon: Clock,
  },
  APPROVED: {
    label: 'Approved',
    bg: 'bg-emerald-100 text-emerald-800 border-emerald-300 dark:bg-emerald-950 dark:text-emerald-300 dark:border-emerald-800',
    icon: CheckCircle2,
  },
  PARTIALLY_RECEIVED: {
    label: 'Partially Received',
    bg: 'bg-purple-100 text-purple-800 border-purple-300 dark:bg-purple-950 dark:text-purple-300 dark:border-purple-800',
    icon: ShoppingBag,
  },
  COMPLETED: {
    label: 'Completed',
    bg: 'bg-teal-100 text-teal-800 border-teal-300 dark:bg-teal-950 dark:text-teal-300 dark:border-teal-800',
    icon: CheckCircle2,
  },
  REJECTED: {
    label: 'Rejected',
    bg: 'bg-rose-100 text-rose-800 border-rose-300 dark:bg-rose-950 dark:text-rose-300 dark:border-rose-800',
    icon: XCircle,
  },
  CANCELLED: {
    label: 'Cancelled',
    bg: 'bg-amber-100 text-amber-800 border-amber-300 dark:bg-amber-950 dark:text-amber-300 dark:border-amber-800',
    icon: Ban,
  },
}

export default function PurchaseOrdersPage() {
  const { isOwner, isManager, isAccountant, isSalesman } = useAuth()

  // Master data
  const [orders, setOrders] = useState([])
  const [suppliers, setSuppliers] = useState([])
  const [warehouses, setWarehouses] = useState([])
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Filters
  const [statusFilter, setStatusFilter] = useState('')
  const [supplierFilter, setSupplierFilter] = useState('')
  const [warehouseFilter, setWarehouseFilter] = useState('')
  const [searchTerm, setSearchTerm] = useState('')

  // Modals & Actions
  const [selectedOrder, setSelectedOrder] = useState(null)
  const [rejectingOrder, setRejectingOrder] = useState(null)
  const [rejectionReason, setRejectionReason] = useState('')
  const [cancellingOrder, setCancellingOrder] = useState(null)
  const [cancellationReason, setCancellationReason] = useState('')
  const [actionLoading, setActionLoading] = useState(false)
  const [actionError, setActionError] = useState('')
  const [downloadingPoId, setDownloadingPoId] = useState(null)
  const [downloadError, setDownloadError] = useState('')

  // Salesmen are strictly denied
  const canCreate = isOwner || isManager || isAccountant
  const canApprove = isOwner || isManager

  const handleDownloadPdf = async (poId, poNumber) => {
    try {
      setDownloadingPoId(poId)
      setDownloadError('')
      const blob = await purchaseApi.downloadPurchasePdf(poId)
      const url = window.URL.createObjectURL(new Blob([blob], { type: 'application/pdf' }))
      const a = document.createElement('a')
      a.href = url
      a.download = `${poNumber || 'purchase-order'}.pdf`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      window.URL.revokeObjectURL(url)
    } catch (err) {
      console.error('Failed to download PO PDF:', err)
      setDownloadError('Failed to generate or download Purchase Order PDF.')
    } finally {
      setDownloadingPoId(null)
    }
  }

  // Fetch orders
  const loadOrders = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const params = {}
      if (statusFilter) params.status = statusFilter
      if (supplierFilter) params.supplier = supplierFilter
      if (warehouseFilter) params.warehouse = warehouseFilter
      if (searchTerm) params.search = searchTerm

      const res = await purchaseApi.getPurchases(params)
      setOrders(Array.isArray(res) ? res : res.results || [])
    } catch (err) {
      console.error('Failed to load purchase orders:', err)
      setErrorMessage(err.response?.data?.detail || 'Failed to load purchase orders.')
    } finally {
      setLoading(false)
    }
  }, [statusFilter, supplierFilter, warehouseFilter, searchTerm])

  // Fetch filter metadata (suppliers, warehouses)
  useEffect(() => {
    async function loadMeta() {
      try {
        const [supData, whData] = await Promise.all([
          supplierApi.getSuppliers().catch(() => []),
          inventoryApi.getWarehouses().catch(() => []),
        ])
        setSuppliers(Array.isArray(supData) ? supData : supData.results || [])
        setWarehouses(Array.isArray(whData) ? whData : whData.results || [])
      } catch (err) {
        console.error('Failed to load metadata:', err)
      }
    }
    loadMeta()
  }, [])

  useEffect(() => {
    loadOrders()
  }, [loadOrders])

  // Aggregate metrics
  const metrics = useMemo(() => {
    const totalCount = orders.length
    const pendingCount = orders.filter((o) => o.status === 'SUBMITTED').length
    const approvedCount = orders.filter((o) => o.status === 'APPROVED').length
    const totalValue = orders.reduce((acc, o) => {
      if (o.status !== 'CANCELLED' && o.status !== 'REJECTED') {
        return acc + Number(o.total_amount || 0)
      }
      return acc
    }, 0)
    return { totalCount, pendingCount, approvedCount, totalValue }
  }, [orders])

  // Submit order for approval
  const handleSubmitOrder = async (orderId) => {
    setActionLoading(true)
    setActionError('')
    try {
      const updated = await purchaseApi.submitPurchase(orderId)
      setSuccessMessage(`Purchase Order ${updated.po_number} submitted for approval.`)
      if (selectedOrder && selectedOrder.id === orderId) {
        setSelectedOrder(updated)
      }
      loadOrders()
    } catch (err) {
      setActionError(err.response?.data?.detail || err.response?.data?.items || 'Failed to submit order.')
    } finally {
      setActionLoading(false)
    }
  }

  // Approve order
  const handleApproveOrder = async (orderId) => {
    setActionLoading(true)
    setActionError('')
    try {
      const updated = await purchaseApi.approvePurchase(orderId)
      setSuccessMessage(`Purchase Order ${updated.po_number} successfully approved!`)
      if (selectedOrder && selectedOrder.id === orderId) {
        setSelectedOrder(updated)
      }
      loadOrders()
    } catch (err) {
      setActionError(err.response?.data?.detail || err.response?.data?.error || 'Failed to approve order.')
    } finally {
      setActionLoading(false)
    }
  }

  // Confirm rejection
  const handleConfirmReject = async () => {
    if (!rejectionReason.trim()) {
      setActionError('Please provide a reason for rejecting this purchase order.')
      return
    }
    setActionLoading(true)
    setActionError('')
    try {
      const updated = await purchaseApi.rejectPurchase(rejectingOrder.id, rejectionReason)
      setSuccessMessage(`Purchase Order ${updated.po_number} was rejected.`)
      setRejectingOrder(null)
      setRejectionReason('')
      if (selectedOrder && selectedOrder.id === updated.id) {
        setSelectedOrder(updated)
      }
      loadOrders()
    } catch (err) {
      setActionError(err.response?.data?.detail || err.response?.data?.rejection_reason || 'Failed to reject order.')
    } finally {
      setActionLoading(false)
    }
  }

  // Confirm cancellation
  const handleConfirmCancel = async () => {
    if (!cancellationReason.trim()) {
      setActionError('Please enter a cancellation reason.')
      return
    }
    setActionLoading(true)
    setActionError('')
    try {
      const updated = await purchaseApi.cancelPurchase(cancellingOrder.id, cancellationReason)
      setSuccessMessage(`Purchase Order ${updated.po_number} has been cancelled.`)
      setCancellingOrder(null)
      setCancellationReason('')
      if (selectedOrder && selectedOrder.id === updated.id) {
        setSelectedOrder(updated)
      }
      loadOrders()
    } catch (err) {
      setActionError(err.response?.data?.detail || err.response?.data?.cancellation_reason || 'Failed to cancel order.')
    } finally {
      setActionLoading(false)
    }
  }

  // If salesman somehow lands on this page, show forbidden guard
  if (isSalesman) {
    return (
      <div className="p-8 text-center max-w-lg mx-auto">
        <ShieldAlert size={48} className="mx-auto text-rose-500 mb-4" />
        <h2 className="text-xl font-bold text-slate-900 dark:text-white mb-2">Access Restricted</h2>
        <p className="text-slate-600 dark:text-slate-400 mb-4">
          Sales personnel are not authorized to view or manage purchase procurement orders.
        </p>
        <Link to="/" className="text-blue-600 hover:underline font-medium">
          Return to Dashboard
        </Link>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <ShoppingBag className="text-emerald-600" size={28} />
            Purchase Orders
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Procurement workflow from egg suppliers, hatcheries, and packing farms.
          </p>
        </div>

        {canCreate && (
          <Link
            to="/purchases/new"
            className="inline-flex items-center gap-2 px-4 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-medium rounded-lg shadow-sm transition-colors text-sm"
          >
            <PlusCircle size={18} />
            New Purchase Order
          </Link>
        )}
      </div>

      {/* Feedback Alerts */}
      {errorMessage && (
        <div className="p-4 bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 rounded-lg flex items-center justify-between text-sm">
          <div className="flex items-center gap-2">
            <AlertCircle size={18} />
            <span>{errorMessage}</span>
          </div>
          <button onClick={() => setErrorMessage('')}><X size={16} /></button>
        </div>
      )}

      {downloadError && (
        <div className="p-4 bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 rounded-lg flex items-center justify-between text-sm">
          <div className="flex items-center gap-2">
            <AlertCircle size={18} />
            <span>{downloadError}</span>
          </div>
          <button onClick={() => setDownloadError('')}><X size={16} /></button>
        </div>
      )}

      {successMessage && (
        <div className="p-4 bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 rounded-lg flex items-center justify-between text-sm">
          <div className="flex items-center gap-2">
            <CheckCircle2 size={18} />
            <span>{successMessage}</span>
          </div>
          <button onClick={() => setSuccessMessage('')}><X size={16} /></button>
        </div>
      )}

      {/* KPI Metric Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white dark:bg-slate-800 p-4 rounded-xl border border-slate-200 dark:border-slate-700 shadow-sm">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400 uppercase tracking-wider">Total Orders</p>
          <p className="text-2xl font-bold text-slate-900 dark:text-white mt-1">{metrics.totalCount}</p>
        </div>
        <div className="bg-white dark:bg-slate-800 p-4 rounded-xl border border-slate-200 dark:border-slate-700 shadow-sm">
          <p className="text-xs font-medium text-amber-600 dark:text-amber-400 uppercase tracking-wider">Awaiting Approval</p>
          <p className="text-2xl font-bold text-amber-600 dark:text-amber-400 mt-1">{metrics.pendingCount}</p>
        </div>
        <div className="bg-white dark:bg-slate-800 p-4 rounded-xl border border-slate-200 dark:border-slate-700 shadow-sm">
          <p className="text-xs font-medium text-emerald-600 dark:text-emerald-400 uppercase tracking-wider">Approved Active</p>
          <p className="text-2xl font-bold text-emerald-600 dark:text-emerald-400 mt-1">{metrics.approvedCount}</p>
        </div>
        <div className="bg-white dark:bg-slate-800 p-4 rounded-xl border border-slate-200 dark:border-slate-700 shadow-sm">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400 uppercase tracking-wider">Active PO Value</p>
          <p className="text-2xl font-bold text-slate-900 dark:text-white mt-1">
            {metrics.totalValue.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} AED
          </p>
        </div>
      </div>

      {/* Filter & Search Bar */}
      <div className="bg-white dark:bg-slate-800 p-4 rounded-xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {/* Search */}
          <div className="relative">
            <Search className="absolute left-3 top-2.5 text-slate-400" size={18} />
            <input
              type="text"
              placeholder="Search PO #, supplier..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-9 pr-3 py-2 bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 rounded-lg text-sm focus:ring-2 focus:ring-emerald-500 text-slate-900 dark:text-white"
            />
          </div>

          {/* Status Filter */}
          <div>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="w-full py-2 px-3 bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 rounded-lg text-sm text-slate-900 dark:text-white"
            >
              <option value="">All Statuses</option>
              <option value="DRAFT">Draft</option>
              <option value="SUBMITTED">Submitted (Pending Approval)</option>
              <option value="APPROVED">Approved</option>
              <option value="PARTIALLY_RECEIVED">Partially Received</option>
              <option value="COMPLETED">Completed</option>
              <option value="REJECTED">Rejected</option>
              <option value="CANCELLED">Cancelled</option>
            </select>
          </div>

          {/* Supplier Filter */}
          <div>
            <select
              value={supplierFilter}
              onChange={(e) => setSupplierFilter(e.target.value)}
              className="w-full py-2 px-3 bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 rounded-lg text-sm text-slate-900 dark:text-white"
            >
              <option value="">All Suppliers</option>
              {suppliers.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.supplier_code})
                </option>
              ))}
            </select>
          </div>

          {/* Warehouse Filter */}
          <div>
            <select
              value={warehouseFilter}
              onChange={(e) => setWarehouseFilter(e.target.value)}
              className="w-full py-2 px-3 bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 rounded-lg text-sm text-slate-900 dark:text-white"
            >
              <option value="">All Warehouses</option>
              {warehouses.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Orders List Table */}
      <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 flex flex-col items-center justify-center text-slate-400">
            <Loader2 className="animate-spin mb-2" size={32} />
            <p className="text-sm">Loading purchase orders...</p>
          </div>
        ) : orders.length === 0 ? (
          <div className="p-12 text-center text-slate-500 dark:text-slate-400">
            <ShoppingBag className="mx-auto mb-3 text-slate-300 dark:text-slate-600" size={48} />
            <p className="text-base font-semibold">No purchase orders found</p>
            <p className="text-sm mt-1">Try adjusting your filters or create a new purchase order.</p>
            {canCreate && (
              <Link
                to="/purchases/new"
                className="inline-flex items-center gap-1.5 mt-4 px-4 py-2 bg-emerald-600 text-white rounded-lg text-sm font-medium hover:bg-emerald-700"
              >
                <PlusCircle size={16} /> Create PO
              </Link>
            )}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 dark:bg-slate-900/50 text-slate-600 dark:text-slate-400 font-medium border-b border-slate-200 dark:border-slate-700">
                <tr>
                  <th className="py-3 px-4">PO Number</th>
                  <th className="py-3 px-4">Supplier</th>
                  <th className="py-3 px-4">Destination</th>
                  <th className="py-3 px-4">Order Date</th>
                  <th className="py-3 px-4">Items</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Total Amount</th>
                  <th className="py-3 px-4 text-center">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {orders.map((po) => {
                  const cfg = STATUS_CONFIG[po.status] || STATUS_CONFIG.DRAFT
                  const StatusIcon = cfg.icon
                  const itemsCount = po.items?.length || 0

                  return (
                    <tr
                      key={po.id}
                      className="hover:bg-slate-50 dark:hover:bg-slate-750 transition-colors cursor-pointer"
                      onClick={() => setSelectedOrder(po)}
                    >
                      <td className="py-3 px-4 font-mono font-bold text-slate-900 dark:text-white">
                        {po.po_number}
                      </td>
                      <td className="py-3 px-4">
                        <div className="font-medium text-slate-900 dark:text-white">{po.supplier_name}</div>
                        <div className="text-xs text-slate-400">{po.supplier_code}</div>
                      </td>
                      <td className="py-3 px-4 text-slate-600 dark:text-slate-300">
                        {po.warehouse_name}
                      </td>
                      <td className="py-3 px-4 text-slate-600 dark:text-slate-400">
                        {po.purchase_date}
                      </td>
                      <td className="py-3 px-4 text-slate-600 dark:text-slate-300">
                        {itemsCount} {itemsCount === 1 ? 'item' : 'items'}
                      </td>
                      <td className="py-3 px-4">
                        <span
                          className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${cfg.bg}`}
                        >
                          <StatusIcon size={13} />
                          {po.status_display || cfg.label}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-right font-bold text-slate-900 dark:text-white">
                        {Number(po.total_amount).toLocaleString('en-US', { minimumFractionDigits: 2 })} AED
                      </td>
                      <td className="py-3 px-4 text-center" onClick={(e) => e.stopPropagation()}>
                        <div className="flex items-center justify-center gap-1">
                          <button
                            onClick={() => setSelectedOrder(po)}
                            className="p-1.5 text-slate-500 hover:text-emerald-600 dark:hover:text-emerald-400 rounded-md hover:bg-slate-100 dark:hover:bg-slate-700 transition"
                            title="View Details"
                          >
                            <Eye size={17} />
                          </button>
                          <button
                            onClick={() => handleDownloadPdf(po.id, po.po_number)}
                            disabled={downloadingPoId === po.id}
                            className="p-1.5 text-slate-500 hover:text-emerald-600 dark:hover:text-emerald-400 rounded-md hover:bg-slate-100 dark:hover:bg-slate-700 transition disabled:opacity-50"
                            title="Download PO PDF"
                          >
                            {downloadingPoId === po.id ? (
                              <Loader2 size={17} className="animate-spin text-emerald-600" />
                            ) : (
                              <Download size={17} />
                            )}
                          </button>
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* View Details Drawer / Modal */}
      {selectedOrder && (
        <div className="fixed inset-0 z-50 overflow-y-auto bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-800 rounded-2xl max-w-3xl w-full shadow-2xl border border-slate-200 dark:border-slate-700 max-h-[90vh] flex flex-col">
            {/* Modal Header */}
            <div className="p-5 border-b border-slate-200 dark:border-slate-700 flex justify-between items-center bg-slate-50/50 dark:bg-slate-800/50 rounded-t-2xl">
              <div className="flex items-center gap-3">
                <div className="p-2.5 bg-emerald-100 dark:bg-emerald-950 text-emerald-600 dark:text-emerald-400 rounded-xl">
                  <ShoppingBag size={22} />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-lg font-bold text-slate-900 dark:text-white font-mono">
                      {selectedOrder.po_number}
                    </h2>
                    {(() => {
                      const cfg = STATUS_CONFIG[selectedOrder.status] || STATUS_CONFIG.DRAFT
                      const Icon = cfg.icon
                      return (
                        <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium border ${cfg.bg}`}>
                          <Icon size={12} />
                          {selectedOrder.status_display || cfg.label}
                        </span>
                      )
                    })()}
                  </div>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Created on {selectedOrder.purchase_date} • Expected delivery: {selectedOrder.expected_delivery_date || 'Not specified'}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleDownloadPdf(selectedOrder.id, selectedOrder.po_number)}
                  disabled={downloadingPoId === selectedOrder.id}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-emerald-50 hover:bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300 dark:hover:bg-emerald-900 border border-emerald-200 dark:border-emerald-800 rounded-lg text-xs font-semibold transition disabled:opacity-50"
                  title="Download Purchase Order PDF"
                >
                  {downloadingPoId === selectedOrder.id ? (
                    <Loader2 size={14} className="animate-spin" />
                  ) : (
                    <Download size={14} />
                  )}
                  <span>Download PDF</span>
                </button>
                <button
                  onClick={() => setSelectedOrder(null)}
                  className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 p-1 rounded-lg"
                >
                  <X size={20} />
                </button>
              </div>
            </div>

            {/* Modal Body */}
            <div className="p-6 overflow-y-auto space-y-6 flex-1">
              {/* Action Error in Modal */}
              {actionError && (
                <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-lg text-sm flex items-center gap-2">
                  <AlertCircle size={16} />
                  <span>{actionError}</span>
                </div>
              )}

              {/* Supplier & Warehouse Metadata Cards */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700/60">
                  <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-400 mb-2">
                    <Building2 size={14} /> Supplier Information
                  </div>
                  <p className="font-bold text-slate-900 dark:text-white text-base">{selectedOrder.supplier_name}</p>
                  <p className="text-xs text-slate-500">Code: {selectedOrder.supplier_code}</p>
                  {selectedOrder.supplier_phone && (
                    <p className="text-xs text-slate-500 mt-1">Phone: {selectedOrder.supplier_phone}</p>
                  )}
                  {selectedOrder.supplier_email && (
                    <p className="text-xs text-slate-500">Email: {selectedOrder.supplier_email}</p>
                  )}
                </div>

                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700/60">
                  <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-400 mb-2">
                    <WarehouseIcon size={14} /> Destination Depot
                  </div>
                  <p className="font-bold text-slate-900 dark:text-white text-base">{selectedOrder.warehouse_name}</p>
                  <p className="text-xs text-slate-500 mt-1">
                    Created by: <span className="font-medium text-slate-700 dark:text-slate-300">{selectedOrder.created_by_name}</span>
                  </p>
                </div>
              </div>

              {/* Line Items Table */}
              <div>
                <h3 className="text-sm font-bold text-slate-900 dark:text-white uppercase tracking-wider mb-3">
                  Line Items ({selectedOrder.items?.length || 0})
                </h3>
                <div className="border border-slate-200 dark:border-slate-700 rounded-xl overflow-hidden">
                  <table className="w-full text-left text-xs sm:text-sm">
                    <thead className="bg-slate-50 dark:bg-slate-900/60 text-slate-600 dark:text-slate-400 font-medium border-b border-slate-200 dark:border-slate-700">
                      <tr>
                        <th className="py-2.5 px-3">Product</th>
                        <th className="py-2.5 px-3">Unit</th>
                        <th className="py-2.5 px-3 text-center">Qty</th>
                        <th className="py-2.5 px-3 text-center">Base Eggs</th>
                        <th className="py-2.5 px-3 text-right">Price</th>
                        <th className="py-2.5 px-3 text-right">Subtotal</th>
                        <th className="py-2.5 px-3 text-right">VAT ({selectedOrder.vat_rate}%)</th>
                        <th className="py-2.5 px-3 text-right">Total</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {selectedOrder.items?.map((item) => (
                        <tr key={item.id} className="hover:bg-slate-50/50 dark:hover:bg-slate-750/50">
                          <td className="py-2.5 px-3 font-medium text-slate-900 dark:text-white">
                            {item.product_name}
                            {item.description && <span className="block text-xs text-slate-400">{item.description}</span>}
                          </td>
                          <td className="py-2.5 px-3 text-slate-500">{item.packaging_unit_name || 'Piece'}</td>
                          <td className="py-2.5 px-3 text-center font-bold text-slate-800 dark:text-slate-200">
                            {item.quantity}
                          </td>
                          <td className="py-2.5 px-3 text-center text-slate-500 font-mono">
                            {Number(item.base_quantity).toLocaleString()}
                          </td>
                          <td className="py-2.5 px-3 text-right text-slate-700 dark:text-slate-300">
                            {Number(item.unit_price).toFixed(2)}
                          </td>
                          <td className="py-2.5 px-3 text-right text-slate-700 dark:text-slate-300">
                            {Number(item.subtotal).toFixed(2)}
                          </td>
                          <td className="py-2.5 px-3 text-right text-slate-500">
                            {Number(item.vat_amount).toFixed(2)}
                          </td>
                          <td className="py-2.5 px-3 text-right font-bold text-slate-900 dark:text-white">
                            {Number(item.total).toFixed(2)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Financial Calculation Breakdown */}
              <div className="bg-slate-50 dark:bg-slate-900/60 p-4 rounded-xl border border-slate-200 dark:border-slate-700/60 flex justify-end">
                <div className="w-full max-w-xs space-y-1.5 text-sm">
                  <div className="flex justify-between text-slate-600 dark:text-slate-400">
                    <span>Gross Subtotal:</span>
                    <span className="font-medium text-slate-900 dark:text-white">
                      {Number(selectedOrder.subtotal).toFixed(2)} AED
                    </span>
                  </div>
                  {Number(selectedOrder.discount) > 0 && (
                    <div className="flex justify-between text-rose-600 dark:text-rose-400">
                      <span>Order Discount:</span>
                      <span className="font-medium">-{Number(selectedOrder.discount).toFixed(2)} AED</span>
                    </div>
                  )}
                  <div className="flex justify-between text-slate-600 dark:text-slate-400">
                    <span>Input VAT ({selectedOrder.vat_rate}%):</span>
                    <span className="font-medium text-slate-900 dark:text-white">
                      {Number(selectedOrder.vat_amount).toFixed(2)} AED
                    </span>
                  </div>
                  <div className="pt-2 border-t border-slate-200 dark:border-slate-700 flex justify-between text-base font-bold text-slate-900 dark:text-white">
                    <span>Grand Total:</span>
                    <span className="text-emerald-600 dark:text-emerald-400">
                      {Number(selectedOrder.total_amount).toFixed(2)} AED
                    </span>
                  </div>
                </div>
              </div>

              {/* Audit History Timeline */}
              <div className="border-t border-slate-200 dark:border-slate-700 pt-4">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-3">Audit Trail</h4>
                <div className="space-y-2 text-xs text-slate-600 dark:text-slate-400">
                  <div className="flex items-center gap-2">
                    <span className="w-2 h-2 rounded-full bg-slate-400" />
                    <span>Created by <strong className="text-slate-900 dark:text-white">{selectedOrder.created_by_name}</strong> on {new Date(selectedOrder.created_at).toLocaleString()}</span>
                  </div>
                  {selectedOrder.submitted_by_name && (
                    <div className="flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full bg-blue-500" />
                      <span>Submitted for approval by <strong className="text-slate-900 dark:text-white">{selectedOrder.submitted_by_name}</strong> on {new Date(selectedOrder.submitted_at).toLocaleString()}</span>
                    </div>
                  )}
                  {selectedOrder.approved_by_name && (
                    <div className="flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full bg-emerald-500" />
                      <span>Approved by <strong className="text-slate-900 dark:text-white">{selectedOrder.approved_by_name}</strong> on {new Date(selectedOrder.approval_date).toLocaleString()}</span>
                    </div>
                  )}
                  {selectedOrder.rejected_by_name && (
                    <div className="p-3 bg-rose-50 dark:bg-rose-950/40 rounded-lg border border-rose-200 dark:border-rose-900/60">
                      <div className="flex items-center gap-2 text-rose-700 dark:text-rose-300 font-semibold">
                        <XCircle size={14} /> Rejected by {selectedOrder.rejected_by_name} on {new Date(selectedOrder.rejected_at).toLocaleString()}
                      </div>
                      <p className="mt-1 text-slate-700 dark:text-slate-300">
                        Reason: {selectedOrder.rejection_reason}
                      </p>
                    </div>
                  )}
                  {selectedOrder.cancelled_by_name && (
                    <div className="p-3 bg-amber-50 dark:bg-amber-950/40 rounded-lg border border-amber-200 dark:border-amber-900/60">
                      <div className="flex items-center gap-2 text-amber-700 dark:text-amber-300 font-semibold">
                        <Ban size={14} /> Cancelled by {selectedOrder.cancelled_by_name} on {new Date(selectedOrder.cancelled_at).toLocaleString()}
                      </div>
                      <p className="mt-1 text-slate-700 dark:text-slate-300">
                        Reason: {selectedOrder.cancellation_reason}
                      </p>
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* Modal Actions Footer */}
            <div className="p-4 border-t border-slate-200 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-900/50 flex flex-wrap justify-end gap-3 rounded-b-2xl">
              {/* Draft actions: Submit, Edit, Cancel */}
              {selectedOrder.status === 'DRAFT' && canCreate && (
                <>
                  <Link
                    to={`/purchases/${selectedOrder.id}/edit`}
                    className="px-3.5 py-2 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700 rounded-lg text-sm font-medium inline-flex items-center gap-1.5"
                  >
                    <Edit size={16} /> Edit Draft
                  </Link>

                  <button
                    disabled={actionLoading}
                    onClick={() => setCancellingOrder(selectedOrder)}
                    className="px-3.5 py-2 text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/50 rounded-lg text-sm font-medium"
                  >
                    Cancel Draft
                  </button>

                  <button
                    disabled={actionLoading}
                    onClick={() => handleSubmitOrder(selectedOrder.id)}
                    className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-medium inline-flex items-center gap-1.5 shadow-sm"
                  >
                    {actionLoading ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}
                    Submit for Approval
                  </button>
                </>
              )}

              {/* Submitted actions: Approve, Reject, Cancel (Managers/Owners) */}
              {selectedOrder.status === 'SUBMITTED' && canApprove && (
                <>
                  <button
                    disabled={actionLoading}
                    onClick={() => setRejectingOrder(selectedOrder)}
                    className="px-3.5 py-2 text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/50 rounded-lg text-sm font-medium inline-flex items-center gap-1.5"
                  >
                    <XCircle size={16} /> Reject
                  </button>

                  <button
                    disabled={actionLoading}
                    onClick={() => setCancellingOrder(selectedOrder)}
                    className="px-3.5 py-2 text-amber-600 hover:bg-amber-50 dark:hover:bg-amber-950/50 rounded-lg text-sm font-medium inline-flex items-center gap-1.5"
                  >
                    <Ban size={16} /> Cancel
                  </button>

                  <button
                    disabled={actionLoading}
                    onClick={() => handleApproveOrder(selectedOrder.id)}
                    className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-sm font-medium inline-flex items-center gap-1.5 shadow-sm"
                  >
                    {actionLoading ? <Loader2 size={16} className="animate-spin" /> : <CheckCircle2 size={16} />}
                    Approve Order
                  </button>
                </>
              )}

              {/* Approved actions: Owner can cancel */}
              {selectedOrder.status === 'APPROVED' && isOwner && (
                <button
                  disabled={actionLoading}
                  onClick={() => setCancellingOrder(selectedOrder)}
                  className="px-3.5 py-2 text-amber-600 hover:bg-amber-50 dark:hover:bg-amber-950/50 rounded-lg text-sm font-medium inline-flex items-center gap-1.5"
                >
                  <Ban size={16} /> Cancel Order
                </button>
              )}

              <button
                onClick={() => setSelectedOrder(null)}
                className="px-4 py-2 bg-slate-200 dark:bg-slate-700 hover:bg-slate-300 text-slate-800 dark:text-slate-200 rounded-lg text-sm font-medium"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Reject Modal */}
      {rejectingOrder && (
        <div className="fixed inset-0 z-60 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-800 rounded-xl max-w-md w-full p-6 shadow-2xl border border-slate-200 dark:border-slate-700 space-y-4">
            <div className="flex items-center gap-2 text-rose-600 font-bold text-lg">
              <XCircle size={22} />
              Reject Purchase Order
            </div>
            <p className="text-sm text-slate-600 dark:text-slate-400">
              Please enter a mandatory reason for rejecting PO <strong>{rejectingOrder.po_number}</strong>.
            </p>

            <textarea
              rows={3}
              value={rejectionReason}
              onChange={(e) => setRejectionReason(e.target.value)}
              placeholder="e.g. Unit prices exceed agreed farm supplier benchmark..."
              className="w-full p-3 bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 rounded-lg text-sm text-slate-900 dark:text-white"
            />

            {actionError && <p className="text-xs text-rose-600">{actionError}</p>}

            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => {
                  setRejectingOrder(null)
                  setRejectionReason('')
                  setActionError('')
                }}
                className="px-4 py-2 text-slate-600 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg text-sm font-medium"
              >
                Back
              </button>
              <button
                disabled={actionLoading}
                onClick={handleConfirmReject}
                className="px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white rounded-lg text-sm font-medium inline-flex items-center gap-1.5"
              >
                {actionLoading && <Loader2 size={16} className="animate-spin" />}
                Confirm Rejection
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Cancel Modal */}
      {cancellingOrder && (
        <div className="fixed inset-0 z-60 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-800 rounded-xl max-w-md w-full p-6 shadow-2xl border border-slate-200 dark:border-slate-700 space-y-4">
            <div className="flex items-center gap-2 text-amber-600 font-bold text-lg">
              <Ban size={22} />
              Cancel Purchase Order
            </div>
            <p className="text-sm text-slate-600 dark:text-slate-400">
              Are you sure you want to cancel PO <strong>{cancellingOrder.po_number}</strong>? This action is audited and recorded.
            </p>

            <textarea
              rows={3}
              value={cancellationReason}
              onChange={(e) => setCancellationReason(e.target.value)}
              placeholder="e.g. Duplicate order requisition or supplier cancelled order..."
              className="w-full p-3 bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 rounded-lg text-sm text-slate-900 dark:text-white"
            />

            {actionError && <p className="text-xs text-rose-600">{actionError}</p>}

            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => {
                  setCancellingOrder(null)
                  setCancellationReason('')
                  setActionError('')
                }}
                className="px-4 py-2 text-slate-600 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg text-sm font-medium"
              >
                Back
              </button>
              <button
                disabled={actionLoading}
                onClick={handleConfirmCancel}
                className="px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white rounded-lg text-sm font-medium inline-flex items-center gap-1.5"
              >
                {actionLoading && <Loader2 size={16} className="animate-spin" />}
                Confirm Cancellation
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
