<!--
  AustraliaGlobalCattleSection — 全球牛价对比（纯内容组件，不含 ChainSection 包裹）

  图表: 多线图 — 各国牛价对比（按 country_code 分组）

  由 AustraliaBeefPriceComposite 组合使用。
-->
<template>
  <ChartTableCard
    v-if="multiLineOption"
    :title="`全球牛价对比 — ${indicatorLabel}`"
    :meta="{
      frequency: '月度',
      source: 'MLA',
      unit: globalCattleData.unit,
      updateFrequency: '每周/每月混合（MLA周度+ABS月度）'
    }"
    :option="multiLineOption"
    height="450px"
  />
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaGlobalCattleSection' })

  import { computed } from 'vue'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import {
    ISO_COUNTRY_LABELS,
    MLA_GLOBAL_CATTLE_INDICATOR_LABELS
  } from '@/utils/cattle-global/australia-labels'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: AustraliaDashboardData
  }>()

  const globalCattleData = computed(() => {
    return props.data?.globalCattle ?? { series: [], indicator: '', unit: '' }
  })

  // 指标名称翻译为中文
  const indicatorLabel = computed(
    () =>
      MLA_GLOBAL_CATTLE_INDICATOR_LABELS[globalCattleData.value.indicator] ||
      globalCattleData.value.indicator
  )

  // ── 多线图：翻译国家码为中文 ──
  const multiLineOption = computed(() => {
    const d = props.data
    if (!d || !d.globalCattle?.series?.length) return null

    const translatedSeries = d.globalCattle.series.map((s) => ({
      ...s,
      name: ISO_COUNTRY_LABELS[s.name] || s.name
    }))

    return buildMultiLineChart(translatedSeries, `全球牛价对比 — ${indicatorLabel.value}`, {
      frequency: '月度',
      source: 'MLA',
      unit: d.globalCattle.unit
    })
  })
</script>
