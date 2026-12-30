import axios from 'axios'
import { ElMessage } from 'element-plus'

import { clearStoredSession, getStoredAccessToken } from '@/utils/auth'

const configuredBaseUrl = String(import.meta.env.VITE_API_BASE_URL ?? '').trim()
const configuredTimeout = Number(import.meta.env.VITE_API_TIMEOUT_MS)
const baseURL = configuredBaseUrl ? configuredBaseUrl.replace(/\/+$/, '') : '/api'
const timeout =
  Number.isFinite(configuredTimeout) && configuredTimeout > 0 ? configuredTimeout : 15000

const STATUS_MESSAGES = {
  400: '请求参数有误，请检查输入内容',
  401: '登录状态已失效，请重新登录',
  403: '没有权限执行该操作',
  404: '请求的资源不存在',
  409: '当前业务状态已发生变化，请刷新后重试',
  413: '上传文件超过大小限制',
  415: '不支持该文件类型',
  422: '参数校验失败，请检查输入内容',
  500: '服务器内部错误',
  502: '服务暂时不可用',
  503: '服务暂时不可用',
  504: '服务响应超时，请稍后重试',
}

let unauthorizedHandler = null

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = typeof handler === 'function' ? handler : null
}

function responseDetail(error) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string' && detail.trim()) return detail.trim()
  return ''
}

export function resolveApiErrorMessage(error) {
  const status = error?.response?.status
  if (status) {
    const mapped = STATUS_MESSAGES[status]
    if (mapped) return mapped
    return responseDetail(error) || '请求失败'
  }
  if (error?.code === 'ECONNABORTED' || /timeout/i.test(String(error?.message ?? ''))) {
    return '请求超时，请稍后重试'
  }
  return '网络连接失败，请检查网络或后端服务'
}

const request = axios.create({
  baseURL,
  timeout,
  headers: {
    Accept: 'application/json',
  },
})

request.interceptors.request.use(
  (config) => {
    if (!config.skipAuth) {
      const token = getStoredAccessToken()
      if (token) {
        config.headers = config.headers ?? {}
        if (typeof config.headers.set === 'function') {
          config.headers.set('Authorization', `Bearer ${token}`)
        } else {
          config.headers.Authorization = `Bearer ${token}`
        }
      }
    }
    return config
  },
  (error) => Promise.reject(error),
)

request.interceptors.response.use(
  (response) => response.data,
  (error) => {
    if (axios.isCancel(error)) return Promise.reject(error)

    const config = error.config ?? {}
    const status = error.response?.status
    const message = resolveApiErrorMessage(error)
    let hadSession = false

    if (status === 401 && !config.skipAuthRedirect) {
      hadSession = clearStoredSession()
      if (hadSession && unauthorizedHandler) {
        unauthorizedHandler()
      }
    }

    if (!config.skipErrorMessage) {
      // 401 只提示一次，避免多个并发请求反复弹出同一条失效消息。
      if (status !== 401 || hadSession) {
        ElMessage.error(message)
      }
    }

    error.message = message
    error.status = status ?? null
    error.apiStatus = status ?? null
    error.apiMessage = message
    error.apiError = true
    error.notified = !config.skipErrorMessage
    return Promise.reject(error)
  },
)

export default request
