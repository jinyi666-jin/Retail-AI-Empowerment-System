/**
 * API 请求层 - 统一封装 axios
 */
import axios from 'axios'

const API_BASE = 'http://127.0.0.1:8000'

const api = axios.create({
  baseURL: API_BASE,
  timeout: 60000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// 请求拦截器 - 自动附带 Token
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.params = { ...config.params, token }
  }
  return config
})

// 响应拦截器 - 统一错误处理
api.interceptors.response.use(
  (response) => response.data,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

// ===== 认证 API =====
export const authAPI = {
  login: (username, password) => api.post('/api/auth/login', { username, password }),
  logout: () => api.post('/api/auth/logout'),
  verify: () => api.get('/api/auth/verify'),
}

// ===== 智能导购 API =====
export const chatAPI = {
  send: (sessionId, message, userId = 0) =>
    api.post('/api/chat/send', { session_id: sessionId, user_id: userId, message }),
  getHistory: (sessionId) => api.get('/api/chat/history', { params: { session_id: sessionId } }),
  clearHistory: (sessionId) => api.delete('/api/chat/history', { params: { session_id: sessionId } }),
  getPreferences: (sessionId, userId = 0) =>
    api.get('/api/chat/preferences', { params: { session_id: sessionId, user_id: userId } }),
  searchProducts: (keyword = '', category = '', page = 1) =>
    api.get('/api/chat/products/search', { params: { keyword, category, page } }),
}

// ===== 售后工单 API =====
export const ticketAPI = {
  create: (data) => api.post('/api/tickets/create', data),
  getList: (params) => api.get('/api/tickets/list', { params }),
  getDetail: (id) => api.get(`/api/tickets/${id}`),
  review: (data) => api.post('/api/tickets/review', data),
  getStats: () => api.get('/api/tickets/stats/summary'),
}

// ===== 内容生产 API =====
export const contentAPI = {
  generate: (data) => api.post('/api/content/generate', data),
  batchGenerate: (productIds) => api.post('/api/content/batch-generate', { product_ids: productIds }),
  getList: (params) => api.get('/api/content/list', { params }),
  getDetail: (id) => api.get(`/api/content/${id}`),
  edit: (data) => api.post('/api/content/edit', data),
  delete: (id) => api.delete(`/api/content/${id}`),
}

// ===== 健康检查 =====
export const healthAPI = {
  check: () => api.get('/api/health'),
}

export default api
