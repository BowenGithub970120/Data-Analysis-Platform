<!--
  GlobalStocksSection — 7 国期末库存对比
-->
<template>
  <ChainSection
    chain="downstream"
    title="7 国期末库存"
    :open="open"
    @update:open="(v) => $emit('update:open', v)"
  >
    <div v-if="hasData" class="cgv2-global-stocks">
      <ChartTableCard
        title="期末库存"
        :option="buildOption()"
        :meta="{ frequency: '年度', source: 'USDA PS&D', unit: stocksUnit }"
        height="360px"
      />
    </div>
    <EmptyState
      v-else
      title="USDA PS&D 库存数据待接入"
      description="USDA PSD Online API 适配器待实现。"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * GlobalStocksSection — 7 国期末库存对比（1 张多线图）
   */
  defineOptions({ name: 'GlobalStocksSection' })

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

  const stocksUnit = computed(() => {
    return metrics.value.find((m: any) => m.code === 'endingStocks')?.unit ?? ''
  })

  const hasData = computed(() => {
    const d = balance.value?.data
    if (!d) return false
    return Object.values(d).some(
      (cm: any) => cm?.endingStocks && Object.keys(cm.endingStocks).length > 0
    )
  })

  function buildOption() {
    const series = countries.value
      .map((c: any) => ({
        name: c.name,
        data: years.value
          .map((y) => ({
            date: y,
            value: balance.value?.data?.[c.code]?.endingStocks?.[y] ?? null
          }))
          .filter((d) => d.value != null) as Array<{ date: string; value: number }>,
        unit: stocksUnit.value
      }))
      .filter((s: any) => s.data.length > 0)

    return buildMultiLineChart(series)
  }
</script>

<style scoped lang="scss">
  .cgv2-global-stocks {
    display: grid;
    grid-template-columns: 1fr;
    gap: 16px;
  }
</style>
