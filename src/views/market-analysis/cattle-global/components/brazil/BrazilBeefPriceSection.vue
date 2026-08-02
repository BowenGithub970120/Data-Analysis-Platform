<!--
  BrazilBeefPriceSection — 巴西下游牛肉价格与消费段
  从 BrazilUpstream 移入：A1(FAO牛肉生产者价格)/A2(FAO牛肉PPI)
  从 BrazilDownstream 移入：D5(IPEA牛肉/活牛价比)
-->
<template>
  <ChainSection
    chain="beef-price"
    title="S4 消费"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- A1：FAO 牛肉产业生产者价格 (美元/吨) -->
    <ChartTableCard
      v-if="faoPriceUsdOption"
      title="牛肉生产者价格"
      :meta="{
        frequency: '年度',
        source: 'FAO',
        unit: '美元/吨',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="faoPriceUsdOption"
      height="360px"
    />
    <!-- A2：FAO 牛肉 PPI -->
    <ChartTableCard
      v-if="faoPricePpiOption"
      title="牛肉生产者价格指数 (PPI)"
      :meta="{
        frequency: '年度',
        source: 'FAO',
        unit: '指数 (2014-2016=100)',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="faoPricePpiOption"
      height="360px"
    />
    <!-- D5：IPEA 牛肉/活牛价比 -->
    <ChartTableCard
      v-if="beefCattleRatioOption"
      title="牛肉/活牛价比（PR 州）"
      :option="beefCattleRatioOption"
      :meta="{
        frequency: '月度',
        source: 'IPEA / DERAL',
        unit: '指数',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BrazilBeefPriceSection' })

  import { computed } from 'vue'
  import type { BrazilAggregatedData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildMultiLineChart, buildAreaChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: BrazilAggregatedData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const faoPriceUsdOption = computed(() => {
    const d = props.data
    if (!d || !d.faoPriceUsd?.length) return null
    return buildMultiLineChart(d.faoPriceUsd, '', { frequency: '年度', source: 'FAO', unit: '', updateFrequency: '每月15号左右' })
  })

  const faoPricePpiOption = computed(() => {
    const d = props.data
    if (!d || !d.faoPricePpi?.length) return null
    return buildMultiLineChart(d.faoPricePpi, '', {
      frequency: '年度',
      source: 'FAO',
      unit: '指数'
    })
  })

  const beefCattleRatioOption = computed(() => {
    const d = props.data
    if (!d || !d.beefCattleRatio.length || !d.beefCattleRatio[0]?.data.length) return null
    const series = d.beefCattleRatio[0]
    return buildAreaChart(series.data, series.name || '牛肉/活牛价比（PR 州）', undefined, {
      frequency: series.frequency || '月度',
      source: series.source || 'IPEA / DERAL',
      unit: series.unit || '指数'
    })
  })

  const chartCount = computed(() => {
    let n = 0
    if (faoPriceUsdOption.value) n++
    if (faoPricePpiOption.value) n++
    if (beefCattleRatioOption.value) n++
    return n
  })
</script>
