<!--
  AustraliaGlobalCattleSection — 全球牛价对比 Section (MLA Report 7)

  图表: 多线图 — 各国牛价对比（按 country_code 分组）
-->
<template>
  <ChainSection
    chain="beef-price"
    title="全球牛价对比"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <ChartTableCard
      v-if="multiLineOption"
      :title="`全球牛价对比 — ${globalCattleData.indicator}`"
      :meta="{ frequency: '月度', source: 'MLA', unit: globalCattleData.unit }"
      :option="multiLineOption"
      height="450px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaGlobalCattleSection' })

  import { computed } from 'vue'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import { ISO_COUNTRY_LABELS } from '@/utils/cattle-global/australia-labels'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: AustraliaDashboardData
    open: boolean
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  const chartCount = computed(() => {
    return multiLineOption.value ? 1 : 0
  })

  const globalCattleData = computed(() => {
    return props.data?.globalCattle ?? { series: [], indicator: '', unit: '' }
  })

  // ── 多线图：翻译国家码为中文 ──
  const multiLineOption = computed(() => {
    const d = props.data
    if (!d || !d.globalCattle?.series?.length) return null

    const translatedSeries = d.globalCattle.series.map((s) => ({
      ...s,
      name: ISO_COUNTRY_LABELS[s.name] || s.name
    }))

    return buildMultiLineChart(translatedSeries, `全球牛价对比 — ${d.globalCattle.indicator}`, {
      frequency: '月度',
      source: 'MLA',
      unit: d.globalCattle.unit
    })
  })
</script>
