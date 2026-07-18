/**
 * Cattle Global 导出 composable
 *
 * 封装 PNG / PDF / HTML 三种导出格式：
 * - PNG: html2canvas 截图 → Blob 下载
 * - PDF: html2canvas 截图 → jsPDF 嵌入图片
 * - HTML: 克隆数据区域 DOM → 内联基础样式 → Blob 下载
 *
 * 所有格式在截图前通过 sanitizeClone 将 oklch/lch/lab/color-mix 转为 rgb，
 * 确保 html2canvas 兼容。
 *
 * 用法:
 * ```ts
 * const exportRef = ref<HTMLElement | null>(null)
 * const { exportToPng, exportToPdf, exportToHtml, isExporting, handleExportCommand } = useExport(exportRef, () => '页面标题')
 * ```
 */
import { ref, type Ref } from 'vue'
import dayjs from 'dayjs'
import html2canvas from 'html2canvas'
import { jsPDF } from 'jspdf'
import { ElMessage } from 'element-plus'
import { sanitizeClone } from '../utils/color-sanitize'

/**
 * 导出 composable
 *
 * @param exportRef - 需要截图的 DOM 区域 ref（标题行）
 * @param getTabLabel - 返回当前 tab 标签的函数（用于文件名和 HTML 标题）
 * @returns 导出函数集合 + isExporting 状态
 */
export function useExport(exportRef: Ref<HTMLElement | null>, getTabLabel: () => string) {
  const isExporting = ref(false)

  /** 构建导出文件名：CattleGlobal_{tabLabel}_{date}.{ext} */
  function buildExportFileName(ext: string): string {
    const tabLabel = getTabLabel()
    const dateStr = dayjs().format('YYYY-MM-DD')
    return `CattleGlobal_${tabLabel}_${dateStr}.${ext}`
  }

  /** 创建 <a> 元素触发 Blob 下载 */
  function triggerDownload(blob: Blob, fileName: string): void {
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = fileName
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  /**
   * 获取截图用的 Canvas：截取 exportRef 区域（标题行 + 数据区）
   *
   * 内部流程：
   * 1. 克隆标题行（移除导出按钮）
   * 2. 克隆数据区域（含 canvas 像素拷贝）
   * 3. 包裹到临时 wrapper，调用 html2canvas 截图
   * 4. 在 onclone 回调中对克隆 DOM 执行颜色 sanitize
   * 5. 清理临时 wrapper
   */
  async function captureExportCanvas(): Promise<HTMLCanvasElement> {
    if (!exportRef.value) throw new Error('导出区域未找到')

    const bg =
      getComputedStyle(document.querySelector('.cattle-global-v2') as HTMLElement).backgroundColor ||
      '#f5f7fa'

    // 先手写 wrapper 包裹标题+数据区，保证范围正确
    const wrapper = document.createElement('div')
    wrapper.style.background = bg

    const titleClone = exportRef.value.cloneNode(true) as HTMLElement
    const btn = titleClone.querySelector('.cgv2-export-dropdown')
    if (btn) btn.remove()
    wrapper.appendChild(titleClone)

    const dataArea = document.querySelector('.cattle-global-v2 .cgv2-data-area')
    if (dataArea) {
      const dataClone = dataArea.cloneNode(true) as HTMLElement
      // 补 canvas 像素
      for (const src of Array.from(dataArea.querySelectorAll('canvas'))) {
        const others = dataClone.querySelectorAll('canvas')
        const idx = Array.from(dataArea.querySelectorAll('canvas')).indexOf(src)
        const dstCanvas = others[idx]
        if (dstCanvas) {
          dstCanvas.width = src.width
          dstCanvas.height = src.height
          const ctx = dstCanvas.getContext('2d')
          if (ctx) ctx.drawImage(src, 0, 0)
        }
      }
      wrapper.appendChild(dataClone)
    }

    document.body.appendChild(wrapper)

    // 用 html2canvas 的 onclone 回调在内部克隆上做 sanitize，不在外部 wrapper 上做
    try {
      const canvas = await html2canvas(wrapper, {
        useCORS: true,
        scale: 2,
        backgroundColor: bg,
        onclone: (clonedDoc: Document) => {
          sanitizeClone(clonedDoc.documentElement)
        }
      })
      return canvas
    } finally {
      document.body.removeChild(wrapper)
    }
  }

  /** 导出为 PNG 图片 */
  async function exportToPng(): Promise<void> {
    const canvas = await captureExportCanvas()
    const blob = await new Promise<Blob>((resolve, reject) => {
      canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('Canvas 转 Blob 失败'))), 'image/png')
    })
    triggerDownload(blob, buildExportFileName('png'))
  }

  /** 导出为 PDF 文档 */
  async function exportToPdf(): Promise<void> {
    const canvas = await captureExportCanvas()
    const imgData = canvas.toDataURL('image/png')
    const imgW = canvas.width
    const imgH = canvas.height

    const pdf = new jsPDF({
      orientation: imgW > imgH ? 'landscape' : 'portrait',
      unit: 'mm'
    })
    const pw = pdf.internal.pageSize.getWidth()
    const ph = pdf.internal.pageSize.getHeight()
    const ratio = Math.min(pw / (imgW * 0.264583), ph / (imgH * 0.264583))
    const w = imgW * 0.264583 * ratio
    const h = imgH * 0.264583 * ratio
    pdf.addImage(imgData, 'PNG', (pw - w) / 2, (ph - h) / 2, w, h)
    pdf.save(buildExportFileName('pdf'))
  }

  /** 导出为独立 HTML 文件（内联基础样式） */
  function exportToHtml(): void {
    const dataArea = document.querySelector('.cattle-global-v2 .cgv2-data-area')
    if (!dataArea) {
      ElMessage.error('数据区域未找到，无法导出 HTML')
      return
    }
    const clone = dataArea.cloneNode(true) as HTMLElement
    sanitizeClone(clone)
    const html = clone.innerHTML
    const title = getTabLabel()

    const full = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Cattle Global — ${title}</title>
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,"Noto Sans SC",sans-serif;background:#f5f7fa;color:#303133;padding:24px;line-height:1.5}
</style>
</head>
<body>
<h1 style="font-size:22px;font-weight:700;margin-bottom:16px;color:#303133">Cattle Global — ${title}</h1>
<p style="font-size:12px;color:#909399;margin-bottom:20px">导出时间：${dayjs().format('YYYY-MM-DD HH:mm:ss')}</p>
<div class="cgv2-data-area">${html}</div>
</body>
</html>`

    const blob = new Blob([full], { type: 'text/html;charset=utf-8' })
    triggerDownload(blob, buildExportFileName('html'))
  }

  /**
   * 统一导出命令处理（供 el-dropdown @command 调用）
   *
   * @param command - 导出格式：'png' | 'pdf' | 'html'
   */
  async function handleExportCommand(command: string): Promise<void> {
    if (isExporting.value) return
    isExporting.value = true
    try {
      switch (command) {
        case 'png':
          await exportToPng()
          break
        case 'pdf':
          await exportToPdf()
          break
        case 'html':
          exportToHtml()
          break
        default:
          ElMessage.warning(`未知导出格式：${command}`)
          return
      }
      ElMessage.success('导出成功')
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '导出失败，请稍后重试'
      ElMessage.error(msg)
      console.error('[Export]', err)
    } finally {
      isExporting.value = false
    }
  }

  return {
    isExporting,
    exportToPng,
    exportToPdf,
    exportToHtml,
    handleExportCommand
  }
}
