<template>
  <view class="cfy-page cfy-page--tabbar profile-page">
    <!-- 出发鸭 IP 旅人主卡 -->
    <view class="user-hero">
      <view class="user-row">
        <view class="avatar-circle" @tap="handleAvatarTap">
          <image
            :src="authStore.isLoggedIn && authStore.userInfo?.avatar_url ? authStore.userInfo.avatar_url : '/static/logo.png'"
            mode="aspectFill"
            class="avatar-img"
          />
          <view v-if="authStore.isLoggedIn" class="avatar-badge">
            <text class="avatar-badge__text">{{ uploadingAvatar ? '...' : '📷' }}</text>
          </view>
        </view>
        <view class="user-meta">
          <view class="name-line">
            <text class="user-name">
              {{ authStore.isLoggedIn ? displayName : '未登录旅人' }}
            </text>
            <text v-if="authStore.isLoggedIn" class="edit-name-pill" @tap="openNicknameModal">
              ✎ 改昵称
            </text>
            <text v-if="authStore.isLoggedIn && travelerRank" class="rank-pill">
              {{ travelerRank }}
            </text>
          </view>
          <text class="user-account">
            {{
              authStore.isLoggedIn
                ? `账号：${maskedAccount} · 点击头像可更换照片`
                : '登录以点亮中国星图与解锁旅行勋章'
            }}
          </text>
        </view>
      </view>
    </view>

    <!-- 四态数据内容区 -->
    <PageState
      :status="pageStatus"
      loading-text="正在汇总个人旅行成就..."
      :skeleton-count="2"
      empty-icon="🐥"
      empty-title="登录出发鸭账号"
      empty-desc="登录后可在多设备同步中国点亮星图、旅行成就勋章、照片墙与语音攻略。"
      empty-action-text="前往登录 / 注册"
      error-title="个人数据同步失败"
      :error-message="errorMessage"
      :show-auth-action="authFailed"
      @retry="loadProfileStats"
      @action="goAuth"
    >
      <view class="profile-sections">
        <!-- 旅途数据总览 -->
        <view class="cfy-card stats-card">
          <view class="card-head-row">
            <text class="card-title">我的山河足迹</text>
            <text class="poster-link" @tap="showPosterModal = true">🖼 生成足迹海报 ›</text>
          </view>
          <view class="stats-grid">
            <view class="stat-item" @tap="goTab(ROUTES.HOME)">
              <text class="stat-num">{{ stats.provinceCount }}</text>
              <text class="stat-label">点亮省份</text>
            </view>
            <view class="stat-item" @tap="goTab(ROUTES.HOME)">
              <text class="stat-num">{{ stats.cityCount }}</text>
              <text class="stat-label">点亮城市</text>
            </view>
            <view class="stat-item" @tap="go(ROUTES.PHOTO_WALL)">
              <text class="stat-num">{{ stats.photoCount }}</text>
              <text class="stat-label">照片大片</text>
            </view>
            <view class="stat-item" @tap="go(ROUTES.GUIDES)">
              <text class="stat-num">{{ stats.guideCount }}</text>
              <text class="stat-label">旅行攻略</text>
            </view>
          </view>
        </view>

        <!-- 🧭 山河四极 · 旅人经纬档案（自动由已点亮城市实时计算） -->
        <view v-if="travelExtremes" class="cfy-card extremes-card">
          <view class="card-head-row">
            <text class="card-title">🧭 山河四极 · 经纬档案</text>
            <text v-if="travelExtremes.maxSpanKm > 0" class="cfy-tag cfy-tag--accent">
              最远跨度 {{ travelExtremes.maxSpanKm }} km
            </text>
          </view>
          <view class="extremes-grid">
            <view class="extreme-cell">
              <text class="extreme-dir">⬆ 最北抵达</text>
              <text class="extreme-city">{{ travelExtremes.north.name }}</text>
              <text class="extreme-coord">{{ travelExtremes.north.lat.toFixed(1) }}°N</text>
            </view>
            <view class="extreme-cell">
              <text class="extreme-dir">⬇ 最南抵达</text>
              <text class="extreme-city">{{ travelExtremes.south.name }}</text>
              <text class="extreme-coord">{{ travelExtremes.south.lat.toFixed(1) }}°N</text>
            </view>
            <view class="extreme-cell">
              <text class="extreme-dir">⬅ 最西抵达</text>
              <text class="extreme-city">{{ travelExtremes.west.name }}</text>
              <text class="extreme-coord">{{ travelExtremes.west.lng.toFixed(1) }}°E</text>
            </view>
            <view class="extreme-cell">
              <text class="extreme-dir">➡ 最东抵达</text>
              <text class="extreme-city">{{ travelExtremes.east.name }}</text>
              <text class="extreme-coord">{{ travelExtremes.east.lng.toFixed(1) }}°E</text>
            </view>
          </view>
          <view v-if="travelExtremes.mostVisited" class="revisit-strip">
            <text class="revisit-strip__lbl">💛 最爱重游之城</text>
            <text class="revisit-strip__val">
              {{ travelExtremes.mostVisited.name }}（已打卡 {{ travelExtremes.mostVisited.visits }} 次）
            </text>
          </view>
        </view>

        <!-- 🏆 出发鸭旅行成就勋章墙（10 枚趣味徽章） -->
        <view class="cfy-card badge-card">
          <view class="card-head-row">
            <text class="card-title">🏆 旅行成就勋章墙</text>
            <text class="badge-counter">已解锁 {{ unlockedBadgeCount }} / {{ achievements.length }}</text>
          </view>

          <view class="badge-grid">
            <view
              v-for="item in achievements"
              :key="item.code"
              class="badge-item"
              :class="{ unlocked: item.unlocked, [`tier-${item.tier}`]: item.unlocked }"
              @tap="showBadgeInfo(item)"
            >
              <text class="badge-icon">{{ item.icon }}</text>
              <text class="badge-name">{{ item.title }}</text>
              <text class="badge-progress">
                {{ item.unlocked ? '已解锁' : `${item.progress_current}/${item.progress_target}` }}
              </text>
            </view>
          </view>
        </view>
      </view>
    </PageState>

    <!-- 个性化体验与主题切换（未登录态亦可随时切换主题、离线打包、检查更新与配置后端地址） -->
    <view class="cfy-card menu-card">
      <text class="card-title">个性与偏好</text>
      <view class="menu-row" @tap="themeStore.toggleTheme()">
        <text class="menu-label">🎨 外观主题模式</text>
        <text class="cfy-tag cfy-tag--accent">
          {{ themeStore.isLight ? '☀ 日光手账' : '🌌 深空星图' }}
        </text>
      </view>
      <view class="menu-row" @tap="showPackingModal = true">
        <text class="menu-label">🎒 行前打包清单（离线可用）</text>
        <text class="menu-val">核对行李物品 ›</text>
      </view>
      <view v-if="authStore.isLoggedIn" class="menu-row" @tap="go(ROUTES.IMPORT_PREVIEW)">
        <text class="menu-label">📷 EXIF 批量智能导图</text>
        <text class="menu-val">一键整理相册 ›</text>
      </view>
      <view v-if="authStore.isLoggedIn" class="menu-row" @tap="go(ROUTES.QUICK_RECORD)">
        <text class="menu-label">💭 旅途感想时间轴</text>
        <text class="menu-val">查看全部心迹 ›</text>
      </view>
      <view class="menu-row" @tap="checkAppUpdate">
        <text class="menu-label">🚀 检查应用更新</text>
        <text
          class="cfy-tag"
          :class="latestRelease?.has_update ? 'cfy-tag--warning' : 'cfy-tag--muted'"
        >
          {{
            checkingUpdate
              ? '检测中...'
              : latestRelease?.has_update
                ? `发现新版 ${latestRelease.tag_name}`
                : `当前 v${currentAppVersion}`
          }}
        </text>
      </view>
    </view>

    <!-- 折叠式系统与开发者诊断区（登录前后均可修改后端服务地址） -->
    <view class="cfy-card menu-card">
      <view class="card-head-row" @tap="showSystemDiag = !showSystemDiag">
        <text class="card-title">⚙ 系统与同步设置</text>
        <text class="menu-val">{{ showSystemDiag ? '收起 ▴' : '展开 ▾' }}</text>
      </view>

      <template v-if="showSystemDiag">
        <view class="menu-row server-edit-block">
          <view class="server-edit-head">
            <text class="menu-label">后端服务地址</text>
            <text class="server-reset-link" @tap="resetServerUrl">恢复默认</text>
          </view>
          <text class="server-url-preview">{{ activeApiBaseUrl }}</text>
          <view class="server-edit-row">
            <input
              v-model="serverOriginInput"
              class="cfy-input server-edit-input"
              placeholder="http://192.168.x.x:8000"
            />
            <text class="server-save-pill" @tap="saveServerUrl">保存</text>
          </view>
        </view>
        <view class="menu-row">
          <text class="menu-label">上传队列状态</text>
          <text class="menu-val">
            待传 {{ uploadQueueStore.pendingCount }} · 失败 {{ uploadQueueStore.failedCount }}
          </text>
        </view>
        <view class="menu-row" @tap="checkBackend">
          <text class="menu-label">云端服务连通状态</text>
          <text
            class="cfy-tag"
            :class="health?.status === 'ok' ? 'cfy-tag--success' : 'cfy-tag--warning'"
          >
            {{ healthLabel }}
          </text>
        </view>
        <view class="menu-row" @tap="clearCache">
          <text class="menu-label">清理本地非登录缓存</text>
          <text class="menu-val">一键清理 ›</text>
        </view>
      </template>
    </view>

    <!-- 底部退出登录操作区 -->
    <button
      v-if="authStore.isLoggedIn"
      class="cfy-btn-danger logout-btn"
      :loading="loggingOut"
      :disabled="loggingOut"
      @tap="confirmLogout"
    >
      {{ loggingOut ? '正在退出...' : '退出当前账号' }}
    </button>

    <!-- 星图海报弹窗 -->
    <FootprintPosterModal
      :visible="showPosterModal"
      :nickname="displayName"
      :rank-title="travelerRank"
      :province-count="stats.provinceCount"
      :city-count="stats.cityCount"
      :photo-count="stats.photoCount"
      :markers="markers"
      :wishlist-markers="wishlistMarkers"
      @close="showPosterModal = false"
    />

    <!-- 行前打包清单弹窗 -->
    <PackingChecklistModal :visible="showPackingModal" @close="showPackingModal = false" />

    <!-- 应用内更新弹窗 -->
    <AppUpdateModal
      :visible="showUpdateModal"
      :release="latestRelease"
      :current-version="currentAppVersion"
      @close="showUpdateModal = false"
      @skip="handleSkipUpdate"
    />

    <!-- 修改昵称弹窗 -->
    <view v-if="showNicknameModal" class="cfy-modal-mask" @tap="closeNicknameModal">
      <view class="cfy-modal-sheet cfy-modal-sheet--sticky" @tap.stop>
        <view class="cfy-modal-header">
          <text class="cfy-modal-title">✎ 修改旅人昵称</text>
          <text class="cfy-modal-close" @tap="closeNicknameModal">✕</text>
        </view>
        <view class="cfy-modal-body">
          <text class="menu-val">支持 1~50 个字符，将展示在你的足迹星图与海报中</text>
          <input
            v-model="nicknameInput"
            class="cfy-input"
            maxlength="50"
            placeholder="请输入新昵称..."
          />
        </view>
        <view class="cfy-modal-footer">
          <button
            class="cfy-btn-ghost cfy-modal-footer__cancel"
            :disabled="savingNickname"
            @tap="closeNicknameModal"
          >
            取消
          </button>
          <button
            class="cfy-btn-primary cfy-modal-footer__confirm"
            :loading="savingNickname"
            :disabled="savingNickname"
            @tap="submitNickname"
          >
            {{ savingNickname ? '保存中...' : '保存昵称' }}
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
  fetchBackendHealth,
  fetchCurrentUser,
  fetchGlobalFootprints,
  fetchGuides,
  fetchLatestAppRelease,
  fetchPhotoWallCities,
  fetchTravelAchievements,
  logoutSession,
  requestMediaPresign,
  updateUserProfile,
  uploadVariantToPresignedUrl,
  type AppReleaseInfo,
  type FootprintMarker,
  type HealthData,
  type TravelAchievementItem,
} from '@/api'
import AppUpdateModal from '@/components/AppUpdateModal.vue'
import FootprintPosterModal from '@/components/FootprintPosterModal.vue'
import PackingChecklistModal from '@/components/PackingChecklistModal.vue'
import PageState, { type PageViewStatus } from '@/components/PageState.vue'
import {
  ACCESS_TOKEN_KEY,
  REFRESH_TOKEN_KEY,
  USER_INFO_KEY,
  useAuthStore,
} from '@/stores/auth'
import { useThemeStore } from '@/stores/theme'
import { useUploadQueueStore } from '@/stores/uploadQueue'
import { normalizeCityShortKey } from '@/utils/chinaLocations'
import { prepareImageVariant, validateSelectedImage, type SelectedImageFileLike } from '@/utils/compress'
import { extractErrorMessage, isAuthError } from '@/utils/constants'
import { navigateTo, ROUTES, switchTab, type RoutePath } from '@/utils/router'
import { getInstalledAppVersion, setSkippedUpdateVersion } from '@/utils/appUpdater'
import {
  getApiBaseUrl,
  getCustomServerOrigin,
  SERVER_ORIGIN_STORAGE_KEY,
  setCustomServerOrigin,
} from '@/utils/serverConfig'

const authStore = useAuthStore()
const themeStore = useThemeStore()
const uploadQueueStore = useUploadQueueStore()

const pageStatus = ref<PageViewStatus>('loading')
const errorMessage = ref('')
const authFailed = ref(false)
const loggingOut = ref(false)
const checkingBackend = ref(false)
const showSystemDiag = ref(false)
const showPosterModal = ref(false)
const showPackingModal = ref(false)
const showUpdateModal = ref(false)
const checkingUpdate = ref(false)
const latestRelease = ref<AppReleaseInfo | null>(null)
const currentAppVersion = ref('1.0.3')
const showNicknameModal = ref(false)
const nicknameInput = ref('')
const savingNickname = ref(false)
const uploadingAvatar = ref(false)
const health = ref<HealthData | null>(null)
const healthErr = ref('')
const serverOriginInput = ref(getCustomServerOrigin())
const activeApiBaseUrl = ref(getApiBaseUrl())

const achievements = ref<TravelAchievementItem[]>([])
const travelerRank = ref('')
const markers = ref<FootprintMarker[]>([])
const wishlistMarkers = ref<FootprintMarker[]>([])

const stats = reactive({
  provinceCount: 0,
  cityCount: 0,
  photoCityCount: 0,
  photoCount: 0,
  guideCount: 0,
})

const displayName = computed(() => authStore.userInfo?.nickname || authStore.userInfo?.account || '出发鸭旅人')
const unlockedBadgeCount = computed(() => achievements.value.filter((a) => a.unlocked).length)

function haversineKm(lng1: number, lat1: number, lng2: number, lat2: number): number {
  const toRad = (deg: number) => (deg * Math.PI) / 180
  const dLat = toRad(lat2 - lat1)
  const dLng = toRad(lng2 - lng1)
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2
  return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a))
}

const travelExtremes = computed(() => {
  const list = markers.value
  if (list.length === 0) return null
  let north = list[0]
  let south = list[0]
  let west = list[0]
  let east = list[0]
  let mostVisited = list[0]
  for (const m of list) {
    if (m.lat > north.lat) north = m
    if (m.lat < south.lat) south = m
    if (m.lng < west.lng) west = m
    if (m.lng > east.lng) east = m
    if (m.visit_count > mostVisited.visit_count) mostVisited = m
  }
  let maxSpanKm = 0
  if (list.length >= 2) {
    for (let i = 0; i < list.length; i += 1) {
      for (let j = i + 1; j < list.length; j += 1) {
        const d = haversineKm(list[i].lng, list[i].lat, list[j].lng, list[j].lat)
        if (d > maxSpanKm) maxSpanKm = d
      }
    }
  }
  return {
    north: { name: normalizeCityShortKey(north.city), lat: north.lat },
    south: { name: normalizeCityShortKey(south.city), lat: south.lat },
    west: { name: normalizeCityShortKey(west.city), lng: west.lng },
    east: { name: normalizeCityShortKey(east.city), lng: east.lng },
    maxSpanKm: Math.round(maxSpanKm),
    mostVisited:
      mostVisited.visit_count >= 2
        ? { name: normalizeCityShortKey(mostVisited.city), visits: mostVisited.visit_count }
        : null,
  }
})

const maskedAccount = computed(() => {
  const acc = authStore.userInfo?.account || ''
  if (acc.length <= 4) return acc
  return `${acc.slice(0, 2)}****${acc.slice(-2)}`
})

const healthLabel = computed(() => {
  if (healthErr.value) return '未连接（点此重试）'
  if (!health.value) return '点击检测'
  return health.value.status === 'ok'
    ? `正常 v${health.value.version}`
    : `部分降级 v${health.value.version}`
})

function resetStats(): void {
  stats.provinceCount = 0
  stats.cityCount = 0
  stats.photoCityCount = 0
  stats.photoCount = 0
  stats.guideCount = 0
  achievements.value = []
  travelerRank.value = ''
  markers.value = []
  wishlistMarkers.value = []
}

async function checkBackend(): Promise<void> {
  if (checkingBackend.value) return
  checkingBackend.value = true
  healthErr.value = ''
  try {
    health.value = await fetchBackendHealth()
  } catch (err) {
    health.value = null
    healthErr.value = extractErrorMessage(err, '离线')
  } finally {
    checkingBackend.value = false
  }
}

async function loadProfileStats(): Promise<void> {
  if (!authStore.isLoggedIn) {
    resetStats()
    authFailed.value = false
    errorMessage.value = ''
    pageStatus.value = 'empty'
    return
  }

  pageStatus.value = 'loading'
  errorMessage.value = ''
  authFailed.value = false

  const [globalSettled, photoSettled, guidesSettled, achSettled, meSettled] = await Promise.allSettled([
    fetchGlobalFootprints(undefined, { showErrorToast: false }),
    fetchPhotoWallCities(undefined, { showErrorToast: false }),
    fetchGuides({ page: 1, page_size: 1 }, { showErrorToast: false }),
    fetchTravelAchievements({ showErrorToast: false }),
    fetchCurrentUser({ showErrorToast: false }),
  ])

  if (meSettled.status === 'fulfilled') {
    authStore.setUserInfo(meSettled.value)
  }

  let successCount = 0
  let firstError: unknown = null

  if (globalSettled.status === 'fulfilled') {
    successCount += 1
    stats.provinceCount = globalSettled.value.summary.province_count
    stats.cityCount = globalSettled.value.summary.city_count
    markers.value = globalSettled.value.markers
    wishlistMarkers.value = globalSettled.value.wishlist_markers || []
  } else {
    firstError ??= globalSettled.reason
  }

  if (photoSettled.status === 'fulfilled') {
    successCount += 1
    stats.photoCityCount = photoSettled.value.total_cities
    stats.photoCount = photoSettled.value.total_photos
  } else {
    firstError ??= photoSettled.reason
  }

  if (guidesSettled.status === 'fulfilled') {
    successCount += 1
    stats.guideCount = guidesSettled.value.total
  } else {
    firstError ??= guidesSettled.reason
  }

  if (achSettled.status === 'fulfilled') {
    successCount += 1
    achievements.value = achSettled.value.achievements
    travelerRank.value = achSettled.value.traveler_rank
  } else {
    firstError ??= achSettled.reason
  }

  if (successCount === 0) {
    authFailed.value = isAuthError(firstError)
    errorMessage.value = extractErrorMessage(firstError, '个人数据拉取失败')
    pageStatus.value = 'error'
    return
  }

  pageStatus.value = 'ready'
}

function showBadgeInfo(item: TravelAchievementItem): void {
  uni.showModal({
    title: `${item.icon} ${item.title}`,
    content: `${item.description}\n当前进度：${item.progress_current}/${item.progress_target}${item.unlocked ? '（已解锁 ✨）' : '（继续出发点亮！）'}`,
    showCancel: false,
  })
}

function handleAvatarTap(): void {
  if (!authStore.isLoggedIn) {
    goAuth()
    return
  }
  void handleChangeAvatar()
}

async function handleChangeAvatar(): Promise<void> {
  if (uploadingAvatar.value) return
  let loadingShown = false
  try {
    const chooseRes = await new Promise<UniApp.ChooseImageSuccessCallbackResult>((resolve, reject) => {
      uni.chooseImage({
        count: 1,
        sizeType: ['compressed'],
        sourceType: ['album', 'camera'],
        success: resolve,
        fail: reject,
      })
    })
    const filePath = chooseRes.tempFilePaths?.[0] || ''
    if (!filePath) return
    const tempFile = (Array.isArray(chooseRes.tempFiles) ? chooseRes.tempFiles[0] : undefined) as
      | SelectedImageFileLike
      | undefined
    const validated = validateSelectedImage(filePath, tempFile)
    if (!validated.ok) {
      uni.showToast({ title: validated.message, icon: 'none' })
      return
    }

    uploadingAvatar.value = true
    uni.showLoading({ title: '上传头像中...', mask: true })
    loadingShown = true
    const variant = await prepareImageVariant(validated.meta, { maxEdge: 640, quality: 85 })
    const presignRes = await requestMediaPresign({
      scene: 'avatar',
      files: [
        {
          client_asset_id: 'avatar_1',
          mime_type: variant.mimeType,
          file_size: variant.fileSize,
          need_thumb: false,
        },
      ],
    })
    const item = presignRes.items?.[0]
    if (!item) {
      throw new Error('未能获取头像上传地址')
    }
    await uploadVariantToPresignedUrl(item.upload_url, variant)
    const updatedUser = await updateUserProfile({ avatar_key: item.object_key })
    authStore.setUserInfo(updatedUser)
    if (loadingShown) {
      uni.hideLoading()
      loadingShown = false
    }
    uni.showToast({ title: '头像已更新', icon: 'success' })
  } catch (err) {
    if (loadingShown) {
      uni.hideLoading()
      loadingShown = false
    }
    const msg =
      err && typeof err === 'object' && 'errMsg' in err
        ? String((err as { errMsg?: unknown }).errMsg ?? '')
        : ''
    if (!msg.toLowerCase().includes('cancel')) {
      uni.showToast({
        title: extractErrorMessage(err, '头像上传失败，请重试'),
        icon: 'none',
      })
    }
  } finally {
    uploadingAvatar.value = false
    if (loadingShown) uni.hideLoading()
  }
}

function openNicknameModal(): void {
  if (!authStore.isLoggedIn) return
  nicknameInput.value = authStore.userInfo?.nickname || ''
  showNicknameModal.value = true
}

function closeNicknameModal(): void {
  if (savingNickname.value) return
  showNicknameModal.value = false
}

async function submitNickname(): Promise<void> {
  if (savingNickname.value) return
  const trimmed = nicknameInput.value.trim()
  if (!trimmed) {
    uni.showToast({ title: '请输入有效的昵称', icon: 'none' })
    return
  }
  savingNickname.value = true
  try {
    const updatedUser = await updateUserProfile({ nickname: trimmed })
    authStore.setUserInfo(updatedUser)
    showNicknameModal.value = false
    uni.showToast({ title: '昵称已更新', icon: 'success' })
  } catch (err) {
    uni.showToast({ title: extractErrorMessage(err, '昵称更新失败'), icon: 'none' })
  } finally {
    savingNickname.value = false
  }
}

function clearCache(): void {
  const protectedKeys = new Set<string>([
    ACCESS_TOKEN_KEY,
    REFRESH_TOKEN_KEY,
    USER_INFO_KEY,
    'chufaya_theme_mode',
    'chufaya_packing_checklist_v1',
    SERVER_ORIGIN_STORAGE_KEY,
  ])
  try {
    uploadQueueStore.reset()
    const info = uni.getStorageInfoSync()
    for (const key of info.keys || []) {
      if (!protectedKeys.has(key)) uni.removeStorageSync(key)
    }
    uni.showToast({ title: '本地非登录缓存已清理', icon: 'success' })
  } catch {
    uni.showToast({ title: '缓存清理完成', icon: 'none' })
  }
}

function confirmLogout(): void {
  if (loggingOut.value) return
  uni.showModal({
    title: '退出登录',
    content: '退出后将清除本机登录凭证，云端足迹与照片墙数据不会丢失，确定退出吗？',
    confirmColor: '#DC2626',
    success: async (res) => {
      if (!res.confirm || loggingOut.value) return
      loggingOut.value = true
      try {
        if (authStore.refreshToken) {
          await logoutSession(authStore.refreshToken).catch(() => undefined)
        }
      } finally {
        authStore.clearAuth()
        resetStats()
        loggingOut.value = false
        uni.showToast({ title: '已安全退出登录', icon: 'none' })
        void loadProfileStats()
      }
    },
  })
}

function goAuth(): void {
  navigateTo(ROUTES.AUTH)
}

function go(path: RoutePath): void {
  navigateTo(path)
}

function goTab(
  path: typeof ROUTES.HOME | typeof ROUTES.EXPLORE | typeof ROUTES.FOOTPRINT | typeof ROUTES.PROFILE,
): void {
  switchTab(path)
}

function saveServerUrl(): void {
  try {
    const saved = setCustomServerOrigin(serverOriginInput.value)
    serverOriginInput.value = saved
    activeApiBaseUrl.value = getApiBaseUrl()
    uni.showToast({ title: '服务地址已更新', icon: 'success' })
    void checkBackend()
  } catch (err) {
    uni.showToast({
      title: err instanceof Error ? err.message : '服务地址格式有误',
      icon: 'none',
    })
  }
}

function resetServerUrl(): void {
  setCustomServerOrigin('')
  serverOriginInput.value = ''
  activeApiBaseUrl.value = getApiBaseUrl()
  uni.showToast({ title: '已恢复默认地址', icon: 'none' })
  void checkBackend()
}

async function syncCurrentAppVersion(): Promise<string> {
  const ver = await getInstalledAppVersion()
  currentAppVersion.value = ver.versionName
  return ver.versionName
}

async function checkAppUpdate(): Promise<void> {
  if (checkingUpdate.value) return
  checkingUpdate.value = true
  try {
    const ver = await syncCurrentAppVersion()
    const info = await fetchLatestAppRelease(ver, true)
    latestRelease.value = info
    if (info.has_update) {
      showUpdateModal.value = true
    } else {
      uni.showToast({ title: `当前已是最新版本 v${ver}`, icon: 'none' })
    }
  } catch (err) {
    uni.showToast({
      title: extractErrorMessage(err, '检测更新失败，请稍后重试'),
      icon: 'none',
    })
  } finally {
    checkingUpdate.value = false
  }
}

function handleSkipUpdate(tagName: string): void {
  setSkippedUpdateVersion(tagName)
}

onShow(() => {
  serverOriginInput.value = getCustomServerOrigin()
  activeApiBaseUrl.value = getApiBaseUrl()
  void syncCurrentAppVersion()
  void loadProfileStats()
})

onPullDownRefresh(async () => {
  await loadProfileStats()
  uni.stopPullDownRefresh()
})
</script>

<style scoped lang="scss">
.profile-page {
  display: flex;
  flex-direction: column;
  gap: 22rpx;
}

.extremes-card {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.extremes-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12rpx;
}

.extreme-cell {
  padding: 16rpx;
  border-radius: 18rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border-subtle;
  display: flex;
  flex-direction: column;
  gap: 4rpx;
}

.extreme-dir {
  font-size: 20rpx;
  color: $cfy-text-muted;
  font-weight: 600;
}

.extreme-city {
  font-size: 28rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.extreme-coord {
  font-size: 20rpx;
  color: $cfy-primary;
  font-variant-numeric: tabular-nums;
}

.revisit-strip {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12rpx 16rpx;
  border-radius: 14rpx;
  background: $cfy-warm-soft;
  border: 1rpx solid rgba(251, 191, 36, 0.3);
}

.revisit-strip__lbl {
  font-size: 22rpx;
  font-weight: 700;
  color: $cfy-warning;
}

.revisit-strip__val {
  font-size: 23rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.user-hero {
  background: linear-gradient(145deg, rgba(13, 34, 59, 0.96) 0%, rgba(8, 19, 36, 0.96) 62%, rgba(6, 13, 25, 0.98) 100%);
  border-radius: 30rpx;
  padding: 28rpx;
  color: #F8FAFC;
  border: 1rpx solid rgba(56, 189, 248, 0.28);
}

.user-row {
  display: flex;
  align-items: center;
  gap: 20rpx;
}

.avatar-circle {
  position: relative;
  width: 100rpx;
  height: 100rpx;
  border-radius: 999rpx;
  background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
  border: 2rpx solid rgba(103, 232, 249, 0.55);
  box-shadow: 0 0 28rpx rgba(6, 182, 212, 0.35);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.avatar-img {
  width: 100%;
  height: 100%;
  border-radius: 999rpx;
  display: block;
}

.avatar-duck {
  font-size: 48rpx;
}

.avatar-badge {
  position: absolute;
  right: -4rpx;
  bottom: -4rpx;
  width: 36rpx;
  height: 36rpx;
  border-radius: 999rpx;
  background: #0F172A;
  border: 2rpx solid #38BDF8;
  display: flex;
  align-items: center;
  justify-content: center;
}

.avatar-badge__text {
  font-size: 18rpx;
  color: #FFFFFF;
}

.edit-name-pill {
  padding: 4rpx 14rpx;
  border-radius: 999rpx;
  background: rgba(56, 189, 248, 0.2);
  border: 1rpx solid rgba(56, 189, 248, 0.45);
  color: #7DD3FC;
  font-size: 20rpx;
  font-weight: 600;
}

.user-meta {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 6rpx;
}

.name-line {
  display: flex;
  align-items: center;
  gap: 10rpx;
  flex-wrap: wrap;
}

.user-name {
  font-size: 34rpx;
  font-weight: 800;
  color: #F8FAFC;
}

.rank-pill {
  padding: 4rpx 14rpx;
  border-radius: 999rpx;
  background: rgba(251, 191, 36, 0.2);
  border: 1rpx solid rgba(251, 191, 36, 0.45);
  color: #FDE68A;
  font-size: 20rpx;
  font-weight: 700;
}

.user-account {
  font-size: 22rpx;
  color: #94A3B8;
}

.profile-sections {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}

.stats-card,
.badge-card,
.menu-card {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.card-head-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-title {
  font-size: 29rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.poster-link,
.badge-counter {
  font-size: 22rpx;
  font-weight: 700;
  color: $cfy-primary;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10rpx;
  padding: 20rpx 10rpx;
  border-radius: 20rpx;
  background: var(--cfy-bg-muted);
}

.stat-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4rpx;
}

.stat-num {
  font-size: 34rpx;
  font-weight: 800;
  color: $cfy-primary;
}

.stat-label {
  font-size: 21rpx;
  color: $cfy-text-secondary;
}

.badge-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12rpx;
}

.badge-item {
  padding: 16rpx 14rpx;
  border-radius: 20rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border-subtle;
  display: flex;
  align-items: center;
  gap: 10rpx;

  &.unlocked {
    border-color: rgba(56, 189, 248, 0.52);
    background: $cfy-primary-soft;
  }

  &.tier-gold,
  &.tier-aurora {
    border-color: rgba(245, 158, 11, 0.56);
    background: $cfy-warm-soft;
  }
}

.badge-icon {
  font-size: 34rpx;
}

.badge-name {
  flex: 1;
  font-size: 23rpx;
  font-weight: 700;
  color: $cfy-text-secondary;
}

.badge-item.unlocked .badge-name {
  color: $cfy-text-primary;
}

.badge-progress {
  font-size: 19rpx;
  color: $cfy-primary;
  font-weight: 700;
}

.menu-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12rpx 0;
  border-top: 1rpx solid $cfy-border;
}

.menu-label {
  font-size: 25rpx;
  color: $cfy-text-primary;
}

.menu-val {
  font-size: 23rpx;
  color: $cfy-text-secondary;
}

.logout-btn {
  width: 100%;
  margin-top: 4rpx;
}

.server-edit-block {
  flex-direction: column;
  align-items: stretch;
  gap: 10rpx;
}

.server-edit-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.server-reset-link {
  font-size: 22rpx;
  color: $cfy-primary;
  font-weight: 600;
}

.server-url-preview {
  font-size: 21rpx;
  color: $cfy-text-secondary;
  word-break: break-all;
}

.server-edit-row {
  display: flex;
  align-items: center;
  gap: 12rpx;
}

.server-edit-input {
  flex: 1;
}

.server-save-pill {
  padding: 14rpx 26rpx;
  border-radius: 999rpx;
  background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
  color: #FFFFFF;
  font-size: 23rpx;
  font-weight: 700;
  flex-shrink: 0;
}
</style>
