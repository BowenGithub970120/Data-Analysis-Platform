<!--
  AustraliaNlrsSlaughterSection — NLRS 屠宰（纯内容组件，不含 ChainSection 包裹）

  图表: 2 个堆叠柱状图 — 按州拆分：牛（Cattle）和犊牛（Calves）

  由 AustraliaSlaughterComposite 组合使用。
-->
<template>
  <ChartTableCard
    v-if="cattleOption"
    title="屠宰量（按州分布）"
    :meta="{
      frequency: '月度',
      source: 'MLA',
      unit: '头',
      updateFrequency: '每周/每月混合（MLA周度+ABS月度）'
    }"
    :option="cattleOption"
    height="420px"
  />
  <ChartTableCard
    v-if="calvesOption"
    title="犊牛屠宰量（按州分布）"
    :meta="{
      frequency: '月度',
      source: 'MLA',
      unit: '头',
      updateFrequency: '每周/每月混合（MLA周度+ABS月度）'
    }"
    :option="calvesOption"
    height="420px"
  />
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaNlrsSlaughterSection' })

  import { computed } from 'vue'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import { MLA_STATE_LABELS } from '@/utils/cattle-global/australia-labels'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildStackedBarChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: AustraliaDashboardData
  }>()

  // ── 过滤指定物种的数据，翻译 state → 中文 ──
  function filterSpecies(
    items: typeof props.data.nlrsSlaughter,
    speciesId: string
  ): typeof props.data.nlrsSlaughter {
    return items.map((item) => {
      const filtered: Record<string, number> = {}
      for (const [key, val] of Object.entries(item.categories)) {
        const parts = key.split('_')
        const stateCode = parts[0]
        const species = parts.slice(1).join('_')
        if (species !== speciesId) continue
        filtered[MLA_STATE_LABELS[stateCode] || stateCode] = val
      }
      return { date: item.date, categories: filtered }
    })
  }

  // ── 牛（Cattle）堆叠柱状图 ──
  const cattleOption = computed(() => {
    const d = props.data
    if (!d?.nlrsSlaughter?.length) return null
    const cattleData = filterSpecies(d.nlrsSlaughter, 'Cattle')
    // 检查是否有数据
    if (cattleData.every((item) => Object.keys(item.categories).length === 0)) return null
    return buildStackedBarChart(cattleData, {
      frequency: '月度',
      source: 'MLA',
      unit: '头'
    })
  })

  // ── 犊牛（Calves）堆叠柱状图 ──
  const calvesOption = computed(() => {
    const d = props.data
    if (!d?.nlrsSlaughter?.length) return null
    const calvesData = filterSpecies(d.nlrsSlaughter, 'Calves')
    if (calvesData.every((item) => Object.keys(item.categories).length === 0)) return null
    return buildStackedBarChart(calvesData, {
      frequency: '月度',
      source: 'MLA',
      unit: '头'
    })
  })
</script>
