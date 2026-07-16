<!--
  AustraliaSlaughterProdSection — 澳洲屠宰与产量 Section (MLA Report 3)

  图表:
    1. 屠宰量堆叠柱状图（按牛种类别 category 分堆）
    2. 产量堆叠柱状图（按牛种类别 category 分堆）
-->
<template>
  <ChainSection
    chain="slaughter"
    title="屠宰与产量"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 1. 屠宰量堆叠柱状图 -->
    <ChartTableCard
      v-if="slaughterOption"
      title="屠宰量（按牛种类别）"
      :meta="{ frequency: '月度', source: 'MLA', unit: '头' }"
      :option="slaughterOption"
      height="400px"
    />

    <!-- 2. 产量堆叠柱状图 -->
    <ChartTableCard
      v-if="productionOption"
      title="产量（按牛种类别）"
      :meta="{ frequency: '月度', source: 'MLA', unit: '吨' }"
      :option="productionOption"
      height="400px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaSlaughterProdSection' })

  import { computed } from 'vue'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import { MLA_CATEGORY_LABELS } from '@/utils/cattle-global/australia-labels'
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
    let n = 0
    if (slaughterOption.value) n++
    if (productionOption.value) n++
    return n
  })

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
      frequency: '月度',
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
      frequency: '月度',
      source: 'MLA',
      unit: '吨'
    })
  })
</script>
