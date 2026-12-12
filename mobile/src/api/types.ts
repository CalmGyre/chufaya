/**
 * 全局 API 响应类型与错误码常量（严格对齐 docs/API.md）
 */

export enum ErrorCode {
  OK = 0,
  VALIDATION_ERROR = 10001,
  NOT_FOUND = 10002,
  FORBIDDEN = 10003,
  RATE_LIMITED = 10004,
  CONFLICT = 10005,

  UNAUTHORIZED = 20001,
  ACCESS_TOKEN_EXPIRED = 20002,
  REFRESH_TOKEN_INVALID = 20003,
  INVALID_CREDENTIALS = 20004,
  LOGIN_LOCKED = 20005,
  ACCOUNT_ALREADY_EXISTS = 20006,
  ACCOUNT_DISABLED = 20007,

  TRIP_NOT_FOUND = 30001,
  INVALID_TRIP_DATE_RANGE = 30002,

  NODE_NOT_FOUND = 40001,
  INVALID_NODE_MERGE = 40002,
  PHOTO_NOT_FOUND = 40003,
  PHOTO_LIMIT_EXCEEDED = 40004,
  UNSUPPORTED_MEDIA_TYPE = 40005,
  FOOTPRINT_NOT_FOUND = 40006,
  PHOTO_WALL_ITEM_NOT_FOUND = 40007,

  GEO_SERVICE_UNAVAILABLE = 50001,
  INVALID_COORDINATES = 50002,
  STORAGE_PRESIGN_FAILED = 50003,

  GUIDE_NOT_FOUND = 60001,
  VOICE_TRANSCRIPTION_FAILED = 60002,

  EXPLORE_CITY_NOT_FOUND = 70001,
  WEATHER_SERVICE_UNAVAILABLE = 70002,

  INTERNAL_ERROR = 90001,
}

export interface ApiResponse<T = unknown> {
  code: number
  message: string
  data: T
  request_id: string
}

export interface PageData<T> {
  items: T[]
  page: number
  page_size: number
  total: number
  has_more: boolean
}

export interface HealthData {
  status: 'ok' | 'degraded'
  mysql: 'up' | 'down'
  redis: 'up' | 'down'
  version: string
}
