<template>
  <view class="tech-map-shell">
    <view class="tech-map-stage">
      <!-- 背景极光光晕 -->
      <view class="tech-map-glow tech-map-glow--top" />
      <view class="tech-map-glow tech-map-glow--bottom" />

      <!-- 顶部悬浮 HUD 状态栏 -->
      <view class="map-hud-top">
        <view class="hud-pill hud-pill--cyan">
          <view class="hud-dot hud-dot--pulse" />
          <text class="hud-pill__text">
            中国 · {{ litCityCount }} 城{{ wishlistMarkers.length > 0 ? ` · ⭐${wishlistMarkers.length}` : '' }}
          </text>
        </view>
        <view class="hud-right-group">
          <view class="hud-pill hud-pill--dark">
            <text class="hud-pill__sub">{{ litProvinceCount }}/34 省</text>
          </view>
          <view v-if="showPosterButton" class="hud-icon-btn" @tap="emit('request-poster')">
            <text>🖼 海报</text>
          </view>
          <view v-if="showLightButton" class="hud-light-btn" @tap="emit('request-light')">
            <text>＋ 点亮</text>
          </view>
        </view>
      </view>

      <!-- 年份筛选与缩放/回放工具条 -->
      <view class="map-toolbar">
        <scroll-view v-if="years.length > 0" scroll-x class="year-scroll">
          <view class="year-row">
            <text
              class="year-chip"
              :class="{ active: activeYear === null }"
              @tap="emit('select-year', null)"
            >
              全部
            </text>
            <text
              v-for="y in years"
              :key="y"
              class="year-chip"
              :class="{ active: activeYear === y }"
              @tap="emit('select-year', y)"
            >
              {{ y }}
            </text>
          </view>
        </scroll-view>
        <view v-else class="year-spacer" />

        <view class="zoom-controls">
          <text
            v-if="litCityNodes.length >= 2"
            class="tool-btn"
            :class="{ active: isReplaying }"
            @tap="toggleReplay"
          >
            {{ isReplaying ? '⏹ 停止' : '▶ 回放' }}
          </text>
          <text class="tool-btn" @tap="zoomOut">－</text>
          <text class="tool-btn" @tap="zoomIn">＋</text>
          <text v-if="scale > 1.05" class="tool-btn" @tap="resetTransform">复原</text>
        </view>
      </view>

      <!-- 可缩放拖拽的全国 34 省交互式矢量星图 -->
      <view
        class="svg-map-viewport"
        @touchstart="onTouchStart"
        @touchmove="onTouchMove"
        @touchend="onTouchEnd"
        @mousedown="onMouseDown"
        @mousemove="onMouseMove"
        @mouseup="onMouseUp"
        @mouseleave="onMouseUp"
        @wheel.prevent="onWheel"
      >
        <view class="svg-map-transform" :style="transformStyle">
          <svg
            class="china-svg"
            :viewBox="`0 0 ${CHINA_MAP_VIEWBOX.width} ${CHINA_MAP_VIEWBOX.height}`"
            preserveAspectRatio="xMidYMid meet"
          >
            <defs>
              <linearGradient id="cfyHasLitProvGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stop-color="#0F223A" stop-opacity="0.96" />
                <stop offset="100%" stop-color="#0A172A" stop-opacity="0.96" />
              </linearGradient>

              <linearGradient id="cfyUnlitProvGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stop-color="#0D1E33" stop-opacity="0.96" />
                <stop offset="100%" stop-color="#081322" stop-opacity="0.96" />
              </linearGradient>

              <linearGradient id="cfyLitCityBlockGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.76" />
                <stop offset="52%" stop-color="#22D3EE" stop-opacity="0.86" />
                <stop offset="100%" stop-color="#2DD4BF" stop-opacity="0.78" />
              </linearGradient>

              <linearGradient id="cfyActiveCityBlockGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stop-color="#67E8F9" stop-opacity="0.95" />
                <stop offset="100%" stop-color="#2DD4BF" stop-opacity="0.9" />
              </linearGradient>

              <linearGradient id="cfyFlightArcGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.2" />
                <stop offset="50%" stop-color="#67E8F9" stop-opacity="0.95" />
                <stop offset="100%" stop-color="#FDE047" stop-opacity="0.88" />
              </linearGradient>

              <filter id="cfyCityBlockGlow" x="-45%" y="-45%" width="190%" height="190%">
                <feGaussianBlur stdDeviation="2.8" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>

              <filter id="cfyWishGlow" x="-80%" y="-80%" width="260%" height="260%">
                <feGaussianBlur stdDeviation="3.4" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>

            <!-- 经纬网格 -->
            <g class="map-grid" opacity="0.2">
              <line x1="0" y1="124" x2="800" y2="124" stroke="#1E3A5F" stroke-width="1" stroke-dasharray="4 6" />
              <line x1="0" y1="248" x2="800" y2="248" stroke="#1E3A5F" stroke-width="1" stroke-dasharray="4 6" />
              <line x1="0" y1="372" x2="800" y2="372" stroke="#1E3A5F" stroke-width="1" stroke-dasharray="4 6" />
              <line x1="0" y1="496" x2="800" y2="496" stroke="#1E3A5F" stroke-width="1" stroke-dasharray="4 6" />
              <line x1="160" y1="0" x2="160" y2="620" stroke="#1E3A5F" stroke-width="1" stroke-dasharray="4 6" />
              <line x1="320" y1="0" x2="320" y2="620" stroke="#1E3A5F" stroke-width="1" stroke-dasharray="4 6" />
              <line x1="480" y1="0" x2="480" y2="620" stroke="#1E3A5F" stroke-width="1" stroke-dasharray="4 6" />
              <line x1="640" y1="0" x2="640" y2="620" stroke="#1E3A5F" stroke-width="1" stroke-dasharray="4 6" />
            </g>

            <!-- 34 省级行政区多边形 -->
            <g class="provinces-layer">
              <path
                v-for="prov in CHINA_PROVINCE_SHAPES"
                :key="prov.adcode"
                :d="prov.d"
                class="province-path"
                :fill="isProvinceLit(prov.name) ? 'url(#cfyHasLitProvGrad)' : 'url(#cfyUnlitProvGrad)'"
                :stroke="isProvinceLit(prov.name) ? '#27517A' : '#224264'"
                :stroke-width="isProvinceLit(prov.name) ? '1.05' : '0.9'"
                @click.stop="handleProvinceClick(prov, $event)"
              />
            </g>

            <!-- 南海诸岛九段线示意 -->
            <g class="scs-inset" opacity="0.72">
              <rect
                x="698"
                y="494"
                width="78"
                height="104"
                rx="8"
                fill="#071324"
                fill-opacity="0.75"
                stroke="#1E4060"
                stroke-width="1"
              />
              <path
                d="M716,514 L713,530 M713,540 L716,556 M720,568 L731,580 M741,582 L753,574 M759,562 L762,544 M762,532 L760,516"
                stroke="#F472B6"
                stroke-opacity="0.55"
                stroke-width="1.6"
                stroke-linecap="round"
                fill="none"
              />
            </g>

            <!-- 未解锁代表城市暗点 -->
            <g class="unlit-cities-layer">
              <g
                v-for="city in unlitCityNodes"
                :key="`unlit-${city.city}`"
                class="city-node city-node--unlit"
                @click.stop="handleUnlitCityClick(city)"
              >
                <circle :cx="city.x" :cy="city.y" r="13" fill="transparent" />
                <circle :cx="city.x" :cy="city.y" r="3" fill="#14263D" stroke="#3B5B7E" stroke-width="1.1" />
                <circle :cx="city.x" :cy="city.y" r="1.1" fill="#64748B" />
              </g>
            </g>

            <!-- 回放模式或选中模式下的流光航线弧线 -->
            <g v-if="flightArcs.length > 0" class="flight-arcs-layer">
              <path
                v-for="(arc, idx) in flightArcs"
                :key="`arc-${idx}`"
                :d="arc"
                fill="none"
                stroke="url(#cfyFlightArcGrad)"
                stroke-width="1.8"
                stroke-dasharray="5 4"
                stroke-linecap="round"
              />
            </g>

            <!-- 已点亮城市真实市级区域块 -->
            <g class="lit-cities-layer">
              <g
                v-for="node in displayedLitNodes"
                :key="`lit-${node.marker.footprint_id}`"
                class="city-block-node"
                @click.stop="handleLitCityClick(node.marker)"
              >
                <circle :cx="node.x" :cy="node.y" r="17" fill="transparent" />
                <path
                  v-if="node.shapeD"
                  :d="node.shapeD"
                  class="lit-city-polygon"
                  :fill="
                    activeFootprintId === node.marker.footprint_id
                      ? 'url(#cfyActiveCityBlockGrad)'
                      : 'url(#cfyLitCityBlockGrad)'
                  "
                  :stroke="activeFootprintId === node.marker.footprint_id ? '#FDE047' : '#67E8F9'"
                  :stroke-width="activeFootprintId === node.marker.footprint_id ? '1.8' : '1.35'"
                  stroke-linejoin="round"
                  filter="url(#cfyCityBlockGlow)"
                />
                <rect
                  v-else
                  :x="node.x - 9"
                  :y="node.y - 6"
                  width="18"
                  height="12"
                  rx="4"
                  fill="url(#cfyLitCityBlockGrad)"
                  stroke="#67E8F9"
                  stroke-width="1.35"
                  filter="url(#cfyCityBlockGlow)"
                />
              </g>
            </g>

            <!-- ⭐ 心愿单城市（琥珀金色呼吸星点） -->
            <g class="wishlist-cities-layer">
              <g
                v-for="wn in wishlistNodes"
                :key="`wish-${wn.marker.footprint_id}`"
                class="wish-node"
                @click.stop="handleWishlistClick(wn.marker)"
              >
                <circle :cx="wn.x" :cy="wn.y" r="16" fill="transparent" />
                <circle
                  :cx="wn.x"
                  :cy="wn.y"
                  r="8.5"
                  fill="#FBBF24"
                  fill-opacity="0.22"
                  class="wish-pulse-ring"
                />
                <circle
                  :cx="wn.x"
                  :cy="wn.y"
                  r="4.2"
                  fill="#FBBF24"
                  stroke="#FEF3C7"
                  stroke-width="1.2"
                  filter="url(#cfyWishGlow)"
                />
              </g>
            </g>
          </svg>

          <!-- 百分比精定位文字覆盖层（防 Uni-app SVG text 编译丢失） -->
          <view class="map-labels-overlay">
            <text
              v-for="label in visibleProvinceLabels"
              :key="`prov-lbl-${label.adcode}`"
              class="overlay-prov-label"
              :class="{ 'overlay-prov-label--lit-prov': label.hasLitCity }"
              :style="{
                left: `${(label.x / CHINA_MAP_VIEWBOX.width) * 100}%`,
                top: `${(label.y / CHINA_MAP_VIEWBOX.height) * 100}%`,
              }"
            >
              {{ label.shortName }}
            </text>

            <text
              class="overlay-scs-label"
              :style="{
                left: `${(737 / CHINA_MAP_VIEWBOX.width) * 100}%`,
                top: `${(584 / CHINA_MAP_VIEWBOX.height) * 100}%`,
              }"
            >
              南海诸岛
            </text>

            <text
              v-for="node in displayedLitNodes"
              :key="`lit-lbl-${node.marker.footprint_id}`"
              class="overlay-lit-city-label"
              :class="{ 'overlay-lit-city-label--active': activeFootprintId === node.marker.footprint_id }"
              :style="{
                left: `${(node.x / CHINA_MAP_VIEWBOX.width) * 100}%`,
                top: `${((node.y - 13) / CHINA_MAP_VIEWBOX.height) * 100}%`,
              }"
            >
              {{ node.shortName }}
            </text>

            <text
              v-for="wn in wishlistNodes"
              :key="`wish-lbl-${wn.marker.footprint_id}`"
              class="overlay-wish-city-label"
              :style="{
                left: `${(wn.x / CHINA_MAP_VIEWBOX.width) * 100}%`,
                top: `${((wn.y - 13) / CHINA_MAP_VIEWBOX.height) * 100}%`,
              }"
            >
              ⭐{{ wn.shortName }}
            </text>
          </view>
        </view>
      </view>

      <!-- 底部图例与操作提示 -->
      <view class="map-hud-bottom">
        <view class="legend-group">
          <view class="legend-item">
            <view class="legend-block-swatch" />
            <text class="legend-text">已点亮市区</text>
          </view>
          <view class="legend-item">
            <view class="legend-dot legend-dot--wish" />
            <text class="legend-text">想去心愿单</text>
          </view>
          <view class="legend-item">
            <view class="legend-dot legend-dot--unlit" />
            <text class="legend-text">双指可缩放</text>
          </view>
        </view>
        <text class="coverage-chip">覆盖 {{ coveragePercent }}%</text>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import type { FootprintMarker } from '@/api'
import {
  CHINA_MAP_VIEWBOX,
  CHINA_PROVINCE_SHAPES,
  projectChinaCoord,
  shortProvinceName,
  unprojectChinaCoord,
  type ChinaProvinceShape,
} from '@/utils/chinaMapData'
import {
  findCityShape,
  findNearestCityInProvince,
  getBaseCityName,
  normalizeCityShortKey,
} from '@/utils/chinaLocations'
import { PRESET_CHINA_CITIES, type PresetCityOption } from '@/utils/constants'

export interface UnlitCityTarget {
  province: string
  city: string
  lng: number | null
  lat: number | null
  isProvinceFallback?: boolean
}

const props = withDefaults(
  defineProps<{
    markers: FootprintMarker[]
    wishlistMarkers?: FootprintMarker[]
    provinceCount?: number
    cityCount?: number
    coverageRate?: number
    activeFootprintId?: number | null
    showLightButton?: boolean
    showPosterButton?: boolean
    years?: number[]
    activeYear?: number | null
  }>(),
  {
    wishlistMarkers: () => [],
    provinceCount: 0,
    cityCount: 0,
    coverageRate: 0,
    activeFootprintId: null,
    showLightButton: true,
    showPosterButton: true,
    years: () => [],
    activeYear: null,
  },
)

const emit = defineEmits<{
  (e: 'select-lit', marker: FootprintMarker): void
  (e: 'select-wishlist', marker: FootprintMarker): void
  (e: 'select-unlit', target: UnlitCityTarget): void
  (e: 'request-light'): void
  (e: 'request-poster'): void
  (e: 'select-year', year: number | null): void
}>()

// ==================== 缩放与拖拽交互状态 ====================
const scale = ref(1)
const translateX = ref(0)
const translateY = ref(0)
const isDragging = ref(false)
let dragMoved = false
let startX = 0
let startY = 0
let startTx = 0
let startTy = 0
let pinchStartDist = 0
let pinchStartScale = 1

const transformStyle = computed(() => ({
  transform: `translate(${translateX.value}px, ${translateY.value}px) scale(${scale.value})`,
  transformOrigin: '50% 50%',
  transition: isDragging.value ? 'none' : 'transform 0.22s ease-out',
}))

function clampTransform(nextScale: number, nextX: number, nextY: number): void {
  const s = Math.max(1, Math.min(3.8, nextScale))
  scale.value = Number(s.toFixed(2))
  if (s <= 1.02) {
    translateX.value = 0
    translateY.value = 0
    return
  }
  const maxOffset = (s - 1) * 165
  translateX.value = Math.max(-maxOffset, Math.min(maxOffset, nextX))
  translateY.value = Math.max(-maxOffset, Math.min(maxOffset, nextY))
}

function zoomIn(): void {
  clampTransform(scale.value + 0.5, translateX.value, translateY.value)
}

function zoomOut(): void {
  clampTransform(scale.value - 0.5, translateX.value, translateY.value)
}

function resetTransform(): void {
  scale.value = 1
  translateX.value = 0
  translateY.value = 0
  isDragging.value = false
  dragMoved = false
}

function onWheel(e: WheelEvent): void {
  const delta = e.deltaY < 0 ? 0.28 : -0.28
  clampTransform(scale.value + delta, translateX.value, translateY.value)
}

function onMouseDown(e: MouseEvent): void {
  dragMoved = false
  if (scale.value <= 1.02) return
  isDragging.value = true
  startX = e.clientX
  startY = e.clientY
  startTx = translateX.value
  startTy = translateY.value
}

function onMouseMove(e: MouseEvent): void {
  if (!isDragging.value) return
  const dx = e.clientX - startX
  const dy = e.clientY - startY
  if (Math.hypot(dx, dy) > 4) dragMoved = true
  clampTransform(scale.value, startTx + dx, startTy + dy)
}

function onMouseUp(): void {
  isDragging.value = false
  if (dragMoved) {
    setTimeout(() => {
      dragMoved = false
    }, 60)
  }
}

function onTouchStart(e: TouchEvent): void {
  dragMoved = false
  if (e.touches.length === 2) {
    isDragging.value = true
    const [t1, t2] = [e.touches[0], e.touches[1]]
    pinchStartDist = Math.hypot(t2.clientX - t1.clientX, t2.clientY - t1.clientY)
    pinchStartScale = scale.value
  } else if (e.touches.length === 1 && scale.value > 1.02) {
    isDragging.value = true
    startX = e.touches[0].clientX
    startY = e.touches[0].clientY
    startTx = translateX.value
    startTy = translateY.value
  }
}

function onTouchMove(e: TouchEvent): void {
  if (e.touches.length === 2 && pinchStartDist > 0) {
    e.preventDefault?.()
    dragMoved = true
    const [t1, t2] = [e.touches[0], e.touches[1]]
    const dist = Math.hypot(t2.clientX - t1.clientX, t2.clientY - t1.clientY)
    clampTransform(pinchStartScale * (dist / pinchStartDist), translateX.value, translateY.value)
  } else if (e.touches.length === 1 && isDragging.value && scale.value > 1.02) {
    e.preventDefault?.()
    const dx = e.touches[0].clientX - startX
    const dy = e.touches[0].clientY - startY
    if (Math.hypot(dx, dy) > 4) dragMoved = true
    clampTransform(scale.value, startTx + dx, startTy + dy)
  }
}

function onTouchEnd(): void {
  isDragging.value = false
  pinchStartDist = 0
  if (dragMoved) {
    setTimeout(() => {
      dragMoved = false
    }, 60)
  }
}

// ==================== 时间轴点亮回放动画 ====================
const isReplaying = ref(false)
const replayStep = ref(0)
let replayTimer: ReturnType<typeof setInterval> | null = null

function stopReplay(): void {
  if (replayTimer) {
    clearInterval(replayTimer)
    replayTimer = null
  }
  isReplaying.value = false
  replayStep.value = 0
}

function toggleReplay(): void {
  if (isReplaying.value) {
    stopReplay()
    return
  }
  if (litCityNodes.value.length < 2) return
  isReplaying.value = true
  replayStep.value = 1
  replayTimer = setInterval(() => {
    if (replayStep.value >= litCityNodes.value.length) {
      stopReplay()
    } else {
      replayStep.value += 1
    }
  }, 680)
}

onUnmounted(() => {
  stopReplay()
})

// ==================== 地图节点计算 ====================
function shortCityName(city: string): string {
  return normalizeCityShortKey(city)
}

function normalizeProvince(name: string): string {
  return shortProvinceName(name.trim())
}

const litCityCount = computed(() => props.cityCount || props.markers.length)

const litProvinceSet = computed(() => {
  const set = new Set<string>()
  for (const m of props.markers) {
    if (m.province) set.add(normalizeProvince(m.province))
  }
  return set
})

const litProvinceCount = computed(() => props.provinceCount || litProvinceSet.value.size)

const coveragePercent = computed(() => {
  if (props.coverageRate > 0) return Math.round(props.coverageRate * 100)
  return Math.round((litProvinceCount.value / 34) * 100)
})

const occupiedCityNameSet = computed(() => {
  const set = new Set<string>()
  for (const m of [...props.markers, ...props.wishlistMarkers]) {
    set.add(m.city)
    set.add(getBaseCityName(m.city))
    set.add(normalizeCityShortKey(m.city))
  }
  return set
})

function isProvinceLit(provinceName: string): boolean {
  return litProvinceSet.value.has(normalizeProvince(provinceName))
}

const PROVINCE_LABEL_POS: Record<string, { x: number; y: number }> = {
  '110000': { x: 544, y: 241 },
  '120000': { x: 576, y: 259 },
  '130000': { x: 530, y: 282 },
  '140000': { x: 495, y: 290 },
  '150000': { x: 486, y: 212 },
  '210000': { x: 622, y: 232 },
  '220000': { x: 662, y: 199 },
  '230000': { x: 682, y: 146 },
  '310000': { x: 626, y: 380 },
  '320000': { x: 586, y: 356 },
  '330000': { x: 594, y: 410 },
  '340000': { x: 554, y: 374 },
  '350000': { x: 568, y: 458 },
  '360000': { x: 537, y: 436 },
  '370000': { x: 568, y: 305 },
  '410000': { x: 509, y: 337 },
  '420000': { x: 498, y: 382 },
  '430000': { x: 486, y: 444 },
  '440000': { x: 512, y: 494 },
  '450000': { x: 452, y: 492 },
  '460000': { x: 466, y: 558 },
  '500000': { x: 438, y: 401 },
  '510000': { x: 382, y: 388 },
  '520000': { x: 428, y: 445 },
  '530000': { x: 370, y: 478 },
  '540000': { x: 218, y: 376 },
  '610000': { x: 454, y: 332 },
  '620000': { x: 398, y: 314 },
  '630000': { x: 306, y: 318 },
  '640000': { x: 423, y: 290 },
  '650000': { x: 166, y: 232 },
  '710000': { x: 606, y: 490 },
  '810000': { x: 534, y: 519 },
  '820000': { x: 494, y: 525 },
}

const litCityNodes = computed(() => {
  // 按到访日期升序排列，便于时间轴回放从最早旅程开始点亮
  const sorted = [...props.markers].sort((a, b) =>
    (a.first_visited_date || a.last_visited_date || '').localeCompare(
      b.first_visited_date || b.last_visited_date || '',
    ),
  )
  return sorted.map((marker) => {
    const shape = findCityShape(marker.city, marker.province, marker.lng, marker.lat)
    const pos = shape ? { x: shape.cx, y: shape.cy } : projectChinaCoord(marker.lng, marker.lat)
    return {
      marker,
      shortName: shortCityName(marker.city),
      shapeD: shape?.d || '',
      x: pos.x,
      y: pos.y,
    }
  })
})

const displayedLitNodes = computed(() =>
  isReplaying.value ? litCityNodes.value.slice(0, replayStep.value) : litCityNodes.value,
)

const flightArcs = computed(() => {
  if (!isReplaying.value || displayedLitNodes.value.length < 2) return []
  const arcs: string[] = []
  for (let i = 1; i < displayedLitNodes.value.length; i++) {
    const p1 = displayedLitNodes.value[i - 1]
    const p2 = displayedLitNodes.value[i]
    const mx = (p1.x + p2.x) / 2
    const my = (p1.y + p2.y) / 2 - Math.min(48, Math.hypot(p2.x - p1.x, p2.y - p1.y) * 0.25)
    arcs.push(`M${p1.x.toFixed(1)},${p1.y.toFixed(1)} Q${mx.toFixed(1)},${my.toFixed(1)} ${p2.x.toFixed(1)},${p2.y.toFixed(1)}`)
  }
  return arcs
})

const wishlistNodes = computed(() =>
  props.wishlistMarkers.map((marker) => {
    const shape = findCityShape(marker.city, marker.province, marker.lng, marker.lat)
    const pos = shape ? { x: shape.cx, y: shape.cy } : projectChinaCoord(marker.lng, marker.lat)
    return {
      marker,
      shortName: shortCityName(marker.city),
      x: pos.x,
      y: pos.y,
    }
  }),
)

const visibleProvinceLabels = computed(() =>
  CHINA_PROVINCE_SHAPES.map((prov) => {
    const pos = PROVINCE_LABEL_POS[prov.adcode] || { x: prov.cx, y: prov.cy }
    const hasLitCity = isProvinceLit(prov.name)
    return {
      adcode: prov.adcode,
      shortName: prov.shortName,
      x: pos.x,
      y: pos.y,
      hasLitCity,
    }
  }).filter((lbl) => {
    for (const node of [...displayedLitNodes.value, ...wishlistNodes.value]) {
      const dist = Math.hypot(node.x - lbl.x, node.y - 9 - lbl.y)
      if (dist < 22) return false
    }
    return true
  }),
)

const unlitCityNodes = computed(() =>
  PRESET_CHINA_CITIES.filter(
    (item) =>
      !occupiedCityNameSet.value.has(item.city) &&
      !occupiedCityNameSet.value.has(normalizeCityShortKey(item.city)),
  ).map((item) => {
    const pos = projectChinaCoord(item.lng, item.lat)
    return {
      ...item,
      shortName: normalizeCityShortKey(item.city),
      x: pos.x,
      y: pos.y,
    }
  }),
)

function handleLitCityClick(marker: FootprintMarker): void {
  if (dragMoved) return
  emit('select-lit', marker)
}

function handleWishlistClick(marker: FootprintMarker): void {
  if (dragMoved) return
  emit('select-wishlist', marker)
}

function handleUnlitCityClick(city: PresetCityOption): void {
  if (dragMoved) return
  emit('select-unlit', {
    province: city.province,
    city: city.city,
    lng: city.lng,
    lat: city.lat,
    isProvinceFallback: false,
  })
}

function handleProvinceClick(prov: ChinaProvinceShape, event?: MouseEvent): void {
  if (dragMoved) return
  const norm = normalizeProvince(prov.name)

  let clickSvgX = prov.cx
  let clickSvgY = prov.cy
  if (event && event.currentTarget instanceof SVGElement) {
    const svgEl = event.currentTarget.ownerSVGElement
    if (svgEl) {
      const rect = svgEl.getBoundingClientRect()
      if (rect.width > 0 && rect.height > 0) {
        clickSvgX = ((event.clientX - rect.left) / rect.width) * CHINA_MAP_VIEWBOX.width
        clickSvgY = ((event.clientY - rect.top) / rect.height) * CHINA_MAP_VIEWBOX.height
      }
    }
  }

  let nearestLit: { marker: FootprintMarker; dist: number } | null = null
  for (const node of displayedLitNodes.value) {
    if (normalizeProvince(node.marker.province) !== norm) continue
    const dist = Math.hypot(node.x - clickSvgX, node.y - clickSvgY)
    if (dist <= 18 && (!nearestLit || dist < nearestLit.dist)) {
      nearestLit = { marker: node.marker, dist }
    }
  }
  if (nearestLit) {
    emit('select-lit', nearestLit.marker)
    return
  }

  const clickedCoord = unprojectChinaCoord(clickSvgX, clickSvgY)
  const nearestCity = findNearestCityInProvince(prov.name, clickedCoord.lng, clickedCoord.lat)
  if (nearestCity && !occupiedCityNameSet.value.has(nearestCity.city)) {
    emit('select-unlit', {
      province: nearestCity.province,
      city: nearestCity.city,
      lng: nearestCity.lng,
      lat: nearestCity.lat,
      isProvinceFallback: false,
    })
    return
  }

  emit('select-unlit', {
    province: prov.name,
    city: nearestCity ? nearestCity.city : prov.name,
    lng: clickedCoord.lng,
    lat: clickedCoord.lat,
    isProvinceFallback: true,
  })
}
</script>

<style scoped lang="scss">
.tech-map-shell {
  width: 100%;
}

.tech-map-stage {
  position: relative;
  overflow: hidden;
  border-radius: 32rpx;
  background: radial-gradient(circle at 52% 40%, #0D223B 0%, #071324 58%, #040A15 100%);
  border: 1rpx solid rgba(56, 189, 248, 0.24);
  box-shadow:
    0 20rpx 48rpx rgba(2, 8, 23, 0.55),
    inset 0 1rpx 0 rgba(125, 211, 252, 0.16);
  padding: 20rpx 18rpx 18rpx;
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.tech-map-glow {
  position: absolute;
  pointer-events: none;
  border-radius: 999rpx;
  filter: blur(42px);

  &--top {
    width: 320rpx;
    height: 180rpx;
    top: -60rpx;
    left: 28%;
    background: rgba(14, 165, 233, 0.18);
  }

  &--bottom {
    width: 85%;
    height: 110rpx;
    bottom: -48rpx;
    left: 7.5%;
    background: linear-gradient(90deg, rgba(37, 99, 235, 0.32), rgba(34, 211, 238, 0.42), rgba(59, 130, 246, 0.28));
  }
}

.map-hud-top {
  position: relative;
  z-index: 4;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10rpx;
}

.hud-right-group {
  display: flex;
  align-items: center;
  gap: 8rpx;
}

.hud-pill {
  display: inline-flex;
  align-items: center;
  gap: 8rpx;
  padding: 7rpx 16rpx;
  border-radius: 999rpx;

  &--cyan {
    background: rgba(8, 30, 48, 0.85);
    border: 1.5rpx solid rgba(34, 211, 238, 0.65);
    box-shadow: 0 0 16rpx rgba(34, 211, 238, 0.26);
  }

  &--dark {
    background: rgba(15, 23, 42, 0.72);
    border: 1rpx solid rgba(148, 163, 184, 0.22);
  }
}

.hud-dot {
  width: 11rpx;
  height: 11rpx;
  border-radius: 999rpx;
  background: #22D3EE;
  box-shadow: 0 0 12rpx #22D3EE;

  &--pulse {
    animation: cfyHudPulse 2.2s ease-in-out infinite;
  }
}

.hud-pill__text {
  font-size: 22rpx;
  font-weight: 700;
  color: #E0F2FE;
}

.hud-pill__sub {
  font-size: 20rpx;
  font-weight: 600;
  color: #94A3B8;
}

.hud-icon-btn {
  padding: 7rpx 15rpx;
  border-radius: 999rpx;
  background: rgba(251, 191, 36, 0.16);
  border: 1rpx solid rgba(251, 191, 36, 0.48);
  color: #FDE68A;
  font-size: 21rpx;
  font-weight: 700;
}

.hud-light-btn {
  padding: 7rpx 18rpx;
  border-radius: 999rpx;
  background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
  color: #FFFFFF;
  font-size: 21rpx;
  font-weight: 700;
  box-shadow: 0 6rpx 18rpx rgba(6, 182, 212, 0.35);
}

.map-toolbar {
  position: relative;
  z-index: 4;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10rpx;
  padding-top: 4rpx;
}

.year-scroll {
  flex: 1;
  min-width: 0;
  white-space: nowrap;
}

.year-row {
  display: inline-flex;
  gap: 8rpx;
}

.year-spacer {
  flex: 1;
}

.year-chip {
  padding: 4rpx 14rpx;
  border-radius: 999rpx;
  background: rgba(15, 29, 49, 0.72);
  border: 1rpx solid rgba(148, 163, 184, 0.22);
  color: #94A3B8;
  font-size: 20rpx;
  font-weight: 600;

  &.active {
    background: rgba(34, 211, 238, 0.22);
    border-color: rgba(103, 232, 249, 0.65);
    color: #ECFEFF;
  }
}

.zoom-controls {
  display: flex;
  align-items: center;
  gap: 6rpx;
  flex-shrink: 0;
}

.tool-btn {
  padding: 4rpx 12rpx;
  border-radius: 12rpx;
  background: rgba(15, 29, 49, 0.82);
  border: 1rpx solid rgba(56, 189, 248, 0.28);
  color: #CBD5E1;
  font-size: 20rpx;
  font-weight: 700;

  &.active {
    background: rgba(34, 211, 238, 0.28);
    border-color: #67E8F9;
    color: #ECFEFF;
  }
}

.svg-map-viewport {
  position: relative;
  z-index: 2;
  width: 100%;
  aspect-ratio: 800 / 620;
  overflow: hidden;
  border-radius: 18rpx;
  touch-action: none;
  user-select: none;
}

.svg-map-transform {
  position: relative;
  width: 100%;
  height: 100%;
}

.china-svg {
  width: 100%;
  height: 100%;
  display: block;
}

.province-path {
  cursor: pointer;
  transition: fill 0.2s ease, stroke 0.2s ease;
}

.city-block-node,
.wish-node,
.city-node {
  cursor: pointer;
}

.map-labels-overlay {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 3;
  overflow: hidden;
}

.overlay-prov-label {
  position: absolute;
  transform: translate(-50%, -50%);
  font-size: 16rpx;
  font-weight: 600;
  line-height: 1;
  color: rgba(148, 178, 212, 0.78);
  text-shadow:
    0 1px 3px rgba(3, 9, 20, 0.95),
    0 0 6px rgba(3, 9, 20, 0.9);
  white-space: nowrap;
}

.overlay-prov-label--lit-prov {
  color: rgba(186, 230, 253, 0.9);
}

.overlay-scs-label {
  position: absolute;
  transform: translate(-50%, -50%);
  font-size: 15rpx;
  color: rgba(148, 163, 184, 0.72);
  white-space: nowrap;
}

.overlay-lit-city-label {
  position: absolute;
  transform: translate(-50%, -50%);
  font-size: 18rpx;
  font-weight: 800;
  color: #FFFFFF;
  text-shadow:
    0 0 8px rgba(34, 211, 238, 0.95),
    0 1px 3px rgba(2, 6, 23, 0.98);
  white-space: nowrap;

  &--active {
    color: #FEF08A;
  }
}

.overlay-wish-city-label {
  position: absolute;
  transform: translate(-50%, -50%);
  font-size: 17rpx;
  font-weight: 700;
  color: #FDE68A;
  text-shadow:
    0 0 8px rgba(245, 158, 11, 0.95),
    0 1px 3px rgba(2, 6, 23, 0.98);
  white-space: nowrap;
}

.map-hud-bottom {
  position: relative;
  z-index: 4;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12rpx;
  padding-top: 4rpx;
}

.legend-group {
  display: flex;
  align-items: center;
  gap: 16rpx;
  flex-wrap: wrap;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 6rpx;
}

.legend-block-swatch {
  width: 20rpx;
  height: 12rpx;
  border-radius: 4rpx;
  background: linear-gradient(135deg, #38BDF8, #2DD4BF);
  box-shadow: 0 0 8rpx rgba(34, 211, 238, 0.7);
}

.legend-dot {
  width: 12rpx;
  height: 12rpx;
  border-radius: 999rpx;

  &--wish {
    background: #FBBF24;
    box-shadow: 0 0 8rpx rgba(251, 191, 36, 0.85);
  }

  &--unlit {
    background: #334155;
    border: 1rpx solid #64748B;
  }
}

.legend-text {
  font-size: 19rpx;
  color: #94A3B8;
}

.coverage-chip {
  font-size: 20rpx;
  font-weight: 700;
  color: #67E8F9;
  padding: 4rpx 14rpx;
  border-radius: 999rpx;
  background: rgba(6, 182, 212, 0.15);
  border: 1rpx solid rgba(34, 211, 238, 0.35);
}

@keyframes cfyHudPulse {
  0%,
  100% {
    opacity: 1;
    transform: scale(1);
  }
  50% {
    opacity: 0.45;
    transform: scale(0.85);
  }
}
</style>
