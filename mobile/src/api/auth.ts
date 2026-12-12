import { http } from './http'
import type { UserInfo } from '@/stores/auth'

export interface AuthSessionResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: UserInfo
}

export function loginByPassword(payload: { account: string; password: string }) {
  return http.post<AuthSessionResponse>('/auth/login', payload, { skipAuth: true })
}

export function registerByPassword(payload: {
  account: string
  password: string
  nickname?: string
}) {
  return http.post<AuthSessionResponse>('/auth/register', payload, { skipAuth: true })
}

export function logoutSession(refreshToken: string) {
  return http.post<null>(
    '/auth/logout',
    { refresh_token: refreshToken },
    { skipRefresh: true, showErrorToast: false },
  )
}
