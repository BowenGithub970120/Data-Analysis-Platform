<!--
  GlobalProductionSection — 7 国产量对比折线图
  骨架版本：USDA PS&D 适配器接入后自动填充。
-->
<template>
  <ChainSection
    chain="midstream"
    title="7 国产量趋势"
    :open="open"
    @update:open="(v) => $emit('update:open', v)"
  >
    <div v-if="hasData" class="cgv2-global-prod">
      <ChartTableCard
        v-for="metric in productionMetrics"
        :key="metric.code"
        :title="`产量 · ${metric.unit}`"
        :option="buildOption(metric)"
        :meta="{ frequency: '年度', source: 'USDA PS&D', unit: metric.unit }"
        height="360px"
      />
    </div>
    <EmptyState
      v-else
      title="USDA PS&D 产量数据待接入"
      description="USDA PSD Online API 适配器待实现。"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * GlobalProductionSection — 7 国产量对比（多线折线图）
   * 单图：1 张，按国家分线
   */
  defineOptions({ name: 'GlobalProductionSection' })

  import { computed } from 'vue'
  import type { GlobalSectionData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '@views/market-analysis/_shared/ChartTableCard.vue'
  import EmptyState from '@views/market-analysis/_shared/EmptyState.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{ data: GlobalSectionData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  const balance = computed(() => props.data?.balance)
  const countries = computed(() => balance.value?.countries ?? [])
  const years = computed<string[]>(() => balance.value?.years ?? [])
  const metrics = computed(() => balance.value?.metrics ?? [])
  const productionMetrics = computed(() =>
    metrics.value.filter((m: any) => m.code === 'production')
  )

  const hasData = computed(() => {
    const d = balance.value?.data
    return (
      d &&
      Object.values(d).some((cm: any) => cm?.production && Object.keys(cm.production).length > 0)
    )
  })

  function buildOption(metric: any) {
    const series = countries.value
      .map((c: any) => ({
        name: c.name,
        data: years.value
          .map((y) => ({
            date: y,
            value: balance.value?.data?.[c.code]?.[metric.code]?.[y] ?? null
          }))
          .filter((d) => d.value != null) as Array<{ date: string; value: number }>,
        unit: metric.unit
      }))
      .filter((s: any) => s.data.length > 0)

    return buildMultiLineChart(series)
  }
</script>

<style scoped lang="scss">
  .cgv2-global-prod {
    display: grid;
    grid-template-columns: 1fr;
    gap: 16px;
  }
</style>
