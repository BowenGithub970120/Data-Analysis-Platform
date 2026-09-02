<!--
  UKBeefPriceSection — 英国 S4 消费段
  展示 UK 牛肉零售价格趋势（8 种部位多线折线图）

  支持 embedded 模式（不包裹 ChainSection），供欧盟 Tab 合并 composite 内嵌使用。
-->
<template>
  <template v-if="embedded">
    <ChartTableCard
      v-if="retailPriceOption"
      title="牛肉零售价格趋势（英国）"
      :option="retailPriceOption"
      :meta="{
        frequency: '月度',
        source: 'AHDB/ONS',
        unit: 'GBP/kg',
        updateFrequency: '每月20-25号（滞后2-3月）'
      }"
      height="360px"
    />
  </template>
  <ChainSection
    v-else
    chain="beef-price"
    :title="title ?? 'S4 消费'"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <ChartTableCard
      v-if="retailPriceOption"
      title="牛肉零售价格趋势（英国）"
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
    /** 段标题覆盖（用于欧盟 Tab 内嵌时显示「（英国）」） */
    title?: string
    /** 嵌入模式：不包裹 ChainSection，供欧盟 Tab 合并 composite 使用 */
    embedded?: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const { retailPriceOption, chartCount } = useUKDownstreamCharts(toRef(() => props.data))

  // 供欧盟 Tab 合并 composite 通过 ref 读取图表数量
  defineExpose({ chartCount })
</script>
