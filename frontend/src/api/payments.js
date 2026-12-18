/**
 * Payment Collections, Customer Statements, Cash Handovers, Expenses, and Owner Dashboard API Client.
 */
import api from './client'

export const paymentsApi = {
  // --- Payments & Allocations ---
  getPayments: async (params = {}) => {
    const res = await api.get('/payments/', { params })
    return res.data
  },

  getPayment: async (id) => {
    const res = await api.get(`/payments/${id}/`)
    return res.data
  },

  recordPayment: async (data) => {
    const res = await api.post('/payments/', data)
    return res.data
  },

  createPayment: async (data) => {
    const res = await api.post('/payments/', data)
    return res.data
  },

  downloadPaymentReceiptPdf: async (paymentId, paymentNumber = 'Receipt') => {
    const res = await api.get(`/payments/${paymentId}/receipt-pdf/`, {
      responseType: 'blob',
    })
    const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `Payment_Receipt_${paymentNumber}.pdf`)
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  },

  allocatePayment: async (id, data) => {
    const res = await api.post(`/payments/${id}/allocate/`, data)
    return res.data
  },

  reversePayment: async (id, data) => {
    const res = await api.post(`/payments/${id}/reverse/`, data)
    return res.data
  },

  // --- Cash Handovers ---
  getCashHandovers: async (params = {}) => {
    const res = await api.get('/cash-handovers/', { params })
    return res.data
  },

  getCashHandover: async (id) => {
    const res = await api.get(`/cash-handovers/${id}/`)
    return res.data
  },

  createCashHandover: async (data) => {
    const res = await api.post('/cash-handovers/', data)
    return res.data
  },

  confirmCashHandover: async (id, data = {}) => {
    const res = await api.post(`/cash-handovers/${id}/confirm/`, data)
    return res.data
  },

  // --- Expenses ---
  getExpenses: async (params = {}) => {
    const res = await api.get('/expenses/', { params })
    return res.data
  },

  getExpense: async (id) => {
    const res = await api.get(`/expenses/${id}/`)
    return res.data
  },

  recordExpense: async (data) => {
    const res = await api.post('/expenses/', data)
    return res.data
  },

  approveExpense: async (id) => {
    const res = await api.post(`/expenses/${id}/approve/`)
    return res.data
  },

  rejectExpense: async (id, data = {}) => {
    const res = await api.post(`/expenses/${id}/reject/`, data)
    return res.data
  },

  // --- Customer Balances & Statements ---
  getCustomerBalance: async (customerId) => {
    const res = await api.get(`/customers/${customerId}/balance/`)
    return res.data
  },

  getCustomerStatement: async (customerId, params = {}) => {
    const res = await api.get(`/customers/${customerId}/statement/`, { params })
    return res.data
  },

  downloadStatementCsv: async (customerId, customerCode = 'Statement', params = {}) => {
    const res = await api.get(`/customers/${customerId}/statement/`, {
      params: { ...params, format: 'csv' },
      responseType: 'blob',
    })
    const url = window.URL.createObjectURL(new Blob([res.data], { type: 'text/csv' }))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `Statement_${customerCode}.csv`)
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  },

  downloadStatementExcel: async (customerId, customerCode = 'Statement', params = {}) => {
    const res = await api.get(`/customers/${customerId}/statement/`, {
      params: { ...params, format: 'xlsx' },
      responseType: 'blob',
    })
    const url = window.URL.createObjectURL(
      new Blob([res.data], {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      })
    )
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `Statement_${customerCode}.xlsx`)
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  },

  downloadStatementPdf: async (customerId, customerCode = 'Statement', params = {}) => {
    const res = await api.get(`/customers/${customerId}/statement/`, {
      params: { ...params, format: 'pdf' },
      responseType: 'blob',
    })
    const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `Statement_${customerCode}.pdf`)
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  },

  // --- Owner Dashboard Metrics ---
  getOwnerDashboardMetrics: async (params = {}) => {
    const res = await api.get('/dashboard/owner/', { params })
    return res.data
  },

  // --- Export Reports ---
  downloadCollectionsCsv: async (params = {}) => {
    const res = await api.get('/reports/collections/', {
      params,
      responseType: 'blob',
    })
    const url = window.URL.createObjectURL(new Blob([res.data], { type: 'text/csv' }))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', 'Daily_Collections_Report.csv')
    document.body.appendChild(link)
    link.click()
    link.remove()
  },

  downloadReceivablesCsv: async () => {
    const res = await api.get('/reports/receivables/', {
      responseType: 'blob',
    })
    const url = window.URL.createObjectURL(new Blob([res.data], { type: 'text/csv' }))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', 'Outstanding_Receivables_Report.csv')
    document.body.appendChild(link)
    link.click()
    link.remove()
  },
}
