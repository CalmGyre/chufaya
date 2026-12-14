<template>
  <view v-if="visible && release" class="cfy-modal-mask" @tap="handleClose">
    <view class="cfy-modal-sheet cfy-modal-sheet--sticky" @tap.stop>
      <view class="cfy-modal-header">
        <view class="upd-title-col">
          <text class="cfy-modal-title">🚀 发现新版本 {{ release.tag_name }}</text>
          <text class="upd-sub">支持国内服务器加速直下，无需跳转 GitHub</text>
        </view>
        <text v-if="!downloading" class="cfy-modal-close" @tap="handleClose">✕</text>
      </view>

      <view class="cfy-modal-body">
        <view class="upd-ver-row">
          <view class="upd-ver-pill">
            <text class="upd-ver-label">当前版本</text>
            <text class="upd-ver-val">v{{ currentVersion }}</text>
          </view>
          <text class="upd-arrow">→</text>
          <view class="upd-ver-pill upd-ver-pill--new">
            <text class="upd-ver-label">最新版本</text>
            <text class="upd-ver-val">{{ release.tag_name }}</text>
          </view>
          <text v-if="sizeText" class="cfy-tag cfy-tag--accent upd-size">{{ sizeText }}</text>
        </view>

        <view class="upd-notes-box">
          <text class="upd-notes-title">更新内容</text>
          <text class="upd-notes-body">{{ formattedNotes }}</text>
        </view>

        <view v-if="downloading" class="upd-progress-box">
          <view class="upd-progress-head">
            <text class="upd-progress-text">正在下载安装包...</text>
            <text class="upd-progress-pct">{{ downloadPercent }}%</text>
          </view>
          <view class="upd-progress-track">
            <view class="upd-progress-fill" :style="{ width: `${downloadPercent}%` }"></view>
          </view>
          <text class="upd-progress-hint">下载完成后将自动唤起系统安装器，请允许安装未知来源更新</text>
        </view>

        <text v-if="permissionHint" class="upd-perm-hint">{{ permissionHint }}</text>
        <text v-if="errorMsg" class="upd-error">{{ errorMsg }}</text>
      </view>

      <view class="cfy-modal-footer">
        <button
          class="cfy-btn-ghost cfy-modal-footer__cancel"
          :disabled="downloading"
          @tap="handleSkip"
        >
          暂不更新
        </button>
        <button
          class="cfy-btn-primary cfy-modal-footer__confirm"
          :loading="downloading"
          :disabled="downloading"
          @tap="handleUpdateNow"
        >
          {{
            downloading
              ? `下载中 ${downloadPercent}%`
              : awaitingPermission
                ? '继续安装'
                : '立即下载更新'
          }}
        </button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { AppReleaseInfo } from '@/api'
import { extractErrorMessage } from '@/utils/constants'
import { isNativeAndroidApp, startInAppUpdate } from '@/utils/appUpdater'

const props = defineProps<{
  visible: boolean
  release: AppReleaseInfo | null
  currentVersion: string
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'skip', tagName: string): void
}>()

const downloading = ref(false)
const downloadPercent = ref(0)
const errorMsg = ref('')
const awaitingPermission = ref(false)
const permissionHint = ref('')

watch(
  () => props.visible,
  (open) => {
    if (open) {
      errorMsg.value = ''
      if (!downloading.value) {
        downloadPercent.value = 0
        awaitingPermission.value = false
        permissionHint.value = ''
      }
    }
  },
)

const sizeText = computed(() => {
  const bytes = props.release?.apk_size || 0
  if (!bytes) return ''
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
})

const formattedNotes = computed(() => {
  const raw = (props.release?.release_notes || '').trim()
  if (!raw) return '优化体验并修复已知问题，建议更新以获取最佳体验。'
  return raw.replace(/^#{1,6}\s*/gm, '').replace(/\*\*/g, '')
})

function handleClose(): void {
  if (downloading.value) return
  emit('close')
}

function handleSkip(): void {
  if (downloading.value || !props.release) return
  emit('skip', props.release.tag_name)
  emit('close')
}

async function handleUpdateNow(): Promise<void> {
  if (downloading.value || !props.release) return
  downloading.value = true
  if (!awaitingPermission.value) {
    downloadPercent.value = 0
  }
  errorMsg.value = ''
  permissionHint.value = ''
  try {
    const result = await startInAppUpdate(props.release, (pct) => {
      downloadPercent.value = pct
    })
    if (result.needsPermission) {
      awaitingPermission.value = true
      permissionHint.value =
        '安装包已下载完成。请先在系统设置中开启「允许安装未知来源应用」，返回后点击「继续安装」即可无缝升级。'
      return
    }
    awaitingPermission.value = false
    uni.showToast({
      title: isNativeAndroidApp() ? '已调起系统安装器' : '已打开安装包下载链接',
      icon: 'success',
    })
    emit('close')
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, '更新包下载失败，请稍后重试')
  } finally {
    downloading.value = false
  }
}
</script>

<style scoped lang="scss">
.upd-title-col {
  display: flex;
  flex-direction: column;
  gap: 4rpx;
}

.upd-sub {
  font-size: 21rpx;
  color: $cfy-text-muted;
}

.upd-ver-row {
  display: flex;
  align-items: center;
  gap: 12rpx;
  flex-wrap: wrap;
}

.upd-ver-pill {
  padding: 10rpx 18rpx;
  border-radius: 16rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border-subtle;
  display: flex;
  flex-direction: column;
  gap: 2rpx;

  &--new {
    background: $cfy-primary-soft;
    border-color: $cfy-primary;
  }
}

.upd-ver-label {
  font-size: 19rpx;
  color: $cfy-text-muted;
}

.upd-ver-val {
  font-size: 26rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.upd-ver-pill--new .upd-ver-val {
  color: $cfy-primary;
}

.upd-arrow {
  font-size: 28rpx;
  color: $cfy-text-muted;
  font-weight: 700;
}

.upd-size {
  margin-left: auto;
}

.upd-notes-box {
  padding: 18rpx;
  border-radius: 18rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border-subtle;
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.upd-notes-title {
  font-size: 23rpx;
  font-weight: 700;
  color: $cfy-text-secondary;
}

.upd-notes-body {
  font-size: 24rpx;
  color: $cfy-text-primary;
  line-height: 1.55;
  white-space: pre-wrap;
}

.upd-progress-box {
  padding: 18rpx;
  border-radius: 18rpx;
  background: $cfy-primary-soft;
  border: 1rpx solid $cfy-border;
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}

.upd-progress-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.upd-progress-text {
  font-size: 24rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.upd-progress-pct {
  font-size: 25rpx;
  font-weight: 800;
  color: $cfy-primary;
}

.upd-progress-track {
  height: 14rpx;
  border-radius: 999rpx;
  background: rgba(148, 163, 184, 0.25);
  overflow: hidden;
}

.upd-progress-fill {
  height: 100%;
  border-radius: 999rpx;
  background: linear-gradient(90deg, #06B6D4 0%, #2563EB 100%);
  transition: width 0.15s ease;
}

.upd-progress-hint {
  font-size: 21rpx;
  color: $cfy-text-secondary;
}

.upd-perm-hint {
  font-size: 23rpx;
  color: $cfy-primary;
  line-height: 1.5;
  padding: 14rpx 16rpx;
  border-radius: 14rpx;
  background: $cfy-primary-soft;
}

.upd-error {
  font-size: 23rpx;
  color: $cfy-danger;
  line-height: 1.45;
}
</style>
