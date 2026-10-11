<template>
  <div v-loading="!!loading" class="mjo-phase-diagram">
    <!-- 标题栏（与 ChartTableCard 风格一致） -->
    <div class="mjo-phase-diagram__header">
      <div class="mjo-phase-diagram__title-group">
        <h3 class="mjo-phase-diagram__title"> MJO RMM 相位空间（90天轨迹） </h3>
        <div class="mjo-phase-diagram__meta">
          <span>频率: {{ CLIMATE_META.mjoRmm.frequency }}</span>
          <span>来源: {{ CLIMATE_META.mjoRmm.source }}</span>
          <span>单位: {{ CLIMATE_META.mjoRmm.unit }}</span>
        </div>
      </div>
      <div class="mjo-phase-diagram__actions">
        <button class="mjo-phase-diagram__icon-btn" title="导出CSV" @click="downloadCsv">
          <svg
            viewBox="0 0 24 24"
            width="14"
            height="14"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
          >
            <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3" />
          </svg>
        </button>
        <button class="mjo-phase-diagram__icon-btn" title="刷新图表" @click="refreshChart">
          <svg
            viewBox="0 0 24 24"
            width="14"
            height="14"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
          >
            <polyline points="23 4 23 10 17 10" />
            <polyline points="1 20 1 14 7 14" />
            <path d="M3.51 9a9 9 0 0114.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0020.49 15" />
          </svg>
        </button>
        <button class="mjo-phase-diagram__icon-btn" title="放大查看" @click="openModal">
          <svg
            viewBox="0 0 24 24"
            width="14"
            height="14"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
          >
            <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
          </svg>
        </button>
      </div>
    </div>

    <!-- 图表区 -->
    <div ref="chartRef" class="mjo-phase-diagram__chart" />
    <div v-if="!hasData && !loading" class="mjo-phase-diagram__empty"> 暂无 MJO RMM 相位数据 </div>

    <!-- 指标解读（与 ChartTableCard 风格一致） -->
    <div class="mjo-phase-diagram__interpretation">
      <button
        class="mjo-phase-diagram__interpretation-toggle"
        @click="showInterpretation = !showInterpretation"
      >
        <span>📖 指标解读</span>
        <svg
          :class="{ 'is-expanded': showInterpretation }"
          viewBox="0 0 24 24"
          width="12"
          height="12"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
        >
          <polyline points="6 9 12 15 18 9" />
        </svg>
      </button>
      <div v-show="showInterpretation" class="mjo-phase-diagram__interpretation-body">
        <p
          ><strong>MJO（热带季节内振荡）OMI 指数（OLR MJO Index）：</strong>BOM RMM 已于 2024-02
          停更，改用 NOAA PSL OMI。OMI(PC2)≈RMM(PC1), -OMI(PC1)≈RMM(PC2)。振幅 &gt;1 为活跃
          MJO。相位 4-6 → 澳洲北部/印尼降水偏多；相位 8-1 → 南美降水偏多。是 30-60
          天尺度的牧区降水短期预测核心工具。</p
        >
        <p v-if="latestAmplitude != null" class="mjo-phase-diagram__interpretation-dynamic">
          当前 MJO 振幅 = {{ latestAmplitude.toFixed(2) }}，{{
            latestAmplitude >= 1 ? '活跃（≥1，信号清晰）' : '偏弱（<1，信号不显著）'
          }}。
          {{
            latestPhase && latestPhase > 0
              ? `相位 ${latestPhase}（${MJO_PHASE_LABELS[latestPhase] || '—'}）`
              : ''
          }}
        </p>
      </div>
    </div>

    <!-- 放大弹窗 -->
    <ElDialog
      v-model="showModal"
      title="MJO RMM 相位空间（90天轨迹）"
      width="85%"
      top="4vh"
      :close-on-click-modal="true"
      destroy-on-close
    >
      <div ref="modalContainerRef" class="mjo-phase-diagram__modal-body" />
      <template #footer>
        <div class="mjo-phase-diagram__modal-footer">
          <ElButton size="small" @click="downloadModalImage">
            <i class="ri:image-line" style="margin-right: 4px" />下载图片
          </ElButton>
          <ElButton type="primary" size="small" @click="showModal = false">关闭</ElButton>
        </div>
      </template>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  defineOptions({ name: 'MjoPhaseDiagram' })

  import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import { ElDialog, ElButton } from 'element-plus'
  import * as echarts from 'echarts/core'
  import { ScatterChart } from 'echarts/charts'
  import {
    GridComponent,
    TooltipComponent,
    ToolboxComponent,
    DataZoomComponent
  } from 'echarts/components'
  import { CanvasRenderer } from 'echarts/renderers'
  import { CLIMATE_META } from '@/utils/cattle-global/country-aggregator'
  import type { ClimateData } from '@/types/cattle-global'
  import { useMjoPhaseData } from '@/views/market-analysis/cattle-global/composables/use-mjo-phase-data'

  echarts.use([
    ScatterChart,
    GridComponent,
    TooltipComponent,
    ToolboxComponent,
    DataZoomComponent,
    CanvasRenderer
  ])

  const props = defineProps<{
    data: ClimateData
    open: boolean
    loading?: boolean
  }>()

  const chartRef = ref<HTMLDivElement | null>(null)
  let chart: echarts.ECharts | null = null

  const showModal = ref(false)
  const showInterpretation = ref(false)
  const modalContainerRef = ref<HTMLElement>()
  let modalChart: echarts.ECharts | null = null

  const {
    hasData,
    latestAmplitude,
    latestPhase,
    MJO_PHASE_LABELS,
    buildOption,
    downloadCsv,
    cloneOption
  } = useMjoPhaseData(() => props.data)

  function initChart() {
    if (!chartRef.value) return
    if (!chart) {
      chart = echarts.init(chartRef.value)
    }
    if (hasData.value) {
      chart.setOption(buildOption(), true)
    }
    chart.resize()
  }

  function refreshChart() {
    if (chart && hasData.value) {
      chart.setOption(buildOption(), true)
    }
  }

  function handleResize() {
    chart?.resize()
  }

  onMounted(() => {
    if (props.open && hasData.value) {
      initChart()
    }
    window.addEventListener('resize', handleResize)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize)
    chart?.dispose()
    chart = null
  })

  watch(
    () => [props.open, hasData.value],
    ([isOpen, has]) => {
      if (isOpen && has) {
        setTimeout(initChart, 100)
      }
    }
  )

  // ── 弹窗 ──
  function openModal() {
    showModal.value = true
    nextTick(() => {
      if (!modalContainerRef.value || modalChart) return
      modalChart = echarts.init(modalContainerRef.value)
      if (hasData.value) {
        modalChart.setOption(cloneOption(buildOption()), false)
      }
    })
  }

  function closeModalChart() {
    if (modalChart) {
      modalChart.dispose()
      modalChart = null
    }
  }

  watch(showModal, (v) => {
    if (!v) closeModalChart()
  })

  function downloadModalImage() {
    if (!modalChart) return
    try {
      const url = modalChart.getDataURL({
        type: 'png',
        pixelRatio: 2,
        backgroundColor: getCssVar('--default-box-color') || '#fff'
      })
      const a = document.createElement('a')
      a.download = `MJO_RMM_相位空间_${new Date().toISOString().slice(0, 10)}.png`
      a.href = url
      a.click()
    } catch {
      /* ignore */
    }
  }
</script>

<style scoped>
  .mjo-phase-diagram {
    position: relative;
    display: flex;
    flex-direction: column;
    padding: var(--space-4, 16px);
    background: var(--default-box-color, #fff);
    border: 1px solid var(--default-border, #ebeef5);
    border-radius: var(--radius-lg, 12px);
    transition:
      box-shadow 0.2s ease,
      border-color 0.2s ease;
  }

  .mjo-phase-diagram:hover {
    box-shadow: var(--shadow-sm);
  }

  /* ── 标题栏（与 ChartTableCard 一致）── */
  .mjo-phase-diagram__header {
    display: flex;
    flex-shrink: 0;
    gap: 8px;
    align-items: flex-start;
    justify-content: space-between;
    min-height: fit-content;
    margin-bottom: var(--space-4, 16px);
  }

  .mjo-phase-diagram__title-group {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
  }

  .mjo-phase-diagram__title {
    display: flex;
    gap: 6px;
    align-items: center;
    margin: 0;
    font-size: 15px;
    font-weight: 600;
    color: var(--text-primary, #303133);
  }

  .mjo-phase-diagram__meta {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    font-size: 11px;
    line-height: 1.4;
    color: var(--text-secondary, #909399);
  }

  .mjo-phase-diagram__meta span {
    white-space: nowrap;
  }

  .mjo-phase-diagram__actions {
    display: flex;
    gap: 4px;
    align-items: center;
    opacity: 0;
    transition: opacity 0.2s ease;
  }

  .mjo-phase-diagram:hover .mjo-phase-diagram__actions {
    opacity: 1;
  }

  .mjo-phase-diagram__icon-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    padding: 0;
    color: var(--text-muted, #909399);
    cursor: pointer;
    background: var(--default-box-color, #fff);
    border: 1px solid var(--default-border, #ebeef5);
    border-radius: var(--radius-sm, 6px);
    transition:
      color 0.2s,
      border-color 0.2s,
      background 0.2s;
  }

  .mjo-phase-diagram__icon-btn:hover {
    color: var(--art-primary, #5b8def);
    background: var(--art-primary-10, rgb(91 141 239 / 6%));
    border-color: var(--art-primary, #5b8def);
  }

  /* ── 图表区 ── */
  .mjo-phase-diagram__chart {
    width: 100%;
    height: 360px;
  }

  .mjo-phase-diagram__empty {
    padding: 40px 0;
    font-size: 0.85rem;
    color: var(--text-muted);
    text-align: center;
  }

  /* ── 指标解读（与 ChartTableCard 一致）── */
  .mjo-phase-diagram__interpretation {
    padding-top: 8px;
    margin-top: 8px;
    border-top: 1px dashed var(--default-border, #ebeef5);
  }

  .mjo-phase-diagram__interpretation-toggle {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    padding: 2px 0;
    font-size: 12px;
    color: var(--text-muted, #909399);
    cursor: pointer;
    background: none;
    border: none;
    transition: color 0.2s;
  }

  .mjo-phase-diagram__interpretation-toggle:hover {
    color: var(--art-primary, #5b8def);
  }

  .mjo-phase-diagram__interpretation-toggle svg {
    transition: transform 0.2s;
  }

  .mjo-phase-diagram__interpretation-toggle svg.is-expanded {
    transform: rotate(180deg);
  }

  .mjo-phase-diagram__interpretation-body {
    padding: 10px 12px;
    margin-top: 6px;
    font-size: 12px;
    line-height: 1.7;
    color: var(--text-secondary, #606266);
    background: var(--bg-secondary, #f5f7fa);
    border-left: 3px solid var(--art-primary, #5b8def);
    border-radius: 0 var(--radius-sm, 6px) var(--radius-sm, 6px) 0;
  }

  .mjo-phase-diagram__interpretation-body p {
    margin: 0;
  }

  .mjo-phase-diagram__interpretation-body p + p {
    padding-top: 8px;
    margin-top: 8px;
    border-top: 1px dashed var(--default-border, #ebeef5);
  }

  .mjo-phase-diagram__interpretation-dynamic {
    font-weight: 500;
    color: var(--art-primary, #5b8def);
  }

  /* ── 弹窗 ── */
  .mjo-phase-diagram__modal-body {
    width: 100%;
    height: 70vh;
    min-height: 400px;
  }

  .mjo-phase-diagram__modal-footer {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: flex-end;
  }

  @media (width <= 767.98px) {
    .mjo-phase-diagram {
      padding: 12px;
    }

    .mjo-phase-diagram__title {
      font-size: 14px;
    }
  }
</style>
