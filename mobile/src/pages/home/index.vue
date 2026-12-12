<template>
  <view class="home-dark-page">
    <!-- 顶部品牌导航栏（移除开发态健康检查，保留旅人高频动作） -->
    <view class="top-header">
      <view class="brand-left">
        <view class="brand-avatar">
          <text class="brand-avatar__text">🐥</text>
        </view>
        <view class="brand-info">
          <text class="brand-title">出发鸭</text>
          <text class="brand-subtitle">
            {{ authStore.isLoggedIn ? `${displayName} 的中国点亮星图` : '点亮山河足迹 · 珍藏每一场奔赴' }}
          </text>
        </view>
      </view>

      <view class="header-right">
        <view v-if="authStore.isLoggedIn" class="quick-pill" @tap="go(ROUTES.IMPORT_PREVIEW)">
          <text>📷 批量导图</text>
        </view>
        <view v-else class="login-pill" @tap="go(ROUTES.AUTH)">
          <text>登录</text>
        </view>
      </view>
    </view>

    <!-- 1. 科技感暗黑全国星图（支持双指缩放、年份筛选、点亮回放、心愿单星点与海报生成） -->
    <ChinaTechMap
      :markers="footprintMarkers"
      :wishlist-markers="wishlistMarkers"
      :province-count="footprintStats.provinceCount"
      :city-count="footprintStats.cityCount"
      :coverage-rate="footprintStats.coverageRate"
      :years="footprintStats.years"
      :active-year="selectedYear"
      :active-footprint-id="selectedLitMarker?.footprint_id ?? null"
      :show-light-button="true"
      :show-poster-button="authStore.isLoggedIn"
      @select-lit="handleSelectLitCity"
      @select-wishlist="handleSelectWishlistCity"
      @select-unlit="handleSelectUnlitCity"
      @request-light="openLightModal()"
      @request-poster="showPosterModal = true"
      @select-year="handleSelectYear"
    />

    <!-- ⭐ 心愿单好天气出发预警横幅 -->
    <view
      v-if="wishlistGoodWeatherCity"
      class="wish-alert-banner"
      @tap="openCityDetail(wishlistGoodWeatherCity.city)"
    >
      <view class="wish-alert__left">
        <text class="wish-alert__tag">⭐ 心愿单好天气预警</text>
        <text class="wish-alert__title">
          你种草的「{{ normalizeCityShortKey(wishlistGoodWeatherCity.city) }}」当前
          {{ wishlistGoodWeatherCity.weather.weather }} {{ wishlistGoodWeatherCity.weather.temperature_c }}°C，适合出发！
        </text>
      </view>
      <text class="wish-alert__go">看方案 ›</text>
    </view>

    <!-- 高光数据胶囊条 -->
    <view class="highlight-strip">
      <view class="highlight-card highlight-card--accent" @tap="goTab(ROUTES.FOOTPRINT)">
        <text class="highlight-card__tag">✨ 已点亮</text>
        <text class="highlight-card__num">{{ footprintStats.cityCount }}<text class="highlight-card__unit">城</text></text>
        <text class="highlight-card__sub">{{ footprintStats.provinceCount }}/34 省</text>
      </view>
      <view class="highlight-card" @tap="switchContentTab('photos')">
        <text class="highlight-card__tag">📷 照片</text>
        <text class="highlight-card__num">{{ photoWallStats.totalPhotos }}<text class="highlight-card__unit">张</text></text>
        <text class="highlight-card__sub">{{ photoWallStats.totalCities }} 座城</text>
      </view>
      <view class="highlight-card" @tap="switchContentTab('thoughts')">
        <text class="highlight-card__tag">💭 感想</text>
        <text class="highlight-card__num">{{ totalThoughtCount }}<text class="highlight-card__unit">篇</text></text>
        <text class="highlight-card__sub">心迹时间轴</text>
      </view>
      <view class="highlight-card" @tap="switchContentTab('guides')">
        <text class="highlight-card__tag">📖 攻略</text>
        <text class="highlight-card__num">{{ guideTotal }}<text class="highlight-card__unit">篇</text></text>
        <text class="highlight-card__sub">语音/图文</text>
      </view>
    </view>

    <!-- 未登录引导条 -->
    <view v-if="!authStore.isLoggedIn" class="auth-banner" @tap="go(ROUTES.AUTH)">
      <view class="auth-banner__left">
        <text class="auth-banner__title">登录后点亮你的中国星图</text>
        <text class="auth-banner__desc">支持多图 EXIF 自动点亮城市、心愿单好天气预警与星图海报生成</text>
      </view>
      <text class="auth-banner__btn">立即登录 ›</text>
    </view>

    <!-- 错误重试提示条 -->
    <view v-if="pageStatus === 'error'" class="error-banner">
      <text class="error-banner__text">{{ errorMessage || '首页数据加载异常' }}</text>
      <view class="error-banner__ops">
        <text v-if="authFailed" class="error-banner__link" @tap="go(ROUTES.AUTH)">去登录</text>
        <text class="error-banner__link" @tap="loadDashboard">重试</text>
      </view>
    </view>

    <!-- 2. 照片 / 感想 / 攻略 三大独立分栏区 -->
    <view class="pillar-panel">
      <view class="pillar-tabs">
        <view class="pillar-tab" :class="{ active: activeContentTab === 'photos' }" @tap="switchContentTab('photos')">
          <text class="pillar-tab__icon">📷</text>
          <text class="pillar-tab__text">照片</text>
          <text class="pillar-tab__badge">{{ photoWallStats.totalPhotos }}</text>
        </view>
        <view class="pillar-tab" :class="{ active: activeContentTab === 'thoughts' }" @tap="switchContentTab('thoughts')">
          <text class="pillar-tab__icon">💭</text>
          <text class="pillar-tab__text">感想</text>
          <text class="pillar-tab__badge">{{ totalThoughtCount }}</text>
        </view>
        <view class="pillar-tab" :class="{ active: activeContentTab === 'guides' }" @tap="switchContentTab('guides')">
          <text class="pillar-tab__icon">📖</text>
          <text class="pillar-tab__text">攻略</text>
          <text class="pillar-tab__badge">{{ guideTotal }}</text>
        </view>
      </view>

      <!-- 分栏 A：照片 -->
      <view v-if="activeContentTab === 'photos'" class="pillar-body">
        <view class="pillar-header">
          <view>
            <text class="pillar-title">城市旅行照片墙</text>
            <text class="pillar-sub">支持多图 EXIF 智能识别拍摄地与时间</text>
          </view>
          <text class="pillar-action" @tap="go(ROUTES.PHOTO_WALL)">进入照片墙 ›</text>
        </view>

        <view v-if="photoWallCities.length > 0" class="photo-city-grid">
          <view
            v-for="cityGroup in photoWallCities.slice(0, 4)"
            :key="`${cityGroup.province}-${cityGroup.city}`"
            class="dark-subcard photo-city-card"
            @tap="openCityPhotoWall(cityGroup.city)"
          >
            <SmartPhoto
              :src="cityGroup.cover_thumb_url"
              :label="cityGroup.city"
              :sub-label="cityGroup.province"
              height="184rpx"
              radius="16rpx"
            />
            <view class="photo-city-meta">
              <text class="photo-city-name">{{ cityGroup.city }}</text>
              <text class="photo-city-count">{{ cityGroup.photo_count }} 张</text>
            </view>
          </view>
        </view>
        <view v-else class="dark-empty" @tap="go(ROUTES.IMPORT_PREVIEW)">
          <text class="dark-empty__title">还没有城市照片存档</text>
          <text class="dark-empty__desc">试试「EXIF 批量智能导图」，选多张照片自动识别地点并点亮城市 ›</text>
        </view>
      </view>

      <!-- 分栏 B：感想 -->
      <view v-else-if="activeContentTab === 'thoughts'" class="pillar-body">
        <view class="pillar-header">
          <view>
            <text class="pillar-title">旅途感想录</text>
            <text class="pillar-sub">同城多次重游永久保留每一段心迹</text>
          </view>
          <text class="pillar-action" @tap="go(ROUTES.QUICK_RECORD)">全部感想 ›</text>
        </view>

        <view v-if="cityThoughts.length > 0" class="thoughts-list">
          <view
            v-for="item in cityThoughts.slice(0, 4)"
            :key="item.footprint_id"
            class="dark-subcard thought-row"
            @tap="handleSelectLitCity(item)"
          >
            <view class="thought-row__top">
              <view class="thought-city-pill">
                <view class="mini-cyan-dot" />
                <text>{{ item.city }}</text>
              </view>
              <text class="thought-row__date">
                {{ item.last_visited_date || '已点亮' }} · {{ Math.max(1, item.thought_logs?.length || 0) }} 条感想
              </text>
            </view>
            <text class="thought-row__body">“{{ item.note }}”</text>
          </view>
        </view>
        <view v-else class="dark-empty" @tap="go(ROUTES.QUICK_RECORD)">
          <text class="dark-empty__title">还没有写下旅途感想</text>
          <text class="dark-empty__desc">点击写下某座城市带给你的第一印象或难忘瞬间 ›</text>
        </view>
      </view>

      <!-- 分栏 C：攻略 -->
      <view v-else class="pillar-body">
        <view class="pillar-header">
          <view>
            <text class="pillar-title">个人旅游攻略库</text>
            <text class="pillar-sub">语音口述自动成稿 · 支持配图与一键分享</text>
          </view>
          <text class="pillar-action" @tap="go(ROUTES.GUIDES)">进入攻略库 ›</text>
        </view>

        <view v-if="recentGuides.length > 0" class="guide-list">
          <view
            v-for="guide in recentGuides"
            :key="guide.id"
            class="dark-subcard guide-card"
            @tap="openGuideDetail(guide.id)"
          >
            <view class="guide-card__top">
              <text class="guide-title">{{ guide.title }}</text>
              <text class="cyber-tag" :class="{ 'cyber-tag--cyan': guide.source_type === 'voice' }">
                {{ guide.source_type === 'voice' ? '🎙 语音成稿' : '✎ 手动撰写' }}
              </text>
            </view>
            <text v-if="guide.summary" class="guide-summary">{{ guide.summary }}</text>
            <view class="guide-meta-row">
              <text class="guide-meta">{{ guide.city }}</text>
              <text v-if="guide.days" class="guide-meta">· {{ guide.days }}天</text>
              <text v-if="guide.budget !== null" class="guide-meta">· ¥{{ guide.budget }}/人</text>
              <text class="guide-status" :class="{ published: guide.status === 'published' }">
                {{ guide.status === 'published' ? '已发布' : '草稿' }}
              </text>
            </view>
          </view>
        </view>
        <view v-else class="dark-empty" @tap="go(ROUTES.GUIDES)">
          <text class="dark-empty__title">还没有个人旅游攻略</text>
          <text class="dark-empty__desc">试试「语音写攻略」30 秒口述自动成稿，或手动撰写攻略 ›</text>
        </view>
      </view>
    </view>

    <!-- 3. 实时天气智能推荐（游客免登录亦可直接浏览！） -->
    <view class="weather-section">
      <view class="section-header">
        <view>
          <text class="section-title">实时天气智能推荐</text>
          <text class="section-sub">覆盖全国 36 座热门与宝藏小众目的地</text>
        </view>
        <text class="section-more" @tap="goTab(ROUTES.EXPLORE)">探索全部 ›</text>
      </view>

      <scroll-view v-if="recommendedCities.length > 0" scroll-x class="h-scroll">
        <view class="h-scroll-row">
          <view
            v-for="item in recommendedCities"
            :key="item.adcode"
            class="weather-card"
            :class="{ 'weather-card--wish': item.wishlist_good_weather }"
            @tap="openCityDetail(item.city)"
          >
            <view class="weather-card__top">
              <view>
                <text class="weather-city">{{ normalizeCityShortKey(item.city) }}</text>
                <text class="weather-province">{{ item.province }}</text>
              </view>
              <view class="score-pill">
                <text>{{ item.match_score }}分</text>
              </view>
            </view>

            <view class="weather-main">
              <text class="weather-emoji">{{ getWeatherEmoji(item.weather.weather_category) }}</text>
              <text class="weather-temp">{{ item.weather.temperature_c }}°C</text>
              <text class="weather-cond">{{ item.weather.weather }}</text>
            </view>

            <text class="weather-reason">
              {{ item.recommend_reasons[0] || item.weather.dressing_advice }}
            </text>

            <view class="weather-tags">
              <text
                class="cyber-tag"
                :class="item.is_wishlist ? 'cyber-tag--wish' : item.is_lit ? 'cyber-tag--cyan' : ''"
              >
                {{ item.is_wishlist ? '⭐ 心愿单' : item.is_lit ? '已点亮' : '未解锁' }}
              </text>
              <text class="cyber-tag">建议{{ item.recommended_days }}天</text>
            </view>
          </view>
        </view>
      </scroll-view>
    </view>

    <!-- 已点亮城市抽屉 / 心愿单弹窗 / 未解锁城市弹窗 -->
    <CityMemoryDrawer
      :lit-marker="selectedLitMarker"
      :wishlist-marker="selectedWishlistMarker"
      :unlit-target="selectedUnlitTarget"
      @close-lit="selectedLitMarker = null"
      @close-wishlist="selectedWishlistMarker = null"
      @close-unlit="selectedUnlitTarget = null"
      @request-unlock="handleUnlockFromMap"
      @request-wishlist="handleAddWishlistFromMap"
      @convert-wishlist="handleConvertWishlistToLit"
      @remove-wishlist="handleRemoveWishlist"
      @note-updated="handleCityNoteUpdated"
    />

    <!-- 一键生成中国星图分享海报弹窗 -->
    <FootprintPosterModal
      :visible="showPosterModal"
      :nickname="displayName"
      :province-count="footprintStats.provinceCount"
      :city-count="footprintStats.cityCount"
      :photo-count="photoWallStats.totalPhotos"
      :markers="footprintMarkers"
      :wishlist-markers="wishlistMarkers"
      @close="showPosterModal = false"
    />

    <!-- 快捷点亮城市弹窗 -->
    <view v-if="showLightModal" class="cfy-modal-mask light-mask" @tap="closeLightModal">
      <view class="cfy-modal-sheet cfy-modal-sheet--sticky" @tap.stop>
        <view class="cfy-modal-header">
          <text class="dark-modal-title">✦ 点亮城市区域</text>
          <text class="dark-modal-close" @tap="closeLightModal">✕</text>
        </view>

        <view class="cfy-modal-body">
          <view class="form-field">
            <text class="dark-field-label">国内热门城市速选</text>
            <scroll-view scroll-x class="cfy-chip-scroll">
              <view class="cfy-chip-row">
                <view
                  v-for="preset in PRESET_CHINA_CITIES"
                  :key="preset.city"
                  class="dark-chip"
                  :class="{ active: lightForm.city === preset.city }"
                  @tap="pickPresetCity(preset)"
                >
                  <text>{{ normalizeCityShortKey(preset.city) }}</text>
                </view>
              </view>
            </scroll-view>
          </view>

          <view class="two-col">
            <view class="form-field">
              <text class="dark-field-label">省份 *</text>
              <input
                v-model="lightForm.province"
                class="dark-input"
                maxlength="50"
                placeholder="如：湖南省"
                @input="handleManualLightInput"
              />
            </view>
            <view class="form-field">
              <text class="dark-field-label">城市（市级）*</text>
              <input
                v-model="lightForm.city"
                class="dark-input"
                maxlength="50"
                placeholder="如：长沙市"
                @input="handleManualLightInput"
              />
            </view>
          </view>

          <view v-if="provinceCityOptions.length > 1" class="form-field">
            <text class="dark-field-label">{{ lightForm.province }} 下辖城市速选</text>
            <scroll-view scroll-x class="cfy-chip-scroll">
              <view class="cfy-chip-row">
                <view
                  v-for="cityItem in provinceCityOptions"
                  :key="cityItem.adcode"
                  class="dark-chip"
                  :class="{ active: lightForm.city === cityItem.name }"
                  @tap="pickProvinceCity(cityItem)"
                >
                  <text>{{ normalizeCityShortKey(cityItem.name) }}</text>
                </view>
              </view>
            </scroll-view>
          </view>

          <view class="form-field">
            <text class="dark-field-label">到访日期</text>
            <picker mode="date" :value="lightForm.visited_date" @change="onLightDateChange">
              <view class="dark-input date-picker-val">
                <text>{{ lightForm.visited_date || '请选择 YYYY-MM-DD' }}</text>
              </view>
            </picker>
          </view>

          <view class="form-field">
            <text class="dark-field-label">旅途感想（选填，将追加至该城心迹时间轴）</text>
            <textarea
              v-model="lightForm.note"
              class="dark-textarea"
              maxlength="300"
              placeholder="写下这座城市留给你的风、味道或难忘瞬间..."
            />
          </view>
        </view>

        <view class="cfy-modal-footer">
          <button
            class="cfy-btn-ghost cfy-modal-footer__cancel"
            :disabled="submittingLight"
            @tap="closeLightModal"
          >
            取消
          </button>
          <button
            class="cfy-btn-primary cfy-modal-footer__confirm"
            :loading="submittingLight"
            :disabled="submittingLight"
            @tap="submitLightCity"
          >
            {{ submittingLight ? '正在点亮...' : '确认点亮城市' }}
          </button>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import {
  addWishlistCity,
  fetchGlobalFootprints,
  fetchGuides,
  fetchPhotoWallCities,
  fetchWeatherRecommendations,
  lightCityFootprint,
  removeWishlistCity,
  type CityPhotoWallGroup,
  type FootprintMarker,
  type GuideSummaryItem,
  type ThoughtLogItem,
  type WeatherCityRecommendation,
} from '@/api'
import ChinaTechMap, { type UnlitCityTarget } from '@/components/ChinaTechMap.vue'
import CityMemoryDrawer from '@/components/CityMemoryDrawer.vue'
import FootprintPosterModal from '@/components/FootprintPosterModal.vue'
import type { PageViewStatus } from '@/components/PageState.vue'
import SmartPhoto from '@/components/SmartPhoto.vue'
import { useAuthStore } from '@/stores/auth'
import type { ChinaCityShape } from '@/utils/chinaCityShapes'
import {
  getCitiesInProvince,
  normalizeCityShortKey,
  resolvePreciseCoord,
} from '@/utils/chinaLocations'
import {
  extractErrorMessage,
  getTodayDateString,
  getWeatherEmoji,
  isAuthError,
  isValidDateString,
  PRESET_CHINA_CITIES,
  type PresetCityOption,
} from '@/utils/constants'
import { navigateTo, ROUTES, switchTab, type RoutePath } from '@/utils/router'

const authStore = useAuthStore()

const pageStatus = ref<PageViewStatus>('loading')
const errorMessage = ref('')
const authFailed = ref(false)

const activeContentTab = ref<'photos' | 'thoughts' | 'guides'>('photos')
const selectedYear = ref<number | null>(null)
const showPosterModal = ref(false)

const footprintStats = reactive({
  provinceCount: 0,
  cityCount: 0,
  wishlistCount: 0,
  coverageRate: 0,
  years: [] as number[],
})
const footprintMarkers = ref<FootprintMarker[]>([])
const wishlistMarkers = ref<FootprintMarker[]>([])

const photoWallStats = reactive({
  totalCities: 0,
  totalPhotos: 0,
})

const guideTotal = ref(0)
const recommendedCities = ref<WeatherCityRecommendation[]>([])
const photoWallCities = ref<CityPhotoWallGroup[]>([])
const recentGuides = ref<GuideSummaryItem[]>([])

const selectedLitMarker = ref<FootprintMarker | null>(null)
const selectedWishlistMarker = ref<FootprintMarker | null>(null)
const selectedUnlitTarget = ref<UnlitCityTarget | null>(null)

const showLightModal = ref(false)
const submittingLight = ref(false)
const lightForm = reactive({
  province: '湖南省',
  city: '长沙市',
  lng: 112.938814 as number | null,
  lat: 28.228209 as number | null,
  visited_date: getTodayDateString(),
  note: '',
})

const provinceCityOptions = computed(() => getCitiesInProvince(lightForm.province))
const displayName = computed(() => authStore.userInfo?.nickname || authStore.userInfo?.account || '出发鸭旅人')

const cityThoughts = computed(() =>
  footprintMarkers.value.filter(
    (m) => (m.thought_logs && m.thought_logs.length > 0) || (m.note || '').trim().length > 0,
  ),
)

const totalThoughtCount = computed(() =>
  cityThoughts.value.reduce((acc, item) => acc + Math.max(1, item.thought_logs?.length || 0), 0),
)

const wishlistGoodWeatherCity = computed(() =>
  recommendedCities.value.find((item) => item.wishlist_good_weather) || null,
)

async function loadDashboard(): Promise<void> {
  pageStatus.value = 'loading'
  errorMessage.value = ''
  authFailed.value = false

  // 游客模式也可直接浏览全国实时天气智能推荐榜
  if (!authStore.isLoggedIn) {
    footprintStats.provinceCount = 0
    footprintStats.cityCount = 0
    footprintStats.wishlistCount = 0
    footprintStats.coverageRate = 0
    footprintStats.years = []
    footprintMarkers.value = []
    wishlistMarkers.value = []
    photoWallStats.totalCities = 0
    photoWallStats.totalPhotos = 0
    guideTotal.value = 0
    photoWallCities.value = []
    recentGuides.value = []
    try {
      const recRes = await fetchWeatherRecommendations({ limit: 6 }, { showErrorToast: false })
      recommendedCities.value = recRes.recommended_cities
    } catch {
      recommendedCities.value = []
    }
    pageStatus.value = 'ready'
    return
  }

  const results = await Promise.allSettled([
    fetchGlobalFootprints(
      selectedYear.value ? { year: selectedYear.value } : undefined,
      { showErrorToast: false },
    ),
    fetchPhotoWallCities(undefined, { showErrorToast: false }),
    fetchGuides({ page: 1, page_size: 4 }, { showErrorToast: false }),
    fetchWeatherRecommendations({ limit: 6 }, { showErrorToast: false }),
  ])

  let successCount = 0
  let firstError: unknown = null
  const [fpSettled, photoSettled, guidesSettled, recSettled] = results

  if (fpSettled.status === 'fulfilled') {
    successCount += 1
    footprintStats.provinceCount = fpSettled.value.summary.province_count
    footprintStats.cityCount = fpSettled.value.summary.city_count
    footprintStats.wishlistCount = fpSettled.value.summary.wishlist_count
    footprintStats.coverageRate = fpSettled.value.summary.province_coverage_rate
    footprintStats.years = fpSettled.value.summary.years || []
    footprintMarkers.value = fpSettled.value.markers
    wishlistMarkers.value = fpSettled.value.wishlist_markers || []
  } else {
    firstError ??= fpSettled.reason
  }

  if (photoSettled.status === 'fulfilled') {
    successCount += 1
    photoWallStats.totalCities = photoSettled.value.total_cities
    photoWallStats.totalPhotos = photoSettled.value.total_photos
    photoWallCities.value = photoSettled.value.cities
  } else {
    firstError ??= photoSettled.reason
  }

  if (guidesSettled.status === 'fulfilled') {
    successCount += 1
    guideTotal.value = guidesSettled.value.total
    recentGuides.value = guidesSettled.value.items
  } else {
    firstError ??= guidesSettled.reason
  }

  if (recSettled.status === 'fulfilled') {
    successCount += 1
    recommendedCities.value = recSettled.value.recommended_cities
  } else {
    firstError ??= recSettled.reason
  }

  if (successCount === 0) {
    authFailed.value = isAuthError(firstError)
    errorMessage.value = extractErrorMessage(firstError, '网络连接异常，请稍后重试')
    pageStatus.value = 'error'
    return
  }

  pageStatus.value = 'ready'
}

function handleSelectYear(year: number | null): void {
  selectedYear.value = year
  void loadDashboard()
}

function switchContentTab(tab: 'photos' | 'thoughts' | 'guides'): void {
  activeContentTab.value = tab
}

function handleSelectLitCity(marker: FootprintMarker): void {
  selectedUnlitTarget.value = null
  selectedWishlistMarker.value = null
  selectedLitMarker.value = marker
}

function handleSelectWishlistCity(marker: FootprintMarker): void {
  selectedLitMarker.value = null
  selectedUnlitTarget.value = null
  selectedWishlistMarker.value = marker
}

function handleSelectUnlitCity(target: UnlitCityTarget): void {
  selectedLitMarker.value = null
  selectedWishlistMarker.value = null
  selectedUnlitTarget.value = target
}

function handleUnlockFromMap(target: UnlitCityTarget): void {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
    return
  }
  lightForm.province = target.province
  lightForm.city = target.isProvinceFallback ? '' : target.city
  lightForm.lng = target.lng
  lightForm.lat = target.lat
  lightForm.visited_date = getTodayDateString()
  lightForm.note = ''
  showLightModal.value = true
}

async function handleAddWishlistFromMap(target: UnlitCityTarget): Promise<void> {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
    return
  }
  const city = target.isProvinceFallback ? '' : target.city
  if (!city) {
    uni.showToast({ title: '请先在探索页选择具体城市加入心愿单', icon: 'none' })
    return
  }
  try {
    const resolved = resolvePreciseCoord(target.province, city)
    await addWishlistCity({
      province: target.province,
      city,
      lng: target.lng ?? resolved?.lng ?? null,
      lat: target.lat ?? resolved?.lat ?? null,
      coord_type: 'gcj02',
    })
    uni.showToast({ title: `⭐ 已将 ${normalizeCityShortKey(city)} 加入想去心愿单`, icon: 'success' })
    await loadDashboard()
  } catch {
    // 统一错误提示
  }
}

function handleConvertWishlistToLit(marker: FootprintMarker): void {
  lightForm.province = marker.province
  lightForm.city = marker.city
  lightForm.lng = marker.lng
  lightForm.lat = marker.lat
  lightForm.visited_date = getTodayDateString()
  lightForm.note = ''
  showLightModal.value = true
}

async function handleRemoveWishlist(marker: FootprintMarker): Promise<void> {
  try {
    await removeWishlistCity(marker.footprint_id)
    uni.showToast({ title: '已移出心愿单', icon: 'none' })
    await loadDashboard()
  } catch {
    // 统一错误提示
  }
}

function handleCityNoteUpdated(payload: {
  footprintId: number
  note: string | null
  thoughtLogs: ThoughtLogItem[]
}): void {
  const found = footprintMarkers.value.find((m) => m.footprint_id === payload.footprintId)
  if (found) {
    found.note = payload.note
    found.thought_logs = payload.thoughtLogs
  }
  if (selectedLitMarker.value?.footprint_id === payload.footprintId) {
    selectedLitMarker.value = {
      ...selectedLitMarker.value,
      note: payload.note,
      thought_logs: payload.thoughtLogs,
    }
  }
}

function openLightModal(): void {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
    return
  }
  lightForm.visited_date = getTodayDateString()
  showLightModal.value = true
}

function closeLightModal(): void {
  if (submittingLight.value) return
  showLightModal.value = false
}

function pickPresetCity(preset: PresetCityOption): void {
  lightForm.province = preset.province
  lightForm.city = preset.city
  lightForm.lng = preset.lng
  lightForm.lat = preset.lat
}

function pickProvinceCity(cityItem: ChinaCityShape): void {
  lightForm.province = cityItem.province
  lightForm.city = cityItem.name
  lightForm.lng = cityItem.lng
  lightForm.lat = cityItem.lat
}

function handleManualLightInput(): void {
  const resolved = resolvePreciseCoord(lightForm.province, lightForm.city)
  lightForm.lng = resolved ? resolved.lng : null
  lightForm.lat = resolved ? resolved.lat : null
}

function onLightDateChange(event: { detail: { value: string } }): void {
  lightForm.visited_date = event.detail.value
}

async function submitLightCity(): Promise<void> {
  if (submittingLight.value) return
  if (!lightForm.province.trim() || !lightForm.city.trim()) {
    uni.showToast({ title: '请填写省份和城市名称', icon: 'none' })
    return
  }
  const dateStr = lightForm.visited_date.trim()
  if (dateStr && !isValidDateString(dateStr)) {
    uni.showToast({ title: '到访日期格式应为 YYYY-MM-DD', icon: 'none' })
    return
  }
  const resolvedCoord = resolvePreciseCoord(lightForm.province, lightForm.city)
  submittingLight.value = true
  try {
    const res = await lightCityFootprint({
      province: lightForm.province.trim(),
      city: lightForm.city.trim(),
      lng: lightForm.lng ?? resolvedCoord?.lng ?? null,
      lat: lightForm.lat ?? resolvedCoord?.lat ?? null,
      coord_type: 'gcj02',
      visited_date: dateStr || null,
      note: lightForm.note.trim() || null,
    })
    showLightModal.value = false
    lightForm.note = ''
    uni.showToast({
      title: res.converted_from_wishlist
        ? `🎉 心愿达成！已点亮 ${normalizeCityShortKey(res.footprint.city)}`
        : res.is_newly_lit
          ? `已点亮 ${normalizeCityShortKey(res.footprint.city)}`
          : `${normalizeCityShortKey(res.footprint.city)} 打卡 +1`,
      icon: 'success',
    })
    await loadDashboard()
  } catch {
    // 统一错误拦截器提示
  } finally {
    submittingLight.value = false
  }
}

function go(path: RoutePath): void {
  navigateTo(path)
}

function goTab(
  path: typeof ROUTES.HOME | typeof ROUTES.EXPLORE | typeof ROUTES.FOOTPRINT | typeof ROUTES.PROFILE,
): void {
  switchTab(path)
}

function openCityDetail(city: string): void {
  navigateTo(ROUTES.EXPLORE_DETAIL, { query: { city } })
}

function openCityPhotoWall(city: string): void {
  navigateTo(ROUTES.PHOTO_WALL, { query: { city } })
}

function openGuideDetail(guideId: number): void {
  navigateTo(ROUTES.GUIDE_DETAIL, { query: { id: guideId } })
}

onShow(() => {
  void loadDashboard()
})

onPullDownRefresh(async () => {
  await loadDashboard()
  uni.stopPullDownRefresh()
})
</script>

<style scoped lang="scss">
.home-dark-page {
  min-height: 100vh;
  width: 100%;
  max-width: 960rpx;
  margin: 0 auto;
  padding: calc(var(--status-bar-height, 0px) + 18rpx) 24rpx calc(144rpx + env(safe-area-inset-bottom));
  background: radial-gradient(circle at 50% 0%, #0D1E38 0%, #050B16 42%, #030712 100%);
  color: #E2E8F0;
  display: flex;
  flex-direction: column;
  gap: 22rpx;
}

.top-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16rpx;
}

.brand-left {
  display: flex;
  align-items: center;
  gap: 16rpx;
}

.brand-avatar {
  width: 68rpx;
  height: 68rpx;
  border-radius: 20rpx;
  background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
  border: 1.5rpx solid rgba(103, 232, 249, 0.55);
  box-shadow: 0 6rpx 20rpx rgba(6, 182, 212, 0.35);
  display: flex;
  align-items: center;
  justify-content: center;
}

.brand-avatar__text {
  font-size: 34rpx;
}

.brand-info {
  display: flex;
  flex-direction: column;
  gap: 2rpx;
}

.brand-title {
  font-size: 34rpx;
  font-weight: 800;
  color: #F8FAFC;
}

.brand-subtitle {
  font-size: 21rpx;
  color: #94A3B8;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10rpx;
}

.quick-pill,
.login-pill {
  padding: 10rpx 20rpx;
  border-radius: 999rpx;
  font-size: 22rpx;
  font-weight: 700;
}

.quick-pill {
  background: rgba(6, 182, 212, 0.16);
  border: 1rpx solid rgba(34, 211, 238, 0.42);
  color: #67E8F9;
}

.login-pill {
  background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
  color: #FFFFFF;
}

.wish-alert-banner {
  padding: 18rpx 22rpx;
  border-radius: 22rpx;
  background: linear-gradient(135deg, rgba(245, 158, 11, 0.18) 0%, rgba(180, 83, 9, 0.14) 100%);
  border: 1rpx solid rgba(251, 191, 36, 0.42);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14rpx;
}

.wish-alert__left {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4rpx;
}

.wish-alert__tag {
  font-size: 20rpx;
  font-weight: 800;
  color: #FCD34D;
}

.wish-alert__title {
  font-size: 24rpx;
  color: #FEF3C7;
  line-height: 1.45;
}

.wish-alert__go {
  font-size: 23rpx;
  font-weight: 800;
  color: #FDE68A;
  flex-shrink: 0;
}

.highlight-strip {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12rpx;
}

.highlight-card {
  padding: 18rpx 12rpx;
  border-radius: 22rpx;
  background: rgba(11, 22, 39, 0.88);
  border: 1rpx solid rgba(56, 189, 248, 0.16);
  display: flex;
  flex-direction: column;
  gap: 4rpx;

  &--accent {
    background: linear-gradient(145deg, rgba(14, 41, 70, 0.94) 0%, rgba(8, 22, 42, 0.94) 100%);
    border-color: rgba(34, 211, 238, 0.36);
  }
}

.highlight-card__tag {
  font-size: 20rpx;
  color: #94A3B8;
}

.highlight-card__num {
  font-size: 32rpx;
  font-weight: 800;
  color: #67E8F9;
  font-variant-numeric: tabular-nums;
}

.highlight-card__unit {
  font-size: 19rpx;
  color: #94A3B8;
  margin-left: 2rpx;
}

.highlight-card__sub {
  font-size: 19rpx;
  color: #64748B;
}

.auth-banner,
.error-banner {
  padding: 20rpx 22rpx;
  border-radius: 24rpx;
  background: rgba(14, 34, 59, 0.9);
  border: 1rpx solid rgba(56, 189, 248, 0.28);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14rpx;
}

.auth-banner__left {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4rpx;
}

.auth-banner__title {
  font-size: 27rpx;
  font-weight: 800;
  color: #F8FAFC;
}

.auth-banner__desc,
.error-banner__text {
  font-size: 22rpx;
  color: #94A3B8;
}

.auth-banner__btn,
.error-banner__link {
  font-size: 24rpx;
  font-weight: 800;
  color: #38BDF8;
}

.error-banner__ops {
  display: flex;
  gap: 16rpx;
}

.pillar-panel {
  padding: 22rpx;
  border-radius: 28rpx;
  background: rgba(11, 22, 39, 0.88);
  border: 1rpx solid rgba(56, 189, 248, 0.16);
  display: flex;
  flex-direction: column;
  gap: 18rpx;
}

.pillar-tabs {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10rpx;
  padding: 6rpx;
  border-radius: 999rpx;
  background: rgba(4, 10, 21, 0.85);
}

.pillar-tab {
  height: 68rpx;
  border-radius: 999rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6rpx;
  font-size: 23rpx;
  font-weight: 600;
  color: #94A3B8;

  &.active {
    background: linear-gradient(135deg, rgba(6, 182, 212, 0.28) 0%, rgba(37, 99, 235, 0.36) 100%);
    border: 1rpx solid rgba(56, 189, 248, 0.45);
    color: #ECFEFF;
  }
}

.pillar-tab__badge {
  font-size: 19rpx;
  padding: 2rpx 10rpx;
  border-radius: 999rpx;
  background: rgba(56, 189, 248, 0.16);
  color: #67E8F9;
}

.pillar-body {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.pillar-header,
.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12rpx;
}

.pillar-title,
.section-title {
  display: block;
  font-size: 29rpx;
  font-weight: 800;
  color: #F8FAFC;
}

.pillar-sub,
.section-sub {
  display: block;
  font-size: 21rpx;
  color: #64748B;
}

.pillar-action,
.section-more {
  font-size: 23rpx;
  font-weight: 700;
  color: #38BDF8;
}

.photo-city-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 14rpx;
}

.dark-subcard {
  padding: 16rpx;
  border-radius: 20rpx;
  background: rgba(6, 14, 27, 0.78);
  border: 1rpx solid rgba(56, 189, 248, 0.14);
}

.photo-city-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 10rpx;
}

.photo-city-name {
  font-size: 25rpx;
  font-weight: 700;
  color: #F8FAFC;
}

.photo-city-count {
  font-size: 21rpx;
  color: #67E8F9;
}

.thoughts-list,
.guide-list {
  display: flex;
  flex-direction: column;
  gap: 12rpx;
}

.thought-row__top,
.guide-card__top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10rpx;
  margin-bottom: 8rpx;
}

.thought-city-pill {
  display: inline-flex;
  align-items: center;
  gap: 8rpx;
  font-size: 24rpx;
  font-weight: 700;
  color: #F8FAFC;
}

.mini-cyan-dot {
  width: 10rpx;
  height: 10rpx;
  border-radius: 999rpx;
  background: #22D3EE;
}

.thought-row__date {
  font-size: 20rpx;
  color: #64748B;
}

.thought-row__body {
  font-size: 24rpx;
  color: #CBD5E1;
  line-height: 1.55;
}

.guide-title {
  font-size: 26rpx;
  font-weight: 700;
  color: #F8FAFC;
}

.guide-summary {
  display: block;
  font-size: 22rpx;
  color: #94A3B8;
  margin-bottom: 8rpx;
}

.guide-meta-row {
  display: flex;
  align-items: center;
  gap: 8rpx;
  font-size: 21rpx;
  color: #64748B;
}

.guide-status {
  margin-left: auto;
  color: #FBBF24;

  &.published {
    color: #34D399;
  }
}

.dark-empty {
  padding: 36rpx 20rpx;
  border-radius: 20rpx;
  background: rgba(6, 14, 27, 0.72);
  border: 1rpx dashed rgba(56, 189, 248, 0.24);
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 6rpx;
}

.dark-empty__title {
  font-size: 26rpx;
  font-weight: 700;
  color: #E2E8F0;
}

.dark-empty__desc {
  font-size: 22rpx;
  color: #38BDF8;
}

.weather-section {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
}

.h-scroll {
  width: 100%;
  white-space: nowrap;
}

.h-scroll-row {
  display: inline-flex;
  gap: 14rpx;
}

.weather-card {
  width: 300rpx;
  padding: 20rpx;
  border-radius: 24rpx;
  background: rgba(11, 22, 39, 0.9);
  border: 1rpx solid rgba(56, 189, 248, 0.18);
  display: inline-flex;
  flex-direction: column;
  gap: 10rpx;
  white-space: normal;

  &--wish {
    border-color: rgba(251, 191, 36, 0.5);
    background: linear-gradient(160deg, rgba(30, 26, 16, 0.92) 0%, rgba(11, 22, 39, 0.92) 100%);
  }
}

.weather-card__top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}

.weather-city {
  display: block;
  font-size: 28rpx;
  font-weight: 800;
  color: #F8FAFC;
}

.weather-province {
  display: block;
  font-size: 20rpx;
  color: #64748B;
}

.score-pill {
  padding: 4rpx 12rpx;
  border-radius: 999rpx;
  background: rgba(6, 182, 212, 0.2);
  color: #67E8F9;
  font-size: 21rpx;
  font-weight: 800;
}

.weather-main {
  display: flex;
  align-items: baseline;
  gap: 8rpx;
}

.weather-emoji {
  font-size: 32rpx;
}

.weather-temp {
  font-size: 34rpx;
  font-weight: 800;
  color: #38BDF8;
}

.weather-cond {
  font-size: 22rpx;
  color: #CBD5E1;
}

.weather-reason {
  font-size: 21rpx;
  color: #94A3B8;
  line-height: 1.45;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.weather-tags {
  display: flex;
  gap: 8rpx;
  flex-wrap: wrap;
}

.cyber-tag {
  padding: 4rpx 12rpx;
  border-radius: 999rpx;
  background: rgba(148, 163, 184, 0.14);
  color: #CBD5E1;
  font-size: 20rpx;

  &--cyan {
    background: rgba(6, 182, 212, 0.18);
    color: #67E8F9;
  }

  &--wish {
    background: rgba(251, 191, 36, 0.2);
    color: #FDE68A;
  }
}

.light-mask {
  background: rgba(2, 6, 23, 0.74);
  backdrop-filter: blur(8px);
}

.dark-modal-title {
  font-size: 30rpx;
  font-weight: 800;
  color: #F8FAFC;
}

.dark-modal-close {
  font-size: 30rpx;
  color: #94A3B8;
  padding: 4rpx 10rpx;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.dark-field-label {
  font-size: 23rpx;
  color: #94A3B8;
  font-weight: 600;
}

.two-col {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 14rpx;
}

.dark-chip {
  padding: 8rpx 18rpx;
  border-radius: 999rpx;
  background: rgba(15, 29, 49, 0.85);
  border: 1rpx solid rgba(56, 189, 248, 0.2);
  color: #CBD5E1;
  font-size: 22rpx;
  flex-shrink: 0;

  &.active {
    background: rgba(6, 182, 212, 0.28);
    border-color: #67E8F9;
    color: #ECFEFF;
  }
}

.dark-input,
.dark-textarea {
  width: 100%;
  padding: 16rpx 18rpx;
  border-radius: 16rpx;
  background: rgba(3, 9, 20, 0.85);
  border: 1rpx solid rgba(56, 189, 248, 0.22);
  color: #F8FAFC;
  font-size: 25rpx;
}

.dark-textarea {
  min-height: 150rpx;
}
</style>
