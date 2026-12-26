import axios from 'axios'

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
})

export const CFO_MEMO_PDF_URL = `${API_BASE_URL}/reports/cfo-memo.pdf`

function cleanParams(filters = {}) {
  const p = {}
  if (filters.city) p.city = filters.city
  if (filters.hourBand) p.hourBand = filters.hourBand
  if (filters.week) p.week = filters.week
  if (filters.experimentGroup) p.experimentGroup = filters.experimentGroup
  if (filters.segment && filters.segment !== 'all') p.segment = filters.segment
  if (typeof filters.sinceLaunch === 'boolean') p.sinceLaunch = filters.sinceLaunch
  return p
}

export const zipptoApi = {
  overview: (f) => api.get('/dashboard/overview', { params: cleanParams(f) }).then((r) => r.data),
  orders: (f) => api.get('/dashboard/orders', { params: cleanParams({ ...f, sinceLaunch: f?.sinceLaunch ?? false }) }).then((r) => r.data),
  gmv: (f) => api.get('/dashboard/gmv', { params: cleanParams({ ...f, sinceLaunch: f?.sinceLaunch ?? false }) }).then((r) => r.data),
  margins: () => api.get('/dashboard/margins').then((r) => r.data),
  cityPerformance: (f) => api.get('/dashboard/city-performance', { params: cleanParams(f) }).then((r) => r.data),
  hourlyPerformance: (f) => api.get('/dashboard/hourly-performance', { params: cleanParams(f) }).then((r) => r.data),
  customerRetention: (f) => api.get('/dashboard/customer-retention', { params: cleanParams(f) }).then((r) => r.data),
  refunds: (f) => api.get('/dashboard/refunds', { params: cleanParams(f) }).then((r) => r.data),
  questions: () => api.get('/dashboard/questions').then((r) => r.data),
  dataQuality: () => api.get('/dashboard/data-quality').then((r) => r.data),
  experimentSummary: () => api.get('/experiment/summary').then((r) => r.data),
  experimentWeekly: () => api.get('/experiment/weekly-impact').then((r) => r.data),
  forecast: () => api.get('/forecast/night-demand').then((r) => r.data),
  askData: (question) => api.post('/ask-data', { question }).then((r) => r.data),
}
