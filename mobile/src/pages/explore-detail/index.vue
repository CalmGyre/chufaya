<template>
  <view class="cfy-page explore-detail-page">
    <PageState
      :status="pageStatus"
      loading-text="正在查询城市实时天气与游玩推荐..."
      :skeleton-count="3"
      empty-icon="🗺"
      empty-title="未指定探索城市"
      empty-desc="请从城市探索列表选择一座国内城市查看详情。"
      empty-action-text="返回城市探索"
      error-title="城市详情加载失败"
      :error-message="errorMessage"
      :show-auth-action="authFailed"
      @retry="loadDetail"
      @action="goExplore"
    >
      <view v-if="detail" class="detail-wrap">
        <!-- 实时天气与出行指数深蓝卡 -->
        <view class="weather-hero">
          <view class="weather-hero__top">
            <view>
              <text class="city-province">{{ detail.city_info.province }}</text>
              <text class="city-title">{{ detail.city_info.city }}</text>
            </view>
            <view class="suitability-badge">
              <text class="suitability-num">{{ weather.travel_suitability_score }}</text>
              <text class="suitability-label">出行适宜度</text>
            </view>
          </view>

          <view class="weather-main-row">
            <text class="big-emoji">{{ getWeatherEmoji(weather.weather_category) }}</text>
            <text class="big-temp">{{ weather.temperature_c }}°C</text>
            <view class="weather-meta">
              <text class="weather-cond">{{ weather.weather }} · {{ weather.comfort_level }}</text>
              <text class="weather-sub">
                湿度 {{ weather.humidity }}% · {{ formatWindText(weather.wind_direction, weather.wind_power) }}
              </text>
              <text class="weather-sub">
                {{ formatWeatherSource(weather.data_source, weather.report_time) }}
              </text>
            </view>
          </view>

          <view class="weather-advice">
            <text class="advice-text">🧥 {{ weather.dressing_advice }}</text>
            <view class="advice-tags">
              <text class="glass-pill">
                {{ weather.umbrella_needed ? '☔ 建议携带雨具' : '☀️ 无需带伞' }}
              </text>
              <text class="glass-pill">
                {{ weather.outdoor_suitable ? '🏞 适宜户外出行' : '🏛 优先室内展馆' }}
              </text>
              <text class="glass-pill" @tap="refreshWeather">
                {{ refreshingWeather ? '刷新中...' : '↻ 刷新天气' }}
              </text>
            </view>
          </view>

          <!-- 未来 3 天预报 -->
          <view v-if="weather.forecast.length > 0" class="forecast-grid">
            <view v-for="day in weather.forecast" :key="day.date" class="forecast-item">
              <text class="f-date">{{ day.date.slice(5) }}</text>
              <text class="f-weather">{{ day.day_weather }}</text>
              <text class="f-temp">{{ day.temp_min_c }}° / {{ day.temp_max_c }}°</text>
            </view>
          </view>
        </view>

        <!-- 城市画像与个人足迹统计 -->
        <view class="cfy-card intro-card">
          <text class="intro-text">{{ detail.city_info.intro }}</text>
          <view class="personal-row">
            <text class="cfy-tag" :class="detail.city_info.is_lit ? 'cfy-tag--success' : 'cfy-tag--muted'">
              {{ detail.city_info.is_lit ? `已点亮 · 去过 ${detail.city_info.visit_count} 次` : '尚未点亮' }}
            </text>
            <text class="cfy-tag cfy-tag--accent">照片 {{ detail.city_info.photo_count }} 张</text>
            <text class="cfy-tag">攻略 {{ detail.guide_count }} 篇</text>
          </view>
        </view>

        <!-- 按实时天气 + 偏好智能排序的景点推荐 -->
        <view class="cfy-card spots-card">
          <view class="section-head">
            <view>
              <text class="section-title">天气智能推荐景点</text>
              <text class="section-sub">根据当前天气自动权衡室内 / 室外优先级</text>
            </view>
          </view>

          <scroll-view scroll-x class="cfy-chip-scroll">
            <view class="cfy-chip-row">
              <view
                v-for="opt in EXPLORE_PREFERENCE_OPTIONS"
                :key="opt.value"
                class="cfy-chip"
                :class="{ active: activePref === opt.value }"
                @tap="changePreference(opt.value)"
              >
                <text>{{ opt.label }}</text>
              </view>
            </view>
          </scroll-view>

          <view class="spot-list">
            <view v-for="spot in displaySpots" :key="spot.name" class="spot-item">
              <view class="spot-item__top">
                <text class="spot-name">{{ spot.name }}</text>
                <view class="spot-badges">
                  <text class="cfy-tag" :class="spot.indoor ? 'cfy-tag--accent' : ''">
                    {{ spot.indoor ? '室内' : '室外' }}
                  </text>
                  <text v-if="spot.match_score !== null" class="score-mini">
                    {{ spot.match_score }}分
                  </text>
                </view>
              </view>
              <text v-if="spot.recommend_reason" class="spot-reason">✦ {{ spot.recommend_reason }}</text>
              <text class="spot-desc">{{ spot.description }}</text>
              <view class="spot-bottom-row">
                <text class="spot-tip">💡 贴士（建议 {{ spot.duration_hours }}h）：{{ spot.tip }}</text>
                <text class="nav-link" @tap.stop="openSpotNavigation(spot.name)">🗺 导航</text>
              </view>
            </view>
          </view>
        </view>

        <!-- 地道美食与行前装备清单 -->
        <view class="cfy-card extra-card">
          <text class="section-title">🍜 地道美食清单</text>
          <view class="pill-wrap">
            <text v-for="food in detail.city_info.foods" :key="food" class="food-pill">
              {{ food }}
            </text>
          </view>

          <view class="pack-head-row section-gap">
            <text class="section-title">🎒 建议携带装备</text>
            <text
              v-if="packingList.length > 0"
              class="import-pack-link"
              @tap="importPackingToChecklist"
            >
              ＋ 加入行前清单
            </text>
          </view>
          <view class="pill-wrap">
            <text v-for="item in packingList" :key="item" class="cfy-tag cfy-tag--muted">
              ✓ {{ item }}
            </text>
          </view>

          <text class="section-title section-gap">📌 出行贴士</text>
          <view class="tips-list">
            <text v-for="(tip, idx) in travelTips" :key="idx" class="tip-line">
              {{ idx + 1 }}. {{ tip }}
            </text>
          </view>
        </view>

        <!-- 底部联动快捷操作 -->
        <view
          class="footer-ops cfy-safe-bottom"
          :class="{ 'footer-ops--four': !detail.city_info.is_lit && !detail.city_info.is_wishlist }"
        >
          <button
            v-if="!detail.city_info.is_lit && !detail.city_info.is_wishlist"
            class="cfy-btn-secondary op-btn"
            :disabled="lighting"
            @tap="handleAddWishlist"
          >
            ⭐ 想去
          </button>
          <button
            class="cfy-btn-primary op-btn"
            :loading="lighting"
            :disabled="lighting"
            @tap="handleLightCity"
          >
            {{ detail.city_info.is_lit ? '✦ 再次打卡' : '✦ 点亮此城' }}
          </button>
          <button class="cfy-btn-secondary op-btn" @tap="openCityPhotoWall">照片墙</button>
          <button class="cfy-btn-secondary op-btn" @tap="openCityGuides">写攻略</button>
        </view>
      </view>
    </PageState>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import {
  addWishlistCity,
  fetchCityWeather,
  fetchExploreCityDetail,
  fetchWeatherRecommendations,
  lightCityFootprint,
  type CityWeatherInfo,
  type ExploreCityDetailResponse,
  type ExplorePreference,
  type ExploreSpotItem,
} from '@/api'
import PageState, { type PageViewStatus } from '@/components/PageState.vue'
import { useAuthStore } from '@/stores/auth'
import {
  EXPLORE_PREFERENCE_OPTIONS,
  extractErrorMessage,
  formatWindText,
  getTodayDateString,
  getWeatherEmoji,
  isAuthError,
  safeDecodeURIComponent,
} from '@/utils/constants'
import { createRequestSequencer } from '@/utils/debounce'
import { navigateTo, ROUTES } from '@/utils/router'

const authStore = useAuthStore()
const prefSeq = createRequestSequencer()

const cityParam = ref('')
const detail = ref<ExploreCityDetailResponse | null>(null)
const liveWeather = ref<CityWeatherInfo | null>(null)
const rankedSpots = ref<ExploreSpotItem[] | null>(null)
const customTips = ref<string[] | null>(null)
const customPacking = ref<string[] | null>(null)

const activePref = ref<ExplorePreference | ''>('')
const pageStatus = ref<PageViewStatus>('loading')
const errorMessage = ref('')
const authFailed = ref(false)
const lighting = ref(false)
const refreshingWeather = ref(false)

const weather = computed<CityWeatherInfo>(() => {
  return (liveWeather.value || detail.value?.weather)!
})

const displaySpots = computed<ExploreSpotItem[]>(() => {
  return rankedSpots.value || detail.value?.spots || []
})

const packingList = computed<string[]>(() => {
  return customPacking.value || weather.value?.packing_checklist || []
})

const travelTips = computed<string[]>(() => {
  return customTips.value || detail.value?.travel_tips || []
})

async function loadDetail(): Promise<void> {
  if (!cityParam.value) {
    pageStatus.value = 'empty'
    return
  }

  pageStatus.value = 'loading'
  errorMessage.value = ''
  authFailed.value = false

  try {
    const res = await fetchExploreCityDetail(cityParam.value, { showErrorToast: false })
    detail.value = res
    liveWeather.value = res.weather
    rankedSpots.value = res.spots
    customTips.value = res.travel_tips
    customPacking.value = res.weather.packing_checklist
    pageStatus.value = 'ready'
  } catch (err) {
    authFailed.value = isAuthError(err)
    errorMessage.value = extractErrorMessage(err, '城市探索详情加载失败')
    pageStatus.value = 'error'
  }
}

async function changePreference(pref: ExplorePreference | ''): Promise<void> {
  activePref.value = pref
  if (!detail.value) return
  const token = prefSeq.next()
  try {
    const rec = await fetchWeatherRecommendations({
      city: detail.value.city_info.city,
      preference: pref || undefined,
    })
    if (!prefSeq.isLatest(token)) return
    rankedSpots.value = rec.recommended_spots
    if (rec.weather) liveWeather.value = rec.weather
    if (rec.travel_tips.length > 0) customTips.value = rec.travel_tips
    if (rec.packing_checklist.length > 0) customPacking.value = rec.packing_checklist
  } catch {
    // 错误已由统一网络拦截器提示
  }
}

function formatWeatherSource(source?: string, reportTime?: string): string {
  const timeText = reportTime ? reportTime.replace('T', ' ').slice(0, 16) : ''
  if (source === 'amap') return `高德实时气象 · ${timeText}`
  if (source === 'qweather') return `和风实时气象 · ${timeText}`
  if (source === 'open-meteo') return `实时气象观测 · ${timeText}`
  if (source === 'cache') return `实时天气缓存 · ${timeText}`
  return '参考气象'
}

function openSpotNavigation(spotName: string): void {
  const city = detail.value?.city_info.city || ''
  const query = encodeURIComponent(`${city} ${spotName}`)
  // #ifdef H5
  window.open(`https://uri.amap.com/search?keyword=${query}`, '_blank')
  // #endif
  // #ifndef H5
  uni.setClipboardData({
    data: `${city} ${spotName}`,
    success: () => uni.showToast({ title: '已复制地点名，可粘贴至地图导航', icon: 'none' }),
  })
  // #endif
}

async function handleAddWishlist(): Promise<void> {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
    return
  }
  if (!detail.value || lighting.value) return
  lighting.value = true
  try {
    await addWishlistCity({
      province: detail.value.city_info.province,
      city: detail.value.city_info.city,
      lng: detail.value.city_info.center_lng,
      lat: detail.value.city_info.center_lat,
      coord_type: 'gcj02',
    })
    uni.showToast({ title: '⭐ 已加入想去心愿单', icon: 'success' })
    await loadDetail()
  } catch {
    // 统一错误提示
  } finally {
    lighting.value = false
  }
}

async function refreshWeather(): Promise<void> {
  if (!detail.value || refreshingWeather.value) return
  refreshingWeather.value = true
  try {
    liveWeather.value = await fetchCityWeather(detail.value.city_info.city, { forceRefresh: true })
    uni.showToast({ title: '实时天气已更新', icon: 'none' })
  } catch {
    // 错误已由统一网络拦截器提示
  } finally {
    refreshingWeather.value = false
  }
}

function importPackingToChecklist(): void {
  if (!detail.value || packingList.value.length === 0) return
  const STORAGE_KEY = 'chufaya_packing_checklist_v1'
  const cityLabel = detail.value.city_info.city.replace(/市$/, '')
  try {
    const raw = uni.getStorageSync(STORAGE_KEY)
    const existing: Array<{ id: string; title: string; category: string; checked: boolean }> =
      typeof raw === 'string' && raw.trim() ? JSON.parse(raw) : []
    const existingSet = new Set(existing.map((it) => it.title.trim()))
    let added = 0
    packingList.value.forEach((entry, idx) => {
      const title = entry.trim()
      if (title && !existingSet.has(title)) {
        existing.push({
          id: `pack_city_${Date.now()}_${idx}`,
          title,
          category: `${cityLabel}行前`,
          checked: false,
        })
        existingSet.add(title)
        added += 1
      }
    })
    uni.setStorageSync(STORAGE_KEY, JSON.stringify(existing))
    uni.showToast({
      title: added > 0 ? `已将 ${added} 项装备加入行前清单` : '这些装备已在你的行前清单中',
      icon: added > 0 ? 'success' : 'none',
    })
  } catch {
    uni.showToast({ title: '写入行前清单失败，请重试', icon: 'none' })
  }
}

async function handleLightCity(): Promise<void> {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
    return
  }
  if (!detail.value || lighting.value) return
  lighting.value = true
  try {
    const info = detail.value.city_info
    const res = await lightCityFootprint({
      province: info.province,
      city: info.city,
      lng: info.center_lng,
      lat: info.center_lat,
      coord_type: 'gcj02',
      visited_date: getTodayDateString(),
    })
    uni.showToast({
      title: res.is_newly_lit ? `已点亮 ${info.city}` : `${info.city} 打卡 +1`,
      icon: 'success',
    })
    await loadDetail()
  } catch {
    // 错误已由统一网络拦截器提示
  } finally {
    lighting.value = false
  }
}

function openCityPhotoWall(): void {
  if (!detail.value) return
  navigateTo(ROUTES.PHOTO_WALL, { query: { city: detail.value.city_info.city } })
}

function openCityGuides(): void {
  if (!detail.value) return
  navigateTo(ROUTES.GUIDES, { query: { city: detail.value.city_info.city } })
}

function goExplore(): void {
  navigateTo(ROUTES.EXPLORE)
}

onLoad((query) => {
  cityParam.value = query?.city ? safeDecodeURIComponent(String(query.city)) : ''
  void loadDetail()
})
</script>

<style scoped lang="scss">
.detail-wrap {
  display: flex;
  flex-direction: column;
  gap: 22rpx;
}

.weather-hero {
  background: linear-gradient(145deg, rgba(13, 34, 59, 0.96) 0%, rgba(8, 19, 36, 0.96) 62%, rgba(6, 13, 25, 0.98) 100%);
  border-radius: 30rpx;
  padding: 28rpx;
  color: #F8FAFC;
  border: 1rpx solid rgba(56, 189, 248, 0.28);
  box-shadow:
    0 18rpx 42rpx rgba(2, 6, 23, 0.55),
    inset 0 1rpx 0 rgba(125, 211, 252, 0.16);
  display: flex;
  flex-direction: column;
  gap: 22rpx;
}

.weather-hero__top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}

.city-province {
  display: block;
  font-size: 22rpx;
  color: #38BDF8;
  font-weight: 600;
}

.city-title {
  display: block;
  margin-top: 4rpx;
  font-size: 40rpx;
  font-weight: 800;
  color: #F8FAFC;
}

.suitability-badge {
  padding: 10rpx 20rpx;
  border-radius: 20rpx;
  background: rgba(6, 182, 212, 0.18);
  border: 1rpx solid rgba(34, 211, 238, 0.42);
  display: flex;
  flex-direction: column;
  align-items: center;
}

.suitability-num {
  font-size: 34rpx;
  font-weight: 800;
  color: #67E8F9;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.suitability-label {
  font-size: 19rpx;
  color: #7DD3FC;
}

.weather-main-row {
  display: flex;
  align-items: center;
  gap: 18rpx;
}

.big-emoji {
  font-size: 56rpx;
}

.big-temp {
  font-size: 56rpx;
  font-weight: 800;
  color: #67E8F9;
  font-variant-numeric: tabular-nums;
}

.weather-meta {
  display: flex;
  flex-direction: column;
  gap: 4rpx;
}

.weather-cond {
  font-size: 26rpx;
  font-weight: 700;
  color: #F8FAFC;
}

.weather-sub {
  font-size: 22rpx;
  color: #94A3B8;
}

.weather-advice {
  padding: 18rpx;
  border-radius: 20rpx;
  background: rgba(4, 10, 21, 0.65);
  border: 1rpx solid rgba(56, 189, 248, 0.16);
  display: flex;
  flex-direction: column;
  gap: 12rpx;
}

.advice-text {
  font-size: 24rpx;
  color: #E2E8F0;
  line-height: 1.5;
}

.advice-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 10rpx;
}

.glass-pill {
  padding: 6rpx 16rpx;
  border-radius: 999rpx;
  background: rgba(56, 189, 248, 0.14);
  border: 1rpx solid rgba(56, 189, 248, 0.26);
  color: #7DD3FC;
  font-size: 21rpx;
  font-weight: 600;
}

.forecast-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12rpx;
}

.forecast-item {
  padding: 14rpx 10rpx;
  border-radius: 18rpx;
  background: rgba(4, 10, 21, 0.62);
  border: 1rpx solid rgba(56, 189, 248, 0.14);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6rpx;
}

.f-date {
  font-size: 21rpx;
  color: #94A3B8;
}

.f-weather {
  font-size: 23rpx;
  font-weight: 700;
  color: #F8FAFC;
}

.f-temp {
  font-size: 22rpx;
  color: #67E8F9;
  font-variant-numeric: tabular-nums;
}

.intro-card,
.spots-card,
.extra-card {
  display: flex;
  flex-direction: column;
  gap: 18rpx;
}

.intro-text {
  font-size: 26rpx;
  color: $cfy-text-secondary;
  line-height: 1.6;
}

.personal-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10rpx;
}

.section-title {
  display: block;
  font-size: 30rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.section-sub {
  display: block;
  margin-top: 2rpx;
  font-size: 22rpx;
  color: $cfy-text-muted;
}

.section-gap {
  margin-top: 8rpx;
}

.spot-list {
  display: flex;
  flex-direction: column;
  gap: 18rpx;
}

.spot-item {
  padding: 20rpx;
  border-radius: 20rpx;
  background: var(--cfy-bg-muted);
  border: 1rpx solid var(--cfy-border);
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}

.spot-item__top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12rpx;
}

.spot-name {
  flex: 1;
  font-size: 28rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.spot-badges {
  display: flex;
  align-items: center;
  gap: 10rpx;
}

.score-mini {
  font-size: 22rpx;
  font-weight: 800;
  color: $cfy-primary;
}

.spot-reason {
  font-size: 23rpx;
  font-weight: 600;
  color: $cfy-primary;
}

.spot-desc {
  font-size: 24rpx;
  color: $cfy-text-secondary;
  line-height: 1.5;
}

.spot-tip {
  font-size: 22rpx;
  color: $cfy-text-muted;
  line-height: 1.45;
  flex: 1;
}

.spot-bottom-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12rpx;
}

.nav-link {
  padding: 6rpx 16rpx;
  border-radius: 999rpx;
  background: $cfy-primary-soft;
  border: 1rpx solid $cfy-border;
  color: $cfy-primary;
  font-size: 21rpx;
  font-weight: 700;
  flex-shrink: 0;
}

.pack-head-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12rpx;
}

.import-pack-link {
  padding: 6rpx 16rpx;
  border-radius: 999rpx;
  background: $cfy-primary-soft;
  border: 1rpx solid $cfy-border;
  color: $cfy-primary;
  font-size: 21rpx;
  font-weight: 700;
  flex-shrink: 0;
}

.pill-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 10rpx;
}

.food-pill {
  padding: 8rpx 20rpx;
  border-radius: 999rpx;
  background: $cfy-primary-soft;
  border: 1rpx solid $cfy-border;
  color: $cfy-primary;
  font-size: 23rpx;
  font-weight: 600;
}

.tips-list {
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}

.tip-line {
  font-size: 24rpx;
  color: $cfy-text-secondary;
  line-height: 1.55;
}

.footer-ops {
  display: grid;
  grid-template-columns: 1.4fr 1fr 1fr;
  gap: 14rpx;

  &--four {
    grid-template-columns: repeat(2, 1fr);
  }
}

.op-btn {
  width: 100%;
  min-width: 0;
  height: 80rpx;
  min-height: 80rpx;
  line-height: 1.1;
  padding: 0 14rpx;
  font-size: 25rpx;
  white-space: nowrap;
  margin: 0;
}
</style>
