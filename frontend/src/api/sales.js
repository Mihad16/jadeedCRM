/**
 * Sales, Orders, Deliveries, and Invoices API client.
 */
import api from './client'

export const salesApi = {
  // Sales Dashboard metrics & config
  getSalesSummary: async () => {
    const res = await api.get('/sales/summary/')
    return res.data
  },

  getSalesConfig: async () => {
    const res = await api.get('/sales/config/')
    return res.data
  },

  updateSalesConfig: async (data) => {
    const res = await api.patch('/sales/config/', data)
    return res.data
  },

  // Sales Orders
  getOrders: async (params = {}) => {
    const res = await api.get('/orders/', { params })
    return res.data
  },

  getOrder: async (id) => {
    const res = await api.get(`/orders/${id}/`)
    return res.data
  },

  createOrder: async (data) => {
    const res = await api.post('/orders/', data)
    return res.data
  },

  approveOrder: async (id) => {
    const res = await api.post(`/orders/${id}/approve/`)
    return res.data
  },

  prepareOrder: async (id) => {
    const res = await api.post(`/orders/${id}/prepare/`)
    return res.data
  },

  deliverOrder: async (id, data) => {
    const res = await api.post(`/orders/${id}/deliver/`, data)
    return res.data
  },

  // Direct Van Sale
  createDirectSale: async (data) => {
    const res = await api.post('/sales/direct/', data)
    return res.data
  },

  // Deliveries
  getDeliveries: async (params = {}) => {
    const res = await api.get('/deliveries/', { params })
    return res.data
  },

  getDelivery: async (id) => {
    const res = await api.get(`/deliveries/${id}/`)
    return res.data
  },

  // Invoices
  getInvoices: async (params = {}) => {
    const res = await api.get('/invoices/', { params })
    return res.data
  },

  getInvoice: async (id) => {
    const res = await api.get(`/invoices/${id}/`)
    return res.data
  },

  createManualInvoice: async (data) => {
    const res = await api.post('/invoices/', data)
    return res.data
  },

  updateManualInvoice: async (id, data) => {
    const res = await api.patch(`/invoices/${id}/`, data)
    return res.data
  },

  checkInvoiceNumber: async (invoiceNumber, excludeId = null) => {
    const params = { invoice_number: invoiceNumber }
    if (excludeId) params.exclude_id = excludeId
    const res = await api.get('/invoices/check-number/', { params })
    return res.data
  },

  reconcileManualInvoice: async (id, data) => {
    const res = await api.post(`/invoices/${id}/reconcile-manual/`, data)
    return res.data
  },

  voidInvoice: async (id, reason) => {
    const res = await api.post(`/invoices/${id}/void/`, { reason })
    return res.data
  },

  getInvoiceAttachmentUrl: async (invoiceId) => {
    const res = await api.get(`/invoices/${invoiceId}/attachment/`, {
      responseType: 'blob',
    })
    return window.URL.createObjectURL(res.data)
  },

  downloadDailySalesCsv: async (params = {}) => {
    const res = await api.get('/reports/daily-sales/', {
      params,
      responseType: 'blob',
    })
    const url = window.URL.createObjectURL(new Blob([res.data], { type: 'text/csv' }))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', 'Daily_Sales_Invoices_Report.csv')
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  },

  // Download / View PDF
  downloadInvoicePdf: async (invoiceId, invoiceNumber) => {
    const res = await api.get(`/invoices/${invoiceId}/pdf/`, {
      responseType: 'blob',
    })
    const blob = new Blob([res.data], { type: 'application/pdf' })
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${invoiceNumber || 'Invoice'}.pdf`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
  },

  getInvoicePdfUrl: async (invoiceId) => {
    const res = await api.get(`/invoices/${invoiceId}/pdf/`, {
      responseType: 'blob',
    })
    const blob = new Blob([res.data], { type: 'application/pdf' })
    return window.URL.createObjectURL(blob)
  },
}
