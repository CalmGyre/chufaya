/**
 * 全局旅行一站式搜索 API 客户端（/api/v1/search）
 */

import { http } from './http'

export interface SearchCityHit {
  city: string
  province: string
  intro: string
  matched_hint: string | null
}

export interface SearchFootprintHit {
  footprint_id: number
  city: string
  province: string
  footprint_type: 'visited' | 'wishlist'
  note: string | null
}

export interface SearchTripHit {
  id: number
  title: string
  status: 'ongoing' | 'completed'
  start_date: string | null
  cities: string[]
}

export interface SearchPhotoHit {
  id: number
  city: string
  title: string | null
  location_name: string | null
  thumb_url: string | null
}

export interface SearchGuideHit {
  id: number
  city: string
  title: string
  summary: string | null
  source_type: string
}

export interface GlobalSearchResponse {
  keyword: string
  cities: SearchCityHit[]
  footprints: SearchFootprintHit[]
  trips: SearchTripHit[]
  photos: SearchPhotoHit[]
  guides: SearchGuideHit[]
}

export function fetchGlobalSearch(
  keyword: string,
  limit = 6,
  options?: { showErrorToast?: boolean },
) {
  return http.get<GlobalSearchResponse>(
    '/search',
    { q: keyword.trim(), limit },
    { showErrorToast: options?.showErrorToast ?? false },
  )
}
