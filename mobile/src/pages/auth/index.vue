<template>
  <view class="cfy-page cfy-page--custom-nav auth-page">
    <view class="auth-top-bar">
      <view class="back-pill" @tap="goHome">
        <text>‹ 返回首页</text>
      </view>
    </view>

    <view class="auth-hero">
      <view class="brand-mark">
        <text class="brand-mark__text">鸭</text>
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
          支持本地 / 局域网 / 公网 FastAPI 后端账号鉴权（JWT 双 Token 自动续期）
        </text>
      </view>
    </view>

    <!-- 后端服务地址自定义配置（便于安装 APK 后切换局域网或公网服务器） -->
    <view class="cfy-card server-card">
      <view class="server-head" @tap="showServerConfig = !showServerConfig">
        <text class="server-head__title">⚙ 后端服务地址设置</text>
        <text class="server-head__toggle">{{ showServerConfig ? '收起 ▴' : '展开配置 ▾' }}</text>
      </view>
      <text class="server-current">当前生效：{{ activeApiBaseUrl }}</text>

      <view v-if="showServerConfig" class="server-body">
        <input
          v-model="serverOriginInput"
          class="cfy-input"
          placeholder="例如 http://192.168.1.10:8000 或 https://api.example.com"
        />
        <text v-if="serverStatusMsg" class="server-status" :class="{ ok: serverStatusOk }">
          {{ serverStatusMsg }}
        </text>
        <view class="server-actions">
          <button
            class="server-btn server-btn--primary"
            :disabled="testingServer"
            @tap="saveAndTestServer"
          >
            {{ testingServer ? '检测中...' : '保存并测试连通' }}
          </button>
          <button class="server-btn server-btn--ghost" @tap="resetServerOrigin">恢复默认</button>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { fetchBackendHealth, loginByPassword, registerByPassword } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { extractErrorMessage } from '@/utils/constants'
import { ROUTES, switchTab } from '@/utils/router'
import {
  getApiBaseUrl,
  getCustomServerOrigin,
  setCustomServerOrigin,
} from '@/utils/serverConfig'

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

const showServerConfig = ref(false)
const serverOriginInput = ref(getCustomServerOrigin())
const activeApiBaseUrl = ref(getApiBaseUrl())
const testingServer = ref(false)
const serverStatusMsg = ref('')
const serverStatusOk = ref(false)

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

async function saveAndTestServer(): Promise<void> {
  if (testingServer.value) return
  serverStatusMsg.value = ''
  serverStatusOk.value = false

  try {
    const saved = setCustomServerOrigin(serverOriginInput.value)
    serverOriginInput.value = saved
    activeApiBaseUrl.value = getApiBaseUrl()
  } catch (err) {
    serverStatusMsg.value = err instanceof Error ? err.message : '服务地址格式有误'
    return
  }

  testingServer.value = true
  try {
    const res = await fetchBackendHealth()
    serverStatusOk.value = res.status === 'ok'
    serverStatusMsg.value =
      res.status === 'ok'
        ? `已保存并连通服务（v${res.version}）`
        : `已保存，服务部分降级（v${res.version}）`
    uni.showToast({ title: '服务地址已保存', icon: 'success' })
  } catch (err) {
    serverStatusOk.value = false
    serverStatusMsg.value = `已保存地址，但暂未连上：${extractErrorMessage(err, '请确认后端已启动且网络互通')}`
  } finally {
    testingServer.value = false
  }
}

function resetServerOrigin(): void {
  setCustomServerOrigin('')
  serverOriginInput.value = ''
  activeApiBaseUrl.value = getApiBaseUrl()
  serverStatusOk.value = true
  serverStatusMsg.value = '已恢复为默认后端地址'
  uni.showToast({ title: '已恢复默认地址', icon: 'none' })
}
</script>

<style scoped lang="scss">
.auth-page {
  display: flex;
  flex-direction: column;
  gap: 32rpx;
  background: radial-gradient(circle at 50% 0%, #0E2340 0%, #050B16 48%, #030712 100%);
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
  background: rgba(15, 29, 49, 0.8);
  border: 1rpx solid rgba(56, 189, 248, 0.24);
  font-size: 24rpx;
  font-weight: 600;
  color: #CBD5E1;
}

.auth-hero {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14rpx;
  padding: 18rpx 0 8rpx;
}

.brand-mark {
  width: 112rpx;
  height: 112rpx;
  border-radius: 34rpx;
  background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
  box-shadow:
    0 12rpx 36rpx rgba(6, 182, 212, 0.42),
    inset 0 2rpx 0 rgba(255, 255, 255, 0.25);
  display: flex;
  align-items: center;
  justify-content: center;
}

.brand-mark__text {
  font-size: 52rpx;
  font-weight: 800;
  color: #FFFFFF;
}

.auth-logo {
  font-size: 48rpx;
  font-weight: 800;
  color: #F8FAFC;
  letter-spacing: 2rpx;
}

.auth-slogan {
  font-size: 24rpx;
  color: #94A3B8;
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
  background: rgba(4, 10, 21, 0.85);
  border: 1rpx solid rgba(56, 189, 248, 0.16);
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
    background: linear-gradient(135deg, rgba(6, 182, 212, 0.28) 0%, rgba(37, 99, 235, 0.38) 100%);
    border: 1rpx solid rgba(56, 189, 248, 0.48);
    color: #ECFEFF;
    box-shadow: 0 4rpx 16rpx rgba(6, 182, 212, 0.2);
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
  border: 2rpx solid rgba(56, 189, 248, 0.35);
  background: rgba(3, 9, 20, 0.8);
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

.server-card {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
  padding: 26rpx 30rpx;
}

.server-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.server-head__title {
  font-size: 26rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.server-head__toggle {
  font-size: 23rpx;
  color: $cfy-primary;
  font-weight: 600;
}

.server-current {
  font-size: 22rpx;
  color: $cfy-text-secondary;
  word-break: break-all;
}

.server-body {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
  margin-top: 4rpx;
}

.server-status {
  font-size: 22rpx;
  color: #FCA5A5;
  line-height: 1.45;

  &.ok {
    color: #6EE7B7;
  }
}

.server-actions {
  display: flex;
  gap: 14rpx;
}

.server-btn {
  flex: 1;
  height: 72rpx;
  line-height: 72rpx;
  font-size: 24rpx;
  font-weight: 600;
  border-radius: $cfy-radius-pill;
  margin: 0;
  padding: 0 20rpx;

  &::after {
    border: none;
  }
}

.server-btn--primary {
  background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
  color: #FFFFFF;
}

.server-btn--ghost {
  background: rgba(15, 29, 49, 0.72);
  border: 1rpx solid rgba(56, 189, 248, 0.28);
  color: $cfy-text-secondary;
}
</style>
