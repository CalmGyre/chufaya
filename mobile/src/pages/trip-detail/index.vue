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
          <view class="hero-tools">
            <text class="hero-tool-chip" @tap="copyTripDiary">📋 复制复盘日记</text>
            <text
              class="hero-tool-chip hero-tool-chip--accent"
              @tap="handleGenerateGuide"
            >
              {{ generatingGuide ? '生成中...' : '📖 一键生成攻略' }}
            </text>
            <text class="hero-tool-chip" @tap="showLedger = !showLedger">
              💰 AA 账本{{ ledgerTotal > 0 ? ` ¥${ledgerTotal}` : '' }}
            </text>
          </view>
        </view>

        <!-- 💰 旅途 AA 记账本（按旅程离线持久化保存，自动算人均） -->
        <view v-if="showLedger" class="cfy-card ledger-card">
          <view class="ledger-head">
            <view>
              <text class="ledger-title">💰 旅途 AA 记账本</text>
              <text class="ledger-sub">离线保存 · 和搭子出行轻松平摊每一笔花销</text>
            </view>
            <view class="people-stepper">
              <text class="stepper-btn" @tap="changePeople(-1)">－</text>
              <text class="stepper-val">{{ ledgerPeople }}人</text>
              <text class="stepper-btn" @tap="changePeople(1)">＋</text>
            </view>
          </view>

          <view class="ledger-summary">
            <view class="ledger-stat">
              <text class="ledger-stat__lbl">总计支出</text>
              <text class="ledger-stat__num">¥{{ ledgerTotal }}</text>
            </view>
            <view class="ledger-stat">
              <text class="ledger-stat__lbl">人均 AA</text>
              <text class="ledger-stat__num ledger-stat__num--cyan">¥{{ ledgerPerPerson }}</text>
            </view>
          </view>

          <scroll-view scroll-x class="cfy-chip-scroll">
            <view class="cfy-chip-row">
              <view
                v-for="cat in LEDGER_CATEGORIES"
                :key="cat"
                class="cfy-chip"
                :class="{ active: ledgerForm.category === cat }"
                @tap="ledgerForm.category = cat"
              >
                <text>{{ cat }}</text>
              </view>
            </view>
          </scroll-view>

          <view class="ledger-add-row">
            <input
              v-model="ledgerForm.title"
              class="cfy-input ledger-title-input"
              maxlength="24"
              placeholder="项目（如：动车票 / 火锅）"
            />
            <input
              v-model="ledgerForm.amount"
              class="cfy-input ledger-amt-input"
              type="digit"
              placeholder="金额"
            />
            <button class="cfy-btn-secondary ledger-add-btn" @tap="addLedgerExpense">记一笔</button>
          </view>

          <view v-if="ledgerItems.length > 0" class="ledger-list">
            <view v-for="exp in ledgerItems" :key="exp.id" class="ledger-row">
              <view class="ledger-row__left">
                <text class="ledger-row__cat">{{ exp.category }}</text>
                <text class="ledger-row__name">{{ exp.title }}</text>
              </view>
              <view class="ledger-row__right">
                <text class="ledger-row__amt">¥{{ exp.amount }}</text>
                <text class="node-del" @tap="removeLedgerExpense(exp.id)">删除</text>
              </view>
            </view>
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
              <input v-model="nodeForm.city" class="cfy-input" placeholder="如：大理 / 桂林" />
            </view>
          </view>

          <view v-if="matchedNodeCities.length > 0" class="form-field">
            <text class="field-label">智能匹配全国城市（点击精准绑定星图坐标）</text>
            <scroll-view scroll-x class="cfy-chip-scroll">
              <view class="cfy-chip-row">
                <view
                  v-for="cityItem in matchedNodeCities"
                  :key="cityItem.adcode"
                  class="cfy-chip"
                  :class="{ active: nodeForm.city === cityItem.name }"
                  @tap="pickNodeCity(cityItem)"
                >
                  <text>{{ normalizeCityShortKey(cityItem.name) }} · {{ cityItem.province }}</text>
                </view>
              </view>
            </scroll-view>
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
import { computed, reactive, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import {
  addTripNode,
  deleteTrip,
  deleteTripNode,
  fetchTripDetail,
  generateGuideFromTrip,
  updateTrip,
  type NodeMoodType,
  type TripDetailItem,
} from '@/api'
import PageState, { type PageViewStatus } from '@/components/PageState.vue'
import type { ChinaCityShape } from '@/utils/chinaCityShapes'
import {
  normalizeCityShortKey,
  resolvePreciseCoord,
  searchChinaCities,
} from '@/utils/chinaLocations'
import {
  extractErrorMessage,
  formatTagLabel,
  getTodayDateString,
  isAuthError,
} from '@/utils/constants'
import { navigateBack, navigateTo, ROUTES, switchTab } from '@/utils/router'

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
const deletingTrip = ref(false)
const generatingGuide = ref(false)

interface TripExpenseItem {
  id: string
  category: string
  title: string
  amount: number
}

const LEDGER_CATEGORIES = ['🚄 交通', '🏨 住宿', '🍜 美食', '🎫 门票', '🛍 购物']
const showLedger = ref(false)
const ledgerPeople = ref(2)
const ledgerItems = ref<TripExpenseItem[]>([])
const ledgerForm = reactive({
  category: '🍜 美食',
  title: '',
  amount: '',
})

const ledgerTotal = computed(() =>
  Math.round(ledgerItems.value.reduce((acc, it) => acc + it.amount, 0) * 100) / 100,
)
const ledgerPerPerson = computed(() =>
  ledgerPeople.value > 0 ? Math.round((ledgerTotal.value / ledgerPeople.value) * 100) / 100 : ledgerTotal.value,
)

function getLedgerKey(id: number): string {
  return `chufaya_trip_ledger_${id}`
}

function loadLedger(id: number, companionType?: string | null): void {
  try {
    const raw = uni.getStorageSync(getLedgerKey(id))
    if (typeof raw === 'string' && raw.trim()) {
      const parsed = JSON.parse(raw) as { people?: number; items?: TripExpenseItem[] }
      if (typeof parsed.people === 'number' && parsed.people >= 1) ledgerPeople.value = parsed.people
      if (Array.isArray(parsed.items)) ledgerItems.value = parsed.items
      return
    }
  } catch {
    // ignore
  }
  ledgerPeople.value = companionType === 'solo' ? 1 : companionType === 'couple' ? 2 : 3
  ledgerItems.value = []
}

function persistLedger(): void {
  if (!tripId.value) return
  try {
    uni.setStorageSync(
      getLedgerKey(tripId.value),
      JSON.stringify({ people: ledgerPeople.value, items: ledgerItems.value }),
    )
  } catch {
    // ignore
  }
}

function changePeople(delta: number): void {
  ledgerPeople.value = Math.max(1, Math.min(30, ledgerPeople.value + delta))
  persistLedger()
}

function addLedgerExpense(): void {
  const amt = Number(ledgerForm.amount)
  if (!Number.isFinite(amt) || amt <= 0) {
    uni.showToast({ title: '请输入大于 0 的花销金额', icon: 'none' })
    return
  }
  const title = ledgerForm.title.trim() || ledgerForm.category.replace(/^\S+\s*/, '')
  ledgerItems.value.unshift({
    id: `exp_${Date.now()}`,
    category: ledgerForm.category,
    title,
    amount: Math.round(amt * 100) / 100,
  })
  ledgerForm.title = ''
  ledgerForm.amount = ''
  persistLedger()
}

function removeLedgerExpense(expId: string): void {
  ledgerItems.value = ledgerItems.value.filter((it) => it.id !== expId)
  persistLedger()
}

async function handleGenerateGuide(): Promise<void> {
  if (!trip.value || generatingGuide.value) return
  generatingGuide.value = true
  try {
    const guide = await generateGuideFromTrip(trip.value.id)
    uni.showToast({ title: '🎉 已生成图文攻略草稿', icon: 'success' })
    setTimeout(() => {
      navigateTo(ROUTES.GUIDE_DETAIL, { query: { id: guide.id } })
    }, 350)
  } catch {
    // 统一错误提示
  } finally {
    generatingGuide.value = false
  }
}
const nodeForm = reactive<{
  record_date: string
  province: string
  city: string
  lng: number | null
  lat: number | null
  location_name: string
  mood: NodeMoodType
  content: string
}>({
  record_date: getTodayDateString(),
  province: '',
  city: '',
  lng: null,
  lat: null,
  location_name: '',
  mood: 'happy',
  content: '',
})

const matchedNodeCities = computed(() => {
  const kw = nodeForm.city.trim()
  if (!kw) return []
  return searchChinaCities(kw, 8)
})

function pickNodeCity(cityItem: ChinaCityShape): void {
  nodeForm.province = cityItem.province
  nodeForm.city = cityItem.name
  nodeForm.lng = cityItem.lng
  nodeForm.lat = cityItem.lat
}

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
    loadLedger(trip.value.id, trip.value.companion_type)
    pageStatus.value = 'ready'
  } catch (err) {
    authFailed.value = isAuthError(err)
    errorMessage.value = extractErrorMessage(err, '无法加载旅程时间轴')
    pageStatus.value = 'error'
  }
}

function openAddNode(): void {
  nodeForm.record_date = trip.value?.start_date || getTodayDateString()
  nodeForm.province = ''
  nodeForm.city = trip.value?.cities[0] || ''
  nodeForm.lng = null
  nodeForm.lat = null
  nodeForm.location_name = ''
  nodeForm.content = ''
  showNodeModal.value = true
}

function copyTripDiary(): void {
  if (!trip.value) return
  const t = trip.value
  const lines: string[] = [
    `# ${t.title}`,
    `📅 ${t.start_date || '待定'}${t.end_date ? ` ~ ${t.end_date}` : ''} · 共 ${t.node_count} 站`,
  ]
  if (t.cities.length > 0) {
    lines.push(`📍 途经城市：${t.cities.map(normalizeCityShortKey).join(' → ')}`)
  }
  if (t.description) {
    lines.push('', t.description)
  }
  for (const day of t.days) {
    const cityStr = day.cities.map(normalizeCityShortKey).join(' → ')
    lines.push('', `## Day ${day.day_index} (${day.date})${cityStr ? ` · ${cityStr}` : ''}`)
    for (const node of day.nodes) {
      const moodPart = node.mood ? ` [${formatTagLabel(node.mood)}]` : ''
      const cityPart = node.city ? `（${normalizeCityShortKey(node.city)}）` : ''
      lines.push(`- **${node.location_name}**${cityPart}${moodPart}`)
      if (node.content) lines.push(`  ${node.content}`)
    }
  }
  if (ledgerTotal.value > 0) {
    lines.push(
      '',
      `💰 旅途总支出：¥${ledgerTotal.value}（${ledgerPeople.value} 人同行，人均 AA ¥${ledgerPerPerson.value}）`,
    )
  }
  lines.push('', '—— 记录于「出发鸭」旅途记忆馆 🐥')
  uni.setClipboardData({
    data: lines.join('\n'),
    success: () => uni.showToast({ title: '行程复盘日记已复制，快分享吧', icon: 'success' }),
  })
}

async function submitNode(): Promise<void> {
  if (!trip.value || savingNode.value) return
  const cityInput = nodeForm.city.trim()
  const locInput = nodeForm.location_name.trim()
  if (!cityInput || !locInput) {
    uni.showToast({ title: '请填写城市与具体打卡地', icon: 'none' })
    return
  }

  // 解析全国 370 城省市与精准坐标，确保任意国内城市都能联动点亮星图
  const matched = searchChinaCities(cityInput, 1)[0]
  const resolvedProvince = nodeForm.province.trim() || matched?.province || null
  const resolvedCity = matched?.name || cityInput
  const precise = resolvePreciseCoord(resolvedProvince || '', resolvedCity, locInput)
  const finalLng = nodeForm.lng ?? precise?.lng ?? matched?.lng ?? null
  const finalLat = nodeForm.lat ?? precise?.lat ?? matched?.lat ?? null

  savingNode.value = true
  try {
    await addTripNode(trip.value.id, {
      record_date: nodeForm.record_date,
      province: resolvedProvince,
      city: resolvedCity,
      lng: finalLng,
      lat: finalLat,
      location_name: locInput,
      mood: nodeForm.mood,
      content: nodeForm.content.trim() || null,
      auto_light_city: true,
    })
    showNodeModal.value = false
    uni.showToast({
      title: resolvedProvince ? `已添加节点并联动点亮 ${normalizeCityShortKey(resolvedCity)}` : '已添加打卡节点',
      icon: 'success',
    })
    await loadDetail()
  } catch {
    // 统一错误提示
  } finally {
    savingNode.value = false
  }
}

function removeNode(nodeId: number): void {
  if (!trip.value) return
  const currentTripId = trip.value.id
  uni.showModal({
    title: '删除打卡节点',
    content: '确定要删除这条行程节点记录吗？',
    confirmColor: '#DC2626',
    success: async (res) => {
      if (!res.confirm) return
      try {
        await deleteTripNode(currentTripId, nodeId)
        uni.showToast({ title: '已删除节点', icon: 'none' })
        await loadDetail()
      } catch {
        // 统一错误提示
      }
    },
  })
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
  if (!trip.value || deletingTrip.value) return
  const id = trip.value.id
  uni.showModal({
    title: '删除旅程',
    content: '确定要删除这趟旅程及其时间轴节点吗？',
    confirmColor: '#DC2626',
    success: async (res) => {
      if (!res.confirm || deletingTrip.value) return
      deletingTrip.value = true
      try {
        await deleteTrip(id)
        uni.showToast({ title: '旅程已删除', icon: 'none' })
        setTimeout(() => switchTab(ROUTES.FOOTPRINT), 500)
      } catch {
        // 统一错误提示
      } finally {
        deletingTrip.value = false
      }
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

.hero-tools {
  display: flex;
  flex-wrap: wrap;
  gap: 10rpx;
  margin-top: 6rpx;
}

.hero-tool-chip {
  padding: 8rpx 18rpx;
  border-radius: 999rpx;
  background: rgba(56, 189, 248, 0.18);
  border: 1rpx solid rgba(103, 232, 249, 0.36);
  color: #E0F2FE;
  font-size: 21rpx;
  font-weight: 700;

  &--accent {
    background: linear-gradient(135deg, rgba(6, 182, 212, 0.45) 0%, rgba(37, 99, 235, 0.55) 100%);
    border-color: rgba(103, 232, 249, 0.72);
    color: #FFFFFF;
  }
}

.ledger-card {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.ledger-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12rpx;
}

.ledger-title {
  display: block;
  font-size: 28rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.ledger-sub {
  display: block;
  font-size: 20rpx;
  color: $cfy-text-muted;
  margin-top: 2rpx;
}

.people-stepper {
  display: inline-flex;
  align-items: center;
  gap: 12rpx;
  padding: 6rpx 12rpx;
  border-radius: 999rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
}

.stepper-btn {
  width: 40rpx;
  height: 40rpx;
  border-radius: 999rpx;
  background: $cfy-primary-soft;
  color: $cfy-primary;
  font-size: 24rpx;
  font-weight: 800;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.stepper-val {
  font-size: 22rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.ledger-summary {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12rpx;
}

.ledger-stat {
  padding: 16rpx;
  border-radius: 18rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border-subtle;
  display: flex;
  flex-direction: column;
  gap: 4rpx;
}

.ledger-stat__lbl {
  font-size: 21rpx;
  color: $cfy-text-muted;
}

.ledger-stat__num {
  font-size: 32rpx;
  font-weight: 800;
  color: $cfy-text-primary;
  font-variant-numeric: tabular-nums;

  &--cyan {
    color: $cfy-primary;
  }
}

.ledger-add-row {
  display: flex;
  align-items: center;
  gap: 10rpx;
}

.ledger-title-input {
  flex: 1.5;
  height: 76rpx;
  min-height: 76rpx;
}

.ledger-amt-input {
  flex: 1;
  height: 76rpx;
  min-height: 76rpx;
}

.ledger-add-btn {
  height: 76rpx;
  min-height: 76rpx;
  padding: 0 22rpx;
  font-size: 23rpx;
  margin: 0;
}

.ledger-list {
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}

.ledger-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12rpx;
  padding: 12rpx 16rpx;
  border-radius: 14rpx;
  background: $cfy-bg-muted;
}

.ledger-row__left,
.ledger-row__right {
  display: flex;
  align-items: center;
  gap: 10rpx;
}

.ledger-row__cat {
  font-size: 21rpx;
  color: $cfy-primary;
  font-weight: 700;
}

.ledger-row__name {
  font-size: 24rpx;
  color: $cfy-text-primary;
}

.ledger-row__amt {
  font-size: 25rpx;
  font-weight: 800;
  color: $cfy-text-primary;
  font-variant-numeric: tabular-nums;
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
  align-items: center;
  gap: 14rpx;
}

.op-main {
  flex: 2;
  height: 82rpx;
  min-height: 82rpx;
  margin: 0;
}

.op-del {
  flex: 1;
  height: 82rpx;
  min-height: 82rpx;
  margin: 0;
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
