<template>
  <view v-if="visible" class="cfy-modal-mask poster-mask" @tap="emit('close')">
    <view class="poster-sheet" @tap.stop>
      <view class="cfy-modal-header">
        <text class="poster-title">✨ 我的中国旅行星图海报</text>
        <text class="cfy-modal-close" @tap="emit('close')">✕</text>
      </view>

      <view class="poster-preview-wrap">
        <image
          v-if="posterDataUrl"
          :src="posterDataUrl"
          class="poster-img"
          mode="widthFix"
        />
        <view v-else class="poster-loading">
          <text>正在用极光绘制你的专属星图海报...</text>
        </view>
      </view>

      <view class="poster-actions">
        <button class="cfy-btn-ghost action-half" @tap="emit('close')">关闭</button>
        <button
          class="cfy-btn-primary action-half"
          :disabled="!posterDataUrl"
          @tap="downloadPoster"
        >
          ⬇ 保存 / 分享海报
        </button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import type { FootprintMarker } from '@/api'
import { isNativeAndroidApp } from '@/utils/appUpdater'
import { CHINA_MAP_VIEWBOX, CHINA_PROVINCE_SHAPES, projectChinaCoord } from '@/utils/chinaMapData'
import { findCityShape, normalizeCityShortKey } from '@/utils/chinaLocations'
import { getTodayDateString } from '@/utils/constants'

const props = defineProps<{
  visible: boolean
  nickname: string
  rankTitle?: string
  provinceCount: number
  cityCount: number
  photoCount: number
  markers: FootprintMarker[]
  wishlistMarkers?: FootprintMarker[]
}>()

const emit = defineEmits<{
  (e: 'close'): void
}>()

const posterDataUrl = ref('')
const posterFailed = ref(false)

function drawRoundedRectPath(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
): void {
  const radius = Math.min(r, w / 2, h / 2)
  ctx.beginPath()
  ctx.moveTo(x + radius, y)
  ctx.arcTo(x + w, y, x + w, y + h, radius)
  ctx.arcTo(x + w, y + h, x, y + h, radius)
  ctx.arcTo(x, y + h, x, y, radius)
  ctx.arcTo(x, y, x + w, y, radius)
  ctx.closePath()
}

function drawPoster(): void {
  // #ifdef H5
  if (typeof document === 'undefined') return
  posterFailed.value = false
  try {
    const width = 750
    const height = 1160
    const canvas = document.createElement('canvas')
    canvas.width = width
    canvas.height = height
    const ctx = canvas.getContext('2d')
    if (!ctx) {
      posterFailed.value = true
      return
    }

    // 1. 深空极光背景
    const bg = ctx.createLinearGradient(0, 0, 0, height)
    bg.addColorStop(0, '#09182D')
    bg.addColorStop(0.55, '#050C18')
    bg.addColorStop(1, '#030712')
    ctx.fillStyle = bg
    ctx.fillRect(0, 0, width, height)

    // 顶部青蓝光晕
    const glow = ctx.createRadialGradient(375, 220, 20, 375, 260, 340)
    glow.addColorStop(0, 'rgba(34, 211, 238, 0.24)')
    glow.addColorStop(1, 'rgba(5, 12, 24, 0)')
    ctx.fillStyle = glow
    ctx.fillRect(0, 0, width, 620)

    // 2. 顶部品牌与旅人标题
    ctx.fillStyle = '#67E8F9'
    ctx.font = 'bold 22px sans-serif'
    ctx.fillText('CHUFAYA · 出发鸭中国旅行星图', 48, 72)

    ctx.fillStyle = '#F8FAFC'
    ctx.font = 'bold 40px sans-serif'
    ctx.fillText(`${props.nickname || '出发鸭旅人'} 的山河足迹`, 48, 128, 654)

    ctx.fillStyle = '#94A3B8'
    ctx.font = '24px sans-serif'
    const rankText = props.rankTitle || '星图探索旅人'
    ctx.fillText(`旅人称号：${rankText}  ·  记录每一场奔赴`, 48, 168, 654)

    // 3. 绘制中国 34 省暗夜轮廓 + 已点亮市区块
    const mapX = 35
    const mapY = 205
    const mapW = 680
    const scale = mapW / CHINA_MAP_VIEWBOX.width
    const mapH = CHINA_MAP_VIEWBOX.height * scale

    // 地图外框玻璃卡片（兼容旧版 Android WebView，不依赖 ctx.roundRect）
    ctx.fillStyle = 'rgba(8, 19, 36, 0.85)'
    ctx.strokeStyle = 'rgba(56, 189, 248, 0.28)'
    ctx.lineWidth = 2
    drawRoundedRectPath(ctx, 24, mapY - 12, 702, mapH + 24, 28)
    ctx.fill()
    ctx.stroke()

    ctx.save()
    ctx.translate(mapX, mapY)
    ctx.scale(scale, scale)

    // 省份轮廓
    for (const prov of CHINA_PROVINCE_SHAPES) {
      const path = new Path2D(prov.d)
      ctx.fillStyle = '#0C1E35'
      ctx.strokeStyle = '#244A70'
      ctx.lineWidth = 1.1
      ctx.fill(path)
      ctx.stroke(path)
    }

    // 已点亮市级区块（发光）
    for (const marker of props.markers) {
      const shape = findCityShape(marker.city, marker.province, marker.lng, marker.lat)
      const pos = shape ? { x: shape.cx, y: shape.cy } : projectChinaCoord(marker.lng, marker.lat)
      ctx.save()
      ctx.shadowColor = '#22D3EE'
      ctx.shadowBlur = 14
      if (shape?.d) {
        const p = new Path2D(shape.d)
        ctx.fillStyle = 'rgba(34, 211, 238, 0.84)'
        ctx.strokeStyle = '#A5F3FC'
        ctx.lineWidth = 1.5
        ctx.fill(p)
        ctx.stroke(p)
      } else {
        ctx.fillStyle = '#22D3EE'
        ctx.beginPath()
        ctx.arc(pos.x, pos.y, 7, 0, Math.PI * 2)
        ctx.fill()
      }
      ctx.restore()

      ctx.fillStyle = '#FFFFFF'
      ctx.font = 'bold 14px sans-serif'
      ctx.textAlign = 'center'
      ctx.fillText(normalizeCityShortKey(marker.city), pos.x, pos.y - 10)
    }

    // 心愿单星点（琥珀金）
    for (const wm of props.wishlistMarkers || []) {
      const shape = findCityShape(wm.city, wm.province, wm.lng, wm.lat)
      const pos = shape ? { x: shape.cx, y: shape.cy } : projectChinaCoord(wm.lng, wm.lat)
      ctx.save()
      ctx.shadowColor = '#FBBF24'
      ctx.shadowBlur = 12
      ctx.fillStyle = '#FBBF24'
      ctx.beginPath()
      ctx.arc(pos.x, pos.y, 5, 0, Math.PI * 2)
      ctx.fill()
      ctx.restore()
    }

    ctx.restore()

    // 4. 底部高光数据统计栏
    const statsY = mapY + mapH + 42
    ctx.fillStyle = 'rgba(13, 29, 52, 0.92)'
    ctx.strokeStyle = 'rgba(56, 189, 248, 0.25)'
    ctx.lineWidth = 2
    drawRoundedRectPath(ctx, 36, statsY, 678, 172, 24)
    ctx.fill()
    ctx.stroke()

    const coverage = Math.round((props.provinceCount / 34) * 100)
    const metrics = [
      { val: `${props.provinceCount}/34`, lbl: '点亮省份' },
      { val: `${props.cityCount}`, lbl: '点亮城市' },
      { val: `${coverage}%`, lbl: '全国覆盖' },
      { val: `${props.photoCount}`, lbl: '旅行大片' },
    ]
    metrics.forEach((m, idx) => {
      const cx = 36 + (678 / 4) * (idx + 0.5)
      ctx.textAlign = 'center'
      ctx.fillStyle = idx === 2 ? '#FDE047' : '#67E8F9'
      ctx.font = 'bold 42px sans-serif'
      ctx.fillText(m.val, cx, statsY + 84)
      ctx.fillStyle = '#94A3B8'
      ctx.font = '22px sans-serif'
      ctx.fillText(m.lbl, cx, statsY + 130)
    })

    // 5. 底部已点亮城市足迹墙 + 经纬之最 + 水印
    ctx.textAlign = 'left'
    const cityList = props.markers.map((m) => normalizeCityShortKey(m.city))
    const line1 = cityList.slice(0, 10).join(' · ')
    const line2 =
      cityList.length > 10
        ? `${cityList.slice(10, 20).join(' · ')}${cityList.length > 20 ? ` 等 ${cityList.length} 城` : ''}`
        : ''
    ctx.fillStyle = '#CBD5E1'
    ctx.font = '22px sans-serif'
    ctx.fillText(
      line1 ? `足迹：${line1}` : '下一站，出发去点亮你的第一座城！',
      48,
      statsY + 216,
      654,
    )
    if (line2) {
      ctx.fillStyle = '#94A3B8'
      ctx.font = '21px sans-serif'
      ctx.fillText(line2, 48, statsY + 248, 654)
    }

    const today = getTodayDateString()
    ctx.fillStyle = '#64748B'
    ctx.font = '20px sans-serif'
    ctx.fillText(`🐥 出发鸭 Chufaya · 生成于 ${today}`, 48, height - 34)

    posterDataUrl.value = canvas.toDataURL('image/png')
  } catch {
    posterFailed.value = true
  }
  // #endif
}

function downloadPoster(): void {
  if (!posterDataUrl.value) return
  if (isNativeAndroidApp()) {
    uni.previewImage({
      urls: [posterDataUrl.value],
      current: posterDataUrl.value,
      fail: () => {
        uni.showToast({ title: '可截图保存当前星图海报分享给好友', icon: 'none', duration: 2600 })
      },
    })
    uni.showToast({ title: '已全屏打开海报，长按或截图即可保存分享', icon: 'none', duration: 2400 })
    return
  }
  // #ifdef H5
  const a = document.createElement('a')
  a.href = posterDataUrl.value
  a.download = `出发鸭-中国旅行星图-${getTodayDateString()}.png`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  uni.showToast({ title: '海报已保存，快去发朋友圈炫耀吧', icon: 'success' })
  // #endif
}

watch(
  () => props.visible,
  (val) => {
    if (val) {
      posterDataUrl.value = ''
      setTimeout(() => drawPoster(), 60)
    }
  },
)
</script>

<style scoped lang="scss">
.poster-mask {
  background: rgba(2, 6, 23, 0.8);
  backdrop-filter: blur(8px);
}

.poster-sheet {
  width: 100%;
  max-width: 920rpx;
  max-height: 90vh;
  background: linear-gradient(180deg, #0D1E36 0%, #07101E 100%);
  border-top: 1.5rpx solid rgba(56, 189, 248, 0.34);
  border-radius: 34rpx 34rpx 0 0;
  padding: 26rpx 28rpx calc(34rpx + env(safe-area-inset-bottom));
  display: flex;
  flex-direction: column;
  gap: 20rpx;
  color: #F8FAFC;
}

.poster-title {
  font-size: 32rpx;
  font-weight: 800;
  color: #F8FAFC;
}

.poster-preview-wrap {
  flex: 1;
  min-height: 360rpx;
  max-height: 64vh;
  overflow-y: auto;
  border-radius: 22rpx;
  background: rgba(3, 9, 20, 0.8);
  border: 1rpx solid rgba(56, 189, 248, 0.2);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 12rpx;
}

.poster-img {
  width: 100%;
  border-radius: 16rpx;
}

.poster-loading {
  padding: 80rpx 24rpx;
  color: #94A3B8;
  font-size: 25rpx;
}

.poster-actions {
  display: flex;
  align-items: center;
  gap: 16rpx;
}

.action-half {
  flex: 1;
  height: 82rpx;
  min-height: 82rpx;
  margin: 0;
}
</style>
