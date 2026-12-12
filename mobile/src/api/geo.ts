/**
 * 地理逆编码与 POI 搜索 API 客户端（EXIF GPS -> 省/市/景区）
 */

import { http } from './http'
import type { CoordType } from './footprints'

export interface RegeoPointInput {
  client_id?: string | null
  lng: number
  lat: number
  coord_type?: CoordType
}

export interface RegeoResultItem {
  client_id: string | null
  lng: number
  lat: number
  province: string
  city: string
  district: string | null
  location_name: string | null
  formatted_address: string | null
  adcode: string | null
  source: 'amap' | 'cache' | 'local'
}

export interface BatchRegeoResponse {
  items: RegeoResultItem[]
}

export interface PoiSearchItem {
  poi_id: string
  name: string
  province: string
  city: string
  district: string | null
  address: string | null
  lng: number
  lat: number
  category: string | null
}

export interface PoiSearchResponse {
  source: 'amap' | 'local'
  items: PoiSearchItem[]
}

export function batchRegeoPoints(points: RegeoPointInput[], options?: { showErrorToast?: boolean }) {
  return http.post<BatchRegeoResponse>(
    '/geo/regeo',
    { points } as unknown as Record<string, unknown>,
    { showErrorToast: options?.showErrorToast ?? false },
  )
}

export function searchGeoPoi(
  params: { q: string; city?: string; limit?: number },
  options?: { showErrorToast?: boolean },
) {
  return http.get<PoiSearchResponse>('/geo/poi', params, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}
