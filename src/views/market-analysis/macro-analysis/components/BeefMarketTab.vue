<template>
  <div class="beef-market-tab">
    <!-- 顶部操作栏 -->
    <div class="beef-toolbar">
      <span class="beef-toolbar-title">海外市场分析</span>
      <ElDropdown trigger="click" @command="handleExport">
        <AuthButton
          type="primary"
          size="small"
          action="export"
          :disabled="!analysis.exportReady.value"
        >
          <i class="ri:download-line" style="margin-right: 4px" />导出<ElIcon class="el-icon--right"
            ><ArrowDown
          /></ElIcon>
        </AuthButton>
        <template #dropdown>
          <ElDropdownMenu>
            <ElDropdownItem command="image"
              ><i class="ri:image-line" style="margin-right: 6px" />导出图片</ElDropdownItem
            >
            <ElDropdownItem command="pdf"
              ><i class="ri:file-pdf-2-line" style="margin-right: 6px" />导出PDF</ElDropdownItem
            >
          </ElDropdownMenu>
        </template>
      </ElDropdown>
    </div>

    <!-- 加载状态 -->
    <div v-if="analysis.loading.value && !analysis.exportReady.value" class="beef-loading-area">
      <ElSkeleton :rows="3" animated />
    </div>

    <!-- 错误状态 -->
    <ElAlert
      v-if="analysis.error.value"
      :title="'数据加载失败: ' + analysis.error.value"
      type="error"
      show-icon
      :closable="false"
      class="beef-error"
    />

    <!-- 图表区域 -->
    <template v-if="analysis.exportReady.value">
      <!-- 行1：活牛价格指数 + 对华出口均价 并列 -->
      <ChartSection>
        <div class="chart-pair">
          <ChartTableCard :option="analysis.liveCattlePriceOption.value" :height="300" />
          <ChartTableCard :option="analysis.chinaExportPriceOption.value" :height="300" />
        </div>
      </ChartSection>

      <!-- 行2：各国屠宰量（乌拉圭 + 阿根廷）并列 -->
      <ChartSection>
        <div class="chart-pair">
          <div v-for="(opt, idx) in analysis.slaughterSubOptions.value" :key="idx">
            <ChartTableCard :option="opt" :height="280" />
          </div>
        </div>
      </ChartSection>

      <!-- 行3：全球总出口量 + 对华出口量 并列 -->
      <ChartSection>
        <div class="chart-pair">
          <ChartTableCard :option="analysis.globalExportOption.value" :height="300" />
          <ChartTableCard :option="analysis.chinaExportOption.value" :height="300" />
        </div>
      </ChartSection>

      <!-- 行4：海运指数 + 巴西牛肉出口 并列 -->
      <ChartSection>
        <div class="chart-pair">
          <ChartTableCard :option="analysis.shippingIndexOption.value" :height="280" />
          <ChartTableCard :option="analysis.brazilExportOption.value" :height="280" />
        </div>
      </ChartSection>

      <!-- 行5：巴西活牛价格指数 (CEPEA) -->
      <ChartSection>
        <CepeaPriceIndexChart />
      </ChartSection>

      <!-- 行6：美国芝加哥交易所活牛期货价 (CME) -->
      <ChartSection>
        <CmePriceIndexChart />
      </ChartSection>
    </template>
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
  defineOptions({ name: 'BeefMarketTab' })

  import { onMounted } from 'vue'
  import { useBeefMarketAnalysis } from '../composables/useBeefMarketAnalysis'
  import ChartSection from './ChartSection.vue'
  import ChartTableCard from './ChartTableCard.vue'
  import CepeaPriceIndexChart from './CepeaPriceIndexChart.vue'
  import CmePriceIndexChart from './CmePriceIndexChart.vue'
  import dayjs from 'dayjs'
  import html2canvas from 'html2canvas'
  import { ElMessage } from '@/utils/element'
  import { ArrowDown } from '@element-plus/icons-vue'
  import AuthButton from '@/components/AuthButton.vue'

  const analysis = useBeefMarketAnalysis()

  // 挂载时主动加载数据（useBeefMarketAnalysis 不再自动触发 onMounted）
  onMounted(() => {
    analysis.init()
  })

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
        backgroundColor: '#ffffff',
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
      const el = document.querySelector('.beef-market-tab') as HTMLElement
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
      link.download = `海外市场分析_${dayjs().format('YYYYMMDD_HHmmss')}.png`
      link.href = canvas.toDataURL('image/png')
      link.click()
      ElMessage.success('图片导出成功')
    } catch (e) {
      ElMessage.error('导出图片失败')
    }
  }

  // ==================== 导出 PDF ====================

  async function exportPdf() {
    try {
      const el = document.querySelector('.beef-market-tab') as HTMLElement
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
      const imgData = canvas.toDataURL('image/jpeg', 0.92)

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

      doc.save(`海外市场分析_${dayjs().format('YYYYMMDD_HHmmss')}.pdf`)
      ElMessage.success('PDF导出成功')
    } catch (e) {
      ElMessage.error('导出PDF失败')
    }
  }
</script>

<style scoped lang="scss">
  .beef-market-tab {
    padding: 0;

    .beef-toolbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 12px 16px;
      margin-bottom: 16px;
      background: var(--el-bg-color, #fff);
      border: 1px solid var(--el-border-color-lighter, var(--art-gray-300));
      border-radius: var(--radius-lg);

      &-title {
        font-size: 15px;
        font-weight: 600;
        color: var(--el-text-color-primary, var(--art-gray-900));
      }
    }

    .beef-loading-area {
      padding: 16px;
      margin-bottom: 16px;
      background: var(--el-bg-color, #fff);
      border: 1px solid var(--el-border-color-lighter, var(--art-gray-300));
      border-radius: var(--radius-lg);
    }

    .beef-error {
      margin-bottom: 16px;
    }

    .chart-pair {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;

      @media (width <= 900px) {
        grid-template-columns: 1fr;
      }
    }
  }
</style>
