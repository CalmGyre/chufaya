<template>
  <!-- 1. Loading 状态：清新骨架屏 + 品牌深蓝加载指示 -->
  <view v-if="status === 'loading'" class="state-loading">
    <view class="loading-banner">
      <view class="spinner" />
      <text class="loading-text">{{ loadingText }}</text>
    </view>
    <view v-for="n in skeletonCount" :key="n" class="skeleton-card">
      <view class="skeleton-line skeleton-line--title" />
      <view class="skeleton-line skeleton-line--body" />
      <view class="skeleton-line skeleton-line--short" />
    </view>
  </view>

  <!-- 2. Error 状态：报错提示 + 重试按钮 + 鉴权快捷入口 -->
  <view v-else-if="status === 'error'" class="cfy-card state-box">
    <view class="state-icon state-icon--error">!</view>
    <text class="state-title">{{ errorTitle }}</text>
    <text class="state-desc">{{ errorMessage || '请求暂时未响应，请检查网络连接后重试' }}</text>
    <view class="state-actions">
      <button class="cfy-btn-primary state-btn" :disabled="retryDisabled" @tap="handleRetry">
        重新加载
      </button>
      <button v-if="showAuthAction" class="cfy-btn-secondary state-btn" @tap="goLogin">
        前往登录
      </button>
    </view>
  </view>

  <!-- 3. Empty 状态：空数据引导 + 主操作 CTA -->
  <view v-else-if="status === 'empty'" class="cfy-card state-box">
    <view class="state-icon state-icon--empty">{{ emptyIcon }}</view>
    <text class="state-title">{{ emptyTitle }}</text>
    <text class="state-desc">{{ emptyDesc }}</text>
    <view v-if="emptyActionText || showAuthAction" class="state-actions">
      <button
        v-if="emptyActionText"
        class="cfy-btn-primary state-btn"
        @tap="$emit('action')"
      >
        {{ emptyActionText }}
      </button>
      <button v-if="showAuthAction" class="cfy-btn-secondary state-btn" @tap="goLogin">
        登录 / 注册
      </button>
    </view>
  </view>

  <!-- 4. Normal 正常展示状态 -->
  <view v-else class="state-content">
    <slot />
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { navigateTo, ROUTES } from '@/utils/router'

export type PageViewStatus = 'loading' | 'empty' | 'error' | 'ready'

withDefaults(
  defineProps<{
    status: PageViewStatus
    loadingText?: string
    skeletonCount?: number
    emptyIcon?: string
    emptyTitle?: string
    emptyDesc?: string
    emptyActionText?: string
    errorTitle?: string
    errorMessage?: string
    showAuthAction?: boolean
  }>(),
  {
    loadingText: '正在同步云端数据...',
    skeletonCount: 3,
    emptyIcon: '✦',
    emptyTitle: '暂无记录',
    emptyDesc: '开启你的第一段旅途记录吧',
    emptyActionText: '',
    errorTitle: '加载遇到一点问题',
    errorMessage: '',
    showAuthAction: false,
  },
)

const emit = defineEmits<{
  (e: 'retry'): void
  (e: 'action'): void
}>()

const retryDisabled = ref(false)

function handleRetry(): void {
  if (retryDisabled.value) return
  retryDisabled.value = true
  emit('retry')
  setTimeout(() => {
    retryDisabled.value = false
  }, 500)
}

function goLogin(): void {
  navigateTo(ROUTES.AUTH)
}
</script>

<style scoped lang="scss">
.state-loading {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
  padding: 12rpx 0;
}

.loading-banner {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16rpx;
  padding: 16rpx 0 8rpx;
}

.spinner {
  width: 34rpx;
  height: 34rpx;
  border-radius: 999rpx;
  border: 5rpx solid rgba(56, 189, 248, 0.2);
  border-top-color: $cfy-accent;
  animation: cfy-spin 0.8s linear infinite;
}

@keyframes cfy-spin {
  to {
    transform: rotate(360deg);
  }
}

.loading-text {
  font-size: 25rpx;
  color: $cfy-text-secondary;
  font-weight: 500;
}

.skeleton-card {
  background: $cfy-bg-card;
  border-radius: $cfy-radius-lg;
  padding: 28rpx;
  display: flex;
  flex-direction: column;
  gap: 18rpx;
  border: 1rpx solid $cfy-border;
}

.skeleton-line {
  height: 26rpx;
  border-radius: 12rpx;
  background: linear-gradient(
    90deg,
    rgba(15, 29, 49, 0.9) 25%,
    rgba(30, 58, 95, 0.72) 50%,
    rgba(15, 29, 49, 0.9) 75%
  );
  background-size: 200% 100%;
  animation: cfy-shimmer 1.4s infinite;

  &--title {
    width: 48%;
    height: 32rpx;
  }

  &--body {
    width: 92%;
  }

  &--short {
    width: 66%;
  }
}

@keyframes cfy-shimmer {
  0% {
    background-position: 200% 0;
  }
  100% {
    background-position: -200% 0;
  }
}

.state-box {
  margin-top: 20rpx;
  padding: 56rpx 36rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 16rpx;
}

.state-icon {
  width: 104rpx;
  height: 104rpx;
  border-radius: 32rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 44rpx;
  font-weight: 800;
  margin-bottom: 6rpx;

  &--empty {
    background: linear-gradient(135deg, rgba(6, 182, 212, 0.2) 0%, rgba(37, 99, 235, 0.24) 100%);
    border: 1.5rpx solid rgba(56, 189, 248, 0.36);
    color: $cfy-primary-light;
    box-shadow: 0 0 28rpx rgba(6, 182, 212, 0.18);
  }

  &--error {
    background: linear-gradient(135deg, rgba(239, 68, 68, 0.22) 0%, rgba(153, 27, 27, 0.28) 100%);
    border: 1.5rpx solid rgba(248, 113, 113, 0.36);
    color: #FCA5A5;
  }
}

.state-title {
  font-size: 32rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.state-desc {
  font-size: 25rpx;
  color: $cfy-text-secondary;
  line-height: 1.6;
  max-width: 540rpx;
}

.state-actions {
  margin-top: 16rpx;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 18rpx;
  width: 100%;
}

.state-btn {
  min-width: 220rpx;
  height: 80rpx;
  font-size: 27rpx;
}

.state-content {
  width: 100%;
}
</style>
