/**
 * axios 封装。
 *
 * - baseURL 取自 `import.meta.env.VITE_API_BASE`（默认 `/api`，走 Vite 代理）
 * - 请求拦截器注入 `Authorization: Bearer <token>`
 * - 响应拦截器：直接解包 `response.data`；401 → 清 token 并跳登录；其他错误统一 ElMessage
 */

import axios, { type AxiosError, type AxiosInstance, type AxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'

import type { ApiError } from '@/types/models'

const ACCESS_TOKEN_KEY = 'bookrec:access'
const REFRESH_TOKEN_KEY = 'bookrec:refresh'

/** token 读写（localStorage 持久化，刷新页面不丢登录态） */
export const tokenStorage = {
  getAccess(): string {
    return localStorage.getItem(ACCESS_TOKEN_KEY) ?? ''
  },
  getRefresh(): string {
    return localStorage.getItem(REFRESH_TOKEN_KEY) ?? ''
  },
  set(access: string, refresh: string): void {
    localStorage.setItem(ACCESS_TOKEN_KEY, access)
    localStorage.setItem(REFRESH_TOKEN_KEY, refresh)
  },
  clear(): void {
    localStorage.removeItem(ACCESS_TOKEN_KEY)
    localStorage.removeItem(REFRESH_TOKEN_KEY)
  },
}

const baseURL = (import.meta.env.VITE_API_BASE || '/api').replace(/\/$/, '')

export const http: AxiosInstance = axios.create({
  baseURL,
  timeout: 15000,
  headers: { 'Content-Type': 'application/json' },
})

// ---------------------------------------------------------------- 请求拦截器
http.interceptors.request.use((config) => {
  const token = tokenStorage.getAccess()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// ---------------------------------------------------------------- 响应拦截器
let redirectingToLogin = false

http.interceptors.response.use(
  // 直接把业务数据交出去，调用方不用每次写 .data
  (response) => response.data,
  (error: AxiosError<ApiError>) => {
    const status = error.response?.status
    const payload = error.response?.data
    const isAuthRequest = (error.config?.url ?? '').includes('/auth/')

    // 401：token 失效。登录接口本身的 401（账号密码错）不跳转，只提示
    if (status === 401 && !isAuthRequest) {
      tokenStorage.clear()
      if (!redirectingToLogin && !location.pathname.startsWith('/login')) {
        redirectingToLogin = true
        ElMessage.warning('登录已过期，请重新登录')
        const redirect = encodeURIComponent(location.pathname + location.search)
        location.assign(`/login?redirect=${redirect}`)
      }
      return Promise.reject(error)
    }

    const message =
      payload?.message ||
      (status ? `请求失败（${status}）` : '网络异常，请确认后端服务已启动（http://127.0.0.1:8000）')
    ElMessage.error(message)
    return Promise.reject(error)
  },
)

/**
 * 统一请求入口。
 *
 * 响应拦截器已经解包成业务数据，但 axios 的类型签名仍是 AxiosResponse，
 * 因此这里做一次显式收窄，让调用方拿到正确的泛型类型。
 */
async function request<T>(config: AxiosRequestConfig): Promise<T> {
  const data = (await http.request(config)) as unknown as T
  return data
}

export function get<T>(url: string, params?: Record<string, unknown>): Promise<T> {
  return request<T>({ url, method: 'GET', params })
}

export function post<T>(url: string, data?: unknown): Promise<T> {
  return request<T>({ url, method: 'POST', data })
}

export function patch<T>(url: string, data?: unknown): Promise<T> {
  return request<T>({ url, method: 'PATCH', data })
}

export function del<T = void>(url: string): Promise<T> {
  return request<T>({ url, method: 'DELETE' })
}

/** 从 axios 错误里取后端统一错误体（组件里需要区分错误码时用） */
export function extractApiError(error: unknown): ApiError | null {
  if (axios.isAxiosError(error)) {
    return (error.response?.data as ApiError | undefined) ?? null
  }
  return null
}
