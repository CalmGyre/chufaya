/**
 * 单次旅程与 Day 1/Day 2 时间轴记忆节点 API 客户端
 */

import { http } from './http'
import type { GuideDetailItem } from './guides'

export type TripStatus = 'ongoing' | 'completed'
export type TripCompanionType = 'solo' | 'couple' | 'friends' | 'family' | 'group'
export type NodeMoodType = 'happy' | 'amazed' | 'relaxed' | 'foodie' | 'tired' | 'moved'

export interface CreateTripPayload {
  title: string
  status?: TripStatus
  start_date?: string | null
  end_date?: string | null
  cities?: string[]
  companion_type?: TripCompanionType | null
  description?: string | null
}

export interface UpdateTripPayload {
  title?: string | null
  status?: TripStatus | null
  start_date?: string | null
  end_date?: string | null
  cities?: string[] | null
  companion_type?: TripCompanionType | null
  description?: string | null
}

export interface CreateTripNodePayload {
  record_date: string
  province?: string | null
  city: string
  location_name: string
  content?: string | null
  mood?: NodeMoodType | null
  tags?: string[] | null
  lng?: number | null
  lat?: number | null
  auto_light_city?: boolean
}

export interface TripNodeItem {
  id: number
  trip_id: number
  record_date: string
  day_index: number
  province: string | null
  city: string | null
  location_name: string | null
  content: string | null
  mood: string | null
  tags: string[]
  lng: number | null
  lat: number | null
  created_at: string | null
}

export interface TripDayGroup {
  day_index: number
  date: string
  cities: string[]
  nodes: TripNodeItem[]
}

export interface TripSummaryItem {
  id: number
  title: string
  status: TripStatus
  start_date: string | null
  end_date: string | null
  cities: string[]
  companion_type: string | null
  description: string | null
  node_count: number
  photo_count: number
  created_at: string | null
  updated_at: string | null
}

export interface TripDetailItem extends TripSummaryItem {
  days: TripDayGroup[]
}

export function createTrip(payload: CreateTripPayload) {
  return http.post<TripSummaryItem>('/trips', payload as unknown as Record<string, unknown>)
}

export function fetchTrips(
  params?: { status?: TripStatus },
  options?: { showErrorToast?: boolean },
) {
  return http.get<TripSummaryItem[]>('/trips', params, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}

export function fetchTripDetail(tripId: number, options?: { showErrorToast?: boolean }) {
  return http.get<TripDetailItem>(`/trips/${tripId}`, undefined, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}

export function updateTrip(tripId: number, payload: UpdateTripPayload) {
  return http.patch<TripSummaryItem>(
    `/trips/${tripId}`,
    payload as unknown as Record<string, unknown>,
  )
}

export function deleteTrip(tripId: number) {
  return http.delete<{ deleted_trip_id: number }>(`/trips/${tripId}`)
}

export function addTripNode(tripId: number, payload: CreateTripNodePayload) {
  return http.post<TripNodeItem>(
    `/trips/${tripId}/nodes`,
    payload as unknown as Record<string, unknown>,
  )
}

export function deleteTripNode(tripId: number, nodeId: number) {
  return http.delete<{ deleted_node_id: number }>(`/trips/${tripId}/nodes/${nodeId}`)
}

export function generateGuideFromTrip(tripId: number) {
  return http.post<GuideDetailItem>(`/trips/${tripId}/generate-guide`, undefined, {
    timeout: 30000,
  })
}
