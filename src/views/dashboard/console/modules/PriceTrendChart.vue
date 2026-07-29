<template>
  <div
    class="price-trend-card console-card console-card--clickable"
    @click="goToCattle"
  >
    <div class="console-card__header">
      <span class="console-card__title">活牛价格走势</span>
      <span class="console-card__desc">巴西 · 阿根廷 · 美国 · 澳洲</span>
    </div>
    <div ref="chartRef" class="price-trend-card__chart" />
    <div v-if="!hasData" class="price-trend-card__empty">
      <span>暂无数据</span>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'PriceTrendChart' })

  import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  const hasData = ref(false)
  let chart: echarts.ECharts | null = null

  const macroApi = createRawApi('/api/v1/market-data/macro')

  const COUNTRY_FACTORS: { country: string; label: string; color: string }[] = [
    { country: '巴西', label: '巴西', color: '#378add' },
    { country: '阿根廷', label: '阿根廷', color: '#10b981' },
    { country: '美国', label: '美国', color: '#f59e0b' },
    { country: '澳洲', label: '澳洲', color: '#8b5cf6' },
  ]

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  async function fetchData() {
    try {
      const allData: Record<string, Array<[string, number]>> = {}
      for (const { country, label } of COUNTRY_FACTORS) {
        const res = await macroApi.get<{ data?: Array<Record<string, unknown>> }>('', {
          factor_name: country + '活牛',
          limit: '60',
          order: 'asc',
        })
        const records = res?.data || []
        if (records.length > 0) {
          allData[label] = records.map((r) => [
            String(r.date || ''),
            Number(r.metric_value || 0),
          ])
          hasData.value = true
        }
      }
      renderChart(allData)
    } catch {
      // 降级
    }
  }

  function renderChart(allData: Record<string, Array<[string, number]>>) {
    if (!chartRef.value || Object.keys(allData).length === 0) return

    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = getCssVar('--text-muted', isDark ? '#a3a6ad' : '#909399')
    const gridColor = getCssVar('--default-border', isDark ? '#3a3a3c' : '#e4e7ed')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    const series = COUNTRY_FACTORS.filter((c) => allData[c.label]?.length > 0).map((c) => ({
      name: c.label,
      type: 'line' as const,
      data: allData[c.label],
      smooth: true,
      symbol: 'circle',
      symbolSize: 4,
      showSymbol: false,
      lineStyle: { width: 2, color: c.color },
      itemStyle: { color: c.color },
    }))

    chart.setOption(
      {
        tooltip: {
          trigger: 'axis',
          backgroundColor: tooltipBg,
          borderColor: gridColor,
          textStyle: { color: tooltipText, fontSize: 12 },
        },
        legend: {
          bottom: 0,
          textStyle: { color: textColor, fontSize: 11 },
          itemWidth: 12,
          itemHeight: 8,
        },
        grid: { left: 40, right: 12, top: 12, bottom: 36 },
        xAxis: {
          type: 'time',
          axisLine: { lineStyle: { color: gridColor } },
          axisLabel: { color: textColor, fontSize: 11 },
        },
        yAxis: {
          type: 'value',
          scale: true,
          axisLine: { show: false },
          splitLine: { lineStyle: { color: gridColor, type: 'dashed' } },
          axisLabel: { color: textColor, fontSize: 11 },
        },
        series,
      },
      true
    )
  }

  function goToCattle() {
    router.push({ path: '/market-analysis/cattle-global', query: { tab: 'brazil' } })
  }

  function handleResize() {
    chart?.resize()
  }

  onMounted(() => {
    fetchData()
    window.addEventListener('resize', handleResize)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize)
    chart?.dispose()
    chart = null
  })

  watch(hasData, () => {
    if (hasData.value && chartRef.value) {
      setTimeout(() => chart?.resize(), 100)
    }
  })
</script>

<style lang="scss" scoped>
  .price-trend-card {
    display: flex;
    flex-direction: column;
    gap: 8px;

    &__chart {
      flex: 1;
      min-height: 200px;
      width: 100%;
    }

    &__empty {
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      font-size: 13px;
      color: var(--text-muted);
    }
  }
</style>
