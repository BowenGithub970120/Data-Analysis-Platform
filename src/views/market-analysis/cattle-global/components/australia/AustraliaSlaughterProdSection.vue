<!--
  AustraliaSlaughterProdSection — 澳洲屠宰与产量（纯内容组件，不含 ChainSection 包裹）

  图表:
    1. 屠宰量堆叠柱状图（按牛种类别 category 分堆）
    2. 产量堆叠柱状图（按牛种类别 category 分堆）

  由 AustraliaSlaughterComposite 组合使用。
-->
<template>
  <!-- 1. 屠宰量堆叠柱状图 -->
  <ChartTableCard
    v-if="slaughterOption"
    title="屠宰量（按牛种类别）"
    :meta="{
      frequency: '季度',
      source: 'MLA',
      unit: '头',
      updateFrequency: '每周/每月混合（MLA周度+ABS月度）'
    }"
    :option="slaughterOption"
    height="400px"
  />

  <!-- 2. 产量堆叠柱状图 -->
  <ChartTableCard
    v-if="productionOption"
    title="牛产量"
    :meta="{
      frequency: '季度',
      source: 'MLA',
      unit: '吨',
      updateFrequency: '每周/每月混合（MLA周度+ABS月度）'
    }"
    :option="productionOption"
    height="400px"
  />
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaSlaughterProdSection' })

  import { computed } from 'vue'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import { MLA_CATEGORY_LABELS } from '@/utils/cattle-global/australia-labels'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildStackedBarChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: AustraliaDashboardData
  }>()

  // ── 翻译 categories ──
  function translateCategories(
    items: typeof props.data.slaughterProd.slaughter
  ): typeof props.data.slaughterProd.slaughter {
    return items.map((item) => {
      const translated: Record<string, number> = {}
      for (const [key, val] of Object.entries(item.categories)) {
        translated[MLA_CATEGORY_LABELS[key] || key] = val
      }
      return { date: item.date, categories: translated }
    })
  }

  // ── 1. 屠宰量堆叠柱状图 ──
  const slaughterOption = computed(() => {
    const d = props.data
    if (!d || !d.slaughterProd?.slaughter?.length) return null
    const translated = translateCategories(d.slaughterProd.slaughter)
    return buildStackedBarChart(translated, {
      frequency: '季度',
      source: 'MLA',
      unit: '头'
    })
  })

  // ── 2. 产量堆叠柱状图 ──
  const productionOption = computed(() => {
    const d = props.data
    if (!d || !d.slaughterProd?.production?.length) return null
    const translated = translateCategories(d.slaughterProd.production)
    return buildStackedBarChart(translated, {
      frequency: '季度',
      source: 'MLA',
      unit: '吨'
    })
  })
</script>
