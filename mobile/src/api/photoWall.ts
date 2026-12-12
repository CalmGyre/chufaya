/**
 * 城市旅行照片墙存档模块数据模型与 API 调用（对齐 docs/API.md 3.8.2）
 */

import { http } from './http'
import type { CoordType } from './footprints'
import type { PageData } from './types'

export interface ArchivePhotoInput {
  object_key: string
  thumb_key: string
  title?: string | null
  caption?: string | null
  location_name?: string | null
  taken_at?: string | null
  lng?: number | null
  lat?: number | null
  coord_type?: CoordType
  width?: number | null
  height?: number | null
  file_size?: number | null
  mime_type?: string
  tags?: string[] | null
  is_city_cover?: boolean
}

export interface BatchArchivePhotosPayload {
  province: string
  city: string
  auto_light_city?: boolean
  photos: ArchivePhotoInput[]
}

export interface UpdatePhotoWallItemPayload {
  title?: string | null
  caption?: string | null
  location_name?: string | null
  taken_at?: string | null
  lng?: number | null
  lat?: number | null
  coord_type?: CoordType
  tags?: string[] | null
}

export interface PhotoWallItem {
  id: number
  footprint_id: number | null
  province: string
  city: string
  location_name: string | null
  title: string | null
  caption: string | null
  image_url: string | null
  thumb_url: string | null
  width: number | null
  height: number | null
  file_size: number | null
  mime_type: string
  taken_at: string | null
  lng: number | null
  lat: number | null
  tags: string[]
  is_city_cover: boolean
  created_at: string | null
  updated_at: string | null
}

export interface BatchArchivePhotosResponse {
  province: string
  city: string
  footprint_id: number | null
  city_auto_lit: boolean
  archived_count: number
  items: PhotoWallItem[]
}

export interface CityPhotoWallGroup {
  province: string
  city: string
  footprint_id: number | null
  photo_count: number
  cover_photo_id: number | null
  cover_thumb_url: string | null
  latest_taken_at: string | null
  tags: string[]
}

export interface CityPhotoWallGroupsResponse {
  total_cities: number
  total_photos: number
  cities: CityPhotoWallGroup[]
}

export interface SetCityCoverResponse {
  city: string
  cover_photo_id: number
  cover_url: string | null
}

export interface DeletePhotoWallItemResponse {
  deleted_photo_id: number
}

export function archivePhotoWallPhotos(payload: BatchArchivePhotosPayload) {
  return http.post<BatchArchivePhotosResponse>(
    '/photo-wall/photos',
    payload as unknown as Record<string, unknown>,
  )
}

export function fetchPhotoWallCities(
  params?: { province?: string; q?: string },
  options?: { showErrorToast?: boolean },
) {
  return http.get<CityPhotoWallGroupsResponse>('/photo-wall/cities', params, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}

export function fetchPhotoWallPhotos(
  params?: {
    city?: string
    province?: string
    tag?: string
    q?: string
    order?: 'desc' | 'asc'
    page?: number
    page_size?: number
  },
  options?: { showErrorToast?: boolean },
) {
  return http.get<PageData<PhotoWallItem>>('/photo-wall/photos', params, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}

export function fetchPhotoWallDetail(photoId: number, options?: { showErrorToast?: boolean }) {
  return http.get<PhotoWallItem>(`/photo-wall/photos/${photoId}`, undefined, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}

export function updatePhotoWallItem(photoId: number, payload: UpdatePhotoWallItemPayload) {
  return http.patch<PhotoWallItem>(
    `/photo-wall/photos/${photoId}`,
    payload as unknown as Record<string, unknown>,
  )
}

export function setPhotoWallCityCover(photoId: number) {
  return http.post<SetCityCoverResponse>(`/photo-wall/photos/${photoId}/set-cover`)
}

export function deletePhotoWallItem(photoId: number) {
  return http.delete<DeletePhotoWallItemResponse>(`/photo-wall/photos/${photoId}`)
}
