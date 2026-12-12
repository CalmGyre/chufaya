import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

export interface UploadTaskItem {
  clientAssetId: string
  tripId: number
  localPath: string
  objectKey?: string
  thumbKey?: string
  status: 'pending' | 'uploading' | 'synced' | 'failed'
}

export const UPLOAD_QUEUE_STORAGE_KEY = 'cfy_upload_queue'

export const useUploadQueueStore = defineStore('uploadQueue', () => {
  const tasks = ref<UploadTaskItem[]>([])

  const pendingCount = computed(
    () => tasks.value.filter((t) => t.status === 'pending' || t.status === 'uploading').length,
  )
  const failedCount = computed(() => tasks.value.filter((t) => t.status === 'failed').length)

  function hydrate(): void {
    try {
      const raw = uni.getStorageSync(UPLOAD_QUEUE_STORAGE_KEY)
      const parsed = typeof raw === 'string' && raw ? (JSON.parse(raw) as UploadTaskItem[]) : []
      // 冷启动恢复：将上次异常中断的 uploading 状态重置为 pending
      tasks.value = Array.isArray(parsed)
        ? parsed.map((t) => (t.status === 'uploading' ? { ...t, status: 'pending' } : t))
        : []
    } catch {
      tasks.value = []
    }
  }

  function persist(): void {
    try {
      uni.setStorageSync(UPLOAD_QUEUE_STORAGE_KEY, JSON.stringify(tasks.value))
    } catch {
      // ignore storage quota errors
    }
  }

  function enqueue(items: UploadTaskItem[]): void {
    const existingIds = new Set(tasks.value.map((t) => t.clientAssetId))
    const unique = items.filter((item) => !existingIds.has(item.clientAssetId))
    if (unique.length === 0) return
    tasks.value.push(...unique)
    persist()
  }

  function updateTaskStatus(
    clientAssetId: string,
    status: UploadTaskItem['status'],
    patch?: Partial<Pick<UploadTaskItem, 'objectKey' | 'thumbKey'>>,
  ): void {
    const target = tasks.value.find((t) => t.clientAssetId === clientAssetId)
    if (!target) return
    target.status = status
    if (patch?.objectKey !== undefined) target.objectKey = patch.objectKey
    if (patch?.thumbKey !== undefined) target.thumbKey = patch.thumbKey
    persist()
  }

  function clearCompleted(): void {
    tasks.value = tasks.value.filter((t) => t.status !== 'synced')
    persist()
  }

  function reset(): void {
    tasks.value = []
    try {
      uni.removeStorageSync(UPLOAD_QUEUE_STORAGE_KEY)
    } catch {
      // ignore
    }
  }

  return {
    tasks,
    pendingCount,
    failedCount,
    hydrate,
    enqueue,
    updateTaskStatus,
    clearCompleted,
    reset,
  }
})
