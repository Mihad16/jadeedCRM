/**
 * Product, Packaging Unit & Pricing API service for Jadeed Al Jazeera CRM.
 */
import api from './client'

export const productApi = {
  // Products
  async getProducts(params = {}) {
    const response = await api.get('/products/', { params })
    return response.data
  },

  async getProduct(id) {
    const response = await api.get(`/products/${id}/`)
    return response.data
  },

  async createProduct(data) {
    const response = await api.post('/products/', data)
    return response.data
  },

  async updateProduct(id, data) {
    const response = await api.patch(`/products/${id}/`, data)
    return response.data
  },

  async deleteProduct(id) {
    const response = await api.delete(`/products/${id}/`)
    return response.data
  },

  // Packaging Units
  async getPackagingUnits() {
    const response = await api.get('/packaging-units/')
    return response.data
  },

  async createPackagingUnit(data) {
    const response = await api.post('/packaging-units/', data)
    return response.data
  },

  async updatePackagingUnit(id, data) {
    const response = await api.patch(`/packaging-units/${id}/`, data)
    return response.data
  },

  // Product Prices
  async getProductPrices(params = {}) {
    const response = await api.get('/product-prices/', { params })
    return response.data
  },

  async createProductPrice(data) {
    const response = await api.post('/product-prices/', data)
    return response.data
  },

  async updateProductPrice(id, data) {
    const response = await api.patch(`/product-prices/${id}/`, data)
    return response.data
  },

  async deleteProductPrice(id) {
    const response = await api.delete(`/product-prices/${id}/`)
    return response.data
  },
}
