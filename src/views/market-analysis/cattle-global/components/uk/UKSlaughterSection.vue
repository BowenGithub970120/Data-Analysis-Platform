<!--
  UKSlaughterSection — 英国 S3 屠宰段
  展示 UK 屠宰趋势：总体/按类别/按地区 维度切换
-->
<template>
  <ChainSection
    chain="slaughter"
    title="S3 屠宰"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <ChartTableCard
      v-if="dimensionOption"
      title="屠宰趋势"
      :option="dimensionOption"
      :meta="{ frequency: '月度', source: 'Defra/AHDB', unit: '头' }"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="dimensionMode" size="small">
          <el-radio-button value="overall">总体</el-radio-button>
          <el-radio-button value="category">按类别</el-radio-button>
          <el-radio-button value="region">按地区</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'UKSlaughterSection' })

  import { toRef } from 'vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { useUKMidstreamCharts } from '../../composables/use-uk-charts'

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

  const { dimensionMode, dimensionOption, chartCount } = useUKMidstreamCharts(
    toRef(() => props.data)
  )
</script>
