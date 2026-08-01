<!--
  OtherRoutesSection — 其他航线运价（S4）

  数据源: data.series 按 source 筛选 → CICFI(剩余航线) / TCI / FDI
  图表布局:
    - 图1: CICFI其他航线（澳新/日韩/东南亚/南非/南美/东西非/波红，7-8条线）
    - 图2: TCI北方集装箱指数（多系列，按需分组）
    - 图3: FDI远洋干散货（综合+分船型，5-8条线）
-->
<template>
  <ChainSection
    chain="trade-flow"
    title="其他航线运价"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 图表1: CICFI 其他航线 -->
    <ChartTableCard
      v-if="cicfiOption"
      title="CICFI 其他航线"
      :option="cicfiOption"
      :meta="{
        frequency: '日度',
        source: 'CICFI',
        unit: '指数',
        updateFrequency: '每周（Signal Ocean）'
      }"
      height="400px"
    />

    <!-- 图表2: TCI 北方集装箱指数 -->
    <ChartTableCard
      v-if="tciOption"
      title="TCI 北方集装箱运价指数"
      :option="tciOption"
      :meta="{
        frequency: '日度',
        source: 'TCI',
        unit: '指数',
        updateFrequency: '每周（Signal Ocean）'
      }"
      height="400px"
    />

    <!-- 图表3: FDI 远洋干散货 -->
    <ChartTableCard
      v-if="fdiOption"
      title="FDI 远洋干散货运价指数"
      :option="fdiOption"
      :meta="{
        frequency: '日度',
        source: 'FDI',
        unit: '指数',
        updateFrequency: '每周（Signal Ocean）'
      }"
      height="400px"
    />

    <!-- 空数据占位 -->
    <div v-if="!hasAnyData" class="section-empty">
      <span>暂无其他航线数据</span>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'OtherRoutesSection' })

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

  // ── CICFI 其他航线 ──
  const cicfiSeries = computed(() => filterBySource('CICFI'))

  const cicfiOption = computed(() => {
    const ss = toPriceSeries(cicfiSeries.value)
    return ss.length > 0
      ? buildMultiLineChart(ss, 'CICFI 其他航线', {
          frequency: '日度',
          source: 'CICFI',
          unit: '指数'
        })
      : null
  })

  // ── TCI 组 ──
  const tciSeries = computed(() => filterBySource('TCI'))

  const tciOption = computed(() => {
    const ss = toPriceSeries(tciSeries.value)
    return ss.length > 0
      ? buildMultiLineChart(ss, 'TCI 北方集装箱运价指数', {
          frequency: '日度',
          source: 'TCI',
          unit: '指数'
        })
      : null
  })

  // ── FDI 组 ──
  const fdiSeries = computed(() => filterBySource('FDI'))

  const fdiOption = computed(() => {
    const ss = toPriceSeries(fdiSeries.value)
    return ss.length > 0
      ? buildMultiLineChart(ss, 'FDI 远洋干散货运价指数', {
          frequency: '日度',
          source: 'FDI',
          unit: '指数'
        })
      : null
  })

  // ── 计数 ──
  const hasAnyData = computed(() => cicfiOption.value || tciOption.value || fdiOption.value)

  const chartCount = computed(() => {
    let n = 0
    if (cicfiOption.value) n++
    if (tciOption.value) n++
    if (fdiOption.value) n++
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
