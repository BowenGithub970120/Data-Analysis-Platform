<template>
  <ChainSection
    chain="regional"
    title="IOD — 印度洋偶极子"
    :count="1"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- IOD 相位诊断卡片 -->
    <IodPhaseCard :diagnosis="iodDiag" :loading="false" />

    <!-- DMI 时序图 -->
    <ChartTableCard
      title="DMI 印度洋偶极子指数"
      :option="dmiOption"
      :meta="CLIMATE_META.iod"
      :latest-value="latestDmi"
      height="320px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
defineOptions({ name: 'IodSection' })

import { computed } from 'vue'
import { buildAreaChart } from '@/utils/cattle-global/echarts-builder'
import { CLIMATE_META } from '@/utils/cattle-global/country-aggregator'
import { computeIodDiagnosis } from '@/utils/cattle-global/climate-aggregator'
import type { IodDiagnosis } from '@/utils/cattle-global/climate-aggregator'
import ChainSection from './../charts/ChainSection.vue'
import ChartTableCard from '../../../_shared/ChartTableCard.vue'
import IodPhaseCard from './IodPhaseCard.vue'
import type { ClimateData } from '@/types/cattle-global'

const props = defineProps<{ data: ClimateData; open: boolean }>()
defineEmits<{ 'update:open': [v: boolean] }>()

const iodDiag = computed<IodDiagnosis | null>(() => computeIodDiagnosis(props.data))

const latestDmi = computed(() => {
  const arr = props.data.iod
  return arr?.length ? arr[arr.length - 1].value : null
})

const dmiOption = computed(() =>
  buildAreaChart(props.data.iod, 'DMI 指数', '#f97316', CLIMATE_META.iod)
)
</script>
