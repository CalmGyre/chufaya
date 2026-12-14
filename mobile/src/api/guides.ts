/**
 * 旅游攻略、语音写攻略（AI 润色）、图文插图与公开分享 API 客户端
 */

import { http } from './http'
import type { PageData } from './types'

export type GuideStatus = 'draft' | 'published'
export type GuideSourceType = 'manual' | 'voice'
export type CompanionType = 'solo' | 'couple' | 'friends' | 'family' | 'group'

export interface GuideAttachedPhoto {
  id: number
  title: string | null
  location_name: string | null
  image_url: string | null
  thumb_url: string | null
}

export interface CreateGuidePayload {
  title: string
  city: string
  province?: string | null
  summary?: string | null
  content: string
  days?: number | null
  budget?: number | null
  companion_type?: CompanionType | null
  tags?: string[] | null
  highlights?: string[] | null
  cover_key?: string | null
  photo_ids?: number[] | null
  status?: GuideStatus
}

export interface UpdateGuidePayload {
  title?: string | null
  city?: string | null
  province?: string | null
  summary?: string | null
  content?: string | null
  days?: number | null
  budget?: number | null
  companion_type?: CompanionType | null
  tags?: string[] | null
  highlights?: string[] | null
  cover_key?: string | null
  photo_ids?: number[] | null
  status?: GuideStatus | null
}

export interface VoiceGuidePayload {
  transcript?: string | null
  audio_key?: string | null
  duration_sec?: number | null
  city?: string | null
  province?: string | null
  title?: string | null
  days?: number | null
  budget?: number | null
  companion_type?: CompanionType | null
  cover_key?: string | null
  photo_ids?: number[] | null
  use_ai_polish?: boolean
  status?: GuideStatus
  save_as_draft?: boolean
}

export interface AppendVoiceSegmentPayload {
  transcript: string
  audio_key?: string | null
  duration_sec?: number | null
  section_title?: string | null
}

export interface GuideSummaryItem {
  id: number
  province: string | null
  city: string
  title: string
  summary: string | null
  days: number | null
  budget: number | null
  companion_type: CompanionType | null
  tags: string[]
  cover_url: string | null
  source_type: GuideSourceType
  voice_duration_sec: number | null
  status: GuideStatus
  created_at: string | null
  updated_at: string | null
}

export interface GuideDetailItem extends GuideSummaryItem {
  content: string
  highlights: string[]
  voice_audio_url: string | null
  voice_transcript: string | null
  share_code: string | null
  photo_ids: number[]
  attached_photos: GuideAttachedPhoto[]
}

export interface VoiceGuidePreviewResponse {
  saved: boolean
  guide_id: number | null
  ai_enhanced: boolean
  parsed: GuideDetailItem
}

export interface GuideShareResponse {
  guide_id: number
  share_code: string
  status: string
}

export interface DeleteGuideResponse {
  deleted_guide_id: number
}

export function createGuide(payload: CreateGuidePayload) {
  return http.post<GuideDetailItem>('/guides', payload as unknown as Record<string, unknown>)
}

export function createGuideFromVoice(payload: VoiceGuidePayload) {
  return http.post<VoiceGuidePreviewResponse>(
    '/guides/voice',
    payload as unknown as Record<string, unknown>,
    { timeout: 45000 },
  )
}

export function fetchGuides(
  params?: {
    city?: string
    status?: GuideStatus
    source_type?: GuideSourceType
    q?: string
    page?: number
    page_size?: number
  },
  options?: { showErrorToast?: boolean },
) {
  return http.get<PageData<GuideSummaryItem>>('/guides', params, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}

export function fetchGuideDetail(guideId: number, options?: { showErrorToast?: boolean }) {
  return http.get<GuideDetailItem>(`/guides/${guideId}`, undefined, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}

export function fetchSharedGuide(shareCode: string, options?: { showErrorToast?: boolean }) {
  return http.get<GuideDetailItem>(
    `/guides/shared/${encodeURIComponent(shareCode)}`,
    undefined,
    { showErrorToast: options?.showErrorToast ?? false },
  )
}

export function shareGuide(guideId: number) {
  return http.post<GuideShareResponse>(`/guides/${guideId}/share`)
}

export function updateGuide(guideId: number, payload: UpdateGuidePayload) {
  return http.patch<GuideDetailItem>(
    `/guides/${guideId}`,
    payload as unknown as Record<string, unknown>,
  )
}

export function appendVoiceToGuide(guideId: number, payload: AppendVoiceSegmentPayload) {
  return http.post<GuideDetailItem>(
    `/guides/${guideId}/append-voice`,
    payload as unknown as Record<string, unknown>,
  )
}

export function deleteGuide(guideId: number) {
  return http.delete<DeleteGuideResponse>(`/guides/${guideId}`)
}
