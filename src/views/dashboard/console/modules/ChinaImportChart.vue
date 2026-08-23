<template>
  <div class="china-import-card console-card console-card--clickable" @click="goToImport">
    <div class="console-card__header">
      <span class="console-card__title">中国进口分析</span>
      <span class="console-card__desc">来源国结构 + 月度进口趋势</span>
    </div>
    <div class="china-import-card__content">
      <div ref="pieRef" class="china-import-card__pie" />
      <div ref="lineRef" class="china-import-card__line" />
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ChinaImportChart' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const pieRef = ref<HTMLElement>()
  const lineRef = ref<HTMLElement>()
  let pieChart: echarts.ECharts | null = null
  let lineChart: echarts.ECharts | null = null

  const macroApi = createRawApi('/api/v1/market-data/macro')

  const DEFAULT_PIE = [
    { name: '巴西', value: 46 },
    { name: '阿根廷', value: 16 },
    { name: '澳洲', value: 14 },
    { name: '乌拉圭', value: 12 },
    { name: '新西兰', value: 6 },
    { name: '其他', value: 6 }
  ]

  const PIE_GRADIENTS: Array<{
    type: 'linear'
    x: number
    y: number
    x2: number
    y2: number
    colorStops: Array<{ offset: number; color: string }>
  }> = [
    ['#378add', '#5ba8f0'],
    ['#06b6d4', '#22d3ee'],
    ['#10b981', '#34d399'],
    ['#f59e0b', '#fbbf24'],
    ['#8b5cf6', '#a78bfa'],
    ['#6b7280', '#9ca3af']
  ].map(([c1, c2]) => ({
    type: 'linear' as const,
    x: 0,
    y: 0,
    x2: 1,
    y2: 1,
    colorStops: [
      { offset: 0, color: c1 },
      { offset: 1, color: c2 }
    ]
  }))

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  async function fetchData() {
    try {
      const res = await macroApi.get<{ data?: Array<Record<string, unknown>> }>('', {
        factor_name: '中国牛肉进口',
        limit: '12',
        order: 'asc'
      })
      const records = res?.data || []
      if (records.length > 0) {
        renderLine(records)
      } else {
        renderLine([])
      }
    } catch {
      renderLine([])
    }
    renderPie()
  }

  function renderPie() {
    if (!pieRef.value) return
    if (!pieChart) pieChart = echarts.init(pieRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const primaryColor = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const borderColor = getCssVar('--default-box-color', isDark ? '#1d1e1f' : '#fff')
    const tooltipBorder = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')

    const total = DEFAULT_PIE.reduce((sum, item) => sum + item.value, 0)

    pieChart.setOption({
      title: {
        text: String(total),
        subtext: '总进口量',
        left: 'center',
        top: 'center',
        textStyle: { fontSize: 22, fontWeight: 'bold', color: primaryColor },
        subtextStyle: { fontSize: 11, color: textColor },
        itemGap: 2
      },
      tooltip: {
        trigger: 'item',
        backgroundColor: tooltipBg,
        borderColor: tooltipBorder,
        textStyle: { color: primaryColor, fontSize: 12 },
        formatter: '{b}: {c} ({d}%)'
      },
      series: [
        {
          type: 'pie',
          radius: ['45%', '70%'],
          center: ['50%', '50%'],
          data: DEFAULT_PIE,
          label: {
            color: textColor,
            fontSize: 10,
            formatter: '{b}\n{d}%'
          },
          labelLine: { length: 8, length2: 8 },
          itemStyle: { borderColor, borderWidth: 2 },
          color: PIE_GRADIENTS
        }
      ]
    })
  }

  function renderLine(records: Array<Record<string, unknown>>) {
    if (!lineRef.value) return
    if (!lineChart) lineChart = echarts.init(lineRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const xData = records.map((r) => String(r['date' as keyof typeof r] || '').slice(0, 7))
    const yData = records.map((r) => Number(r['metric_value' as keyof typeof r] || 0))

    lineChart.setOption({
      tooltip: {
        trigger: 'axis',
        backgroundColor: tooltipBg,
        borderColor: gridColor,
        textStyle: { color: tooltipText, fontSize: 12 },
        formatter: (params: { name: string; marker: string; value: number }[]) => {
          const p = params[0]
          return `${p.name}<br/>${p.marker} 进口量: ${Number(p.value).toFixed(1)} 万吨`
        }
      },
      legend: {
        data: ['进口量'],
        bottom: 0,
        textStyle: { color: textColor, fontSize: 10 },
        itemWidth: 12,
        itemHeight: 8
      },
      grid: { left: 36, right: 8, top: 12, bottom: 32 },
      xAxis: {
        type: 'category',
        data: xData,
        boundaryGap: false,
        axisLine: { lineStyle: { color: gridColor } },
        axisLabel: { color: textColor, fontSize: 10, rotate: 30 }
      },
      yAxis: {
        type: 'value',
        axisLine: { show: false },
        splitLine: { lineStyle: { color: gridColor, type: 'dashed' } },
        axisLabel: { color: textColor, fontSize: 10 }
      },
      series: [
        {
          name: '进口量',
          type: 'line',
          data: yData,
          smooth: true,
          symbol: 'circle',
          symbolSize: 5,
          showSymbol: false,
          lineStyle: { width: 2, color: '#378add' },
          itemStyle: { color: '#378add' },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(55, 138, 221, 0.35)' },
                { offset: 0.5, color: 'rgba(55, 138, 221, 0.12)' },
                { offset: 1, color: 'rgba(55, 138, 221, 0)' }
              ]
            }
          },
          emphasis: { focus: 'series' }
        }
      ]
    })
  }

  function goToImport() {
    router.push({ path: '/market-analysis/macro-analysis', query: { tab: 'beef-import' } })
  }

  function handleResize() {
    pieChart?.resize()
    lineChart?.resize()
  }

  onMounted(() => {
    fetchData()
    window.addEventListener('resize', handleResize)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize)
    pieChart?.dispose()
    lineChart?.dispose()
    pieChart = null
    lineChart = null
  })
</script>

<style lang="scss" scoped>
  .china-import-card {
    display: flex;
    flex-direction: column;
    gap: 8px;

    &__content {
      flex: 1;
      display: flex;
      gap: 8px;
      min-height: 180px;
    }

    &__pie {
      flex: 1;
      min-width: 0;
    }

    &__line {
      flex: 1.2;
      min-width: 0;
    }
  }
</style>
