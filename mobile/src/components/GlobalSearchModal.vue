<template>
  <view v-if="visible" class="cfy-modal-mask" @tap="emit('close')">
    <view class="cfy-modal-sheet cfy-modal-sheet--sticky search-sheet" @tap.stop>
      <view class="cfy-modal-header">
        <view class="search-head-col">
          <text class="cfy-modal-title">🔍 出发鸭全站极速搜</text>
          <text class="search-head-sub">搜城市、景点、美食，以及你的足迹、旅程、照片与攻略</text>
        </view>
        <text class="cfy-modal-close" @tap="emit('close')">✕</text>
      </view>

      <view class="cfy-modal-body">
        <view class="search-bar-row">
          <input
            v-model="keyword"
            class="cfy-input search-input"
            maxlength="40"
            placeholder="输入城市、景点、美食或攻略关键词..."
            confirm-type="search"
            @input="onKeywordInput"
            @confirm="runSearch"
          />
          <button class="cfy-btn-primary search-go-btn" :loading="searching" @tap="runSearch">
            搜索
          </button>
        </view>

        <!-- 热门灵感词 -->
        <view v-if="!hasSearched" class="hot-section">
          <text class="section-lbl">热门旅行灵感</text>
          <view class="hot-chips">
            <text
              v-for="tag in HOT_KEYWORDS"
              :key="tag"
              class="cfy-chip"
              @tap="pickHotKeyword(tag)"
            >
              {{ tag }}
            </text>
          </view>
        </view>

        <!-- 加载状态 -->
        <view v-if="searching" class="search-state">
          <text class="search-state__text">正在检索全国宝藏城市与你的旅途记忆...</text>
        </view>

        <!-- 结果为空 -->
        <view v-else-if="hasSearched && totalHits === 0" class="search-state">
          <text class="search-state__icon">🧭</text>
          <text class="search-state__text">没有找到与「{{ lastKeyword }}」相关的内容</text>
          <text class="search-state__sub">试试搜索城市名（如：大理、成都）或美食景点（如：火锅、西湖）</text>
        </view>

        <!-- 分类结果列表 -->
        <view v-else-if="result" class="result-groups">
          <!-- 1. 宝藏城市 / 景点 / 美食 -->
          <view v-if="result.cities.length > 0" class="res-group">
            <text class="section-lbl">🗺 探索城市与景点 ({{ result.cities.length }})</text>
            <view
              v-for="c in result.cities"
              :key="`city-${c.city}`"
              class="res-row"
              @tap="openCity(c.city)"
            >
              <view class="res-row__main">
                <text class="res-title">{{ normalizeCityShortKey(c.city) }}</text>
                <text class="res-sub">{{ c.matched_hint || c.province }}</text>
              </view>
              <text class="res-arrow">看天气 ›</text>
            </view>
          </view>

          <!-- 2. 我的足迹 / 心愿单 -->
          <view v-if="result.footprints.length > 0" class="res-group">
            <text class="section-lbl">✨ 我的足迹与心愿 ({{ result.footprints.length }})</text>
            <view
              v-for="fp in result.footprints"
              :key="`fp-${fp.footprint_id}`"
              class="res-row"
              @tap="openCity(fp.city)"
            >
              <view class="res-row__main">
                <text class="res-title">
                  {{ fp.footprint_type === 'wishlist' ? '⭐ ' : '✦ ' }}{{ normalizeCityShortKey(fp.city) }}
                </text>
                <text class="res-sub">{{ fp.note || fp.province }}</text>
              </view>
              <text class="cfy-tag" :class="fp.footprint_type === 'wishlist' ? 'cfy-tag--warning' : 'cfy-tag--success'">
                {{ fp.footprint_type === 'wishlist' ? '想去' : '已点亮' }}
              </text>
            </view>
          </view>

          <!-- 3. 我的旅程 -->
          <view v-if="result.trips.length > 0" class="res-group">
            <text class="section-lbl">🧭 我的旅程 ({{ result.trips.length }})</text>
            <view
              v-for="t in result.trips"
              :key="`trip-${t.id}`"
              class="res-row"
              @tap="openTrip(t.id)"
            >
              <view class="res-row__main">
                <text class="res-title">{{ t.title }}</text>
                <text class="res-sub">
                  {{ t.start_date || '待定' }}{{ t.cities.length ? ` · ${t.cities.slice(0, 3).map(normalizeCityShortKey).join(' → ')}` : '' }}
                </text>
              </view>
              <text class="res-arrow">时间轴 ›</text>
            </view>
          </view>

          <!-- 4. 城市照片墙 -->
          <view v-if="result.photos.length > 0" class="res-group">
            <text class="section-lbl">📷 旅行照片 ({{ result.photos.length }})</text>
            <view
              v-for="p in result.photos"
              :key="`photo-${p.id}`"
              class="res-row"
              @tap="openPhoto(p.id)"
            >
              <view class="res-row__main">
                <text class="res-title">{{ p.title || p.location_name || '旅途大片' }}</text>
                <text class="res-sub">{{ normalizeCityShortKey(p.city) }}{{ p.location_name ? ` · ${p.location_name}` : '' }}</text>
              </view>
              <text class="res-arrow">查看 ›</text>
            </view>
          </view>

          <!-- 5. 个人攻略 -->
          <view v-if="result.guides.length > 0" class="res-group">
            <text class="section-lbl">📖 个人旅游攻略 ({{ result.guides.length }})</text>
            <view
              v-for="g in result.guides"
              :key="`guide-${g.id}`"
              class="res-row"
              @tap="openGuide(g.id)"
            >
              <view class="res-row__main">
                <text class="res-title">{{ g.title }}</text>
                <text class="res-sub">{{ normalizeCityShortKey(g.city) }}{{ g.summary ? ` · ${g.summary}` : '' }}</text>
              </view>
              <text class="res-arrow">阅读 ›</text>
            </view>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { fetchGlobalSearch, type GlobalSearchResponse } from '@/api'
import { getBaseCityName, normalizeCityShortKey } from '@/utils/chinaLocations'
import { createRequestSequencer, debounce } from '@/utils/debounce'
import { navigateTo, ROUTES } from '@/utils/router'

const HOT_KEYWORDS = ['成都', '大理', '拉萨', '景德镇', '西湖', '火锅', '故宫', '三亚']

const props = defineProps<{
  visible: boolean
}>()

const emit = defineEmits<{
  (e: 'close'): void
}>()

const reqSeq = createRequestSequencer()
const keyword = ref('')
const lastKeyword = ref('')
const searching = ref(false)
const hasSearched = ref(false)
const result = ref<GlobalSearchResponse | null>(null)

const totalHits = computed(() => {
  if (!result.value) return 0
  return (
    result.value.cities.length +
    result.value.footprints.length +
    result.value.trips.length +
    result.value.photos.length +
    result.value.guides.length
  )
})

watch(
  () => props.visible,
  (open) => {
    if (!open) return
    if (!keyword.value.trim()) {
      hasSearched.value = false
      result.value = null
    }
  },
)

async function runSearch(): Promise<void> {
  const kw = keyword.value.trim()
  if (!kw) {
    hasSearched.value = false
    result.value = null
    return
  }
  const token = reqSeq.next()
  searching.value = true
  lastKeyword.value = kw
  try {
    const res = await fetchGlobalSearch(kw, 6, { showErrorToast: false })
    if (!reqSeq.isLatest(token)) return
    result.value = res
    hasSearched.value = true
  } catch {
    if (!reqSeq.isLatest(token)) return
    result.value = { keyword: kw, cities: [], footprints: [], trips: [], photos: [], guides: [] }
    hasSearched.value = true
  } finally {
    if (reqSeq.isLatest(token)) {
      searching.value = false
    }
  }
}

const debouncedSearch = debounce(() => {
  void runSearch()
}, 320)

function onKeywordInput(): void {
  if (!keyword.value.trim()) {
    hasSearched.value = false
    result.value = null
    return
  }
  debouncedSearch()
}

function pickHotKeyword(tag: string): void {
  keyword.value = tag
  void runSearch()
}

function openCity(city: string): void {
  emit('close')
  navigateTo(ROUTES.EXPLORE_DETAIL, { query: { city: getBaseCityName(city) } })
}

function openTrip(tripId: number): void {
  emit('close')
  navigateTo(ROUTES.TRIP_DETAIL, { query: { id: tripId } })
}

function openPhoto(photoId: number): void {
  emit('close')
  navigateTo(ROUTES.PHOTO_DETAIL, { query: { id: photoId } })
}

function openGuide(guideId: number): void {
  emit('close')
  navigateTo(ROUTES.GUIDE_DETAIL, { query: { id: guideId } })
}
</script>

<style scoped lang="scss">
.search-sheet {
  min-height: 62vh;
}

.search-head-col {
  display: flex;
  flex-direction: column;
  gap: 4rpx;
}

.search-head-sub {
  font-size: 21rpx;
  color: $cfy-text-muted;
}

.search-bar-row {
  display: flex;
  align-items: center;
  gap: 12rpx;
}

.search-input {
  flex: 1;
  height: 78rpx;
  min-height: 78rpx;
}

.search-go-btn {
  height: 78rpx;
  min-height: 78rpx;
  padding: 0 28rpx;
  font-size: 25rpx;
  margin: 0;
}

.hot-section,
.res-group,
.result-groups {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
}

.section-lbl {
  font-size: 22rpx;
  font-weight: 700;
  color: $cfy-text-secondary;
}

.hot-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 10rpx;
}

.search-state {
  padding: 52rpx 20rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 10rpx;
}

.search-state__icon {
  font-size: 48rpx;
}

.search-state__text {
  font-size: 25rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.search-state__sub {
  font-size: 22rpx;
  color: $cfy-text-muted;
}

.res-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14rpx;
  padding: 16rpx 18rpx;
  border-radius: 18rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border-subtle;
}

.res-row__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4rpx;
}

.res-title {
  font-size: 26rpx;
  font-weight: 700;
  color: $cfy-text-primary;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.res-sub {
  font-size: 21rpx;
  color: $cfy-text-secondary;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.res-arrow {
  font-size: 22rpx;
  font-weight: 700;
  color: $cfy-primary;
  flex-shrink: 0;
}
</style>
