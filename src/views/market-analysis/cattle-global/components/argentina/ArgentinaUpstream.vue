<template>
  <ChainSection
    chain="upstream"
    title="上游 — 国际基准与贸易"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <ChartTableCard
      v-if="faoPriceUsdOption"
      title="FAO 牛肉生产者价格 (USD/tonne)"
      :meta="{ frequency: '年度', source: 'FAO', unit: 'USD/tonne' }"
      :option="faoPriceUsdOption"
      height="360px"
    />
    <ChartTableCard
      v-if="faoPricePpiOption"
      title="FAO 牛肉生产者价格指数 (PPI)"
      :meta="{ frequency: '年度', source: 'FAO', unit: 'PPI (2014-2016=100)' }"
      :option="faoPricePpiOption"
      height="360px"
    />
    <ChartTableCard
      v-if="comtradeExportOption"
      title="阿根廷牛肉相关品类出口金额(累计)"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeExportOption"
      height="360px"
    />
    <ChartTableCard
      v-if="comtradeImportOption"
      title="阿根廷牛肉相关品类进口金额(累计)"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeImportOption"
      height="360px"
    />
    <ChartTableCard
      v-if="comtradeNetTradeOption"
      title="阿根廷牛肉贸易差额 (净出口)"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeNetTradeOption"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ArgentinaUpstream' })

  import { computed } from 'vue'
  import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import {
    buildMultiLineChart,
    buildCumulativeLineChart,
    buildAreaChart
  } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: ArgentinaDashboardData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // A1: FAO USD价格
  const faoPriceUsdOption = computed(() => {
    if (!props.data?.faoPriceUsd.length) return null
    return buildMultiLineChart(props.data.faoPriceUsd, '', {
      frequency: '年度',
      source: 'FAO',
      unit: 'USD/tonne'
    })
  })

  // A2: FAO PPI
  const faoPricePpiOption = computed(() => {
    if (!props.data?.faoPricePpi.length) return null
    return buildMultiLineChart(props.data.faoPricePpi, '', {
      frequency: '年度',
      source: 'FAO',
      unit: 'PPI (2014-2016=100)'
    })
  })

  // A3: COMTRADE 出口
  const comtradeExportOption = computed(() => {
    if (!props.data?.comtradeExport.length) return null
    // 累计折线图：按品类逐年累计出口金额
    return buildCumulativeLineChart(props.data.comtradeExport, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  // A4: COMTRADE 进口
  const comtradeImportOption = computed(() => {
    if (!props.data?.comtradeImport.length) return null
    // 累计折线图：按品类逐年累计进口金额
    return buildCumulativeLineChart(props.data.comtradeImport, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  // A5: COMTRADE 贸易差额
  const comtradeNetTradeOption = computed(() => {
    if (!props.data?.comtradeNetTrade.length || !props.data.comtradeNetTrade[0]?.data.length)
      return null
    return buildAreaChart(props.data.comtradeNetTrade[0].data, '', undefined, {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  const chartCount = computed(() => {
    let n = 0
    if (faoPriceUsdOption.value) n++
    if (faoPricePpiOption.value) n++
    if (comtradeExportOption.value) n++
    if (comtradeImportOption.value) n++
    if (comtradeNetTradeOption.value) n++
    return n
  })
</script>
