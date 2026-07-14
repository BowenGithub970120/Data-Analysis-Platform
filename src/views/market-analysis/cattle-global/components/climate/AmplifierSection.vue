<template>
  <ChainSection
    chain="amplifier"
    title="放大/衰减 — PDO + 暖池"
    :count="3"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- PDO/AMO 背景标签 -->
    <PdoAmoLabel :diagnosis="pdoAmoDiagnosis" :loading="false" />

    <!-- B1 PDO 太平洋年代际振荡 -->
    <ChartTableCard
      title="PDO 太平洋年代际振荡"
      :option="pdoOption"
      :meta="CLIMATE_META.pdo"
      :latest-value="latestPdo"
      height="320px"
    />
    <!-- B2 太平洋暖池指数 -->
    <ChartTableCard
      title="太平洋暖池指数"
      :option="pacWarmpoolOption"
      :meta="CLIMATE_META.pacWarmpool"
      :latest-value="latestPacWarmpool"
      height="320px"
    />
    <!-- B3 西半球暖池面积异常 -->
    <ChartTableCard
      title="西半球暖池面积异常"
      :option="whwpOption"
      :meta="CLIMATE_META.whwp"
      :latest-value="latestWhwp"
      height="320px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * AmplifierSection — 放大/衰减信号（PDO + 暖池）
   * 3 张图：PDO、太平洋暖池、西半球暖池
   */
  defineOptions({ name: 'AmplifierSection' })

  import { computed } from 'vue'
  import { buildAreaChart } from '@/utils/cattle-global/echarts-builder'
  import { CLIMATE_META } from '@/utils/cattle-global/country-aggregator'
  import { computePdoAmoDiagnosis } from '@/utils/cattle-global/climate-aggregator'
  import type { PdoAmoDiagnosis } from '@/utils/cattle-global/climate-aggregator'
  import ChainSection from './../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import PdoAmoLabel from './PdoAmoLabel.vue'
  import type { ClimateData } from '@/types/cattle-global'

  const props = defineProps<{ data: ClimateData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  const pdoAmoDiagnosis = computed<PdoAmoDiagnosis | null>(() => {
    if (!props.data) return null
    return computePdoAmoDiagnosis(props.data)
  })

  const latestPdo = computed(() => {
    const arr = props.data.pdo
    return arr?.length ? arr[arr.length - 1].value : null
  })
  const latestPacWarmpool = computed(() => {
    const arr = props.data.pacWarmpool
    return arr?.length ? arr[arr.length - 1].value : null
  })
  const latestWhwp = computed(() => {
    const arr = props.data.whwp
    return arr?.length ? arr[arr.length - 1].value : null
  })

  const pdoOption = computed(() =>
    buildAreaChart(props.data.pdo, 'PDO 指数', '#8b5cf6', CLIMATE_META.pdo)
  )
  const pacWarmpoolOption = computed(() =>
    buildAreaChart(props.data.pacWarmpool, '暖池指数', '#3b82f6', CLIMATE_META.pacWarmpool)
  )
  const whwpOption = computed(() =>
    buildAreaChart(props.data.whwp, '暖池面积异常', '#06b6d4', CLIMATE_META.whwp)
  )
</script>
