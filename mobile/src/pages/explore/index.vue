<template>
  <view class="cfy-page cfy-page--tabbar explore-page">
    <!-- 顶部模式切换与智能筛选卡 -->
    <view class="cfy-card explore-header">
      <view class="mode-tabs">
        <view class="mode-tab" :class="{ active: mode === 'recommend' }" @tap="switchMode('recommend')">
          <text>🌤 天气智能推荐</text>
        </view>
        <view class="mode-tab" :class="{ active: mode === 'catalog' }" @tap="switchMode('catalog')">
          <text>🗺 36 城宝藏探索库</text>
        </view>
      </view>

      <!-- 出发城市 + 天气时间窗（周末说走就走） -->
      <view class="origin-row">
        <text class="origin-label">出发地：</text>
        <scroll-view scroll-x class="cfy-chip-scroll">
          <view class="cfy-chip-row">
            <view class="cfy-chip" :class="{ active: originCity === '' }" @tap="selectOriginCity('')">
              <text>全国不限</text>
            </view>
            <view
              v-for="oc in ORIGIN_CITY_QUICK_OPTIONS"
              :key="oc"
              class="cfy-chip"
              :class="{ active: originCity === oc }"
              @tap="selectOriginCity(oc)"
            >
              <text>{{ normalizeCityShortKey(oc) }}</text>
            </view>
          </view>
        </scroll-view>
      </view>

      <!-- 推荐模式专属：行程跨度 + 实时/周末3天窗口 + 旅行盲盒 -->
      <template v-if="mode === 'recommend'">
        <view class="window-scope-row">
          <view class="mini-seg">
            <text class="mini-seg__btn" :class="{ active: weatherWindow === 'now' }" @tap="selectWindow('now')">
              此刻实况
            </text>
            <text class="mini-seg__btn" :class="{ active: weatherWindow === 'weekend' }" @tap="selectWindow('weekend')">
              未来3天好天气
            </text>
          </view>
          <view class="blind-box-btn" @tap="openBlindBox">
            <text>🎲 旅行盲盒</text>
          </view>
        </view>

        <scroll-view scroll-x class="cfy-chip-scroll">
          <view class="cfy-chip-row">
            <view
              v-for="sc in TRIP_SCOPE_OPTIONS"
              :key="sc.value"
              class="cfy-chip"
              :class="{ active: tripScope === sc.value }"
              @tap="selectTripScope(sc.value)"
            >
              <text>{{ sc.label }}</text>
            </view>
          </view>
        </scroll-view>
      </template>

      <!-- 偏好标签胶囊 -->
      <scroll-view scroll-x class="cfy-chip-scroll">
        <view class="cfy-chip-row">
          <view
            v-for="opt in EXPLORE_PREFERENCE_OPTIONS"
            :key="opt.value"
            class="cfy-chip"
            :class="{ active: preference === opt.value }"
            @tap="selectPreference(opt.value)"
          >
            <text>{{ opt.label }}</text>
          </view>
        </view>
      </scroll-view>

      <!-- 探索库模式：搜索 + 季节筛选 -->
      <template v-if="mode === 'catalog'">
        <view class="search-row">
          <input
            v-model="keyword"
            class="cfy-input search-input"
            maxlength="100"
            placeholder="搜索城市名、小众地或美食（如：景德镇、牛肉火锅）..."
            confirm-type="search"
            @confirm="triggerSearch"
          />
          <button class="cfy-btn-secondary search-btn" @tap="triggerSearch">筛选</button>
          <view class="blind-box-btn" @tap="openBlindBox">
            <text>🎲 盲盒</text>
          </view>
        </view>

        <scroll-view scroll-x class="cfy-chip-scroll">
          <view class="cfy-chip-row">
            <view
              v-for="s in SEASON_OPTIONS"
              :key="s.value"
              class="cfy-chip"
              :class="{ active: season === s.value }"
              @tap="selectSeason(s.value)"
            >
              <text>{{ s.label }}</text>
            </view>
          </view>
        </scroll-view>
      </template>

      <view v-if="authStore.isLoggedIn" class="toggle-row" @tap="toggleOnlyUnvisited">
        <text class="toggle-label">仅看我尚未点亮的城市</text>
        <view class="switch-pill" :class="{ on: onlyUnvisited }">
          <view class="switch-knob" />
        </view>
      </view>
      <view v-else class="guest-tip" @tap="goAuth">
        <text>✨ 游客模式免费逛全国 36 城与实时天气 · 登录后解锁心愿单与足迹联动 ›</text>
      </view>
    </view>

    <!-- 四态数据区 -->
    <PageState
      :status="pageStatus"
      loading-text="正在融合全国 36 城实时气象与出行指数..."
      :skeleton-count="3"
      empty-icon="🌤"
      empty-title="当前筛选条件下暂无匹配城市"
      empty-desc="试试放宽出发地周末圈、天数跨度或偏好筛选。"
      empty-action-text="重置全部筛选"
      error-title="城市探索数据加载失败"
      :error-message="errorMessage"
      @retry="loadExploreData"
      @action="resetFilters"
    >
      <!-- 模式 1：全国天气智能推荐榜 -->
      <view v-if="mode === 'recommend'" class="rec-list">
        <view
          v-for="(item, idx) in recommendedCities"
          :key="item.adcode"
          class="cfy-card rec-card"
          :class="{ 'rec-card--wish': item.wishlist_good_weather }"
          @tap="openCityDetail(item.city)"
        >
          <view class="rec-card__head">
            <view class="rank-and-city">
              <view class="rank-badge" :class="{ top: idx < 3 }">
                <text>{{ idx + 1 }}</text>
              </view>
              <view>
                <text class="city-name">{{ normalizeCityShortKey(item.city) }}</text>
                <text class="city-sub">
                  {{ item.province }} · 建议 {{ item.recommended_days }} 天
                  <text v-if="item.travel_time_hint"> · {{ item.travel_time_hint }}</text>
                </text>
              </view>
            </view>

            <view class="score-box">
              <text class="score-num">{{ item.match_score }}</text>
              <text class="score-label">匹配分</text>
            </view>
          </view>

          <!-- 实时天气条 -->
          <view class="weather-strip">
            <view class="weather-strip__left">
              <text class="w-emoji">{{ getWeatherEmoji(item.weather.weather_category) }}</text>
              <text class="w-temp">{{ item.weather.temperature_c }}°C</text>
              <view class="w-text-col">
                <text class="w-text">{{ item.weather.weather }} · {{ item.weather.comfort_level }}</text>
                <text class="w-source">{{ formatWeatherSource(item.weather.data_source, item.weather.report_time) }}</text>
              </view>
            </view>
            <text
              class="cfy-tag"
              :class="item.weather.outdoor_suitable ? 'cfy-tag--success' : 'cfy-tag--warning'"
            >
              {{ item.weather.umbrella_needed ? '建议带伞' : item.weather.outdoor_suitable ? '宜户外' : '宜室内' }}
            </text>
          </view>

          <!-- 推荐理由 -->
          <view v-if="item.recommend_reasons.length > 0" class="reasons-box">
            <text v-for="(reason, rIdx) in item.recommend_reasons" :key="rIdx" class="reason-line">
              ✦ {{ reason }}
            </text>
          </view>

          <!-- 精选景点预览 -->
          <view v-if="item.top_spots.length > 0" class="spots-preview">
            <text v-for="spot in item.top_spots.slice(0, 3)" :key="spot.name" class="spot-pill">
              {{ spot.indoor ? '🏛' : '🏞' }} {{ spot.name }}
            </text>
          </view>

          <view class="rec-footer">
            <view class="footer-left-tags">
              <text v-if="item.is_lit" class="cfy-tag cfy-tag--success">已点亮</text>
              <text
                v-else-if="item.is_wishlist"
                class="wish-tag"
              >
                ⭐ 已在心愿单
              </text>
              <text
                v-else
                class="wish-action"
                @tap.stop="quickWishlist(item.province, item.city, item.center_lng, item.center_lat)"
              >
                {{ wishingCity === item.city ? '收藏中...' : '⭐ 加入想去' }}
              </text>
            </view>
            <text class="detail-link">看天气与景点导航 ›</text>
          </view>
        </view>
      </view>

      <!-- 模式 2：国内 36 城宝藏探索库 -->
      <view v-else class="catalog-list">
        <view
          v-for="city in catalogCities"
          :key="city.adcode"
          class="cfy-card catalog-card"
          @tap="openCityDetail(city.city)"
        >
          <view class="catalog-card__top">
            <view>
              <view class="title-line">
                <text class="city-name">{{ normalizeCityShortKey(city.city) }}</text>
                <text class="province-text">{{ city.province }}</text>
              </view>
              <text class="season-text">
                最佳季节：{{ city.best_seasons.map(formatTagLabel).join(' / ') }} · 建议 {{ city.recommended_days }} 天
                <text v-if="city.travel_time_hint"> · {{ city.travel_time_hint }}</text>
              </text>
            </view>

            <text
              class="cfy-tag"
              :class="city.is_lit ? 'cfy-tag--success' : city.is_wishlist ? 'cfy-tag--warning' : 'cfy-tag--muted'"
            >
              {{ city.is_lit ? `已点亮 ${city.visit_count}次` : city.is_wishlist ? '⭐ 心愿单' : '未点亮' }}
            </text>
          </view>

          <text class="city-intro">{{ city.intro }}</text>

          <view class="food-row">
            <text class="food-label">必吃：</text>
            <text class="food-text">{{ city.foods.slice(0, 4).join(' · ') }}</text>
          </view>

          <view class="catalog-footer">
            <view class="tag-pills">
              <text v-for="t in city.tags.slice(0, 3)" :key="t" class="cfy-tag">
                {{ formatTagLabel(t) }}
              </text>
            </view>
            <view class="catalog-ops">
              <text
                v-if="!city.is_lit && !city.is_wishlist"
                class="wish-action"
                @tap.stop="quickWishlist(city.province, city.city, city.center_lng, city.center_lat)"
              >
                ⭐ 想去
              </text>
              <text class="quick-light" @tap.stop="quickLightCity(city)">
                {{ lightingCity === city.city ? '打卡中...' : city.is_lit ? '+ 再打卡' : '✦ 点亮' }}
              </text>
            </view>
          </view>
        </view>
      </view>
    </PageState>

    <!-- 🎲 周末去哪儿旅行盲盒抽签弹窗 -->
    <view v-if="showBlindBoxModal && blindBoxPick" class="cfy-modal-mask" @tap="closeBlindBox">
      <view class="cfy-modal-sheet cfy-modal-sheet--sticky" @tap.stop>
        <view class="cfy-modal-header">
          <text class="cfy-modal-title">🎲 出发鸭旅行盲盒</text>
          <text class="cfy-modal-close" @tap="closeBlindBox">✕</text>
        </view>

        <view class="cfy-modal-body">
          <view class="blind-card">
            <view class="blind-card__top">
              <view>
                <text class="blind-city">{{ normalizeCityShortKey(blindBoxPick.city) }}</text>
                <text class="blind-prov">{{ blindBoxPick.province }} · {{ blindBoxPick.travelText || '国内宝藏目的地' }}</text>
              </view>
              <view v-if="blindBoxPick.score !== null" class="score-box">
                <text class="score-num">{{ blindBoxPick.score }}</text>
                <text class="score-label">推荐分</text>
              </view>
            </view>

            <view v-if="blindBoxPick.weatherText" class="blind-weather">
              <text class="blind-weather__text">{{ blindBoxPick.weatherText }}</text>
            </view>

            <text class="blind-reason">{{ blindBoxPick.reason }}</text>

            <view class="blind-ops">
              <button class="cfy-btn-secondary blind-op-btn" @tap="drawBlindBox">
                🎲 再抽一次
              </button>
              <button
                v-if="!blindBoxPick.isLit && !blindBoxPick.isWishlist"
                class="cfy-btn-ghost blind-op-btn"
                @tap="addBlindBoxWishlist"
              >
                ⭐ 加入想去
              </button>
            </view>
          </view>
        </view>

        <view class="cfy-modal-footer">
          <button class="cfy-btn-ghost cfy-modal-footer__cancel" @tap="closeBlindBox">关闭</button>
          <button class="cfy-btn-primary cfy-modal-footer__confirm" @tap="goBlindBoxDetail">
            查看城市攻略 ›
          </button>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import {
  addWishlistCity,
  fetchExploreCities,
  fetchWeatherRecommendations,
  lightCityFootprint,
  type ExploreCityCard,
  type ExplorePreference,
  type SeasonType,
  type TripScopeType,
  type WeatherCityRecommendation,
  type WeatherWindowType,
} from '@/api'
import PageState, { type PageViewStatus } from '@/components/PageState.vue'
import { useAuthStore } from '@/stores/auth'
import { normalizeCityShortKey } from '@/utils/chinaLocations'
import {
  EXPLORE_PREFERENCE_OPTIONS,
  extractErrorMessage,
  formatTagLabel,
  getTodayDateString,
  getWeatherEmoji,
  ORIGIN_CITY_QUICK_OPTIONS,
  SEASON_OPTIONS,
  TRIP_SCOPE_OPTIONS,
} from '@/utils/constants'
import { createRequestSequencer, debounce } from '@/utils/debounce'
import { navigateTo, ROUTES } from '@/utils/router'

const authStore = useAuthStore()
const reqSeq = createRequestSequencer()

const mode = ref<'recommend' | 'catalog'>('recommend')
const pageStatus = ref<PageViewStatus>('loading')
const errorMessage = ref('')
const lightingCity = ref<string | null>(null)
const wishingCity = ref<string | null>(null)

const originCity = ref('')
const tripScope = ref<TripScopeType | ''>('')
const weatherWindow = ref<WeatherWindowType>('now')
const preference = ref<ExplorePreference | ''>('')
const season = ref<SeasonType | ''>('')
const keyword = ref('')
const onlyUnvisited = ref(false)

const recommendedCities = ref<WeatherCityRecommendation[]>([])
const catalogCities = ref<ExploreCityCard[]>([])

interface BlindBoxPick {
  province: string
  city: string
  lng: number
  lat: number
  score: number | null
  weatherText: string
  travelText: string
  reason: string
  isLit: boolean
  isWishlist: boolean
}

const showBlindBoxModal = ref(false)
const blindBoxPick = ref<BlindBoxPick | null>(null)

async function loadExploreData(): Promise<void> {
  const token = reqSeq.next()
  pageStatus.value = 'loading'
  errorMessage.value = ''

  try {
    if (mode.value === 'recommend') {
      const res = await fetchWeatherRecommendations(
        {
          preference: preference.value || undefined,
          exclude_visited: authStore.isLoggedIn ? onlyUnvisited.value : false,
          origin_city: originCity.value || undefined,
          trip_scope: tripScope.value || undefined,
          window: weatherWindow.value,
          limit: 12,
        },
        { showErrorToast: false },
      )
      if (!reqSeq.isLatest(token)) return
      recommendedCities.value = res.recommended_cities
      pageStatus.value = recommendedCities.value.length > 0 ? 'ready' : 'empty'
    } else {
      const res = await fetchExploreCities(
        {
          tag: preference.value || undefined,
          season: season.value || undefined,
          q: keyword.value.trim() || undefined,
          only_unvisited: authStore.isLoggedIn ? onlyUnvisited.value : false,
          origin_city: originCity.value || undefined,
        },
        { showErrorToast: false },
      )
      if (!reqSeq.isLatest(token)) return
      catalogCities.value = res.items
      pageStatus.value = catalogCities.value.length > 0 ? 'ready' : 'empty'
    }
  } catch (err) {
    if (!reqSeq.isLatest(token)) return
    errorMessage.value = extractErrorMessage(err, '城市探索接口请求失败')
    pageStatus.value = 'error'
  }
}

const triggerSearch = debounce(() => {
  void loadExploreData()
}, 280)

function switchMode(next: 'recommend' | 'catalog'): void {
  if (mode.value === next) return
  mode.value = next
  void loadExploreData()
}

function selectOriginCity(val: string): void {
  if (originCity.value === val) return
  originCity.value = val
  void loadExploreData()
}

function selectTripScope(val: TripScopeType | ''): void {
  if (tripScope.value === val) return
  tripScope.value = val
  void loadExploreData()
}

function selectWindow(val: WeatherWindowType): void {
  if (weatherWindow.value === val) return
  weatherWindow.value = val
  void loadExploreData()
}

function selectPreference(val: ExplorePreference | ''): void {
  if (preference.value === val) return
  preference.value = val
  void loadExploreData()
}

function selectSeason(val: SeasonType | ''): void {
  if (season.value === val) return
  season.value = val
  void loadExploreData()
}

function toggleOnlyUnvisited(): void {
  onlyUnvisited.value = !onlyUnvisited.value
  void loadExploreData()
}

async function quickWishlist(
  province: string,
  city: string,
  lng?: number,
  lat?: number,
): Promise<boolean> {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
    return false
  }
  if (wishingCity.value) return false
  wishingCity.value = city
  try {
    await addWishlistCity({
      province,
      city,
      lng: lng || null,
      lat: lat || null,
      coord_type: 'gcj02',
    })
    uni.showToast({ title: `⭐ 已加入心愿单：${normalizeCityShortKey(city)}`, icon: 'success' })
    await loadExploreData()
    return true
  } catch {
    // 统一错误提示
    return false
  } finally {
    wishingCity.value = null
  }
}

async function quickLightCity(city: ExploreCityCard): Promise<void> {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
    return
  }
  if (lightingCity.value) return
  lightingCity.value = city.city
  try {
    const res = await lightCityFootprint({
      province: city.province,
      city: city.city,
      lng: city.center_lng,
      lat: city.center_lat,
      coord_type: 'gcj02',
      visited_date: getTodayDateString(),
    })
    uni.showToast({
      title: res.is_newly_lit ? `已点亮 ${normalizeCityShortKey(city.city)}` : `${normalizeCityShortKey(city.city)} 打卡 +1`,
      icon: 'success',
    })
    await loadExploreData()
  } catch {
    // 统一错误拦截器提示
  } finally {
    lightingCity.value = null
  }
}

function formatWeatherSource(source?: string, reportTime?: string): string {
  const timePart = reportTime ? reportTime.slice(11, 16) : ''
  if (source === 'amap') return `高德实时 · ${timePart || '刚刚'}`
  if (source === 'qweather') return `和风实时 · ${timePart || '刚刚'}`
  if (source === 'open-meteo') return `实时观测 · ${timePart || '刚刚'}`
  if (source === 'cache') return `实时缓存 · ${timePart || '30分钟内'}`
  return '参考气象'
}

function openCityDetail(city: string): void {
  navigateTo(ROUTES.EXPLORE_DETAIL, { query: { city } })
}

function goAuth(): void {
  navigateTo(ROUTES.AUTH)
}

function resetFilters(): void {
  originCity.value = ''
  tripScope.value = ''
  weatherWindow.value = 'now'
  preference.value = ''
  season.value = ''
  keyword.value = ''
  onlyUnvisited.value = false
  void loadExploreData()
}

function buildBlindBoxPool(): BlindBoxPick[] {
  if (mode.value === 'recommend' && recommendedCities.value.length > 0) {
    return recommendedCities.value.map((item) => ({
      province: item.province,
      city: item.city,
      lng: item.center_lng,
      lat: item.center_lat,
      score: item.match_score,
      weatherText: `${getWeatherEmoji(item.weather.weather_category)} ${item.weather.temperature_c}°C · ${item.weather.weather}`,
      travelText: item.travel_time_hint || '',
      reason: item.recommend_reasons?.[0] || '天气舒适，适合背上包立刻出发！',
      isLit: item.is_lit,
      isWishlist: item.is_wishlist,
    }))
  }
  return catalogCities.value.map((city) => ({
    province: city.province,
    city: city.city,
    lng: city.center_lng,
    lat: city.center_lat,
    score: null,
    weatherText: '',
    travelText: city.travel_time_hint || '',
    reason:
      city.intro ||
      (city.foods?.length ? `地道风味：${city.foods.slice(0, 3).join('、')}` : '小众宝藏目的地'),
    isLit: city.is_lit,
    isWishlist: city.is_wishlist,
  }))
}

function drawBlindBox(): void {
  const fullPool = buildBlindBoxPool()
  if (fullPool.length === 0) {
    uni.showToast({ title: '当前筛选下暂无城市可抽取', icon: 'none' })
    return
  }
  const unlitPool = fullPool.filter((c) => !c.isLit)
  const basePool = unlitPool.length > 0 ? unlitPool : fullPool
  const prevCity = blindBoxPick.value?.city
  const candidates =
    prevCity && basePool.length > 1 ? basePool.filter((c) => c.city !== prevCity) : basePool
  const picked = candidates[Math.floor(Math.random() * candidates.length)]
  blindBoxPick.value = picked
}

function openBlindBox(): void {
  drawBlindBox()
  if (blindBoxPick.value) {
    showBlindBoxModal.value = true
  }
}

function closeBlindBox(): void {
  showBlindBoxModal.value = false
}

async function addBlindBoxWishlist(): Promise<void> {
  if (!blindBoxPick.value) return
  const ok = await quickWishlist(
    blindBoxPick.value.province,
    blindBoxPick.value.city,
    blindBoxPick.value.lng,
    blindBoxPick.value.lat,
  )
  if (ok && blindBoxPick.value) {
    blindBoxPick.value.isWishlist = true
  }
}

function goBlindBoxDetail(): void {
  if (!blindBoxPick.value) return
  const targetCity = blindBoxPick.value.city
  showBlindBoxModal.value = false
  openCityDetail(targetCity)
}

onShow(() => {
  void loadExploreData()
})

onPullDownRefresh(async () => {
  await loadExploreData()
  uni.stopPullDownRefresh()
})
</script>

<style scoped lang="scss">
.explore-page {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}

.explore-header {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.mode-tabs {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  padding: 6rpx;
  border-radius: $cfy-radius-pill;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
}

.mode-tab {
  height: 70rpx;
  border-radius: $cfy-radius-pill;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 25rpx;
  font-weight: 600;
  color: $cfy-text-secondary;

  &.active {
    background: linear-gradient(135deg, rgba(6, 182, 212, 0.2) 0%, rgba(37, 99, 235, 0.24) 100%);
    border: 1rpx solid rgba(56, 189, 248, 0.48);
    color: $cfy-primary;
    font-weight: 700;
  }
}

.origin-row {
  display: flex;
  align-items: center;
  gap: 10rpx;
}

.origin-label {
  font-size: 22rpx;
  font-weight: 700;
  color: $cfy-text-secondary;
  flex-shrink: 0;
}

.window-scope-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.mini-seg {
  display: inline-flex;
  padding: 4rpx;
  border-radius: 999rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
  gap: 6rpx;
}

.mini-seg__btn {
  padding: 8rpx 20rpx;
  border-radius: 999rpx;
  font-size: 22rpx;
  color: $cfy-text-secondary;
  font-weight: 600;

  &.active {
    background: $cfy-primary-soft;
    color: $cfy-primary;
    font-weight: 700;
  }
}

.search-row {
  display: flex;
  gap: 14rpx;
  align-items: center;
}

.search-input {
  flex: 1;
  height: 78rpx;
}

.search-btn {
  height: 78rpx;
  min-height: 78rpx;
  padding: 0 26rpx;
  margin: 0;
}

.toggle-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.toggle-label {
  font-size: 24rpx;
  color: $cfy-text-secondary;
}

.guest-tip {
  padding: 12rpx 16rpx;
  border-radius: 14rpx;
  background: $cfy-primary-soft;
  border: 1rpx solid $cfy-border;
  font-size: 22rpx;
  color: $cfy-primary;
}

.switch-pill {
  width: 82rpx;
  height: 44rpx;
  border-radius: 999rpx;
  background: rgba(148, 163, 184, 0.25);
  padding: 4rpx;
  display: flex;
  align-items: center;

  &.on {
    background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
    justify-content: flex-end;
  }
}

.switch-knob {
  width: 36rpx;
  height: 36rpx;
  border-radius: 999rpx;
  background-color: #FFFFFF;
}

.rec-list,
.catalog-list {
  display: flex;
  flex-direction: column;
  gap: 18rpx;
}

.rec-card,
.catalog-card {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.rec-card--wish {
  border-color: rgba(251, 191, 36, 0.45);
}

.rec-card__head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 14rpx;
}

.rank-and-city {
  display: flex;
  align-items: center;
  gap: 16rpx;
}

.rank-badge {
  width: 52rpx;
  height: 52rpx;
  border-radius: 16rpx;
  background: $cfy-bg-muted;
  color: $cfy-text-secondary;
  font-size: 25rpx;
  font-weight: 800;
  display: flex;
  align-items: center;
  justify-content: center;

  &.top {
    background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
    color: #FFFFFF;
  }
}

.city-name {
  font-size: 32rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.city-sub,
.season-text {
  display: block;
  margin-top: 2rpx;
  font-size: 22rpx;
  color: $cfy-text-muted;
}

.score-box {
  padding: 8rpx 18rpx;
  border-radius: 18rpx;
  background: $cfy-primary-soft;
  border: 1rpx solid $cfy-border;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.score-num {
  font-size: 30rpx;
  font-weight: 800;
  color: $cfy-primary;
}

.score-label {
  font-size: 19rpx;
  color: $cfy-primary;
}

.weather-strip {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16rpx 20rpx;
  border-radius: 18rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border-subtle;
}

.weather-strip__left {
  display: flex;
  align-items: center;
  gap: 10rpx;
}

.w-emoji {
  font-size: 32rpx;
}

.w-temp {
  font-size: 32rpx;
  font-weight: 800;
  color: $cfy-primary;
}

.w-text-col {
  display: flex;
  flex-direction: column;
}

.w-text {
  font-size: 23rpx;
  color: $cfy-text-secondary;
}

.w-source {
  font-size: 19rpx;
  color: $cfy-primary;
}

.reasons-box {
  display: flex;
  flex-direction: column;
  gap: 6rpx;
}

.reason-line {
  font-size: 24rpx;
  color: $cfy-text-primary;
  line-height: 1.45;
}

.spots-preview {
  display: flex;
  flex-wrap: wrap;
  gap: 10rpx;
}

.spot-pill {
  padding: 6rpx 16rpx;
  border-radius: 999rpx;
  background-color: $cfy-bg-muted;
  color: $cfy-text-secondary;
  font-size: 22rpx;
}

.rec-footer,
.catalog-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 8rpx;
  border-top: 1rpx solid $cfy-border;
}

.footer-left-tags,
.catalog-ops {
  display: flex;
  align-items: center;
  gap: 14rpx;
}

.wish-tag {
  padding: 6rpx 14rpx;
  border-radius: 999rpx;
  background: $cfy-warm-soft;
  color: $cfy-warning;
  font-size: 21rpx;
  font-weight: 700;
}

.wish-action {
  font-size: 23rpx;
  font-weight: 700;
  color: $cfy-warning;
}

.detail-link,
.quick-light {
  font-size: 24rpx;
  font-weight: 700;
  color: $cfy-primary;
}

.catalog-card__top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12rpx;
}

.title-line {
  display: flex;
  align-items: baseline;
  gap: 12rpx;
}

.province-text {
  font-size: 23rpx;
  color: $cfy-text-muted;
}

.city-intro {
  font-size: 25rpx;
  color: $cfy-text-secondary;
  line-height: 1.55;
}

.food-row {
  display: flex;
  align-items: center;
  gap: 6rpx;
  font-size: 23rpx;
}

.food-label {
  color: $cfy-primary;
  font-weight: 700;
  flex-shrink: 0;
}

.food-text {
  color: $cfy-text-secondary;
}

.tag-pills {
  display: flex;
  gap: 8rpx;
  flex-wrap: wrap;
}

.blind-box-btn {
  padding: 10rpx 22rpx;
  border-radius: 999rpx;
  background: linear-gradient(135deg, #F59E0B 0%, #EA580C 100%);
  color: #FFFFFF;
  font-size: 22rpx;
  font-weight: 800;
  flex-shrink: 0;
  box-shadow: 0 6rpx 16rpx rgba(234, 88, 12, 0.28);
}

.blind-card {
  padding: 24rpx;
  border-radius: 24rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.blind-card__top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12rpx;
}

.blind-city {
  display: block;
  font-size: 40rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.blind-prov {
  display: block;
  font-size: 23rpx;
  color: $cfy-text-secondary;
  margin-top: 4rpx;
}

.blind-weather {
  padding: 12rpx 16rpx;
  border-radius: 14rpx;
  background: $cfy-primary-soft;
}

.blind-weather__text {
  font-size: 25rpx;
  font-weight: 700;
  color: $cfy-primary;
}

.blind-reason {
  font-size: 25rpx;
  color: $cfy-text-primary;
  line-height: 1.55;
}

.blind-ops {
  display: flex;
  gap: 12rpx;
}

.blind-op-btn {
  flex: 1;
  height: 76rpx;
  min-height: 76rpx;
  margin: 0;
}
</style>
