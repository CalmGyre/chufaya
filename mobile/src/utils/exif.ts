/**
 * 端侧零依赖 JPEG EXIF 二进制解析器（提取原始拍摄时间与 GPS 坐标，并自动纠偏 WGS-84 -> GCJ-02）
 */

import { wgs84ToGcj02 } from './coordTransform'

export interface PhotoExifMeta {
  takenAt: string | null
  takenDate: string | null
  lng: number | null
  lat: number | null
  coordType: 'wgs84' | 'gcj02'
  hasGps: boolean
}

function readAscii(view: DataView, start: number, length: number): string {
  let out = ''
  const end = Math.min(view.byteLength, start + length)
  for (let i = start; i < end; i++) {
    const code = view.getUint8(i)
    if (code === 0) break
    out += String.fromCharCode(code)
  }
  return out.trim()
}

function readRational(view: DataView, offset: number, littleEndian: boolean): number {
  if (offset + 8 > view.byteLength) return 0
  const num = view.getUint32(offset, littleEndian)
  const den = view.getUint32(offset + 4, littleEndian)
  return den === 0 ? 0 : num / den
}

function formatExifDate(raw: string): { iso: string; date: string } | null {
  // 格式通常为 "2025:10:02 17:35:12"
  const m = raw.match(/^(\d{4}):(\d{2}):(\d{2})\s+(\d{2}):(\d{2}):(\d{2})/)
  if (!m) return null
  const [, y, mo, d, hh, mm, ss] = m
  return {
    iso: `${y}-${mo}-${d}T${hh}:${mm}:${ss}+08:00`,
    date: `${y}-${mo}-${d}`,
  }
}

function parseExifFromBuffer(buffer: ArrayBuffer): PhotoExifMeta {
  const empty: PhotoExifMeta = {
    takenAt: null,
    takenDate: null,
    lng: null,
    lat: null,
    coordType: 'gcj02',
    hasGps: false,
  }
  if (buffer.byteLength < 12) return empty
  const view = new DataView(buffer)

  // JPEG SOI marker: 0xFFD8
  if (view.getUint16(0, false) !== 0xffd8) return empty

  let offset = 2
  while (offset + 4 < view.byteLength) {
    if (view.getUint8(offset) !== 0xff) break
    const marker = view.getUint8(offset + 1)
    if (marker === 0xda || marker === 0xd9) break
    const segmentLen = view.getUint16(offset + 2, false)
    if (segmentLen < 2) break

    // APP1 (Exif)
    if (marker === 0xe1 && offset + 10 < view.byteLength) {
      if (readAscii(view, offset + 4, 4) === 'Exif') {
        const tiffStart = offset + 10
        const endianMark = view.getUint16(tiffStart, false)
        const little = endianMark === 0x4949
        if (!little && endianMark !== 0x4d4d) return empty

        const firstIfdOffset = view.getUint32(tiffStart + 4, little)
        const ifd0Start = tiffStart + firstIfdOffset
        if (ifd0Start + 2 > view.byteLength) return empty

        let exifIfdOffset = 0
        let gpsIfdOffset = 0
        let rawDate = ''

        const ifd0Count = view.getUint16(ifd0Start, little)
        for (let i = 0; i < ifd0Count; i++) {
          const entry = ifd0Start + 2 + i * 12
          if (entry + 12 > view.byteLength) break
          const tag = view.getUint16(entry, little)
          const count = view.getUint32(entry + 4, little)
          const valueOffset = view.getUint32(entry + 8, little)
          if (tag === 0x8769) {
            exifIfdOffset = tiffStart + valueOffset
          } else if (tag === 0x8825) {
            gpsIfdOffset = tiffStart + valueOffset
          } else if (tag === 0x0132 && !rawDate) {
            rawDate = readAscii(view, tiffStart + valueOffset, count)
          }
        }

        // 读取 Exif SubIFD 中的 DateTimeOriginal (0x9003)
        if (exifIfdOffset > 0 && exifIfdOffset + 2 < view.byteLength) {
          const subCount = view.getUint16(exifIfdOffset, little)
          for (let i = 0; i < subCount; i++) {
            const entry = exifIfdOffset + 2 + i * 12
            if (entry + 12 > view.byteLength) break
            const tag = view.getUint16(entry, little)
            if (tag === 0x9003 || tag === 0x9004) {
              const count = view.getUint32(entry + 4, little)
              const valOff = view.getUint32(entry + 8, little)
              const parsed = readAscii(view, tiffStart + valOff, count)
              if (parsed) {
                rawDate = parsed
                if (tag === 0x9003) break
              }
            }
          }
        }

        const dateParsed = rawDate ? formatExifDate(rawDate) : null
        let latRef = 'N'
        let lngRef = 'E'
        let latVal: number | null = null
        let lngVal: number | null = null

        if (gpsIfdOffset > 0 && gpsIfdOffset + 2 < view.byteLength) {
          const gpsCount = view.getUint16(gpsIfdOffset, little)
          for (let i = 0; i < gpsCount; i++) {
            const entry = gpsIfdOffset + 2 + i * 12
            if (entry + 12 > view.byteLength) break
            const tag = view.getUint16(entry, little)
            const valOff = view.getUint32(entry + 8, little)
            if (tag === 0x0001) {
              latRef = String.fromCharCode(view.getUint8(entry + 8)) || 'N'
            } else if (tag === 0x0003) {
              lngRef = String.fromCharCode(view.getUint8(entry + 8)) || 'E'
            } else if (tag === 0x0002) {
              const base = tiffStart + valOff
              const d = readRational(view, base, little)
              const m = readRational(view, base + 8, little)
              const s = readRational(view, base + 16, little)
              latVal = d + m / 60 + s / 3600
            } else if (tag === 0x0004) {
              const base = tiffStart + valOff
              const d = readRational(view, base, little)
              const m = readRational(view, base + 8, little)
              const s = readRational(view, base + 16, little)
              lngVal = d + m / 60 + s / 3600
            }
          }
        }

        let finalLng: number | null = null
        let finalLat: number | null = null
        if (latVal !== null && lngVal !== null && Number.isFinite(latVal) && Number.isFinite(lngVal)) {
          if (latRef === 'S') latVal = -latVal
          if (lngRef === 'W') lngVal = -lngVal
          if (lngVal >= 73 && lngVal <= 136 && latVal >= 3 && latVal <= 54) {
            const gcj = wgs84ToGcj02(lngVal, latVal)
            finalLng = Number(gcj.lng.toFixed(6))
            finalLat = Number(gcj.lat.toFixed(6))
          }
        }

        return {
          takenAt: dateParsed?.iso ?? null,
          takenDate: dateParsed?.date ?? null,
          lng: finalLng,
          lat: finalLat,
          coordType: 'gcj02',
          hasGps: finalLng !== null && finalLat !== null,
        }
      }
    }

    offset += 2 + segmentLen
  }

  return empty
}

export async function parsePhotoExif(filePath: string, rawFile?: File): Promise<PhotoExifMeta> {
  const empty: PhotoExifMeta = {
    takenAt: null,
    takenDate: null,
    lng: null,
    lat: null,
    coordType: 'gcj02',
    hasGps: false,
  }

  try {
    // 优先直接读 H5 File 对象的二进制头部（仅需前 256KB 即可覆盖完整 EXIF APP1）
    if (rawFile && typeof rawFile.slice === 'function') {
      const slice = rawFile.slice(0, 262144)
      const buf = await slice.arrayBuffer()
      return parseExifFromBuffer(buf)
    }

    // H5 blob:/http: URL 拉取二进制
    if (typeof fetch === 'function' && (filePath.startsWith('blob:') || filePath.startsWith('http'))) {
      const resp = await fetch(filePath)
      const blob = await resp.blob()
      const buf = await blob.slice(0, 262144).arrayBuffer()
      return parseExifFromBuffer(buf)
    }
  } catch {
    return empty
  }

  return empty
}
