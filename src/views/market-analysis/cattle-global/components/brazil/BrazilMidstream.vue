<template>
  <ChainSection
    chain="slaughter"
    title="S3 屠宰"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 图1：各州屠宰量/胴体总重量/均重（堆积折线，明细叠加即总量，头/吨/吨每头三模式切换） -->
    <ChartTableCard
      v-if="stateChartOption"
      :title="stateChartTitle"
      :option="stateChartOption"
      :meta="stateChartMeta"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="stateChartUnit" size="small">
          <el-radio-button value="head">头</el-radio-button>
          <el-radio-button value="ton">吨</el-radio-button>
          <el-radio-button value="tonPerHead">吨/头</el-radio-button>
        </el-radio-group>
        <el-radio-group v-model="slaughterMode.state" size="small" style="margin-left: 8px">
          <el-radio-button value="absolute">绝对值</el-radio-button>
          <el-radio-button value="share">占比</el-radio-button>
        </el-radio-group>
        <el-radio-group v-model="slaughterFrequency.state" size="small" style="margin-left: 8px">
          <el-radio-button value="quarterly">季度</el-radio-button>
          <el-radio-button value="halfYear">半年</el-radio-button>
          <el-radio-button value="yearly">年度</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- 图2：各州屠宰场数 -->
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

    <!-- 各品类屠宰量（合并：吨/头/吨头比） -->
    <ChartTableCard
      v-if="categoryOption"
      :title="categoryTitle"
      :option="categoryOption"
      :meta="categoryMeta"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="categoryUnit" size="small">
          <el-radio-button value="ton">吨</el-radio-button>
          <el-radio-button value="head">头</el-radio-button>
          <el-radio-button value="tonPerHead">吨/头</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- 图9：犊牛 MS 体重（从下游移入，属于育肥阶段生产指标） -->
    <ChartTableCard
      v-if="cepeaBezerroPesoOption"
      title="犊牛 MS 体重"
      :option="cepeaBezerroPesoOption"
      :meta="{
        frequency: '日度',
        source: 'CEPEA',
        unit: 'kg',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      height="360px"
    />

    <!-- 图10：牛生皮收购量（IBGE 1088，季度，用于鞣制）+ 申报企业数（右轴） -->
    <ChartTableCard
      v-if="cattleHidesOption"
      title="牛生皮收购量"
      :option="cattleHidesOption"
      :meta="{
        frequency: '季度',
        source: 'IBGE（Pesquisa Trimestral do Couro, 表 1088）',
        unit: 'Unidades（左轴）+ 家（右轴）',
        updateFrequency: '季度（滞后约 1 个季度）'
      }"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BrazilMidstream' })

  import type { BrazilAggregatedData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { useBrazilMidstreamCharts } from '@/views/market-analysis/cattle-global/composables/use-brazil-midstream-charts'

  const props = defineProps<{
    data: BrazilAggregatedData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const {
    slaughterMode,
    slaughterFrequency,
    stateChartUnit,
    stateChartTitle,
    stateChartMeta,
    stateChartOption,
    chart1UnitsTitle,
    chart1UnitsMeta,
    chart1UnitsOption,
    categoryUnit,
    categoryTitle,
    categoryMeta,
    categoryOption,
    cepeaBezerroPesoOption,
    cattleHidesOption,
    chartCount
  } = useBrazilMidstreamCharts(() => props.data)
</script>
