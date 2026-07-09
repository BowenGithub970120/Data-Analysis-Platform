<template>
  <ChainSection
    chain="regional"
    title="区域冲击 — 牧区影响判断"
    :count="8"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- C1 IOD 印度洋偶极子（正负分色柱状图） -->
    <ChartTableCard
      title="IOD 印度洋偶极子"
      :option="iodOption"
      :meta="CLIMATE_META.iod"
      height="320px"
    />
    <!-- C2 AO/AAO 北极/南极振荡（双折线） -->
    <ChartTableCard
      title="AO / AAO 北极/南极振荡"
      :option="aoAaoOption"
      :meta="CLIMATE_META.aoAao"
      height="320px"
    />
    <!-- C3 NAO 北大西洋振荡 -->
    <ChartTableCard
      title="NAO 北大西洋振荡"
      :option="naoOption"
      :meta="CLIMATE_META.nao"
      height="320px"
    />
    <!-- C4 EA/WR 东大西洋-西俄罗斯模式 -->
    <ChartTableCard
      title="EA/WR 东大西洋-西俄罗斯模式"
      :option="eaWrOption"
      :meta="CLIMATE_META.eaWr"
      height="320px"
    />
    <!-- C5 遥相关 PNA/WP/EPNP（多折线） -->
    <ChartTableCard
      title="北半球遥相关 (PNA / WP / EPNP)"
      :option="teleconnOption"
      :meta="CLIMATE_META.teleconn"
      height="320px"
    />
    <!-- C6 大西洋SST（异常值多折线） -->
    <ChartTableCard
      title="大西洋SST异常 (北/南/热带)"
      :option="atlSstOption"
      :meta="CLIMATE_META.atlSst"
      height="320px"
    />
    <!-- C7 TNA/TSA 大西洋热带异常（双折线） -->
    <ChartTableCard
      title="TNA / TSA 大西洋热带异常"
      :option="tnaTsaOption"
      :meta="CLIMATE_META.tnaTsa"
      height="320px"
    />
    <!-- C8 TNI 热带尼诺指数 -->
    <ChartTableCard
      title="TNI 热带尼诺指数"
      :option="tniOption"
      :meta="CLIMATE_META.tni"
      height="320px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * RegionalSection — 区域冲击信号（哪个牧区受影响）
   * 8 张图：IOD/AO-AAO/NAO/EA-WR/遥相关/大西洋SST/TNA-TSA/TNI
   */
  defineOptions({ name: 'RegionalSection' })

  import { computed } from 'vue'
  import {
    buildAreaChart,
    buildDualLineChart,
    buildMultiLineChart,
    buildSignedBarChart
  } from '@/utils/cattle-global/echarts-builder'
  import { CLIMATE_META } from '@/utils/cattle-global/country-aggregator'
  import ChainSection from './../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import type { ClimateData } from '@/types/cattle-global'

  const props = defineProps<{ data: ClimateData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  // C1 IOD
  const iodOption = computed(() =>
    buildSignedBarChart(props.data.iod, {
      title: 'IOD 印度洋偶极子',
      meta: CLIMATE_META.iod,
      threshold: 0.4,
      yAxisLabel: 'IOD 指数 (℃)'
    })
  )

  // C2 AO/AAO
  const aoAaoOption = computed(() => {
    const aoSeries = props.data.aoAao.map((p) => ({ date: p.date, value: p.ao }))
    const aaoSeries = props.data.aoAao.map((p) => ({ date: p.date, value: p.aao }))
    return buildDualLineChart(
      { name: 'AO 北极振荡', data: aoSeries },
      { name: 'AAO 南极振荡', data: aaoSeries },
      '#3b82f6',
      '#f97316',
      CLIMATE_META.aoAao
    )
  })

  // C3 NAO
  const naoOption = computed(() =>
    buildAreaChart(props.data.nao, 'NAO 指数', '#10b981', CLIMATE_META.nao)
  )

  // C4 EA/WR
  const eaWrOption = computed(() =>
    buildAreaChart(props.data.eaWr, 'EA/WR 指数', '#eab308', CLIMATE_META.eaWr)
  )

  // C5 遥相关
  const teleconnOption = computed(() => {
    const series = [
      {
        name: 'PNA 太平洋-北美',
        data: props.data.teleconn.map((p) => ({ date: p.date, value: p.pna })),
        unit: '指数'
      },
      {
        name: 'WP 西太平洋',
        data: props.data.teleconn.map((p) => ({ date: p.date, value: p.wp })),
        unit: '指数'
      },
      {
        name: 'EPNP 东太平洋-北美',
        data: props.data.teleconn.map((p) => ({ date: p.date, value: p.epnp })),
        unit: '指数'
      }
    ]
    return buildMultiLineChart(series, '北半球遥相关模式', CLIMATE_META.teleconn)
  })

  // C6 大西洋SST（异常值）
  const atlSstOption = computed(() => {
    const series = [
      {
        name: '北大西洋异常',
        data: props.data.atlSst.map((p) => ({ date: p.date, value: p.natlAnom })),
        unit: '℃'
      },
      {
        name: '南大西洋异常',
        data: props.data.atlSst.map((p) => ({ date: p.date, value: p.satlAnom })),
        unit: '℃'
      },
      {
        name: '热带大西洋异常',
        data: props.data.atlSst.map((p) => ({ date: p.date, value: p.tropAnom })),
        unit: '℃'
      }
    ]
    return buildMultiLineChart(series, '大西洋SST异常 (℃)', CLIMATE_META.atlSst)
  })

  // C7 TNA/TSA
  const tnaTsaOption = computed(() => {
    const tnaSeries = props.data.tnaTsa.map((p) => ({ date: p.date, value: p.tna }))
    const tsaSeries = props.data.tnaTsa.map((p) => ({ date: p.date, value: p.tsa }))
    return buildDualLineChart(
      { name: 'TNA 北大西洋热带', data: tnaSeries },
      { name: 'TSA 南大西洋热带', data: tsaSeries },
      '#ef4444',
      '#f97316',
      CLIMATE_META.tnaTsa
    )
  })

  // C8 TNI
  const tniOption = computed(() =>
    buildAreaChart(props.data.tni, 'TNI 指数', '#a855f7', CLIMATE_META.tni)
  )
</script>
