<!--
  AustraliaLiveCattlePricesSection — 澳洲活牛价格指标 Section
  上半部分：活牛价格指标多线图（EYCI/WYCI/NRSI/Feeder Steer/Heavy Steer）
  下半部分：Top 5 拍卖场 EYCI 对比多线图
-->
<template>
  <ChainSection
    chain="live-cattle"
    title="澳洲活牛价格指标"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 1. 核心现货指标多线图 -->
    <ChartTableCard
      v-if="indicatorChartOption"
      title="核心现货指标"
      :meta="{ frequency: '日度', source: 'MLA', unit: 'AUD' }"
      :option="indicatorChartOption"
      height="400px"
    >
      <template #actions>
        <el-select
          v-model="selectedIndicators"
          multiple
          collapse-tags
          collapse-tags-tooltip
          size="small"
          placeholder="选择指标"
          style="width: 260px"
        >
          <el-option
            v-for="name in availableIndicators"
            :key="name"
            :label="MLA_INDICATOR_LABELS[name] || name"
            :value="name"
          />
        </el-select>
      </template>
    </ChartTableCard>

    <!-- 2. Top 5 拍卖场 EYCI 对比 -->
    <ChartTableCard
      v-if="saleyardChartOption"
      title="Top 5 拍卖场 EYCI 对比"
      :meta="{ frequency: '日度', source: 'MLA', unit: 'AUD' }"
      :option="saleyardChartOption"
      height="400px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaLiveCattlePricesSection' })

  import { ref, computed, watch } from 'vue'
  import type { PricePoint } from '@/types/cattle-global'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import { MLA_INDICATOR_LABELS, MLA_SALEYARD_LABELS } from '@/utils/cattle-global/australia-labels'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: AustraliaDashboardData
    open: boolean
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 响应式状态 ──
  const selectedIndicators = ref<string[]>(['EYCI', 'WYCI', 'NRSI', 'Feeder Steer', 'Heavy Steer'])
  const availableIndicators = ref<string[]>([])

  // 同步可用指标列表
  watch(
    () => props.data,
    (d) => {
      if (!d) return
      availableIndicators.value = Object.keys(d.liveCattleIndicators).filter(
        (k) => (d.liveCattleIndicators[k]?.length || 0) > 0
      )
    },
    { immediate: true }
  )

  const chartCount = computed(() => {
    let n = 0
    if (indicatorChartOption.value) n++
    if (saleyardChartOption.value) n++
    return n
  })

  // ── 1. 核心现货指标多线图 ──
  const indicatorChartOption = computed(() => {
    const d = props.data
    if (!d) return null
    const indicators = d.liveCattleIndicators
    const keys = selectedIndicators.value.filter((k) => (indicators[k]?.length || 0) > 0)
    if (!keys.length) return null

    const series = keys.map((key) => ({
      name: MLA_INDICATOR_LABELS[key] || key,
      data: indicators[key],
      unit: 'AUD'
    }))
    return buildMultiLineChart(series, '核心现货指标', {
      frequency: '日度',
      source: 'MLA',
      unit: 'AUD'
    })
  })

  // ── 2. Top 5 拍卖场 EYCI 对比 ──
  const saleyardChartOption = computed(() => {
    const d = props.data
    if (!d) return null
    const sp = d.saleyardPrices
    // 只取 EYCI 指标的拍卖场数据
    const eyciKeys = Object.keys(sp).filter((k) => k.endsWith('_EYCI') && sp[k]?.length > 0)
    if (!eyciKeys.length) return null

    const series = eyciKeys.map((key) => {
      const saleyardId = key.replace('_EYCI', '')
      const label = MLA_SALEYARD_LABELS[saleyardId] || saleyardId
      return {
        name: label,
        data: sp[key],
        unit: 'AUD'
      }
    })
    return buildMultiLineChart(series, 'Top 5 拍卖场 EYCI 对比', {
      frequency: '日度',
      source: 'MLA',
      unit: 'AUD'
    })
  })
</script>
