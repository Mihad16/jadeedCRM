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
   * Create a new vendor bill. Supports FormData (for attachments) or JSON object.
   * Does NOT manually override Content-Type so Axios/browser sets boundary automatically.
   */
  createBill: async (data) => {
    const response = await api.post('/bills/', data)
    return response.data
  },

  /**
   * Update an existing bill. Supports FormData (for attachments) or JSON object.
   */
  updateBill: async (id, data) => {
    const response = await api.patch(`/bills/${id}/`, data)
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
   * Download Vendor Bill PDF.
   * Returns a Blob for file download.
   */
  downloadBillPdf: async (id) => {
    const response = await api.get(`/bills/${id}/pdf/`, {
      responseType: 'blob',
    })
    return response.data
  },

  /**
   * Download the original physical supplier invoice or receipt attachment.
   * Returns a Blob for file download.
   */
  downloadAttachment: async (id) => {
    const response = await api.get(`/bills/${id}/attachment/`, {
      responseType: 'blob',
    })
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
