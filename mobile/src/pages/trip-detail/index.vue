<template>
  <view class="cfy-page trip-detail-page">
    <PageState
      :status="pageStatus"
      loading-text="正在加载旅程时间轴..."
      :skeleton-count="3"
      empty-icon="🧭"
      empty-title="未找到该趟旅程"
      empty-desc="该旅程可能已被删除或参数缺失。"
      empty-action-text="返回记忆馆"
      error-title="旅程详情加载失败"
      :error-message="errorMessage"
      :show-auth-action="authFailed"
      @retry="loadDetail"
      @action="goBack"
    >
      <view v-if="trip" class="detail-wrap">
        <!-- 旅程头部主卡 -->
        <view class="trip-hero">
          <view class="hero-top">
            <text class="hero-title">{{ trip.title }}</text>
            <text
              class="status-badge"
              :class="{ done: trip.status === 'completed' }"
              @tap="toggleTripStatus"
            >
              {{ trip.status === 'ongoing' ? '🚀 进行中（点此结团）' : '✨ 已圆满' }}
            </text>
          </view>
          <text class="hero-meta">
            📅 {{ trip.start_date || '待定' }}{{ trip.end_date ? ` ~ ${trip.end_date}` : '' }}
            · 共 {{ trip.node_count }} 个打卡节点
          </text>
          <text v-if="trip.description" class="hero-desc">{{ trip.description }}</text>
          <view v-if="trip.cities.length > 0" class="city-row">
            <text v-for="c in trip.cities" :key="c" class="city-pill">📍 {{ normalizeCityShortKey(c) }}</text>
          </view>
        </view>

        <!-- Day 1 / Day 2 竖向行程时间轴 -->
        <view v-if="trip.days.length > 0" class="days-list">
          <view v-for="day in trip.days" :key="day.date" class="cfy-card day-card">
            <view class="day-head">
              <text class="day-badge">Day {{ day.day_index }}</text>
              <text class="day-date">{{ day.date }}</text>
              <text class="day-cities">{{ day.cities.map(normalizeCityShortKey).join(' → ') }}</text>
            </view>

            <view class="nodes-timeline">
              <view v-for="node in day.nodes" :key="node.id" class="node-item">
                <view class="node-dot" />
                <view class="node-body">
                  <view class="node-top">
                    <text class="node-loc">
                      {{ node.location_name }}
                      <text v-if="node.city" class="node-city"> · {{ normalizeCityShortKey(node.city) }}</text>
                    </text>
                    <text class="node-del" @tap="removeNode(node.id)">删除</text>
                  </view>
                  <text v-if="node.mood" class="node-mood">{{ formatTagLabel(node.mood) }}</text>
                  <text v-if="node.content" class="node-content">{{ node.content }}</text>
                </view>
              </view>
            </view>
          </view>
        </view>
        <view v-else class="cfy-card empty-nodes" @tap="openAddNode">
          <text class="empty-nodes__title">这条时间轴还没有打卡点</text>
          <text class="empty-nodes__desc">点击下方「＋ 添加打卡节点」，记录 Day 1 的第一站并自动点亮城市 ›</text>
        </view>

        <!-- 底部操作栏 -->
        <view class="footer-bar cfy-safe-bottom">
          <button class="cfy-btn-primary op-main" @tap="openAddNode">＋ 添加打卡节点</button>
          <button class="cfy-btn-danger op-del" @tap="confirmDeleteTrip">删除旅程</button>
        </view>
      </view>
    </PageState>

    <!-- 新增打卡节点弹窗 -->
    <view v-if="showNodeModal" class="cfy-modal-mask" @tap="showNodeModal = false">
      <view class="cfy-modal-sheet cfy-modal-sheet--sticky" @tap.stop>
        <view class="cfy-modal-header">
          <text class="cfy-modal-title">📍 添加时间轴打卡节点</text>
          <text class="cfy-modal-close" @tap="showNodeModal = false">✕</text>
        </view>

        <view class="cfy-modal-body">
          <view class="two-col">
            <view class="form-field">
              <text class="field-label">打卡日期 *</text>
              <picker mode="date" :value="nodeForm.record_date" @change="(e: any) => (nodeForm.record_date = e.detail.value)">
                <view class="cfy-input">{{ nodeForm.record_date }}</view>
              </picker>
            </view>
            <view class="form-field">
              <text class="field-label">所在城市 *</text>
              <input v-model="nodeForm.city" class="cfy-input" placeholder="如：大理 / 丽江" />
            </view>
          </view>

          <view class="form-field">
            <text class="field-label">具体景点 / 打卡地 *</text>
            <input v-model="nodeForm.location_name" class="cfy-input" placeholder="如：龙龛码头看日出" />
          </view>

          <view class="form-field">
            <text class="field-label">当下心情</text>
            <scroll-view scroll-x class="cfy-chip-scroll">
              <view class="cfy-chip-row">
                <view
                  v-for="m in NODE_MOODS"
                  :key="m.value"
                  class="cfy-chip"
                  :class="{ active: nodeForm.mood === m.value }"
                  @tap="nodeForm.mood = m.value"
                >
                  <text>{{ m.label }}</text>
                </view>
              </view>
            </scroll-view>
          </view>

          <view class="form-field">
            <text class="field-label">随记感想</text>
            <textarea
              v-model="nodeForm.content"
              class="cfy-textarea"
              maxlength="500"
              placeholder="写下这一站的风景、美食或有趣瞬间..."
            />
          </view>
        </view>

        <view class="cfy-modal-footer">
          <button class="cfy-btn-ghost cfy-modal-footer__cancel" @tap="showNodeModal = false">取消</button>
          <button
            class="cfy-btn-primary cfy-modal-footer__confirm"
            :loading="savingNode"
            :disabled="savingNode"
            @tap="submitNode"
          >
            {{ savingNode ? '保存中...' : '保存并联动点亮' }}
          </button>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import {
  addTripNode,
  deleteTrip,
  deleteTripNode,
  fetchTripDetail,
  updateTrip,
  type NodeMoodType,
  type TripDetailItem,
} from '@/api'
import PageState, { type PageViewStatus } from '@/components/PageState.vue'
import { normalizeCityShortKey } from '@/utils/chinaLocations'
import {
  extractErrorMessage,
  formatTagLabel,
  getTodayDateString,
  isAuthError,
} from '@/utils/constants'
import { navigateBack, ROUTES, switchTab } from '@/utils/router'

const NODE_MOODS: Array<{ value: NodeMoodType; label: string }> = [
  { value: 'happy', label: '😄 开心' },
  { value: 'amazed', label: '🤩 震撼' },
  { value: 'relaxed', label: '☕ 松弛' },
  { value: 'foodie', label: '🍜 满足' },
  { value: 'moved', label: '✨ 感动' },
  { value: 'tired', label: '😮‍💨 充实' },
]

const tripId = ref<number | null>(null)
const trip = ref<TripDetailItem | null>(null)
const pageStatus = ref<PageViewStatus>('loading')
const errorMessage = ref('')
const authFailed = ref(false)

const showNodeModal = ref(false)
const savingNode = ref(false)
const nodeForm = reactive<{
  record_date: string
  city: string
  location_name: string
  mood: NodeMoodType
  content: string
}>({
  record_date: getTodayDateString(),
  city: '',
  location_name: '',
  mood: 'happy',
  content: '',
})

async function loadDetail(): Promise<void> {
  if (!tripId.value) {
    pageStatus.value = 'empty'
    return
  }
  pageStatus.value = 'loading'
  errorMessage.value = ''
  authFailed.value = false
  try {
    trip.value = await fetchTripDetail(tripId.value, { showErrorToast: false })
    pageStatus.value = 'ready'
  } catch (err) {
    authFailed.value = isAuthError(err)
    errorMessage.value = extractErrorMessage(err, '无法加载旅程时间轴')
    pageStatus.value = 'error'
  }
}

function openAddNode(): void {
  nodeForm.record_date = trip.value?.start_date || getTodayDateString()
  nodeForm.city = trip.value?.cities[0] || ''
  nodeForm.location_name = ''
  nodeForm.content = ''
  showNodeModal.value = true
}

async function submitNode(): Promise<void> {
  if (!trip.value || savingNode.value) return
  if (!nodeForm.city.trim() || !nodeForm.location_name.trim()) {
    uni.showToast({ title: '请填写城市与具体打卡地', icon: 'none' })
    return
  }
  savingNode.value = true
  try {
    await addTripNode(trip.value.id, {
      record_date: nodeForm.record_date,
      city: nodeForm.city.trim(),
      location_name: nodeForm.location_name.trim(),
      mood: nodeForm.mood,
      content: nodeForm.content.trim() || null,
      auto_light_city: true,
    })
    showNodeModal.value = false
    uni.showToast({ title: '已添加节点并联动点亮城市', icon: 'success' })
    await loadDetail()
  } catch {
    // 统一错误提示
  } finally {
    savingNode.value = false
  }
}

async function removeNode(nodeId: number): Promise<void> {
  if (!trip.value) return
  try {
    await deleteTripNode(trip.value.id, nodeId)
    uni.showToast({ title: '已删除节点', icon: 'none' })
    await loadDetail()
  } catch {
    // 统一错误提示
  }
}

async function toggleTripStatus(): Promise<void> {
  if (!trip.value) return
  const next = trip.value.status === 'ongoing' ? 'completed' : 'ongoing'
  try {
    await updateTrip(trip.value.id, { status: next })
    uni.showToast({ title: next === 'completed' ? '🎉 旅程已圆满结团' : '已切换为进行中', icon: 'success' })
    await loadDetail()
  } catch {
    // 统一错误提示
  }
}

function confirmDeleteTrip(): void {
  if (!trip.value) return
  const id = trip.value.id
  uni.showModal({
    title: '删除旅程',
    content: '确定要删除这趟旅程及其时间轴节点吗？',
    confirmColor: '#DC2626',
    success: async (res) => {
      if (!res.confirm) return
      await deleteTrip(id)
      uni.showToast({ title: '旅程已删除', icon: 'none' })
      setTimeout(() => switchTab(ROUTES.FOOTPRINT), 500)
    },
  })
}

function goBack(): void {
  navigateBack()
}

onLoad((query) => {
  const id = Number(query?.id)
  if (Number.isFinite(id) && id > 0) tripId.value = id
  void loadDetail()
})
</script>

<style scoped lang="scss">
.trip-detail-page,
.detail-wrap,
.days-list {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}

.trip-hero {
  background: linear-gradient(145deg, rgba(13, 34, 59, 0.96) 0%, rgba(8, 19, 36, 0.98) 100%);
  border-radius: 30rpx;
  padding: 28rpx;
  border: 1rpx solid rgba(56, 189, 248, 0.28);
  color: #F8FAFC;
  display: flex;
  flex-direction: column;
  gap: 12rpx;
}

.hero-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12rpx;
}

.hero-title {
  font-size: 34rpx;
  font-weight: 800;
}

.status-badge {
  padding: 6rpx 16rpx;
  border-radius: 999rpx;
  background: rgba(6, 182, 212, 0.22);
  color: #67E8F9;
  font-size: 21rpx;
  font-weight: 700;

  &.done {
    background: rgba(16, 185, 129, 0.2);
    color: #34D399;
  }
}

.hero-meta,
.hero-desc {
  font-size: 23rpx;
  color: #CBD5E1;
}

.city-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8rpx;
}

.city-pill {
  padding: 4rpx 14rpx;
  border-radius: 999rpx;
  background: rgba(56, 189, 248, 0.16);
  color: #BAE6FD;
  font-size: 21rpx;
}

.day-card {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.day-head {
  display: flex;
  align-items: center;
  gap: 12rpx;
}

.day-badge {
  padding: 6rpx 16rpx;
  border-radius: 999rpx;
  background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
  color: #FFFFFF;
  font-size: 22rpx;
  font-weight: 800;
}

.day-date {
  font-size: 23rpx;
  color: $cfy-text-secondary;
  font-weight: 700;
}

.day-cities {
  margin-left: auto;
  font-size: 22rpx;
  color: $cfy-primary;
  font-weight: 700;
}

.nodes-timeline {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
  padding-left: 16rpx;
  border-left: 2rpx solid rgba(56, 189, 248, 0.35);
}

.node-item {
  position: relative;
  padding-left: 20rpx;
}

.node-dot {
  position: absolute;
  left: -25rpx;
  top: 12rpx;
  width: 16rpx;
  height: 16rpx;
  border-radius: 999rpx;
  background: #22D3EE;
  box-shadow: 0 0 10rpx rgba(34, 211, 238, 0.8);
}

.node-body {
  padding: 16rpx;
  border-radius: 18rpx;
  background: var(--cfy-bg-muted);
  display: flex;
  flex-direction: column;
  gap: 6rpx;
}

.node-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.node-loc {
  font-size: 26rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.node-city {
  font-size: 22rpx;
  font-weight: 500;
  color: $cfy-primary;
}

.node-del {
  font-size: 21rpx;
  color: $cfy-danger;
}

.node-mood {
  font-size: 21rpx;
  color: #FBBF24;
}

.node-content {
  font-size: 24rpx;
  color: $cfy-text-secondary;
  line-height: 1.55;
}

.empty-nodes {
  text-align: center;
  padding: 46rpx 24rpx;
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.empty-nodes__title {
  font-size: 27rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.empty-nodes__desc {
  font-size: 23rpx;
  color: $cfy-primary;
}

.footer-bar {
  display: flex;
  gap: 14rpx;
}

.op-main {
  flex: 2;
}

.op-del {
  flex: 1;
}

.two-col {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 14rpx;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.field-label {
  font-size: 23rpx;
  color: $cfy-text-secondary;
}
</style>
