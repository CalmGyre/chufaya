<template>
  <view class="cfy-page cfy-page--custom-nav auth-page">
    <view class="auth-top-bar">
      <view class="back-pill" @tap="goHome">
        <text>‹ 返回首页</text>
      </view>
    </view>

    <view class="auth-hero">
      <view class="brand-mark">
        <image src="/static/logo.png" mode="aspectFill" class="brand-mark__img" />
      </view>
      <text class="auth-logo">出发鸭</text>
      <text class="auth-slogan">点亮每一座到访城市，留存有温度的旅行记忆</text>
    </view>

    <view class="cfy-card auth-card">
      <view class="mode-tabs">
        <view
          class="mode-tab"
          :class="{ active: mode === 'login' }"
          @tap="switchMode('login')"
        >
          <text>账号登录</text>
        </view>
        <view
          class="mode-tab"
          :class="{ active: mode === 'register' }"
          @tap="switchMode('register')"
        >
          <text>新用户注册</text>
        </view>
      </view>

      <view class="form-group">
        <text class="field-label">账号</text>
        <input
          v-model="account"
          class="cfy-input"
          maxlength="32"
          placeholder="4~32 位字母、数字或下划线"
        />
      </view>

      <view class="form-group">
        <text class="field-label">密码</text>
        <view class="password-wrap">
          <input
            v-model="password"
            class="cfy-input password-input"
            :password="!showPassword"
            maxlength="32"
            placeholder="8~32 位登录密码"
            confirm-type="done"
            @confirm="handleSubmit"
          />
          <text class="toggle-pwd" @tap="showPassword = !showPassword">
            {{ showPassword ? '隐藏' : '显示' }}
          </text>
        </view>
      </view>

      <view v-if="mode === 'register'" class="form-group">
        <text class="field-label">确认密码</text>
        <input
          v-model="confirmPassword"
          class="cfy-input"
          :password="!showPassword"
          maxlength="32"
          placeholder="请再次输入密码"
        />
      </view>

      <view v-if="mode === 'register'" class="form-group">
        <text class="field-label">昵称（选填）</text>
        <input
          v-model="nickname"
          class="cfy-input"
          maxlength="50"
          placeholder="不填将自动生成“出发鸭用户”昵称"
        />
      </view>

      <view class="agreement-row" @tap="agreed = !agreed">
        <view class="checkbox" :class="{ checked: agreed }">
          <text v-if="agreed" class="checkbox-tick">✓</text>
        </view>
        <text class="agreement-text">我已阅读并同意《用户服务协议》与《隐私保护政策》</text>
      </view>

      <!-- 错误提示与重试区 -->
      <view v-if="errorMsg" class="error-banner">
        <text class="error-banner__text">{{ errorMsg }}</text>
        <text class="error-banner__retry" @tap="handleSubmit">重试</text>
      </view>

      <button
        class="cfy-btn-primary submit-btn"
        :disabled="submitting"
        :loading="submitting"
        @tap="handleSubmit"
      >
        {{ submitting ? '提交中...' : mode === 'login' ? '立即登录' : '注册并进入出发鸭' }}
      </button>

      <view class="auth-tip">
        <text class="auth-tip__text">
          登录即可云端同步足迹地图、照片墙与旅行攻略
        </text>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { loginByPassword, registerByPassword } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { extractErrorMessage } from '@/utils/constants'
import { ROUTES, switchTab } from '@/utils/router'

const authStore = useAuthStore()

const mode = ref<'login' | 'register'>('login')
const account = ref('')
const password = ref('')
const confirmPassword = ref('')
const nickname = ref('')
const showPassword = ref(false)
const agreed = ref(true)
const submitting = ref(false)
const errorMsg = ref('')

const ACCOUNT_REGEX = /^[A-Za-z0-9_]{4,32}$/

function switchMode(nextMode: 'login' | 'register'): void {
  if (submitting.value) return
  mode.value = nextMode
  errorMsg.value = ''
}

function validateForm(): string | null {
  const acc = account.value.trim()
  const pwd = password.value
  if (!acc) return '请输入账号'
  if (mode.value === 'register' && !ACCOUNT_REGEX.test(acc)) {
    return '账号仅支持 4~32 位字母、数字或下划线'
  }
  if (!pwd) return '请输入密码'
  if (mode.value === 'register' && !pwd.trim()) {
    return '密码不能全为空白字符'
  }
  if (mode.value === 'register' && (pwd.length < 8 || pwd.length > 32)) {
    return '密码长度需为 8~32 位'
  }
  if (mode.value === 'register' && pwd !== confirmPassword.value) {
    return '两次输入的密码不一致'
  }
  if (!agreed.value) {
    return '请先勾选同意用户协议与隐私政策'
  }
  return null
}

async function handleSubmit(): Promise<void> {
  if (submitting.value) return
  errorMsg.value = ''

  const validationError = validateForm()
  if (validationError) {
    errorMsg.value = validationError
    return
  }

  submitting.value = true
  let succeeded = false
  try {
    const res =
      mode.value === 'login'
        ? await loginByPassword({
            account: account.value.trim(),
            password: password.value,
          })
        : await registerByPassword({
            account: account.value.trim(),
            password: password.value,
            nickname: nickname.value.trim() || undefined,
          })

    authStore.setSession({
      access_token: res.access_token,
      refresh_token: res.refresh_token,
      user: res.user,
    })

    succeeded = true
    uni.showToast({
      title: mode.value === 'login' ? '欢迎回来' : '注册成功',
      icon: 'success',
    })

    setTimeout(() => {
      switchTab(ROUTES.HOME)
      submitting.value = false
    }, 300)
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, '认证失败，请检查账号密码或网络连接')
  } finally {
    if (!succeeded) {
      submitting.value = false
    }
  }
}

function goHome(): void {
  switchTab(ROUTES.HOME)
}
</script>

<style scoped lang="scss">
.auth-page {
  display: flex;
  flex-direction: column;
  gap: 32rpx;
}

.auth-top-bar {
  display: flex;
  align-items: center;
  justify-content: flex-start;
  padding-top: 8rpx;
}

.back-pill {
  display: inline-flex;
  align-items: center;
  padding: 10rpx 24rpx;
  border-radius: $cfy-radius-pill;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
  font-size: 24rpx;
  font-weight: 600;
  color: $cfy-text-secondary;
}

.auth-hero {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14rpx;
  padding: 18rpx 0 8rpx;
}

.brand-mark {
  width: 128rpx;
  height: 128rpx;
  border-radius: 34rpx;
  background: #081122;
  border: 2rpx solid rgba(103, 232, 249, 0.45);
  box-shadow:
    0 12rpx 36rpx rgba(6, 182, 212, 0.36),
    inset 0 2rpx 0 rgba(255, 255, 255, 0.16);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.brand-mark__img {
  width: 100%;
  height: 100%;
  display: block;
}

.auth-logo {
  font-size: 48rpx;
  font-weight: 800;
  color: $cfy-text-primary;
  letter-spacing: 2rpx;
}

.auth-slogan {
  font-size: 24rpx;
  color: $cfy-text-secondary;
  text-align: center;
}

.auth-card {
  display: flex;
  flex-direction: column;
  gap: 24rpx;
  padding: 36rpx 30rpx;
}

.mode-tabs {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  padding: 8rpx;
  border-radius: $cfy-radius-pill;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
}

.mode-tab {
  height: 72rpx;
  border-radius: $cfy-radius-pill;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 27rpx;
  font-weight: 600;
  color: $cfy-text-secondary;
  transition: all 0.2s ease;

  &.active {
    background: linear-gradient(135deg, rgba(6, 182, 212, 0.2) 0%, rgba(37, 99, 235, 0.24) 100%);
    border: 1rpx solid rgba(56, 189, 248, 0.48);
    color: $cfy-primary;
    font-weight: 700;
    box-shadow: 0 4rpx 16rpx rgba(6, 182, 212, 0.16);
  }
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}

.field-label {
  font-size: 23rpx;
  font-weight: 600;
  color: $cfy-text-secondary;
  padding-left: 6rpx;
}

.password-wrap {
  position: relative;
  display: flex;
  align-items: center;
}

.password-input {
  padding-right: 112rpx;
}

.toggle-pwd {
  position: absolute;
  right: 24rpx;
  font-size: 23rpx;
  font-weight: 600;
  color: $cfy-accent;
}

.agreement-row {
  display: flex;
  align-items: center;
  gap: 14rpx;
  padding: 4rpx 0;
}

.checkbox {
  width: 34rpx;
  height: 34rpx;
  border-radius: 10rpx;
  border: 2rpx solid $cfy-border;
  background: $cfy-bg-input;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;

  &.checked {
    background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
    border-color: #22D3EE;
  }
}

.checkbox-tick {
  color: #FFFFFF;
  font-size: 22rpx;
  font-weight: 700;
}

.agreement-text {
  font-size: 23rpx;
  color: $cfy-text-secondary;
  line-height: 1.4;
}

.error-banner {
  padding: 18rpx 22rpx;
  border-radius: $cfy-radius-md;
  background: rgba(127, 29, 29, 0.32);
  border: 1rpx solid rgba(248, 113, 113, 0.35);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16rpx;
}

.error-banner__text {
  flex: 1;
  font-size: 24rpx;
  color: #FCA5A5;
  line-height: 1.45;
}

.error-banner__retry {
  font-size: 24rpx;
  font-weight: 700;
  color: $cfy-primary;
  flex-shrink: 0;
}

.submit-btn {
  margin-top: 8rpx;
}

.auth-tip {
  text-align: center;
}

.auth-tip__text {
  font-size: 22rpx;
  color: $cfy-text-muted;
}
</style>
