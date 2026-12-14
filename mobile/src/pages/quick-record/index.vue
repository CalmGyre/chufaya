<template>
  <view class="cfy-page thoughts-page">
    <!-- 顶部感想录概览卡 -->
    <view class="thoughts-hero">
      <view>
        <text class="hero-eyebrow">TRAVEL REFLECTIONS TIMELINE</text>
        <text class="hero-title">旅途感想录</text>
        <text class="hero-desc">
          同一座城市多次重游，每一次的心境、同行人与日期都将永久珍藏在专属时间轴里
        </text>
      </view>
      <view class="hero-stats">
        <view class="hero-stat">
          <text class="hero-stat__num">{{ totalThoughtCount }}</text>
          <text class="hero-stat__lbl">累计心迹</text>
        </view>
        <view class="hero-stat-divider" />
        <view class="hero-stat">
          <text class="hero-stat__num">{{ markers.length }}</text>
          <text class="hero-stat__lbl">点亮城市</text>
        </view>
      </view>
    </view>

    <!-- 筛选条 -->
    <view class="filter-tabs">
      <view class="filter-tab" :class="{ active: filter === 'all' }" @tap="filter = 'all'">
        <text>全部城市 ({{ markers.length }})</text>
      </view>
      <view class="filter-tab" :class="{ active: filter === 'written' }" @tap="filter = 'written'">
        <text>已有感想 ({{ withNoteCount }})</text>
      </view>
      <view class="filter-tab" :class="{ active: filter === 'pending' }" @tap="filter = 'pending'">
        <text>待写感想 ({{ markers.length - withNoteCount }})</text>
      </view>
    </view>

    <PageState
      :status="pageStatus"
      loading-text="正在加载你的城市旅途感想时间轴..."
      :skeleton-count="3"
      empty-icon="💭"
      :empty-title="authStore.isLoggedIn ? '还没有可记录感想的城市' : '登录后记录旅途感想'"
      :empty-desc="
        authStore.isLoggedIn
          ? '先在首页全国星图点亮一座你去过的城市，就可以在这里持续记录每次重游的感想。'
          : '登录后即可按城市时间轴管理你的旅途心迹。'
      "
      :empty-action-text="authStore.isLoggedIn ? '返回星图点亮城市' : '前往登录'"
      error-title="旅途感想加载失败"
      :error-message="errorMessage"
      :show-auth-action="authFailed"
      @retry="loadThoughts"
      @action="handleEmptyAction"
    >
      <view v-if="visibleItems.length > 0" class="thought-list">
        <view v-for="item in visibleItems" :key="item.footprint_id" class="cfy-card thought-card">
          <view class="thought-card__head">
            <view class="city-title-group">
              <text class="city-name">{{ normalizeCityShortKey(item.city) }}</text>
              <text class="province-name">{{ item.province }}</text>
            </view>
            <text class="cfy-tag cfy-tag--accent">
              到访 {{ item.visit_count }} 次 · {{ getCityLogs(item).length }} 篇感想
            </text>
          </view>

          <view v-if="getCityLogs(item).length > 0" class="city-timeline">
            <view v-for="entry in getCityLogs(item)" :key="entry.id" class="timeline-row">
              <view class="timeline-row__meta">
                <text class="t-date">📅 {{ entry.visited_date || '旅途记忆' }}</text>
                <text v-if="entry.mood" class="t-mood">{{ formatTagLabel(entry.mood) }}</text>
                <text class="t-del" @tap="confirmDeleteThought(item, entry.id)">删除</text>
              </view>
              <text class="thought-text">“{{ entry.content }}”</text>
            </view>
          </view>
          <text v-else class="thought-placeholder">
            还没有记录这座城市的旅途感想，点击下方写下你的心境吧...
          </text>

          <view class="thought-card__footer">
            <text class="link-btn" @tap="openCityPhotos(item.city)">📷 看照片 ({{ item.photo_count }})</text>
            <text class="link-btn" @tap="openCityGuides(item.city)">📖 看攻略</text>
            <text class="edit-btn" @tap="openAddModal(item)">✍️ 追加新感想</text>
          </view>
        </view>
      </view>
      <view v-else class="cfy-card filter-empty">
        <text class="filter-empty__title">
          {{ filter === 'written' ? '还没有写过城市感想' : '所有已点亮城市都已写满感想 ✨' }}
        </text>
        <text class="filter-empty__link" @tap="filter = 'all'">查看全部城市 ›</text>
      </view>
    </PageState>

    <!-- 追加新感想弹窗 -->
    <view v-if="editingMarker" class="cfy-modal-mask" @tap="closeAddModal">
      <view class="cfy-modal-sheet" @tap.stop>
        <view class="cfy-modal-header">
          <text class="cfy-modal-title">💭 {{ normalizeCityShortKey(editingMarker.city) }} · 追加旅途感想</text>
          <text class="cfy-modal-close" @tap="closeAddModal">✕</text>
        </view>

        <view class="two-col">
          <picker mode="date" :value="draftDate" @change="(e: any) => (draftDate = e.detail.value)">
            <view class="cfy-input">📅 {{ draftDate }}</view>
          </picker>
          <scroll-view scroll-x class="cfy-chip-scroll">
            <view class="cfy-chip-row">
              <view
                v-for="m in THOUGHT_MOOD_OPTIONS"
                :key="m.value"
                class="cfy-chip"
                :class="{ active: draftMood === m.value }"
                @tap="draftMood = m.value"
              >
                <text>{{ m.emoji }}{{ m.label }}</text>
              </view>
            </view>
          </scroll-view>
        </view>

        <textarea
          v-model="draftNote"
          class="cfy-textarea thought-textarea"
          maxlength="500"
          placeholder="写下这一次来到这座城市的风、味道、遇见的人或某个难忘瞬间..."
        />

        <button class="cfy-btn-primary" :loading="saving" :disabled="saving" @tap="saveThought">
          {{ saving ? '保存中...' : '追加至城市时间轴' }}
        </button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import {
  addCityThought,
  deleteCityThought,
  fetchGlobalFootprints,
  type FootprintMarker,
  type ThoughtLogItem,
  type ThoughtMood,
} from '@/api'
import PageState, { type PageViewStatus } from '@/components/PageState.vue'
import { useAuthStore } from '@/stores/auth'
import { getBaseCityName, normalizeCityShortKey } from '@/utils/chinaLocations'
import {
  extractErrorMessage,
  formatTagLabel,
  getTodayDateString,
  isAuthError,
  THOUGHT_MOOD_OPTIONS,
} from '@/utils/constants'
import { navigateTo, ROUTES, switchTab } from '@/utils/router'

const authStore = useAuthStore()

const pageStatus = ref<PageViewStatus>('loading')
const errorMessage = ref('')
const authFailed = ref(false)
const markers = ref<FootprintMarker[]>([])
const filter = ref<'all' | 'written' | 'pending'>('all')

const editingMarker = ref<FootprintMarker | null>(null)
const draftNote = ref('')
const draftDate = ref(getTodayDateString())
const draftMood = ref<ThoughtMood>('happy')
const saving = ref(false)

function getCityLogs(item: FootprintMarker): ThoughtLogItem[] {
  if (item.thought_logs && item.thought_logs.length > 0) return item.thought_logs
  if (item.note && item.note.trim()) {
    return [
      {
        id: `legacy_${item.footprint_id}`,
        visited_date: item.last_visited_date,
        companion_type: null,
        mood: null,
        content: item.note.trim(),
        created_at: null,
      },
    ]
  }
  return []
}

const withNoteCount = computed(
  () => markers.value.filter((m) => getCityLogs(m).length > 0).length,
)

const totalThoughtCount = computed(() =>
  markers.value.reduce((acc, m) => acc + getCityLogs(m).length, 0),
)

const visibleItems = computed(() => {
  if (filter.value === 'written') return markers.value.filter((m) => getCityLogs(m).length > 0)
  if (filter.value === 'pending') return markers.value.filter((m) => getCityLogs(m).length === 0)
  return markers.value
})

async function loadThoughts(): Promise<void> {
  if (!authStore.isLoggedIn) {
    markers.value = []
    authFailed.value = false
    errorMessage.value = ''
    pageStatus.value = 'empty'
    return
  }

  pageStatus.value = 'loading'
  errorMessage.value = ''
  authFailed.value = false

  try {
    const res = await fetchGlobalFootprints(undefined, { showErrorToast: false })
    markers.value = res.markers
    pageStatus.value = markers.value.length > 0 ? 'ready' : 'empty'
  } catch (err) {
    authFailed.value = isAuthError(err)
    errorMessage.value = extractErrorMessage(err, '旅途感想加载失败')
    pageStatus.value = 'error'
  }
}

function openAddModal(item: FootprintMarker): void {
  editingMarker.value = item
  draftNote.value = ''
  draftDate.value = getTodayDateString()
  draftMood.value = 'happy'
}

function closeAddModal(): void {
  if (saving.value) return
  editingMarker.value = null
}

async function saveThought(): Promise<void> {
  if (!editingMarker.value || saving.value) return
  const trimmed = draftNote.value.trim()
  if (!trimmed) {
    uni.showToast({ title: '请先写下旅途感想', icon: 'none' })
    return
  }
  saving.value = true
  try {
    const updated = await addCityThought(editingMarker.value.footprint_id, {
      visited_date: draftDate.value || null,
      mood: draftMood.value,
      content: trimmed,
    })
    editingMarker.value.note = updated.note
    editingMarker.value.thought_logs = updated.thought_logs
    editingMarker.value = null
    uni.showToast({ title: '已追加至城市心迹时间轴', icon: 'success' })
  } catch {
    // 统一错误提示
  } finally {
    saving.value = false
  }
}

function confirmDeleteThought(item: FootprintMarker, thoughtId: string): void {
  if (saving.value) return
  uni.showModal({
    title: '删除感想',
    content: `确定要删除「${normalizeCityShortKey(item.city)}」的这条旅途感想吗？`,
    confirmColor: '#DC2626',
    success: async (res) => {
      if (!res.confirm || saving.value) return
      saving.value = true
      try {
        const updated = await deleteCityThought(item.footprint_id, thoughtId)
        item.note = updated.note
        item.thought_logs = updated.thought_logs
        uni.showToast({ title: '已删除该条感想', icon: 'none' })
      } catch {
        // 统一错误提示
      } finally {
        saving.value = false
      }
    },
  })
}

function openCityPhotos(city: string): void {
  navigateTo(ROUTES.PHOTO_WALL, { query: { city: getBaseCityName(city) } })
}

function openCityGuides(city: string): void {
  navigateTo(ROUTES.GUIDES, { query: { city: getBaseCityName(city) } })
}

function handleEmptyAction(): void {
  if (!authStore.isLoggedIn) navigateTo(ROUTES.AUTH)
  else switchTab(ROUTES.HOME)
}

onShow(() => {
  void loadThoughts()
})

onPullDownRefresh(async () => {
  await loadThoughts()
  uni.stopPullDownRefresh()
})
</script>

<style scoped lang="scss">
.thoughts-page {
  display: flex;
  flex-direction: column;
  gap: 22rpx;
}

.thoughts-hero {
  background: linear-gradient(145deg, rgba(13, 34, 59, 0.96) 0%, rgba(8, 19, 36, 0.96) 100%);
  border-radius: 30rpx;
  padding: 28rpx;
  color: #F8FAFC;
  border: 1rpx solid rgba(56, 189, 248, 0.28);
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}

.hero-eyebrow {
  display: block;
  font-size: 20rpx;
  letter-spacing: 2rpx;
  color: #67E8F9;
  font-weight: 700;
}

.hero-title {
  display: block;
  margin-top: 4rpx;
  font-size: 36rpx;
  font-weight: 800;
}

.hero-desc {
  display: block;
  margin-top: 6rpx;
  font-size: 23rpx;
  color: rgba(255, 255, 255, 0.8);
  line-height: 1.5;
}

.hero-stats {
  display: flex;
  align-items: center;
  justify-content: space-around;
  padding: 16rpx 12rpx;
  border-radius: 20rpx;
  background: rgba(4, 10, 21, 0.65);
}

.hero-stat {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.hero-stat__num {
  font-size: 36rpx;
  font-weight: 800;
  color: #67E8F9;
}

.hero-stat__lbl {
  font-size: 21rpx;
  color: #94A3B8;
}

.hero-stat-divider {
  width: 1rpx;
  height: 44rpx;
  background: rgba(56, 189, 248, 0.2);
}

.filter-tabs {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10rpx;
  padding: 6rpx;
  border-radius: $cfy-radius-pill;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
}

.filter-tab {
  height: 66rpx;
  border-radius: $cfy-radius-pill;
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

.thought-list,
.city-timeline {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
}

.thought-card {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
}

.thought-card__head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.city-title-group {
  display: flex;
  align-items: baseline;
  gap: 10rpx;
}

.city-name {
  font-size: 30rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.province-name {
  font-size: 22rpx;
  color: $cfy-text-muted;
}

.timeline-row {
  padding: 14rpx 16rpx;
  border-radius: 16rpx;
  background: var(--cfy-bg-muted);
  border-left: 4rpx solid #22D3EE;
  display: flex;
  flex-direction: column;
  gap: 6rpx;
}

.timeline-row__meta {
  display: flex;
  align-items: center;
  gap: 10rpx;
}

.t-date {
  font-size: 21rpx;
  color: $cfy-primary;
  font-weight: 700;
}

.t-mood {
  font-size: 20rpx;
  color: $cfy-warning;
}

.t-del {
  margin-left: auto;
  font-size: 21rpx;
  color: $cfy-danger;
  font-weight: 600;
}

.filter-empty {
  text-align: center;
  padding: 46rpx 24rpx;
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}

.filter-empty__title {
  font-size: 26rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.filter-empty__link {
  font-size: 23rpx;
  font-weight: 700;
  color: $cfy-primary;
}

.thought-text {
  font-size: 25rpx;
  color: $cfy-text-primary;
  line-height: 1.6;
}

.thought-placeholder {
  font-size: 24rpx;
  color: $cfy-text-muted;
}

.thought-card__footer {
  display: flex;
  align-items: center;
  gap: 20rpx;
  padding-top: 8rpx;
  border-top: 1rpx solid $cfy-border;
}

.link-btn {
  font-size: 22rpx;
  color: $cfy-text-secondary;
  font-weight: 600;
}

.edit-btn {
  margin-left: auto;
  font-size: 24rpx;
  font-weight: 700;
  color: $cfy-primary;
}

.two-col {
  display: flex;
  flex-direction: column;
  gap: 12rpx;
}

.thought-textarea {
  min-height: 200rpx;
}
</style>
