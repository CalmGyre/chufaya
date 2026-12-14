<template>
  <view class="cfy-page import-page">
    <!-- 顶部说明卡 -->
    <view class="import-hero">
      <text class="hero-eyebrow">SMART EXIF BATCH IMPORT</text>
      <text class="hero-title">📷 EXIF 批量智能导图</text>
      <text class="hero-desc">
        一次最多选 9 张原图，端侧自动提取拍摄时间与 GPS 坐标，反查省市景区并自动点亮沿途城市足迹
      </text>
      <button class="cfy-btn-primary pick-btn" :disabled="importing" @tap="chooseBatchPhotos">
        {{ items.length > 0 ? '＋ 继续添加照片' : '＋ 从相册批量选择旅行照片' }}
      </button>
    </view>

    <!-- 默认补录归属城市（供无 GPS / 微信转发照片使用） -->
    <view v-if="items.length > 0" class="cfy-card fallback-card">
      <text class="card-title">无 GPS 照片默认归属城市</text>
      <scroll-view scroll-x class="cfy-chip-scroll">
        <view class="cfy-chip-row">
          <view
            v-for="preset in PRESET_CHINA_CITIES"
            :key="preset.city"
            class="cfy-chip"
            :class="{ active: defaultCity === preset.city }"
            @tap="applyDefaultCity(preset)"
          >
            <text>{{ normalizeCityShortKey(preset.city) }}</text>
          </view>
        </view>
      </scroll-view>
      <view class="two-col">
        <input v-model="defaultProvince" class="cfy-input" placeholder="默认省份（如：云南省）" />
        <input v-model="defaultCity" class="cfy-input" placeholder="默认城市（如：大理白族自治州）" />
      </view>
    </view>

    <!-- 智能分组预览卡片列表 -->
    <view v-if="items.length > 0" class="batch-list">
      <view v-for="(item, idx) in items" :key="item.id" class="cfy-card batch-item">
        <image class="batch-thumb" :src="item.meta.localPath" mode="aspectFill" />
        <view class="batch-info">
          <view class="batch-top">
            <text class="batch-status" :class="{ ok: item.hasExifGps }">
              {{ item.hasExifGps ? '📍 EXIF 已自动定位' : '📝 使用默认城市' }}
            </text>
            <text class="remove-link" @tap="removeItem(idx)">移除</text>
          </view>

          <view class="two-col">
            <input v-model="item.province" class="mini-input" placeholder="省份" />
            <input v-model="item.city" class="mini-input" placeholder="城市" />
          </view>

          <view class="two-col">
            <input v-model="item.locationName" class="mini-input" placeholder="具体景点/地点" />
            <picker mode="date" :value="item.takenDate" @change="(e: any) => onItemDateChange(item, e.detail.value)">
              <view class="mini-input">{{ item.takenDate || '拍摄日期' }}</view>
            </picker>
          </view>
        </view>
      </view>
    </view>

    <!-- 底部一键批量上传与自动点亮栏 -->
    <view v-if="items.length > 0" class="cfy-card submit-bar cfy-safe-bottom">
      <view class="submit-summary">
        <text class="summary-main">
          共 {{ items.length }} 张照片 · 将自动归档至 {{ uniqueCityCount }} 座城市并点亮星图
        </text>
        <text v-if="progressText" class="summary-sub">{{ progressText }}</text>
      </view>
      <button
        class="cfy-btn-primary"
        :loading="importing"
        :disabled="importing"
        @tap="submitBatchImport"
      >
        {{ importing ? progressText || '批量上传归档中...' : `✦ 一键归档并点亮 (${items.length}张)` }}
      </button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  archivePhotoWallPhotos,
  batchRegeoPoints,
  requestMediaPresign,
  uploadVariantToPresignedUrl,
  type ArchivePhotoInput,
} from '@/api'
import { useAuthStore } from '@/stores/auth'
import { normalizeCityShortKey, resolvePreciseCoord } from '@/utils/chinaLocations'
import {
  DISPLAY_MAX_EDGE,
  DISPLAY_QUALITY,
  prepareImageVariant,
  THUMB_MAX_EDGE,
  THUMB_QUALITY,
  validateSelectedImage,
  type SelectedImageFileLike,
  type ValidatedImageMeta,
} from '@/utils/compress'
import {
  extractErrorMessage,
  getTodayDateString,
  PRESET_CHINA_CITIES,
  type PresetCityOption,
} from '@/utils/constants'
import { parsePhotoExif } from '@/utils/exif'
import { navigateTo, ROUTES, switchTab } from '@/utils/router'

interface BatchImportItem {
  id: string
  meta: ValidatedImageMeta
  province: string
  city: string
  locationName: string
  takenDate: string
  takenAtIso: string | null
  lng: number | null
  lat: number | null
  hasExifGps: boolean
}

const authStore = useAuthStore()
const items = ref<BatchImportItem[]>([])
const defaultProvince = ref('四川省')
const defaultCity = ref('成都市')
const importing = ref(false)
const progressText = ref('')

const uniqueCityCount = computed(() => {
  const set = new Set(items.value.map((i) => i.city.trim()).filter(Boolean))
  return set.size
})

function applyDefaultCity(preset: PresetCityOption): void {
  defaultProvince.value = preset.province
  defaultCity.value = preset.city
  for (const item of items.value) {
    if (!item.hasExifGps) {
      item.province = preset.province
      item.city = preset.city
      item.lng = preset.lng
      item.lat = preset.lat
    }
  }
}

function removeItem(idx: number): void {
  if (importing.value) return
  items.value.splice(idx, 1)
}

function onItemDateChange(item: BatchImportItem, val: string): void {
  item.takenDate = val
  item.takenAtIso = null
}

function chooseBatchPhotos(): void {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
    return
  }
  if (items.value.length >= 9) {
    uni.showToast({ title: '单次最多选择 9 张照片，请先归档当前列表', icon: 'none' })
    return
  }
  const remain = 9 - items.value.length
  uni.chooseImage({
    count: remain,
    sizeType: ['original', 'compressed'],
    success: async (res) => {
      const paths = res.tempFilePaths || []
      const tempFiles = (res.tempFiles || []) as Array<SelectedImageFileLike & File>
      const added: BatchImportItem[] = []
      const gpsPoints: Array<{ client_id: string; lng: number; lat: number; coord_type: 'gcj02' }> = []
      let skippedCount = 0

      uni.showLoading({ title: '正在读取 EXIF 信息...' })
      let toastMsg = ''
      try {
        for (let i = 0; i < paths.length; i++) {
          const checked = validateSelectedImage(paths[i], tempFiles[i])
          if (!checked.ok) {
            skippedCount += 1
            continue
          }
          const id = `imp_${Date.now()}_${i}_${Math.random().toString(16).slice(2, 6)}`
          const exif = await parsePhotoExif(paths[i], tempFiles[i] as unknown as File | undefined)
          const item: BatchImportItem = {
            id,
            meta: checked.meta,
            province: defaultProvince.value,
            city: defaultCity.value,
            locationName: '',
            takenDate: exif.takenDate || getTodayDateString(),
            takenAtIso: exif.takenAt,
            lng: exif.lng,
            lat: exif.lat,
            hasExifGps: exif.hasGps,
          }
          added.push(item)
          if (exif.hasGps && exif.lng !== null && exif.lat !== null) {
            gpsPoints.push({
              client_id: id,
              lng: exif.lng,
              lat: exif.lat,
              coord_type: 'gcj02',
            })
          }
        }

        // 批量逆地理编码自动填省/市/景区
        if (gpsPoints.length > 0) {
          try {
            const regeoRes = await batchRegeoPoints(gpsPoints, { showErrorToast: false })
            const byId = new Map(regeoRes.items.map((r) => [r.client_id, r]))
            for (const item of added) {
              const matched = byId.get(item.id)
              if (matched) {
                item.province = matched.province
                item.city = matched.city
                item.locationName = matched.location_name || ''
                item.lng = matched.lng
                item.lat = matched.lat
              }
            }
          } catch {
            // 网络异常时仍保留 EXIF 经纬度与默认城市
          }
        }

        items.value = [...items.value, ...added]
        const gpsCount = added.filter((a) => a.hasExifGps).length
        if (added.length === 0 && skippedCount > 0) {
          toastMsg = '所选图片格式不支持或超出 10MB 限制'
        } else if (gpsCount > 0) {
          toastMsg = `已解析 ${added.length} 张图，其中 ${gpsCount} 张自动识别了拍摄地`
        } else {
          toastMsg = `已选 ${added.length} 张图，可确认城市后一键归档`
        }
      } finally {
        uni.hideLoading()
      }
      if (toastMsg) {
        uni.showToast({ title: toastMsg, icon: 'none', duration: 2600 })
      }
    },
  })
}

async function submitBatchImport(): Promise<void> {
  if (importing.value || items.value.length === 0) return
  for (const item of items.value) {
    if (!item.province.trim() || !item.city.trim()) {
      uni.showToast({ title: '请确保每张照片都已填写省份和城市', icon: 'none' })
      return
    }
  }

  importing.value = true
  try {
    // 1. 按城市分组，逐张压缩、申请预签名并直传对象存储
    const byCity = new Map<
      string,
      { province: string; city: string; itemIds: string[]; photos: ArchivePhotoInput[] }
    >()
    for (let i = 0; i < items.value.length; i++) {
      const item = items.value[i]
      progressText.value = `正在处理第 ${i + 1}/${items.value.length} 张...`
      const [displayVariant, thumbVariant] = await Promise.all([
        prepareImageVariant(item.meta, { maxEdge: DISPLAY_MAX_EDGE, quality: DISPLAY_QUALITY }),
        prepareImageVariant(item.meta, { maxEdge: THUMB_MAX_EDGE, quality: THUMB_QUALITY }),
      ])

      const presignRes = await requestMediaPresign({
        scene: 'photo_wall',
        files: [
          {
            client_asset_id: item.id,
            mime_type: displayVariant.mimeType,
            file_size: displayVariant.fileSize,
            need_thumb: true,
          },
        ],
      })
      const presigned = presignRes.items[0]
      if (!presigned?.object_key || !presigned.thumb_key) {
        throw new Error('获取上传凭证失败')
      }

      const uploads = [uploadVariantToPresignedUrl(presigned.upload_url, displayVariant)]
      if (presigned.thumb_upload_url) {
        uploads.push(uploadVariantToPresignedUrl(presigned.thumb_upload_url, thumbVariant))
      }
      await Promise.all(uploads)

      const resolved = resolvePreciseCoord(item.province, item.city, item.locationName)
      const takenIso =
        item.takenAtIso || (item.takenDate ? `${item.takenDate}T12:00:00+08:00` : new Date().toISOString())

      const key = `${item.province.trim()}__${item.city.trim()}`
      const group = byCity.get(key) || {
        province: item.province.trim(),
        city: item.city.trim(),
        itemIds: [],
        photos: [],
      }
      group.itemIds.push(item.id)
      group.photos.push({
        object_key: presigned.object_key,
        thumb_key: presigned.thumb_key,
        location_name: item.locationName.trim() || null,
        taken_at: takenIso,
        lng: item.lng ?? resolved?.lng ?? null,
        lat: item.lat ?? resolved?.lat ?? null,
        coord_type: 'gcj02',
        width: displayVariant.width,
        height: displayVariant.height,
        file_size: displayVariant.fileSize,
        mime_type: displayVariant.mimeType,
        tags: ['旅途记忆'],
      })
      byCity.set(key, group)
    }

    // 2. 按城市批量落库并自动点亮城市星图（逐城成功即移除，避免部分失败重试重复归档）
    progressText.value = '正在归档并点亮沿途城市...'
    let newlyLitCount = 0
    for (const group of byCity.values()) {
      const res = await archivePhotoWallPhotos({
        province: group.province,
        city: group.city,
        auto_light_city: true,
        photos: group.photos,
      })
      if (res.city_auto_lit) newlyLitCount += 1
      const doneSet = new Set(group.itemIds)
      items.value = items.value.filter((it) => !doneSet.has(it.id))
    }

    items.value = []
    progressText.value = ''
    uni.showToast({
      title:
        newlyLitCount > 0
          ? `🎉 归档成功！自动点亮了 ${newlyLitCount} 座新城市`
          : '🎉 全部照片已按城市归档完成',
      icon: 'success',
      duration: 2400,
    })
    setTimeout(() => switchTab(ROUTES.HOME), 900)
  } catch (err) {
    uni.showToast({
      title: extractErrorMessage(err, '批量上传或归档失败，请重试'),
      icon: 'none',
      duration: 2800,
    })
  } finally {
    importing.value = false
    progressText.value = ''
  }
}
</script>

<style scoped lang="scss">
.import-page {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}

.import-hero {
  background: linear-gradient(145deg, rgba(13, 34, 59, 0.96) 0%, rgba(8, 19, 36, 0.96) 100%);
  border-radius: 30rpx;
  padding: 28rpx;
  color: #F8FAFC;
  border: 1rpx solid rgba(56, 189, 248, 0.28);
  display: flex;
  flex-direction: column;
  gap: 12rpx;
}

.hero-eyebrow {
  font-size: 19rpx;
  color: #67E8F9;
  font-weight: 700;
  letter-spacing: 2rpx;
}

.hero-title {
  font-size: 36rpx;
  font-weight: 800;
}

.hero-desc {
  font-size: 23rpx;
  color: #94A3B8;
  line-height: 1.55;
}

.pick-btn {
  margin-top: 8rpx;
}

.fallback-card {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
}

.card-title {
  font-size: 26rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.two-col {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12rpx;
}

.batch-list {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.batch-item {
  display: flex;
  gap: 16rpx;
  align-items: flex-start;
}

.batch-thumb {
  width: 148rpx;
  height: 148rpx;
  border-radius: 18rpx;
  flex-shrink: 0;
}

.batch-info {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}

.batch-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.batch-status {
  font-size: 21rpx;
  color: #94A3B8;
  font-weight: 700;

  &.ok {
    color: #34D399;
  }
}

.remove-link {
  font-size: 22rpx;
  color: #F87171;
}

.mini-input {
  height: 64rpx;
  line-height: 64rpx;
  padding: 0 14rpx;
  border-radius: 12rpx;
  background: var(--cfy-bg-input);
  border: 1rpx solid var(--cfy-border);
  color: $cfy-text-primary;
  font-size: 22rpx;
}

.submit-bar {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
}

.summary-main {
  display: block;
  font-size: 25rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.summary-sub {
  display: block;
  font-size: 22rpx;
  color: $cfy-primary;
  margin-top: 4rpx;
}
</style>
