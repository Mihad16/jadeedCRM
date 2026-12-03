/**
 * Independent Country of Origin, Origin Suppliers, Configurable Brands/Products,
 * Egg Sizes/Grades, Packaging Units, Origin Stock Shipments, Audit Adjustments & Balances API client.
 */
import api from './client'

export const originStockApi = {
  // Countries of Origin
  async getCountries(params = {}) {
    const response = await api.get('/origin/countries/', { params })
    return response.data
  },

  async createCountry(data) {
    const response = await api.post('/origin/countries/', data)
    return response.data
  },

  async updateCountry(id, data) {
    const response = await api.patch(`/origin/countries/${id}/`, data)
    return response.data
  },

  async activateCountry(id) {
    const response = await api.post(`/origin/countries/${id}/activate/`)
    return response.data
  },

  async deactivateCountry(id) {
    const response = await api.post(`/origin/countries/${id}/deactivate/`)
    return response.data
  },

  // Origin Suppliers (linked to Country of Origin)
  async getSuppliers(params = {}) {
    const response = await api.get('/origin/suppliers/', { params })
    return response.data
  },

  async createSupplier(data) {
    const response = await api.post('/origin/suppliers/', data)
    return response.data
  },

  async updateSupplier(id, data) {
    const response = await api.patch(`/origin/suppliers/${id}/`, data)
    return response.data
  },

  async activateSupplier(id) {
    const response = await api.post(`/origin/suppliers/${id}/activate/`)
    return response.data
  },

  async deactivateSupplier(id) {
    const response = await api.post(`/origin/suppliers/${id}/deactivate/`)
    return response.data
  },

  // Configurable Egg Brands / Products
  async getBrandProducts(params = {}) {
    const response = await api.get('/origin/brand-products/', { params })
    return response.data
  },

  async createBrandProduct(data) {
    const response = await api.post('/origin/brand-products/', data)
    return response.data
  },

  async updateBrandProduct(id, data) {
    const response = await api.patch(`/origin/brand-products/${id}/`, data)
    return response.data
  },

  async activateBrandProduct(id) {
    const response = await api.post(`/origin/brand-products/${id}/activate/`)
    return response.data
  },

  async deactivateBrandProduct(id) {
    const response = await api.post(`/origin/brand-products/${id}/deactivate/`)
    return response.data
  },

  // Configurable Egg Sizes / Grades
  async getEggGrades(params = {}) {
    const response = await api.get('/origin/egg-grades/', { params })
    return response.data
  },

  async createEggGrade(data) {
    const response = await api.post('/origin/egg-grades/', data)
    return response.data
  },

  async updateEggGrade(id, data) {
    const response = await api.patch(`/origin/egg-grades/${id}/`, data)
    return response.data
  },

  async activateEggGrade(id) {
    const response = await api.post(`/origin/egg-grades/${id}/activate/`)
    return response.data
  },

  async deactivateEggGrade(id) {
    const response = await api.post(`/origin/egg-grades/${id}/deactivate/`)
    return response.data
  },

  // Configurable Packaging Units
  async getPackagingUnits(params = {}) {
    const response = await api.get('/origin/packaging-units/', { params })
    return response.data
  },

  async createPackagingUnit(data) {
    const response = await api.post('/origin/packaging-units/', data)
    return response.data
  },

  async updatePackagingUnit(id, data) {
    const response = await api.patch(`/origin/packaging-units/${id}/`, data)
    return response.data
  },

  async activatePackagingUnit(id) {
    const response = await api.post(`/origin/packaging-units/${id}/activate/`)
    return response.data
  },

  async deactivatePackagingUnit(id) {
    const response = await api.post(`/origin/packaging-units/${id}/deactivate/`)
    return response.data
  },

  // Origin Stock Shipments (Receive, Edit with Audit Trail, Reverse)
  async getReceipts(params = {}) {
    const response = await api.get('/origin/receipts/', { params })
    return response.data
  },

  async receiveStock(data) {
    const response = await api.post('/origin/receipts/', data)
    return response.data
  },

  async editShipment(id, data) {
    const response = await api.patch(`/origin/receipts/${id}/`, data)
    return response.data
  },

  async reverseShipment(id, data) {
    const response = await api.post(`/origin/receipts/${id}/reverse/`, data)
    return response.data
  },

  // Shipment Edit / Adjustment Audit Trail
  async getAdjustments(params = {}) {
    const response = await api.get('/origin/adjustments/', { params })
    return response.data
  },

  // Origin Stock Balances
  async getBalances(params = {}) {
    const response = await api.get('/origin/balances/', { params })
    return response.data
  },
}
