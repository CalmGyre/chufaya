<template>
  <!-- 1. 点击已点亮城市：查看我与这座城市的过往（照片 / 多次感想时间轴 / 攻略） -->
  <view v-if="litMarker" class="cfy-modal-mask memory-mask" @tap="emit('close-lit')">
    <view class="memory-sheet" @tap.stop>
      <view class="sheet-handle" />

      <!-- 城市头部概览 -->
      <view class="memory-header">
        <view class="memory-header__left">
          <view class="lit-status-pill">
            <view class="lit-dot" />
            <text>已点亮 · 我与这座城市的过往</text>
          </view>
          <text class="memory-city-title">{{ litMarker.city }}</text>
          <text class="memory-city-meta">
            {{ litMarker.province }} · 到访 {{ litMarker.visit_count }} 次 · 最近到访
            {{ litMarker.last_visited_date || '已记录' }}
          </text>
        </view>
        <view class="close-btn" @tap="emit('close-lit')">
          <text>✕</text>
        </view>
      </view>

      <!-- 三栏切换：照片 / 感想时间轴 / 攻略 -->
      <view class="seg-tabs">
        <view class="seg-tab" :class="{ active: activeTab === 'photos' }" @tap="activeTab = 'photos'">
          <text class="seg-tab__icon">📷</text>
          <text class="seg-tab__label">照片 ({{ cityPhotos.length }})</text>
        </view>
        <view class="seg-tab" :class="{ active: activeTab === 'thoughts' }" @tap="activeTab = 'thoughts'">
          <text class="seg-tab__icon">💭</text>
          <text class="seg-tab__label">感想 ({{ thoughtLogs.length }})</text>
        </view>
        <view class="seg-tab" :class="{ active: activeTab === 'guides' }" @tap="activeTab = 'guides'">
          <text class="seg-tab__icon">📖</text>
          <text class="seg-tab__label">攻略 ({{ cityGuides.length }})</text>
        </view>
      </view>

      <!-- Tab 1: 照片 -->
      <view v-if="activeTab === 'photos'" class="tab-panel">
        <view v-if="loadingCityData" class="panel-loading">
          <text class="panel-loading__text">正在调取这座城市的旅行照片...</text>
        </view>
        <template v-else>
          <view v-if="cityPhotos.length > 0" class="memory-photo-grid">
            <view
              v-for="photo in cityPhotos"
              :key="photo.id"
              class="memory-photo-card"
              @tap="openPhotoDetail(photo.id)"
            >
              <SmartPhoto
                :src="photo.thumb_url || photo.image_url"
                :label="photo.title || photo.location_name || litMarker.city"
                :sub-label="formatShortDate(photo.taken_at)"
                height="196rpx"
                radius="16rpx"
              />
              <text class="memory-photo-title">
                {{ photo.title || photo.location_name || '旅途瞬间' }}
              </text>
            </view>
          </view>
          <view v-else class="panel-empty">
            <text class="panel-empty__icon">🖼</text>
            <text class="panel-empty__title">这座城市还没有存档照片</text>
            <text class="panel-empty__desc">把你在 {{ litMarker.city }} 拍下的风景与合影收纳进来吧</text>
          </view>

          <view class="panel-actions">
            <button class="dark-btn dark-btn--cyan" @tap="openCityPhotoWall">
              ＋ 管理 / 批量上传{{ shortCityName(litMarker.city) }}照片
            </button>
          </view>
        </template>
      </view>

      <!-- Tab 2: 多次重游感想时间轴 -->
      <view v-else-if="activeTab === 'thoughts'" class="tab-panel">
        <view class="thought-card">
          <view class="thought-card__head">
            <text class="thought-badge">旅途心迹时间轴 · 多次重游永久保留</text>
            <text class="add-thought-link" @tap="showAddThought = !showAddThought">
              {{ showAddThought ? '收起' : '＋ 追加新感想' }}
            </text>
          </view>

          <!-- 追加感想内联表单 -->
          <view v-if="showAddThought" class="add-thought-box">
            <view class="thought-form-row">
              <picker mode="date" :value="newThoughtDate" @change="onThoughtDateChange">
                <view class="mini-picker">{{ newThoughtDate || '选择日期' }}</view>
              </picker>
              <scroll-view scroll-x class="mood-scroll">
                <view class="mood-row">
                  <text
                    v-for="m in THOUGHT_MOOD_OPTIONS"
                    :key="m.value"
                    class="mood-pill"
                    :class="{ active: newThoughtMood === m.value }"
                    @tap="newThoughtMood = m.value"
                  >
                    {{ m.emoji }}{{ m.label }}
                  </text>
                </view>
              </scroll-view>
            </view>
            <textarea
              v-model="draftNote"
              class="dark-textarea"
              maxlength="500"
              placeholder="写下这一次来到这座城市的味道、晚风、同行人与难忘瞬间..."
            />
            <view class="thought-edit-ops">
              <button class="dark-btn dark-btn--ghost" :disabled="savingNote" @tap="showAddThought = false">
                取消
              </button>
              <button
                class="dark-btn dark-btn--cyan"
                :loading="savingNote"
                :disabled="savingNote"
                @tap="submitNewThought"
              >
                {{ savingNote ? '保存中...' : '追加到时间轴' }}
              </button>
            </view>
          </view>

          <!-- 历史感想时间轴列表 -->
          <view v-if="thoughtLogs.length > 0" class="timeline-list">
            <view v-for="entry in thoughtLogs" :key="entry.id" class="timeline-item">
              <view class="timeline-item__top">
                <view class="timeline-tags">
                  <text class="timeline-date">📅 {{ entry.visited_date || '旅途记忆' }}</text>
                  <text v-if="entry.mood" class="timeline-chip">{{ formatTagLabel(entry.mood) }}</text>
                  <text v-if="entry.companion_type" class="timeline-chip">
                    {{ formatTagLabel(entry.companion_type) }}
                  </text>
                </view>
                <text class="timeline-del" @tap="removeThought(entry.id)">删除</text>
              </view>
              <text class="thought-content">“{{ entry.content }}”</text>
            </view>
          </view>
          <text v-else class="thought-empty">
            还没有写下关于 {{ litMarker.city }} 的旅途感想。点击上方「＋ 追加新感想」留存这份记忆吧。
          </text>
        </view>
      </view>

      <!-- Tab 3: 攻略 -->
      <view v-else class="tab-panel">
        <view v-if="loadingCityData" class="panel-loading">
          <text class="panel-loading__text">正在调取这座城市的旅游攻略...</text>
        </view>
        <template v-else>
          <view v-if="cityGuides.length > 0" class="memory-guide-list">
            <view
              v-for="g in cityGuides"
              :key="g.id"
              class="memory-guide-card"
              @tap="openGuideDetail(g.id)"
            >
              <view class="memory-guide-card__top">
                <text class="memory-guide-title">{{ g.title }}</text>
                <text class="guide-source-pill">
                  {{ g.source_type === 'voice' ? '🎙 语音' : '✎ 手动' }}
                </text>
              </view>
              <text v-if="g.summary" class="memory-guide-summary">{{ g.summary }}</text>
              <view class="memory-guide-meta">
                <text v-if="g.days">{{ g.days }}天</text>
                <text v-if="g.budget !== null">· ¥{{ g.budget }}/人</text>
                <text>· {{ g.status === 'published' ? '已发布' : '草稿' }}</text>
              </view>
            </view>
          </view>
          <view v-else class="panel-empty">
            <text class="panel-empty__icon">🧭</text>
            <text class="panel-empty__title">还没有写过{{ shortCityName(litMarker.city) }}的攻略</text>
            <text class="panel-empty__desc">把你在当地的路线、美食与避坑经验口述或整理成攻略</text>
          </view>

          <view class="panel-actions">
            <button class="dark-btn dark-btn--cyan" @tap="openCityGuides">
              🎙 写 / 管理{{ shortCityName(litMarker.city) }}攻略
            </button>
          </view>
        </template>
      </view>

      <view class="memory-footer">
        <text class="footer-link" @tap="openCityExplore">🌤 查看实时天气、景点导航与探索 ›</text>
      </view>
    </view>
  </view>

  <!-- 2. 点击心愿单城市弹窗（可一键转正点亮 / 查看天气 / 移出心愿单） -->
  <view v-if="wishlistMarker" class="cfy-modal-mask locked-mask" @tap="emit('close-wishlist')">
    <view class="locked-dialog locked-dialog--wish" @tap.stop>
      <view class="locked-icon-ring locked-icon-ring--wish">
        <text class="locked-icon">⭐</text>
      </view>
      <text class="locked-title">我的旅行心愿单</text>
      <text class="locked-city-name">
        {{ wishlistMarker.province }} · {{ wishlistMarker.city }}
      </text>
      <text class="locked-desc">
        {{ wishlistMarker.note || '这座城市已在你的「想去清单」中！等好天气一到，背上包出发鸭！' }}
      </text>

      <view class="locked-actions">
        <button class="dark-btn dark-btn--ghost" @tap="handleRemoveWishlist">移出心愿</button>
        <button class="dark-btn dark-btn--cyan" @tap="handleConvertWishlist">✦ 我已抵达·点亮</button>
      </view>
      <text class="locked-explore-link" @tap="openWishlistExplore">
        查看 {{ shortCityName(wishlistMarker.city) }} 的实时天气与出游指南 ›
      </text>
    </view>
  </view>

  <!-- 3. 点击未点亮城市/省份弹窗：支持立即点亮 或 加入心愿单 -->
  <view v-if="unlitTarget" class="cfy-modal-mask locked-mask" @tap="emit('close-unlit')">
    <view class="locked-dialog" @tap.stop>
      <view class="locked-icon-ring">
        <text class="locked-icon">🔒</text>
      </view>
      <text class="locked-title">还未解锁这座城市</text>
      <text class="locked-city-name">
        {{ unlitTarget.isProvinceFallback ? unlitTarget.province : `${unlitTarget.province} · ${unlitTarget.city}` }}
      </text>
      <text class="locked-desc">
        你可以直接点亮去过的足迹，也可以先加入「想去心愿单」，好天气来临时系统会第一时间提醒你出发！
      </text>

      <view class="locked-actions">
        <button class="dark-btn dark-btn--wish" @tap="handleWishlistRequest">⭐ 加入想去</button>
        <button class="dark-btn dark-btn--cyan" @tap="handleUnlockRequest">✦ 立即点亮</button>
      </view>
      <text
        v-if="!unlitTarget.isProvinceFallback"
        class="locked-explore-link"
        @tap="openUnlitExplore"
      >
        先看看 {{ shortCityName(unlitTarget.city) }} 的实时天气与探索攻略 ›
      </text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import {
  addCityThought,
  deleteCityThought,
  fetchGuides,
  fetchPhotoWallPhotos,
  type FootprintMarker,
  type GuideSummaryItem,
  type PhotoWallItem,
  type ThoughtLogItem,
  type ThoughtMood,
} from '@/api'
import type { UnlitCityTarget } from '@/components/ChinaTechMap.vue'
import SmartPhoto from '@/components/SmartPhoto.vue'
import { getBaseCityName, normalizeCityShortKey } from '@/utils/chinaLocations'
import {
  formatShortDate,
  formatTagLabel,
  getTodayDateString,
  THOUGHT_MOOD_OPTIONS,
} from '@/utils/constants'
import { navigateTo, ROUTES } from '@/utils/router'

const props = defineProps<{
  litMarker: FootprintMarker | null
  wishlistMarker?: FootprintMarker | null
  unlitTarget: UnlitCityTarget | null
}>()

const emit = defineEmits<{
  (e: 'close-lit'): void
  (e: 'close-wishlist'): void
  (e: 'close-unlit'): void
  (e: 'request-unlock', target: UnlitCityTarget): void
  (e: 'request-wishlist', target: UnlitCityTarget): void
  (e: 'convert-wishlist', marker: FootprintMarker): void
  (e: 'remove-wishlist', marker: FootprintMarker): void
  (e: 'note-updated', payload: { footprintId: number; note: string | null; thoughtLogs: ThoughtLogItem[] }): void
}>()

const activeTab = ref<'photos' | 'thoughts' | 'guides'>('photos')
const loadingCityData = ref(false)
const cityPhotos = ref<PhotoWallItem[]>([])
const cityGuides = ref<GuideSummaryItem[]>([])

const thoughtLogs = ref<ThoughtLogItem[]>([])
const showAddThought = ref(false)
const draftNote = ref('')
const newThoughtDate = ref(getTodayDateString())
const newThoughtMood = ref<ThoughtMood>('happy')
const savingNote = ref(false)

function shortCityName(city: string): string {
  return normalizeCityShortKey(city)
}

async function loadCityHistory(marker: FootprintMarker): Promise<void> {
  loadingCityData.value = true
  cityPhotos.value = []
  cityGuides.value = []
  const targetCity = getBaseCityName(marker.city)

  const [photoRes, guideRes] = await Promise.allSettled([
    fetchPhotoWallPhotos({ city: targetCity, page: 1, page_size: 12 }, { showErrorToast: false }),
    fetchGuides({ city: targetCity, page: 1, page_size: 10 }, { showErrorToast: false }),
  ])

  if (props.litMarker?.footprint_id !== marker.footprint_id) return

  if (photoRes.status === 'fulfilled') {
    cityPhotos.value = photoRes.value.items
  }
  if (guideRes.status === 'fulfilled') {
    cityGuides.value = guideRes.value.items
  }
  loadingCityData.value = false
}

watch(
  () => props.litMarker,
  (marker) => {
    showAddThought.value = false
    draftNote.value = ''
    newThoughtDate.value = getTodayDateString()
    if (!marker) {
      cityPhotos.value = []
      cityGuides.value = []
      thoughtLogs.value = []
      return
    }
    activeTab.value = 'photos'
    thoughtLogs.value = marker.thought_logs ? [...marker.thought_logs] : []
    void loadCityHistory(marker)
  },
  { immediate: true },
)

function onThoughtDateChange(e: { detail: { value: string } }): void {
  newThoughtDate.value = e.detail.value
}

async function submitNewThought(): Promise<void> {
  if (!props.litMarker || savingNote.value) return
  const trimmed = draftNote.value.trim()
  if (!trimmed) {
    uni.showToast({ title: '请先写下一点旅途感想', icon: 'none' })
    return
  }
  savingNote.value = true
  try {
    const updated = await addCityThought(props.litMarker.footprint_id, {
      visited_date: newThoughtDate.value || null,
      mood: newThoughtMood.value,
      content: trimmed,
    })
    thoughtLogs.value = updated.thought_logs
    draftNote.value = ''
    showAddThought.value = false
    uni.showToast({ title: '感想已追加到时间轴', icon: 'success' })
    emit('note-updated', {
      footprintId: props.litMarker.footprint_id,
      note: updated.note,
      thoughtLogs: updated.thought_logs,
    })
  } catch {
    // 统一错误提示
  } finally {
    savingNote.value = false
  }
}

function removeThought(thoughtId: string): void {
  if (!props.litMarker || savingNote.value) return
  const fpId = props.litMarker.footprint_id
  uni.showModal({
    title: '删除感想',
    content: '确定要删除这条旅途感想记录吗？',
    confirmColor: '#DC2626',
    success: async (res) => {
      if (!res.confirm || savingNote.value) return
      savingNote.value = true
      try {
        const updated = await deleteCityThought(fpId, thoughtId)
        thoughtLogs.value = updated.thought_logs
        uni.showToast({ title: '已删除该条感想', icon: 'none' })
        emit('note-updated', {
          footprintId: fpId,
          note: updated.note,
          thoughtLogs: updated.thought_logs,
        })
      } catch {
        // 统一错误提示
      } finally {
        savingNote.value = false
      }
    },
  })
}

function openPhotoDetail(photoId: number): void {
  emit('close-lit')
  navigateTo(ROUTES.PHOTO_DETAIL, { query: { id: photoId } })
}

function openCityPhotoWall(): void {
  if (!props.litMarker) return
  const city = getBaseCityName(props.litMarker.city)
  emit('close-lit')
  navigateTo(ROUTES.PHOTO_WALL, { query: { city } })
}

function openGuideDetail(guideId: number): void {
  emit('close-lit')
  navigateTo(ROUTES.GUIDE_DETAIL, { query: { id: guideId } })
}

function openCityGuides(): void {
  if (!props.litMarker) return
  const city = getBaseCityName(props.litMarker.city)
  emit('close-lit')
  navigateTo(ROUTES.GUIDES, { query: { city } })
}

function openCityExplore(): void {
  if (!props.litMarker) return
  const city = getBaseCityName(props.litMarker.city)
  emit('close-lit')
  navigateTo(ROUTES.EXPLORE_DETAIL, { query: { city } })
}

function handleUnlockRequest(): void {
  if (!props.unlitTarget) return
  const target = props.unlitTarget
  emit('close-unlit')
  emit('request-unlock', target)
}

function handleWishlistRequest(): void {
  if (!props.unlitTarget) return
  const target = props.unlitTarget
  emit('close-unlit')
  emit('request-wishlist', target)
}

function handleConvertWishlist(): void {
  if (!props.wishlistMarker) return
  const marker = props.wishlistMarker
  emit('close-wishlist')
  emit('convert-wishlist', marker)
}

function handleRemoveWishlist(): void {
  if (!props.wishlistMarker) return
  const marker = props.wishlistMarker
  emit('close-wishlist')
  emit('remove-wishlist', marker)
}

function openWishlistExplore(): void {
  if (!props.wishlistMarker) return
  const city = getBaseCityName(props.wishlistMarker.city)
  emit('close-wishlist')
  navigateTo(ROUTES.EXPLORE_DETAIL, { query: { city } })
}

function openUnlitExplore(): void {
  if (!props.unlitTarget) return
  const city = getBaseCityName(props.unlitTarget.city)
  emit('close-unlit')
  navigateTo(ROUTES.EXPLORE_DETAIL, { query: { city } })
}
</script>

<style scoped lang="scss">
.memory-mask,
.locked-mask {
  background: rgba(2, 6, 23, 0.74);
  backdrop-filter: blur(8px);
}

.memory-sheet {
  width: 100%;
  max-width: 960rpx;
  max-height: 85vh;
  background: linear-gradient(180deg, #0C1A2E 0%, #07101E 100%);
  border-top: 1.5rpx solid rgba(56, 189, 248, 0.32);
  border-radius: 36rpx 36rpx 0 0;
  padding: 18rpx 30rpx calc(34rpx + env(safe-area-inset-bottom));
  display: flex;
  flex-direction: column;
  gap: 20rpx;
  overflow-y: auto;
  color: #E2E8F0;
}

.sheet-handle {
  width: 72rpx;
  height: 8rpx;
  border-radius: 999rpx;
  background: rgba(148, 163, 184, 0.35);
  align-self: center;
}

.memory-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16rpx;
}

.memory-header__left {
  display: flex;
  flex-direction: column;
  gap: 6rpx;
}

.lit-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 8rpx;
  padding: 6rpx 16rpx;
  border-radius: 999rpx;
  background: rgba(6, 182, 212, 0.16);
  border: 1rpx solid rgba(34, 211, 238, 0.4);
  font-size: 20rpx;
  font-weight: 600;
  color: #67E8F9;
  align-self: flex-start;
}

.lit-dot {
  width: 10rpx;
  height: 10rpx;
  border-radius: 999rpx;
  background: #22D3EE;
}

.memory-city-title {
  font-size: 38rpx;
  font-weight: 800;
  color: #F8FAFC;
}

.memory-city-meta {
  font-size: 22rpx;
  color: #94A3B8;
}

.close-btn {
  width: 58rpx;
  height: 58rpx;
  border-radius: 999rpx;
  background: rgba(148, 163, 184, 0.14);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #CBD5E1;
  font-size: 26rpx;
}

.seg-tabs {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10rpx;
  padding: 6rpx;
  border-radius: 999rpx;
  background: rgba(4, 10, 21, 0.85);
  border: 1rpx solid rgba(56, 189, 248, 0.16);
}

.seg-tab {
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
    background: linear-gradient(135deg, rgba(6, 182, 212, 0.3) 0%, rgba(37, 99, 235, 0.38) 100%);
    border: 1rpx solid rgba(56, 189, 248, 0.48);
    color: #ECFEFF;
  }
}

.tab-panel {
  display: flex;
  flex-direction: column;
  gap: 18rpx;
}

.panel-loading,
.panel-empty {
  padding: 40rpx 20rpx;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8rpx;
}

.panel-empty__icon {
  font-size: 52rpx;
}

.panel-empty__title {
  font-size: 27rpx;
  font-weight: 700;
  color: #F8FAFC;
}

.panel-empty__desc,
.panel-loading__text {
  font-size: 23rpx;
  color: #94A3B8;
}

.memory-photo-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16rpx;
}

.memory-photo-card {
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.memory-photo-title {
  font-size: 23rpx;
  color: #CBD5E1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.thought-card {
  padding: 20rpx;
  border-radius: 22rpx;
  background: rgba(8, 19, 36, 0.78);
  border: 1rpx solid rgba(56, 189, 248, 0.18);
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.thought-card__head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12rpx;
}

.thought-badge {
  font-size: 22rpx;
  font-weight: 700;
  color: #67E8F9;
}

.add-thought-link {
  font-size: 23rpx;
  font-weight: 700;
  color: #38BDF8;
}

.add-thought-box {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
  padding: 16rpx;
  border-radius: 18rpx;
  background: rgba(3, 9, 20, 0.75);
  border: 1rpx solid rgba(56, 189, 248, 0.24);
}

.thought-form-row {
  display: flex;
  align-items: center;
  gap: 12rpx;
}

.mini-picker {
  padding: 8rpx 16rpx;
  border-radius: 12rpx;
  background: rgba(15, 29, 49, 0.9);
  border: 1rpx solid rgba(56, 189, 248, 0.28);
  font-size: 22rpx;
  color: #E2E8F0;
  flex-shrink: 0;
}

.mood-scroll {
  flex: 1;
  white-space: nowrap;
}

.mood-row {
  display: inline-flex;
  gap: 8rpx;
}

.mood-pill {
  padding: 6rpx 14rpx;
  border-radius: 999rpx;
  background: rgba(15, 29, 49, 0.85);
  border: 1rpx solid rgba(148, 163, 184, 0.22);
  font-size: 21rpx;
  color: #CBD5E1;

  &.active {
    background: rgba(34, 211, 238, 0.24);
    border-color: #67E8F9;
    color: #ECFEFF;
  }
}

.dark-textarea {
  width: 100%;
  min-height: 150rpx;
  padding: 16rpx;
  border-radius: 16rpx;
  background: rgba(4, 10, 21, 0.9);
  border: 1rpx solid rgba(56, 189, 248, 0.22);
  color: #F8FAFC;
  font-size: 25rpx;
}

.thought-edit-ops {
  display: flex;
  gap: 14rpx;
}

.timeline-list {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
}

.timeline-item {
  padding: 16rpx;
  border-radius: 16rpx;
  background: rgba(4, 10, 21, 0.68);
  border-left: 4rpx solid #22D3EE;
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.timeline-item__top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10rpx;
}

.timeline-tags {
  display: flex;
  align-items: center;
  gap: 8rpx;
  flex-wrap: wrap;
}

.timeline-date {
  font-size: 21rpx;
  color: #67E8F9;
  font-weight: 700;
}

.timeline-chip {
  padding: 2rpx 10rpx;
  border-radius: 999rpx;
  background: rgba(56, 189, 248, 0.14);
  font-size: 20rpx;
  color: #BAE6FD;
}

.timeline-del {
  font-size: 21rpx;
  color: #F87171;
}

.thought-content {
  font-size: 26rpx;
  color: #E2E8F0;
  line-height: 1.65;
}

.thought-empty {
  font-size: 24rpx;
  color: #94A3B8;
  line-height: 1.55;
}

.memory-guide-list {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
}

.memory-guide-card {
  padding: 18rpx;
  border-radius: 18rpx;
  background: rgba(8, 19, 36, 0.8);
  border: 1rpx solid rgba(56, 189, 248, 0.18);
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.memory-guide-card__top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12rpx;
}

.memory-guide-title {
  font-size: 27rpx;
  font-weight: 700;
  color: #F8FAFC;
}

.guide-source-pill {
  padding: 4rpx 12rpx;
  border-radius: 999rpx;
  background: rgba(34, 211, 238, 0.16);
  color: #67E8F9;
  font-size: 20rpx;
}

.memory-guide-summary {
  font-size: 23rpx;
  color: #94A3B8;
}

.memory-guide-meta {
  display: flex;
  gap: 8rpx;
  font-size: 21rpx;
  color: #64748B;
}

.panel-actions {
  margin-top: 4rpx;
}

.dark-btn {
  flex: 1;
  height: 82rpx;
  border-radius: 20rpx;
  font-size: 26rpx;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;

  &--cyan {
    background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
    color: #FFFFFF;
  }

  &--wish {
    background: linear-gradient(135deg, rgba(245, 158, 11, 0.25) 0%, rgba(217, 119, 6, 0.35) 100%);
    border: 1rpx solid rgba(251, 191, 36, 0.55);
    color: #FEF3C7;
  }

  &--ghost {
    background: rgba(148, 163, 184, 0.14);
    border: 1rpx solid rgba(148, 163, 184, 0.28);
    color: #CBD5E1;
  }
}

.memory-footer {
  padding-top: 12rpx;
  border-top: 1rpx solid rgba(56, 189, 248, 0.14);
  text-align: center;
}

.footer-link {
  font-size: 25rpx;
  font-weight: 700;
  color: #38BDF8;
}

.locked-dialog {
  width: calc(100% - 64rpx);
  max-width: 660rpx;
  margin: auto;
  padding: 40rpx 32rpx 32rpx;
  border-radius: 32rpx;
  background: linear-gradient(180deg, #0E2038 0%, #071222 100%);
  border: 1.5rpx solid rgba(56, 189, 248, 0.32);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16rpx;
  text-align: center;

  &--wish {
    border-color: rgba(251, 191, 36, 0.45);
  }
}

.locked-icon-ring {
  width: 96rpx;
  height: 96rpx;
  border-radius: 999rpx;
  background: rgba(56, 189, 248, 0.14);
  border: 1.5rpx solid rgba(56, 189, 248, 0.35);
  display: flex;
  align-items: center;
  justify-content: center;

  &--wish {
    background: rgba(251, 191, 36, 0.18);
    border-color: rgba(251, 191, 36, 0.55);
  }
}

.locked-icon {
  font-size: 44rpx;
}

.locked-title {
  font-size: 32rpx;
  font-weight: 800;
  color: #F8FAFC;
}

.locked-city-name {
  font-size: 26rpx;
  font-weight: 700;
  color: #67E8F9;
}

.locked-desc {
  font-size: 24rpx;
  color: #94A3B8;
  line-height: 1.6;
}

.locked-actions {
  width: 100%;
  display: flex;
  gap: 14rpx;
  margin-top: 8rpx;
}

.locked-explore-link {
  margin-top: 6rpx;
  font-size: 23rpx;
  font-weight: 600;
  color: #38BDF8;
}
</style>
