/**
 * 运行时后端服务地址配置（支持在 APK / H5 内动态切换后端服务器地址）
 */

export const SERVER_ORIGIN_STORAGE_KEY = 'chufaya_server_origin'

const FALLBACK_API_BASE_URL = 'http://127.0.0.1:8000/api/v1'
const FALLBACK_HEALTH_URL = 'http://127.0.0.1:8000/health'

/** 规范化用户输入的后端服务地址，返回形如 https://api.example.com 或 http://192.168.1.10:8000 的 origin */
export function normalizeServerOrigin(raw: string): string {
  const trimmed = raw.trim()
  if (!trimmed) return ''

  const withProtocol = /^https?:\/\//i.test(trimmed) ? trimmed : `http://${trimmed}`
  const cleaned = withProtocol
    .replace(/\/+$/, '')
    .replace(/\/api\/v1$/i, '')
    .replace(/\/api$/i, '')
    .replace(/\/health$/i, '')
    .replace(/\/+$/, '')

  if (!/^https?:\/\/[^/\s]+/i.test(cleaned)) {
    throw new Error('服务地址格式不正确，请输入如 http://192.168.1.10:8000 或 https://api.example.com')
  }
  return cleaned
}

export function getCustomServerOrigin(): string {
  try {
    const saved = uni.getStorageSync(SERVER_ORIGIN_STORAGE_KEY)
    return typeof saved === 'string' ? saved.trim() : ''
  } catch {
    return ''
  }
}

export function setCustomServerOrigin(raw: string): string {
  const normalized = normalizeServerOrigin(raw)
  try {
    if (normalized) {
      uni.setStorageSync(SERVER_ORIGIN_STORAGE_KEY, normalized)
    } else {
      uni.removeStorageSync(SERVER_ORIGIN_STORAGE_KEY)
    }
  } catch {
    // 忽略受限环境存储异常
  }
  return normalized
}

export function getDefaultApiBaseUrl(): string {
  return (import.meta.env.VITE_API_BASE_URL as string | undefined) || FALLBACK_API_BASE_URL
}

export function getDefaultHealthUrl(): string {
  const envHealth = import.meta.env.VITE_HEALTH_URL as string | undefined
  if (envHealth) return envHealth

  const envApi = import.meta.env.VITE_API_BASE_URL as string | undefined
  if (envApi && /^https?:\/\//i.test(envApi)) {
    return `${envApi.replace(/\/+$/, '').replace(/\/api\/v1$/i, '')}/health`
  }
  return FALLBACK_HEALTH_URL
}

export function getApiBaseUrl(): string {
  const custom = getCustomServerOrigin()
  if (custom) return `${custom}/api/v1`
  return getDefaultApiBaseUrl()
}

export function getHealthUrl(): string {
  const custom = getCustomServerOrigin()
  if (custom) return `${custom}/health`
  return getDefaultHealthUrl()
}

/** 将接口路径解析为完整请求地址（动态响应运行期服务地址切换） */
export function resolveApiUrl(url: string): string {
  if (/^https?:\/\//i.test(url)) return url

  const custom = getCustomServerOrigin()
  if (url === '/health' || url.startsWith('/health?') || url.startsWith('/api/')) {
    return custom ? `${custom}${url}` : url
  }

  return `${getApiBaseUrl().replace(/\/+$/, '')}/${url.replace(/^\/+/, '')}`
}
