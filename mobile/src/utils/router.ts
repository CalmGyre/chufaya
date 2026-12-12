/**
 * 统一路由常量与导航封装（涵盖 4 个清晰分工的底部 Tab 及全部核心业务子页）
 */

import { useAuthStore } from '@/stores/auth'

export const ROUTES = {
  HOME: '/pages/home/index',
  EXPLORE: '/pages/explore/index',
  FOOTPRINT: '/pages/footprint/index',
  PROFILE: '/pages/profile/index',
  AUTH: '/pages/auth/index',
  PHOTO_WALL: '/pages/photo-wall/index',
  GUIDES: '/pages/guides/index',
  GUIDE_DETAIL: '/pages/guide-detail/index',
  EXPLORE_DETAIL: '/pages/explore-detail/index',
  QUICK_RECORD: '/pages/quick-record/index',
  TRIP_FORM: '/pages/trip-form/index',
  IMPORT_PREVIEW: '/pages/import-preview/index',
  TRIP_DETAIL: '/pages/trip-detail/index',
  PHOTO_DETAIL: '/pages/photo-detail/index',
} as const

export type RoutePath = (typeof ROUTES)[keyof typeof ROUTES]

const TAB_ROUTES = new Set<string>([
  ROUTES.HOME,
  ROUTES.EXPLORE,
  ROUTES.FOOTPRINT,
  ROUTES.PROFILE,
])

function buildUrlWithQuery(path: RoutePath, query?: Record<string, string | number | undefined>) {
  if (!query) return path
  const pairs = Object.entries(query)
    .filter(([, v]) => v !== undefined && v !== '')
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`)
  return pairs.length > 0 ? `${path}?${pairs.join('&')}` : path
}

export function navigateTo(
  path: RoutePath,
  options?: {
    query?: Record<string, string | number | undefined>
    requireAuth?: boolean
  },
): void {
  if (options?.requireAuth) {
    const authStore = useAuthStore()
    if (!authStore.isLoggedIn) {
      uni.navigateTo({ url: ROUTES.AUTH })
      return
    }
  }

  if (TAB_ROUTES.has(path)) {
    uni.switchTab({ url: path })
    return
  }

  uni.navigateTo({ url: buildUrlWithQuery(path, options?.query) })
}

export function switchTab(
  path:
    | typeof ROUTES.HOME
    | typeof ROUTES.EXPLORE
    | typeof ROUTES.FOOTPRINT
    | typeof ROUTES.PROFILE,
): void {
  uni.switchTab({ url: path })
}

export function navigateBack(delta = 1): void {
  const pages = getCurrentPages()
  if (pages.length > 1) {
    uni.navigateBack({ delta })
  } else {
    uni.switchTab({ url: ROUTES.HOME })
  }
}
