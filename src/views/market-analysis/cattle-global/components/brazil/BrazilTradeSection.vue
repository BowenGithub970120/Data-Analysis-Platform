<!--
  BrazilTradeSection — 巴西出口快照段
  原属 BrazilUpstream 的 A3/A4/A5 图表：出口金额/进口金额/净贸易差额
-->
<template>
  <ChainSection
    chain="export"
    title="S5 出口"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 巴西牛肉相关品类出口金额 堆积面积图 -->
    <ChartTableCard
      v-if="comtradeBeefExportOption"
      title="巴西牛肉相关品类出口金额"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeBeefExportOption"
      height="360px"
    />
    <!-- 巴西牛肉相关品类进口金额 堆积面积图 -->
    <ChartTableCard
      v-if="comtradeBeefImportOption"
      title="巴西牛肉相关品类进口金额"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeBeefImportOption"
      height="360px"
    />
    <!-- 巴西牛肉贸易差额 (净出口) 面积折线图 -->
    <ChartTableCard
      v-if="comtradeBeefNetTradeOption"
      title="巴西牛肉贸易差额 (净出口)"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeBeefNetTradeOption"
      height="360px"
    />
    <!-- SECEX 月度出口额 堆叠面积图 -->
    <ChartTableCard
      v-if="secexExportOption"
      title="巴西牛肉月度出口额（SECEX）"
      :meta="{ frequency: '月度', source: 'SECEX', unit: 'USD' }"
      :option="secexExportOption"
      height="360px"
    />
    <!-- SECEX 月度进口额 堆叠面积图 -->
    <ChartTableCard
      v-if="secexImportOption"
      title="巴西牛肉月度进口额（SECEX）"
      :meta="{ frequency: '月度', source: 'SECEX', unit: 'USD' }"
      :option="secexImportOption"
      height="360px"
    />
    <!-- SECEX 月度净出口 面积折线图 -->
    <ChartTableCard
      v-if="secexNetTradeOption"
      title="巴西牛肉月度净出口（SECEX）"
      :meta="{ frequency: '月度', source: 'SECEX', unit: 'USD' }"
      :option="secexNetTradeOption"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BrazilTradeSection' })

  import { computed } from 'vue'
  import type { BrazilAggregatedData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildStackedLineChart, buildAreaChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: BrazilAggregatedData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const comtradeBeefExportOption = computed(() => {
    const d = props.data
    if (!d || !d.comtradeBeefExport?.length) return null
    return buildStackedLineChart(d.comtradeBeefExport, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  const comtradeBeefImportOption = computed(() => {
    const d = props.data
    if (!d || !d.comtradeBeefImport?.length) return null
    return buildStackedLineChart(d.comtradeBeefImport, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  const comtradeBeefNetTradeOption = computed(() => {
    const d = props.data
    if (!d || !d.comtradeBeefNetTrade?.length) return null
    const series = d.comtradeBeefNetTrade[0]
    if (!series?.data?.length) return null
    return buildAreaChart(series.data, '', undefined, {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  const secexExportOption = computed(() => {
    const d = props.data
    if (!d || !d.secexExport?.length) return null
    return buildStackedLineChart(d.secexExport, '', {
      frequency: '月度',
      source: 'SECEX',
      unit: 'USD'
    })
  })

  const secexImportOption = computed(() => {
    const d = props.data
    if (!d || !d.secexImport?.length) return null
    return buildStackedLineChart(d.secexImport, '', {
      frequency: '月度',
      source: 'SECEX',
      unit: 'USD'
    })
  })

  const secexNetTradeOption = computed(() => {
    const d = props.data
    if (!d || !d.secexNetTrade?.length) return null
    const series = d.secexNetTrade[0]
    if (!series?.data?.length) return null
    return buildAreaChart(series.data, '', undefined, {
      frequency: '月度',
      source: 'SECEX',
      unit: 'USD'
    })
  })

  const chartCount = computed(() => {
    let n = 0
    if (comtradeBeefExportOption.value) n++
    if (comtradeBeefImportOption.value) n++
    if (comtradeBeefNetTradeOption.value) n++
    if (secexExportOption.value) n++
    if (secexImportOption.value) n++
    if (secexNetTradeOption.value) n++
    return n
  })
</script>
