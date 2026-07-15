<template>
  <ChainSection
    chain="midstream"
    title="中游 — 屠宰与生产"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 图1：全国屠宰总量 + 胴体总重量双轴折线图 (M1 全国总量) -->
    <ChartTableCard
      v-if="chart5NationalDualOption"
      title="全国屠宰总量与胴体总重量趋势"
      :option="chart5NationalDualOption"
      :meta="{ frequency: '季度', source: 'IBGE', unit: '头 / kg' }"
      height="360px"
    />

    <!-- 图2：各州屠宰头数（宏观→微观分层，先各州再分类） -->
    <ChartTableCard
      v-if="chart1QuantityOption"
      :title="chart1Title"
      :option="chart1QuantityOption"
      :meta="chart1Meta"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="slaughterMode.quantity" size="small">
          <el-radio-button value="absolute">绝对值</el-radio-button>
          <el-radio-button value="share">占比</el-radio-button>
        </el-radio-group>
        <el-radio-group v-model="slaughterFrequency.quantity" size="small" style="margin-left: 8px">
          <el-radio-button value="quarterly">季度</el-radio-button>
          <el-radio-button value="halfYear">半年</el-radio-button>
          <el-radio-button value="yearly">年度</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- 图3：各州胴体总重量 -->
    <ChartTableCard
      v-if="chart1WeightOption"
      :title="chart1WeightTitle"
      :option="chart1WeightOption"
      :meta="chart1WeightMeta"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="slaughterMode.weight" size="small">
          <el-radio-button value="absolute">绝对值</el-radio-button>
          <el-radio-button value="share">占比</el-radio-button>
        </el-radio-group>
        <el-radio-group v-model="slaughterFrequency.weight" size="small" style="margin-left: 8px">
          <el-radio-button value="quarterly">季度</el-radio-button>
          <el-radio-button value="halfYear">半年</el-radio-button>
          <el-radio-button value="yearly">年度</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- 图4：各州屠宰场数 -->
    <ChartTableCard
      v-if="chart1UnitsOption"
      :title="chart1UnitsTitle"
      :option="chart1UnitsOption"
      :meta="chart1UnitsMeta"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="slaughterMode.units" size="small">
          <el-radio-button value="absolute">绝对值</el-radio-button>
          <el-radio-button value="share">占比</el-radio-button>
        </el-radio-group>
        <el-radio-group v-model="slaughterFrequency.units" size="small" style="margin-left: 8px">
          <el-radio-button value="quarterly">季度</el-radio-button>
          <el-radio-button value="halfYear">半年</el-radio-button>
          <el-radio-button value="yearly">年度</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- 图5：全国胴体均重趋势 -->
    <ChartTableCard
      v-if="chart6AvgWeightOption"
      title="全国胴体均重趋势"
      :option="chart6AvgWeightOption"
      :meta="{ frequency: '季度', source: 'IBGE', unit: 'kg/头' }"
      height="360px"
    />

    <!-- 图6：分品类屠宰量（累计折线） -->
    <ChartTableCard
      v-if="chart2Option"
      title="分品类屠宰量（累计）"
      :option="chart2Option"
      :meta="{ frequency: '日度', source: 'IPEA', unit: '千头' }"
      height="360px"
    />

    <!-- 图7：分品类屠宰重量 -->
    <ChartTableCard
      v-if="chart3Option"
      title="分品类屠宰重量"
      :option="chart3Option"
      :meta="{ frequency: '日度', source: 'IPEA', unit: '千吨' }"
      height="360px"
    />

    <!-- 图8：各品类屠宰均重 -->
    <ChartTableCard
      v-if="chart4Option"
      title="各品类屠宰均重"
      :option="chart4Option"
      :meta="{ frequency: '日度', source: 'IPEA', unit: 'kg/头' }"
      height="360px"
    />

    <!-- 图9：犊牛 MS 体重（从下游移入，属于育肥阶段生产指标） -->
    <ChartTableCard
      v-if="cepeaBezerroPesoOption"
      title="犊牛 MS 体重"
      :option="cepeaBezerroPesoOption"
      :meta="{ frequency: '日度', source: 'CEPEA', unit: 'kg' }"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BrazilMidstream' })

  import { reactive, computed } from 'vue'
  import type { BrazilAggregatedData, ChartMeta, PriceSeries } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import {
    buildCumulativeLineChart,
    buildMultiLineChart,
    buildStackedLineChart,
    buildAreaChart
  } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: BrazilAggregatedData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 中游屠宰图切换模式 ──

  const slaughterMode = reactive({
    quantity: 'absolute' as 'absolute' | 'share',
    weight: 'absolute' as 'absolute' | 'share',
    units: 'absolute' as 'absolute' | 'share'
  })

  /** 频率切换（每张图独立） */
  const slaughterFrequency = reactive({
    quantity: 'quarterly' as 'quarterly' | 'halfYear' | 'yearly',
    weight: 'quarterly' as 'quarterly' | 'halfYear' | 'yearly',
    units: 'quarterly' as 'quarterly' | 'halfYear' | 'yearly'
  })

  /** 频率标签映射 */
  const frequencyLabels: Record<string, string> = {
    quarterly: '季度',
    halfYear: '半年',
    yearly: '年度'
  }

  // ── 图1a+1d：各州屠宰头数（绝对值 / 占比切换） ──

  const chart1Title = computed(() => {
    const freqLabel = frequencyLabels[slaughterFrequency.quantity]
    const modeLabel = slaughterMode.quantity === 'share' ? '占比' : ''
    return `各州屠宰量${modeLabel}（堆积，分州合计≈全国趋势） — ${freqLabel}`
  })

  const chart1Meta = computed(() => {
    const freqLabel = frequencyLabels[slaughterFrequency.quantity]
    return {
      frequency: freqLabel,
      source: 'IBGE',
      unit: slaughterMode.quantity === 'share' ? '%' : '头'
    }
  })

  const chart1QuantityOption = computed(() => {
    const d = props.data
    if (!d) return null
    const isShare = slaughterMode.quantity === 'share'
    const freq = slaughterFrequency.quantity

    let series: PriceSeries[] = []
    if (isShare) {
      if (freq === 'halfYear') series = d.stateSlaughterQuantityHalfYearShare || []
      else if (freq === 'yearly') series = d.stateSlaughterQuantityYearShare || []
      else series = d.stateSlaughterQuantityShare || []
    } else {
      if (freq === 'halfYear') series = d.stateSlaughterQuantityHalfYear || []
      else if (freq === 'yearly') series = d.stateSlaughterQuantityYear || []
      else series = d.stateSlaughterQuantity || []
    }

    if (!series.length) return null
    const meta: ChartMeta = {
      frequency: frequencyLabels[freq],
      source: 'IBGE',
      unit: isShare ? '%' : '头'
    }
    if (isShare) {
      return buildStackedLineChart(series, chart1Title.value, meta, 0, 100)
    }
    return buildStackedLineChart(series, chart1Title.value, meta)
  })

  // ── 图1b+1e：各州胴体总重量（绝对值 / 占比切换） ──

  const chart1WeightTitle = computed(() => {
    const freqLabel = frequencyLabels[slaughterFrequency.weight]
    const modeLabel = slaughterMode.weight === 'share' ? '占比' : ''
    return `各州胴体总重量${modeLabel}（堆积，分州合计≈全国趋势） — ${freqLabel}`
  })

  const chart1WeightMeta = computed(() => {
    const freqLabel = frequencyLabels[slaughterFrequency.weight]
    return {
      frequency: freqLabel,
      source: 'IBGE',
      unit: slaughterMode.weight === 'share' ? '%' : 'kg'
    }
  })

  const chart1WeightOption = computed(() => {
    const d = props.data
    if (!d) return null
    const isShare = slaughterMode.weight === 'share'
    const freq = slaughterFrequency.weight

    let series: PriceSeries[] = []
    if (isShare) {
      if (freq === 'halfYear') series = d.stateSlaughterWeightHalfYearShare || []
      else if (freq === 'yearly') series = d.stateSlaughterWeightYearShare || []
      else series = d.stateSlaughterWeightShare || []
    } else {
      if (freq === 'halfYear') series = d.stateSlaughterWeightHalfYear || []
      else if (freq === 'yearly') series = d.stateSlaughterWeightYear || []
      else series = d.stateSlaughterWeight || []
    }

    if (!series.length) return null
    const meta: ChartMeta = {
      frequency: frequencyLabels[freq],
      source: 'IBGE',
      unit: isShare ? '%' : 'kg'
    }
    if (isShare) {
      return buildStackedLineChart(series, chart1WeightTitle.value, meta, 0, 100)
    }
    return buildStackedLineChart(series, chart1WeightTitle.value, meta)
  })

  // ── 图1c+1f：各州屠宰场数（绝对值 / 占比切换） ──

  const chart1UnitsTitle = computed(() => {
    const freqLabel = frequencyLabels[slaughterFrequency.units]
    const modeLabel = slaughterMode.units === 'share' ? '占比' : ''
    return `各州屠宰场数${modeLabel}（堆积，分州合计≈全国趋势） — ${freqLabel}`
  })

  const chart1UnitsMeta = computed(() => {
    const freqLabel = frequencyLabels[slaughterFrequency.units]
    return {
      frequency: freqLabel,
      source: 'IBGE',
      unit: slaughterMode.units === 'share' ? '%' : '家'
    }
  })

  const chart1UnitsOption = computed(() => {
    const d = props.data
    if (!d) return null
    const isShare = slaughterMode.units === 'share'
    const freq = slaughterFrequency.units

    let series: PriceSeries[] = []
    if (isShare) {
      if (freq === 'halfYear') series = d.stateSlaughterUnitsHalfYearShare || []
      else if (freq === 'yearly') series = d.stateSlaughterUnitsYearShare || []
      else series = d.stateSlaughterUnitsShare || []
    } else {
      if (freq === 'halfYear') series = d.stateSlaughterUnitsHalfYear || []
      else if (freq === 'yearly') series = d.stateSlaughterUnitsYear || []
      else series = d.stateSlaughterUnits || []
    }

    if (!series.length) return null
    const meta: ChartMeta = {
      frequency: frequencyLabels[freq],
      source: 'IBGE',
      unit: isShare ? '%' : '家'
    }
    if (isShare) {
      return buildStackedLineChart(series, chart1UnitsTitle.value, meta, 0, 100)
    }
    return buildStackedLineChart(series, chart1UnitsTitle.value, meta)
  })

  // ── 图2：分品类屠宰量（4 品类累计折线） ──

  const chart2Option = computed(() => {
    const d = props.data
    if (!d || !d.categoryQuantity.length) return null
    return buildCumulativeLineChart(d.categoryQuantity, '分品类屠宰量（累计）', {
      frequency: '日度',
      source: 'IPEA',
      unit: '千头'
    })
  })

  // ── 图3：分品类屠宰重量（普通多系列折线，非累计） ──

  const chart3Option = computed(() => {
    const d = props.data
    if (!d || !d.categoryWeight.length) return null
    return buildMultiLineChart(d.categoryWeight, '分品类屠宰重量', {
      frequency: '日度',
      source: 'IPEA',
      unit: '千吨'
    })
  })

  // ── 图4：各品类屠宰均重（普通折线，非累计） ──

  const chart4Option = computed(() => {
    const d = props.data
    if (!d || !d.categoryAvgWeight.length) return null
    return buildMultiLineChart(d.categoryAvgWeight, '各品类屠宰均重', {
      frequency: '日度',
      source: 'IPEA',
      unit: 'kg/头'
    })
  })

  // ── 图5：全国屠宰总量 + 胴体总重量双轴折线图 ──

  const chart5NationalDualOption = computed(() => {
    const d = props.data
    if (!d) return null

    const qtySeries = d.nationalSlaughterQuantity?.[0]
    const wtSeries = d.nationalSlaughterWeight?.[0]
    if (!qtySeries?.data?.length && !wtSeries?.data?.length) return null

    // 按日期对齐
    const qtyMap = new Map(qtySeries?.data?.map((p: any) => [p.date, p.value]) || [])
    const wtMap = new Map(wtSeries?.data?.map((p: any) => [p.date, p.value]) || [])

    const allDates = Array.from(new Set([...qtyMap.keys(), ...wtMap.keys()])).sort()
    const isMultiYear = allDates.length > 24

    const qtyData = allDates.map((d) => qtyMap.get(d) ?? null)
    const wtData = allDates.map((d) => wtMap.get(d) ?? null)

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: (params: any) => {
          if (!Array.isArray(params) || !params.length) return ''
          const date = params[0].axisValue ?? ''
          const lines = [`<strong>${date}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            const v = Number(p.value)
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${v.toLocaleString('en-US', { maximumFractionDigits: 0 })}</strong>`
            )
          }
          return lines.join('<br/>')
        }
      },
      legend: {
        data: ['屠宰头数', '胴体总重量'],
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: { rotate: allDates.length > 30 ? 45 : 0 }
      },
      yAxis: [
        {
          type: 'value',
          name: '头数',
          axisLabel: {
            formatter: (v: number) => v.toLocaleString('en-US', { maximumFractionDigits: 0 })
          }
        },
        {
          type: 'value',
          name: '重量 (kg)',
          axisLabel: {
            formatter: (v: number) => v.toLocaleString('en-US', { maximumFractionDigits: 0 })
          }
        }
      ],
      series: [
        {
          name: '屠宰头数',
          type: 'line',
          data: qtyData,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#5B8FF9' },
          itemStyle: { color: '#5B8FF9' },
          emphasis: { focus: 'series' }
        },
        {
          name: '胴体总重量',
          type: 'line',
          yAxisIndex: 1,
          data: wtData,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#F6903D' },
          itemStyle: { color: '#F6903D' },
          emphasis: { focus: 'series' }
        }
      ],
      grid: isMultiYear
        ? { top: 40, right: 80, bottom: 80, left: 60, containLabel: true }
        : { left: 60, right: 80, top: 40, bottom: 60, containLabel: true },
      ...(isMultiYear
        ? {
            dataZoom: [
              {
                type: 'slider',
                start: Math.max(0, Math.round(((allDates.length - 40) / allDates.length) * 100)),
                end: 100,
                bottom: 30,
                height: 16
              },
              {
                type: 'inside',
                start: Math.max(0, Math.round(((allDates.length - 40) / allDates.length) * 100)),
                end: 100
              }
            ]
          }
        : {})
    }
  })

  // ── 图6：全国胴体均重趋势（独立折线图，y轴不从0开始） ──

  const chart6AvgWeightOption = computed(() => {
    const d = props.data
    if (!d) return null

    const qtySeries = d.nationalSlaughterQuantity?.[0]
    const wtSeries = d.nationalSlaughterWeight?.[0]
    if (!qtySeries?.data?.length || !wtSeries?.data?.length) return null

    // 按日期对齐
    const qtyMap = new Map(qtySeries.data.map((p: any) => [p.date, p.value]))
    const wtMap = new Map(wtSeries.data.map((p: any) => [p.date, p.value]))

    const allDates = Array.from(new Set([...qtyMap.keys(), ...wtMap.keys()])).sort()
    const isMultiYear = allDates.length > 24

    const avgWtData = allDates.map((d) => {
      const q = qtyMap.get(d)
      const w = wtMap.get(d)
      if (q == null || w == null || q === 0) return null
      return { date: d, value: w / q }
    })

    return {
      tooltip: {
        trigger: 'axis',
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          if (!p || p.value == null) return ''
          const v = Number(p.value)
          return `<strong>${p.axisValue}</strong><br/>${p.marker} 胴体均重: <strong>${v.toFixed(1)} kg/头</strong>`
        }
      },
      legend: {
        data: ['胴体均重'],
        bottom: 0,
        textStyle: { fontSize: 11 }
      },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: { rotate: allDates.length > 30 ? 45 : 0 }
      },
      yAxis: {
        type: 'value',
        name: 'kg/头',
        scale: true, // y轴不从0开始
        axisLabel: { formatter: (v: number) => v.toFixed(1) }
      },
      series: [
        {
          name: '胴体均重',
          type: 'line',
          data: avgWtData.map((d) => d?.value ?? null),
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#9270CA' },
          itemStyle: { color: '#9270CA' },
          areaStyle: { opacity: 0.08, color: '#9270CA' },
          emphasis: { focus: 'series' }
        }
      ],
      grid: isMultiYear
        ? { top: 40, right: 20, bottom: 80, left: 60, containLabel: true }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      ...(isMultiYear
        ? {
            dataZoom: [
              {
                type: 'slider',
                start: Math.max(0, Math.round(((allDates.length - 40) / allDates.length) * 100)),
                end: 100,
                bottom: 30,
                height: 16
              },
              {
                type: 'inside',
                start: Math.max(0, Math.round(((allDates.length - 40) / allDates.length) * 100)),
                end: 100
              }
            ]
          }
        : {})
    }
  })

  // ── 图9：犊牛 MS 体重（从原 BrazilDownstream 移入，属于育肥阶段生产指标）──

  const cepeaBezerroPesoOption = computed(() => {
    const d = props.data
    if (!d || !d.cepeaBezerroPeso.length) return null
    return buildAreaChart(d.cepeaBezerroPeso, 'CEPEA 犊牛 MS 体重', undefined, {
      frequency: '日度',
      source: 'CEPEA',
      unit: 'kg'
    })
  })

  // ── 图表数量 ──

  const chartCount = computed(() => {
    let n = 0
    if (chart1QuantityOption.value) n++
    if (chart1WeightOption.value) n++
    if (chart1UnitsOption.value) n++
    if (chart2Option.value) n++
    if (chart3Option.value) n++
    if (chart4Option.value) n++
    if (chart5NationalDualOption.value) n++
    if (chart6AvgWeightOption.value) n++
    if (cepeaBezerroPesoOption.value) n++
    return n
  })
</script>
