/*计算文件hash*/
export async function calcFileHash(file: File): Promise<string> {
  const buffer = await file.arrayBuffer()
  let hashBuffer: ArrayBuffer
  if (crypto.subtle) {
    hashBuffer = await crypto.subtle.digest('SHA-256', buffer)
  } else {
    // Fallback：非 Secure Context（如局域网 HTTP）下 crypto.subtle 不可用，
    // 使用原始 buffer 作为替代，跳过 SHA-256 哈希计算
    hashBuffer = buffer
  }
  return Array.from(new Uint8Array(hashBuffer))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('')
}

export function formatSize(size: number) {
  if (size < 1024) return size + ' B'
  if (size < 1024 * 1024) return (size / 1024).toFixed(2) + ' KB'
  if (size < 1024 * 1024 * 1024) return (size / 1024 / 1024).toFixed(2) + ' MB'
  return (size / 1024 / 1024 / 1024).toFixed(2) + ' GB'
}

/**
 * 压缩图片
 * @param file 原始图片文件
 * @param maxSizeKB 目标大小（KB）
 * @param maxWidth 最大宽度（默认 1200）
 * @returns 压缩后的文件
 */
export async function compressImage(
  file: File,
  maxSizeKB: number = 500,
  maxWidth: number = 1200
): Promise<File> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()

    reader.onload = (e) => {
      const img = new Image()

      img.onload = () => {
        // 计算缩放比例
        let width = img.width
        let height = img.height

        if (width > maxWidth) {
          height = (height * maxWidth) / width
          width = maxWidth
        }

        // 创建 canvas
        const canvas = document.createElement('canvas')
        canvas.width = width
        canvas.height = height

        const ctx = canvas.getContext('2d')
        if (!ctx) {
          reject(new Error('无法创建 canvas context'))
          return
        }

        // 绘制图片
        ctx.drawImage(img, 0, 0, width, height)

        // 二分法查找最佳质量
        let quality = 0.9
        let minQuality = 0.1
        let maxQuality = 0.9
        let attempts = 0
        const maxAttempts = 10

        const tryCompress = () => {
          canvas.toBlob(
            (blob) => {
              if (!blob) {
                reject(new Error('压缩失败'))
                return
              }

              const sizeKB = blob.size / 1024

              // 如果尝试次数过多或大小接近目标，直接返回
              if (attempts >= maxAttempts || Math.abs(sizeKB - maxSizeKB) < 50) {
                const compressedFile = new File([blob], file.name, {
                  type: 'image/jpeg',
                  lastModified: Date.now()
                })
                resolve(compressedFile)
                return
              }

              attempts++

              // 调整质量
              if (sizeKB > maxSizeKB) {
                maxQuality = quality
                quality = (minQuality + quality) / 2
              } else {
                minQuality = quality
                quality = (quality + maxQuality) / 2
              }

              tryCompress()
            },
            'image/jpeg',
            quality
          )
        }

        tryCompress()
      }

      img.onerror = () => {
        reject(new Error('图片加载失败'))
      }

      img.src = e.target?.result as string
    }

    reader.onerror = () => {
      reject(new Error('文件读取失败'))
    }

    reader.readAsDataURL(file)
  })
}
