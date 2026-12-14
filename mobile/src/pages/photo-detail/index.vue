<template>
  <view class="cfy-page photo-detail-page">
    <PageState
      :status="pageStatus"
      loading-text="正在加载照片元信息..."
      :skeleton-count="2"
      empty-icon="📷"
      empty-title="未找到该照片存档"
      empty-desc="请从城市照片墙选择一张照片查看详情。"
      empty-action-text="前往城市照片墙"
      error-title="照片详情加载失败"
      :error-message="errorMessage"
      :show-auth-action="authFailed"
      @retry="loadDetail"
      @action="goPhotoWall"
    >
      <view v-if="photo" class="detail-body">
        <!-- 大图展示区（点击可全屏预览） -->
        <view class="photo-stage" @tap="previewLargeImage">
          <SmartPhoto
            :src="photo.image_url || photo.thumb_url"
            :label="photo.title || photo.location_name || photo.city"
            :sub-label="`${photo.province} · ${photo.city}`"
            height="560rpx"
            radius="28rpx"
            mode="aspectFill"
          />
          <text v-if="photo.is_city_cover" class="stage-cover-tag">✦ 当前城市封面</text>
        </view>

        <!-- 元信息卡片 -->
        <view class="cfy-card meta-card">
          <view class="meta-top">
            <text class="photo-title">{{ photo.title || photo.location_name || '未命名旅行照片' }}</text>
            <text class="cfy-tag">{{ photo.city }}</text>
          </view>

          <view class="meta-list">
            <view class="meta-row">
              <text class="meta-label">拍摄地区</text>
              <text class="meta-val">
                {{ photo.province }} · {{ photo.city }}
                <text v-if="photo.location_name">（{{ photo.location_name }}）</text>
              </text>
            </view>
            <view class="meta-row">
              <text class="meta-label">拍摄日期</text>
              <text class="meta-val">{{ formatShortDate(photo.taken_at) }}</text>
            </view>
          </view>

          <view v-if="photo.caption" class="story-box">
            <text class="story-label">照片故事</text>
            <text class="story-text">{{ photo.caption }}</text>
          </view>

          <view v-if="photo.tags.length > 0" class="tags-wrap">
            <text v-for="t in photo.tags" :key="t" class="cfy-tag cfy-tag--accent">#{{ t }}</text>
          </view>
        </view>

        <!-- 底部操作栏（安全区兼容） -->
        <view class="action-bar cfy-safe-bottom">
          <button class="cfy-btn-primary action-btn" :disabled="working" @tap="openEdit">
            编辑信息
          </button>
          <button
            class="cfy-btn-secondary action-btn"
            :disabled="photo.is_city_cover || working"
            @tap="handleSetCover"
          >
            {{ photo.is_city_cover ? '已是封面' : '设为封面' }}
          </button>
          <button class="cfy-btn-danger action-btn" :disabled="working" @tap="handleDelete">
            删除
          </button>
        </view>
      </view>
    </PageState>

    <!-- 编辑照片信息弹窗 -->
    <view v-if="showEditModal" class="cfy-modal-mask" @tap="closeEditModal">
      <view class="cfy-modal-sheet" @tap.stop>
        <view class="cfy-modal-header">
          <text class="cfy-modal-title">编辑照片存档</text>
          <text class="cfy-modal-close" @tap="closeEditModal">✕</text>
        </view>

        <view class="form-field">
          <text class="field-label">标题</text>
          <input v-model="editForm.title" class="cfy-input" maxlength="100" placeholder="输入照片标题" />
        </view>

        <view class="form-field">
          <text class="field-label">拍摄景点 / 地点</text>
          <input
            v-model="editForm.location_name"
            class="cfy-input"
            maxlength="120"
            placeholder="如：宽窄巷子"
          />
        </view>

        <view class="form-field">
          <text class="field-label">拍摄日期（支持补录历史旅行日期）</text>
          <picker mode="date" :value="editForm.takenDate" @change="(e: any) => (editForm.takenDate = e.detail.value)">
            <view class="cfy-input">{{ editForm.takenDate || '选择拍摄日期' }}</view>
          </picker>
        </view>

        <view class="form-field">
          <text class="field-label">标签（逗号分隔，最多 10 个）</text>
          <input
            v-model="editForm.tagsText"
            class="cfy-input"
            maxlength="200"
            placeholder="如：夜景, 美食"
          />
        </view>

        <view class="form-field">
          <text class="field-label">故事与备注</text>
          <textarea
            v-model="editForm.caption"
            class="cfy-textarea"
            maxlength="500"
            placeholder="补充照片背后的回忆..."
          />
        </view>

        <button class="cfy-btn-primary" :loading="working" :disabled="working" @tap="submitEdit">
          {{ working ? '保存中...' : '保存修改' }}
        </button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import {
  deletePhotoWallItem,
  fetchPhotoWallDetail,
  setPhotoWallCityCover,
  updatePhotoWallItem,
  type PhotoWallItem,
} from '@/api'
import PageState, { type PageViewStatus } from '@/components/PageState.vue'
import SmartPhoto from '@/components/SmartPhoto.vue'
import { useAuthStore } from '@/stores/auth'
import { extractErrorMessage, formatShortDate, isAuthError } from '@/utils/constants'
import { navigateBack, navigateTo, ROUTES } from '@/utils/router'

const authStore = useAuthStore()

const photoId = ref<number | null>(null)
const photo = ref<PhotoWallItem | null>(null)
const pageStatus = ref<PageViewStatus>('loading')
const errorMessage = ref('')
const authFailed = ref(false)
const working = ref(false)

const showEditModal = ref(false)
const editForm = reactive({
  title: '',
  location_name: '',
  takenDate: '',
  caption: '',
  tagsText: '',
})

async function loadDetail(): Promise<void> {
  if (!authStore.isLoggedIn) {
    authFailed.value = true
    errorMessage.value = '请先登录后查看照片存档详情'
    pageStatus.value = 'error'
    return
  }

  if (!photoId.value) {
    pageStatus.value = 'empty'
    return
  }

  pageStatus.value = 'loading'
  errorMessage.value = ''
  authFailed.value = false

  try {
    photo.value = await fetchPhotoWallDetail(photoId.value, { showErrorToast: false })
    pageStatus.value = 'ready'
  } catch (err) {
    authFailed.value = isAuthError(err)
    errorMessage.value = extractErrorMessage(err, '无法加载该照片详情')
    pageStatus.value = 'error'
  }
}

function previewLargeImage(): void {
  const url = photo.value?.image_url || photo.value?.thumb_url
  if (!url) return
  uni.previewImage({ urls: [url], current: url })
}

function closeEditModal(): void {
  if (working.value) return
  showEditModal.value = false
}

function openEdit(): void {
  if (!photo.value || working.value) return
  editForm.title = photo.value.title || ''
  editForm.location_name = photo.value.location_name || ''
  editForm.takenDate = photo.value.taken_at ? photo.value.taken_at.slice(0, 10) : ''
  editForm.caption = photo.value.caption || ''
  editForm.tagsText = photo.value.tags.join(', ')
  showEditModal.value = true
}

async function submitEdit(): Promise<void> {
  if (!photo.value || working.value) return
  const tags = Array.from(
    new Set(
      editForm.tagsText
        .split(/[,，\s]+/)
        .map((s) => s.trim())
        .filter(Boolean),
    ),
  )
  if (tags.length > 10) {
    uni.showToast({ title: '标签数量最多支持 10 个', icon: 'none' })
    return
  }

  working.value = true
  try {
    photo.value = await updatePhotoWallItem(photo.value.id, {
      title: editForm.title.trim() || null,
      location_name: editForm.location_name.trim() || null,
      taken_at: editForm.takenDate ? `${editForm.takenDate}T12:00:00+08:00` : undefined,
      caption: editForm.caption.trim() || null,
      tags,
    })
    showEditModal.value = false
    uni.showToast({ title: '已保存修改', icon: 'success' })
  } catch {
    // 错误已由统一网络拦截器提示
  } finally {
    working.value = false
  }
}

async function handleSetCover(): Promise<void> {
  if (!photo.value || working.value || photo.value.is_city_cover) return
  working.value = true
  try {
    await setPhotoWallCityCover(photo.value.id)
    photo.value = { ...photo.value, is_city_cover: true }
    uni.showToast({ title: '已设为城市封面', icon: 'success' })
  } catch {
    // 错误已由统一网络拦截器提示
  } finally {
    working.value = false
  }
}

function handleDelete(): void {
  if (!photo.value || working.value) return
  const targetId = photo.value.id
  uni.showModal({
    title: '删除照片存档',
    content: '仅从云端照片墙移除该记录，不会删除本地相册原图，确定删除吗？',
    confirmColor: '#DC2626',
    success: async (res) => {
      if (!res.confirm || working.value) return
      working.value = true
      let deleted = false
      try {
        await deletePhotoWallItem(targetId)
        deleted = true
        uni.showToast({ title: '已删除存档', icon: 'none' })
        setTimeout(() => {
          navigateBack()
          working.value = false
        }, 260)
      } catch {
        // 错误已由统一网络拦截器提示
      } finally {
        if (!deleted) {
          working.value = false
        }
      }
    },
  })
}

function goPhotoWall(): void {
  navigateTo(ROUTES.PHOTO_WALL)
}

onLoad((query) => {
  const parsed = Number(query?.id)
  photoId.value = Number.isFinite(parsed) && parsed > 0 ? parsed : null
  void loadDetail()
})
</script>

<style scoped lang="scss">
.photo-detail-page {
  min-height: 100vh;
}

.detail-body {
  display: flex;
  flex-direction: column;
  gap: 24rpx;
}

.photo-stage {
  position: relative;
}

.stage-cover-tag {
  position: absolute;
  top: 20rpx;
  left: 20rpx;
  padding: 8rpx 20rpx;
  border-radius: 999rpx;
  background: linear-gradient(135deg, rgba(6, 182, 212, 0.92) 0%, rgba(37, 99, 235, 0.92) 100%);
  color: #FFFFFF;
  font-size: 22rpx;
  font-weight: 700;
  box-shadow: 0 6rpx 18rpx rgba(2, 6, 23, 0.45);
}

.meta-card {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}

.meta-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 14rpx;
}

.photo-title {
  flex: 1;
  font-size: 34rpx;
  font-weight: 800;
  color: $cfy-text-primary;
}

.meta-list {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
  padding: 18rpx 20rpx;
  border-radius: 20rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
}

.meta-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16rpx;
}

.meta-label {
  font-size: 24rpx;
  color: $cfy-text-muted;
}

.meta-val {
  font-size: 25rpx;
  font-weight: 600;
  color: $cfy-text-primary;
  text-align: right;
}

.story-box {
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.story-label {
  font-size: 23rpx;
  font-weight: 700;
  color: $cfy-text-muted;
}

.story-text {
  font-size: 27rpx;
  color: $cfy-text-primary;
  line-height: 1.65;
}

.tags-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 10rpx;
}

.action-bar {
  display: grid;
  grid-template-columns: 1.3fr 1.2fr 0.8fr;
  gap: 14rpx;
}

.action-btn {
  width: 100%;
  min-width: 0;
  height: 80rpx;
  min-height: 80rpx;
  line-height: 1.1;
  padding: 0 12rpx;
  font-size: 25rpx;
  white-space: nowrap;
  margin: 0;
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
</style>
