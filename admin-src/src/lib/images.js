// Photos are shrunk and re-encoded in the browser before they are saved:
// long edge 2000px (hero 3200px), WebP, and the re-encode drops EXIF data
// such as the GPS location. iPhone HEIC photos are converted first.

export const MAX_UPLOAD = 30 * 1024 * 1024
export const MAX_VIDEO = 20 * 1024 * 1024

function isHeic(file) {
  return /image\/hei[cf]/i.test(file.type) || /\.hei[cf]$/i.test(file.name || '')
}

export function isImage(file) {
  return file.type.startsWith('image/') || isHeic(file)
}

async function decode(file) {
  let source = file
  if (isHeic(file)) {
    const { default: heic2any } = await import('heic2any')
    const converted = await heic2any({ blob: file, toType: 'image/jpeg', quality: 0.92 })
    source = Array.isArray(converted) ? converted[0] : converted
  }
  try {
    return await createImageBitmap(source, { imageOrientation: 'from-image' })
  } catch {
    // older Safari: fall back to an <img> element
    const url = URL.createObjectURL(source)
    try {
      const img = new Image()
      img.src = url
      await img.decode()
      return img
    } finally {
      URL.revokeObjectURL(url)
    }
  }
}

/** Returns { blob, ext, width, height } ready to store in the repository. */
export async function prepareImage(file, { edge = 2000, quality = 0.85 } = {}) {
  if (file.size > MAX_UPLOAD) throw new Error(`사진 한 장은 30MB까지 올릴 수 있습니다 (${file.name}).`)
  if (!isImage(file)) throw new Error(`사진 파일이 아닙니다 (${file.name}).`)
  if (file.type === 'image/gif' || file.type === 'image/svg+xml') {
    throw new Error('GIF와 SVG는 올릴 수 없습니다. JPG나 PNG로 바꿔 주세요.')
  }
  const bitmap = await decode(file)
  const width0 = bitmap.width || bitmap.naturalWidth
  const height0 = bitmap.height || bitmap.naturalHeight
  const scale = Math.min(1, edge / Math.max(width0, height0))
  const width = Math.round(width0 * scale)
  const height = Math.round(height0 * scale)
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const context = canvas.getContext('2d')
  context.imageSmoothingQuality = 'high'
  context.drawImage(bitmap, 0, 0, width, height)
  bitmap.close?.()
  let blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/webp', quality))
  let ext = 'webp'
  if (!blob || blob.type !== 'image/webp') {
    // browsers without a WebP encoder
    blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.9))
    ext = 'jpg'
  }
  return { blob, ext, width, height }
}

export function checkVideo(file) {
  if (file.type !== 'video/mp4') throw new Error('mp4 영상만 올릴 수 있습니다.')
  if (file.size > MAX_VIDEO) throw new Error('영상은 20MB까지 올릴 수 있습니다. 긴 영상은 유튜브 주소를 써 주세요.')
}
