<template>
  <view class="cfy-page guide-detail-page">
    <PageState
      :status="pageStatus"
      loading-text="正在加载攻略详情..."
      :skeleton-count="3"
      empty-icon="📄"
      empty-title="未找到该篇旅游攻略"
      empty-desc="该攻略可能已被删除或链接参数缺失。"
      empty-action-text="返回攻略列表"
      error-title="攻略详情加载失败"
      :error-message="errorMessage"
      :show-auth-action="authFailed"
      @retry="loadDetail"
      @action="goBackList"
    >
      <view v-if="guide" class="detail-wrap">
        <!-- 攻略头部信息卡 -->
        <view class="cfy-card head-card">
          <view class="badges-row">
            <text class="cfy-tag">{{ guide.province ? `${guide.province} · ` : '' }}{{ guide.city }}</text>
            <text
              class="cfy-tag"
              :class="guide.source_type === 'voice' ? 'cfy-tag--accent' : 'cfy-tag--muted'"
            >
              {{ guide.source_type === 'voice' ? '🎙 语音成稿' : '✎ 手动撰写' }}
            </text>
            <text
              class="cfy-tag"
              :class="guide.status === 'published' ? 'cfy-tag--success' : 'cfy-tag--warning'"
            >
              {{ guide.status === 'published' ? '已发布' : '草稿' }}
            </text>
          </view>

          <text class="detail-title">{{ guide.title }}</text>
          <text v-if="guide.summary" class="detail-summary">{{ guide.summary }}</text>

          <view class="info-grid">
            <view class="info-cell">
              <text class="info-label">行程天数</text>
              <text class="info-val">{{ guide.days ? `${guide.days} 天` : '未指定' }}</text>
            </view>
            <view class="info-cell">
              <text class="info-label">人均预算</text>
              <text class="info-val">{{ guide.budget !== null ? `¥${guide.budget}` : '未指定' }}</text>
            </view>
            <view class="info-cell">
              <text class="info-label">同行方式</text>
              <text class="info-val">
                {{ guide.companion_type ? formatTagLabel(guide.companion_type) : '不限' }}
              </text>
            </view>
          </view>

          <view v-if="guide.tags.length > 0" class="tags-row">
            <text v-for="tag in guide.tags" :key="tag" class="tag-pill">#{{ tag }}</text>
          </view>

          <!-- 一键分享给搭子 & 复制 Markdown -->
          <view class="share-strip">
            <text class="share-chip" @tap="copyGuideMarkdown">📋 复制 Markdown</text>
            <text v-if="!isSharedReadOnly" class="share-chip share-chip--accent" @tap="handleShareGuide">
              🔗 生成只读分享链接
            </text>
            <text v-if="!isSharedReadOnly" class="share-chip" @tap="openAttachPhotosModal">
              🖼 关联城市配图 ({{ guide.attached_photos?.length || 0 }})
            </text>
          </view>
        </view>

        <!-- 攻略图文插图画廊 -->
        <view v-if="guide.attached_photos && guide.attached_photos.length > 0" class="cfy-card gallery-card">
          <text class="block-title">🖼 旅途实拍配图</text>
          <scroll-view scroll-x class="gallery-scroll">
            <view class="gallery-row">
              <view
                v-for="p in guide.attached_photos"
                :key="p.id"
                class="gallery-item"
                @tap="previewAttachedPhoto(p.image_url || p.thumb_url)"
              >
                <SmartPhoto
                  :src="p.thumb_url || p.image_url"
                  :label="p.title || p.location_name || guide.city"
                  height="180rpx"
                  radius="16rpx"
                />
                <text class="gallery-cap">{{ p.title || p.location_name || '实拍美图' }}</text>
              </view>
            </view>
          </scroll-view>
        </view>

        <!-- 核心亮点 -->
        <view v-if="guide.highlights.length > 0" class="cfy-card highlights-card">
          <text class="block-title">✦ 攻略亮点与贴士</text>
          <view class="highlight-list">
            <view v-for="(hl, idx) in guide.highlights" :key="idx" class="highlight-item">
              <text class="hl-dot">•</text>
              <text class="hl-text">{{ hl }}</text>
            </view>
          </view>
        </view>

        <!-- 结构化 Markdown 正文渲染 -->
        <view class="cfy-card content-card">
          <view class="content-card__head">
            <text class="block-title">攻略正文</text>
            <text v-if="guide.voice_duration_sec" class="voice-dur">
              累计语音 {{ guide.voice_duration_sec }}s
            </text>
          </view>
          <view class="md-lines">
            <view
              v-for="(line, idx) in parsedLines"
              :key="idx"
              class="md-line"
              :class="`md-line--${line.type}`"
            >
              <text>{{ line.text }}</text>
            </view>
          </view>
        </view>

        <!-- 原始语音转写稿（可展开查看） -->
        <view v-if="guide.voice_transcript" class="cfy-card transcript-card">
          <view class="transcript-head" @tap="showTranscript = !showTranscript">
            <text class="block-title">🎙 原始语音转写稿</text>
            <text class="toggle-text">{{ showTranscript ? '收起 ▴' : '展开 ▾' }}</text>
          </view>
          <text v-if="showTranscript" class="transcript-text">{{ guide.voice_transcript }}</text>
        </view>

        <!-- 底部操作栏（只读分享模式隐藏编辑按钮） -->
        <view v-if="!isSharedReadOnly" class="ops-bar cfy-safe-bottom">
          <button
            class="cfy-btn-primary op-btn"
            :disabled="working"
            @tap="showAppendModal = true"
          >
            🎙 追加语音
          </button>
          <button class="cfy-btn-secondary op-btn" :disabled="working" @tap="togglePublishStatus">
            {{ guide.status === 'published' ? '转为草稿' : '立即发布' }}
          </button>
          <button class="cfy-btn-ghost op-btn" :disabled="working" @tap="openEditModal">编辑</button>
          <button class="cfy-btn-danger op-btn" :disabled="working" @tap="confirmDelete">删除</button>
        </view>
      </view>
    </PageState>

    <!-- 追加语音口述段落弹窗 -->
    <view v-if="showAppendModal" class="cfy-modal-mask" @tap="closeAppendModal">
      <view class="cfy-modal-sheet" @tap.stop>
        <view class="cfy-modal-header">
          <text class="cfy-modal-title">🎙 追加语音口述段落</text>
          <text class="cfy-modal-close" @tap="closeAppendModal">✕</text>
        </view>

        <view class="form-field">
          <button
            class="append-rec-btn"
            :class="{ recording: isAppendListening }"
            @tap="toggleAppendSpeech"
          >
            {{ isAppendListening ? '⏹ 停止语音识别' : '🎙 点击实时语音口述补充' }}
          </button>
        </view>

        <view class="form-field">
          <text class="field-label">段落小标题（选填）</text>
          <input
            v-model="appendForm.section_title"
            class="cfy-input"
            maxlength="50"
            placeholder="如：交通与避坑补充"
          />
        </view>

        <view class="form-field">
          <text class="field-label">新增语音转写内容 *</text>
          <textarea
            v-model="appendForm.transcript"
            class="cfy-textarea"
            maxlength="5000"
            placeholder="口述或输入要补充的美食、交通或避坑经验..."
          />
        </view>

        <button class="cfy-btn-primary" :loading="working" :disabled="working" @tap="submitAppendVoice">
          {{ working ? '追加中...' : '确认追加到攻略' }}
        </button>
      </view>
    </view>

    <!-- 编辑攻略弹窗 -->
    <view v-if="showEditModal" class="cfy-modal-mask" @tap="closeEditModal">
      <view class="cfy-modal-sheet" @tap.stop>
        <view class="cfy-modal-header">
          <text class="cfy-modal-title">编辑旅游攻略</text>
          <text class="cfy-modal-close" @tap="closeEditModal">✕</text>
        </view>

        <view class="form-field">
          <text class="field-label">攻略标题 *</text>
          <input v-model="editForm.title" class="cfy-input" maxlength="100" />
        </view>

        <view class="form-field">
          <text class="field-label">摘要</text>
          <input v-model="editForm.summary" class="cfy-input" maxlength="300" />
        </view>

        <view class="form-field">
          <text class="field-label">攻略正文 *</text>
          <textarea v-model="editForm.content" class="cfy-textarea edit-textarea" maxlength="20000" />
        </view>

        <button class="cfy-btn-primary" :loading="working" :disabled="working" @tap="submitEdit">
          {{ working ? '保存中...' : '保存修改' }}
        </button>
      </view>
    </view>

    <!-- 关联城市照片墙插图弹窗 -->
    <view v-if="showAttachModal" class="cfy-modal-mask" @tap="showAttachModal = false">
      <view class="cfy-modal-sheet cfy-modal-sheet--sticky" @tap.stop>
        <view class="cfy-modal-header">
          <text class="cfy-modal-title">🖼 为攻略选择实拍配图</text>
          <text class="cfy-modal-close" @tap="showAttachModal = false">✕</text>
        </view>
        <view class="cfy-modal-body">
          <text v-if="loadingAttachPhotos" class="empty-pick-tip">正在加载该城市照片墙...</text>
          <view v-else-if="cityPhotoCandidates.length > 0" class="pick-photo-grid">
            <view
              v-for="p in cityPhotoCandidates"
              :key="p.id"
              class="pick-photo-card"
              :class="{ selected: selectedPhotoIds.includes(p.id) }"
              @tap="toggleSelectPhoto(p.id)"
            >
              <SmartPhoto :src="p.thumb_url || p.image_url" :label="p.title || p.city" height="160rpx" radius="14rpx" />
              <text class="pick-check">{{ selectedPhotoIds.includes(p.id) ? '✓ 已选' : '选择' }}</text>
            </view>
          </view>
          <text v-else class="empty-pick-tip">该城市照片墙还没有照片，去照片墙上传后再来配图吧～</text>
        </view>
        <view class="cfy-modal-footer">
          <button class="cfy-btn-ghost cfy-modal-footer__cancel" @tap="showAttachModal = false">取消</button>
          <button class="cfy-btn-primary cfy-modal-footer__confirm" :loading="working" @tap="saveAttachedPhotos">
            保存配图 ({{ selectedPhotoIds.length }})
          </button>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onUnmounted, reactive, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import {
  appendVoiceToGuide,
  deleteGuide,
  fetchGuideDetail,
  fetchPhotoWallPhotos,
  fetchSharedGuide,
  shareGuide,
  updateGuide,
  type GuideDetailItem,
  type PhotoWallItem,
} from '@/api'
import PageState, { type PageViewStatus } from '@/components/PageState.vue'
import SmartPhoto from '@/components/SmartPhoto.vue'
import { useAuthStore } from '@/stores/auth'
import { isNativeAndroidApp } from '@/utils/appUpdater'
import { getBaseCityName } from '@/utils/chinaLocations'
import { extractErrorMessage, formatTagLabel, isAuthError } from '@/utils/constants'
import { navigateBack, navigateTo, ROUTES } from '@/utils/router'

const authStore = useAuthStore()

const guideId = ref<number | null>(null)
const shareCodeParam = ref('')
const isSharedReadOnly = computed(() => Boolean(shareCodeParam.value) && !guideId.value)
const guide = ref<GuideDetailItem | null>(null)
const pageStatus = ref<PageViewStatus>('loading')
const errorMessage = ref('')
const authFailed = ref(false)
const working = ref(false)
const showTranscript = ref(false)

const showAppendModal = ref(false)
const isAppendListening = ref(false)
const appendDurationSec = ref(0)
let appendTimer: ReturnType<typeof setInterval> | null = null
let appendRecognition: { start: () => void; stop: () => void } | null = null
const appendForm = reactive({
  section_title: '',
  transcript: '',
})

const showAttachModal = ref(false)
const loadingAttachPhotos = ref(false)
const cityPhotoCandidates = ref<PhotoWallItem[]>([])
const selectedPhotoIds = ref<number[]>([])

const showEditModal = ref(false)
const editForm = reactive({
  title: '',
  summary: '',
  content: '',
})

const parsedLines = computed(() => {
  const raw = guide.value?.content || ''
  return raw
    .split('\n')
    .map((line) => line.trim())
    .filter((line) => line.length > 0)
    .map((line) => {
      if (line.startsWith('### ')) return { type: 'h3', text: line.slice(4) }
      if (line.startsWith('## ')) return { type: 'h2', text: line.slice(3) }
      if (line.startsWith('# ')) return { type: 'h1', text: line.slice(2) }
      if (line.startsWith('- ') || line.startsWith('* ')) {
        return { type: 'bullet', text: `• ${line.slice(2)}` }
      }
      return { type: 'p', text: line }
    })
})

async function loadDetail(): Promise<void> {
  if (shareCodeParam.value && !guideId.value) {
    pageStatus.value = 'loading'
    errorMessage.value = ''
    authFailed.value = false
    try {
      guide.value = await fetchSharedGuide(shareCodeParam.value, { showErrorToast: false })
      pageStatus.value = 'ready'
    } catch (err) {
      errorMessage.value = extractErrorMessage(err, '该分享攻略不存在或已取消发布')
      pageStatus.value = 'error'
    }
    return
  }

  if (!authStore.isLoggedIn) {
    authFailed.value = true
    errorMessage.value = '请先登录后查看攻略详情'
    pageStatus.value = 'error'
    return
  }

  if (!guideId.value) {
    pageStatus.value = 'empty'
    return
  }

  pageStatus.value = 'loading'
  errorMessage.value = ''
  authFailed.value = false

  try {
    guide.value = await fetchGuideDetail(guideId.value, { showErrorToast: false })
    pageStatus.value = 'ready'
  } catch (err) {
    authFailed.value = isAuthError(err)
    errorMessage.value = extractErrorMessage(err, '攻略详情加载失败')
    pageStatus.value = 'error'
  }
}

function stopAppendSpeech(): void {
  isAppendListening.value = false
  if (appendTimer) {
    clearInterval(appendTimer)
    appendTimer = null
  }
  if (appendRecognition) {
    try {
      appendRecognition.stop()
    } catch {
      // ignore
    }
    appendRecognition = null
  }
}

function toggleAppendSpeech(): void {
  if (isAppendListening.value) {
    stopAppendSpeech()
    return
  }
  const g = globalThis as unknown as {
    SpeechRecognition?: new () => Record<string, unknown>
    webkitSpeechRecognition?: new () => Record<string, unknown>
  }
  const Ctor = g.SpeechRecognition || g.webkitSpeechRecognition
  if (!Ctor) {
    uni.showToast({ title: '当前环境不支持实时麦克风，可直接输入文本', icon: 'none' })
    return
  }
  const prefixText = appendForm.transcript.trim()
  try {
    const rec = new Ctor() as {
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
      let text = ''
      for (let i = 0; i < event.results.length; i += 1) {
        text += event.results[i][0].transcript
      }
      if (text) appendForm.transcript = prefixText ? `${prefixText}\n${text}` : text
    }
    rec.onerror = () => stopAppendSpeech()
    rec.onend = () => stopAppendSpeech()
    isAppendListening.value = true
    appendDurationSec.value = 1
    appendTimer = setInterval(() => {
      appendDurationSec.value = Math.min(600, appendDurationSec.value + 1)
    }, 1000)
    rec.start()
    appendRecognition = rec
  } catch {
    stopAppendSpeech()
  }
}

onUnmounted(() => stopAppendSpeech())

function copyGuideMarkdown(): void {
  if (!guide.value) return
  const text = `${guide.value.title}\n\n${guide.value.content}`
  uni.setClipboardData({
    data: text,
    success: () => uni.showToast({ title: '攻略 Markdown 已复制，快发给搭子吧', icon: 'success' }),
  })
}

async function handleShareGuide(): Promise<void> {
  if (!guide.value || working.value) return
  working.value = true
  try {
    const res = await shareGuide(guide.value.id)
    guide.value.share_code = res.share_code
    guide.value.status = 'published'
    let shareText = `【出发鸭旅游攻略】${guide.value.title}\n分享码：${res.share_code}`
    // #ifdef H5
    const origin = typeof window !== 'undefined' ? window.location.origin : ''
    const isLocalOrigin = /localhost|127\.0\.0\.1|^capacitor:|^file:/i.test(origin)
    if (!isNativeAndroidApp() && origin && !isLocalOrigin) {
      shareText = `${origin}/#/pages/guide-detail/index?share=${res.share_code}`
    }
    // #endif
    uni.setClipboardData({
      data: shareText,
      success: () => uni.showToast({ title: '攻略分享信息已复制！', icon: 'success' }),
    })
  } catch {
    // 统一错误提示
  } finally {
    working.value = false
  }
}

async function openAttachPhotosModal(): Promise<void> {
  if (!guide.value) return
  selectedPhotoIds.value = [...(guide.value.photo_ids || [])]
  cityPhotoCandidates.value = []
  loadingAttachPhotos.value = true
  showAttachModal.value = true
  try {
    const res = await fetchPhotoWallPhotos(
      { city: getBaseCityName(guide.value.city), page: 1, page_size: 30 },
      { showErrorToast: false },
    )
    cityPhotoCandidates.value = res.items
  } catch {
    cityPhotoCandidates.value = []
  } finally {
    loadingAttachPhotos.value = false
  }
}

function toggleSelectPhoto(photoId: number): void {
  const idx = selectedPhotoIds.value.indexOf(photoId)
  if (idx >= 0) {
    selectedPhotoIds.value.splice(idx, 1)
  } else if (selectedPhotoIds.value.length < 12) {
    selectedPhotoIds.value.push(photoId)
  } else {
    uni.showToast({ title: '单篇攻略最多关联 12 张配图', icon: 'none' })
  }
}

async function saveAttachedPhotos(): Promise<void> {
  if (!guide.value || working.value) return
  working.value = true
  try {
    guide.value = await updateGuide(guide.value.id, { photo_ids: selectedPhotoIds.value })
    showAttachModal.value = false
    uni.showToast({ title: '攻略配图已更新', icon: 'success' })
  } catch {
    // 统一错误提示
  } finally {
    working.value = false
  }
}

function previewAttachedPhoto(url: string | null): void {
  if (!url) return
  const urls = (guide.value?.attached_photos || [])
    .map((p) => p.image_url || p.thumb_url)
    .filter((u): u is string => Boolean(u))
  uni.previewImage({ urls: urls.length > 0 ? urls : [url], current: url })
}

function closeAppendModal(): void {
  if (working.value) return
  stopAppendSpeech()
  showAppendModal.value = false
}

function closeEditModal(): void {
  if (working.value) return
  showEditModal.value = false
}

async function submitAppendVoice(): Promise<void> {
  if (!guide.value || working.value) return
  if (!appendForm.transcript.trim()) {
    uni.showToast({ title: '请输入要追加的语音文本', icon: 'none' })
    return
  }

  working.value = true
  try {
    guide.value = await appendVoiceToGuide(guide.value.id, {
      transcript: appendForm.transcript.trim(),
      section_title: appendForm.section_title.trim() || null,
      duration_sec: Math.max(1, appendDurationSec.value || 15),
    })
    showAppendModal.value = false
    appendForm.section_title = ''
    appendForm.transcript = ''
    appendDurationSec.value = 0
    uni.showToast({ title: '已追加语音段落', icon: 'success' })
  } catch {
    // 错误已由统一网络拦截器提示
  } finally {
    working.value = false
  }
}

async function togglePublishStatus(): Promise<void> {
  if (!guide.value || working.value) return
  working.value = true
  try {
    const nextStatus = guide.value.status === 'published' ? 'draft' : 'published'
    guide.value = await updateGuide(guide.value.id, { status: nextStatus })
    uni.showToast({
      title: nextStatus === 'published' ? '攻略已发布' : '已切换为草稿',
      icon: 'success',
    })
  } catch {
    // 错误已由统一网络拦截器提示
  } finally {
    working.value = false
  }
}

function openEditModal(): void {
  if (!guide.value || working.value) return
  editForm.title = guide.value.title
  editForm.summary = guide.value.summary || ''
  editForm.content = guide.value.content
  showEditModal.value = true
}

async function submitEdit(): Promise<void> {
  if (!guide.value || working.value) return
  if (!editForm.title.trim() || !editForm.content.trim()) {
    uni.showToast({ title: '标题与正文不能为空', icon: 'none' })
    return
  }
  working.value = true
  try {
    guide.value = await updateGuide(guide.value.id, {
      title: editForm.title.trim(),
      summary: editForm.summary.trim() || null,
      content: editForm.content.trim(),
    })
    showEditModal.value = false
    uni.showToast({ title: '修改已保存', icon: 'success' })
  } catch {
    // 错误已由统一网络拦截器提示
  } finally {
    working.value = false
  }
}

function confirmDelete(): void {
  if (!guide.value || working.value) return
  const targetId = guide.value.id
  uni.showModal({
    title: '删除旅游攻略',
    content: '确定要删除这篇旅游攻略吗？删除后将无法在列表中查看。',
    confirmColor: '#DC2626',
    success: async (res) => {
      if (!res.confirm || working.value) return
      working.value = true
      let deleted = false
      try {
        await deleteGuide(targetId)
        deleted = true
        uni.showToast({ title: '攻略已删除', icon: 'none' })
        setTimeout(() => {
          navigateBack()
          working.value = false
        }, 260)
      } catch {
        // 错误已由统一网络拦截器提示
      } finally {
        if (!deleted) {
          working.value = false
        }
      }
    },
  })
}

function goBackList(): void {
  navigateTo(ROUTES.GUIDES)
}

onLoad((query) => {
  const parsed = Number(query?.id)
  guideId.value = Number.isFinite(parsed) && parsed > 0 ? parsed : null
  shareCodeParam.value = typeof query?.share === 'string' ? query.share.trim() : ''
  void loadDetail()
})
</script>

<style scoped lang="scss">
.detail-wrap {
  display: flex;
  flex-direction: column;
  gap: 22rpx;
}

.head-card,
.highlights-card,
.content-card,
.transcript-card {
  display: flex;
  flex-direction: column;
  gap: 18rpx;
}

.badges-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10rpx;
}

.detail-title {
  font-size: 36rpx;
  font-weight: 800;
  color: $cfy-text-primary;
  line-height: 1.38;
}

.detail-summary {
  font-size: 26rpx;
  color: $cfy-text-secondary;
  line-height: 1.55;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12rpx;
  padding: 18rpx;
  border-radius: 20rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
}

.info-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6rpx;
}

.info-label {
  font-size: 21rpx;
  color: $cfy-text-muted;
}

.info-val {
  font-size: 27rpx;
  font-weight: 800;
  color: $cfy-primary;
  font-variant-numeric: tabular-nums;
}

.tags-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10rpx;
}

.tag-pill {
  padding: 6rpx 16rpx;
  border-radius: 999rpx;
  background-color: $cfy-primary-soft;
  color: $cfy-primary;
  font-size: 22rpx;
  font-weight: 600;
}

.block-title {
  font-size: 29rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.highlight-list {
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}

.highlight-item {
  display: flex;
  gap: 10rpx;
  align-items: flex-start;
}

.hl-dot {
  color: $cfy-primary;
  font-weight: 800;
}

.hl-text {
  flex: 1;
  font-size: 26rpx;
  color: $cfy-text-secondary;
  line-height: 1.55;
}

.content-card__head,
.transcript-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.voice-dur,
.toggle-text {
  font-size: 23rpx;
  font-weight: 600;
  color: $cfy-primary;
}

.md-lines {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
}

.md-line {
  color: $cfy-text-primary;
  line-height: 1.7;

  &--h1 {
    font-size: 32rpx;
    font-weight: 800;
    color: $cfy-primary;
    margin-top: 8rpx;
  }

  &--h2 {
    font-size: 29rpx;
    font-weight: 800;
    color: $cfy-primary;
    margin-top: 10rpx;
  }

  &--h3 {
    font-size: 27rpx;
    font-weight: 700;
    color: $cfy-text-primary;
    margin-top: 6rpx;
  }

  &--bullet {
    font-size: 26rpx;
    color: $cfy-text-secondary;
    padding-left: 8rpx;
  }

  &--p {
    font-size: 27rpx;
    color: $cfy-text-primary;
  }
}

.transcript-text {
  font-size: 25rpx;
  color: $cfy-text-secondary;
  line-height: 1.65;
  padding: 18rpx;
  border-radius: 18rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
}

.ops-bar {
  display: grid;
  grid-template-columns: 1.35fr 1.1fr 0.72fr 0.72fr;
  align-items: center;
  gap: 10rpx;
}

.op-btn {
  width: 100%;
  min-width: 0;
  height: 76rpx;
  min-height: 76rpx;
  line-height: 1.1;
  padding: 0 8rpx;
  font-size: 23rpx;
  white-space: nowrap;
  margin: 0;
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

.edit-textarea {
  min-height: 280rpx;
}

.share-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 10rpx;
  padding-top: 8rpx;
  border-top: 1rpx solid $cfy-border;
}

.share-chip {
  padding: 8rpx 18rpx;
  border-radius: 999rpx;
  background: var(--cfy-bg-muted);
  border: 1rpx solid var(--cfy-border);
  color: $cfy-text-primary;
  font-size: 22rpx;
  font-weight: 600;

  &--accent {
    background: $cfy-primary-soft;
    border-color: $cfy-border;
    color: $cfy-primary;
  }
}

.gallery-card {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
}

.gallery-scroll {
  width: 100%;
  white-space: nowrap;
}

.gallery-row {
  display: inline-flex;
  gap: 14rpx;
}

.gallery-item {
  width: 240rpx;
  display: inline-flex;
  flex-direction: column;
  gap: 6rpx;
}

.gallery-cap {
  font-size: 21rpx;
  color: $cfy-text-secondary;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.append-rec-btn {
  height: 76rpx;
  border-radius: 18rpx;
  background: linear-gradient(135deg, rgba(6, 182, 212, 0.24) 0%, rgba(37, 99, 235, 0.34) 100%);
  border: 1rpx solid rgba(56, 189, 248, 0.5);
  color: #ECFEFF;
  font-size: 25rpx;
  font-weight: 700;

  &.recording {
    background: rgba(220, 38, 38, 0.3);
    border-color: #F87171;
  }
}

.pick-photo-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12rpx;
}

.pick-photo-card {
  position: relative;
  border-radius: 16rpx;
  overflow: hidden;
  border: 2rpx solid transparent;

  &.selected {
    border-color: #22D3EE;
  }
}

.pick-check {
  display: block;
  text-align: center;
  padding: 6rpx 0;
  font-size: 21rpx;
  color: $cfy-primary;
  font-weight: 700;
}

.empty-pick-tip {
  display: block;
  padding: 40rpx 16rpx;
  text-align: center;
  font-size: 24rpx;
  color: $cfy-text-secondary;
}
</style>
