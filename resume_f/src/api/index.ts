import axios from 'axios'

const API_BASE_URL = '/api/v1'

const api = axios.create({
  baseURL: API_BASE_URL,
})

// 请求拦截器：自动附加 JWT Token
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 响应拦截器：401 时清除 token
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

// 简历接口
export const resumeAPI = {
  uploadResume: (file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/resume/parse-and-save', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  },
  batchUploadResume: (files: File[]) => {
    const formData = new FormData()
    files.forEach(file => formData.append('files', file))
    return api.post('/resume/batch-parse-and-save', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  },
  asyncUploadResume: (files: File[]) => {
    const formData = new FormData()
    files.forEach(file => formData.append('files', file))
    return api.post('/resume/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  },
  getTaskStatus: (taskId: number) => api.get(`/resume/task/${taskId}`),
  cleanDuplicates: () => api.post('/resume/clean-duplicates'),
  physicalClean: () => api.post('/resume/physical-clean'),
  getAllResumes: (page: number = 1, pageSize: number = 20) =>
    api.get('/', { params: { page, page_size: pageSize } }),
}

// 筛选条件接口
export const filterAPI = {
  createFilter: (data: any) => api.post('/', data),
  updateFilter: (filterId: string, data: any) => api.put(`/item/${filterId}`, data),
  deleteFilter: (filterId: string, permanent: boolean = false) =>
    api.delete(`/item/${filterId}`, { params: { permanent } }),
  restoreFilter: (filterId: string) => api.put(`/item/restore/${filterId}`),
  complexSearch: (params: any) => api.post('/search/complex', params),
}

// 人才接口
export const talentAPI = {
  filterByLLM: () => api.post('/filter-by-llm'),
  getQualifiedTalents: () => api.get('/talent/qualified'),
  complexSearch: (params: any) => api.post('/search/complex/talent', params),
  cleanDuplicates: () => api.post('/talent/clean-duplicates'),
  physicalClean: () => api.post('/talent/physical-clean'),
}

export default api

// 认证接口
export const authAPI = {
  login: (username: string, password: string) =>
    api.post('/auth/login', { username, password }),
  getMe: () => api.get('/auth/me'),
}

// 统计接口
export const statsAPI = {
  aiChart: (question: string = '') =>
    api.post('/stats/ai-chart', { question }),
}

// 大模型管理接口
export const llmAPI = {
  listProviders: () => api.get('/llm/providers'),
  createProvider: (data: { name: string; api_key: string; base_url: string; model_name: string }) =>
    api.post('/llm/providers', data),
  updateProvider: (id: number, data: { api_key?: string; base_url?: string; model_name?: string }) =>
    api.put(`/llm/providers/${id}`, data),
  deleteProvider: (id: number) => api.delete(`/llm/providers/${id}`),
  activateProvider: (id: number) => api.post(`/llm/providers/${id}/activate`),
  testProvider: (id: number) => api.post(`/llm/providers/${id}/test`),
}
