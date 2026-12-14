<template>
  <view class="cfy-page photo-wall-page">
    <!-- 顶部概览与归档入口 -->
    <view class="cfy-card wall-header">
      <view class="wall-header__top">
        <view>
          <text class="wall-title">城市旅行照片墙</text>
          <text class="wall-sub">
            已归档 {{ summary.totalCities }} 座城市 · 共 {{ summary.totalPhotos }} 张旅行记忆
          </text>
        </view>
        <view class="header-btns">
          <button class="cfy-btn-secondary batch-btn" @tap="openBatchImport">📷 批量导图</button>
          <button class="cfy-btn-primary upload-btn" @tap="openArchiveModal">＋ 存档</button>
        </view>
      </view>

      <!-- 视图切换：城市封面墙 vs 照片流 -->
      <view class="view-tabs">
        <view
          class="view-tab"
          :class="{ active: activeTab === 'cities' }"
          @tap="switchTabMode('cities')"
        >
          <text>城市封面墙</text>
        </view>
        <view
          class="view-tab"
          :class="{ active: activeTab === 'photos' }"
          @tap="switchTabMode('photos')"
        >
          <text>照片流{{ activeCityFilter ? ` · ${activeCityFilter}` : '' }}</text>
        </view>
      </view>

      <!-- 搜索与筛选行 -->
      <view class="search-row">
        <input
          v-model="searchKeyword"
          class="cfy-input search-input"
          maxlength="100"
          placeholder="搜索城市、景点名或照片故事..."
          confirm-type="search"
          @confirm="triggerSearch"
        />
        <button class="cfy-btn-secondary search-btn" @tap="triggerSearch">搜索</button>
      </view>

      <view v-if="activeTab === 'photos'" class="filter-bar">
        <view class="filter-left">
          <text v-if="activeCityFilter" class="cfy-tag" @tap="clearCityFilter">
            城市：{{ activeCityFilter }} ✕
          </text>
          <text v-else class="filter-hint">全部城市照片</text>
        </view>
        <text class="sort-toggle" @tap="toggleOrder">
          {{ sortOrder === 'desc' ? '↓ 最新拍摄' : '↑ 最早拍摄' }}
        </text>
      </view>
    </view>

    <!-- 四态数据展示区 -->
    <PageState
      :status="pageStatus"
      loading-text="正在加载城市照片墙..."
      :skeleton-count="3"
      empty-icon="🖼"
      :empty-title="authStore.isLoggedIn ? '照片墙还是空的' : '登录后管理你的城市照片墙'"
      :empty-desc="
        authStore.isLoggedIn
          ? '按城市归档你最喜欢的旅行照片，可自动点亮城市足迹并设置专属封面。'
          : '登录后即可按城市批量归档照片、检索故事标签并云端同步。'
      "
      :empty-action-text="authStore.isLoggedIn ? '存档第一张照片' : '前往登录'"
      error-title="照片墙加载失败"
      :error-message="errorMessage"
      :show-auth-action="authFailed"
      @retry="loadData(true)"
      @action="handleEmptyAction"
    >
      <!-- 视图 1：城市封面墙 -->
      <view v-if="activeTab === 'cities'" class="city-grid">
        <view
          v-for="group in cityGroups"
          :key="`${group.province}-${group.city}`"
          class="cfy-card city-cover-card"
          @tap="enterCityPhotos(group.city)"
        >
          <SmartPhoto
            :src="group.cover_thumb_url"
            :label="group.city"
            :sub-label="group.province"
            height="220rpx"
            radius="20rpx"
          />
          <view class="city-cover-info">
            <view class="city-cover-row">
              <text class="city-cover-name">{{ group.city }}</text>
              <text class="city-cover-count">{{ group.photo_count }} 张</text>
            </view>
            <text class="city-cover-date">
              {{ group.province }} · {{ formatShortDate(group.latest_taken_at) }}
            </text>
            <view v-if="group.tags.length > 0" class="tag-row">
              <text v-for="t in group.tags.slice(0, 3)" :key="t" class="cfy-tag cfy-tag--muted">
                #{{ t }}
              </text>
            </view>
          </view>
        </view>
      </view>

      <!-- 视图 2：照片流 -->
      <view v-else class="photo-feed-wrap">
        <view class="photo-grid">
          <view
            v-for="item in photos"
            :key="item.id"
            class="cfy-card photo-card"
            @tap="openPhotoDetail(item.id)"
          >
            <view class="photo-thumb-wrap">
              <SmartPhoto
                :src="item.thumb_url || item.image_url"
                :label="item.title || item.location_name || item.city"
                :sub-label="item.city"
                height="240rpx"
                radius="18rpx"
              />
              <text v-if="item.is_city_cover" class="cover-pill">城市封面</text>
            </view>
            <view class="photo-meta">
              <text class="photo-title">{{ item.title || item.location_name || '未命名瞬间' }}</text>
              <text class="photo-loc">
                {{ item.city }}{{ item.location_name ? ` · ${item.location_name}` : '' }}
              </text>
              <text v-if="item.caption" class="photo-caption">{{ item.caption }}</text>
            </view>
          </view>
        </view>

        <view v-if="hasMore" class="load-more-wrap">
          <button
            class="cfy-btn-secondary"
            :loading="loadingMore"
            :disabled="loadingMore"
            @tap="loadMorePhotos"
          >
            {{ loadingMore ? '加载中...' : '加载更多照片' }}
          </button>
        </view>
      </view>
    </PageState>

    <!-- 存档新照片弹窗（吸顶标题 + 可滚动表单 + 固定底栏确认保存按钮） -->
    <view v-if="showArchiveModal" class="cfy-modal-mask" @tap="closeArchiveModal">
      <view class="cfy-modal-sheet cfy-modal-sheet--sticky" @tap.stop>
        <view class="cfy-modal-header">
          <text class="cfy-modal-title">存档照片至城市照片墙</text>
          <text class="cfy-modal-close" @tap="closeArchiveModal">✕</text>
        </view>

        <view class="cfy-modal-body">
          <view class="form-field">
            <text class="field-label">快速选择城市</text>
            <scroll-view scroll-x class="cfy-chip-scroll">
              <view class="cfy-chip-row">
                <view
                  v-for="preset in PRESET_CHINA_CITIES"
                  :key="preset.city"
                  class="cfy-chip"
                  :class="{ active: archiveForm.city === preset.city }"
                  @tap="pickPresetCity(preset)"
                >
                  <text>{{ normalizeCityShortKey(preset.city) }}</text>
                </view>
              </view>
            </scroll-view>
          </view>

          <view class="two-col">
            <view class="form-field">
              <text class="field-label">省份 *</text>
              <input
                v-model="archiveForm.province"
                class="cfy-input"
                maxlength="50"
                placeholder="如：湖南省"
                @input="handleManualLocationInput"
              />
            </view>
            <view class="form-field">
              <text class="field-label">城市 *</text>
              <input
                v-model="archiveForm.city"
                class="cfy-input"
                maxlength="50"
                placeholder="如：长沙市"
                @input="handleManualLocationInput"
              />
            </view>
          </view>

          <view class="two-col">
            <view class="form-field">
              <text class="field-label">照片标题</text>
              <input
                v-model="archiveForm.title"
                class="cfy-input"
                maxlength="100"
                placeholder="如：橘子洲晚霞"
              />
            </view>
            <view class="form-field">
              <text class="field-label">具体拍摄地点</text>
              <input
                v-model="archiveForm.location_name"
                class="cfy-input"
                maxlength="120"
                placeholder="如：橘子洲"
                @input="handleManualLocationInput"
              />
            </view>
          </view>

          <view v-if="currentCityLandmarks.length > 0" class="form-field">
            <text class="field-label">热门具体地点速选（自动匹配精准坐标）</text>
            <scroll-view scroll-x class="cfy-chip-scroll">
              <view class="cfy-chip-row">
                <view
                  v-for="spot in currentCityLandmarks"
                  :key="spot.name"
                  class="cfy-chip"
                  :class="{ active: archiveForm.location_name === spot.name }"
                  @tap="pickArchiveLandmark(spot)"
                >
                  <text>{{ spot.name }}</text>
                </view>
              </view>
            </scroll-view>
          </view>

          <view class="form-field">
            <view class="label-row">
              <text class="field-label">上传旅行照片（JPG/PNG/WebP/HEIC，≤ 10MB）*</text>
              <text class="pick-link" @tap="chooseLocalImage">
                {{ selectedImage ? '重新选图' : '从相册选图' }}
              </text>
            </view>

            <view v-if="selectedImage" class="picked-preview" @tap="chooseLocalImage">
              <image class="picked-preview__img" :src="selectedImage.localPath" mode="aspectFill" />
              <view class="picked-preview__info">
                <text class="picked-preview__name">已选定图片（点击下方「确认上传并保存」提交）</text>
                <text class="picked-preview__meta">
                  {{ selectedImage.mimeType }}
                  {{ selectedImage.fileSize ? ` · ${(selectedImage.fileSize / 1024 / 1024).toFixed(2)}MB` : '' }}
                </text>
              </view>
            </view>
            <view v-else class="upload-dropzone" @tap="chooseLocalImage">
              <text class="upload-dropzone__title">＋ 点击从相册选择照片</text>
              <text class="upload-dropzone__hint">自动双规格压缩（展示图 + 缩略图）并安全直传云端</text>
            </view>
          </view>

          <view class="form-field">
            <text class="field-label">拍摄日期（选图自动提取 EXIF，支持手动修改）</text>
            <picker mode="date" :value="archiveForm.taken_date" @change="onArchiveDateChange">
              <view class="cfy-input">{{ archiveForm.taken_date || '选择拍摄日期' }}</view>
            </picker>
          </view>

          <view class="form-field">
            <text class="field-label">标签（逗号分隔，最多 10 个）</text>
            <input
              v-model="archiveForm.tagsText"
              class="cfy-input"
              maxlength="200"
              placeholder="如：慢游, 美食, 建筑"
            />
          </view>

          <view class="form-field">
            <text class="field-label">照片背后的故事</text>
            <textarea
              v-model="archiveForm.caption"
              class="cfy-textarea"
              maxlength="500"
              placeholder="写下这张照片拍摄时的心情与小故事..."
            />
          </view>

          <view class="switch-row" @tap="archiveForm.auto_light_city = !archiveForm.auto_light_city">
            <text class="switch-label">存档时精准点亮该地点足迹</text>
            <view class="switch-pill" :class="{ on: archiveForm.auto_light_city }">
              <view class="switch-knob" />
            </view>
          </view>

          <view class="switch-row" @tap="archiveForm.is_city_cover = !archiveForm.is_city_cover">
            <text class="switch-label">设为该城市照片墙封面</text>
            <view class="switch-pill" :class="{ on: archiveForm.is_city_cover }">
              <view class="switch-knob" />
            </view>
          </view>
        </view>

        <view class="cfy-modal-footer">
          <button
            class="cfy-btn-ghost cfy-modal-footer__cancel"
            :disabled="submitting"
            @tap="closeArchiveModal"
          >
            取消
          </button>
          <button
            class="cfy-btn-primary cfy-modal-footer__confirm"
            :loading="submitting"
            :disabled="submitting"
            @tap="submitArchive"
          >
            {{ submitting ? uploadStageText : '确认上传并保存' }}
          </button>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { onLoad, onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import {
  archivePhotoWallPhotos,
  batchRegeoPoints,
  fetchPhotoWallCities,
  fetchPhotoWallPhotos,
  requestMediaPresign,
  uploadVariantToPresignedUrl,
  type CityPhotoWallGroup,
  type PhotoWallItem,
} from '@/api'
import PageState, { type PageViewStatus } from '@/components/PageState.vue'
import SmartPhoto from '@/components/SmartPhoto.vue'
import { useAuthStore } from '@/stores/auth'
import { useUploadQueueStore } from '@/stores/uploadQueue'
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
  findCityShape,
  getLandmarksForCity,
  normalizeCityShortKey,
  resolvePreciseCoord,
  type LandmarkSpotEntry,
} from '@/utils/chinaLocations'
import {
  extractErrorMessage,
  formatShortDate,
  getTodayDateString,
  isAuthError,
  PRESET_CHINA_CITIES,
  safeDecodeURIComponent,
  type PresetCityOption,
} from '@/utils/constants'
import { parsePhotoExif } from '@/utils/exif'
import { createRequestSequencer, debounce } from '@/utils/debounce'
import { navigateTo, ROUTES } from '@/utils/router'

const authStore = useAuthStore()
const uploadQueueStore = useUploadQueueStore()
const reqSeq = createRequestSequencer()

const activeTab = ref<'cities' | 'photos'>('cities')
const pageStatus = ref<PageViewStatus>('loading')
const errorMessage = ref('')
const authFailed = ref(false)
const submitting = ref(false)
const uploadStageText = ref('存档中...')
const loadingMore = ref(false)
const selectedImage = ref<ValidatedImageMeta | null>(null)

const summary = reactive({
  totalCities: 0,
  totalPhotos: 0,
})

const searchKeyword = ref('')
const activeCityFilter = ref('')
const sortOrder = ref<'desc' | 'asc'>('desc')

const cityGroups = ref<CityPhotoWallGroup[]>([])
const photos = ref<PhotoWallItem[]>([])
const page = ref(1)
const hasMore = ref(false)

const showArchiveModal = ref(false)
const archiveForm = reactive({
  province: '四川省',
  city: '成都市',
  lng: 104.065735 as number | null,
  lat: 30.659462 as number | null,
  title: '',
  location_name: '',
  taken_date: getTodayDateString(),
  taken_at_iso: '' as string,
  caption: '',
  tagsText: '旅途, 风景',
  object_key: '',
  auto_light_city: true,
  is_city_cover: true,
})

async function loadData(resetPage = true): Promise<boolean> {
  if (!authStore.isLoggedIn) {
    summary.totalCities = 0
    summary.totalPhotos = 0
    cityGroups.value = []
    photos.value = []
    authFailed.value = false
    errorMessage.value = ''
    pageStatus.value = 'empty'
    return true
  }

  const token = reqSeq.next()
  if (resetPage) {
    page.value = 1
    pageStatus.value = 'loading'
  }
  errorMessage.value = ''
  authFailed.value = false

  try {
    const groupsRes = await fetchPhotoWallCities(
      { q: searchKeyword.value.trim() || undefined },
      { showErrorToast: false },
    )
    if (!reqSeq.isLatest(token)) return true
    summary.totalCities = groupsRes.total_cities
    summary.totalPhotos = groupsRes.total_photos
    cityGroups.value = groupsRes.cities

    if (activeTab.value === 'cities') {
      pageStatus.value = cityGroups.value.length > 0 ? 'ready' : 'empty'
      return true
    }

    const photosRes = await fetchPhotoWallPhotos(
      {
        city: activeCityFilter.value || undefined,
        q: searchKeyword.value.trim() || undefined,
        order: sortOrder.value,
        page: page.value,
        page_size: 20,
      },
      { showErrorToast: false },
    )
    if (!reqSeq.isLatest(token)) return true
    photos.value = resetPage ? photosRes.items : [...photos.value, ...photosRes.items]
    hasMore.value = photosRes.has_more
    pageStatus.value = photos.value.length > 0 ? 'ready' : 'empty'
    return true
  } catch (err) {
    if (!reqSeq.isLatest(token)) return false
    if (!resetPage && photos.value.length > 0) {
      uni.showToast({
        title: extractErrorMessage(err, '加载更多失败，请重试'),
        icon: 'none',
      })
      return false
    }
    authFailed.value = isAuthError(err)
    errorMessage.value = extractErrorMessage(err, '城市照片墙加载失败')
    pageStatus.value = 'error'
    return false
  }
}

const triggerSearch = debounce(() => {
  void loadData(true)
}, 280)

async function loadMorePhotos(): Promise<void> {
  if (loadingMore.value || !hasMore.value) return
  loadingMore.value = true
  page.value += 1
  try {
    const ok = await loadData(false)
    if (!ok) {
      page.value = Math.max(1, page.value - 1)
    }
  } finally {
    loadingMore.value = false
  }
}

function switchTabMode(tab: 'cities' | 'photos'): void {
  if (activeTab.value === tab) return
  activeTab.value = tab
  void loadData(true)
}

function enterCityPhotos(city: string): void {
  activeCityFilter.value = city
  activeTab.value = 'photos'
  void loadData(true)
}

function clearCityFilter(): void {
  activeCityFilter.value = ''
  void loadData(true)
}

function toggleOrder(): void {
  sortOrder.value = sortOrder.value === 'desc' ? 'asc' : 'desc'
  void loadData(true)
}

const currentCityLandmarks = computed(() => getLandmarksForCity(archiveForm.city))

function closeArchiveModal(): void {
  if (submitting.value) return
  showArchiveModal.value = false
}

function handleManualLocationInput(): void {
  const resolved = resolvePreciseCoord(
    archiveForm.province,
    archiveForm.city,
    archiveForm.location_name,
  )
  archiveForm.lng = resolved ? resolved.lng : null
  archiveForm.lat = resolved ? resolved.lat : null
}

function pickArchiveLandmark(spot: LandmarkSpotEntry): void {
  archiveForm.location_name = spot.name
  archiveForm.lng = spot.lng
  archiveForm.lat = spot.lat
}

function onArchiveDateChange(e: { detail: { value: string } }): void {
  archiveForm.taken_date = e.detail.value
  archiveForm.taken_at_iso = ''
}

function openArchiveModal(): void {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
    return
  }
  selectedImage.value = null
  archiveForm.object_key = ''
  archiveForm.taken_date = getTodayDateString()
  archiveForm.taken_at_iso = ''
  if (activeCityFilter.value) {
    const matched = PRESET_CHINA_CITIES.find((c) => c.city === activeCityFilter.value)
    if (matched) {
      pickPresetCity(matched)
    } else {
      const shape = findCityShape(activeCityFilter.value)
      if (shape) {
        archiveForm.province = shape.province
        archiveForm.city = shape.name
        archiveForm.lng = shape.lng
        archiveForm.lat = shape.lat
      } else {
        archiveForm.city = activeCityFilter.value
        archiveForm.lng = null
        archiveForm.lat = null
      }
    }
  }
  showArchiveModal.value = true
}

function pickPresetCity(preset: PresetCityOption): void {
  archiveForm.province = preset.province
  archiveForm.city = preset.city
  archiveForm.lng = preset.lng
  archiveForm.lat = preset.lat
}

function openBatchImport(): void {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
    return
  }
  navigateTo(ROUTES.IMPORT_PREVIEW)
}

function chooseLocalImage(): void {
  if (submitting.value) return
  uni.chooseImage({
    count: 1,
    sizeType: ['original', 'compressed'],
    success: async (res) => {
      const path = res.tempFilePaths?.[0] || ''
      const tempFiles = res.tempFiles as Array<SelectedImageFileLike & File> | undefined
      const checked = validateSelectedImage(path, tempFiles?.[0])
      if (!checked.ok) {
        uni.showToast({ title: checked.message, icon: 'none', duration: 2800 })
        return
      }
      selectedImage.value = checked.meta

      // 自动读取原图 EXIF 拍摄时间与 GPS 并反查省/市/景区
      const exif = await parsePhotoExif(path, tempFiles?.[0] as unknown as File | undefined)
      if (exif.takenDate) {
        archiveForm.taken_date = exif.takenDate
        archiveForm.taken_at_iso = exif.takenAt || ''
      }
      if (exif.hasGps && exif.lng !== null && exif.lat !== null) {
        archiveForm.lng = exif.lng
        archiveForm.lat = exif.lat
        try {
          const regeo = await batchRegeoPoints(
            [{ client_id: 'single', lng: exif.lng, lat: exif.lat, coord_type: 'gcj02' }],
            { showErrorToast: false },
          )
          const hit = regeo.items[0]
          if (hit) {
            archiveForm.province = hit.province
            archiveForm.city = hit.city
            if (hit.location_name) archiveForm.location_name = hit.location_name
            uni.showToast({ title: `📍 EXIF 已自动定位：${hit.city}`, icon: 'none' })
          }
        } catch {
          // 忽略逆地理编码异常
        }
      }
    },
    fail: (err) => {
      const msg = String((err as { errMsg?: string })?.errMsg || '')
      if (!msg.toLowerCase().includes('cancel')) {
        uni.showToast({ title: '打开相册失败，请检查相册访问权限', icon: 'none' })
      }
    },
  })
}

async function submitArchive(): Promise<void> {
  if (submitting.value) return
  if (!archiveForm.province.trim() || !archiveForm.city.trim()) {
    uni.showToast({ title: '请填写省份和城市', icon: 'none' })
    return
  }
  if (!selectedImage.value) {
    uni.showToast({ title: '请先从相册选择一张旅行照片', icon: 'none' })
    return
  }

  const tags = Array.from(
    new Set(
      archiveForm.tagsText
        .split(/[,，\s]+/)
        .map((s) => s.trim())
        .filter(Boolean),
    ),
  )
  if (tags.length > 10) {
    uni.showToast({ title: '标签数量最多支持 10 个', icon: 'none' })
    return
  }

  const clientAssetId = `pw_${Date.now()}_${Math.random().toString(16).slice(2, 8)}`
  submitting.value = true
  uploadStageText.value = '压缩图片中...'

  uploadQueueStore.enqueue([
    {
      clientAssetId,
      tripId: 0,
      localPath: selectedImage.value.localPath,
      status: 'uploading',
    },
  ])

  try {
    // 1. 端侧压缩双规格（展示图 1920px + 缩略图 480px）
    const [displayVariant, thumbVariant] = await Promise.all([
      prepareImageVariant(selectedImage.value, {
        maxEdge: DISPLAY_MAX_EDGE,
        quality: DISPLAY_QUALITY,
      }),
      prepareImageVariant(selectedImage.value, {
        maxEdge: THUMB_MAX_EDGE,
        quality: THUMB_QUALITY,
      }),
    ])

    // 2. 向后端申请用户隔离预签名 PUT URL（服务端强校验 MIME 与 ≤ 10MB 大小上限）
    uploadStageText.value = '申请上传凭证...'
    const presignRes = await requestMediaPresign({
      scene: 'photo_wall',
      files: [
        {
          client_asset_id: clientAssetId,
          mime_type: displayVariant.mimeType,
          file_size: displayVariant.fileSize,
          need_thumb: true,
        },
      ],
    })
    const presigned = presignRes.items[0]
    if (!presigned || !presigned.object_key || !presigned.thumb_key) {
      throw new Error('未获取到有效的图片上传凭证')
    }

    // 3. 直传原图与缩略图至 S3/MinIO
    uploadStageText.value = '上传云端中...'
    const uploadTasks: Promise<void>[] = [
      uploadVariantToPresignedUrl(presigned.upload_url, displayVariant),
    ]
    if (presigned.thumb_upload_url) {
      uploadTasks.push(uploadVariantToPresignedUrl(presigned.thumb_upload_url, thumbVariant))
    }
    await Promise.all(uploadTasks)

    // 4. 写入照片墙存档记录（自动匹配具体地点或城市的精确 GCJ-02 坐标）
    uploadStageText.value = '保存存档中...'
    const resolvedCoord = resolvePreciseCoord(
      archiveForm.province,
      archiveForm.city,
      archiveForm.location_name,
    )
    const finalLng = archiveForm.lng ?? resolvedCoord?.lng ?? null
    const finalLat = archiveForm.lat ?? resolvedCoord?.lat ?? null

    const res = await archivePhotoWallPhotos({
      province: archiveForm.province.trim(),
      city: archiveForm.city.trim(),
      auto_light_city: archiveForm.auto_light_city,
      photos: [
        {
          object_key: presigned.object_key,
          thumb_key: presigned.thumb_key,
          title: archiveForm.title.trim() || null,
          location_name: archiveForm.location_name.trim() || null,
          caption: archiveForm.caption.trim() || null,
          taken_at: archiveForm.taken_at_iso || (archiveForm.taken_date ? `${archiveForm.taken_date}T12:00:00+08:00` : new Date().toISOString()),
          lng: finalLng,
          lat: finalLat,
          coord_type: 'gcj02',
          width: displayVariant.width,
          height: displayVariant.height,
          file_size: displayVariant.fileSize,
          mime_type: displayVariant.mimeType,
          tags: tags.length > 0 ? tags : null,
          is_city_cover: archiveForm.is_city_cover,
        },
      ],
    })

    uploadQueueStore.updateTaskStatus(clientAssetId, 'synced', {
      objectKey: presigned.object_key,
      thumbKey: presigned.thumb_key,
    })
    uploadQueueStore.clearCompleted()

    showArchiveModal.value = false
    selectedImage.value = null
    archiveForm.title = ''
    archiveForm.location_name = ''
    archiveForm.caption = ''

    uni.showToast({
      title: res.city_auto_lit ? '已上传并自动点亮城市' : `成功存档 ${res.archived_count} 张`,
      icon: 'success',
    })
    await loadData(true)
  } catch (err) {
    uploadQueueStore.updateTaskStatus(clientAssetId, 'failed')
    uni.showToast({
      title: extractErrorMessage(err, '图片上传或存档失败，请重试'),
      icon: 'none',
      duration: 2800,
    })
  } finally {
    submitting.value = false
    uploadStageText.value = '存档中...'
  }
}

function openPhotoDetail(photoId: number): void {
  navigateTo(ROUTES.PHOTO_DETAIL, { query: { id: photoId } })
}

function handleEmptyAction(): void {
  if (!authStore.isLoggedIn) {
    navigateTo(ROUTES.AUTH)
  } else {
    openArchiveModal()
  }
}

onLoad((query) => {
  if (query?.city) {
    activeCityFilter.value = safeDecodeURIComponent(String(query.city))
    activeTab.value = 'photos'
  }
})

onShow(() => {
  void loadData(true)
})

onPullDownRefresh(async () => {
  await loadData(true)
  uni.stopPullDownRefresh()
})
</script>

<style scoped lang="scss">
.photo-wall-page {
  display: flex;
  flex-direction: column;
  gap: 22rpx;
}

.wall-header {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}

.wall-header__top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16rpx;
}

.wall-title {
  display: block;
  font-size: 34rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.wall-sub {
  display: block;
  margin-top: 4rpx;
  font-size: 23rpx;
  color: $cfy-text-secondary;
}

.upload-btn {
  height: 68rpx;
  min-height: 68rpx;
  line-height: 1.1;
  padding: 0 22rpx;
  margin: 0;
  font-size: 23rpx;
  white-space: nowrap;
  flex-shrink: 0;
}

.view-tabs {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  padding: 6rpx;
  border-radius: $cfy-radius-pill;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
}

.view-tab {
  height: 68rpx;
  border-radius: $cfy-radius-pill;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 25rpx;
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

.search-row {
  display: flex;
  gap: 14rpx;
  align-items: center;
}

.search-input {
  flex: 1;
  height: 78rpx;
}

.search-btn {
  height: 78rpx;
  padding: 0 28rpx;
  margin: 0;
  flex-shrink: 0;
}

.filter-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.filter-hint {
  font-size: 23rpx;
  color: $cfy-text-muted;
}

.sort-toggle {
  font-size: 24rpx;
  font-weight: 600;
  color: $cfy-primary;
}

.city-grid,
.photo-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 18rpx;
}

.city-cover-card,
.photo-card {
  padding: 16rpx;
  display: flex;
  flex-direction: column;
  gap: 12rpx;
}

.city-cover-info,
.photo-meta {
  display: flex;
  flex-direction: column;
  gap: 6rpx;
  padding: 0 4rpx;
}

.city-cover-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.city-cover-name {
  font-size: 28rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.city-cover-count {
  font-size: 22rpx;
  font-weight: 700;
  color: $cfy-primary;
}

.city-cover-date {
  font-size: 21rpx;
  color: $cfy-text-muted;
}

.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8rpx;
  margin-top: 4rpx;
}

.photo-thumb-wrap {
  position: relative;
}

.cover-pill {
  position: absolute;
  top: 12rpx;
  left: 12rpx;
  padding: 5rpx 14rpx;
  border-radius: 999rpx;
  background: linear-gradient(135deg, rgba(6, 182, 212, 0.92) 0%, rgba(37, 99, 235, 0.92) 100%);
  color: #FFFFFF;
  font-size: 20rpx;
  font-weight: 700;
  box-shadow: 0 4rpx 12rpx rgba(2, 6, 23, 0.45);
}

.photo-title {
  font-size: 26rpx;
  font-weight: 700;
  color: $cfy-text-primary;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.photo-loc {
  font-size: 21rpx;
  color: $cfy-primary;
}

.photo-caption {
  font-size: 22rpx;
  color: $cfy-text-secondary;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.photo-feed-wrap {
  display: flex;
  flex-direction: column;
  gap: 24rpx;
}

.load-more-wrap {
  display: flex;
  justify-content: center;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}

.field-label {
  font-size: 24rpx;
  font-weight: 600;
  color: $cfy-text-secondary;
}

.label-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.pick-link {
  font-size: 23rpx;
  font-weight: 700;
  color: $cfy-primary;
}

.upload-dropzone {
  padding: 28rpx 22rpx;
  border-radius: 20rpx;
  border: 2rpx dashed rgba(56, 189, 248, 0.4);
  background: rgba(6, 182, 212, 0.1);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8rpx;
  text-align: center;
}

.upload-dropzone__title {
  font-size: 26rpx;
  font-weight: 700;
  color: $cfy-primary;
}

.upload-dropzone__hint {
  font-size: 21rpx;
  color: $cfy-text-secondary;
}

.picked-preview {
  display: flex;
  align-items: center;
  gap: 18rpx;
  padding: 16rpx;
  border-radius: 20rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
}

.picked-preview__img {
  width: 112rpx;
  height: 112rpx;
  border-radius: 14rpx;
  flex-shrink: 0;
  background-color: $cfy-bg-muted;
}

.picked-preview__info {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 6rpx;
}

.picked-preview__name {
  font-size: 24rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.picked-preview__meta {
  font-size: 21rpx;
  color: $cfy-text-muted;
}

.two-col {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16rpx;
}

.switch-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12rpx 0;
}

.switch-label {
  font-size: 26rpx;
  color: $cfy-text-primary;
  font-weight: 500;
}

.switch-pill {
  width: 86rpx;
  height: 46rpx;
  border-radius: 999rpx;
  background: rgba(148, 163, 184, 0.25);
  border: 1rpx solid rgba(148, 163, 184, 0.22);
  padding: 4rpx;
  display: flex;
  align-items: center;
  transition: background 0.2s ease, border-color 0.2s ease;

  &.on {
    background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
    border-color: rgba(103, 232, 249, 0.6);
    justify-content: flex-end;
  }
}

.switch-knob {
  width: 38rpx;
  height: 38rpx;
  border-radius: 999rpx;
  background-color: #FFFFFF;
}

.header-btns {
  display: flex;
  align-items: center;
  gap: 10rpx;
  flex-shrink: 0;
}

.batch-btn {
  height: 68rpx;
  min-height: 68rpx;
  line-height: 1.1;
  padding: 0 20rpx;
  font-size: 22rpx;
  white-space: nowrap;
  margin: 0;
}
</style>
