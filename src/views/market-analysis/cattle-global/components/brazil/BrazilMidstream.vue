<template>
  <ChainSection
    chain="midstream"
    title="中游 — 屠宰与生产"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 图1a+1d：各州屠宰头数（绝对值/占比切换） -->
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

    <!-- 图1b+1e：各州胴体总重量（绝对值/占比切换） -->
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

    <!-- 图1c+1f：各州屠宰场数（绝对值/占比切换） -->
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

    <!-- 图2：分品类屠宰量（4 品类累计折线） -->
    <ChartTableCard
      v-if="chart2Option"
      title="分品类屠宰量（累计）"
      :option="chart2Option"
      :meta="{ frequency: '日度', source: 'IPEA', unit: '千头' }"
      height="360px"
    />

    <!-- 图3：分品类屠宰重量（普通多系列折线） -->
    <ChartTableCard
      v-if="chart3Option"
      title="分品类屠宰重量"
      :option="chart3Option"
      :meta="{ frequency: '日度', source: 'IPEA', unit: '千吨' }"
      height="360px"
    />

    <!-- 图4：各品类屠宰均重（普通折线，非累计） -->
    <ChartTableCard
      v-if="chart4Option"
      title="各品类屠宰均重"
      :option="chart4Option"
      :meta="{ frequency: '日度', source: 'IPEA', unit: 'kg/头' }"
      height="360px"
    />

    <!-- 图5a：全国屠宰总量趋势（IBGE slaughter_monthly） -->
    <ChartTableCard
      v-if="chart5NationalQuantityOption"
      title="全国屠宰总量趋势"
      :option="chart5NationalQuantityOption"
      :meta="{ frequency: '季度', source: 'IBGE', unit: '头' }"
      height="360px"
    />

    <!-- 图5b：全国胴体总重量趋势（IBGE slaughter_monthly） -->
    <ChartTableCard
      v-if="chart5NationalWeightOption"
      title="全国胴体总重量趋势"
      :option="chart5NationalWeightOption"
      :meta="{ frequency: '季度', source: 'IBGE', unit: 'kg' }"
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
    buildStackedLineChart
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
    return `各州屠宰头数${modeLabel}（堆积，分州合计≈全国趋势） — ${freqLabel}`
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

  // ── 图5a：全国屠宰总量趋势（IBGE slaughter_monthly） ──

  const chart5NationalQuantityOption = computed(() => {
    const d = props.data
    if (!d || !d.nationalSlaughterQuantity.length) return null
    return buildMultiLineChart(d.nationalSlaughterQuantity, '全国屠宰总量趋势', {
      frequency: '季度',
      source: 'IBGE',
      unit: '头'
    })
  })

  // ── 图5b：全国胴体总重量趋势（IBGE slaughter_monthly） ──

  const chart5NationalWeightOption = computed(() => {
    const d = props.data
    if (!d || !d.nationalSlaughterWeight.length) return null
    return buildMultiLineChart(d.nationalSlaughterWeight, '全国胴体总重量趋势', {
      frequency: '季度',
      source: 'IBGE',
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
    if (chart5NationalQuantityOption.value) n++
    if (chart5NationalWeightOption.value) n++
    return n
  })
</script>
