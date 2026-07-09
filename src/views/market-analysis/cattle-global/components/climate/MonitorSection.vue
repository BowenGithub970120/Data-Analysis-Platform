<template>
  <ChainSection
    chain="monitor"
    title="高频监测 — MJO + OLR"
    :count="2"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- E1 MJO 200hPa 速度势（经度×时间热力图） -->
    <ChartTableCard
      title="MJO 200hPa 速度势（经度×时间）"
      :option="mjoVp200Option"
      :meta="CLIMATE_META.mjoVp200"
      height="420px"
    />
    <!-- E2 OLR 射出长波辐射 -->
    <ChartTableCard
      title="OLR 射出长波辐射（赤道）"
      :option="olrOption"
      :meta="CLIMATE_META.olr"
      height="320px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * MonitorSection — 高频监测（MJO + OLR，默认折叠）
   * 2 张图：MJO 经度×时间热力图 + OLR 面积图
   */
  defineOptions({ name: 'MonitorSection' })

  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import { buildAreaChart, buildLongitudeTimeHeatmap } from '@/utils/cattle-global/echarts-builder'
  import { CLIMATE_META } from '@/utils/cattle-global/country-aggregator'
  import ChainSection from './../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import type { ClimateData } from '@/types/cattle-global'

  const props = defineProps<{ data: ClimateData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  // E1 MJO 经度×时间热力图
  const mjoVp200Option = computed<EChartsCoreOption>(() =>
    buildLongitudeTimeHeatmap(props.data.mjoVp200, {
      title: 'MJO 200hPa 速度势（负值=上升运动/对流增强）',
      meta: CLIMATE_META.mjoVp200
    })
  )

  // E2 OLR 面积图
  const olrOption = computed<EChartsCoreOption>(() =>
    buildAreaChart(props.data.olr, 'OLR 异常 (W/m²)', '#f97316', CLIMATE_META.olr)
  )
</script>
