<template>
  <view class="smart-photo" :style="containerStyle">
    <image
      v-if="src && !loadFailed"
      class="smart-photo__img"
      :src="src"
      :mode="mode"
      @error="handleError"
    />
    <view v-else class="smart-photo__fallback" :style="fallbackBgStyle">
      <text class="smart-photo__badge">{{ badgeText }}</text>
      <text class="smart-photo__label">{{ fallbackLabel }}</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    src?: string | null
    label?: string
    subLabel?: string
    height?: string
    radius?: string
    mode?: 'aspectFill' | 'aspectFit' | 'widthFix'
  }>(),
  {
    src: null,
    label: '旅行记忆',
    subLabel: 'PHOTO',
    height: '240rpx',
    radius: '20rpx',
    mode: 'aspectFill',
  },
)

const loadFailed = ref(false)

watch(
  () => props.src,
  () => {
    loadFailed.value = false
  },
)

function handleError(): void {
  loadFailed.value = true
}

const GRADIENTS = [
  'linear-gradient(145deg, #0C2D48 0%, #0E7490 55%, #06B6D4 100%)',
  'linear-gradient(145deg, #0F1D3D 0%, #1D4ED8 60%, #38BDF8 100%)',
  'linear-gradient(145deg, #112A3E 0%, #0F766E 55%, #22D3EE 100%)',
  'linear-gradient(145deg, #171E3E 0%, #3730A3 58%, #3B82F6 100%)',
  'linear-gradient(145deg, #0B253A 0%, #0369A1 60%, #14B8A6 100%)',
]

const containerStyle = computed(() => ({
  height: props.height,
  borderRadius: props.radius,
}))

const fallbackBgStyle = computed(() => {
  const seed = (props.label || 'cfy').split('').reduce((acc, ch) => acc + ch.charCodeAt(0), 0)
  return {
    background: GRADIENTS[seed % GRADIENTS.length],
    borderRadius: props.radius,
  }
})

const badgeText = computed(() => (props.subLabel || '出发鸭').slice(0, 12))
const fallbackLabel = computed(() => (props.label || '旅行瞬间').slice(0, 14))
</script>

<style scoped lang="scss">
.smart-photo {
  position: relative;
  width: 100%;
  overflow: hidden;
  background-color: $cfy-bg-muted;
}

.smart-photo__img {
  width: 100%;
  height: 100%;
  display: block;
}

.smart-photo__fallback {
  width: 100%;
  height: 100%;
  padding: 20rpx;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  gap: 6rpx;
}

.smart-photo__badge {
  font-size: 20rpx;
  color: rgba(255, 255, 255, 0.8);
  letter-spacing: 1rpx;
}

.smart-photo__label {
  font-size: 28rpx;
  font-weight: 700;
  color: #FFFFFF;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
