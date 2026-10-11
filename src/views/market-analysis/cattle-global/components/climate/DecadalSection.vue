<template>
  <ChainSection
    chain="decadal"
    title="年代际背景 — PDO/AMO + 全球变暖"
    :count="8"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- PDO/AMO 诊断标签 -->
    <PdoAmoLabel :diagnosis="pdoAmoDiagnosis" :loading="false" />

    <!-- AMO 大西洋多年代际振荡 -->
    <ChartTableCard
      title="AMO 大西洋多年代际振荡"
      :option="amoOption"
      :meta="CLIMATE_META.amo"
      :latest-value="latestAmo"
      height="360px"
    />
    <!-- PDO 太平洋年代际振荡 -->
    <ChartTableCard
      title="PDO 太平洋年代际振荡"
      :option="pdoOption"
      :meta="CLIMATE_META.pdo"
      :latest-value="latestPdo"
      height="360px"
    />
    <!-- 太平洋暖池指数 -->
    <ChartTableCard
      title="太平洋暖池指数"
      :option="pacWarmpoolOption"
      :meta="CLIMATE_META.pacWarmpool"
      :latest-value="latestPacWarmpool"
      height="360px"
    />
    <!-- 西半球暖池面积异常 -->
    <ChartTableCard
      title="西半球暖池面积异常"
      :option="whwpOption"
      :meta="CLIMATE_META.whwp"
      :latest-value="latestWhwp"
      height="360px"
    />
    <!-- 大西洋SST异常 -->
    <ChartTableCard
      title="大西洋SST异常"
      :option="atlSstOption"
      :meta="CLIMATE_META.atlSst"
      :latest-value="latestAtlSst"
      height="360px"
    />
    <!-- 大西洋热带异常 TNA/TSA -->
    <ChartTableCard
      title="大西洋热带异常"
      :option="tnaTsaOption"
      :meta="CLIMATE_META.tnaTsa"
      :latest-value="latestTnaTsa"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  /**
   * DecadalSection — 年代际背景诊断（PDO/AMO + 全球温度 + 大西洋 SST）
   * 1 张诊断卡 + 8 张图
   */
  defineOptions({ name: 'DecadalSection' })

  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import {
    buildAreaChart,
    buildDualLineChart,
    buildMultiLineChart,
    buildMonthlyHeatmap
  } from '@/utils/cattle-global/echarts-builder'
  import { CLIMATE_META } from '@/utils/cattle-global/country-aggregator'
  import { computePdoAmoDiagnosis } from '@/utils/cattle-global/climate-aggregator'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'
  import type { PdoAmoDiagnosis } from '@/utils/cattle-global/climate-aggregator'
  import ChainSection from './../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import PdoAmoLabel from './PdoAmoLabel.vue'
  import type { ClimateData } from '@/types/cattle-global'

  const props = defineProps<{ data: ClimateData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  // ── PDO/AMO 诊断 ──
  const pdoAmoDiagnosis = computed<PdoAmoDiagnosis | null>(() => {
    if (!props.data) return null
    return computePdoAmoDiagnosis(props.data)
  })

  // ── 取 date 最大的那条（防御空洞，不依赖数组末尾）──
  const maxDateItem = <T extends { date: string }>(arr?: T[]): T | null =>
    arr?.length ? arr.reduce((a, b) => (a.date > b.date ? a : b)) : null

  const latestPdo = computed(() => maxDateItem(props.data.pdo)?.value ?? null)
  const latestAmo = computed(() => maxDateItem(props.data.amo)?.value ?? null)
  const latestPacWarmpool = computed(() => maxDateItem(props.data.pacWarmpool)?.value ?? null)
  const latestWhwp = computed(() => maxDateItem(props.data.whwp)?.value ?? null)
  const _latestGistempMonthly = computed(
    () => maxDateItem(props.data?.gistempMonthly)?.value ?? null
  )
  const _latestGistempAnnual = computed(() => {
    const a = props.data?.gistempAnnual
    return a?.length ? a.reduce((x, y) => (x.date > y.date ? x : y)).jones : null
  })
  const latestAtlSst = computed(() => {
    const a = props.data.atlSst
    return a?.length ? a.reduce((x, y) => (x.date > y.date ? x : y)).tropAnom : null
  })
  const latestTnaTsa = computed(() => {
    const a = props.data.tnaTsa
    return a?.length ? a.reduce((x, y) => (x.date > y.date ? x : y)).tna : null
  })

  // ── 图表 options ──
  const amoOption = computed(() =>
    buildAreaChart(props.data.amo, 'AMO 指数', '#e67e22', CLIMATE_META.amo)
  )
  const pdoOption = computed(() =>
    buildAreaChart(props.data.pdo, 'PDO 指数', '#8b5cf6', CLIMATE_META.pdo)
  )
  const pacWarmpoolOption = computed(() =>
    buildAreaChart(props.data.pacWarmpool, '暖池指数', '#3b82f6', CLIMATE_META.pacWarmpool)
  )
  const whwpOption = computed(() =>
    buildAreaChart(props.data.whwp, '暖池面积异常', '#06b6d4', CLIMATE_META.whwp)
  )

  // 月度热力图
  const _gistempMonthlyOption = computed<EChartsCoreOption>(() =>
    buildMonthlyHeatmap(props.data.gistempMonthly, '温度异常 (℃)', CLIMATE_META.gistempMonthly)
  )

  // 年均趋势
  const _gistempAnnualOption = computed<EChartsCoreOption>(() => {
    const d = props.data.gistempAnnual
    if (!d.length) return {}
    // 年度数据：x 轴用年份，tooltip 只显示年份
    const years = d.map((p) => String(p.date).slice(0, 4))
    const jones = d.map((p) => p.jones)
    const dn = d.map((p) => p.dn)
    return {
      title: { text: '全球年均温度异常', left: 'center', textStyle: { fontSize: 14 } },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        formatter: (params: any) => {
          const year = params[0]?.axisValue ?? ''

          const lines = params.map(
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            (p: any) =>
              `<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${p.color};margin-right:6px;"></span>${p.seriesName}: ${p.value?.toFixed(2)}℃`
          )
          return `<strong>${formatTooltipDate(String(year), years)}</strong><br/>${lines.join('<br/>')}`
        }
      },
      legend: {
        data: ['Jones 方法（英国气象局）', 'DN 方法（美国 NOAA）'],
        bottom: 30,
        textStyle: { fontSize: 11 }
      },
      xAxis: {
        type: 'category',
        data: years,
        axisLabel: {
          rotate: years.length > 30 ? 45 : 0,
          interval: (index: number) => Number(years[index]) % 10 === 0,
          formatter: (value: string) => formatXAxisDate(value, years)
        }
      },
      yAxis: { type: 'value', name: '℃' },
      series: [
        {
          name: 'Jones 方法（英国气象局）',
          type: 'line',
          data: jones,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: getCssVar('--art-error') || '#ef4444' },
          itemStyle: { color: getCssVar('--art-error') || '#ef4444' },
          markLine: {
            symbol: 'none',
            silent: true,
            data: [
              {
                yAxis: 1.0,
                lineStyle: { color: getCssVar('--art-warning') || '#f59e0b', type: 'dashed' },
                label: { formatter: '+1.0℃' }
              },
              {
                yAxis: 1.5,
                lineStyle: { color: getCssVar('--art-danger') || '#dc2626', type: 'dashed' },
                label: { formatter: '+1.5℃' }
              }
            ]
          }
        },
        {
          name: 'DN 方法（美国 NOAA）',
          type: 'line',
          data: dn,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: getCssVar('--art-info') || '#3b82f6' },
          itemStyle: { color: getCssVar('--art-info') || '#3b82f6' }
        }
      ],
      grid: { left: 60, right: 20, top: 40, bottom: 60, containLabel: true }
    }
  })

  // 大西洋SST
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

  // TNA/TSA
  const tnaTsaOption = computed(() => {
    const tna = props.data.tnaTsa.map((p) => ({ date: p.date, value: p.tna }))
    const tsa = props.data.tnaTsa.map((p) => ({ date: p.date, value: p.tsa }))
    return buildDualLineChart(
      { name: '北大西洋热带 (TNA)', data: tna },
      { name: '南大西洋热带 (TSA)', data: tsa },
      '#ef4444',
      '#f97316',
      CLIMATE_META.tnaTsa
    )
  })
</script>
