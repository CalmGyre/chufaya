import { Capacitor, registerPlugin, type PluginListenerHandle } from '@capacitor/core'
import type { AppReleaseInfo } from '@/api'
import { getApiBaseUrl } from './serverConfig'

export interface AppVersionResult {
  versionName: string
  versionCode: number
  isNativeAndroid: boolean
}

interface DownloadProgressEvent {
  percent: number
  downloadedBytes: number
  totalBytes: number
}

export interface InAppUpdateResult {
  installed: boolean
  needsPermission: boolean
  filePath?: string
}

interface AppUpdaterPlugin {
  getAppVersion(): Promise<AppVersionResult>
  downloadAndInstall(options: {
    url: string
    fallbackUrl?: string
    fileName?: string
    expectedSize?: number
  }): Promise<InAppUpdateResult>
  addListener(
    eventName: 'downloadProgress',
    listenerFunc: (event: DownloadProgressEvent) => void,
  ): Promise<PluginListenerHandle>
}

const AppUpdater = registerPlugin<AppUpdaterPlugin>('AppUpdater')

export const SKIPPED_UPDATE_VERSION_KEY = 'chufaya_skipped_update_version'
const FALLBACK_APP_VERSION =
  (import.meta.env.VITE_APP_VERSION as string | undefined) || '1.0.3'

export function isNativeAndroidApp(): boolean {
  try {
    return Capacitor.isNativePlatform() && Capacitor.getPlatform() === 'android'
  } catch {
    return false
  }
}

export async function getInstalledAppVersion(): Promise<AppVersionResult> {
  if (isNativeAndroidApp()) {
    try {
      return await AppUpdater.getAppVersion()
    } catch {
      // 回退构建期版本号
    }
  }
  return {
    versionName: FALLBACK_APP_VERSION,
    versionCode: 103,
    isNativeAndroid: false,
  }
}

export function compareSemver(latest: string, current: string): number {
  const parse = (v: string): [number, number, number] => {
    const parts = (v || '').trim().replace(/^v/i, '').split('.')
    const nums = parts.slice(0, 3).map((p) => {
      const m = /^(\d+)/.exec(p.trim())
      return m ? Number(m[1]) : 0
    })
    while (nums.length < 3) nums.push(0)
    return [nums[0], nums[1], nums[2]]
  }
  const a = parse(latest)
  const b = parse(current)
  for (let i = 0; i < 3; i += 1) {
    if (a[i] > b[i]) return 1
    if (a[i] < b[i]) return -1
  }
  return 0
}

export function resolveApkDownloadUrls(release: AppReleaseInfo): {
  primaryUrl: string
  fallbackUrl: string
} {
  const relPath = release.download_url || ''
  let primaryUrl = relPath
  if (relPath && !/^https?:\/\//i.test(relPath)) {
    const apiBase = getApiBaseUrl().replace(/\/+$/, '')
    if (/^https?:\/\//i.test(apiBase)) {
      const origin = apiBase.replace(/\/api\/v1$/i, '').replace(/\/+$/, '')
      primaryUrl = `${origin}${relPath.startsWith('/') ? '' : '/'}${relPath}`
    }
  }
  return {
    primaryUrl: primaryUrl || release.github_download_url,
    fallbackUrl: release.github_download_url || '',
  }
}

export async function startInAppUpdate(
  release: AppReleaseInfo,
  onProgress?: (percent: number) => void,
): Promise<InAppUpdateResult> {
  const { primaryUrl, fallbackUrl } = resolveApkDownloadUrls(release)

  if (isNativeAndroidApp()) {
    let listener: PluginListenerHandle | null = null
    try {
      listener = await AppUpdater.addListener('downloadProgress', (ev) => {
        if (onProgress && typeof ev.percent === 'number') {
          onProgress(ev.percent)
        }
      })
      const result = await AppUpdater.downloadAndInstall({
        url: primaryUrl,
        fallbackUrl,
        fileName: release.apk_name || `chufaya-${release.tag_name}.apk`,
        expectedSize: release.apk_size || 0,
      })
      return {
        installed: Boolean(result?.installed),
        needsPermission: Boolean(result?.needsPermission),
        filePath: result?.filePath,
      }
    } finally {
      if (listener) {
        await listener.remove().catch(() => undefined)
      }
    }
  }

  // H5 浏览器兜底：直接新窗口打开国内服务器缓存代理下载链接
  if (typeof window !== 'undefined') {
    window.open(primaryUrl, '_blank')
  }
  return { installed: true, needsPermission: false }
}

export function getSkippedUpdateVersion(): string {
  try {
    const val = uni.getStorageSync(SKIPPED_UPDATE_VERSION_KEY)
    return typeof val === 'string' ? val.trim() : ''
  } catch {
    return ''
  }
}

export function setSkippedUpdateVersion(tagName: string): void {
  try {
    if (tagName) {
      uni.setStorageSync(SKIPPED_UPDATE_VERSION_KEY, tagName)
    } else {
      uni.removeStorageSync(SKIPPED_UPDATE_VERSION_KEY)
    }
  } catch {
    // 忽略受限存储异常
  }
}
