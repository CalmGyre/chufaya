import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { useTripStore } from './trip'
import { useUploadQueueStore } from './uploadQueue'

export interface UserInfo {
  id: number
  account: string
  nickname: string
  avatar_url: string | null
}

export const ACCESS_TOKEN_KEY = 'cfy_access_token'
export const REFRESH_TOKEN_KEY = 'cfy_refresh_token'
export const USER_INFO_KEY = 'cfy_user_info'

export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref<string>('')
  const refreshToken = ref<string>('')
  const userInfo = ref<UserInfo | null>(null)

  const isLoggedIn = computed(() => Boolean(accessToken.value))

  function hydrate(): void {
    try {
      const savedAccess = uni.getStorageSync(ACCESS_TOKEN_KEY)
      const savedRefresh = uni.getStorageSync(REFRESH_TOKEN_KEY)
      accessToken.value = typeof savedAccess === 'string' ? savedAccess : ''
      refreshToken.value = typeof savedRefresh === 'string' ? savedRefresh : ''
    } catch {
      accessToken.value = ''
      refreshToken.value = ''
    }

    try {
      const savedUser = uni.getStorageSync(USER_INFO_KEY)
      userInfo.value =
        typeof savedUser === 'string' && savedUser.trim()
          ? (JSON.parse(savedUser) as UserInfo)
          : null
    } catch {
      // 仅清理损坏的 userInfo，避免误删有效 Token
      userInfo.value = null
      try {
        uni.removeStorageSync(USER_INFO_KEY)
      } catch {
        // ignore
      }
    }
  }

  function setTokens(nextAccessToken: string, nextRefreshToken?: string): void {
    accessToken.value = nextAccessToken
    uni.setStorageSync(ACCESS_TOKEN_KEY, nextAccessToken)
    if (nextRefreshToken !== undefined) {
      refreshToken.value = nextRefreshToken
      uni.setStorageSync(REFRESH_TOKEN_KEY, nextRefreshToken)
    }
  }

  function setUserInfo(user: UserInfo | null): void {
    userInfo.value = user
    if (user) {
      uni.setStorageSync(USER_INFO_KEY, JSON.stringify(user))
    } else {
      uni.removeStorageSync(USER_INFO_KEY)
    }
  }

  function setSession(payload: {
    access_token: string
    refresh_token: string
    user?: UserInfo | null
  }): void {
    const prevUserId = userInfo.value?.id
    const nextUserId = payload.user?.id
    if (prevUserId && nextUserId && prevUserId !== nextUserId) {
      try {
        useTripStore().reset()
        useUploadQueueStore().reset()
      } catch {
        // ignore
      }
    }
    setTokens(payload.access_token, payload.refresh_token)
    if (payload.user !== undefined) {
      setUserInfo(payload.user)
    }
  }

  function clearAuth(): void {
    accessToken.value = ''
    refreshToken.value = ''
    userInfo.value = null
    try {
      uni.removeStorageSync(ACCESS_TOKEN_KEY)
      uni.removeStorageSync(REFRESH_TOKEN_KEY)
      uni.removeStorageSync(USER_INFO_KEY)
    } catch {
      // ignore
    }
    // 切换或退出账号时同步清理其他业务 Store，防止跨账号数据串号
    try {
      useTripStore().reset()
      useUploadQueueStore().reset()
    } catch {
      // ignore if pinia not active
    }
  }

  return {
    accessToken,
    refreshToken,
    userInfo,
    isLoggedIn,
    hydrate,
    setTokens,
    setUserInfo,
    setSession,
    clearAuth,
  }
})
