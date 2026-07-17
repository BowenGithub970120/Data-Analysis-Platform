<template>
  <div class="cattle-global-v2">
    <!-- 页面头部：导航 + 日期选择器 + 时间戳 -->
    <CattleGlobalHeader
      v-model:active-tab="activeTab"
      v-model:date-range="dateRange"
      :last-updated="lastUpdated"
      :is-data-stale="isDataStale"
      @refresh="refreshCurrentTab"
    />

    <!-- 页面标题：当前选中的区域 + 导出按钮 -->
    <div ref="exportRef" class="cgv2-page-title">
      <div class="cgv2-page-title__left">
        <h2 class="cgv2-page-title__text">{{ activeTabLabel }}</h2>
        <span v-if="isCountryTab" class="cgv2-page-title__meta">国家 / 地区概览</span>
        <span v-else-if="activeTab === TAB_KEYS.CLIMATE" class="cgv2-page-title__meta"
          >气候与 ENSO 指标</span
        >
      </div>
      <el-dropdown
        trigger="click"
        :disabled="isExporting"
        class="cgv2-export-dropdown"
        @command="handleExportCommand"
      >
        <el-button :icon="Download" :loading="isExporting" size="default" type="default">
          {{ isExporting ? '导出中...' : '导出' }}
        </el-button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="png">
              <el-icon class="cgv2-export-icon"><PictureFilled /></el-icon>
              导出为 PNG
            </el-dropdown-item>
            <el-dropdown-item command="pdf">
              <el-icon class="cgv2-export-icon"><Document /></el-icon>
              导出为 PDF
            </el-dropdown-item>
            <el-dropdown-item command="html">
              <el-icon class="cgv2-export-icon"><Memo /></el-icon>
              导出为 HTML
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>

    <!-- 数据区域：统一由 DashboardForTab 路由 -->
    <div class="cgv2-data-area">
      <DashboardForTab :tab="activeTab" />
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'CattleGlobalChartsOverview' })

  import { ref, computed, onMounted, watch } from 'vue'
  import dayjs from 'dayjs'
  import html2canvas from 'html2canvas'
  import { jsPDF } from 'jspdf'
  import { ElMessage } from 'element-plus'
  import { Download, PictureFilled, Document, Memo } from '@element-plus/icons-vue'
  import type { OuterTabName } from '@/types/cattle-global'
  import { isDataStale as checkStale } from '@/utils/cattle-global/formatters'
  import { useCattleGlobalStore } from '@/store/modules/cattle-global'
  import DashboardForTab from './components/dashboard/DashboardForTab.vue'
  import CattleGlobalHeader from './components/header/CattleGlobalHeader.vue'
  import { outerTabs } from './config/tabs'
  import { TAB_KEYS } from './constants'
  import './components/dashboard/dashboard-loaders'

  const cattleStore = useCattleGlobalStore()

  const activeTab = ref<OuterTabName>(TAB_KEYS.BRAZIL)
  const lastUpdated = computed(() => cattleStore.dashboardTimestamp[activeTab.value] ?? null)

  const DEFAULT_START = dayjs().subtract(3, 'year').startOf('month').format('YYYY-MM')
  const DEFAULT_END = dayjs().endOf('month').format('YYYY-MM')

  const dateRange = ref<[string, string] | null>(null)

  function initDateRange(): void {
    if (cattleStore.displayDateStart && cattleStore.displayDateEnd) {
      dateRange.value = [
        dayjs(cattleStore.displayDateStart).format('YYYY-MM'),
        dayjs(cattleStore.displayDateEnd).format('YYYY-MM')
      ]
    } else {
      dateRange.value = [DEFAULT_START, DEFAULT_END]
      cattleStore.displayDateStart = dayjs(DEFAULT_START).startOf('month').format('YYYY-MM-DD')
      cattleStore.displayDateEnd = dayjs(DEFAULT_END).endOf('month').format('YYYY-MM-DD')
    }
  }

  /** 从已加载的 tab 数据中提取实际日期范围并更新 dateRange */
  function syncDateRangeFromData(): void {
    const data = cattleStore.dashboardData[activeTab.value] as Record<string, any> | undefined
    if (!data) return

    // 尝试从通用数据结构中提取日期范围
    let minDate: string | null = null
    let maxDate: string | null = null

    // 遍历 overview.priceTrend 等常见日期字段
    const dateFields = [data?.overview?.priceTrend, data?.price?.prices, data?.production?.area]
    for (const arr of dateFields) {
      if (!Array.isArray(arr) || arr.length === 0) continue
      for (const item of arr) {
        const d = item?.date || item?.report_date || item?.year
        if (!d) continue
        const dateStr = typeof d === 'number' ? String(d) : d
        if (!minDate || dateStr < minDate) minDate = dateStr
        if (!maxDate || dateStr > maxDate) maxDate = dateStr
      }
    }

    if (minDate && maxDate) {
      // 将提取的日期格式化为 YYYY-MM
      const fmtMin = dayjs(minDate).startOf('month').format('YYYY-MM')
      const fmtMax = dayjs(maxDate).endOf('month').format('YYYY-MM')
      const current = dateRange.value
      if (!current || current[0] !== fmtMin || current[1] !== fmtMax) {
        dateRange.value = [fmtMin, fmtMax]
        // 同步到 store（但不触发 watch 的 force reload，因为数据刚加载完）
        cattleStore.displayDateStart = dayjs(fmtMin).startOf('month').format('YYYY-MM-DD')
        cattleStore.displayDateEnd = dayjs(fmtMax).endOf('month').format('YYYY-MM-DD')
      }
    }
  }

  function onDateRangeChange(val: [string, string] | null): void {
    if (val && val.length === 2) {
      cattleStore.displayDateStart = dayjs(val[0]).startOf('month').format('YYYY-MM-DD')
      cattleStore.displayDateEnd = dayjs(val[1]).endOf('month').format('YYYY-MM-DD')
    } else {
      cattleStore.displayDateStart = null
      cattleStore.displayDateEnd = null
    }
  }

  watch(
    () => [cattleStore.displayDateStart, cattleStore.displayDateEnd],
    () => {
      cattleStore.loadTabData(activeTab.value, { force: true })
    }
  )

  const activeTabLabel = computed(() => {
    const tab = outerTabs.find((t) => t.name === activeTab.value)
    return tab?.label ?? activeTab.value
  })

  const isCountryTab = computed<boolean>(() => {
    const tabConfig = outerTabs.find((t) => t.name === activeTab.value)
    return tabConfig !== undefined && tabConfig.countryId !== null
  })

  const isDataStale = computed(() => checkStale(lastUpdated.value, 1))

  function refreshCurrentTab(): void {
    cattleStore.loadTabData(activeTab.value, { force: true })
  }

  // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  // 导出功能
  // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const exportRef = ref<HTMLElement | null>(null)
  const isExporting = ref(false)

  function buildExportFileName(ext: string): string {
    const tabLabel = activeTabLabel.value
    const dateStr = dayjs().format('YYYY-MM-DD')
    return `CattleGlobal_${tabLabel}_${dateStr}.${ext}`
  }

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

  // ── oklch/lch/lab/color-mix → RGB 转换核心 ──

  /** 共享 1×1 Canvas，All-in-one：读 oklch 写回 rgb，免创建 */
  const _cv = document.createElement('canvas')
  _cv.width = _cv.height = 1
  const _cx = _cv.getContext('2d', { willReadFrequently: true })!

  function toRgb(c: string): string {
    try {
      _cx.fillStyle = c
      _cx.fillRect(0, 0, 1, 1)
      const [r, g, b, a] = _cx.getImageData(0, 0, 1, 1).data
      return a === 255 ? `rgb(${r},${g},${b})` : `rgba(${r},${g},${b},${(a / 255).toFixed(3)})`
    } catch {
      return c
    }
  }

  /** 匹配 CSS Color Level 4 函数调用的 global regex */
  const COLOR_4_RE = /(oklch|lch|lab|color-mix)\s*\([^)]*\)/gi
  const COLOR_4_DETECT = /(oklch|lch|lab|color-mix)\s*\(/i

  /**
   * html2canvas 内部会 cloneNode，外部 sanitize 无效。
   * 必须在 onclone 回调里处理 html2canvas 自己的克隆文档。
   */
  function sanitizeClone(clone: HTMLElement): void {
    // 1) <style> 文本正则替换 oklch/lch/lab/color-mix → rgb
    for (const s of Array.from(clone.querySelectorAll('style'))) {
      if (s.textContent?.match(COLOR_4_DETECT)) {
        s.textContent = s.textContent.replace(COLOR_4_RE, (m: string) => toRgb(m))
      }
    }
    // 2) <link> 跨域删掉（少量）
    clone.querySelectorAll('link[rel="stylesheet"]').forEach((l) => l.remove())
    // 3) inline style + SVG attr
    for (const el of Array.from(clone.querySelectorAll('*'))) {
      if (!(el instanceof HTMLElement) && !(el instanceof SVGElement)) continue
      for (const prop of ['color', 'background-color', 'fill', 'stroke'] as const) {
        const v = el.style.getPropertyValue(prop)
        if (v && COLOR_4_DETECT.test(v)) {
          const rgb = toRgb(v)
          if (rgb !== v) (el as HTMLElement).style.setProperty(prop, rgb)
        }
      }
      for (const attr of ['fill', 'stroke'] as const) {
        const a = el.getAttribute(attr)
        if (a && COLOR_4_DETECT.test(a)) {
          const rgb = toRgb(a)
          if (rgb !== a) el.setAttribute(attr, rgb)
        }
      }
    }
  }

  /** 获取截图用的 Canvas：截取 exportRef 区域（标题行 + 数据区） */
  async function captureExportCanvas(): Promise<HTMLCanvasElement> {
    if (!exportRef.value) throw new Error('导出区域未找到')

    const bg =
      getComputedStyle(document.querySelector('.cattle-global-v2') as HTMLElement)
        .backgroundColor || '#f5f7fa'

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
        const dst = dataClone.querySelectorAll('canvas')[0] // 简化：取第一个 canvas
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

  // ── 导出 ──

  async function exportToPng(): Promise<void> {
    const canvas = await captureExportCanvas()
    const blob = await new Promise<Blob>((resolve, reject) => {
      canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('Canvas 转 Blob 失败'))), 'image/png')
    })
    triggerDownload(blob, buildExportFileName('png'))
  }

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

  function exportToHtml(): void {
    const dataArea = document.querySelector('.cattle-global-v2 .cgv2-data-area')
    if (!dataArea) {
      ElMessage.error('数据区域未找到，无法导出 HTML')
      return
    }
    const clone = dataArea.cloneNode(true) as HTMLElement
    sanitizeClone(clone)
    const html = clone.innerHTML
    const title = activeTabLabel.value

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

  // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  onMounted(async () => {
    initDateRange()
    await cattleStore.loadTabData(activeTab.value)
  })

  let lastActiveTab = activeTab.value
  watch(activeTab, (newVal) => {
    if (newVal === lastActiveTab) return
    lastActiveTab = newVal
    cattleStore.loadTabData(newVal)
  })

  watch(dateRange, (newVal) => {
    onDateRangeChange(newVal)
  })

  // 数据加载后同步日期范围到选择器
  watch(
    () => cattleStore.dashboardData[activeTab.value],
    () => {
      syncDateRangeFromData()
    }
  )
</script>

<style scoped lang="scss">
  .cattle-global-v2 {
    display: flex;
    flex-direction: column;
    gap: 16px;
    min-height: 100vh;
    padding: 16px;
    background: var(--bg-secondary, #f5f7fa);
  }

  .cgv2-data-area {
    width: 100%;
  }

  .cgv2-page-title {
    display: flex;
    gap: 12px;
    align-items: center;
  }

  .cgv2-page-title__left {
    display: flex;
    gap: 12px;
    align-items: baseline;
  }

  .cgv2-page-title__text {
    margin: 0;
    font-size: 20px;
    font-weight: 700;
    color: var(--text-primary);
  }

  .cgv2-page-title__meta {
    font-size: 13px;
    color: var(--text-muted);
  }

  .cgv2-export-dropdown {
    flex-shrink: 0;
    margin-left: auto;
  }

  .cgv2-export-icon {
    margin-right: 8px;
    font-size: 14px;
    color: var(--text-secondary, #606266);
  }

  .cgv2-skeleton {
    padding: 24px;
    background: var(--default-box-color);
    border-radius: var(--radius-lg);
  }

  .cgv2-placeholder {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 400px;
    background: var(--default-box-color);
    border-radius: var(--radius-lg);
  }
</style>

<style lang="scss">
  .cgv2-date-popper {
    // 保留占位
  }
</style>
