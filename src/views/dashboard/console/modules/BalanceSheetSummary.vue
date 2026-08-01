<template>
  <div class="balance-card console-card console-card--clickable" @click="goToGlobal">
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度'
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: { countries?: Array<Record<string, unknown>> }
      }>('/balance-sheet/countries')
      const allData = Array.isArray(res?.data?.countries) ? res.data.countries : []
      const latestYear =
        allData.length > 0 ? String(allData[0]['year' as keyof (typeof allData)[0]] || '') : ''

      const filtered = allData.filter(
        (r) =>
          TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
          String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = isDark ? '#a3a6ad' : '#909399'
    const gridColor = isDark ? '#3a3a3c' : '#e4e7ed'

    const categories = data.map(
      (r) =>
        COUNTRY_LABELS[String(r['country' as keyof typeof r])] ||
        String(r['country' as keyof typeof r])
    )
    const metrics = [
      { key: 'production', label: '产量', color: '#3C2ECA' },
      { key: 'consumption', label: '消费', color: '#A9AEFF' },
      { key: 'exports', label: '出口', color: '#6F6FFF' },
      { key: 'imports', label: '进口', color: '#22A5F7' }
    ]

    const series = metrics.map((m) => ({
      name: m.label,
      type: 'bar' as const,
      data: data.map((r) => Number(r[m.key as keyof typeof r] || 0) / 1_000_000),
      itemStyle: { color: m.color, borderRadius: [2, 2, 0, 0] },
      barMaxWidth: 16
    }))

    chart.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: {
        bottom: 0,
        textStyle: { color: textColor, fontSize: 11 },
        itemWidth: 12,
        itemHeight: 8
      },
      grid: { left: 40, right: 16, top: 16, bottom: 36 },
      xAxis: {
        type: 'category',
        data: categories,
        axisLine: { lineStyle: { color: gridColor } },
        axisLabel: { color: textColor, fontSize: 11, rotate: 15 }
      },
      yAxis: {
        type: 'value',
        axisLine: { show: false },
        splitLine: { lineStyle: { color: gridColor, type: 'dashed' } },
        axisLabel: { color: textColor, fontSize: 11 }
      },
      series
    })
  }

  function goToGlobal() {
    router.push({ path: '/market-analysis/cattle-global', query: { tab: 'global' } })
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
</script>

<style lang="scss" scoped>
  .balance-card {
    display: flex;
    flex-direction: column;
    gap: 8px;

    &__chart {
      flex: 1;
      width: 100%;
      min-height: 180px;
    }
  }
</style>
