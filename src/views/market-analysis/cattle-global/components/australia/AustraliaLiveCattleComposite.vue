<!--
  AustraliaLiveCattleComposite — S2 养殖（通用 + MLA）

  合并：CountryUpstreamSection 的国际价格趋势子图 + AustraliaLiveCattlePricesSection 的 MLA 子图
  在一个 ChainSection 下按顺序放置。
-->
<template>
  <ChainSection
    chain="live-cattle"
    title="S2 养殖"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <div style="display: contents">
      <!-- 通用部分：国际价格趋势（CountryUpstreamSection 中 Australia 可见的图） -->
      <ChartTableCard
        v-if="hasPriceTrend"
        title="国际价格趋势（牛肉指数）"
        :option="priceTrendOption"
        :meta="priceTrendMeta"
        height="360px"
      />

      <!-- MLA 部分：核心现货指标 -->
      <AustraliaLiveCattlePricesSection v-if="mlaData" :data="mlaData" />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaLiveCattleComposite' })

  import { computed } from 'vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import AustraliaLiveCattlePricesSection from './AustraliaLiveCattlePricesSection.vue'
  import { buildAreaChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: CountryAggregatedData & { mlaData?: AustraliaDashboardData | null }
    countryId: string
    loading?: boolean
    open: boolean
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 通用部分：国际价格趋势（来自 CountryUpstreamSection 逻辑）──
  const hasPriceTrend = computed(() => (props.data?.overview?.priceTrend?.length ?? 0) > 0)
  const priceTrendMeta = computed(
    () =>
      props.data?.overview?.priceTrendMeta || { frequency: '年度', source: 'FAO', unit: 'USD/吨' }
  )
  const priceTrendOption = computed(() =>
    buildAreaChart(props.data?.overview?.priceTrend || [], '国际价格趋势')
  )

  // ── MLA 数据 ──
  const mlaData = computed<AustraliaDashboardData | null>(() => props.data?.mlaData ?? null)

  // ── 图表计数 ──
  const chartCount = computed(() => {
    let n = 0
    if (hasPriceTrend.value) n++
    if (mlaData.value) n += 2 // AustraliaLiveCattlePricesSection 有 2 张图
    return n
  })
</script>
