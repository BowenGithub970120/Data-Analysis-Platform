<!--
  UKBeefPriceSection — 英国 S4 消费段
  展示 UK 牛肉零售价格趋势（8 种部位多线折线图）
-->
<template>
  <ChainSection
    chain="beef-price"
    title="S4 消费"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <ChartTableCard
      v-if="retailPriceOption"
      title="英国牛肉零售价格趋势"
      :option="retailPriceOption"
      :meta="{
        frequency: '月度',
        source: 'AHDB/ONS',
        unit: 'GBP/kg',
        updateFrequency: '每月20-25号（滞后2-3月）'
      }"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'UKBeefPriceSection' })

  import { toRef } from 'vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { useUKDownstreamCharts } from '../../composables/use-uk-charts'

  const props = defineProps<{
    data: CountryAggregatedData | null
    countryId: string
    open: boolean
    loading?: boolean
    error?: string | null
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const { retailPriceOption, chartCount } = useUKDownstreamCharts(toRef(() => props.data))
</script>
