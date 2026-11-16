/**
 * Finance & Financial Reporting API Client.
 */
import api from './client'

export const financeApi = {
  /**
   * Fetches comprehensive financial metrics for Finance Overview.
   * @param {Object} params - { period, start_date, end_date }
   */
  getFinanceOverview: async (params = {}) => {
    const response = await api.get('/finance/overview/', { params })
    return response.data
  },
}
