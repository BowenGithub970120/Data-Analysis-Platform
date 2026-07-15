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
        <span v-else-if="activeTab === 'climate'" class="cgv2-page-title__meta"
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
  /**
   * Cattle Global 行情仪表盘 v3.0 — 架构统一版
   *
   * 重构点：
   *   1. 4 个 Dashboard 统一通过 DashboardForTab 路由（数据/状态/重试 全部走 Pinia store）
   *   2. 移除了 4 个 defineAsyncComponent + 手写加载逻辑
   *   3. 切 Tab → 自动读 store 缓存；日期变化 → 触发 loadTabData(force)
   *   4. 各 dashboard 通过 BaseDashboard 统一渲染 4 状态（loading/error/empty/data）
   */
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
  // 副作用 import：触发 registerDashboardLoader 把 9 个 tab 的 loader 注册到 store
  import './components/dashboard/dashboard-loaders'

  const cattleStore = useCattleGlobalStore()

  // ── 响应式状态 ──

  const activeTab = ref<OuterTabName>('brazil')
  // 时间戳直接从 store 读（per-tab 缓存独立）
  const lastUpdated = computed(() => cattleStore.dashboardTimestamp[activeTab.value] ?? null)

  // ── 全局日期范围 ──

  /** 日期选择器的值（YYYY-MM 格式） */
  const DEFAULT_START = dayjs().subtract(3, 'year').startOf('month').format('YYYY-MM')
  const DEFAULT_END = dayjs().endOf('month').format('YYYY-MM')

  const dateRange = ref<[string, string] | null>(null)

  /** 初始化日期范围：从 store 恢复，否则默认最近3年 */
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

  function onDateRangeChange(val: [string, string] | null): void {
    if (val && val.length === 2) {
      cattleStore.displayDateStart = dayjs(val[0]).startOf('month').format('YYYY-MM-DD')
      cattleStore.displayDateEnd = dayjs(val[1]).endOf('month').format('YYYY-MM-DD')
    } else {
      cattleStore.displayDateStart = null
      cattleStore.displayDateEnd = null
    }
  }

  // 日期范围变化 → 强制刷新当前 tab
  watch(
    () => [cattleStore.displayDateStart, cattleStore.displayDateEnd],
    () => {
      cattleStore.loadTabData(activeTab.value, { force: true })
    }
  )

  // 当前 Tab 标签文案
  const activeTabLabel = computed(() => {
    const tab = outerTabs.find((t) => t.name === activeTab.value)
    return tab?.label ?? activeTab.value
  })

  const isCountryTab = computed<boolean>(() => {
    const tabConfig = outerTabs.find((t) => t.name === activeTab.value)
    return tabConfig !== undefined && tabConfig.countryId !== null
  })

  const isDataStale = computed(() => checkStale(lastUpdated.value, 1))

  // ── 刷新当前 tab（强制重载） ──

  function refreshCurrentTab(): void {
    cattleStore.loadTabData(activeTab.value, { force: true })
  }

  // ── 导出功能 ──

  /** 导出区域 ref：包裹标题行 + 数据区（不含顶部导航） */
  const exportRef = ref<HTMLElement | null>(null)
  const isExporting = ref(false)

  /** 生成导出文件名 */
  function buildExportFileName(ext: string): string {
    const tabLabel = activeTabLabel.value
    const dateStr = dayjs().format('YYYY-MM-DD')
    return `CattleGlobal_${tabLabel}_${dateStr}.${ext}`
  }

  /** 通过 Blob URL 触发浏览器下载 */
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
   * 用 Canvas 2D API 将任意 CSS 颜色字符串（包括 oklch/lch/lab/color-mix）解析为 RGB(A)。
   * getComputedStyle 直接返回 oklch() 原文——Chrome 不做转换。
   * 只有 Canvas ctx.fillStyle 能桥接 Color Level 4 → RGB。
   */
  function resolveColorToRgb(colorStr: string): string | null {
    try {
      const canvas = document.createElement('canvas')
      canvas.width = 1
      canvas.height = 1
      const ctx = canvas.getContext('2d', { willReadFrequently: true })
      if (!ctx) return null
      ctx.fillStyle = colorStr
      ctx.fillRect(0, 0, 1, 1)
      const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data
      if (a === 255) return `rgb(${r}, ${g}, ${b})`
      return `rgba(${r}, ${g}, ${b}, ${(a / 255).toFixed(3)})`
    } catch {
      return null
    }
  }

  const COLOR_4_RE = /(oklch|lch|lab|color-mix)\s*\(/i

  /**
   * html2canvas 内建 CSS 解析器不支持 CSS Color Level 4。
   * 策略：用 Canvas API（原生支持）逐元素解析颜色 → 固化为 RGB inline style → 移除样式表。
   */
  function replaceOklchColors(root: HTMLElement): void {
    const colorProps = ['color', 'background-color', 'fill', 'stroke', 'border-color']

    const walk = (el: Element): void => {
      if (!(el instanceof HTMLElement) && !(el instanceof SVGElement)) return
      const cs = getComputedStyle(el as Element)
      for (const prop of colorProps) {
        const raw = cs.getPropertyValue(prop)
        if (!raw || raw === 'rgba(0, 0, 0, 0)' || raw === 'transparent') continue
        if (!COLOR_4_RE.test(raw)) continue
        const resolved = resolveColorToRgb(raw)
        if (resolved) {
          ;(el as HTMLElement).style.setProperty(prop, resolved)
        }
      }

      // SVG attributes
      for (const attr of ['fill', 'stroke'] as const) {
        const attrVal = el.getAttribute(attr)
        if (attrVal && COLOR_4_RE.test(attrVal)) {
          const resolved = resolveColorToRgb(attrVal)
          if (resolved) el.setAttribute(attr, resolved)
        }
      }

      for (const child of el.children) {
        walk(child)
      }
    }
    walk(root)

    // 颜色全部固化后删除样式表——html2canvas 碰到 oklch 静默空白不抛异常
    root.querySelectorAll('style, link[rel="stylesheet"]').forEach((el) => el.remove())
  }

  /** 获取截图用的 Canvas：截取 exportRef 区域（标题行 + 数据区） */
  async function captureExportCanvas(): Promise<HTMLCanvasElement> {
    if (!exportRef.value) {
      throw new Error('导出区域未找到')
    }
    const wrapper = document.createElement('div')
    wrapper.style.position = 'absolute'
    wrapper.style.left = '-9999px'
    wrapper.style.top = '0'
    wrapper.style.width = exportRef.value.offsetWidth + 'px'
    wrapper.style.background = getComputedStyle(
      document.querySelector('.cattle-global-v2') as HTMLElement
    ).background

    const titleClone = exportRef.value.cloneNode(true) as HTMLElement
    const exportBtn = titleClone.querySelector('.cgv2-export-dropdown')
    if (exportBtn) exportBtn.remove()
    wrapper.appendChild(titleClone)

    const dataArea = document.querySelector('.cattle-global-v2 .cgv2-data-area')
    if (dataArea) {
      const dataClone = dataArea.cloneNode(true) as HTMLElement
      // cloneNode 不会复制 canvas 像素数据，需逐个补充
      const srcCanvases = dataArea.querySelectorAll('canvas')
      const dstCanvases = dataClone.querySelectorAll('canvas')
      if (srcCanvases.length === dstCanvases.length) {
        for (let i = 0; i < srcCanvases.length; i++) {
          const src = srcCanvases[i]
          const dst = dstCanvases[i]
          dst.width = src.width
          dst.height = src.height
          const ctx = dst.getContext('2d')
          if (ctx) {
            ctx.drawImage(src, 0, 0)
          }
        }
      }
      wrapper.appendChild(dataClone)
    }

    document.body.appendChild(wrapper)

    replaceOklchColors(wrapper)

    try {
      const canvas = await html2canvas(wrapper, {
        useCORS: true,
        scale: 2,
        backgroundColor:
          getComputedStyle(document.querySelector('.cattle-global-v2') as HTMLElement)
            .backgroundColor || '#f5f7fa'
      })
      return canvas
    } finally {
      document.body.removeChild(wrapper)
    }
  }

  /** 导出为 PNG */
  async function exportToPng(): Promise<void> {
    const canvas = await captureExportCanvas()
    const blob: Blob = await new Promise((resolve, reject) => {
      canvas.toBlob((b) => {
        if (b) resolve(b)
        else reject(new Error('Canvas 转 Blob 失败'))
      }, 'image/png')
    })
    triggerDownload(blob, buildExportFileName('png'))
  }

  /** 导出为 PDF */
  async function exportToPdf(): Promise<void> {
    const canvas = await captureExportCanvas()
    const imgData = canvas.toDataURL('image/png')
    const imgWidth = canvas.width
    const imgHeight = canvas.height

    // A4 横向：297mm x 210mm
    const pdf = new jsPDF({
      orientation: imgWidth > imgHeight ? 'landscape' : 'portrait',
      unit: 'mm'
    })
    const pdfWidth = pdf.internal.pageSize.getWidth()
    const pdfHeight = pdf.internal.pageSize.getHeight()
    const ratio = Math.min(pdfWidth / (imgWidth * 0.264583), pdfHeight / (imgHeight * 0.264583))
    const finalWidth = imgWidth * 0.264583 * ratio
    const finalHeight = imgHeight * 0.264583 * ratio
    const x = (pdfWidth - finalWidth) / 2
    const y = (pdfHeight - finalHeight) / 2

    pdf.addImage(imgData, 'PNG', x, y, finalWidth, finalHeight)
    pdf.save(buildExportFileName('pdf'))
  }

  /** 导出为 HTML */
  function exportToHtml(): void {
    const dataArea = document.querySelector('.cattle-global-v2 .cgv2-data-area')
    if (!dataArea) {
      ElMessage.error('数据区域未找到，无法导出 HTML')
      return
    }

    // cloneNode 然后移除所有样式表、固化颜色，确保独立 HTML 不依赖运行时 okclch 解析
    const clone = dataArea.cloneNode(true) as HTMLElement
    replaceOklchColors(clone)
    const htmlContent = clone.innerHTML
    const title = activeTabLabel.value

    // 收集页面当前使用的样式表内容
    const stylesheets = Array.from(document.styleSheets)
      .map((sheet) => {
        try {
          return Array.from(sheet.cssRules)
            .map((rule) => rule.cssText)
            .join('\n')
        } catch {
          return ''
        }
      })
      .filter(Boolean)
      .join('\n')

    const fullHtml = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Cattle Global — ${title}</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans SC", sans-serif;
      background: #f5f7fa;
      color: #303133;
      padding: 24px;
      line-height: 1.5;
    }
  </style>
</head>
<body>
  <h1 style="font-size: 22px; font-weight: 700; margin-bottom: 16px; color: #303133;">
    Cattle Global — ${title}
  </h1>
  <p style="font-size: 12px; color: #909399; margin-bottom: 20px;">
    导出时间：${dayjs().format('YYYY-MM-DD HH:mm:ss')}
  </p>
  <div class="cgv2-data-area">
    ${htmlContent}
  </div>
</body>
</html>`

    const blob = new Blob([fullHtml], { type: 'text/html;charset=utf-8' })
    triggerDownload(blob, buildExportFileName('html'))
  }

  /** 下拉菜单命令路由 */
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

  // ── 首屏激活 ──

  onMounted(async () => {
    initDateRange()
    // 预加载首个 tab（其余 tab 在用户切换时按需加载）
    await cattleStore.loadTabData(activeTab.value)
  })

  // ── 响应 v-model 变化 ──
  // activeTab 由 CattleGlobalHeader 通过 v-model:active-tab 驱动
  // 监听 activeTab 变化以触发 store.loadTabData（不重复设置 ref）
  let lastActiveTab = activeTab.value
  watch(activeTab, (newVal) => {
    if (newVal === lastActiveTab) return
    lastActiveTab = newVal
    cattleStore.loadTabData(newVal)
  })

  // dateRange 由 CattleGlobalHeader 通过 v-model:date-range 驱动
  // 监听 dateRange 变化以同步到 store
  watch(dateRange, (newVal) => {
    onDateRangeChange(newVal)
  })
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

  // ── 数据区域 ──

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

  // ── 导出按钮 ──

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
  // ── 日期选择器弹窗：贴近右边缘，避免遮挡内容 ──
  .cgv2-date-popper {
    // 不做强制偏移，由 ElDatePicker 根据视口自动计算
    // 保留此 class 以便后续定制
  }
</style>
