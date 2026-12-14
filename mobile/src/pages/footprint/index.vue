<template>
  <view class="cfy-page cfy-page--tabbar memory-hub-page">
    <!-- 顶部旅途记忆馆概览卡（与首页星图分工明确，不再重复渲染第二张地图） -->
    <view class="hub-hero">
      <view class="hub-hero__top">
        <view>
          <text class="hub-eyebrow">TRAVEL MEMORY ARCHIVE</text>
          <text class="hub-title">旅途记忆馆</text>
          <text class="hub-sub">串联完整旅程时间轴、批量整理旅行大片与每一城的心迹</text>
        </view>
        <view class="hub-hero__actions">
          <button class="pack-hero-btn" @tap="showPackingModal = true">🎒 行前清单</button>
          <button class="create-trip-btn" @tap="go(ROUTES.TRIP_FORM)">＋ 新建旅程</button>
        </view>
      </view>

      <!-- 4 大回忆工具快捷入口 -->
      <view class="shortcut-grid">
        <view class="shortcut-card" @tap="go(ROUTES.IMPORT_PREVIEW)">
          <text class="shortcut-icon">📷</text>
          <text class="shortcut-name">EXIF 导图</text>
          <text class="shortcut-desc">多图自动识地</text>
        </view>
        <view class="shortcut-card" @tap="go(ROUTES.PHOTO_WALL)">
          <text class="shortcut-icon">🖼</text>
          <text class="shortcut-name">城市照片墙</text>
          <text class="shortcut-desc">{{ summary.photo_count }} 张大片</text>
        </view>
        <view class="shortcut-card" @tap="go(ROUTES.QUICK_RECORD)">
          <text class="shortcut-icon">💭</text>
          <text class="shortcut-name">旅途感想录</text>
          <text class="shortcut-desc">重游时间轴</text>
        </view>
        <view class="shortcut-card" @tap="go(ROUTES.GUIDES)">
          <text class="shortcut-icon">🎙</text>
          <text class="shortcut-name">语音写攻略</text>
          <text class="shortcut-desc">AI 润色成稿</text>
        </view>
      </view>
    </view>

    <!-- 馆内分区切换：旅程时间轴 / 已点亮城市 / 想去心愿单 -->
    <view class="hub-tabs">
      <view class="hub-tab" :class="{ active: activeSection === 'trips' }" @tap="activeSection = 'trips'">
        <text>🧭 旅程 ({{ trips.length }})</text>
      </view>
      <view class="hub-tab" :class="{ active: activeSection === 'cities' }" @tap="activeSection = 'cities'">
        <text>✨ 已点亮 ({{ summary.city_count }})</text>
      </view>
      <view class="hub-tab" :class="{ active: activeSection === 'wishlist' }" @tap="activeSection = 'wishlist'">
        <text>⭐ 想去 ({{ wishlist.length }})</text>
      </view>
    </view>

    <PageState
      :status="pageStatus"
      loading-text="正在整理你的旅途记忆资产..."
      :skeleton-count="3"
      empty-icon="🧳"
      :empty-title="authStore.isLoggedIn ? '开启你的第一份旅途记忆' : '登录后同步你的旅途记忆馆'"
      :empty-desc="
        authStore.isLoggedIn
          ? '创建一次跨城旅程记录 Day 1 → Day N，或使用 EXIF 批量导图自动归档照片。'
          : '登录后即可管理旅程时间轴、城市照片墙、多次重游感想与想去心愿单。'
      "
      :empty-action-text="authStore.isLoggedIn ? '创建第一趟旅程' : '前往登录'"
      error-title="旅途记忆加载失败"
      :error-message="errorMessage"
      :show-auth-action="authFailed"
      @retry="loadMemoryHub"
      @action="handleEmptyAction"
    >
      <!-- 分区 1：完整旅程时间轴（Trip） -->
      <view v-if="activeSection === 'trips'" class="section-list">
        <view v-if="trips.length > 0" class="trip-list">
          <view
            v-for="trip in trips"
            :key="trip.id"
            class="cfy-card trip-card"
            @tap="openTripDetail(trip.id)"
          >
            <view class="trip-card__top">
              <text class="trip-title">{{ trip.title }}</text>
              <text
                class="cfy-tag"
                :class="trip.status === 'ongoing' ? 'cfy-tag--accent' : 'cfy-tag--success'"
              >
                {{ trip.status === 'ongoing' ? '进行中' : '已圆满' }}
              </text>
            </view>
            <text class="trip-dates">
              📅 {{ trip.start_date || '待定' }}{{ trip.end_date ? ` ~ ${trip.end_date}` : '' }}
              · {{ trip.node_count }} 个打卡节点
              <text v-if="trip.companion_type"> · {{ formatTagLabel(trip.companion_type) }}</text>
            </text>
            <text v-if="trip.description" class="trip-desc">{{ trip.description }}</text>
            <view v-if="trip.cities.length > 0" class="city-pills">
              <text v-for="c in trip.cities.slice(0, 6)" :key="c" class="cfy-tag">
                📍 {{ normalizeCityShortKey(c) }}
              </text>
            </view>
          </view>
        </view>
        <view v-else class="empty-inline-card" @tap="go(ROUTES.TRIP_FORM)">
          <text class="empty-inline-title">还没有串联过跨城旅程</text>
          <text class="empty-inline-desc">比如「2026 青甘大环线」「云南 5 日慢游」，点击新建旅程 ›</text>
        </view>
      </view>

      <!-- 分区 2：按省份分组的已点亮城市清单 -->
      <view v-else-if="activeSection === 'cities'" class="section-list">
        <view v-if="provinces.length > 0" class="province-list">
          <view v-for="group in provinces" :key="group.province" class="cfy-card province-card">
            <view class="province-header">
              <text class="province-name">{{ group.province }}</text>
              <text class="cfy-tag">{{ group.city_count }} 座城市</text>
            </view>

            <view class="city-items">
              <view v-for="item in group.cities" :key="item.footprint_id" class="city-row">
                <view class="city-row__main" @tap="openCityDrawer(item.footprint_id)">
                  <view class="city-row__title-line">
                    <text class="city-name">{{ normalizeCityShortKey(item.city) }}</text>
                    <text class="visit-badge">到访 {{ item.visit_count }} 次</text>
                    <text v-if="item.photo_count > 0" class="photo-badge">{{ item.photo_count }} 图</text>
                  </view>
                  <text class="city-meta">
                    最近到访：{{ item.last_visited_date || '已记录' }}
                    <text v-if="item.note"> · {{ item.note }}</text>
                  </text>
                </view>

                <view class="city-row__ops">
                  <text class="op-link" @tap="openCityDrawer(item.footprint_id)">过往</text>
                  <text class="op-link op-link--danger" @tap="confirmDeleteFootprint(item.footprint_id, item.city)">
                    移除
                  </text>
                </view>
              </view>
            </view>
          </view>
        </view>
        <view v-else class="empty-inline-card" @tap="goTab(ROUTES.HOME)">
          <text class="empty-inline-title">还没有点亮城市足迹</text>
          <text class="empty-inline-desc">去星图首页点亮你去过的第一座城市吧 ›</text>
        </view>
      </view>

      <!-- 分区 3：⭐ 想去心愿单 -->
      <view v-else class="section-list">
        <view v-if="wishlist.length > 0" class="wish-list">
          <view v-for="item in wishlist" :key="item.footprint_id" class="cfy-card wish-card">
            <view class="wish-card__top">
              <view>
                <text class="city-name">⭐ {{ normalizeCityShortKey(item.city) }}</text>
                <text class="wish-prov">{{ item.province }}</text>
              </view>
              <text class="cfy-tag cfy-tag--warning">心愿待出发</text>
            </view>
            <text v-if="item.note" class="wish-note">{{ item.note }}</text>
            <view class="wish-ops">
              <button class="cfy-btn-secondary mini-op-btn" @tap="openCityExplore(item.city)">
                🌤 看天气
              </button>
              <button
                class="cfy-btn-primary mini-op-btn mini-op-btn--primary"
                :loading="convertingWishId === item.footprint_id"
                :disabled="convertingWishId !== null || removingWishId !== null"
                @tap="convertWishlistNow(item)"
              >
                {{ convertingWishId === item.footprint_id ? '点亮中...' : '✦ 已抵达·点亮' }}
              </button>
              <button
                class="cfy-btn-ghost mini-op-btn"
                :disabled="convertingWishId !== null || removingWishId !== null"
                @tap="removeWish(item.footprint_id)"
              >
                {{ removingWishId === item.footprint_id ? '...' : '移出' }}
              </button>
            </view>
          </view>
        </view>
        <view v-else class="empty-inline-card" @tap="goTab(ROUTES.EXPLORE)">
          <text class="empty-inline-title">心愿单还是空的</text>
          <text class="empty-inline-desc">去「发现」逛逛全国 36 座宝藏城市，收藏你的下一站 ›</text>
        </view>
      </view>
    </PageState>

    <!-- 城市过往记忆抽屉 -->
    <CityMemoryDrawer
      :lit-marker="selectedLitMarker"
      :unlit-target="null"
      @close-lit="selectedLitMarker = null"
      @note-updated="handleNoteUpdated"
    />

    <!-- 离线行前打包清单 -->
    <PackingChecklistModal :visible="showPackingModal" @close="showPackingModal = false" />
  </view>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import {
  deleteCityFootprint,
  fetchGlobalFootprints,
  fetchLitCities,
  fetchTrips,
  fetchWishlistCities,
  lightCityFootprint,
  removeWishlistCity,
  type CityFootprintItem,
  type FootprintMarker,
  type ProvinceFootprintGroup,
  type ThoughtLogItem,
  type TripSummaryItem,
} from '@/api'
import CityMemoryDrawer from '@/components/CityMemoryDrawer.vue'
import PackingChecklistModal from '@/components/PackingChecklistModal.vue'
import PageState, { type PageViewStatus } from '@/components/PageState.vue'
import { useAuthStore } from '@/stores/auth'
import { getBaseCityName, normalizeCityShortKey } from '@/utils/chinaLocations'
import {
  extractErrorMessage,
  formatTagLabel,
  getTodayDateString,
  isAuthError,
} from '@/utils/constants'
import { navigateTo, ROUTES, switchTab, type RoutePath } from '@/utils/router'

const authStore = useAuthStore()

const pageStatus = ref<PageViewStatus>('loading')
const errorMessage = ref('')
const authFailed = ref(false)
const activeSection = ref<'trips' | 'cities' | 'wishlist'>('trips')

const summary = reactive({
  province_count: 0,
  city_count: 0,
  photo_count: 0,
})
const trips = ref<TripSummaryItem[]>([])
const provinces = ref<ProvinceFootprintGroup[]>([])
const wishlist = ref<CityFootprintItem[]>([])
const markers = ref<FootprintMarker[]>([])
const selectedLitMarker = ref<FootprintMarker | null>(null)
const showPackingModal = ref(false)
const convertingWishId = ref<number | null>(null)
const removingWishId = ref<number | null>(null)

async function loadMemoryHub(): Promise<void> {
  if (!authStore.isLoggedIn) {
    trips.value = []
    provinces.value = []
    wishlist.value = []
    markers.value = []
    summary.province_count = 0
    summary.city_count = 0
    summary.photo_count = 0
    authFailed.value = false
    errorMessage.value = ''
    pageStatus.value = 'empty'
    return
  }

  pageStatus.value = 'loading'
  errorMessage.value = ''
  authFailed.value = false

  const [tripsRes, litRes, globalRes, wishRes] = await Promise.allSettled([
    fetchTrips(undefined, { showErrorToast: false }),
    fetchLitCities({ showErrorToast: false }),
    fetchGlobalFootprints(undefined, { showErrorToast: false }),
    fetchWishlistCities({ showErrorToast: false }),
  ])

  let okCount = 0
  let firstErr: unknown = null

  if (tripsRes.status === 'fulfilled') {
    okCount += 1
    trips.value = tripsRes.value
  } else {
    firstErr ??= tripsRes.reason
  }

  if (litRes.status === 'fulfilled') {
    okCount += 1
    provinces.value = litRes.value.provinces
  } else {
    firstErr ??= litRes.reason
  }

  if (globalRes.status === 'fulfilled') {
    okCount += 1
    summary.province_count = globalRes.value.summary.province_count
    summary.city_count = globalRes.value.summary.city_count
    summary.photo_count = globalRes.value.summary.photo_count
    markers.value = globalRes.value.markers
  } else {
    firstErr ??= globalRes.reason
  }

  if (wishRes.status === 'fulfilled') {
    okCount += 1
    wishlist.value = wishRes.value
  } else {
    firstErr ??= wishRes.reason
  }

  if (okCount === 0) {
    authFailed.value = isAuthError(firstErr)
    errorMessage.value = extractErrorMessage(firstErr, '记忆馆数据加载失败')
    pageStatus.value = 'error'
    return
  }

  pageStatus.value = 'ready'
}

function openCityDrawer(footprintId: number): void {
  const found = markers.value.find((m) => m.footprint_id === footprintId)
  if (found) selectedLitMarker.value = found
}

function handleNoteUpdated(payload: {
  footprintId: number
  note: string | null
  thoughtLogs: ThoughtLogItem[]
}): void {
  const found = markers.value.find((m) => m.footprint_id === payload.footprintId)
  if (found) {
    found.note = payload.note
    found.thought_logs = payload.thoughtLogs
  }
  void loadMemoryHub()
}

function confirmDeleteFootprint(footprintId: number, city: string): void {
  uni.showModal({
    title: '取消点亮确认',
    content: `确定要将「${normalizeCityShortKey(city)}」从已点亮足迹中移除吗？`,
    confirmColor: '#DC2626',
    success: async (res) => {
      if (!res.confirm) return
      try {
        await deleteCityFootprint(footprintId)
        uni.showToast({ title: '已移除足迹', icon: 'none' })
        await loadMemoryHub()
      } catch {
        // 统一错误提示
      }
    },
  })
}

async function convertWishlistNow(item: CityFootprintItem): Promise<void> {
  if (convertingWishId.value !== null || removingWishId.value !== null) return
  convertingWishId.value = item.footprint_id
  try {
    await lightCityFootprint({
      province: item.province,
      city: item.city,
      lng: item.center_lng,
      lat: item.center_lat,
      coord_type: 'gcj02',
      visited_date: getTodayDateString(),
    })
    uni.showToast({ title: `🎉 心愿达成！已点亮 ${normalizeCityShortKey(item.city)}`, icon: 'success' })
    await loadMemoryHub()
  } catch {
    // 统一错误提示
  } finally {
    convertingWishId.value = null
  }
}

async function removeWish(footprintId: number): Promise<void> {
  if (convertingWishId.value !== null || removingWishId.value !== null) return
  removingWishId.value = footprintId
  try {
    await removeWishlistCity(footprintId)
    uni.showToast({ title: '已移出心愿单', icon: 'none' })
    await loadMemoryHub()
  } catch {
    // 统一错误提示
  } finally {
    removingWishId.value = null
  }
}

function openTripDetail(tripId: number): void {
  navigateTo(ROUTES.TRIP_DETAIL, { query: { id: tripId } })
}

function openCityExplore(city: string): void {
  navigateTo(ROUTES.EXPLORE_DETAIL, { query: { city: getBaseCityName(city) } })
}

function handleEmptyAction(): void {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
  } else {
    navigateTo(ROUTES.TRIP_FORM)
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

onShow(() => {
  void loadMemoryHub()
})

onPullDownRefresh(async () => {
  await loadMemoryHub()
  uni.stopPullDownRefresh()
})
</script>

<style scoped lang="scss">
.memory-hub-page {
  display: flex;
  flex-direction: column;
  gap: 22rpx;
}

.hub-hero {
  background: linear-gradient(145deg, rgba(13, 34, 59, 0.96) 0%, rgba(8, 19, 36, 0.96) 62%, rgba(6, 13, 25, 0.98) 100%);
  border-radius: 30rpx;
  padding: 26rpx;
  color: #F8FAFC;
  border: 1rpx solid rgba(56, 189, 248, 0.28);
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}

.hub-hero__top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14rpx;
}

.hub-eyebrow {
  display: block;
  font-size: 19rpx;
  letter-spacing: 2rpx;
  color: #67E8F9;
  font-weight: 700;
}

.hub-title {
  display: block;
  font-size: 36rpx;
  font-weight: 800;
  margin-top: 4rpx;
}

.hub-sub {
  display: block;
  font-size: 22rpx;
  color: #94A3B8;
  margin-top: 4rpx;
}

.hub-hero__actions {
  display: flex;
  flex-direction: column;
  gap: 10rpx;
  flex-shrink: 0;
}

.pack-hero-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 20rpx;
  height: 58rpx;
  line-height: 1;
  border-radius: 999rpx;
  background: rgba(56, 189, 248, 0.16);
  border: 1rpx solid rgba(103, 232, 249, 0.4);
  color: #E0F2FE;
  font-size: 22rpx;
  font-weight: 700;
  white-space: nowrap;
  margin: 0;

  &::after {
    border: none;
  }
}

.create-trip-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 22rpx;
  height: 66rpx;
  line-height: 1;
  border-radius: 999rpx;
  background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
  color: #FFFFFF;
  font-size: 23rpx;
  font-weight: 700;
  white-space: nowrap;
  border: none;
  margin: 0;
  flex-shrink: 0;

  &::after {
    border: none;
  }
}

.shortcut-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10rpx;
}

.shortcut-card {
  padding: 16rpx 6rpx;
  border-radius: 20rpx;
  background: rgba(4, 10, 21, 0.72);
  border: 1rpx solid rgba(56, 189, 248, 0.16);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 6rpx;
  min-width: 0;
}

.shortcut-icon {
  font-size: 34rpx;
  line-height: 1.1;
}

.shortcut-name {
  font-size: 21rpx;
  font-weight: 700;
  color: #F8FAFC;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}

.shortcut-desc {
  font-size: 18rpx;
  color: #67E8F9;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}

.hub-tabs {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8rpx;
  padding: 6rpx;
  border-radius: 999rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
}

.hub-tab {
  height: 68rpx;
  border-radius: 999rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22rpx;
  font-weight: 600;
  color: $cfy-text-secondary;
  white-space: nowrap;

  &.active {
    background: linear-gradient(135deg, rgba(6, 182, 212, 0.2) 0%, rgba(37, 99, 235, 0.24) 100%);
    border: 1rpx solid rgba(56, 189, 248, 0.45);
    color: $cfy-primary;
    font-weight: 700;
  }
}

.section-list,
.trip-list,
.province-list,
.wish-list {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.trip-card,
.province-card,
.wish-card {
  display: flex;
  flex-direction: column;
  gap: 12rpx;
}

.trip-card__top,
.province-header,
.wish-card__top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12rpx;
}

.trip-title,
.province-name {
  font-size: 30rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.trip-dates,
.trip-desc,
.wish-note {
  font-size: 23rpx;
  color: $cfy-text-secondary;
  line-height: 1.5;
}

.city-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8rpx;
}

.city-items {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
}

.city-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12rpx;
  padding-top: 12rpx;
  border-top: 1rpx solid $cfy-border;
}

.city-row__main {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4rpx;
}

.city-row__title-line {
  display: flex;
  align-items: center;
  gap: 10rpx;
}

.city-name {
  font-size: 28rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.visit-badge,
.photo-badge {
  padding: 2rpx 12rpx;
  border-radius: 999rpx;
  font-size: 20rpx;
  background: $cfy-primary-soft;
  color: $cfy-primary;
  font-weight: 600;
}

.city-meta {
  font-size: 22rpx;
  color: $cfy-text-muted;
}

.city-row__ops {
  display: flex;
  gap: 16rpx;
}

.op-link {
  font-size: 23rpx;
  font-weight: 700;
  color: $cfy-primary;

  &--danger {
    color: $cfy-danger;
  }
}

.wish-prov {
  display: block;
  font-size: 21rpx;
  color: $cfy-text-muted;
  margin-top: 2rpx;
}

.wish-ops {
  display: grid;
  grid-template-columns: 1fr 1.45fr 0.72fr;
  align-items: center;
  gap: 12rpx;
}

.mini-op-btn {
  width: 100%;
  min-width: 0;
  height: 70rpx;
  min-height: 70rpx;
  line-height: 1.1;
  padding: 0 14rpx;
  font-size: 22rpx;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin: 0;
}

.mini-op-btn--primary {
  font-size: 22rpx;
  letter-spacing: 0.4rpx;
}

.empty-inline-card {
  padding: 46rpx 24rpx;
  border-radius: 24rpx;
  background: var(--cfy-bg-card);
  border: 1rpx dashed var(--cfy-border);
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.empty-inline-title {
  font-size: 27rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.empty-inline-desc {
  font-size: 23rpx;
  color: $cfy-primary;
}
</style>
