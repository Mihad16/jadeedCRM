/**
 * Customer API service for Jadeed Al Jazeera CRM.
 */
import api from './client'

export const customerApi = {
  async getCustomers(params = {}) {
    const response = await api.get('/customers/', { params })
    return response.data
  },

  async getCustomer(id) {
    const response = await api.get(`/customers/${id}/`)
    return response.data
  },

  async createCustomer(data) {
    const response = await api.post('/customers/', data)
    return response.data
  },

  async updateCustomer(id, data) {
    const response = await api.patch(`/customers/${id}/`, data)
    return response.data
  },

  async deleteCustomer(id) {
    const response = await api.delete(`/customers/${id}/`)
    return response.data
  },

  async activateCustomer(id) {
    const response = await api.post(`/customers/${id}/activate/`)
    return response.data
  },

  async deactivateCustomer(id) {
    const response = await api.post(`/customers/${id}/deactivate/`)
    return response.data
  },
}

export const customersApi = customerApi
