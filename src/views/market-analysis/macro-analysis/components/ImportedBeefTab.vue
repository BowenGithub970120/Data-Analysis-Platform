<template>
  <div class="imported-beef-tab">
    <div class="imported-beef-toolbar">
      <span class="imported-beef-toolbar-title">进口牛肉分析</span>
    </div>

    <div class="imported-arbitrage-section">
      <BeefSetArbitrageChart />
    </div>

    <div class="imported-contribution-section">
      <BeefSetContributionChart />
    </div>

    <div class="imported-part-spread-section">
      <PartSpreadArbitrageChart />
    </div>

    <div class="imported-same-factory-section">
      <Suspense>
        <SameFactoryPartChart />
        <template #fallback>
          <div class="imported-beef-loading">
            <ElSkeleton :rows="6" animated />
          </div>
        </template>
      </Suspense>
    </div>

    <div class="imported-uptick-section">
      <Suspense>
        <UptickAnalysisChart />
        <template #fallback>
          <div class="imported-beef-loading">
            <ElSkeleton :rows="6" animated />
          </div>
        </template>
      </Suspense>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  import { defineAsyncComponent, ref } from 'vue'
  import dayjs from 'dayjs'
  import html2canvas from 'html2canvas'
  import { ElMessage } from '@/utils/element'

  defineOptions({ name: 'ImportedBeefTab' })

  const BeefSetArbitrageChart = defineAsyncComponent(() => import('./BeefSetArbitrageChart.vue'))
  const BeefSetContributionChart = defineAsyncComponent(
    () => import('./BeefSetContributionChart.vue')
  )
  const PartSpreadArbitrageChart = defineAsyncComponent(
    () => import('./PartSpreadArbitrageChart.vue')
  )
  const SameFactoryPartChart = defineAsyncComponent(() => import('./SameFactoryPartChart.vue'))
  const UptickAnalysisChart = defineAsyncComponent(() => import('./UptickAnalysisChart.vue'))

  // 该 tab 无加载态，导出始终就绪
  const exportReady = ref(true)

  // ==================== 导出命令 ====================

  function handleExport(command: string) {
    if (command === 'image') return exportImage()
    if (command === 'pdf') return exportPdf()
  }

  // ==================== html2canvas 整页截取 ====================

  async function captureTabAsCanvas(containerEl: HTMLElement): Promise<HTMLCanvasElement | null> {
    const ignored = containerEl.querySelectorAll('[data-export-ignore]')
    ignored.forEach((el) => ((el as HTMLElement).style.display = 'none'))

    try {
      const canvas = await html2canvas(containerEl, {
        scale: 2,
        useCORS: true,
        backgroundColor: getCssVar('--default-box-color') || '#ffffff',
        logging: false
      })
      return canvas
    } finally {
      ignored.forEach((el) => ((el as HTMLElement).style.display = ''))
    }
  }

  // ==================== 导出图片 ====================

  async function exportImage() {
    try {
      const el = document.querySelector('.imported-beef-tab') as HTMLElement
      if (!el) {
        ElMessage.warning('未找到导出区域')
        return
      }
      const canvas = await captureTabAsCanvas(el)
      if (!canvas) {
        ElMessage.warning('暂无图表数据可导出')
        return
      }
      const link = document.createElement('a')
      link.download = `进口牛肉分析_${dayjs().format('YYYYMMDD_HHmmss')}.png`
      link.href = canvas.toDataURL('image/png')
      link.click()
      ElMessage.success('图片导出成功')
    } catch (_e) {
      ElMessage.error('导出图片失败')
    }
  }

  // ==================== 导出 PDF ====================

  async function exportPdf() {
    try {
      const el = document.querySelector('.imported-beef-tab') as HTMLElement
      if (!el) {
        ElMessage.warning('未找到导出区域')
        return
      }
      const canvas = await captureTabAsCanvas(el)
      if (!canvas) {
        ElMessage.warning('暂无图表数据可导出')
        return
      }

      const { jsPDF } = await import('jspdf')
      const _imgData = canvas.toDataURL('image/jpeg', 0.92)

      // A4 横向
      const pdfWidth = 297
      const pdfHeight = 210
      const margin = 5
      const imgRatio = canvas.height / canvas.width
      const usableWidth = pdfWidth - margin * 2
      const imgHeightInPdf = usableWidth * imgRatio

      const doc = new jsPDF('landscape', 'mm', 'a4')
      let remainingHeight = imgHeightInPdf
      let srcY = 0
      let page = 0

      while (remainingHeight > 0) {
        if (page > 0) doc.addPage()
        const pageContentHeight = pdfHeight - margin * 2
        const sliceHeight = Math.min(remainingHeight, pageContentHeight)
        const srcH = (sliceHeight / imgHeightInPdf) * canvas.height

        // 创建切片canvas
        const sliceCanvas = document.createElement('canvas')
        sliceCanvas.width = canvas.width
        sliceCanvas.height = Math.ceil(srcH)
        const ctx = sliceCanvas.getContext('2d')!
        ctx.drawImage(canvas, 0, srcY, canvas.width, srcH, 0, 0, canvas.width, srcH)

        doc.addImage(
          sliceCanvas.toDataURL('image/jpeg', 0.92),
          'JPEG',
          margin,
          margin,
          usableWidth,
          sliceHeight
        )
        srcY += srcH
        remainingHeight -= sliceHeight
        page++
      }

      doc.save(`进口牛肉分析_${dayjs().format('YYYYMMDD_HHmmss')}.pdf`)
      ElMessage.success('PDF导出成功')
    } catch (_e) {
      ElMessage.error('导出PDF失败')
    }
  }

  // 暴露给父组件：头部导出按钮统一调用 handleExport，exportReady 控制按钮禁用态
  defineExpose({
    handleExport,
    exportReady
  })
</script>

<style scoped lang="scss">
  .imported-beef-tab {
    padding: 0;

    .imported-beef-toolbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 12px 16px;
      margin-bottom: 16px;
      background: var(--el-bg-color, #fff);
      border: 1px solid var(--el-border-color-lighter, var(--art-gray-300));
      border-radius: var(--radius-lg);

      &-title {
        font-size: 16px;
        font-weight: 600;
        color: var(--el-text-color-primary, var(--art-gray-900));
      }
    }

    .imported-arbitrage-section {
      margin-top: 16px;
    }

    .imported-contribution-section {
      margin-top: 16px;
    }

    .imported-part-spread-section {
      margin-top: 16px;
    }

    .imported-same-factory-section {
      margin-top: 16px;
    }

    .imported-uptick-section {
      margin-top: 16px;
    }

    .imported-beef-loading {
      padding: 16px;
      background: var(--el-bg-color, #fff);
      border: 1px solid var(--el-border-color-lighter, #ebeef5);
      border-radius: var(--radius-lg);
    }
  }
</style>
