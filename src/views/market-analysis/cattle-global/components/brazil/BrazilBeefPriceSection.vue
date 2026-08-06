<!--
  BrazilBeefPriceSection — 巴西下游牛肉价格与消费段
  从 BrazilUpstream 移入：A1(FAO牛肉生产者价格)/A2(FAO牛肉PPI)，已合并为单图切换
  从 BrazilDownstream 移入：D5(IPEA牛肉/活牛价比)
-->
<template>
  <ChainSection
    chain="beef-price"
    title="S4 消费"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- A1：FAO 牛肉生产者价格 / PPI（radio 切换） -->
    <div v-if="faoPriceOption" style="margin-bottom: 12px">
      <div style="display: flex; gap: 12px; align-items: center; margin-bottom: 4px">
        <span style="font-size: 13px; font-weight: 500">牛肉生产者价格</span>
        <label
          v-for="m in faoModes"
          :key="m.key"
          style="
            display: flex;
            gap: 3px;
            align-items: center;
            font-size: 12px;
            color: var(--color-text-secondary);
            cursor: pointer;
          "
        >
          <input
            v-model="faoMode"
            type="radio"
            :value="m.key"
            style="accent-color: var(--color-text-info); cursor: pointer"
          />
          {{ m.label }}
        </label>
      </div>
      <ChartTableCard :meta="faoPriceMeta" :option="faoPriceOption" height="360px" />
    </div>
    <!-- D5：IPEA 牛肉/活牛价比 -->
    <ChartTableCard
      v-if="beefCattleRatioOption"
      title="牛肉/活牛价比（PR 州）"
      :option="beefCattleRatioOption"
      :meta="{
        frequency: '月度',
        source: 'IPEA / DERAL',
        unit: '指数',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BrazilBeefPriceSection' })

  import { computed, ref } from 'vue'
  import type { BrazilAggregatedData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildMultiLineChart, buildAreaChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: BrazilAggregatedData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const faoMode = ref<'usd' | 'ppi'>('usd')
  const faoModes = [
    { key: 'usd' as const, label: '美元/吨' },
    { key: 'ppi' as const, label: 'PPI 指数' }
  ]

  const faoPriceUsdOption = computed(() => {
    const d = props.data
    if (!d || !d.faoPriceUsd?.length) return null
    return buildMultiLineChart(d.faoPriceUsd, '', {
      frequency: '年度',
      source: 'FAO',
      unit: '',
      updateFrequency: '每月15号左右'
    })
  })

  const faoPricePpiOption = computed(() => {
    const d = props.data
    if (!d || !d.faoPricePpi?.length) return null
    return buildMultiLineChart(d.faoPricePpi, '', {
      frequency: '年度',
      source: 'FAO',
      unit: '指数'
    })
  })

  const faoPriceOption = computed(() =>
    faoMode.value === 'usd' ? faoPriceUsdOption.value : faoPricePpiOption.value
  )

  const faoPriceMeta = computed(() => {
    if (faoMode.value === 'usd') {
      return {
        frequency: '年度',
        source: 'FAO',
        unit: '美元/吨',
        updateFrequency: '每月15号左右'
      }
    }
    return {
      frequency: '年度',
      source: 'FAO',
      unit: '指数 (2014-2016=100)',
      updateFrequency: '每月15号左右'
    }
  })

  const beefCattleRatioOption = computed(() => {
    const d = props.data
    if (!d || !d.beefCattleRatio.length || !d.beefCattleRatio[0]?.data.length) return null
    const series = d.beefCattleRatio[0]
    return buildAreaChart(series.data, series.name || '牛肉/活牛价比（PR 州）', undefined, {
      frequency: series.frequency || '月度',
      source: series.source || 'IPEA / DERAL',
      unit: series.unit || '指数'
    })
  })

  const chartCount = computed(() => {
    let n = 0
    if (faoPriceOption.value) n++
    if (beefCattleRatioOption.value) n++
    return n
  })
</script>
