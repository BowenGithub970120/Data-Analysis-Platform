<!--
  GlobalDryBulkSection — 全球干散货运价（S1）

  数据源: data.series 按 source 筛选 → BDI / BDTI / CDFI 三组
  图表布局:
    - 图1: BDI系列折线图（BDI/BPI/BCI/BHSI/BSI，5条线）
    - 图2: BDTI油轮运价指数（BDTI/BCTI，2条线）
    - 图3: CDFI进口干散货综合指数（CDFI综合+各船型，5-8条线）
-->
<template>
  <ChainSection
    chain="trade-flow"
    title="全球干散货运价"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 图表1: BDI 系列 -->
    <ChartTableCard
      v-if="bdiOption"
      title="BDI 波罗的海干散货指数"
      :option="bdiOption"
      :meta="{
        frequency: '日度',
        source: 'BDI',
        unit: '指数',
        updateFrequency: '每周五（波罗的海交易所）'
      }"
      height="380px"
    />

    <!-- 图表2: BDTI 油轮运价 -->
    <ChartTableCard
      v-if="bdtiOption"
      title="BDTI 油轮运价指数"
      :option="bdtiOption"
      :meta="{
        frequency: '日度',
        source: 'BDTI',
        unit: '指数',
        updateFrequency: '每周五（波罗的海交易所）'
      }"
      height="380px"
    />

    <!-- 图表3: CDFI 进口干散货综合 -->
    <ChartTableCard
      v-if="cdfiOption"
      title="CDFI 进口干散货运价指数"
      :option="cdfiOption"
      :meta="{
        frequency: '日度',
        source: 'CDFI',
        unit: '指数',
        updateFrequency: '每周五（波罗的海交易所）'
      }"
      height="380px"
    />

    <!-- 空数据占位 -->
    <div v-if="!hasAnyData" class="section-empty">
      <span>暂无全球干散货数据</span>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'GlobalDryBulkSection' })

  import { computed } from 'vue'
  import type { ShippingSectionData, ShippingPriceSeries } from '@/types/shipping'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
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

  // ── BDI 组 ──
  const bdiSeries = computed(() => filterBySource('BDI'))

  const bdiOption = computed(() => {
    const ss = toPriceSeries(bdiSeries.value)
    return ss.length > 0
      ? buildMultiLineChart(ss, 'BDI 系列指数', { frequency: '日度', source: 'BDI', unit: '指数' })
      : null
  })

  // ── BDTI 组 ──
  const bdtiSeries = computed(() => filterBySource('BDTI'))

  const bdtiOption = computed(() => {
    const ss = toPriceSeries(bdtiSeries.value)
    return ss.length > 0
      ? buildMultiLineChart(ss, 'BDTI 油轮运价指数', {
          frequency: '日度',
          source: 'BDTI',
          unit: '指数'
        })
      : null
  })

  // ── CDFI 组 ──
  const cdfiSeries = computed(() => filterBySource('CDFI'))

  const cdfiOption = computed(() => {
    const ss = toPriceSeries(cdfiSeries.value)
    return ss.length > 0
      ? buildMultiLineChart(ss, 'CDFI 进口干散货运价指数', {
          frequency: '日度',
          source: 'CDFI',
          unit: '指数'
        })
      : null
  })

  // ── 计数 ──
  const hasAnyData = computed(() => bdiOption.value || bdtiOption.value || cdfiOption.value)

  const chartCount = computed(() => {
    let n = 0
    if (bdiOption.value) n++
    if (bdtiOption.value) n++
    if (cdfiOption.value) n++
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
