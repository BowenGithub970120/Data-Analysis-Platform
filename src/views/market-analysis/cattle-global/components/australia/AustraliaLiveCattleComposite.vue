<!--
  AustraliaLiveCattleComposite — S2 养殖（通用 + MLA）

  合并：CountryUpstreamSection 的国际价格趋势子图 + AustraliaLiveCattlePricesSection 的 MLA 子图
  在一个 ChainSection 下按顺序放置。
-->
<template>
  <ChainSection
    chain="live-cattle"
    title="S2 养殖"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <div style="display: contents">
      <!-- 通用部分：国际价格趋势（CountryUpstreamSection 中 Australia 可见的图） -->
      <ChartTableCard
        v-if="hasPriceTrend"
        title="国际价格趋势（牛肉指数）"
        :option="priceTrendOption"
        :meta="priceTrendMeta"
        height="360px"
      />

      <!-- ABS/FAO 数据：存栏按畜种分类（堆叠柱状图） -->
      <ChartTableCard
        v-if="inventoryByCategoryOption"
        title="存栏按畜种分类"
        :option="inventoryByCategoryOption"
        :meta="INVENTORY_CATEGORY_META"
        height="360px"
      />

      <!-- ABS/FAO 数据：存栏按州分布（堆叠柱状图） -->
      <ChartTableCard
        v-if="inventoryByCountryOption"
        title="存栏按州分布"
        :option="inventoryByCountryOption"
        :meta="INVENTORY_COUNTRY_META"
        height="360px"
      />

      <!-- MLA 部分：核心现货指标 -->
      <AustraliaLiveCattlePricesSection v-if="mlaData" :data="mlaData" />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaLiveCattleComposite' })

  import { computed } from 'vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import AustraliaLiveCattlePricesSection from './AustraliaLiveCattlePricesSection.vue'
  import { buildAreaChart, buildStackedBarChart } from '@/utils/cattle-global/echarts-builder'
  import type { ProductionStackItem } from '@/types/cattle-global'
  import { MIDSTREAM_LABELS } from '@/utils/cattle-global/midstream-labels'
  import { ABS_STATE_FULL_LABELS } from '@/utils/cattle-global/australia-labels'

  const props = defineProps<{
    data: CountryAggregatedData & { mlaData?: AustraliaDashboardData | null }
    countryId: string
    loading?: boolean
    open: boolean
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 通用部分：国际价格趋势（来自 CountryUpstreamSection 逻辑）──
  const hasPriceTrend = computed(() => (props.data?.overview?.priceTrend?.length ?? 0) > 0)
  const priceTrendMeta = computed(
    () =>
      props.data?.overview?.priceTrendMeta || {
        frequency: '年度',
        source: 'FAO',
        unit: 'USD/吨',
        updateFrequency: '每月15号左右'
      }
  )
  const priceTrendOption = computed(() =>
    buildAreaChart(props.data?.overview?.priceTrend || [], '国际价格趋势')
  )

  // ── ABS/FAO 数据：存栏按畜种分类（堆叠柱状图）──
  const INVENTORY_CATEGORY_META = {
    frequency: '年度',
    source: 'ABS/FAO',
    unit: '头',
    updateFrequency: '每年（FAO 发布后）'
  }
  const inventoryByCategoryOption = computed(() => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
    const rows = props.data?.midstream?.inventoryByCategory as any[] | undefined
    if (!rows?.length) return null
    const stacked = buildProductionStack(rows, 'category', (k) => MIDSTREAM_LABELS[k] || k)
    return buildStackedBarChart(stacked, INVENTORY_CATEGORY_META)
  })

  // ── ABS/FAO 数据：存栏按州分布（堆叠柱状图）──
  const INVENTORY_COUNTRY_META = {
    frequency: '年度',
    source: 'ABS/FAO',
    unit: '头',
    updateFrequency: '每年（FAO 发布后）'
  }
  const inventoryByCountryOption = computed(() => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
    const rows = props.data?.midstream?.inventoryByCountry as any[] | undefined
    if (!rows?.length) return null
    const stacked = buildProductionStack(rows, 'geo', (k) => ABS_STATE_FULL_LABELS[k] || k)
    return buildStackedBarChart(stacked, INVENTORY_COUNTRY_META)
  })

  // ── MLA 数据 ──
  const mlaData = computed<AustraliaDashboardData | null>(() => props.data?.mlaData ?? null)

  // ── 图表计数 ──
  const chartCount = computed(() => {
    let n = 0
    if (hasPriceTrend.value) n++
    if (inventoryByCategoryOption.value) n++
    if (inventoryByCountryOption.value) n++
    if (mlaData.value) n += 2 // AustraliaLiveCattlePricesSection 有 2 张图
    return n
  })

  // ── 辅助函数：{date, <key>, head/value}[] → ProductionStackItem[] ──
  function buildProductionStack(
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    rows: { date: string; [key: string]: any }[],
    keyField: string,
    translate?: (k: string) => string
  ): ProductionStackItem[] {
    const map = new Map<string, Record<string, number>>()
    for (const r of rows) {
      const d = String(r.date || '')
      const rawKey = String(r[keyField] || r.category || r.geo || 'Unknown')
      const k = translate ? translate(rawKey) : rawKey
      const v = Number(r.head ?? r.value) || 0
      if (!map.has(d)) map.set(d, {})
      map.get(d)![k] = (map.get(d)![k] || 0) + v
    }
    return [...map.entries()].map(([date, categories]) => ({ date, categories }))
  }
</script>
