/**
 * Order Management Page — Day 5.
 *
 * Full lifecycle tracking:
 *  - Filter by Order Status (Pending, Approved, Preparing, Partially Delivered, Delivered)
 *  - Filter by Sales Type (Order-Based, Direct Sale)
 *  - Search by order number, customer, phone
 *  - Actions:
 *      * Manager/Owner: Approve
 *      * Warehouse/Manager: Prepare
 *      * Warehouse/Salesman: Deliver (modal with full or partial quantity dispatch)
 *  - Line item inspection with ordered vs delivered vs remaining breakdown
 */
import { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router-dom'
import { salesApi } from '../api/sales'
import { inventoryApi } from '../api/inventory'
import { useAuth } from '../context/AuthContext'
import {
  ShoppingCart,
  PlusCircle,
  Search,
  Truck,
  PackageCheck,
  Eye,
  X,
  Loader2,
  AlertCircle,
  Check,
  Send,
} from 'lucide-react'

export default function OrderManagementPage() {
  const { isOwner, isManager, isWarehouse, isSalesman } = useAuth()

  // Master lists
  const [orders, setOrders] = useState([])
  const [warehouses, setWarehouses] = useState([])
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')

  // Filters
  const [statusFilter, setStatusFilter] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [searchTerm, setSearchTerm] = useState('')

  // Modals state
  const [selectedOrder, setSelectedOrder] = useState(null)
  const [deliveryModalOrder, setDeliveryModalOrder] = useState(null)
  const [deliveryWarehouseId, setDeliveryWarehouseId] = useState('')
  const [deliveryQuantities, setDeliveryQuantities] = useState({})
  const [deliveryPaymentMode, setDeliveryPaymentMode] = useState('CREDIT')
  const [deliveryNotes, setDeliveryNotes] = useState('')
  const [actionLoading, setActionLoading] = useState(false)
  const [actionError, setActionError] = useState('')

  // Fetch orders
  const loadOrders = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const params = {}
      if (statusFilter) params.status = statusFilter
      if (typeFilter) params.sales_type = typeFilter
      if (searchTerm) params.search = searchTerm

      const [ordersRes, whRes] = await Promise.all([
        salesApi.getOrders(params),
        inventoryApi.getWarehouses({ is_active: true }),
      ])

      const list = Array.isArray(ordersRes) ? ordersRes : ordersRes.results || []
      const whList = Array.isArray(whRes) ? whRes : whRes.results || []

      setOrders(list)
      setWarehouses(whList)
      if (whList.length > 0 && !deliveryWarehouseId) {
        setDeliveryWarehouseId(whList[0].id)
      }
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load sales orders.')
    } finally {
      setLoading(false)
    }
  }, [statusFilter, typeFilter, searchTerm, deliveryWarehouseId])

  useEffect(() => {
    loadOrders()
  }, [loadOrders])

  // Approve action
  const handleApprove = async (orderId) => {
    setActionLoading(true)
    setActionError('')
    try {
      await salesApi.approveOrder(orderId)
      await loadOrders()
      if (selectedOrder?.id === orderId) {
        const refreshed = await salesApi.getOrder(orderId)
        setSelectedOrder(refreshed)
      }
    } catch (err) {
      setActionError(err.response?.data?.error || err.response?.data?.detail || 'Failed to approve order.')
    } finally {
      setActionLoading(false)
    }
  }

  // Prepare action
  const handlePrepare = async (orderId) => {
    setActionLoading(true)
    setActionError('')
    try {
      await salesApi.prepareOrder(orderId)
      await loadOrders()
      if (selectedOrder?.id === orderId) {
        const refreshed = await salesApi.getOrder(orderId)
        setSelectedOrder(refreshed)
      }
    } catch (err) {
      setActionError(err.response?.data?.error || err.response?.data?.detail || 'Failed to mark preparing.')
    } finally {
      setActionLoading(false)
    }
  }

  // Open delivery modal
  const handleOpenDeliveryModal = (order) => {
    setDeliveryModalOrder(order)
    setActionError('')
    const initialQtys = {}
    ;(order.items || []).forEach((item) => {
      // Default to delivering all remaining quantity
      initialQtys[item.id] = item.remaining_quantity
    })
    setDeliveryQuantities(initialQtys)
    setDeliveryPaymentMode('CREDIT')
    setDeliveryNotes('Warehouse delivery dispatch')
  }

  // Submit delivery
  const handleDeliverSubmit = async (e) => {
    e.preventDefault()
    if (!deliveryModalOrder) return

    setActionLoading(true)
    setActionError('')

    try {
      const itemsPayload = Object.entries(deliveryQuantities)
        .map(([orderItemId, qty]) => ({
          order_item_id: orderItemId,
          quantity_delivered: parseInt(qty, 10) || 0,
        }))
        .filter((i) => i.quantity_delivered > 0)

      if (itemsPayload.length === 0) {
        setActionError('Please specify at least 1 item quantity to deliver.')
        setActionLoading(false)
        return
      }

      await salesApi.deliverOrder(deliveryModalOrder.id, {
        warehouse_id: deliveryWarehouseId || null,
        payment_mode: deliveryPaymentMode,
        notes: deliveryNotes,
        items: itemsPayload,
      })

      setDeliveryModalOrder(null)
      await loadOrders()
    } catch (err) {
      const data = err.response?.data
      setActionError(
        data?.detail || data?.error || (data?.items && JSON.stringify(data.items)) || 'Failed to record delivery.'
      )
    } finally {
      setActionLoading(false)
    }
  }

  const getStatusBadge = (status) => {
    switch (status) {
      case 'PENDING':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-amber-100 text-amber-800">Pending</span>
      case 'APPROVED':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-blue-100 text-blue-800">Approved</span>
      case 'PREPARING':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-purple-100 text-purple-800">Preparing</span>
      case 'READY_FOR_DELIVERY':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-indigo-100 text-indigo-800">Ready</span>
      case 'PARTIALLY_DELIVERED':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-teal-100 text-teal-800">Partial Delivery</span>
      case 'DELIVERED':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-emerald-100 text-emerald-800">Delivered</span>
      case 'CANCELLED':
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-red-100 text-red-800">Cancelled</span>
      default:
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-slate-100 text-slate-700">{status}</span>
    }
  }

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2.5">
            <ShoppingCart className="text-emerald-600" size={28} />
            Sales Orders
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Track customer orders from draft approval through warehouse fulfillment and delivery.
          </p>
        </div>
        {(isOwner || isManager || isSalesman) && (
          <Link
            to="/orders/new"
            className="inline-flex items-center gap-1.5 px-4 py-2 text-sm font-semibold text-white bg-emerald-600 rounded-lg hover:bg-emerald-700 transition shadow-sm self-start sm:self-auto"
          >
            <PlusCircle size={16} />
            Create Sales Order
          </Link>
        )}
      </div>

      {errorMessage && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 text-red-700 text-sm">
          <AlertCircle size={20} className="shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Filter and Search Bar */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col md:flex-row items-stretch md:items-center justify-between gap-3">
        <div className="relative flex-1">
          <Search size={16} className="absolute left-3 top-3 text-slate-400" />
          <input
            type="text"
            placeholder="Search by order number (SO-...), customer name, or area..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-emerald-500"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-emerald-500"
          >
            <option value="">All Statuses</option>
            <option value="PENDING">Pending Approval</option>
            <option value="APPROVED">Approved</option>
            <option value="PREPARING">Preparing</option>
            <option value="PARTIALLY_DELIVERED">Partially Delivered</option>
            <option value="DELIVERED">Delivered</option>
            <option value="CANCELLED">Cancelled</option>
          </select>

          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-emerald-500"
          >
            <option value="">All Sales Types</option>
            <option value="ORDER_BASED">Order Based</option>
            <option value="DIRECT_SALE">Direct Van Sale</option>
          </select>
        </div>
      </div>

      {/* Orders Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-500 flex flex-col items-center justify-center gap-2">
            <Loader2 className="animate-spin text-emerald-600" size={28} />
            <span className="text-sm">Loading orders...</span>
          </div>
        ) : orders.length === 0 ? (
          <div className="p-12 text-center text-slate-400">
            No sales orders matching your criteria.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50 text-slate-700 text-xs uppercase font-semibold border-b border-slate-100">
                <tr>
                  <th className="px-5 py-3.5">Order Number</th>
                  <th className="px-5 py-3.5">Customer</th>
                  <th className="px-5 py-3.5">Salesman</th>
                  <th className="px-5 py-3.5">Type</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5 text-right">Total (AED)</th>
                  <th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {orders.map((order) => {
                  const isPending = order.status === 'PENDING'
                  const isApproved = order.status === 'APPROVED'
                  const canDeliver = ['APPROVED', 'PREPARING', 'READY_FOR_DELIVERY', 'PARTIALLY_DELIVERED'].includes(
                    order.status
                  )

                  return (
                    <tr key={order.id} className="hover:bg-slate-50 transition">
                      <td className="px-5 py-4 font-semibold text-slate-900">
                        {order.order_number}
                        <div className="text-[11px] font-normal text-slate-400">
                          {new Date(order.created_at).toLocaleDateString()}
                        </div>
                      </td>

                      <td className="px-5 py-4">
                        <div className="font-medium text-slate-800">{order.customer_name}</div>
                        <div className="text-xs text-slate-400">{order.customer_area || order.customer_phone}</div>
                      </td>

                      <td className="px-5 py-4 text-xs text-slate-600">
                        {order.salesman_name || order.salesman_email || '—'}
                      </td>

                      <td className="px-5 py-4 text-xs">
                        {order.sales_type === 'DIRECT_SALE' ? (
                          <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-amber-100 text-amber-800">
                            Direct Van
                          </span>
                        ) : (
                          <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-slate-100 text-slate-700">
                            Standard
                          </span>
                        )}
                      </td>

                      <td className="px-5 py-4">{getStatusBadge(order.status)}</td>

                      <td className="px-5 py-4 text-right font-bold text-slate-900">
                        AED {parseFloat(order.total_amount).toFixed(2)}
                      </td>

                      <td className="px-5 py-4 text-right space-x-2">
                        <button
                          onClick={() => setSelectedOrder(order)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-slate-600 bg-slate-100 rounded hover:bg-slate-200 transition"
                        >
                          <Eye size={13} />
                          Details
                        </button>

                        {/* Approve button for Owner / Manager */}
                        {isPending && (isOwner || isManager) && (
                          <button
                            onClick={() => handleApprove(order.id)}
                            disabled={actionLoading}
                            className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-white bg-blue-600 rounded hover:bg-blue-700 transition"
                          >
                            <Check size={13} />
                            Approve
                          </button>
                        )}

                        {/* Prepare button for Warehouse / Manager / Owner */}
                        {isApproved && (isWarehouse || isManager || isOwner) && (
                          <button
                            onClick={() => handlePrepare(order.id)}
                            disabled={actionLoading}
                            className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-white bg-purple-600 rounded hover:bg-purple-700 transition"
                          >
                            <PackageCheck size={13} />
                            Prepare
                          </button>
                        )}

                        {/* Deliver button */}
                        {canDeliver && (isWarehouse || isOwner || isManager || isSalesman) && (
                          <button
                            onClick={() => handleOpenDeliveryModal(order)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-white bg-emerald-600 rounded hover:bg-emerald-700 transition"
                          >
                            <Truck size={13} />
                            Deliver
                          </button>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Order Details Modal */}
      {selectedOrder && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto p-6 space-y-5 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-lg font-bold text-slate-900">
                  Sales Order: {selectedOrder.order_number}
                </h3>
                <div className="text-xs text-slate-500 mt-0.5">
                  Placed on {new Date(selectedOrder.created_at).toLocaleString()}
                </div>
              </div>
              <button
                onClick={() => setSelectedOrder(null)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg"
              >
                <X size={20} />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-4 text-xs">
              <div className="p-3 bg-slate-50 rounded-lg">
                <span className="text-slate-400 block mb-0.5">Customer:</span>
                <span className="font-semibold text-slate-800 text-sm block">
                  {selectedOrder.customer_name}
                </span>
                <span className="text-slate-500">{selectedOrder.customer_phone}</span>
              </div>
              <div className="p-3 bg-slate-50 rounded-lg">
                <span className="text-slate-400 block mb-0.5">Salesman:</span>
                <span className="font-semibold text-slate-800 text-sm block">
                  {selectedOrder.salesman_name || selectedOrder.salesman_email}
                </span>
                <span className="text-slate-500">Status: {selectedOrder.status_display}</span>
              </div>
            </div>

            {/* Line items table */}
            <div className="space-y-2">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-700">
                Order Items & Delivery Status
              </h4>
              <div className="border border-slate-200 rounded-lg overflow-hidden">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-slate-700 font-semibold border-b border-slate-100">
                    <tr>
                      <th className="px-3 py-2">Product</th>
                      <th className="px-3 py-2">Ordered</th>
                      <th className="px-3 py-2">Delivered</th>
                      <th className="px-3 py-2">Remaining</th>
                      <th className="px-3 py-2 text-right">Unit Price</th>
                      <th className="px-3 py-2 text-right">Total</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(selectedOrder.items || []).map((line) => (
                      <tr key={line.id}>
                        <td className="px-3 py-2 font-medium text-slate-800">
                          {line.product_name}
                          <div className="text-[10px] text-slate-400">
                            {line.packaging_unit_name || 'Individual Piece'}
                          </div>
                        </td>
                        <td className="px-3 py-2">{line.quantity}</td>
                        <td className="px-3 py-2 text-emerald-600 font-medium">{line.delivered_quantity}</td>
                        <td className="px-3 py-2 text-amber-700 font-semibold">{line.remaining_quantity}</td>
                        <td className="px-3 py-2 text-right">AED {parseFloat(line.unit_price).toFixed(2)}</td>
                        <td className="px-3 py-2 text-right font-bold text-slate-900">
                          AED {parseFloat(line.line_total).toFixed(2)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Financial summary */}
            <div className="bg-slate-50 p-4 rounded-xl text-xs space-y-1.5">
              <div className="flex justify-between text-slate-600">
                <span>Subtotal:</span>
                <span>AED {parseFloat(selectedOrder.subtotal).toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>Total Discount:</span>
                <span>- AED {parseFloat(selectedOrder.discount_amount).toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>5% UAE VAT:</span>
                <span>AED {parseFloat(selectedOrder.tax_amount).toFixed(2)}</span>
              </div>
              <div className="border-t border-slate-200 pt-1.5 flex justify-between text-sm font-bold text-slate-900">
                <span>Total Amount:</span>
                <span className="text-emerald-700">AED {parseFloat(selectedOrder.total_amount).toFixed(2)}</span>
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setSelectedOrder(null)}
                className="px-4 py-2 text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Delivery Dispatch Modal */}
      {deliveryModalOrder && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl max-w-xl w-full p-6 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Truck size={18} className="text-emerald-600" />
                  Dispatch Delivery: {deliveryModalOrder.order_number}
                </h3>
                <div className="text-xs text-slate-500 mt-0.5">
                  Customer: {deliveryModalOrder.customer_name}
                </div>
              </div>
              <button
                onClick={() => setDeliveryModalOrder(null)}
                className="text-slate-400 hover:text-slate-600 p-1"
              >
                <X size={20} />
              </button>
            </div>

            {actionError && (
              <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700 flex items-center gap-2">
                <AlertCircle size={16} />
                <span>{actionError}</span>
              </div>
            )}

            <form onSubmit={handleDeliverSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Source Warehouse / Location
                </label>
                <select
                  value={deliveryWarehouseId}
                  onChange={(e) => setDeliveryWarehouseId(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-emerald-500 bg-white"
                >
                  <option value="">Salesman Van Stock</option>
                  {warehouses.map((wh) => (
                    <option key={wh.id} value={wh.id}>
                      {wh.name} ({wh.location || 'Central'})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Delivered Items (Supports Partial Delivery)
                </label>
                <div className="border border-slate-200 rounded-lg overflow-hidden">
                  <table className="w-full text-xs">
                    <thead className="bg-slate-50 text-slate-700 font-semibold border-b border-slate-100">
                      <tr>
                        <th className="px-3 py-2 text-left">Product</th>
                        <th className="px-3 py-2 text-center">Remaining</th>
                        <th className="px-3 py-2 text-right w-28">Quantity to Deliver</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {(deliveryModalOrder.items || []).map((item) => (
                        <tr key={item.id}>
                          <td className="px-3 py-2">
                            <div className="font-medium text-slate-800">{item.product_name}</div>
                            <div className="text-[10px] text-slate-400">{item.packaging_unit_name}</div>
                          </td>
                          <td className="px-3 py-2 text-center font-bold text-amber-700">
                            {item.remaining_quantity}
                          </td>
                          <td className="px-3 py-2 text-right">
                            <input
                              type="number"
                              min="0"
                              max={item.remaining_quantity}
                              value={deliveryQuantities[item.id] || 0}
                              onChange={(e) =>
                                setDeliveryQuantities({
                                  ...deliveryQuantities,
                                  [item.id]: e.target.value,
                                })
                              }
                              className="w-20 px-2 py-1 text-sm border border-slate-300 rounded text-right focus:outline-none focus:ring-1 focus:ring-emerald-500"
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Invoice Payment Mode
                </label>
                <select
                  value={deliveryPaymentMode}
                  onChange={(e) => setDeliveryPaymentMode(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-emerald-500 bg-white"
                >
                  <option value="CREDIT">Credit (Customer Receivable / Pay Later)</option>
                  <option value="CASH">Cash (Immediate Cash Collection)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Delivery Notes
                </label>
                <input
                  type="text"
                  value={deliveryNotes}
                  onChange={(e) => setDeliveryNotes(e.target.value)}
                  placeholder="e.g. Received by receiver Mr. Saleem"
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-emerald-500"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setDeliveryModalOrder(null)}
                  className="px-4 py-2 text-xs font-medium text-slate-600 bg-slate-100 hover:bg-slate-200 rounded-lg transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={actionLoading}
                  className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg transition shadow-sm disabled:opacity-50"
                >
                  {actionLoading ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />}
                  Confirm Dispatch & Generate Invoice
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
