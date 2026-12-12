import { http } from './http'
import type { HealthData } from './types'

const HEALTH_URL =
  (import.meta.env.VITE_HEALTH_URL as string | undefined) || 'http://127.0.0.1:8000/health'

/** 调用后端 /health 接口检测服务与基础设施状态 */
export function fetchBackendHealth(): Promise<HealthData> {
  return http.get<HealthData>(HEALTH_URL, undefined, {
    skipAuth: true,
    showErrorToast: false,
    timeout: 5000,
  })
}
