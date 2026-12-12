/**
 * 端侧图片校验与双规格压缩工具
 * - 强制单张图片上限 10MB 与格式白名单（JPEG/PNG/WebP/HEIC）
 * - 兼容 H5（Canvas 压缩 + Blob 导出）与 App-Plus（uni.compressImage）
 */

export const DISPLAY_MAX_EDGE = 1920
export const DISPLAY_QUALITY = 82
export const THUMB_MAX_EDGE = 480
export const THUMB_QUALITY = 75
export const MAX_IMAGE_FILE_SIZE_BYTES = 10 * 1024 * 1024
export const MAX_IMAGE_FILE_SIZE_MB = 10

export const ALLOWED_IMAGE_MIME_TO_EXT: Record<string, string> = {
  'image/jpeg': 'jpg',
  'image/png': 'png',
  'image/webp': 'webp',
  'image/heic': 'heic',
}

const EXT_TO_IMAGE_MIME: Record<string, string> = {
  jpg: 'image/jpeg',
  jpeg: 'image/jpeg',
  png: 'image/png',
  webp: 'image/webp',
  heic: 'image/heic',
}

export interface SelectedImageFileLike {
  path?: string
  size?: number
  type?: string
  name?: string
}

export interface ValidatedImageMeta {
  localPath: string
  mimeType: string
  ext: string
  fileSize: number | null
}

export interface PreparedImageVariant {
  localPath: string
  blob: Blob | null
  mimeType: string
  fileSize: number | null
  width: number | null
  height: number | null
}

function extractExtension(raw?: string): string {
  if (!raw) return ''
  const clean = raw.split('?')[0].split('#')[0]
  const dotIdx = clean.lastIndexOf('.')
  if (dotIdx === -1) return ''
  return clean.slice(dotIdx + 1).toLowerCase()
}

/**
 * 校验用户选取的图片格式与体积限制（支持 H5 blob: URL 与原生文件路径）。
 */
export function validateSelectedImage(
  filePath: string,
  tempFile?: SelectedImageFileLike,
): { ok: true; meta: ValidatedImageMeta } | { ok: false; message: string } {
  if (!filePath) {
    return { ok: false, message: '未获取到有效图片文件' }
  }

  const size = typeof tempFile?.size === 'number' && tempFile.size > 0 ? tempFile.size : null
  if (size !== null && size > MAX_IMAGE_FILE_SIZE_BYTES) {
    const actualMb = (size / (1024 * 1024)).toFixed(1)
    return {
      ok: false,
      message: `图片体积 ${actualMb}MB 超过 ${MAX_IMAGE_FILE_SIZE_MB}MB 上限，请选择较小图片`,
    }
  }

  let mimeType = (tempFile?.type || '').trim().toLowerCase()
  if (mimeType === 'image/jpg') {
    mimeType = 'image/jpeg'
  }

  if (!mimeType) {
    const ext = extractExtension(tempFile?.name) || extractExtension(filePath)
    if (ext && EXT_TO_IMAGE_MIME[ext]) {
      mimeType = EXT_TO_IMAGE_MIME[ext]
    } else if (!ext && filePath.startsWith('blob:')) {
      // H5 无后缀 blob URL 兜底
      mimeType = 'image/jpeg'
    } else if (ext) {
      return {
        ok: false,
        message: `不支持的图片格式（.${ext}），仅支持 JPG/PNG/WebP/HEIC`,
      }
    } else {
      mimeType = 'image/jpeg'
    }
  }

  const ext = ALLOWED_IMAGE_MIME_TO_EXT[mimeType]
  if (!ext) {
    return {
      ok: false,
      message: `不支持的图片类型（${mimeType}），仅支持 JPG/PNG/WebP/HEIC`,
    }
  }

  return {
    ok: true,
    meta: {
      localPath: filePath,
      mimeType,
      ext,
      fileSize: size,
    },
  }
}

/**
 * 在浏览器（H5）环境使用 Canvas 按最大边长缩放并压缩输出 Blob；
 * 在 App/非 DOM 环境安全降级调用 uni.compressImage 或保留原路径。
 */
export async function prepareImageVariant(
  meta: ValidatedImageMeta,
  options: { maxEdge: number; quality: number },
): Promise<PreparedImageVariant> {
  // H5 浏览器环境：Canvas 压缩并提取精确宽高与 Blob
  if (typeof document !== 'undefined' && typeof Image !== 'undefined') {
    try {
      const targetMime =
        meta.mimeType === 'image/png' || meta.mimeType === 'image/webp'
          ? meta.mimeType
          : 'image/jpeg'

      const img = await new Promise<HTMLImageElement>((resolve, reject) => {
        const el = new Image()
        el.crossOrigin = 'anonymous'
        el.onload = () => resolve(el)
        el.onerror = () => reject(new Error('图片解码失败'))
        el.src = meta.localPath
      })

      const naturalW = img.naturalWidth || img.width
      const naturalH = img.naturalHeight || img.height
      const maxSide = Math.max(naturalW, naturalH, 1)
      const ratio = maxSide > options.maxEdge ? options.maxEdge / maxSide : 1
      const targetW = Math.max(1, Math.round(naturalW * ratio))
      const targetH = Math.max(1, Math.round(naturalH * ratio))

      const canvas = document.createElement('canvas')
      canvas.width = targetW
      canvas.height = targetH
      const ctx = canvas.getContext('2d')
      if (!ctx) {
        throw new Error('Canvas 上下文不可用')
      }
      ctx.drawImage(img, 0, 0, targetW, targetH)

      const blob = await new Promise<Blob | null>((resolve) => {
        canvas.toBlob(resolve, targetMime, options.quality / 100)
      })
      if (blob) {
        return {
          localPath: meta.localPath,
          blob,
          mimeType: targetMime,
          fileSize: blob.size,
          width: targetW,
          height: targetH,
        }
      }
    } catch {
      // Canvas 压缩失败时尝试直接读取原始 Blob
      try {
        const resp = await fetch(meta.localPath)
        const blob = await resp.blob()
        return {
          localPath: meta.localPath,
          blob,
          mimeType: meta.mimeType,
          fileSize: blob.size || meta.fileSize,
          width: null,
          height: null,
        }
      } catch {
        // ignore and fall through
      }
    }
  }

  // App-Plus / 原生端：调用 uni.compressImage 压缩并获取尺寸
  try {
    const compressedPath = await new Promise<string>((resolve) => {
      uni.compressImage({
        src: meta.localPath,
        quality: options.quality,
        success: (res) => resolve(res.tempFilePath || meta.localPath),
        fail: () => resolve(meta.localPath),
      })
    })

    const info = await new Promise<{ width: number | null; height: number | null }>((resolve) => {
      uni.getImageInfo({
        src: compressedPath,
        success: (res) => resolve({ width: res.width || null, height: res.height || null }),
        fail: () => resolve({ width: null, height: null }),
      })
    })

    return {
      localPath: compressedPath,
      blob: null,
      mimeType: meta.mimeType,
      fileSize: meta.fileSize,
      width: info.width,
      height: info.height,
    }
  } catch {
    return {
      localPath: meta.localPath,
      blob: null,
      mimeType: meta.mimeType,
      fileSize: meta.fileSize,
      width: null,
      height: null,
    }
  }
}
