/**
 * 业务展示常量、国内热门城市速选表与辅助格式化函数
 */

import { ApiRequestError, ErrorCode } from '@/api'
import type { CompanionType, ExplorePreference, SeasonType, ThoughtMood, TripScopeType } from '@/api'

export interface PresetCityOption {
  province: string
  city: string
  lng: number
  lat: number
}

/** 与后端内置 16 座国内代表性城市完全对齐 */
export const PRESET_CHINA_CITIES: PresetCityOption[] = [
  { province: '四川省', city: '成都市', lng: 104.065735, lat: 30.659462 },
  { province: '北京市', city: '北京市', lng: 116.407394, lat: 39.904211 },
  { province: '上海市', city: '上海市', lng: 121.473701, lat: 31.230416 },
  { province: '浙江省', city: '杭州市', lng: 120.15507, lat: 30.274084 },
  { province: '重庆市', city: '重庆市', lng: 106.551556, lat: 29.563009 },
  { province: '陕西省', city: '西安市', lng: 108.93977, lat: 34.341574 },
  { province: '福建省', city: '厦门市', lng: 118.089425, lat: 24.479833 },
  { province: '云南省', city: '大理白族自治州', lng: 100.225668, lat: 25.589449 },
  { province: '海南省', city: '三亚市', lng: 109.511909, lat: 18.252847 },
  { province: '山东省', city: '青岛市', lng: 120.38264, lat: 36.067082 },
  { province: '黑龙江省', city: '哈尔滨市', lng: 126.534967, lat: 45.803775 },
  { province: '江苏省', city: '南京市', lng: 118.796877, lat: 32.060255 },
  { province: '湖南省', city: '长沙市', lng: 112.938814, lat: 28.228209 },
  { province: '广东省', city: '广州市', lng: 113.264385, lat: 23.129112 },
  { province: '甘肃省', city: '兰州市', lng: 103.834303, lat: 36.061089 },
  { province: '西藏自治区', city: '拉萨市', lng: 91.17211, lat: 29.652491 },
]

export const EXPLORE_PREFERENCE_OPTIONS: Array<{
  value: ExplorePreference | ''
  label: string
}> = [
  { value: '', label: '综合推荐' },
  { value: 'scenery', label: '自然风景' },
  { value: 'food', label: '地道美食' },
  { value: 'culture', label: '人文展馆' },
  { value: 'indoor', label: '室内优选' },
  { value: 'relax', label: '慢游休闲' },
  { value: 'nightlife', label: '城市夜景' },
]

export const SEASON_OPTIONS: Array<{ value: SeasonType | ''; label: string }> = [
  { value: '', label: '全部季节' },
  { value: 'spring', label: '春季' },
  { value: 'summer', label: '夏季' },
  { value: 'autumn', label: '秋季' },
  { value: 'winter', label: '冬季' },
]

export const COMPANION_OPTIONS: Array<{ value: CompanionType; label: string }> = [
  { value: 'solo', label: '独自出行' },
  { value: 'couple', label: '情侣同行' },
  { value: 'friends', label: '好友结伴' },
  { value: 'family', label: '亲子家庭' },
  { value: 'group', label: '多人团建' },
]

export const THOUGHT_MOOD_OPTIONS: Array<{ value: ThoughtMood; label: string; emoji: string }> = [
  { value: 'happy', label: '开心', emoji: '😄' },
  { value: 'amazed', label: '震撼', emoji: '🤩' },
  { value: 'healing', label: '治愈', emoji: '🌿' },
  { value: 'relaxed', label: '松弛', emoji: '☕' },
  { value: 'foodie', label: '满足', emoji: '🍜' },
  { value: 'moved', label: '感动', emoji: '✨' },
]

export const TRIP_SCOPE_OPTIONS: Array<{ value: TripScopeType | ''; label: string }> = [
  { value: '', label: '不限天数' },
  { value: 'weekend', label: '周末 2-3 日圈' },
  { value: 'short', label: '3-4 日小长假' },
  { value: 'long', label: '5 日+深度长线' },
]

export const ORIGIN_CITY_QUICK_OPTIONS: string[] = [
  '北京市',
  '上海市',
  '广州市',
  '成都市',
  '长沙市',
  '杭州市',
  '南京市',
  '西安市',
  '重庆市',
]

const TAG_LABEL_MAP: Record<string, string> = {
  scenery: '风景',
  food: '美食',
  culture: '人文',
  indoor: '室内',
  relax: '慢游',
  nightlife: '夜景',
  spring: '春',
  summer: '夏',
  autumn: '秋',
  winter: '冬',
  solo: '独自',
  couple: '伴侣',
  friends: '好友',
  family: '家庭',
  group: '团队',
  happy: '😄 开心',
  amazed: '🤩 震撼',
  healing: '🌿 治愈',
  relaxed: '☕ 松弛',
  foodie: '🍜 满足',
  moved: '✨ 感动',
  tired: '😮‍💨 充实',
}

export function formatTagLabel(tag: string): string {
  return TAG_LABEL_MAP[tag] ?? tag
}

export function getWeatherEmoji(category?: string): string {
  switch (category) {
    case 'sunny':
      return '☀️'
    case 'cloudy':
      return '⛅'
    case 'rainy':
      return '🌧️'
    case 'snowy':
      return '❄️'
    case 'windy':
      return '💨'
    default:
      return '🌤️'
  }
}

/** 格式化风向与风力，避免「微风风」重复拼接 */
export function formatWindText(direction?: string | null, power?: string | null): string {
  const dir = (direction || '').trim()
  const pwr = (power || '').trim()
  const dirText = dir ? (dir.endsWith('风') ? dir : `${dir}风`) : '微风'
  const pwrText = pwr ? (pwr.endsWith('级') ? pwr : `${pwr}级`) : ''
  return pwrText ? `${dirText} ${pwrText}` : dirText
}

export function formatShortDate(iso?: string | null): string {
  if (!iso) return '未记录日期'
  return iso.slice(0, 10)
}

export function getTodayDateString(): string {
  const now = new Date()
  const y = now.getFullYear()
  const m = String(now.getMonth() + 1).padStart(2, '0')
  const d = String(now.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

export function isValidDateString(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
  const [y, m, d] = value.split('-').map(Number)
  const dt = new Date(y, m - 1, d)
  return dt.getFullYear() === y && dt.getMonth() === m - 1 && dt.getDate() === d
}

export function safeDecodeURIComponent(value: string): string {
  try {
    return decodeURIComponent(value)
  } catch {
    return value
  }
}

export function extractErrorMessage(err: unknown, fallback = '数据加载失败，请稍后重试'): string {
  if (err instanceof ApiRequestError) {
    return err.message || fallback
  }
  if (err instanceof Error && err.message) {
    return err.message
  }
  return fallback
}

export function isAuthError(err: unknown): boolean {
  if (err instanceof ApiRequestError) {
    return (
      err.httpStatus === 401 ||
      err.code === ErrorCode.UNAUTHORIZED ||
      err.code === ErrorCode.ACCESS_TOKEN_EXPIRED ||
      err.code === ErrorCode.REFRESH_TOKEN_INVALID ||
      err.code === ErrorCode.ACCOUNT_DISABLED
    )
  }
  return false
}
