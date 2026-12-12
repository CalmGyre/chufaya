/**
 * 足迹地图点亮、想去心愿单、多次重游感想时间轴与旅行勋章 API 客户端
 */

import { http } from './http'

export type CoordType = 'gcj02' | 'wgs84'
export type ThoughtMood = 'happy' | 'amazed' | 'relaxed' | 'foodie' | 'moved' | 'healing'
export type FootprintType = 'visited' | 'wishlist'

export interface ThoughtLogItem {
  id: string
  visited_date: string | null
  companion_type: string | null
  mood: string | null
  content: string
  created_at: string | null
}

export interface AddThoughtPayload {
  visited_date?: string | null
  companion_type?: 'solo' | 'couple' | 'friends' | 'family' | 'group' | null
  mood?: ThoughtMood | null
  content: string
}

export interface TravelAchievementItem {
  code: string
  title: string
  icon: string
  description: string
  unlocked: boolean
  progress_current: number
  progress_target: number
  tier: 'bronze' | 'silver' | 'gold' | 'aurora'
}

export interface AchievementsResponse {
  unlocked_count: number
  total_count: number
  traveler_rank: string
  achievements: TravelAchievementItem[]
}

export interface LightCityPayload {
  province: string
  city: string
  adcode?: string | null
  lng?: number | null
  lat?: number | null
  coord_type?: CoordType
  visited_date?: string | null
  companion_type?: 'solo' | 'couple' | 'friends' | 'family' | 'group' | null
  mood?: ThoughtMood | null
  note?: string | null
  cover_key?: string | null
}

export interface WishlistCityPayload {
  province: string
  city: string
  adcode?: string | null
  lng?: number | null
  lat?: number | null
  coord_type?: CoordType
  note?: string | null
}

export interface UpdateFootprintPayload {
  visited_date?: string | null
  note?: string | null
  cover_key?: string | null
  lng?: number | null
  lat?: number | null
}

export interface FootprintPreviewPhoto {
  id: number
  thumb_url: string | null
  location_name: string | null
}

export interface CityFootprintItem {
  footprint_id: number
  province: string
  city: string
  adcode: string | null
  center_lng: number
  center_lat: number
  visit_count: number
  photo_count: number
  first_visited_date: string | null
  last_visited_date: string | null
  light_source: string
  footprint_type: FootprintType
  note: string | null
  thought_logs: ThoughtLogItem[]
  cover_url: string | null
  created_at: string | null
  updated_at: string | null
}

export interface FootprintSummary {
  province_count: number
  city_count: number
  wishlist_count: number
  total_china_provinces: number
  province_coverage_rate: number
  photo_count: number
  years: number[]
}

export interface LightCityResponse {
  is_newly_lit: boolean
  converted_from_wishlist: boolean
  footprint: CityFootprintItem
  summary: FootprintSummary
}

export interface WishlistCityResponse {
  is_newly_added: boolean
  already_visited: boolean
  item: CityFootprintItem
  wishlist_count: number
}

export interface FootprintMarker {
  footprint_id: number
  province: string
  city: string
  lng: number
  lat: number
  visit_count: number
  photo_count: number
  first_visited_date?: string | null
  last_visited_date: string | null
  footprint_type: FootprintType
  cover_thumb_url: string | null
  note: string | null
  thought_logs: ThoughtLogItem[]
  preview_photos: FootprintPreviewPhoto[]
}

export interface GlobalFootprintResponse {
  summary: FootprintSummary
  markers: FootprintMarker[]
  wishlist_markers: FootprintMarker[]
  achievements: TravelAchievementItem[]
}

export interface ProvinceFootprintGroup {
  province: string
  city_count: number
  cities: CityFootprintItem[]
}

export interface LitCitiesResponse {
  province_count: number
  city_count: number
  wishlist_count: number
  total_china_provinces: number
  province_coverage_rate: number
  provinces: ProvinceFootprintGroup[]
}

export interface DeleteFootprintResponse {
  deleted_footprint_id: number
}

export function lightCityFootprint(payload: LightCityPayload) {
  return http.post<LightCityResponse>(
    '/footprints/cities/light',
    payload as unknown as Record<string, unknown>,
  )
}

export function addWishlistCity(payload: WishlistCityPayload) {
  return http.post<WishlistCityResponse>(
    '/footprints/wishlist',
    payload as unknown as Record<string, unknown>,
  )
}

export function fetchWishlistCities(options?: { showErrorToast?: boolean }) {
  return http.get<CityFootprintItem[]>('/footprints/wishlist', undefined, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}

export function removeWishlistCity(footprintId: number) {
  return http.delete<DeleteFootprintResponse>(`/footprints/wishlist/${footprintId}`)
}

export function fetchTravelAchievements(options?: { showErrorToast?: boolean }) {
  return http.get<AchievementsResponse>('/footprints/achievements', undefined, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}

export function addCityThought(footprintId: number, payload: AddThoughtPayload) {
  return http.post<CityFootprintItem>(
    `/footprints/cities/${footprintId}/thoughts`,
    payload as unknown as Record<string, unknown>,
  )
}

export function deleteCityThought(footprintId: number, thoughtId: string) {
  return http.delete<CityFootprintItem>(
    `/footprints/cities/${footprintId}/thoughts/${encodeURIComponent(thoughtId)}`,
  )
}

export function fetchLitCities(options?: { showErrorToast?: boolean }) {
  return http.get<LitCitiesResponse>('/footprints/cities', undefined, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}

export function fetchGlobalFootprints(
  params?: { province?: string; city?: string; bbox?: string; year?: number },
  options?: { showErrorToast?: boolean },
) {
  return http.get<GlobalFootprintResponse>('/footprints/global', params, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}

export function updateCityFootprint(footprintId: number, payload: UpdateFootprintPayload) {
  return http.patch<CityFootprintItem>(
    `/footprints/cities/${footprintId}`,
    payload as unknown as Record<string, unknown>,
  )
}

export function deleteCityFootprint(footprintId: number) {
  return http.delete<DeleteFootprintResponse>(`/footprints/cities/${footprintId}`)
}
