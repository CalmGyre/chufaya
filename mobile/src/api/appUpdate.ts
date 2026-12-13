import { http } from './http'

export interface AppReleaseInfo {
  tag_name: string
  version: string
  release_name: string
  release_notes: string
  apk_name: string
  apk_size: number
  download_url: string
  github_download_url: string
  published_at: string
  has_update: boolean
  force_update: boolean
}

export function fetchLatestAppRelease(currentVersion?: string, refresh = false) {
  return http.get<AppReleaseInfo>(
    '/app/latest',
    {
      current_version: currentVersion,
      refresh: refresh ? 'true' : undefined,
    },
    {
      skipAuth: true,
      showErrorToast: false,
      timeout: 12000,
    },
  )
}
