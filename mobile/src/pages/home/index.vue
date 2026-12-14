<template>
  <view class="home-dark-page">
    <!-- 顶部品牌导航栏（移除开发态健康检查，保留旅人高频动作） -->
    <view class="top-header">
      <view class="brand-left" @tap="goTab(ROUTES.PROFILE)">
        <view class="brand-avatar">
          <image
            :src="authStore.isLoggedIn && authStore.userInfo?.avatar_url ? authStore.userInfo.avatar_url : '/static/logo.png'"
            mode="aspectFill"
            class="brand-avatar__img"
          />
        </view>
        <view class="brand-info">
          <text class="brand-title">出发鸭</text>
          <text class="brand-subtitle">
            {{ authStore.isLoggedIn ? `${displayName} 的中国点亮星图` : '点亮山河足迹 · 珍藏每一场奔赴' }}
          </text>
        </view>
      </view>

      <view class="header-right">
        <view class="search-icon-pill" @tap="showSearchModal = true">
          <text>🔍</text>
        </view>
        <view v-if="authStore.isLoggedIn" class="quick-pill" @tap="go(ROUTES.IMPORT_PREVIEW)">
          <text>📷 导图</text>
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
            <text class="thought-row__body">“{{ item.note || item.thought_logs?.[0]?.content || '' }}”</text>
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
          <!-- 快速定位 + 搜索全国 370 城 -->
          <view class="light-quick-tools">
            <button
              class="cfy-btn-secondary locate-city-btn"
              :disabled="locatingCity"
              @tap="locateCurrentCityForLight"
            >
              {{ locatingCity ? '正在定位...' : '📍 定位当前城市' }}
            </button>
            <input
              v-model="citySearchKeyword"
              class="dark-input city-search-input"
              maxlength="30"
              placeholder="🔍 搜索全国 370 城（如：大理、景德镇）"
            />
          </view>

          <view v-if="matchedCitySearchResults.length > 0" class="form-field">
            <text class="dark-field-label">搜索匹配结果（点击直选）</text>
            <scroll-view scroll-x class="cfy-chip-scroll">
              <view class="cfy-chip-row">
                <view
                  v-for="cityItem in matchedCitySearchResults"
                  :key="`search-${cityItem.adcode}`"
                  class="dark-chip"
                  :class="{ active: lightForm.city === cityItem.name }"
                  @tap="pickSearchedCity(cityItem)"
                >
                  <text>{{ normalizeCityShortKey(cityItem.name) }} · {{ cityItem.province }}</text>
                </view>
              </view>
            </scroll-view>
          </view>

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
              <picker
                mode="selector"
                :range="ALL_CHINA_PROVINCES"
                :value="selectedProvinceIndex"
                @change="onLightProvinceChange"
              >
                <view class="dark-input selector-box">
                  <text class="selector-text" :class="{ placeholder: !lightForm.province }">
                    {{ lightForm.province || '点击选择省份' }}
                  </text>
                  <text class="selector-arrow">▾</text>
                </view>
              </picker>
            </view>
            <view class="form-field">
              <text class="dark-field-label">城市（市级）*</text>
              <picker
                mode="selector"
                :range="provinceCityPickerLabels"
                :value="selectedCityIndex"
                @change="onLightCityChange"
              >
                <view class="dark-input selector-box">
                  <text class="selector-text" :class="{ placeholder: !lightForm.city }">
                    {{ lightForm.city || '点击选择城市' }}
                  </text>
                  <text class="selector-arrow">▾</text>
                </view>
              </picker>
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

    <!-- 全局极速搜索弹窗 -->
    <GlobalSearchModal :visible="showSearchModal" @close="showSearchModal = false" />

    <!-- 应用内自动检测更新弹窗 -->
    <AppUpdateModal
      :visible="showUpdateModal"
      :release="latestRelease"
      :current-version="currentAppVersion"
      @close="showUpdateModal = false"
      @skip="handleSkipUpdate"
    />
  </view>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import {
  addWishlistCity,
  batchRegeoPoints,
  fetchGlobalFootprints,
  fetchGuides,
  fetchLatestAppRelease,
  fetchPhotoWallCities,
  fetchWeatherRecommendations,
  lightCityFootprint,
  removeWishlistCity,
  type AppReleaseInfo,
  type CityPhotoWallGroup,
  type FootprintMarker,
  type GuideSummaryItem,
  type ThoughtLogItem,
  type WeatherCityRecommendation,
} from '@/api'
import AppUpdateModal from '@/components/AppUpdateModal.vue'
import ChinaTechMap, { type UnlitCityTarget } from '@/components/ChinaTechMap.vue'
import CityMemoryDrawer from '@/components/CityMemoryDrawer.vue'
import FootprintPosterModal from '@/components/FootprintPosterModal.vue'
import GlobalSearchModal from '@/components/GlobalSearchModal.vue'
import type { PageViewStatus } from '@/components/PageState.vue'
import SmartPhoto from '@/components/SmartPhoto.vue'
import { useAuthStore } from '@/stores/auth'
import type { ChinaCityShape } from '@/utils/chinaCityShapes'
import {
  ALL_CHINA_PROVINCES,
  getCitiesInProvince,
  normalizeCityShortKey,
  resolvePreciseCoord,
  searchChinaCities,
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
import { createRequestSequencer } from '@/utils/debounce'
import { navigateTo, ROUTES, switchTab, type RoutePath } from '@/utils/router'
import {
  getInstalledAppVersion,
  getSkippedUpdateVersion,
  setSkippedUpdateVersion,
} from '@/utils/appUpdater'

let hasCheckedUpdateThisSession = false

const authStore = useAuthStore()
const dashSeq = createRequestSequencer()

const pageStatus = ref<PageViewStatus>('loading')
const errorMessage = ref('')
const authFailed = ref(false)

const activeContentTab = ref<'photos' | 'thoughts' | 'guides'>('photos')
const selectedYear = ref<number | null>(null)
const showPosterModal = ref(false)
const showSearchModal = ref(false)
const showUpdateModal = ref(false)
const latestRelease = ref<AppReleaseInfo | null>(null)
const currentAppVersion = ref('1.0.3')
const wishlistWorking = ref(false)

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
const locatingCity = ref(false)
const citySearchKeyword = ref('')
const lightForm = reactive({
  province: '湖南省',
  city: '长沙市',
  lng: 112.938814 as number | null,
  lat: 28.228209 as number | null,
  visited_date: getTodayDateString(),
  note: '',
})

const provinceCityOptions = computed(() => getCitiesInProvince(lightForm.province))
const provinceCityPickerLabels = computed(() =>
  provinceCityOptions.value.map((c) => c.name),
)
const selectedProvinceIndex = computed(() => {
  const idx = ALL_CHINA_PROVINCES.indexOf(lightForm.province)
  return idx >= 0 ? idx : 0
})
const selectedCityIndex = computed(() => {
  const idx = provinceCityOptions.value.findIndex((c) => c.name === lightForm.city)
  return idx >= 0 ? idx : 0
})
const matchedCitySearchResults = computed(() => searchChinaCities(citySearchKeyword.value, 10))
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
  const token = dashSeq.next()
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
      if (!dashSeq.isLatest(token)) return
      recommendedCities.value = recRes.recommended_cities
    } catch {
      if (!dashSeq.isLatest(token)) return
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
  if (!dashSeq.isLatest(token)) return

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
  if (wishlistWorking.value) return
  const city = target.isProvinceFallback ? '' : target.city
  if (!city) {
    uni.showToast({ title: '请先在探索页选择具体城市加入心愿单', icon: 'none' })
    return
  }
  wishlistWorking.value = true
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
  } finally {
    wishlistWorking.value = false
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
  if (wishlistWorking.value) return
  wishlistWorking.value = true
  try {
    await removeWishlistCity(marker.footprint_id)
    uni.showToast({ title: '已移出心愿单', icon: 'none' })
    await loadDashboard()
  } catch {
    // 统一错误提示
  } finally {
    wishlistWorking.value = false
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
  citySearchKeyword.value = ''
  if (!lightForm.city) {
    const cities = getCitiesInProvince(lightForm.province)
    if (cities.length > 0) pickProvinceCity(cities[0])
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

function pickSearchedCity(cityItem: ChinaCityShape): void {
  pickProvinceCity(cityItem)
  citySearchKeyword.value = ''
}

function onLightProvinceChange(event: { detail: { value: number | string } }): void {
  const idx = Number(event.detail.value)
  const province = ALL_CHINA_PROVINCES[idx]
  if (!province) return
  lightForm.province = province
  const cities = getCitiesInProvince(province)
  if (cities.length > 0) {
    pickProvinceCity(cities[0])
  } else {
    lightForm.city = ''
    lightForm.lng = null
    lightForm.lat = null
  }
}

function onLightCityChange(event: { detail: { value: number | string } }): void {
  const idx = Number(event.detail.value)
  const cityItem = provinceCityOptions.value[idx]
  if (cityItem) {
    pickProvinceCity(cityItem)
  }
}

async function locateCurrentCityForLight(): Promise<void> {
  if (locatingCity.value) return
  locatingCity.value = true
  try {
    const coord = await new Promise<{ lng: number; lat: number; type: 'gcj02' | 'wgs84' }>(
      (resolve, reject) => {
        uni.getLocation({
          type: 'gcj02',
          success: (res) => resolve({ lng: res.longitude, lat: res.latitude, type: 'gcj02' }),
          fail: () => {
            if (typeof navigator !== 'undefined' && navigator.geolocation) {
              navigator.geolocation.getCurrentPosition(
                (pos) =>
                  resolve({
                    lng: pos.coords.longitude,
                    lat: pos.coords.latitude,
                    type: 'wgs84',
                  }),
                (err) => reject(err),
                { enableHighAccuracy: false, timeout: 8000 },
              )
            } else {
              reject(new Error('无法获取当前位置，请检查定位权限'))
            }
          },
        })
      },
    )

    const regeo = await batchRegeoPoints([
      {
        client_id: 'light_gps',
        lng: coord.lng,
        lat: coord.lat,
        coord_type: coord.type,
      },
    ])
    const item = regeo.items?.[0]
    if (!item || !item.city) {
      throw new Error('未能识别当前所在城市，请手动选择')
    }
    lightForm.province = item.province || lightForm.province
    lightForm.city = item.city
    const resolved = resolvePreciseCoord(lightForm.province, lightForm.city)
    lightForm.lng = resolved?.lng ?? item.lng
    lightForm.lat = resolved?.lat ?? item.lat
    lightForm.visited_date = getTodayDateString()
    uni.showToast({ title: `已定位：${normalizeCityShortKey(item.city)}`, icon: 'success' })
  } catch (err) {
    uni.showToast({
      title: extractErrorMessage(err, '定位失败，请检查定位权限或手动选城'),
      icon: 'none',
    })
  } finally {
    locatingCity.value = false
  }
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
  const needsAuth =
    path === ROUTES.IMPORT_PREVIEW ||
    path === ROUTES.PHOTO_WALL ||
    path === ROUTES.QUICK_RECORD ||
    path === ROUTES.GUIDES
  navigateTo(path, { requireAuth: needsAuth })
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

async function autoCheckAppUpdate(): Promise<void> {
  if (hasCheckedUpdateThisSession) return
  hasCheckedUpdateThisSession = true
  try {
    const ver = await getInstalledAppVersion()
    currentAppVersion.value = ver.versionName
    const info = await fetchLatestAppRelease(ver.versionName)
    if (info.has_update && info.tag_name !== getSkippedUpdateVersion()) {
      latestRelease.value = info
      showUpdateModal.value = true
    }
  } catch {
    // 静默忽略启动检测异常，避免打扰旅人正常看图
  }
}

function handleSkipUpdate(tagName: string): void {
  setSkippedUpdateVersion(tagName)
}

onShow(() => {
  void loadDashboard()
  void autoCheckAppUpdate()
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
  background: var(--cfy-bg-page);
  color: $cfy-text-primary;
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
  overflow: hidden;
  flex-shrink: 0;
}

.brand-avatar__img {
  width: 100%;
  height: 100%;
  display: block;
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
  color: $cfy-text-primary;
}

.brand-subtitle {
  font-size: 21rpx;
  color: $cfy-text-secondary;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10rpx;
  flex-shrink: 0;
}

.search-icon-pill {
  width: 60rpx;
  height: 58rpx;
  border-radius: 999rpx;
  background: $cfy-bg-card;
  border: 1rpx solid $cfy-border;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26rpx;
}

.quick-pill,
.login-pill {
  padding: 10rpx 20rpx;
  border-radius: 999rpx;
  font-size: 22rpx;
  font-weight: 700;
  white-space: nowrap;
}

.quick-pill {
  background: $cfy-primary-soft;
  border: 1rpx solid $cfy-border;
  color: $cfy-primary;
}

.login-pill {
  background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
  color: #FFFFFF;
}

.wish-alert-banner {
  padding: 18rpx 22rpx;
  border-radius: 22rpx;
  background: $cfy-warm-soft;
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
  color: $cfy-warning;
}

.wish-alert__title {
  font-size: 24rpx;
  color: $cfy-text-primary;
  line-height: 1.45;
}

.wish-alert__go {
  font-size: 23rpx;
  font-weight: 800;
  color: $cfy-warning;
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
  background: $cfy-bg-card;
  border: 1rpx solid $cfy-border;
  box-shadow: $cfy-shadow-card;
  display: flex;
  flex-direction: column;
  gap: 4rpx;

  &--accent {
    background: $cfy-primary-soft;
    border-color: rgba(56, 189, 248, 0.42);
  }
}

.highlight-card__tag {
  font-size: 20rpx;
  color: $cfy-text-secondary;
}

.highlight-card__num {
  font-size: 32rpx;
  font-weight: 800;
  color: $cfy-primary;
  font-variant-numeric: tabular-nums;
}

.highlight-card__unit {
  font-size: 19rpx;
  color: $cfy-text-secondary;
  margin-left: 2rpx;
}

.highlight-card__sub {
  font-size: 19rpx;
  color: $cfy-text-muted;
}

.auth-banner,
.error-banner {
  padding: 20rpx 22rpx;
  border-radius: 24rpx;
  background: $cfy-bg-card;
  border: 1rpx solid $cfy-border;
  box-shadow: $cfy-shadow-card;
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
  color: $cfy-text-primary;
}

.auth-banner__desc,
.error-banner__text {
  font-size: 22rpx;
  color: $cfy-text-secondary;
}

.auth-banner__btn,
.error-banner__link {
  font-size: 24rpx;
  font-weight: 800;
  color: $cfy-primary;
}

.error-banner__ops {
  display: flex;
  gap: 16rpx;
}

.pillar-panel {
  padding: 22rpx;
  border-radius: 28rpx;
  background: $cfy-bg-card;
  border: 1rpx solid $cfy-border;
  box-shadow: $cfy-shadow-card;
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
  background: $cfy-bg-muted;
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
  color: $cfy-text-secondary;

  &.active {
    background: linear-gradient(135deg, rgba(6, 182, 212, 0.2) 0%, rgba(37, 99, 235, 0.24) 100%);
    border: 1rpx solid rgba(56, 189, 248, 0.45);
    color: $cfy-primary;
    font-weight: 700;
  }
}

.pillar-tab__badge {
  font-size: 19rpx;
  padding: 2rpx 10rpx;
  border-radius: 999rpx;
  background: $cfy-primary-soft;
  color: $cfy-primary;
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
  color: $cfy-text-primary;
}

.pillar-sub,
.section-sub {
  display: block;
  font-size: 21rpx;
  color: $cfy-text-muted;
}

.pillar-action,
.section-more {
  font-size: 23rpx;
  font-weight: 700;
  color: $cfy-primary;
}

.photo-city-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 14rpx;
}

.dark-subcard {
  padding: 16rpx;
  border-radius: 20rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border-subtle;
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
  color: $cfy-text-primary;
}

.photo-city-count {
  font-size: 21rpx;
  color: $cfy-primary;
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
  color: $cfy-text-primary;
}

.mini-cyan-dot {
  width: 10rpx;
  height: 10rpx;
  border-radius: 999rpx;
  background: $cfy-accent;
}

.thought-row__date {
  font-size: 20rpx;
  color: $cfy-text-muted;
}

.thought-row__body {
  font-size: 24rpx;
  color: $cfy-text-secondary;
  line-height: 1.55;
}

.guide-title {
  font-size: 26rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.guide-summary {
  display: block;
  font-size: 22rpx;
  color: $cfy-text-secondary;
  margin-bottom: 8rpx;
}

.guide-meta-row {
  display: flex;
  align-items: center;
  gap: 8rpx;
  font-size: 21rpx;
  color: $cfy-text-muted;
}

.guide-status {
  margin-left: auto;
  color: $cfy-warning;

  &.published {
    color: $cfy-success;
  }
}

.dark-empty {
  padding: 36rpx 20rpx;
  border-radius: 20rpx;
  background: $cfy-bg-muted;
  border: 1rpx dashed $cfy-border;
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 6rpx;
}

.dark-empty__title {
  font-size: 26rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.dark-empty__desc {
  font-size: 22rpx;
  color: $cfy-primary;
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
  background: $cfy-bg-card;
  border: 1rpx solid $cfy-border;
  box-shadow: $cfy-shadow-card;
  display: inline-flex;
  flex-direction: column;
  gap: 10rpx;
  white-space: normal;

  &--wish {
    border-color: rgba(251, 191, 36, 0.55);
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
  color: $cfy-text-primary;
}

.weather-province {
  display: block;
  font-size: 20rpx;
  color: $cfy-text-muted;
}

.score-pill {
  padding: 4rpx 12rpx;
  border-radius: 999rpx;
  background: $cfy-primary-soft;
  color: $cfy-primary;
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
  color: $cfy-primary;
}

.weather-cond {
  font-size: 22rpx;
  color: $cfy-text-secondary;
}

.weather-reason {
  font-size: 21rpx;
  color: $cfy-text-secondary;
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
  background: $cfy-bg-muted;
  color: $cfy-text-secondary;
  font-size: 20rpx;

  &--cyan {
    background: $cfy-primary-soft;
    color: $cfy-primary;
  }

  &--wish {
    background: $cfy-warm-soft;
    color: $cfy-warning;
  }
}

.light-mask {
  background: rgba(2, 6, 23, 0.74);
  backdrop-filter: blur(8px);
}

.dark-modal-title {
  font-size: 30rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.dark-modal-close {
  font-size: 30rpx;
  color: $cfy-text-secondary;
  padding: 4rpx 10rpx;
}

.light-quick-tools {
  display: flex;
  flex-direction: column;
  gap: 12rpx;
}

.locate-city-btn {
  width: 100%;
  height: 74rpx;
  min-height: 74rpx;
  font-size: 24rpx;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.dark-field-label {
  font-size: 23rpx;
  color: $cfy-text-secondary;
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
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
  color: $cfy-text-secondary;
  font-size: 22rpx;
  flex-shrink: 0;

  &.active {
    background: $cfy-primary-soft;
    border-color: $cfy-primary;
    color: $cfy-primary;
    font-weight: 700;
  }
}

.dark-input,
.dark-textarea {
  width: 100%;
  border-radius: 16rpx;
  background: $cfy-bg-input;
  border: 1.5rpx solid $cfy-border;
  color: $cfy-text-primary;
  font-size: 25rpx;
}

.dark-input {
  height: 82rpx;
  min-height: 82rpx;
  padding: 0 20rpx;
  display: flex;
  align-items: center;
}

.selector-box,
.date-picker-val {
  justify-content: space-between;
  gap: 8rpx;
}

.selector-text {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: $cfy-text-primary;

  &.placeholder {
    color: $cfy-text-muted;
  }
}

.selector-arrow {
  font-size: 22rpx;
  color: $cfy-primary;
  flex-shrink: 0;
}

.dark-textarea {
  min-height: 150rpx;
  padding: 16rpx 18rpx;
  line-height: 1.55;
}
</style>
