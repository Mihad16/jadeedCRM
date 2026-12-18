/**
 * Inventory, Warehouses, Batches & Movement Ledger API client.
 */
import api from './client'

export const inventoryApi = {
  // Warehouses
  async getWarehouses(params = {}) {
    const response = await api.get('/warehouses/', { params })
    return response.data
  },

  async createWarehouse(data) {
    const response = await api.post('/warehouses/', data)
    return response.data
  },

  async updateWarehouse(id, data) {
    const response = await api.patch(`/warehouses/${id}/`, data)
    return response.data
  },

  // Batches
  async getBatches(params = {}) {
    const response = await api.get('/batches/', { params })
    return response.data
  },

  // Movements Ledger
  async getMovements(params = {}) {
    const response = await api.get('/movements/', { params })
    return response.data
  },

  // Return Requests
  async getReturnRequests(params = {}) {
    const response = await api.get('/return-requests/', { params })
    return response.data
  },

  async createReturnRequest(data) {
    const response = await api.post('/return-requests/', data)
    return response.data
  },

  async confirmReturnRequest(id) {
    const response = await api.post(`/return-requests/${id}/confirm/`)
    return response.data
  },

  async rejectReturnRequest(id) {
    const response = await api.post(`/return-requests/${id}/reject/`)
    return response.data
  },

  // Damage Records
  async getDamageRecords(params = {}) {
    const response = await api.get('/damage-records/', { params })
    return response.data
  },

  async reportDamage(data) {
    const response = await api.post('/damage-records/', data)
    return response.data
  },

  // Actions
  async receiveStock(data) {
    const response = await api.post('/inventory/receive/', data)
    return response.data
  },

  async issueStock(data) {
    const response = await api.post('/inventory/issue/', data)
    return response.data
  },

  async adjustStock(data) {
    const response = await api.post('/inventory/adjust/', data)
    return response.data
  },

  // Balances & Summaries
  async getWarehouseBalances(params = {}) {
    const response = await api.get('/inventory/balances/warehouse/', { params })
    return response.data
  },

  async getSalesmanBalances(params = {}) {
    const response = await api.get('/inventory/balances/salesman/', { params })
    return response.data
  },

  async getInventorySummary() {
    const response = await api.get('/inventory/summary/')
    return response.data
  },

  async getLowStockAlerts() {
    const response = await api.get('/inventory/low-stock/')
    return response.data
  },

  // Connected Production (Raw Eggs -> Finished Catalogue Products)
  async getProductions(params = {}) {
    const response = await api.get('/inventory/productions/', { params })
    return response.data
  },

  async createProduction(data) {
    const response = await api.post('/inventory/productions/', data)
    return response.data
  },

  async reverseProduction(id, data) {
    const response = await api.post(`/inventory/productions/${id}/reverse/`, data)
    return response.data
  },

  // Immutable Movement Reversal
  async reverseMovement(id, data) {
    const response = await api.post(`/movements/${id}/reverse/`, data)
    return response.data
  },

  // Connected Inventory Reports & CSV Exports
  async getInventoryReports(params = {}) {
    const response = await api.get('/inventory/reports/', { params })
    return response.data
  },

  async downloadInventoryReportCsv(reportType, params = {}) {
    const response = await api.get('/inventory/reports/', {
      params: { ...params, export: 'csv', report_type: reportType },
      responseType: 'blob',
    })
    return response.data
  },

  // Van GRV & Damaged Stock Returns (Verification + Owner Approval)
  async getVanReturns(params = {}) {
    const response = await api.get('/van-returns/', { params })
    return response.data
  },

  async createVanReturn(data) {
    const response = await api.post('/van-returns/', data)
    return response.data
  },

  async verifyVanReturn(id, data) {
    const response = await api.post(`/van-returns/${id}/verify/`, data)
    return response.data
  },

  async approveVanReturn(id, data = {}) {
    const response = await api.post(`/van-returns/${id}/approve/`, data)
    return response.data
  },

  async rejectVanReturn(id, data) {
    const response = await api.post(`/van-returns/${id}/reject/`, data)
    return response.data
  },

  async reverseVanReturn(id, data) {
    const response = await api.post(`/van-returns/${id}/reverse/`, data)
    return response.data
  },
}
