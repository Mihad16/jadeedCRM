/**
 * Bills & Accounts Payable API Client.
 * Jadeed Al Jazeera Egg Trading LLC.
 */
import api from './client'

export const billsApi = {
  /**
   * List bills with optional filters.
   * @param {Object} params - { category, status, supplier, from_date, to_date, overdue, search }
   */
  getBills: async (params = {}) => {
    const response = await api.get('/bills/', { params })
    return response.data
  },

  /**
   * Retrieve a single bill with payments.
   */
  getBill: async (id) => {
    const response = await api.get(`/bills/${id}/`)
    return response.data
  },

  /**
   * Create a new vendor bill. Supports FormData for file upload.
   */
  createBill: async (formData) => {
    const config = formData instanceof FormData
      ? { headers: { 'Content-Type': 'multipart/form-data' } }
      : {}
    const response = await api.post('/bills/', formData, config)
    return response.data
  },

  /**
   * Record a partial or full payment against a bill.
   * @param {string} id - Bill UUID
   * @param {Object} paymentData - { amount, payment_method, payment_date, reference_number, notes }
   */
  payBill: async (id, paymentData) => {
    const response = await api.post(`/bills/${id}/pay/`, paymentData)
    return response.data
  },

  /**
   * Get aggregate KPI summary for bills.
   */
  getBillSummary: async () => {
    const response = await api.get('/bills/summary/')
    return response.data
  },
}
