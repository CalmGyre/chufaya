<template>
  <view class="cfy-page guides-page">
    <!-- 顶部语音写攻略深蓝主卡 -->
    <view class="voice-hero">
      <view class="voice-hero__top">
        <view>
          <text class="voice-eyebrow">VOICE TO TRAVEL GUIDE</text>
          <text class="voice-title">说一段经历，自动生成攻略</text>
          <text class="voice-desc">自动识别城市、天数、预算、标签与避坑贴士，一键沉淀 Markdown 攻略</text>
        </view>
      </view>
      <view class="voice-hero__actions">
        <button class="hero-btn hero-btn--solid" @tap="openVoiceModal">🎙 语音写攻略</button>
        <button class="hero-btn hero-btn--glass" @tap="openManualModal">✎ 手动新建</button>
      </view>
    </view>

    <!-- 搜索与筛选卡片 -->
    <view class="cfy-card filter-card">
      <view class="search-row">
        <input
          v-model="keyword"
          class="cfy-input search-input"
          maxlength="100"
          placeholder="搜索攻略标题、城市或正文关键词..."
          confirm-type="search"
          @confirm="triggerSearch"
        />
        <button class="cfy-btn-secondary search-btn" @tap="triggerSearch">搜索</button>
      </view>

      <view v-if="cityFilter" class="active-city-row">
        <text class="cfy-tag" @tap="clearCityFilter">城市筛选：{{ cityFilter }} ✕</text>
      </view>

      <scroll-view scroll-x class="cfy-chip-scroll">
        <view class="cfy-chip-row">
          <view class="cfy-chip" :class="{ active: statusFilter === '' }" @tap="setStatusFilter('')">
            <text>全部状态</text>
          </view>
          <view
            class="cfy-chip"
            :class="{ active: statusFilter === 'published' }"
            @tap="setStatusFilter('published')"
          >
            <text>已发布</text>
          </view>
          <view
            class="cfy-chip"
            :class="{ active: statusFilter === 'draft' }"
            @tap="setStatusFilter('draft')"
          >
            <text>草稿箱</text>
          </view>
          <view
            class="cfy-chip"
            :class="{ active: sourceFilter === 'voice' }"
            @tap="toggleSourceFilter('voice')"
          >
            <text>🎙 语音成稿</text>
          </view>
          <view
            class="cfy-chip"
            :class="{ active: sourceFilter === 'manual' }"
            @tap="toggleSourceFilter('manual')"
          >
            <text>✎ 手动撰写</text>
          </view>
        </view>
      </scroll-view>
    </view>

    <!-- 四态列表展示 -->
    <PageState
      :status="pageStatus"
      loading-text="正在加载你的旅游攻略库..."
      :skeleton-count="3"
      empty-icon="🎙"
      :empty-title="authStore.isLoggedIn ? '还没有旅游攻略' : '登录后管理个人旅游攻略'"
      :empty-desc="
        authStore.isLoggedIn
          ? '试着用“语音写攻略”口述一段旅途见闻，系统会自动提炼天数、预算与实用贴士。'
          : '登录后即可使用语音写攻略、追加口述段落并云端保存你的全部游记攻略。'
      "
      :empty-action-text="authStore.isLoggedIn ? '立即体验语音写攻略' : '前往登录'"
      error-title="旅游攻略加载失败"
      :error-message="errorMessage"
      :show-auth-action="authFailed"
      @retry="loadGuides(true)"
      @action="handleEmptyAction"
    >
      <view class="guide-list">
        <view
          v-for="item in guides"
          :key="item.id"
          class="cfy-card guide-card"
          @tap="openDetail(item.id)"
        >
          <view class="guide-card__head">
            <text class="guide-title">{{ item.title }}</text>
            <text
              class="cfy-tag"
              :class="item.status === 'published' ? 'cfy-tag--success' : 'cfy-tag--warning'"
            >
              {{ item.status === 'published' ? '已发布' : '草稿' }}
            </text>
          </view>

          <text v-if="item.summary" class="guide-summary">{{ item.summary }}</text>

          <view class="meta-pills">
            <text class="cfy-tag">{{ item.city }}</text>
            <text
              class="cfy-tag"
              :class="item.source_type === 'voice' ? 'cfy-tag--accent' : 'cfy-tag--muted'"
            >
              {{ item.source_type === 'voice' ? '🎙 语音成稿' : '✎ 手动' }}
            </text>
            <text v-if="item.days" class="meta-text">{{ item.days }}天</text>
            <text v-if="item.budget !== null" class="meta-text">¥{{ item.budget }}/人</text>
            <text v-if="item.companion_type" class="meta-text">
              {{ formatTagLabel(item.companion_type) }}
            </text>
          </view>

          <view v-if="item.tags.length > 0" class="tags-row">
            <text v-for="t in item.tags.slice(0, 4)" :key="t" class="tag-chip">#{{ t }}</text>
          </view>
        </view>

        <view v-if="hasMore" class="load-more-wrap">
          <button
            class="cfy-btn-secondary"
            :loading="loadingMore"
            :disabled="loadingMore"
            @tap="loadMore"
          >
            {{ loadingMore ? '加载中...' : '加载更多攻略' }}
          </button>
        </view>
      </view>
    </PageState>

    <!-- 语音写攻略弹窗 -->
    <view v-if="showVoiceModal" class="cfy-modal-mask" @tap="closeVoiceModal">
      <view class="cfy-modal-sheet" @tap.stop>
        <view class="cfy-modal-header">
          <text class="cfy-modal-title">🎙 语音写攻略</text>
          <text class="cfy-modal-close" @tap="closeVoiceModal">✕</text>
        </view>

        <view class="voice-controls">
          <button
            class="record-btn"
            :class="{ recording: isListening }"
            @tap="toggleSpeechInput"
          >
            {{ isListening ? `⏹ 停止语音识别 (${voiceDuration}s)` : '🎙 点击语音口述（支持浏览器语音）' }}
          </button>
          <text class="voice-hint">也可点击下方示例一键填充，或直接编辑转写口述文本</text>
          <scroll-view scroll-x class="cfy-chip-scroll">
            <view class="cfy-chip-row">
              <view
                v-for="sample in VOICE_SAMPLES"
                :key="sample.label"
                class="cfy-chip"
                @tap="applyVoiceSample(sample.text)"
              >
                <text>{{ sample.label }}</text>
              </view>
            </view>
          </scroll-view>
        </view>

        <view class="form-field">
          <text class="field-label">语音口述转写文本 *</text>
          <textarea
            v-model="voiceForm.transcript"
            class="cfy-textarea voice-textarea"
            maxlength="5000"
            placeholder="例如：这周末和朋友去成都玩了三天，人均花了1500块，去了大熊猫基地和人民公园鹤鸣茶社，提醒大家熊猫基地一定早点去..."
          />
        </view>

        <view class="two-col">
          <view class="form-field">
            <text class="field-label">自定义城市（留空自动识别）</text>
            <input v-model="voiceForm.city" class="cfy-input" maxlength="50" placeholder="自动识别" />
          </view>
          <view class="form-field">
            <text class="field-label">初始状态</text>
            <view class="seg-toggle">
              <text
                class="seg-item"
                :class="{ active: voiceForm.status === 'draft' }"
                @tap="voiceForm.status = 'draft'"
              >
                存为草稿
              </text>
              <text
                class="seg-item"
                :class="{ active: voiceForm.status === 'published' }"
                @tap="voiceForm.status = 'published'"
              >
                直接发布
              </text>
            </view>
          </view>
        </view>

        <view class="ai-toggle-row" @tap="voiceForm.use_ai_polish = !voiceForm.use_ai_polish">
          <text class="ai-toggle-label">✨ 启用 AI 润色（配置大模型 Key 时自动按 Day1/Day2 排版）</text>
          <text class="cfy-tag" :class="voiceForm.use_ai_polish ? 'cfy-tag--accent' : 'cfy-tag--muted'">
            {{ voiceForm.use_ai_polish ? '已开启' : '仅本地规则' }}
          </text>
        </view>

        <!-- 结构化解析预览卡片 -->
        <view v-if="voicePreview" class="preview-card">
          <view class="preview-card__head">
            <text class="preview-title">
              {{ voiceAiEnhanced ? '✨ AI 润色预览：' : '解析预览：' }}{{ voicePreview.title }}
            </text>
            <text class="cfy-tag cfy-tag--accent">{{ voicePreview.city }}</text>
          </view>
          <text class="preview-meta">
            {{ voicePreview.days ? `${voicePreview.days}天` : '天数待补' }} ·
            {{ voicePreview.budget !== null ? `人均 ¥${voicePreview.budget}` : '预算待补' }} ·
            标签：{{ voicePreview.tags.join(' / ') || '无' }}
          </text>
          <text class="preview-body">{{ voicePreview.content }}</text>
        </view>

        <view class="modal-btn-row">
          <button
            class="cfy-btn-secondary"
            :loading="voiceSubmitting"
            :disabled="voiceSubmitting"
            @tap="submitVoice(false)"
          >
            预览解析
          </button>
          <button
            class="cfy-btn-primary"
            :loading="voiceSubmitting"
            :disabled="voiceSubmitting"
            @tap="submitVoice(true)"
          >
            {{ voiceSubmitting ? '生成中...' : '生成并保存' }}
          </button>
        </view>
      </view>
    </view>

    <!-- 手动写攻略弹窗 -->
    <view v-if="showManualModal" class="cfy-modal-mask" @tap="closeManualModal">
      <view class="cfy-modal-sheet" @tap.stop>
        <view class="cfy-modal-header">
          <text class="cfy-modal-title">✎ 手动创建旅游攻略</text>
          <text class="cfy-modal-close" @tap="closeManualModal">✕</text>
        </view>

        <view class="form-field">
          <text class="field-label">攻略标题 *</text>
          <input v-model="manualForm.title" class="cfy-input" maxlength="100" placeholder="如：杭州西湖两日慢游指南" />
        </view>

        <view class="two-col">
          <view class="form-field">
            <text class="field-label">目标城市 *</text>
            <input v-model="manualForm.city" class="cfy-input" maxlength="50" placeholder="如：杭州市" />
          </view>
          <view class="form-field">
            <text class="field-label">省份（选填）</text>
            <input v-model="manualForm.province" class="cfy-input" maxlength="50" placeholder="如：浙江省" />
          </view>
        </view>

        <view class="two-col">
          <view class="form-field">
            <text class="field-label">行程天数</text>
            <input v-model="manualForm.days" class="cfy-input" type="number" placeholder="如：3" />
          </view>
          <view class="form-field">
            <text class="field-label">人均预算（元）</text>
            <input v-model="manualForm.budget" class="cfy-input" type="number" placeholder="如：1500" />
          </view>
        </view>

        <view class="form-field">
          <text class="field-label">同行方式</text>
          <scroll-view scroll-x class="cfy-chip-scroll">
            <view class="cfy-chip-row">
              <view
                v-for="opt in COMPANION_OPTIONS"
                :key="opt.value"
                class="cfy-chip"
                :class="{ active: manualForm.companion_type === opt.value }"
                @tap="manualForm.companion_type = opt.value"
              >
                <text>{{ opt.label }}</text>
              </view>
            </view>
          </scroll-view>
        </view>

        <view class="form-field">
          <text class="field-label">标签（逗号分隔）</text>
          <input v-model="manualForm.tagsText" class="cfy-input" placeholder="如：美食, 慢游, 拍照" />
        </view>

        <view class="form-field">
          <text class="field-label">攻略正文（支持 Markdown）*</text>
          <textarea
            v-model="manualForm.content"
            class="cfy-textarea voice-textarea"
            maxlength="20000"
            placeholder="写下你的行程路线、景点贴士、美食推荐与避坑经验..."
          />
        </view>

        <button class="cfy-btn-primary" :loading="manualSubmitting" :disabled="manualSubmitting" @tap="submitManual">
          {{ manualSubmitting ? '保存中...' : '保存攻略' }}
        </button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { onUnmounted, reactive, ref } from 'vue'
import { onLoad, onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import {
  createGuide,
  createGuideFromVoice,
  fetchGuides,
  type CompanionType,
  type GuideDetailItem,
  type GuideSourceType,
  type GuideStatus,
  type GuideSummaryItem,
} from '@/api'
import PageState, { type PageViewStatus } from '@/components/PageState.vue'
import { useAuthStore } from '@/stores/auth'
import {
  COMPANION_OPTIONS,
  extractErrorMessage,
  formatTagLabel,
  isAuthError,
  safeDecodeURIComponent,
} from '@/utils/constants'
import { createRequestSequencer, debounce } from '@/utils/debounce'
import { navigateTo, ROUTES } from '@/utils/router'

const VOICE_SAMPLES = [
  {
    label: '示例：成都3天美食游',
    text: '这周末和朋友去成都玩了三天，人均花了1500块。第一天早上八点冲大熊猫基地看花花，下午去人民公园鹤鸣茶社喝盖碗茶，晚上在奎星楼街吃老灶火锅和蛋烘糕。提醒大家熊猫基地一定要早起避开人流，下雨的话首选成都博物馆室内看展。',
  },
  {
    label: '示例：杭州2天西湖慢游',
    text: '国庆和对象去杭州玩了两天，人均预算1200元。强烈推荐清晨绕西湖断桥散步，中午吃片儿川和龙井虾仁，下午逛中国丝绸博物馆拍照非常出片，记得提前预约景区门票。',
  },
]

const authStore = useAuthStore()
const reqSeq = createRequestSequencer()

const pageStatus = ref<PageViewStatus>('loading')
const errorMessage = ref('')
const authFailed = ref(false)
const loadingMore = ref(false)

const keyword = ref('')
const cityFilter = ref('')
const statusFilter = ref<GuideStatus | ''>('')
const sourceFilter = ref<GuideSourceType | ''>('')

const guides = ref<GuideSummaryItem[]>([])
const page = ref(1)
const hasMore = ref(false)

const showVoiceModal = ref(false)
const voiceSubmitting = ref(false)
const voicePreview = ref<GuideDetailItem | null>(null)
const voiceAiEnhanced = ref(false)
const isListening = ref(false)
const voiceDuration = ref(0)
let timerHandle: ReturnType<typeof setInterval> | null = null
let speechRecognition: { start: () => void; stop: () => void } | null = null

const voiceForm = reactive<{
  transcript: string
  city: string
  status: GuideStatus
  use_ai_polish: boolean
}>({
  transcript: '',
  city: '',
  status: 'draft',
  use_ai_polish: true,
})

const showManualModal = ref(false)
const manualSubmitting = ref(false)
const manualForm = reactive<{
  title: string
  city: string
  province: string
  days: string
  budget: string
  companion_type: CompanionType
  tagsText: string
  content: string
}>({
  title: '',
  city: '',
  province: '',
  days: '3',
  budget: '',
  companion_type: 'friends',
  tagsText: '慢游, 美食',
  content: '',
})

async function loadGuides(resetPage = true): Promise<boolean> {
  if (!authStore.isLoggedIn) {
    guides.value = []
    authFailed.value = false
    errorMessage.value = ''
    pageStatus.value = 'empty'
    return true
  }

  const token = reqSeq.next()
  if (resetPage) {
    page.value = 1
    pageStatus.value = 'loading'
  }
  errorMessage.value = ''
  authFailed.value = false

  try {
    const res = await fetchGuides(
      {
        city: cityFilter.value || undefined,
        status: statusFilter.value || undefined,
        source_type: sourceFilter.value || undefined,
        q: keyword.value.trim() || undefined,
        page: page.value,
        page_size: 20,
      },
      { showErrorToast: false },
    )
    if (!reqSeq.isLatest(token)) return true
    guides.value = resetPage ? res.items : [...guides.value, ...res.items]
    hasMore.value = res.has_more
    pageStatus.value = guides.value.length > 0 ? 'ready' : 'empty'
    return true
  } catch (err) {
    if (!reqSeq.isLatest(token)) return false
    if (!resetPage && guides.value.length > 0) {
      uni.showToast({
        title: extractErrorMessage(err, '加载更多失败，请重试'),
        icon: 'none',
      })
      return false
    }
    authFailed.value = isAuthError(err)
    errorMessage.value = extractErrorMessage(err, '攻略列表加载失败')
    pageStatus.value = 'error'
    return false
  }
}

const triggerSearch = debounce(() => {
  void loadGuides(true)
}, 280)

async function loadMore(): Promise<void> {
  if (loadingMore.value || !hasMore.value) return
  loadingMore.value = true
  page.value += 1
  try {
    const ok = await loadGuides(false)
    if (!ok) {
      page.value = Math.max(1, page.value - 1)
    }
  } finally {
    loadingMore.value = false
  }
}

function clearCityFilter(): void {
  cityFilter.value = ''
  void loadGuides(true)
}

function setStatusFilter(val: GuideStatus | ''): void {
  if (statusFilter.value === val) return
  statusFilter.value = val
  void loadGuides(true)
}

function toggleSourceFilter(val: GuideSourceType): void {
  sourceFilter.value = sourceFilter.value === val ? '' : val
  void loadGuides(true)
}

function closeVoiceModal(): void {
  if (voiceSubmitting.value) return
  stopSpeech()
  showVoiceModal.value = false
}

function closeManualModal(): void {
  if (manualSubmitting.value) return
  showManualModal.value = false
}

function openVoiceModal(): void {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
    return
  }
  voicePreview.value = null
  showVoiceModal.value = true
}

function openManualModal(): void {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
    return
  }
  if (cityFilter.value && !manualForm.city) {
    manualForm.city = cityFilter.value
  }
  showManualModal.value = true
}

function applyVoiceSample(text: string): void {
  voiceForm.transcript = text
  voiceDuration.value = 38
}

function stopSpeech(): void {
  isListening.value = false
  if (timerHandle) {
    clearInterval(timerHandle)
    timerHandle = null
  }
  if (speechRecognition) {
    try {
      speechRecognition.stop()
    } catch {
      // ignore
    }
    speechRecognition = null
  }
}

function toggleSpeechInput(): void {
  if (isListening.value) {
    stopSpeech()
    return
  }

  // 尝试调用 H5 浏览器原生 Web Speech API（不支持时温和提示并支持手动输入/示例填充）
  const g = globalThis as unknown as {
    SpeechRecognition?: new () => Record<string, unknown>
    webkitSpeechRecognition?: new () => Record<string, unknown>
  }
  const SpeechCtor = g.SpeechRecognition || g.webkitSpeechRecognition
  if (!SpeechCtor) {
    uni.showToast({
      title: '当前环境不支持实时麦克风，可直接输入或点示例',
      icon: 'none',
    })
    return
  }

  const prefixText = voiceForm.transcript.trim()
  isListening.value = true
  voiceDuration.value = 1
  timerHandle = setInterval(() => {
    voiceDuration.value = Math.min(600, voiceDuration.value + 1)
    if (voiceDuration.value >= 600) {
      stopSpeech()
    }
  }, 1000)

  try {
    const rec = new SpeechCtor() as {
      lang: string
      continuous: boolean
      interimResults: boolean
      onresult: ((e: { results: ArrayLike<{ 0: { transcript: string } }> }) => void) | null
      onerror: (() => void) | null
      onend: (() => void) | null
      start: () => void
      stop: () => void
    }
    rec.lang = 'zh-CN'
    rec.continuous = true
    rec.interimResults = false
    rec.onresult = (event) => {
      let appended = ''
      for (let i = 0; i < event.results.length; i += 1) {
        appended += event.results[i][0].transcript
      }
      if (appended) {
        voiceForm.transcript = prefixText ? `${prefixText}\n${appended}` : appended
      }
    }
    rec.onerror = () => stopSpeech()
    rec.onend = () => stopSpeech()
    rec.start()
    speechRecognition = rec
  } catch {
    stopSpeech()
    uni.showToast({ title: '语音启动失败，请直接编辑口述文本', icon: 'none' })
  }
}

async function submitVoice(saveAsDraft: boolean): Promise<void> {
  if (voiceSubmitting.value) return
  stopSpeech()
  const transcript = voiceForm.transcript.trim()
  if (!transcript) {
    uni.showToast({ title: '请先输入或口述一段攻略内容', icon: 'none' })
    return
  }

  const clampedDuration = Math.min(600, Math.max(1, voiceDuration.value > 0 ? voiceDuration.value : 30))

  voiceSubmitting.value = true
  try {
    const res = await createGuideFromVoice({
      transcript,
      duration_sec: clampedDuration,
      city: voiceForm.city.trim() || null,
      status: voiceForm.status,
      use_ai_polish: voiceForm.use_ai_polish,
      save_as_draft: saveAsDraft,
    })

    if (!saveAsDraft) {
      voicePreview.value = res.parsed
      voiceAiEnhanced.value = Boolean(res.ai_enhanced)
      uni.showToast({
        title: res.ai_enhanced ? '✨ AI 润色解析成功，请确认保存' : '结构化解析成功，请确认后保存',
        icon: 'none',
      })
      return
    }

    showVoiceModal.value = false
    voiceForm.transcript = ''
    voicePreview.value = null
    uni.showToast({ title: '语音攻略已生成保存', icon: 'success' })
    await loadGuides(true)
    if (res.guide_id) {
      openDetail(res.guide_id)
    }
  } catch {
    // 错误已由统一网络拦截器提示
  } finally {
    voiceSubmitting.value = false
  }
}

async function submitManual(): Promise<void> {
  if (manualSubmitting.value) return
  if (!manualForm.title.trim() || !manualForm.city.trim() || !manualForm.content.trim()) {
    uni.showToast({ title: '请填写标题、目标城市与正文', icon: 'none' })
    return
  }

  let parsedDays: number | null = null
  if (manualForm.days.trim() !== '') {
    const num = Number(manualForm.days)
    if (!Number.isInteger(num) || num < 1 || num > 60) {
      uni.showToast({ title: '行程天数需为 1~60 的整数', icon: 'none' })
      return
    }
    parsedDays = num
  }

  let parsedBudget: number | null = null
  if (manualForm.budget.trim() !== '') {
    const num = Number(manualForm.budget)
    if (!Number.isInteger(num) || num < 0 || num > 1000000) {
      uni.showToast({ title: '人均预算需为 0~1000000 的整数', icon: 'none' })
      return
    }
    parsedBudget = num
  }

  const tags = Array.from(
    new Set(
      manualForm.tagsText
        .split(/[,，\s]+/)
        .map((s) => s.trim())
        .filter(Boolean),
    ),
  )
  if (tags.length > 10) {
    uni.showToast({ title: '标签数量最多支持 10 个', icon: 'none' })
    return
  }

  manualSubmitting.value = true
  try {
    const created = await createGuide({
      title: manualForm.title.trim(),
      city: manualForm.city.trim(),
      province: manualForm.province.trim() || null,
      days: parsedDays,
      budget: parsedBudget,
      companion_type: manualForm.companion_type,
      tags: tags.length > 0 ? tags : null,
      content: manualForm.content.trim(),
      status: 'published',
    })
    showManualModal.value = false
    manualForm.title = ''
    manualForm.content = ''
    uni.showToast({ title: '攻略创建成功', icon: 'success' })
    await loadGuides(true)
    openDetail(created.id)
  } catch {
    // 错误已由统一网络拦截器提示
  } finally {
    manualSubmitting.value = false
  }
}

function openDetail(guideId: number): void {
  navigateTo(ROUTES.GUIDE_DETAIL, { query: { id: guideId } })
}

function handleEmptyAction(): void {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
  } else {
    openVoiceModal()
  }
}

onLoad((query) => {
  if (query?.city) {
    cityFilter.value = safeDecodeURIComponent(String(query.city))
    voiceForm.city = cityFilter.value
    manualForm.city = cityFilter.value
  }
})

onShow(() => {
  void loadGuides(true)
})

onPullDownRefresh(async () => {
  await loadGuides(true)
  uni.stopPullDownRefresh()
})

onUnmounted(() => {
  stopSpeech()
})
</script>

<style scoped lang="scss">
.guides-page {
  display: flex;
  flex-direction: column;
  gap: 22rpx;
}

.voice-hero {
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

.voice-eyebrow {
  display: block;
  font-size: 20rpx;
  letter-spacing: 2rpx;
  color: #38BDF8;
  font-weight: 700;
}

.voice-title {
  display: block;
  margin-top: 6rpx;
  font-size: 35rpx;
  font-weight: 800;
  color: #F8FAFC;
}

.voice-desc {
  display: block;
  margin-top: 8rpx;
  font-size: 23rpx;
  color: #94A3B8;
  line-height: 1.5;
}

.voice-hero__actions {
  display: grid;
  grid-template-columns: 1.3fr 1fr;
  gap: 16rpx;
}

.hero-btn {
  height: 78rpx;
  border-radius: $cfy-radius-pill;
  font-size: 25rpx;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  line-height: 1;

  &::after {
    border: none;
  }

  &--solid {
    background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
    color: #FFFFFF;
    box-shadow: 0 8rpx 22rpx rgba(6, 182, 212, 0.34);
  }

  &--glass {
    background: rgba(148, 163, 184, 0.14);
    color: #E2E8F0;
    border: 1rpx solid rgba(56, 189, 248, 0.28);
  }
}

.filter-card {
  display: flex;
  flex-direction: column;
  gap: 18rpx;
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

.active-city-row {
  display: flex;
  align-items: center;
}

.guide-list {
  display: flex;
  flex-direction: column;
  gap: 18rpx;
}

.guide-card {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
}

.guide-card__head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12rpx;
}

.guide-title {
  flex: 1;
  font-size: 31rpx;
  font-weight: 800;
  color: $cfy-text-primary;
  line-height: 1.4;
}

.guide-summary {
  font-size: 25rpx;
  color: $cfy-text-secondary;
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.meta-pills {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12rpx;
}

.meta-text {
  font-size: 22rpx;
  color: $cfy-text-muted;
  font-weight: 600;
}

.tags-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10rpx;
}

.tag-chip {
  font-size: 21rpx;
  color: $cfy-primary;
  background-color: $cfy-primary-soft;
  padding: 4rpx 14rpx;
  border-radius: 999rpx;
}

.load-more-wrap {
  display: flex;
  justify-content: center;
  padding-top: 6rpx;
}

.voice-controls {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
}

.record-btn {
  height: 84rpx;
  border-radius: $cfy-radius-pill;
  background-color: $cfy-primary-soft;
  color: $cfy-primary;
  border: 2rpx dashed $cfy-primary;
  font-size: 26rpx;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;

  &::after {
    border: none;
  }

  &.recording {
    background-color: $cfy-danger-soft;
    color: $cfy-danger;
    border-color: $cfy-danger;
  }
}

.voice-hint {
  font-size: 22rpx;
  color: $cfy-text-muted;
}

.voice-textarea {
  min-height: 220rpx;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}

.field-label {
  font-size: 24rpx;
  font-weight: 600;
  color: $cfy-text-secondary;
}

.two-col {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16rpx;
}

.seg-toggle {
  height: 84rpx;
  padding: 8rpx;
  border-radius: $cfy-radius-md;
  background: $cfy-bg-muted;
  border: 1.5rpx solid $cfy-border;
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8rpx;
}

.seg-item {
  border-radius: 14rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24rpx;
  font-weight: 600;
  color: $cfy-text-secondary;

  &.active {
    background: linear-gradient(135deg, rgba(6, 182, 212, 0.2) 0%, rgba(37, 99, 235, 0.24) 100%);
    border: 1rpx solid rgba(56, 189, 248, 0.48);
    color: $cfy-primary;
    font-weight: 700;
  }
}

.preview-card {
  padding: 20rpx;
  border-radius: 20rpx;
  background: $cfy-primary-soft;
  border: 1rpx solid $cfy-border;
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}

.preview-card__head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12rpx;
}

.preview-title {
  flex: 1;
  font-size: 26rpx;
  font-weight: 800;
  color: $cfy-primary;
}

.preview-meta {
  font-size: 22rpx;
  color: $cfy-text-secondary;
}

.preview-body {
  font-size: 23rpx;
  color: $cfy-text-primary;
  line-height: 1.55;
  white-space: pre-wrap;
  max-height: 260rpx;
  overflow-y: auto;
}

.modal-btn-row {
  display: grid;
  grid-template-columns: 1fr 1.4fr;
  align-items: center;
  gap: 16rpx;

  button {
    width: 100%;
    height: 82rpx;
    min-height: 82rpx;
    margin: 0;
  }
}

.ai-toggle-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12rpx;
  padding: 14rpx 16rpx;
  border-radius: 16rpx;
  background: var(--cfy-bg-muted);
  border: 1rpx solid var(--cfy-border);
}

.ai-toggle-label {
  flex: 1;
  font-size: 22rpx;
  color: $cfy-text-secondary;
}
</style>
