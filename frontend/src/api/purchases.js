/**
 * Purchase Orders API service for Jadeed Al Jazeera CRM — Phase 1.
 */
import api from './client'

export const purchaseApi = {
  /**
   * List purchase orders with optional filtering & pagination.
   * params: { status, supplier, warehouse, date, from_date, to_date, search, page }
   */
  async getPurchases(params = {}) {
    const response = await api.get('/purchases/', { params })
    return response.data
  },

  /**
   * Get single purchase order by UUID.
   */
  async getPurchase(id) {
    const response = await api.get(`/purchases/${id}/`)
    return response.data
  },

  /**
   * Create a new purchase order draft with line items.
   */
  async createPurchase(data) {
    const response = await api.post('/purchases/', data)
    return response.data
  },

  /**
   * Update a draft purchase order (header & items).
   */
  async updatePurchase(id, data) {
    const response = await api.patch(`/purchases/${id}/`, data)
    return response.data
  },

  /**
   * Delete an unsubmitted draft purchase order.
   */
  async deletePurchase(id) {
    const response = await api.delete(`/purchases/${id}/`)
    return response.data
  },

  /**
   * Submit a draft purchase order for approval.
   */
  async submitPurchase(id) {
    const response = await api.post(`/purchases/${id}/submit/`)
    return response.data
  },

  /**
   * Approve a submitted purchase order (Owner/Manager).
   */
  async approvePurchase(id) {
    const response = await api.post(`/purchases/${id}/approve/`)
    return response.data
  },

  /**
   * Reject a submitted purchase order with a mandatory reason.
   */
  async rejectPurchase(id, rejectionReason) {
    const response = await api.post(`/purchases/${id}/reject/`, {
      rejection_reason: rejectionReason,
    })
    return response.data
  },

  /**
   * Cancel an order with a mandatory cancellation reason.
   */
  async cancelPurchase(id, cancellationReason) {
    const response = await api.post(`/purchases/${id}/cancel/`, {
      cancellation_reason: cancellationReason,
    })
    return response.data
  },

  /**
   * Download Purchase Order PDF.
   * Returns a Blob for file download.
   */
  async downloadPurchasePdf(id) {
    const response = await api.get(`/purchases/${id}/pdf/`, {
      responseType: 'blob',
    })
    return response.data
  },
}
