<!--
  GlobalTradeSection — 7 国进出口对比
  2 张图：进口量 + 出口量
-->
<template>
  <ChainSection
    chain="upstream"
    title="7 国进出口对比"
    :open="open"
    @update:open="(v) => $emit('update:open', v)"
  >
    <div v-if="hasData" class="cgv2-global-trade">
      <ChartTableCard
        v-for="metricCode in ['imports', 'exports']"
        :key="metricCode"
        :title="getMetricName(metricCode)"
        :option="buildOption(metricCode)"
        :meta="{ frequency: '年度', source: 'USDA PS&D', unit: getMetricUnit(metricCode) }"
        height="360px"
      />
    </div>
    <EmptyState
      v-else
      title="USDA PS&D 进出口数据待接入"
      description="USDA PSD Online API 适配器待实现。"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * GlobalTradeSection — 7 国进出口对比（2 张多线图）
   * 数据源：data.balance.data[country].imports / .exports
   */
  defineOptions({ name: 'GlobalTradeSection' })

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

  const hasData = computed(() => {
    const d = balance.value?.data
    if (!d) return false
    return Object.values(d).some(
      (cm: any) =>
        (cm?.imports && Object.keys(cm.imports).length > 0) ||
        (cm?.exports && Object.keys(cm.exports).length > 0)
    )
  })

  function getMetricName(code: string): string {
    return metrics.value.find((m: any) => m.code === code)?.name ?? code
  }
  function getMetricUnit(code: string): string {
    return metrics.value.find((m: any) => m.code === code)?.unit ?? ''
  }

  function buildOption(metricCode: string) {
    const unit = getMetricUnit(metricCode)
    const series = countries.value
      .map((c: any) => ({
        name: c.name,
        data: years.value
          .map((y) => ({
            date: y,
            value: balance.value?.data?.[c.code]?.[metricCode]?.[y] ?? null
          }))
          .filter((d) => d.value != null) as Array<{ date: string; value: number }>,
        unit
      }))
      .filter((s: any) => s.data.length > 0)

    return buildMultiLineChart(series)
  }
</script>

<style scoped lang="scss">
  .cgv2-global-trade {
    display: grid;
    grid-template-columns: 1fr;
    gap: 16px;

    @media (width >= 1280px) {
      grid-template-columns: 1fr 1fr;
    }
  }
</style>
