<!--
  AgridataDairySection — EU 奶制品价格段 (D2)

  展示欧盟成员国奶制品价格数据，自取数据（不依赖 store/aggregator）：
    - 图表1：奶制品价格折线图 — 按 product_name 分组，多条折线
    - 图表2：原料奶价格折线图 — 按 country 分组

  数据源：GET /agridata/dairy-prices + /agridata/raw-milk-prices
  三态：loading / error / empty
-->
<template>
  <ChainSection
    chain="beef-price"
    title="EU 奶制品价格（Agridata 周度）"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 加载中 -->
    <template v-if="loading">
      <div class="ads-skeleton"><el-skeleton :rows="4" animated /></div>
      <div class="ads-skeleton"><el-skeleton :rows="4" animated /></div>
    </template>

    <!-- 加载出错 -->
    <div v-else-if="error" class="ads-error">
      <el-empty description="Agridata 奶制品价格数据加载失败">
        <el-button type="primary" @click="fetchData">重试</el-button>
      </el-empty>
    </div>

    <!-- 数据为空 -->
    <div v-else-if="isEmpty" class="ads-empty">
      <el-empty description="Agridata 奶制品价格暂无数据" />
    </div>

    <!-- 数据内容 -->
    <template v-else>
      <ChartTableCard
        v-if="dairyPriceOption"
        title="EU 奶制品价格"
        :meta="dairyMeta"
        :option="dairyPriceOption"
        height="360px"
      />
      <ChartTableCard
        v-if="rawMilkPriceOption"
        title="EU 原料奶价格"
        :meta="rawMilkMeta"
        :option="rawMilkPriceOption"
        height="360px"
      />
    </template>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'AgridataDairySection' })

  import { ref, computed, onMounted } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { AgridataDairyPrice, AgridataRawMilkPrice } from '@/types/agridata-eu'
  import { getDairyPricesAll, getRawMilkPricesAll } from '@/api/market/agridata-eu'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

  const props = defineProps<{
    open: boolean
    countryId?: string
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  const loading = ref(false)
  const error = ref<string | null>(null)
  const dairyPrices = ref<AgridataDairyPrice[]>([])
  const rawMilkPrices = ref<AgridataRawMilkPrice[]>([])

  async function fetchData(): Promise<void> {
    if (props.countryId !== 'europe') return

    loading.value = true
    error.value = null
    dairyPrices.value = []
    rawMilkPrices.value = []

    try {
      const [dairy, rawMilk] = await Promise.all([
        getDairyPricesAll(/* maxPages */ 4),
        getRawMilkPricesAll(/* maxPages */ 4)
      ])
      dairyPrices.value = dairy
      rawMilkPrices.value = rawMilk
    } catch (e: any) {
      error.value = e?.message ?? 'Agridata 奶制品数据加载失败'
    } finally {
      loading.value = false
    }
  }

  const isEmpty = computed(
    () =>
      !loading.value &&
      !error.value &&
      dairyPrices.value.length === 0 &&
      rawMilkPrices.value.length === 0
  )

  // ── 图表 1：奶制品价格折线图 ──

  const dairyMeta = { frequency: '周度', source: 'Agridata EU', unit: '€/100Kg' }

  const dairyPriceOption = computed<EChartsCoreOption | null>(() => {
    if (dairyPrices.value.length === 0) return null

    // 按 product_name 分组
    const groupMap = new Map<string, Map<string, number>>()
    const allDatesSet = new Set<string>()

    for (const row of dairyPrices.value) {
      const pn = row.product_name || 'Unknown'
      const date = row.report_date || row.begin_date || ''
      if (!date) continue
      allDatesSet.add(date)
      if (!groupMap.has(pn)) groupMap.set(pn, new Map())
      groupMap.get(pn)!.set(date, row.price_eur_per_100kg ?? row.price ?? 0)
    }

    const allDates = Array.from(allDatesSet).sort()
    const colors = [
      '#5470c6',
      '#91cc75',
      '#fac858',
      '#ee6666',
      '#73c0de',
      '#3ba272',
      '#fc8452',
      '#9a60b4'
    ]

    const series = Array.from(groupMap.entries()).map(([name, dateMap], idx) => ({
      name,
      type: 'line' as const,
      data: allDates.map((d) => dateMap.get(d) ?? null),
      smooth: true,
      symbol: 'none',
      connectNulls: true,
      lineStyle: { width: 2, color: colors[idx % colors.length] }
    }))

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          let html = `<div style="font-weight:bold;margin-bottom:4px">${formatTooltipDate(items[0].axisValue)}</div>`
          for (const p of items) {
            if (p.value == null) continue
            html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>€${Number(p.value).toFixed(2)}</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 34,
        type: 'plain',
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: { left: 48, right: 24, top: 48, bottom: 68 },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          rotate: allDates.length > 30 ? 45 : 0,
          formatter: (v: string) => formatXAxisDate(v, allDates)
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '€/100Kg',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 4, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series
    } as EChartsCoreOption
  })

  // ── 图表 2：原料奶价格折线图 ──

  const rawMilkMeta = { frequency: '周度', source: 'Agridata EU', unit: '€/100Kg' }

  const rawMilkPriceOption = computed<EChartsCoreOption | null>(() => {
    if (rawMilkPrices.value.length === 0) return null

    // 按 country 分组
    const groupMap = new Map<string, Map<string, number>>()
    const allDatesSet = new Set<string>()

    for (const row of rawMilkPrices.value) {
      const country = row.country || row.member_state_code || 'Unknown'
      const date = row.report_date || row.begin_date || ''
      if (!date) continue
      allDatesSet.add(date)
      if (!groupMap.has(country)) groupMap.set(country, new Map())
      groupMap.get(country)!.set(date, row.price_eur_per_100kg ?? row.price ?? 0)
    }

    const allDates = Array.from(allDatesSet).sort()
    const colors = [
      '#5470c6',
      '#91cc75',
      '#fac858',
      '#ee6666',
      '#73c0de',
      '#3ba272',
      '#fc8452',
      '#9a60b4'
    ]

    const series = Array.from(groupMap.entries()).map(([name, dateMap], idx) => ({
      name,
      type: 'line' as const,
      data: allDates.map((d) => dateMap.get(d) ?? null),
      smooth: true,
      symbol: 'none',
      connectNulls: true,
      lineStyle: { width: 2, color: colors[idx % colors.length] }
    }))

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          let html = `<div style="font-weight:bold;margin-bottom:4px">${formatTooltipDate(items[0].axisValue)}</div>`
          for (const p of items) {
            if (p.value == null) continue
            html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>€${Number(p.value).toFixed(2)}</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 34,
        type: 'plain',
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: { left: 48, right: 24, top: 48, bottom: 68 },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          rotate: allDates.length > 30 ? 45 : 0,
          formatter: (v: string) => formatXAxisDate(v, allDates)
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '€/100Kg',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 4, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series
    } as EChartsCoreOption
  })

  const chartCount = computed(() => {
    let n = 0
    if (dairyPriceOption.value) n++
    if (rawMilkPriceOption.value) n++
    return n
  })

  onMounted(() => {
    fetchData()
  })
</script>

<style scoped lang="scss">
  .ads-skeleton {
    padding: 16px;
    background: var(--default-box-color);
    border-radius: 8px;
  }

  .ads-error,
  .ads-empty {
    display: flex;
    grid-column: 1 / -1;
    align-items: center;
    justify-content: center;
    min-height: 300px;
    padding: 24px;
  }
</style>
