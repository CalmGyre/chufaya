import { getHealthUrl } from '@/utils/serverConfig'
import { http } from './http'
import type { HealthData } from './types'

/** 调用后端 /health 接口检测服务与基础设施状态 */
export function fetchBackendHealth(): Promise<HealthData> {
  return http.get<HealthData>(getHealthUrl(), undefined, {
    skipAuth: true,
    showErrorToast: false,
    timeout: 5000,
  })
}
