<template>
  <view class="cfy-page">
    <view class="cfy-card scaffold-card">
      <view class="scaffold-header">
        <text class="cfy-tag">{{ badge }}</text>
        <text class="scaffold-title">{{ title }}</text>
        <text class="scaffold-desc">{{ description }}</text>
      </view>
      <slot />
    </view>
  </view>
</template>

<script setup lang="ts">
defineProps<{
  badge: string
  title: string
  description: string
}>()
</script>

<style scoped lang="scss">
.scaffold-card {
  display: flex;
  flex-direction: column;
  gap: 24rpx;
}

.scaffold-header {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 12rpx;
}

.scaffold-title {
  font-size: 38rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.scaffold-desc {
  font-size: 26rpx;
  color: $cfy-text-secondary;
  line-height: 1.6;
}
</style>
