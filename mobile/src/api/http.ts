/**
 * 统一网络请求封装（基于 uni.request）
 * - 请求拦截：断网前置拦截、BaseURL 拼接、X-Request-ID 生成、自动注入 Authorization: Bearer <token>
 * - 响应拦截：统一解包 ApiResponse、区分超时/断网/限流/5xx 友好错误提示
 * - 无感续期：收到 code=20002 时自动调用 /auth/refresh（并发单飞锁）并重放挂起请求；
 *             仅在刷新明确返回鉴权失效时清态，弱网超时不破坏本地登录态
 * - 鉴权失效：收到 code=20001/20003/20007、重放仍 20002 或非信封 HTTP 401 时
 *             原子去重清态并弹一次提示后跳转登录页
 */

import { useAuthStore } from '@/stores/auth'
import { useNetworkStore } from '@/stores/network'
import { ROUTES } from '@/utils/router'
import { type ApiResponse, ErrorCode } from './types'

export type HttpMethod = 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'

export interface RequestConfig {
  url: string
  method?: HttpMethod
  data?: Record<string, unknown> | unknown[] | string
  params?: Record<string, string | number | boolean | null | undefined>
  header?: Record<string, string>
  timeout?: number
  /** 无需注入 Authorization（如登录/注册/刷新/健康检查） */
  skipAuth?: boolean
  /** 收到 20002 时跳过自动刷新（如退出登录） */
  skipRefresh?: boolean
  /** 业务报错时是否自动弹 Toast，默认 true */
  showErrorToast?: boolean
  /** 仅用于内部避免刷新后无限重试 */
  _retried?: boolean
}

export class ApiRequestError extends Error {
  code: number
  httpStatus: number
  requestId: string
  data: unknown
  isNetworkError: boolean

  constructor(options: {
    code: number
    message: string
    httpStatus?: number
    requestId?: string
    data?: unknown
    isNetworkError?: boolean
  }) {
    super(options.message)
    this.name = 'ApiRequestError'
    this.code = options.code
    this.httpStatus = options.httpStatus ?? 0
    this.requestId = options.requestId ?? ''
    this.data = options.data ?? null
    this.isNetworkError = options.isNetworkError ?? false
  }
}

const DEFAULT_API_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://127.0.0.1:8000/api/v1'
const DEFAULT_TIMEOUT = 20000

let isRefreshing = false
let isRedirectingToAuth = false
let refreshSubscribers: Array<{
  resolve: (token: string) => void
  reject: (err: unknown) => void
}> = []

function generateRequestId(): string {
  const rand = Math.random().toString(16).slice(2, 10)
  const ts = Date.now().toString(16).slice(-4)
  return `req_${ts}${rand}`
}

function appendQueryParams(
  url: string,
  params?: Record<string, string | number | boolean | null | undefined>,
): string {
  if (!params) return url
  const pairs: string[] = []
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue
    pairs.push(`${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`)
  }
  if (pairs.length === 0) return url
  return `${url}${url.includes('?') ? '&' : '?'}${pairs.join('&')}`
}

function resolveUrl(url: string, params?: RequestConfig['params']): string {
  const fullUrl =
    /^https?:\/\//i.test(url) ||
    url === '/health' ||
    url.startsWith('/health?') ||
    url.startsWith('/api/')
      ? url
      : `${DEFAULT_API_BASE_URL.replace(/\/$/, '')}/${url.replace(/^\//, '')}`
  return appendQueryParams(fullUrl, params)
}

function normalizeRoutePath(route?: string): string {
  if (!route) return ''
  return route.startsWith('/') ? route : `/${route}`
}

function showToastIfNeeded(message: string, showErrorToast: boolean): void {
  if (!showErrorToast || !message) return
  uni.showToast({
    title: message.slice(0, 32),
    icon: 'none',
    duration: 2400,
  })
}

function redirectToAuthPage(toastMessage?: string): void {
  const pages = getCurrentPages()
  const currentRoute =
    pages.length > 0 ? normalizeRoutePath(pages[pages.length - 1].route) : ''
  if (currentRoute === ROUTES.AUTH || isRedirectingToAuth) return

  isRedirectingToAuth = true
  if (toastMessage) {
    showToastIfNeeded(toastMessage, true)
  }

  uni.reLaunch({
    url: ROUTES.AUTH,
    complete: () => {
      setTimeout(() => {
        isRedirectingToAuth = false
      }, 400)
    },
  })
}

function buildNetworkError(rawErr: unknown): ApiRequestError {
  const errMsg =
    rawErr && typeof rawErr === 'object' && 'errMsg' in rawErr
      ? String((rawErr as { errMsg?: unknown }).errMsg ?? '')
      : ''
  const lower = errMsg.toLowerCase()

  if (lower.includes('timeout')) {
    return new ApiRequestError({
      code: -1,
      message: '网络请求超时，请检查信号或稍后重试',
      isNetworkError: true,
    })
  }
  if (lower.includes('abort')) {
    return new ApiRequestError({
      code: -1,
      message: '请求已取消，请稍后重试',
      isNetworkError: true,
    })
  }
  return new ApiRequestError({
    code: -1,
    message: '网络连接异常，请检查网络后重试',
    isNetworkError: true,
  })
}

function isDefinitiveAuthFailure(err: unknown): boolean {
  if (!(err instanceof ApiRequestError)) return false
  if (err.isNetworkError || err.code === -1) return false
  return (
    err.httpStatus === 401 ||
    err.code === ErrorCode.UNAUTHORIZED ||
    err.code === ErrorCode.REFRESH_TOKEN_INVALID ||
    err.code === ErrorCode.ACCOUNT_DISABLED
  )
}

function notifyRefreshSubscribers(token: string | null, err?: unknown): void {
  const list = refreshSubscribers
  refreshSubscribers = []
  list.forEach((sub) => {
    if (token) {
      sub.resolve(token)
    } else {
      sub.reject(err)
    }
  })
}

async function refreshAccessToken(): Promise<string> {
  const authStore = useAuthStore()
  if (!authStore.refreshToken) {
    throw new ApiRequestError({
      code: ErrorCode.REFRESH_TOKEN_INVALID,
      message: '登录状态已失效，请重新登录',
      httpStatus: 401,
    })
  }

  if (isRefreshing) {
    return new Promise<string>((resolve, reject) => {
      refreshSubscribers.push({ resolve, reject })
    })
  }

  isRefreshing = true
  try {
    let res: UniApp.RequestSuccessCallbackResult
    try {
      res = await new Promise<UniApp.RequestSuccessCallbackResult>((resolve, reject) => {
        uni.request({
          url: resolveUrl('/auth/refresh'),
          method: 'POST',
          data: { refresh_token: authStore.refreshToken },
          header: {
            'Content-Type': 'application/json',
            'X-Request-ID': generateRequestId(),
          },
          timeout: DEFAULT_TIMEOUT,
          success: resolve,
          fail: reject,
        })
      })
    } catch (netErr) {
      const err = buildNetworkError(netErr)
      notifyRefreshSubscribers(null, err)
      throw err
    }

    const body = res.data as ApiResponse<{ access_token: string; refresh_token: string }>
    if (res.statusCode === 200 && body && body.code === ErrorCode.OK && body.data?.access_token) {
      authStore.setTokens(body.data.access_token, body.data.refresh_token)
      notifyRefreshSubscribers(body.data.access_token)
      return body.data.access_token
    }

    const err = new ApiRequestError({
      code: body?.code ?? ErrorCode.REFRESH_TOKEN_INVALID,
      message: body?.message ?? '刷新令牌失败，请重新登录',
      httpStatus: res.statusCode,
      requestId: body?.request_id,
    })
    notifyRefreshSubscribers(null, err)
    throw err
  } finally {
    isRefreshing = false
  }
}

/** 请求拦截器：组装请求头并注入 Bearer Token */
function buildRequestOptions(config: RequestConfig): UniApp.RequestOptions {
  const authStore = useAuthStore()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    'X-Request-ID': generateRequestId(),
    ...config.header,
  }

  if (!config.skipAuth && authStore.accessToken) {
    headers.Authorization = `Bearer ${authStore.accessToken}`
  }

  return {
    url: resolveUrl(config.url, config.params),
    method: (config.method ?? 'GET') as UniApp.RequestOptions['method'],
    data: config.data as UniApp.RequestOptions['data'],
    header: headers,
    timeout: config.timeout ?? DEFAULT_TIMEOUT,
  }
}

/** 统一请求入口 */
export async function request<T = unknown>(config: RequestConfig): Promise<T> {
  const showErrorToast = config.showErrorToast ?? true

  // 断网前置快速失败，避免无意义等待 15s 超时
  try {
    const networkStore = useNetworkStore()
    if (!networkStore.isConnected) {
      const offlineErr = new ApiRequestError({
        code: -1,
        message: '当前网络已断开，请检查网络连接',
        isNetworkError: true,
      })
      showToastIfNeeded(offlineErr.message, showErrorToast)
      throw offlineErr
    }
  } catch (err) {
    if (err instanceof ApiRequestError) throw err
  }

  const reqOptions = buildRequestOptions(config)

  let rawResponse: UniApp.RequestSuccessCallbackResult
  try {
    rawResponse = await new Promise<UniApp.RequestSuccessCallbackResult>((resolve, reject) => {
      uni.request({
        ...reqOptions,
        success: resolve,
        fail: reject,
      })
    })
  } catch (netErr) {
    const err = buildNetworkError(netErr)
    showToastIfNeeded(err.message, showErrorToast)
    throw err
  }

  const httpStatus = rawResponse.statusCode
  const body = rawResponse.data as Partial<ApiResponse<T>> | undefined

  // 兼容统一 ApiResponse 信封
  if (body && typeof body === 'object' && typeof body.code === 'number') {
    if (body.code === ErrorCode.OK) {
      return body.data as T
    }

    // Access Token 过期：自动触发无感刷新并重放原请求
    if (
      body.code === ErrorCode.ACCESS_TOKEN_EXPIRED &&
      !config.skipAuth &&
      !config.skipRefresh &&
      !config._retried
    ) {
      try {
        await refreshAccessToken()
        return await request<T>({ ...config, _retried: true })
      } catch (refreshErr) {
        if (isDefinitiveAuthFailure(refreshErr)) {
          const authStore = useAuthStore()
          authStore.clearAuth()
          const msg =
            refreshErr instanceof ApiRequestError && refreshErr.code === ErrorCode.ACCOUNT_DISABLED
              ? refreshErr.message
              : '登录已过期，请重新登录'
          redirectToAuthPage(msg)
        } else if (refreshErr instanceof ApiRequestError) {
          showToastIfNeeded(refreshErr.message, showErrorToast)
        }
        throw refreshErr
      }
    }

    // 未登录 / Refresh Token 失效 / 账号被禁用 / 重放仍过期：清除登录态并原子跳转登录页
    const shouldInvalidateSession =
      body.code === ErrorCode.UNAUTHORIZED ||
      body.code === ErrorCode.REFRESH_TOKEN_INVALID ||
      body.code === ErrorCode.ACCOUNT_DISABLED ||
      (body.code === ErrorCode.ACCESS_TOKEN_EXPIRED && Boolean(config._retried))

    if (shouldInvalidateSession && !config.skipAuth) {
      const authStore = useAuthStore()
      authStore.clearAuth()
      const redirectTip =
        body.code === ErrorCode.ACCOUNT_DISABLED
          ? body.message || '账号已被禁用，请联系管理员'
          : '登录状态已失效，请重新登录'
      redirectToAuthPage(redirectTip)
    }

    const err = new ApiRequestError({
      code: body.code,
      message: body.message || '请求失败',
      httpStatus,
      requestId: body.request_id,
      data: body.data,
    })
    if (!(shouldInvalidateSession && !config.skipAuth)) {
      showToastIfNeeded(err.message, showErrorToast)
    }
    throw err
  }

  if (httpStatus >= 200 && httpStatus < 300) {
    return rawResponse.data as T
  }

  // 非信封 HTTP 401（例如网关拦截）同样清态并跳转登录
  if (httpStatus === 401 && !config.skipAuth) {
    const authStore = useAuthStore()
    authStore.clearAuth()
    redirectToAuthPage('登录状态已失效，请重新登录')
    throw new ApiRequestError({
      code: ErrorCode.UNAUTHORIZED,
      message: '登录状态已失效，请重新登录',
      httpStatus,
    })
  }

  let fallbackMessage = `服务请求失败（HTTP ${httpStatus}）`
  let fallbackCode = ErrorCode.INTERNAL_ERROR
  if (httpStatus === 429) {
    fallbackCode = ErrorCode.RATE_LIMITED
    fallbackMessage = '请求过于频繁，请稍后再试'
  } else if (httpStatus === 413) {
    fallbackCode = ErrorCode.VALIDATION_ERROR
    fallbackMessage = '提交的数据或文件体积过大'
  } else if (httpStatus >= 500) {
    fallbackMessage = '服务暂时繁忙，请稍后重试'
  }

  const fallbackErr = new ApiRequestError({
    code: fallbackCode,
    message: fallbackMessage,
    httpStatus,
  })
  showToastIfNeeded(fallbackErr.message, showErrorToast)
  throw fallbackErr
}

export const http = {
  get<T = unknown>(
    url: string,
    params?: RequestConfig['params'],
    config?: Omit<RequestConfig, 'url' | 'method' | 'params'>,
  ) {
    return request<T>({ ...config, url, method: 'GET', params })
  },
  post<T = unknown>(
    url: string,
    data?: RequestConfig['data'],
    config?: Omit<RequestConfig, 'url' | 'method' | 'data'>,
  ) {
    return request<T>({ ...config, url, method: 'POST', data })
  },
  patch<T = unknown>(
    url: string,
    data?: RequestConfig['data'],
    config?: Omit<RequestConfig, 'url' | 'method' | 'data'>,
  ) {
    return request<T>({ ...config, url, method: 'PATCH', data })
  },
  put<T = unknown>(
    url: string,
    data?: RequestConfig['data'],
    config?: Omit<RequestConfig, 'url' | 'method' | 'data'>,
  ) {
    return request<T>({ ...config, url, method: 'PUT', data })
  },
  delete<T = unknown>(
    url: string,
    params?: RequestConfig['params'],
    config?: Omit<RequestConfig, 'url' | 'method' | 'params'>,
  ) {
    return request<T>({ ...config, url, method: 'DELETE', params })
  },
}
