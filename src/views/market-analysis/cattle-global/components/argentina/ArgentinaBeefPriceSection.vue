<template>
  <ChainSection
    chain="beef-price"
    title="S4 消费"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <ChartTableCard
      v-if="faoPriceOption"
      title="牛肉生产者价格"
      :meta="faoPriceMeta"
      :option="faoPriceOption"
      height="360px"
    >
      <template #title-extra>
        <el-radio-group v-model="faoMode" size="small">
          <el-radio-button value="usd">美元/吨</el-radio-button>
          <el-radio-button value="ppi">PPI 指数</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>
    <ChartTableCard
      v-if="b6Option"
      title="表观消费量 + 人均消费"
      :meta="{
        frequency: '月度',
        source: 'MAGyP',
        unit: '千吨 / kg/人',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="b6Option"
      height="380px"
    />
    <ChartTableCard
      v-if="retailPriceOption"
      title="零售综合4部位价格 (INDEC)"
      :meta="{
        frequency: '月度',
        source: 'MAGyP',
        unit: 'ARS/kg',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="retailPriceOption"
      height="360px"
    />
    <ChartTableCard
      v-if="perCapitaMAOption"
      title="人均消费量移动平均"
      :meta="{
        frequency: '月度',
        source: 'MAGyP',
        unit: 'kg/人/年',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="perCapitaMAOption"
      height="360px"
    />
    <!-- C4：零售部位价格（从 ArgentinaDownstream 移入，唯一真正的下游成品价格） -->
    <ChartTableCard
      v-if="c4Option"
      title="零售部位价格"
      :meta="{
        frequency: '月度',
        source: 'IPCVA',
        unit: 'ARS/kg (INDEC 零售)',
        updateFrequency: '每日（交易日），滞后1天'
      }"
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
    <ChartTableCard
      v-if="perCapitaConsumptionOption"
      title="人均牛肉消费量 (kg/人/年)"
      :meta="{
        frequency: '年度',
        source: 'IPCVA',
        unit: 'kg/人/年',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="perCapitaConsumptionOption"
      height="360px"
    />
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
    buildDualAxisLineChart,
    buildSimpleLineChart
  } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: ArgentinaDashboardData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 响应式状态 ──
  // 默认值与归一化后的 DB 列名（小写+去重音）一致，避免初始选中态错位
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
          k !== 'periodo' &&
          !k.startsWith('id') &&
          !k.startsWith('row_') &&
          !k.startsWith('crawled')
      )
    },
    { immediate: true }
  )

  // A1/A2: FAO USD价格 + PPI（el-radio-button 切换）
  const faoMode = ref<'usd' | 'ppi'>('usd')

  const faoPriceUsdOption = computed(() => {
    if (!props.data?.faoPriceUsd.length) return null
    return buildMultiLineChart(props.data.faoPriceUsd, '', {
      frequency: '年度',
      source: 'FAO',
      unit: ''
    })
  })

  const faoPricePpiOption = computed(() => {
    if (!props.data?.faoPricePpi.length) return null
    return buildMultiLineChart(props.data.faoPricePpi, '', {
      frequency: '年度',
      source: 'FAO',
      unit: '指数'
    })
  })

  const faoPriceOption = computed(() =>
    faoMode.value === 'usd' ? faoPriceUsdOption.value : faoPricePpiOption.value
  )

  const faoPriceMeta = computed(() =>
    faoMode.value === 'usd'
      ? { frequency: '年度', source: 'FAO', unit: '美元/吨', updateFrequency: '每月15号左右' }
      : {
          frequency: '年度',
          source: 'FAO',
          unit: '指数 (2014-2016=100)',
          updateFrequency: '每月15号左右'
        }
  )

  // B6: 消费量+人均
  const b6Option = computed(() => {
    const d = props.data
    if (!d) return null
    const ind = d.industryIndicators
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const timeArrRaw: any[] = ind['period'] || []
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const timeArr: string[] = timeArrRaw.map((t: any) => String(t || ''))
    // 列名实际是 'MERCADO INTERNO / Consumo Aparente (en miles de toneladas res  c/hueso)'
    // 和 'MERCADO INTERNO / Consumo per Capita (Kg./Hab.)'
    const consumo =
      ind['mercado interno / consumo aparente (en miles de toneladas res  c/hueso)'] || []
    const perCapita = ind['mercado interno / consumo per capita (kg./hab.)'] || []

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
      { frequency: '月度', source: 'MAGyP', unit: '千吨 / kg/人', updateFrequency: '每月15号左右' }
    )
  })

  // 零售综合4部位价格 (INDEC)
  const retailPriceOption = computed(() => {
    const d = props.data?.industryIndicators
    if (!d) return null
    const timeKey = 'period'
    const keys = Object.keys(d).filter((k) => k !== timeKey && k !== 'year' && k !== 'month')
    const retailKey = keys.find((k) => k.includes('minorista') && k.includes('indec'))
    if (!retailKey) return null
    const times = d[timeKey] || []
    const vals = d[retailKey] || []
    const points = times
      .map((t, i) => ({ date: String(t), value: Number(vals[i]) }))
      .filter((p) => !isNaN(p.value))
    if (points.length === 0) return null
    return buildSimpleLineChart(points, '零售综合4部位价格 (INDEC)', {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'ARS/kg'
    })
  })

  // 人均消费移动平均
  const perCapitaMAOption = computed(() => {
    const d = props.data?.industryIndicators
    if (!d) return null
    const timeKey = 'period'
    const keys = Object.keys(d).filter((k) => k !== timeKey && k !== 'year' && k !== 'month')
    const maKey = keys.find((k) => k.includes('per capita') && k.includes('promedio movil'))
    if (!maKey) return null
    const times = d[timeKey] || []
    const vals = d[maKey] || []
    const points = times
      .map((t, i) => ({ date: String(t), value: Number(vals[i]) }))
      .filter((p) => !isNaN(p.value))
    if (points.length === 0) return null
    return buildSimpleLineChart(points, '人均消费量移动平均', {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'kg/人/年'
    })
  })

  // C4: 零售部位价格
  const c4Option = computed(() => {
    const d = props.data
    if (!d) return null
    const cd = d.ipcvaConsumerData
    // 归一化键：去大小写 + 去重音 + 去非字母数字，用于对齐 DB 列名(含大小写/重音)与默认/标签键
    const normKey = (s: string) =>
      s
        .toLowerCase()
        .normalize('NFD')
        .replace(/[̀-ͯ]/g, '')
        .replace(/[^a-z0-9_]/g, '')
    const allKeys = Object.keys(cd).filter(
      (k) =>
        k !== 'periodo' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
    )
    // 实际列名(含大小写/重音) → 列名
    const ciMap = new Map<string, string>()
    for (const k of allKeys) ciMap.set(normKey(k), k)
    // 默认选中(小写/无重音) → 真实列名
    const selected = c4SelectedSeries.value
      .map((s) => ciMap.get(normKey(s)) || s)
      .filter((s) => allKeys.includes(s))
    if (!selected.length) return null

    // 真实列名 → 中文标签（CONSUMER_LABELS 按归一化键匹配）
    const labelMap: Record<string, string> = {}
    for (const k of selected) {
      labelMap[k] = CONSUMER_LABELS[k] || CONSUMER_LABELS[normKey(k)] || k
    }
    const series = buildPriceSeries(cd, 'periodo', selected, labelMap)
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

  // 年度人均牛肉消费量
  const perCapitaConsumptionOption = computed(() => {
    const d = props.data
    if (!d) return null
    const cons = d.ipcvaConsumptionData
    const timeArrRaw: unknown[] = cons['ano'] || []
    const timeArr: string[] = timeArrRaw.map((t: unknown) => String(t ?? ''))
    if (!timeArr.length) return null

    // 优先用 Promedio（年均值）
    let vals: number[] = []
    const promedioKey = Object.keys(cons).find((k) => k === 'promedio')
    if (promedioKey) {
      vals = cons[promedioKey] || []
    }

    const validIdx = timeArr.map((_, i) => i).filter((i) => !isNaN(vals[i]) && vals[i] > 0)
    if (!validIdx.length) return null
    const data: PricePoint[] = validIdx
      .map((i) => ({ date: timeArr[i], value: vals[i] }))
      .filter((p) => !isNaN(p.value))

    if (!data.length) return null
    return buildSimpleLineChart(data, '人均消费量', {
      frequency: '年度',
      source: 'IPCVA',
      unit: 'kg/人/年'
    })
  })

  const chartCount = computed(() => {
    let n = 0
    if (faoPriceOption.value) n++
    if (b6Option.value) n++
    if (retailPriceOption.value) n++
    if (perCapitaMAOption.value) n++
    if (perCapitaConsumptionOption.value) n++
    if (c4Option.value) n++
    return n
  })
</script>
