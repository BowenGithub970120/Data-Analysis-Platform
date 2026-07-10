<template>
  <ChainSection
    chain="upstream"
    title="上游 — 国际基准与贸易"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 图A1：FAO 牛肉产业生产者价格 (USD/tonne) 多折线图 -->
    <ChartTableCard
      v-if="faoPriceUsdOption"
      title="FAO 牛肉产业生产者价格 (USD/tonne)"
      :meta="{ frequency: '年度', source: 'FAO', unit: 'USD/tonne' }"
      :option="faoPriceUsdOption"
      height="360px"
    />

    <!-- 图A2：FAO 牛肉产业生产者价格指数 (PPI) 多折线图 -->
    <ChartTableCard
      v-if="faoPricePpiOption"
      title="FAO 牛肉产业生产者价格指数 (PPI)"
      :meta="{ frequency: '年度', source: 'FAO', unit: 'PPI (2014-2016=100)' }"
      :option="faoPricePpiOption"
      height="360px"
    />

    <!-- 图A3：巴西牛肉相关品类出口金额 堆积面积图 -->
    <ChartTableCard
      v-if="comtradeBeefExportOption"
      title="巴西牛肉相关品类出口金额"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeBeefExportOption"
      height="360px"
    />

    <!-- 图A4：巴西牛肉相关品类进口金额 堆积面积图 -->
    <ChartTableCard
      v-if="comtradeBeefImportOption"
      title="巴西牛肉相关品类进口金额"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeBeefImportOption"
      height="360px"
    />

    <!-- 图A5：巴西牛肉贸易差额 (净出口) 面积折线图 -->
    <ChartTableCard
      v-if="comtradeBeefNetTradeOption"
      title="巴西牛肉贸易差额 (净出口)"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeBeefNetTradeOption"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BrazilUpstream' })

  import { computed } from 'vue'
  import type { BrazilAggregatedData, ChartMeta, PriceSeries } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import {
    buildMultiLineChart,
    buildStackedLineChart,
    buildAreaChart
  } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: BrazilAggregatedData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 图A1：FAO 牛肉产业生产者价格 (USD/tonne) 多折线图 ──

  const faoPriceUsdOption = computed(() => {
    const d = props.data
    if (!d || !d.faoPriceUsd?.length) return null
    return buildMultiLineChart(d.faoPriceUsd, '', {
      frequency: '年度',
      source: 'FAO',
      unit: 'USD/tonne'
    })
  })

  // ── 图A2：FAO 牛肉产业生产者价格指数 (PPI) 多折线图 ──

  const faoPricePpiOption = computed(() => {
    const d = props.data
    if (!d || !d.faoPricePpi?.length) return null
    return buildMultiLineChart(d.faoPricePpi, '', {
      frequency: '年度',
      source: 'FAO',
      unit: 'PPI (2014-2016=100)'
    })
  })

  // ── 图A3：COMTRADE 出口堆积面积图 ──

  const comtradeBeefExportOption = computed(() => {
    const d = props.data
    if (!d || !d.comtradeBeefExport?.length) return null
    return buildStackedLineChart(d.comtradeBeefExport, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  // ── 图A4：COMTRADE 进口堆积面积图 ──

  const comtradeBeefImportOption = computed(() => {
    const d = props.data
    if (!d || !d.comtradeBeefImport?.length) return null
    return buildStackedLineChart(d.comtradeBeefImport, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  // ── 图A5：COMTRADE 贸易差额面积折线图 ──

  const comtradeBeefNetTradeOption = computed(() => {
    const d = props.data
    if (!d || !d.comtradeBeefNetTrade?.length) return null
    // buildAreaChart 接受 PricePoint[]，从 PriceSeries[] 中取首条序列
    const series = d.comtradeBeefNetTrade[0]
    if (!series?.data?.length) return null
    return buildAreaChart(series.data, '', undefined, {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  // ── 图表数量 ──

  const chartCount = computed(() => {
    let n = 0
    if (faoPriceUsdOption.value) n++
    if (faoPricePpiOption.value) n++
    if (comtradeBeefExportOption.value) n++
    if (comtradeBeefImportOption.value) n++
    if (comtradeBeefNetTradeOption.value) n++
    return n
  })
</script>
