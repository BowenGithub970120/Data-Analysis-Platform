<!--
  AustraliaNlrsSlaughterSection — NLRS 屠宰 Section (MLA Report 10)

  图表: 堆叠柱状图 — 按州 × 物种的屠宰量
-->
<template>
  <ChainSection
    chain="slaughter"
    title="NLRS 屠宰"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <ChartTableCard
      v-if="stackedOption"
      title="NLRS 屠宰量（按州 × 物种）"
      :meta="{ frequency: '月度', source: 'MLA', unit: '头' }"
      :option="stackedOption"
      height="420px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaNlrsSlaughterSection' })

  import { computed } from 'vue'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import { MLA_STATE_LABELS, MLA_SPECIES_LABELS } from '@/utils/cattle-global/australia-labels'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildStackedBarChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: AustraliaDashboardData
    open: boolean
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  const chartCount = computed(() => {
    return stackedOption.value ? 1 : 0
  })

  // ── 翻译 categories: key 格式为 "STATE_Species" → "州名_物种名" ──
  function translateNlrsCategories(
    items: typeof props.data.nlrsSlaughter
  ): typeof props.data.nlrsSlaughter {
    return items.map((item) => {
      const translated: Record<string, number> = {}
      for (const [key, val] of Object.entries(item.categories)) {
        const parts = key.split('_')
        const stateCode = parts[0]
        const speciesId = parts.slice(1).join('_')
        const stateLabel = MLA_STATE_LABELS[stateCode] || stateCode
        const speciesLabel = MLA_SPECIES_LABELS[speciesId] || speciesId
        translated[`${stateLabel}·${speciesLabel}`] = val
      }
      return { date: item.date, categories: translated }
    })
  }

  // ── 堆叠柱状图 ──
  const stackedOption = computed(() => {
    const d = props.data
    if (!d || !d.nlrsSlaughter?.length) return null
    const translated = translateNlrsCategories(d.nlrsSlaughter)
    return buildStackedBarChart(translated, {
      frequency: '月度',
      source: 'MLA',
      unit: '头'
    })
  })
</script>
