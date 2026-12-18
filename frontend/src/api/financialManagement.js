/**
 * Unified Financial Management & Customer Returns / Credit Notes API client.
 * Accessible strictly to OWNER and ACCOUNTANT roles.
 */
import api from './client'

export const financialManagementApi = {
  async searchCustomers(search = '') {
    const response = await api.get('/financial-management/customers/', {
      params: search ? { search } : {},
    })
    return response.data
  },

  async getCustomerOverview(customerId) {
    const response = await api.get(`/financial-management/customers/${customerId}/overview/`)
    return response.data
  },

  async searchInvoices(params = {}) {
    const response = await api.get('/financial-management/invoices/', { params })
    return response.data
  },

  async correctInvoice(invoiceId, data) {
    const response = await api.post(`/financial-management/invoices/${invoiceId}/correct/`, data)
    return response.data
  },

  async getCustomerReturns(params = {}) {
    const response = await api.get('/customer-returns/', { params })
    return response.data
  },

  async createCustomerReturn(data) {
    const response = await api.post('/customer-returns/', data)
    return response.data
  },

  async verifyCustomerReturn(id, data = {}) {
    const response = await api.post(`/customer-returns/${id}/verify/`, data)
    return response.data
  },

  async approveCustomerReturn(id, data = {}) {
    const response = await api.post(`/customer-returns/${id}/approve/`, data)
    return response.data
  },

  async rejectCustomerReturn(id, data) {
    const response = await api.post(`/customer-returns/${id}/reject/`, data)
    return response.data
  },

  async allocateCustomerCredit(id, data) {
    const response = await api.post(`/customer-returns/${id}/allocate-credit/`, data)
    return response.data
  },

  async refundCustomerCredit(id, data) {
    const response = await api.post(`/customer-returns/${id}/refund-credit/`, data)
    return response.data
  },

  async reverseCustomerReturn(id, data) {
    const response = await api.post(`/customer-returns/${id}/reverse/`, data)
    return response.data
  },
}
