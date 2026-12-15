/**
 * Supplier API service for Jadeed Al Jazeera CRM.
 */
import api from './client'

export const supplierApi = {
  async getSuppliers(params = {}) {
    const response = await api.get('/suppliers/', { params })
    return response.data
  },

  async getSupplier(id) {
    const response = await api.get(`/suppliers/${id}/`)
    return response.data
  },

  async createSupplier(data) {
    const response = await api.post('/suppliers/', data)
    return response.data
  },

  async updateSupplier(id, data) {
    const response = await api.patch(`/suppliers/${id}/`, data)
    return response.data
  },

  async deleteSupplier(id) {
    const response = await api.delete(`/suppliers/${id}/`)
    return response.data
  },

  async activateSupplier(id) {
    const response = await api.post(`/suppliers/${id}/activate/`)
    return response.data
  },

  async deactivateSupplier(id) {
    const response = await api.post(`/suppliers/${id}/deactivate/`)
    return response.data
  },
}
