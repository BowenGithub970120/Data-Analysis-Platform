<!--
  ChinaEuropeSection — 中-欧航线运价（S2）

  数据源: data.series 按 source 筛选 → CICFI / SCFI / SPOT
          data.scfisFutures → SCFIS 蜡烛图
  图表布局:
    - 图1: CICFI欧洲+地中海折线图（2-3条线）
    - 图2: SCFI综合指数折线图
    - 图3: 即期运价欧线（上海→鹿特丹/热那亚等，3-5条线）
    - 图4: SCFIS欧线期货蜡烛图（ScfisCandlestickChart 子组件）
-->
<template>
  <ChainSection
    chain="trade-flow"
    title="中-欧航线运价"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 图表1: CICFI 欧洲航线 -->
    <ChartTableCard
      v-if="cicfiOption"
      title="CICFI 中国进口集装箱运价（欧洲/地中海）"
      :option="cicfiOption"
      :meta="{
        frequency: '日度',
        source: 'CICFI',
        unit: '指数',
        updateFrequency: '每周五（上海航交所）'
      }"
      height="380px"
    />

    <!-- 图表2: SCFI 综合指数 -->
    <ChartTableCard
      v-if="scfiOption"
      title="SCFI 上海出口集装箱运价"
      :option="scfiOption"
      :meta="{
        frequency: '日度',
        source: 'SCFI',
        unit: '指数',
        updateFrequency: '每周五（上海航交所）'
      }"
      height="380px"
    />

    <!-- 图表3: 即期运价欧线 -->
    <ChartTableCard
      v-if="spotOption"
      title="即期运价 — 欧线"
      :option="spotOption"
      :meta="{
        frequency: '日度',
        source: 'SPOT',
        unit: 'USD',
        updateFrequency: '每周五（上海航交所）'
      }"
      height="380px"
    />

    <!-- 图表4: SCFIS 期货蜡烛图 -->
    <ScfisCandlestickChart v-if="scfisFutures.length > 0" :futures="scfisFutures" />

    <!-- 空数据占位 -->
    <div v-if="!hasAnyData" class="section-empty">
      <span>暂无中-欧航线数据</span>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ChinaEuropeSection' })

  import { computed } from 'vue'
  import type {
    ShippingSectionData,
    ShippingPriceSeries,
    ScfisFuturesPoint
  } from '@/types/shipping'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import ScfisCandlestickChart from './ScfisCandlestickChart.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
  import type { PriceSeries } from '@/types/cattle-global'

  const props = defineProps<{
    data: ShippingSectionData
    open: boolean
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 辅助: 按 source 筛选 series ──
  function filterBySource(source: string): ShippingPriceSeries[] {
    return (props.data?.series ?? []).filter((s) => s.source.toUpperCase() === source.toUpperCase())
  }

  /** ShippingPriceSeries → PriceSeries（适配 buildMultiLineChart） */
  function toPriceSeries(ss: ShippingPriceSeries[]): PriceSeries[] {
    return ss.map((s) => ({
      name: s.name,
      data: s.data.map((d) => ({ date: d.date, value: d.value })),
      unit: s.unit
    }))
  }

  // ── CICFI 组 ──
  const cicfiSeries = computed(() => filterBySource('CICFI'))

  const cicfiOption = computed(() => {
    const ss = toPriceSeries(cicfiSeries.value)
    return ss.length > 0
      ? buildMultiLineChart(ss, 'CICFI 欧洲航线', {
          frequency: '日度',
          source: 'CICFI',
          unit: '指数'
        })
      : null
  })

  // ── SCFI 组 ──
  const scfiSeries = computed(() => filterBySource('SCFI'))

  const scfiOption = computed(() => {
    const ss = toPriceSeries(scfiSeries.value)
    return ss.length > 0
      ? buildMultiLineChart(ss, 'SCFI 上海出口集装箱运价', {
          frequency: '日度',
          source: 'SCFI',
          unit: '指数'
        })
      : null
  })

  // ── SPOT 即期运价 ──
  const spotSeries = computed(() => filterBySource('SPOT'))
  const spotOption = computed(() => {
    const ss = toPriceSeries(spotSeries.value)
    return ss.length > 0
      ? buildMultiLineChart(ss, '即期运价 — 欧线', {
          frequency: '日度',
          source: 'SPOT',
          unit: 'USD'
        })
      : null
  })

  // ── SCFIS 期货（保留：用于 ScfisCandlestickChart 蜡烛图） ──
  const scfisFutures = computed<ScfisFuturesPoint[]>(() => {
    return props.data?.scfisFutures ?? []
  })

  // ── 计数 ──
  const hasAnyData = computed(
    () => cicfiOption.value || scfiOption.value || spotOption.value || scfisFutures.value.length > 0
  )

  const chartCount = computed(() => {
    let n = 0
    if (cicfiOption.value) n++
    if (scfiOption.value) n++
    if (spotOption.value) n++
    if (scfisFutures.value.length > 0) n++
    return n
  })
</script>

<style scoped lang="scss">
  .section-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 120px;
    font-size: 14px;
    color: var(--text-muted, #909399);
  }
</style>
