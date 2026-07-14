<template>
  <div v-loading="!!loading" class="mjo-phase-diagram">
    <!-- 标题栏（与 ChartTableCard 风格一致） -->
    <div class="mjo-phase-diagram__header">
      <div class="mjo-phase-diagram__title-group">
        <h3 class="mjo-phase-diagram__title">
          MJO RMM 相位空间（90天轨迹）
        </h3>
        <div class="mjo-phase-diagram__meta">
          <span>频率: 日度</span>
          <span>来源: NOAA PSL OMI</span>
          <span>单位: 指数</span>
        </div>
      </div>
      <div class="mjo-phase-diagram__actions">
        <button
          class="mjo-phase-diagram__icon-btn"
          title="导出CSV"
          @click="downloadCsv"
        >
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3" />
          </svg>
        </button>
        <button
          class="mjo-phase-diagram__icon-btn"
          title="刷新图表"
          @click="refreshChart"
        >
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
            <polyline points="23 4 23 10 17 10" /><polyline points="1 20 1 14 7 14" />
            <path d="M3.51 9a9 9 0 0114.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0020.49 15" />
          </svg>
        </button>
        <button
          class="mjo-phase-diagram__icon-btn"
          title="放大查看"
          @click="openModal"
        >
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
          </svg>
        </button>
      </div>
    </div>

    <!-- 图表区 -->
    <div ref="chartRef" class="mjo-phase-diagram__chart" />
    <div v-if="!hasData && !loading" class="mjo-phase-diagram__empty">
      暂无 MJO RMM 相位数据
    </div>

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
        <p><strong>MJO（热带季节内振荡）OMI 指数（OLR MJO Index）：</strong>BOM RMM 已于 2024-02 停更，改用 NOAA PSL OMI。OMI(PC2)≈RMM(PC1), -OMI(PC1)≈RMM(PC2)。振幅 &gt;1 为活跃 MJO。相位 4-6 → 澳洲北部/印尼降水偏多；相位 8-1 → 南美降水偏多。是 30-60 天尺度的牧区降水短期预测核心工具。</p>
        <p v-if="latestAmplitude != null" class="mjo-phase-diagram__interpretation-dynamic">
          当前 MJO 振幅 = {{ latestAmplitude.toFixed(2) }}，{{ latestAmplitude >= 1 ? '活跃（≥1，信号清晰）' : '偏弱（<1，信号不显著）' }}。
          {{ latestPhase && latestPhase > 0 ? `相位 ${latestPhase}（${MJO_PHASE_LABELS[latestPhase] || '—'}）` : '' }}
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
  defineOptions({ name: 'MjoPhaseDiagram' })

  import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import { ElDialog, ElButton } from 'element-plus'
  import * as echarts from 'echarts/core'
  import { ScatterChart } from 'echarts/charts'
  import { GridComponent, TooltipComponent, ToolboxComponent, DataZoomComponent } from 'echarts/components'
  import { CanvasRenderer } from 'echarts/renderers'
  import type { EChartsCoreOption } from 'echarts/core'
  import type { ClimateData } from '@/types/cattle-global'
  import dayjs from 'dayjs'

  echarts.use([ScatterChart, GridComponent, TooltipComponent, ToolboxComponent, DataZoomComponent, CanvasRenderer])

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

  const hasData = computed(() => {
    return (props.data?.mjoRmm?.length ?? 0) > 0
  })

  const latestAmplitude = computed(() => {
    const points = props.data?.mjoRmm ?? []
    if (points.length === 0) return null
    const sorted = [...points].sort((a, b) => a.date.localeCompare(b.date))
    return sorted[sorted.length - 1]?.amplitude ?? null
  })

  const latestPhase = computed(() => {
    const points = props.data?.mjoRmm ?? []
    if (points.length === 0) return null
    const sorted = [...points].sort((a, b) => a.date.localeCompare(b.date))
    return sorted[sorted.length - 1]?.phase ?? null
  })

  const MJO_PHASE_LABELS: Record<number, string> = {
    1: '西非/大西洋',
    2: '印度洋西部',
    3: '印度洋东部',
    4: '海洋大陆（印尼）',
    5: '海洋大陆（澳洲北）',
    6: '西太平洋',
    7: '太平洋中部',
    8: '东太平洋/南美'
  }

  // 8相位分区标签
  const PHASE_ANGLES = [22.5, 67.5, 112.5, 157.5, 202.5, 247.5, 292.5, 337.5]
  const PHASE_LABELS = ['1', '2', '3', '4', '5', '6', '7', '8']
  // 相位分区扇形线
  const SECTOR_LINES: [number, number][] = [
    [0, 0], [0.707, 0.707], [1, 0], [0.707, -0.707],
    [0, -1], [-0.707, -0.707], [-1, 0], [-0.707, 0.707]
  ]

  function buildOption(): EChartsCoreOption {
    const points = props.data?.mjoRmm ?? []
    if (points.length === 0) return {}

    // 取最近90天
    const sorted = [...points].sort((a, b) => a.date.localeCompare(b.date))
    const lastDate = sorted[sorted.length - 1]?.date ?? ''
    const ninetyDaysAgo = new Date(lastDate)
    ninetyDaysAgo.setDate(ninetyDaysAgo.getDate() - 90)
    const cutoff = ninetyDaysAgo.toISOString().split('T')[0]
    const recent90d = sorted.filter(p => p.date >= cutoff)

    // 散点数据 + 颜色渐变
    const scatterData = recent90d.map((p, i) => ({
      value: [p.rmm1, p.rmm2],
      date: p.date,
      phase: p.phase,
      amplitude: p.amplitude,
      itemStyle: {
        color: `rgba(147, 51, 234, ${0.2 + (i / recent90d.length) * 0.6})`
      }
    }))

    // 当前点高亮
    const latest = recent90d.length > 0 ? recent90d[recent90d.length - 1] : null
    const highlightData = latest
      ? [{ value: [latest.rmm1, latest.rmm2], date: latest.date, phase: latest.phase, amplitude: latest.amplitude }]
      : []

    // 单位圆
    const circlePoints: number[][] = []
    for (let i = 0; i <= 360; i += 5) {
      const rad = (i * Math.PI) / 180
      circlePoints.push([Math.cos(rad), Math.sin(rad)])
    }

    return {
      toolbox: {
        right: 10,
        top: 0,
        feature: {
          saveAsImage: { title: '保存图片', pixelRatio: 2 },
          dataView: { title: '数据视图', readOnly: true, lang: ['数据视图', '关闭', '刷新'] }
        }
      },
      grid: { left: 40, right: 40, top: 30, bottom: 40 },
      xAxis: {
        type: 'value', name: 'RMM1', nameLocation: 'middle', nameGap: 25,
        min: -3.5, max: 3.5, axisLine: { lineStyle: { color: '#666' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value', name: 'RMM2', nameLocation: 'middle', nameGap: 35,
        min: -3.5, max: 3.5, axisLine: { lineStyle: { color: '#666' } },
        splitLine: { show: false }
      },
      tooltip: {
        trigger: 'item',
        formatter: (p: any) => {
          const d = p.data
          const phaseDesc = d.phase && MJO_PHASE_LABELS[d.phase] ? MJO_PHASE_LABELS[d.phase] : '—'
          return `日期: ${d.date}<br/>RMM1: ${d.value?.[0]?.toFixed(2)}<br/>RMM2: ${d.value?.[1]?.toFixed(2)}<br/>相位: ${d.phase || '—'} (${phaseDesc})<br/>振幅: ${d.amplitude?.toFixed(2) || '—'}`
        }
      },
      series: [
        // 单位圆
        {
          type: 'line', data: [circlePoints],
          lineStyle: { color: 'rgba(255,255,255,0.15)', width: 1, type: 'dashed' },
          symbol: 'none', silent: true, z: 1
        },
        // 8条分区线
        ...SECTOR_LINES.map(([x, y]) => ({
          type: 'line' as const,
          data: [[0, 0], [x * 3.5, y * 3.5]],
          lineStyle: { color: 'rgba(255,255,255,0.08)', width: 1 },
          symbol: 'none', silent: true, z: 1
        })),
        // 分区标签
        {
          type: 'scatter',
          data: PHASE_ANGLES.map((angle, i) => {
            const rad = (angle * Math.PI) / 180
            return { value: [Math.cos(rad) * 2.8, Math.sin(rad) * 2.8], label: PHASE_LABELS[i] }
          }),
          symbolSize: 0,
          label: { show: true, formatter: (p: any) => p.data.label, color: 'rgba(255,255,255,0.3)', fontSize: 11 },
          silent: true, z: 1
        },
        // 90天轨迹散点
        {
          type: 'scatter',
          data: scatterData,
          symbolSize: 6,
          z: 2,
          emphasis: {
            scale: 2,
            itemStyle: { borderColor: '#fff', borderWidth: 2 }
          }
        },
        // 当前点高亮
        {
          type: 'scatter',
          data: highlightData,
          symbolSize: 14,
          itemStyle: { color: '#c084fc', borderColor: '#fff', borderWidth: 2 },
          z: 3,
          emphasis: {
            scale: 2.5,
            itemStyle: { borderColor: '#fff', borderWidth: 3 }
          }
        }
      ]
    }
  }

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

  function downloadCsv() {
    const points = props.data?.mjoRmm ?? []
    if (points.length === 0) return
    const sorted = [...points].sort((a, b) => a.date.localeCompare(b.date))
    const headers = ['date', 'rmm1', 'rmm2', 'phase', 'amplitude']
    const rows = sorted.map(p => [
      p.date,
      p.rmm1.toFixed(3),
      p.rmm2.toFixed(3),
      String(p.phase),
      p.amplitude.toFixed(3)
    ])
    const csv = [headers.join(','), ...rows.map(r => r.join(','))].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `MJO_RMM_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
    a.click()
    URL.revokeObjectURL(url)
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

  watch(() => [props.open, hasData.value], ([isOpen, has]) => {
    if (isOpen && has) {
      setTimeout(initChart, 100)
    }
  })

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
      const url = modalChart.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#fff' })
      const a = document.createElement('a')
      a.download = `MJO_RMM_相位空间_${dayjs().format('YYYYMMDD_HHmmss')}.png`
      a.href = url
      a.click()
    } catch {
      /* ignore */
    }
  }
  function cloneOption(opt: EChartsCoreOption): EChartsCoreOption {
    if (!opt || typeof opt !== 'object') return opt
    try {
      return JSON.parse(JSON.stringify(opt)) as EChartsCoreOption
    } catch {
      return opt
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
    transition: box-shadow 0.2s ease, border-color 0.2s ease;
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
    transition: color 0.2s, border-color 0.2s, background 0.2s;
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
    text-align: center; color: var(--text-muted); font-size: 0.85rem; padding: 40px 0;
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
