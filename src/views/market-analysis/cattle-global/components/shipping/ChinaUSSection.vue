<!--
  ChinaUSSection — 中-美航线运价（S3）

  数据源: data.series 按 source 筛选 → CICFI / FBX / SPOT（美线）
  图表布局:
    - 图1: CICFI美西+美东折线图（2条线）
    - 图2: FBX中美航线折线图（2-3条线）
    - 图3: 即期运价美线（上海→洛杉矶/纽约，2条线）
-->
<template>
  <ChainSection
    chain="trade-flow"
    title="中-美航线运价"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 图表1: CICFI 美线 -->
    <ChartTableCard
      v-if="cicfiOption"
      title="CICFI 中国进口集装箱运价（美西/美东）"
      :option="cicfiOption"
      :meta="{
        frequency: '日度',
        source: 'CICFI',
        unit: '指数',
        updateFrequency: '每周五（上海航交所）'
      }"
      height="380px"
    />

    <!-- 图表2: FBX 中美 -->
    <ChartTableCard
      v-if="fbxOption"
      title="FBX 中美航线运价"
      :option="fbxOption"
      :meta="{
        frequency: '日度',
        source: 'FBX',
        unit: 'USD',
        updateFrequency: '每周五（上海航交所）'
      }"
      height="380px"
    />

    <!-- 图表3: 即期运价美线 -->
    <ChartTableCard
      v-if="spotOption"
      title="即期运价 — 美线"
      :option="spotOption"
      :meta="{
        frequency: '日度',
        source: 'SPOT',
        unit: 'USD',
        updateFrequency: '每周五（上海航交所）'
      }"
      height="380px"
    />

    <!-- 空数据占位 -->
    <div v-if="!hasAnyData" class="section-empty">
      <span>暂无中-美航线数据</span>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ChinaUSSection' })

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

  // ── CICFI 美线 ──
  const cicfiSeries = computed(() => filterBySource('CICFI'))

  const cicfiOption = computed(() => {
    const ss = toPriceSeries(cicfiSeries.value)
    return ss.length > 0
      ? buildMultiLineChart(ss, 'CICFI 美线', { frequency: '日度', source: 'CICFI', unit: '指数' })
      : null
  })

  // ── FBX 美线 ──
  const fbxSeries = computed(() => filterBySource('FBX'))

  const fbxOption = computed(() => {
    const ss = toPriceSeries(fbxSeries.value)
    return ss.length > 0
      ? buildMultiLineChart(ss, 'FBX 中美航线', { frequency: '日度', source: 'FBX', unit: 'USD' })
      : null
  })

  // ── SPOT 即期运价美线 ──
  const spotSeries = computed(() => filterBySource('SPOT'))
  const spotOption = computed(() => {
    const ss = toPriceSeries(spotSeries.value)
    return ss.length > 0
      ? buildMultiLineChart(ss, '即期运价 — 美线', {
          frequency: '日度',
          source: 'SPOT',
          unit: 'USD'
        })
      : null
  })

  // ── 计数 ──
  const hasAnyData = computed(() => cicfiOption.value || fbxOption.value || spotOption.value)

  const chartCount = computed(() => {
    let n = 0
    if (cicfiOption.value) n++
    if (fbxOption.value) n++
    if (spotOption.value) n++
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
