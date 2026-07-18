<template>
  <ChainSection
    chain="slaughter"
    title="S3 屠宰"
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

    <!-- 图6：各品类屠宰头数 -->
    <ChartTableCard
      v-if="chart2Option"
      title="各品类屠宰头数"
      :option="chart2Option"
      :meta="{ frequency: '日度', source: 'IPEA', unit: '千头' }"
      height="360px"
    />

    <!-- 图7：各品类屠宰重量 -->
    <ChartTableCard
      v-if="chart3Option"
      title="各品类屠宰重量"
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
    chart1Title,
    chart1Meta,
    chart1QuantityOption,
    chart1WeightTitle,
    chart1WeightMeta,
    chart1WeightOption,
    chart1UnitsTitle,
    chart1UnitsMeta,
    chart1UnitsOption,
    chart2Option,
    chart3Option,
    chart4Option,
    chart5NationalDualOption,
    chart6AvgWeightOption,
    cepeaBezerroPesoOption,
    chartCount
  } = useBrazilMidstreamCharts(() => props.data)
</script>
