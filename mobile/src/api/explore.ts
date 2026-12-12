/**
 * 城市探索与天气智能推荐模块 API 客户端（支持游客免登录、出发城市周末圈与心愿单预警）
 */

import { http } from './http'

export type SeasonType = 'spring' | 'summer' | 'autumn' | 'winter'
export type ExplorePreference = 'scenery' | 'food' | 'culture' | 'indoor' | 'relax' | 'nightlife'
export type TripScopeType = 'weekend' | 'short' | 'long'
export type WeatherWindowType = 'now' | 'weekend'

export interface WeatherForecastDay {
  date: string
  day_weather: string
  night_weather: string
  temp_min_c: number
  temp_max_c: number
}

export interface CityWeatherInfo {
  province: string
  city: string
  adcode: string
  weather: string
  weather_category: 'sunny' | 'cloudy' | 'rainy' | 'snowy' | 'windy' | string
  temperature_c: number
  humidity: number
  wind_direction: string
  wind_power: string
  comfort_level: string
  travel_suitability_score: number
  umbrella_needed: boolean
  outdoor_suitable: boolean
  dressing_advice: string
  packing_checklist: string[]
  data_source: 'amap' | 'qweather' | 'open-meteo' | 'cache' | 'fallback' | string
  report_time: string
  forecast: WeatherForecastDay[]
}

export interface ExploreSpotItem {
  name: string
  category: string
  indoor: boolean
  duration_hours: number
  description: string
  tip: string
  match_score: number | null
  recommend_reason: string | null
}

export interface ExploreCityCard {
  province: string
  city: string
  adcode: string
  center_lng: number
  center_lat: number
  intro: string
  best_seasons: string[]
  recommended_days: number
  tags: string[]
  foods: string[]
  is_lit: boolean
  is_wishlist: boolean
  visit_count: number
  photo_count: number
  distance_km: number | null
  travel_time_hint: string | null
}

export interface ExploreCityListResponse {
  total: number
  items: ExploreCityCard[]
}

export interface ExploreCityDetailResponse {
  city_info: ExploreCityCard
  guide_count: number
  weather: CityWeatherInfo
  spots: ExploreSpotItem[]
  travel_tips: string[]
}

export interface WeatherCityRecommendation {
  province: string
  city: string
  adcode: string
  center_lng: number
  center_lat: number
  match_score: number
  is_lit: boolean
  is_wishlist: boolean
  wishlist_good_weather: boolean
  recommended_days: number
  distance_km: number | null
  travel_time_hint: string | null
  tags: string[]
  recommend_reasons: string[]
  weather: CityWeatherInfo
  top_spots: ExploreSpotItem[]
}

export interface SmartRecommendationResponse {
  mode: 'city' | 'national'
  preference: string | null
  origin_city: string | null
  trip_scope: TripScopeType | null
  window: WeatherWindowType
  city: string | null
  province: string | null
  weather: CityWeatherInfo | null
  recommended_spots: ExploreSpotItem[]
  recommended_foods: string[]
  travel_tips: string[]
  packing_checklist: string[]
  recommended_cities: WeatherCityRecommendation[]
}

export function fetchExploreCities(
  params?: {
    province?: string
    tag?: ExplorePreference
    season?: SeasonType
    q?: string
    only_unvisited?: boolean
    only_wishlist?: boolean
    origin_city?: string
  },
  options?: { showErrorToast?: boolean },
) {
  return http.get<ExploreCityListResponse>('/explore/cities', params, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}

export function fetchExploreCityDetail(city: string, options?: { showErrorToast?: boolean }) {
  return http.get<ExploreCityDetailResponse>(
    `/explore/cities/${encodeURIComponent(city)}`,
    undefined,
    { showErrorToast: options?.showErrorToast ?? false },
  )
}

export function fetchCityWeather(
  city: string,
  options?: { showErrorToast?: boolean; forceRefresh?: boolean },
) {
  return http.get<CityWeatherInfo>(
    '/explore/weather',
    { city, force_refresh: options?.forceRefresh ? true : undefined },
    { showErrorToast: options?.showErrorToast ?? false },
  )
}

export function fetchWeatherRecommendations(
  params?: {
    city?: string
    preference?: ExplorePreference
    exclude_visited?: boolean
    origin_city?: string
    trip_scope?: TripScopeType
    window?: WeatherWindowType
    limit?: number
  },
  options?: { showErrorToast?: boolean },
) {
  return http.get<SmartRecommendationResponse>('/explore/recommendations', params, {
    showErrorToast: options?.showErrorToast ?? false,
  })
}
