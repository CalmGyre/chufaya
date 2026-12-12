/**
 * 媒体预签名直传 API（对齐 POST /api/v1/media/presign）
 */

import { http } from './http'
import type { PreparedImageVariant } from '@/utils/compress'

export type MediaScene = 'photo_wall' | 'trip_photo' | 'avatar' | 'guide_cover' | 'voice_audio'

export interface PresignFileInput {
  client_asset_id: string
  mime_type: string
  file_size?: number | null
  need_thumb?: boolean
}

export interface MediaPresignPayload {
  scene: MediaScene
  trip_id?: number | null
  files: PresignFileInput[]
}

export interface PresignFileItem {
  client_asset_id: string
  object_key: string
  upload_url: string
  public_url: string | null
  thumb_key: string | null
  thumb_upload_url: string | null
  thumb_public_url: string | null
  max_file_size: number
  expires_in: number
}

export interface MediaPresignResponse {
  items: PresignFileItem[]
}

export function requestMediaPresign(payload: MediaPresignPayload) {
  return http.post<MediaPresignResponse>(
    '/media/presign',
    payload as unknown as Record<string, unknown>,
  )
}

/**
 * 将端侧准备好的图片字节直传至 S3/OSS/MinIO 预签名 PUT URL。
 */
export async function uploadVariantToPresignedUrl(
  uploadUrl: string,
  variant: PreparedImageVariant,
  timeoutMs = 30000,
): Promise<void> {
  // H5 浏览器环境：使用 fetch PUT Blob
  if (variant.blob && typeof fetch === 'function') {
    const controller = typeof AbortController !== 'undefined' ? new AbortController() : null
    const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null
    try {
      const resp = await fetch(uploadUrl, {
        method: 'PUT',
        headers: {
          'Content-Type': variant.mimeType,
        },
        body: variant.blob,
        signal: controller?.signal,
      })
      if (!resp.ok) {
        throw new Error(`对象存储上传失败（HTTP ${resp.status}）`)
      }
      return
    } catch (err) {
      if (err instanceof Error && err.name === 'AbortError') {
        throw new Error('图片上传超时，请检查网络后重试')
      }
      throw err instanceof Error ? err : new Error('图片直传失败，请检查对象存储服务')
    } finally {
      if (timer) clearTimeout(timer)
    }
  }

  // App-Plus / 小程序端：读取本地文件 ArrayBuffer 并 PUT 直传
  const fs =
    typeof uni.getFileSystemManager === 'function' ? uni.getFileSystemManager() : null
  if (!fs) {
    throw new Error('当前运行环境不支持本地文件直传')
  }

  const buffer = await new Promise<ArrayBuffer>((resolve, reject) => {
    fs.readFile({
      filePath: variant.localPath,
      success: (res) => {
        if (res.data instanceof ArrayBuffer) {
          resolve(res.data)
        } else {
          reject(new Error('读取图片二进制内容失败'))
        }
      },
      fail: () => reject(new Error('读取本地图片失败')),
    })
  })

  await new Promise<void>((resolve, reject) => {
    uni.request({
      url: uploadUrl,
      method: 'PUT',
      data: buffer,
      header: {
        'Content-Type': variant.mimeType,
      },
      timeout: timeoutMs,
      success: (res) => {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve()
        } else {
          reject(new Error(`对象存储上传失败（HTTP ${res.statusCode}）`))
        }
      },
      fail: () => reject(new Error('图片直传失败，请检查网络后重试')),
    })
  })
}
