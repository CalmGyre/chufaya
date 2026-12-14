<template>
  <view class="cfy-page trip-form-page">
    <view class="cfy-card form-card">
      <text class="form-title">🧭 创建一趟完整旅程</text>
      <text class="form-sub">按 Day 1 → Day N 串联沿途城市、景点打卡与旅途心情，告别零散记录</text>

      <view class="form-field">
        <text class="field-label">旅程名称 *</text>
        <input
          v-model="form.title"
          class="cfy-input"
          maxlength="60"
          placeholder="如：2026 国庆青甘大环线 / 云南 5 日慢游"
        />
      </view>

      <view class="form-field">
        <text class="field-label">旅程状态</text>
        <view class="seg-row">
          <text
            class="seg-btn"
            :class="{ active: form.status === 'ongoing' }"
            @tap="form.status = 'ongoing'"
          >
            🚀 正在进行中
          </text>
          <text
            class="seg-btn"
            :class="{ active: form.status === 'completed' }"
            @tap="form.status = 'completed'"
          >
            ✨ 已圆满结束
          </text>
        </view>
      </view>

      <view class="two-col">
        <view class="form-field">
          <text class="field-label">出发日期</text>
          <picker mode="date" :value="form.start_date" @change="(e: any) => (form.start_date = e.detail.value)">
            <view class="cfy-input">{{ form.start_date || '选择出发日' }}</view>
          </picker>
        </view>
        <view class="form-field">
          <text class="field-label">返程日期</text>
          <picker mode="date" :value="form.end_date" @change="(e: any) => (form.end_date = e.detail.value)">
            <view class="cfy-input">{{ form.end_date || '选择返程日' }}</view>
          </picker>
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
              :class="{ active: form.companion_type === opt.value }"
              @tap="form.companion_type = opt.value"
            >
              <text>{{ opt.label }}</text>
            </view>
          </view>
        </scroll-view>
      </view>

      <view class="form-field">
        <text class="field-label">途经城市（可多选，逗号分隔亦可手动补充）</text>
        <scroll-view scroll-x class="cfy-chip-scroll">
          <view class="cfy-chip-row">
            <view
              v-for="preset in PRESET_CHINA_CITIES"
              :key="preset.city"
              class="cfy-chip"
              :class="{ active: selectedCities.includes(preset.city) }"
              @tap="toggleCity(preset.city)"
            >
              <text>{{ normalizeCityShortKey(preset.city) }}</text>
            </view>
          </view>
        </scroll-view>
        <input
          v-model="extraCitiesText"
          class="cfy-input"
          placeholder="更多途经城市（逗号分隔，如：大理, 丽江, 香格里拉）"
        />
      </view>

      <view class="form-field">
        <text class="field-label">旅程简介（选填）</text>
        <textarea
          v-model="form.description"
          class="cfy-textarea"
          maxlength="400"
          placeholder="记录这一趟出行的缘起、期待或整体感受..."
        />
      </view>

      <button
        class="cfy-btn-primary"
        :loading="submitting"
        :disabled="submitting"
        @tap="submitTrip"
      >
        {{ submitting ? '正在创建...' : '创建旅程并进入时间轴' }}
      </button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { createTrip, type TripCompanionType, type TripStatus } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { normalizeCityShortKey, searchChinaCities } from '@/utils/chinaLocations'
import { COMPANION_OPTIONS, getTodayDateString, PRESET_CHINA_CITIES } from '@/utils/constants'
import { navigateTo, ROUTES } from '@/utils/router'

const authStore = useAuthStore()
const submitting = ref(false)
const selectedCities = ref<string[]>([])
const extraCitiesText = ref('')

const form = reactive<{
  title: string
  status: TripStatus
  start_date: string
  end_date: string
  companion_type: TripCompanionType
  description: string
}>({
  title: '',
  status: 'ongoing',
  start_date: getTodayDateString(),
  end_date: '',
  companion_type: 'friends',
  description: '',
})

function toggleCity(city: string): void {
  const idx = selectedCities.value.indexOf(city)
  if (idx >= 0) selectedCities.value.splice(idx, 1)
  else selectedCities.value.push(city)
}

async function submitTrip(): Promise<void> {
  if (submitting.value) return
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
    return
  }
  if (!form.title.trim()) {
    uni.showToast({ title: '请填写旅程名称', icon: 'none' })
    return
  }
  if (form.start_date && form.end_date && form.end_date < form.start_date) {
    uni.showToast({ title: '返程日期不能早于出发日期', icon: 'none' })
    return
  }

  const extras = extraCitiesText.value
    .split(/[,，\s]+/)
    .map((s) => s.trim())
    .filter(Boolean)
    .map((raw) => searchChinaCities(raw, 1)[0]?.name || raw)
  const cities = Array.from(new Set([...selectedCities.value, ...extras]))

  submitting.value = true
  try {
    const created = await createTrip({
      title: form.title.trim(),
      status: form.status,
      start_date: form.start_date || null,
      end_date: form.end_date || null,
      cities,
      companion_type: form.companion_type,
      description: form.description.trim() || null,
    })
    uni.showToast({ title: '旅程已创建', icon: 'success' })
    uni.redirectTo({ url: `${ROUTES.TRIP_DETAIL}?id=${created.id}` })
  } catch {
    // 统一错误提示
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped lang="scss">
.trip-form-page {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}

.form-card {
  display: flex;
  flex-direction: column;
  gap: 18rpx;
}

.form-title {
  font-size: 34rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.form-sub {
  font-size: 23rpx;
  color: $cfy-text-secondary;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.field-label {
  font-size: 23rpx;
  color: $cfy-text-secondary;
  font-weight: 600;
}

.two-col,
.seg-row {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 14rpx;
}

.seg-btn {
  height: 76rpx;
  border-radius: 18rpx;
  background: var(--cfy-bg-muted);
  border: 1rpx solid var(--cfy-border);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24rpx;
  font-weight: 700;
  color: $cfy-text-secondary;

  &.active {
    background: rgba(6, 182, 212, 0.22);
    border-color: rgba(103, 232, 249, 0.6);
    color: $cfy-text-primary;
  }
}
</style>
