<template>
  <ChainSection
    chain="downstream"
    title="下游 — 牛肉价格与消费"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <ChartTableCard
      v-if="faoPriceUsdOption"
      title="牛肉生产者价格"
      :meta="{ frequency: '年度', source: 'FAO', unit: '' }"
      :option="faoPriceUsdOption"
      height="360px"
    />
    <ChartTableCard
      v-if="faoPricePpiOption"
      title="牛肉生产者价格指数 (PPI)"
      :meta="{ frequency: '年度', source: 'FAO', unit: 'PPI (2014-2016=100)' }"
      :option="faoPricePpiOption"
      height="360px"
    />
    <ChartTableCard
      v-if="b6Option"
      title="表观消费量 + 人均消费"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: '千吨 / kg/人' }"
      :option="b6Option"
      height="380px"
    />
    <!-- C4：零售部位价格（从 ArgentinaDownstream 移入，唯一真正的下游成品价格） -->
    <ChartTableCard
      v-if="c4Option"
      title="零售部位价格(月度)"
      :meta="{ frequency: '月度', source: 'IPCVA', unit: 'ARS/kg (INDEC 零售)' }"
      :option="c4Option"
      height="380px"
    >
      <template #actions>
        <el-select
          v-model="c4SelectedSeries"
          multiple
          collapse-tags
          collapse-tags-tooltip
          size="small"
          placeholder="选择部位"
          style="width: 220px"
        >
          <el-option
            v-for="s in c4AvailableSeries"
            :key="s"
            :label="CONSUMER_LABELS[s] || s"
            :value="s"
          />
        </el-select>
      </template>
    </ChartTableCard>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ArgentinaBeefPriceSection' })

  import { computed, ref, watch } from 'vue'
  import type { PricePoint, PriceSeries } from '@/types/cattle-global'
  import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
  import { buildPriceSeries } from '@/utils/cattle-global/argentina-data'
  import { CONSUMER_LABELS } from '@/utils/cattle-global/argentina-labels'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import {
    buildMultiLineChart,
    buildDualAxisLineChart
  } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: ArgentinaDashboardData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 响应式状态 ──
  const c4SelectedSeries = ref<string[]>([
    'asado',
    'lomo',
    'nalga',
    'bife_angosto',
    'cuadril',
    'paleta',
    'carne_picada'
  ])
  const c4AvailableSeries = ref<string[]>([])

  watch(
    () => props.data,
    (d) => {
      if (!d) return
      const cd = d.ipcvaConsumerData
      c4AvailableSeries.value = Object.keys(cd).filter(
        (k) =>
          k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
      )
    },
    { immediate: true }
  )

  // A1: FAO USD价格
  const faoPriceUsdOption = computed(() => {
    if (!props.data?.faoPriceUsd.length) return null
    return buildMultiLineChart(props.data.faoPriceUsd, '', {
      frequency: '年度',
      source: 'FAO',
      unit: ''
    })
  })

  // A2: FAO PPI
  const faoPricePpiOption = computed(() => {
    if (!props.data?.faoPricePpi.length) return null
    return buildMultiLineChart(props.data.faoPricePpi, '', {
      frequency: '年度',
      source: 'FAO',
      unit: '指数'
    })
  })

  // B6: 消费量+人均
  const b6Option = computed(() => {
    const d = props.data
    if (!d) return null
    const ind = d.industryIndicators
    const timeArrRaw: any[] = ind['period'] || []
    const timeArr: string[] = timeArrRaw.map((t: any) => String(t || ''))
    // 列名实际是 'MERCADO INTERNO / Consumo Aparente (en miles de toneladas res  c/hueso)'
    // 和 'MERCADO INTERNO / Consumo per Capita (Kg./Hab.)'
    const consumo =
      ind['MERCADO INTERNO / Consumo Aparente (en miles de toneladas res  c/hueso)'] || []
    const perCapita = ind['MERCADO INTERNO / Consumo per Capita (Kg./Hab.)'] || []

    const validIdx = timeArr
      .map((_, i) => i)
      .filter((i) => !isNaN(consumo[i]) || !isNaN(perCapita[i]))
    if (!validIdx.length) return null

    const leftSeries: PriceSeries = {
      name: '消费量(千吨)',
      data: validIdx
        .map((i) => ({ date: timeArr[i], value: consumo[i] }))
        .filter((p) => !isNaN(p.value)),
      unit: '千吨'
    }
    const rightSeries: PriceSeries = {
      name: '人均(kg/人)',
      data: validIdx
        .map((i) => ({ date: timeArr[i], value: perCapita[i] }))
        .filter((p) => !isNaN(p.value)),
      unit: 'kg/人'
    }

    return buildDualAxisLineChart(
      leftSeries.data,
      rightSeries.data,
      '消费量(千吨)',
      '人均(kg/人)',
      undefined,
      undefined,
      '千吨',
      'kg/人',
      { frequency: '月度', source: 'MAGyP', unit: '千吨 / kg/人' }
    )
  })

  // C4: 零售部位价格
  const c4Option = computed(() => {
    const d = props.data
    if (!d) return null
    const cd = d.ipcvaConsumerData
    const allKeys = Object.keys(cd).filter(
      (k) =>
        k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
    )
    const selected = c4SelectedSeries.value.filter((s) => allKeys.includes(s))
    if (!selected.length) return null

    const series = buildPriceSeries(cd, 'period', selected, CONSUMER_LABELS)
      .map((s) => ({
        ...s,
        data: s.data.filter((p) => p.date >= '2005')
      }))
      .filter((s) => s.data.length > 0)

    if (!series.length) return null
    return buildMultiLineChart(series, '零售部位价格', {
      frequency: '月度',
      source: 'IPCVA',
      unit: 'ARS/kg (INDEC 零售)'
    })
  })

  const chartCount = computed(() => {
    let n = 0
    if (faoPriceUsdOption.value) n++
    if (faoPricePpiOption.value) n++
    if (b6Option.value) n++
    if (c4Option.value) n++
    return n
  })
</script>
