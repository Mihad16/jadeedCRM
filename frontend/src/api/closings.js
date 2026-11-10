/**
 * Daily Closing & End-of-Day Reconciliation API Client — Day 7.
 */
import api from './client'

export const closingsApi = {
  getDailyClosings: async (params = {}) => {
    const res = await api.get('/daily-closings/', { params })
    return res.data
  },

  getDailyClosing: async (id) => {
    const res = await api.get(`/daily-closings/${id}/`)
    return res.data
  },

  getDailyClosingPreview: async (params = {}) => {
    const res = await api.get('/daily-closings/preview/', { params })
    return res.data
  },

  createDailyClosing: async (data) => {
    const res = await api.post('/daily-closings/', data)
    return res.data
  },

  submitDailyClosing: async (id) => {
    const res = await api.post(`/daily-closings/${id}/submit/`)
    return res.data
  },

  reviewDailyClosing: async (id, data) => {
    const res = await api.post(`/daily-closings/${id}/review/`, data)
    return res.data
  },

  reopenDailyClosing: async (id, data) => {
    const res = await api.post(`/daily-closings/${id}/reopen/`, data)
    return res.data
  },
}
