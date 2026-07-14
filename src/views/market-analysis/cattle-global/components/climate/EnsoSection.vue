<template>
  <ChainSection
    chain="enso"
    title="主信号 — ENSO 状态判断"
    :count="5"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- ENSO 状态诊断摘要卡片 -->
    <EnsoPhaseCard :diagnosis="ensoDiagnosis" :loading="false" />

    <!-- A1 ONI 海洋尼诺指数（正负分色柱状图，±0.5 阈值） -->
    <ChartTableCard
      title="ONI 海洋尼诺指数"
      :option="oniOption"
      :meta="CLIMATE_META.oni"
      :latest-value="latestOni"
      height="320px"
    />
    <!-- A2 SOI 南方涛动指数（双柱：原始+三月滑动平均） -->
    <ChartTableCard
      title="SOI 南方涛动指数"
      :option="soiOption"
      :meta="CLIMATE_META.soi"
      :latest-value="latestSoi"
      height="320px"
    />
    <!-- A3 MEI 多变量ENSO指数（±0.5 阈值） -->
    <ChartTableCard
      title="MEI 多变量ENSO指数"
      :option="meiOption"
      :meta="CLIMATE_META.mei"
      :latest-value="latestMei"
      height="320px"
    />
    <!-- A4 Niño各区SST月度（4 区多折线） -->
    <ChartTableCard
      title="Niño各区SST"
      :option="ninoSstAnomOption"
      :meta="CLIMATE_META.ninoSst"
      :latest-value="latestNinoSst"
      height="320px"
    />
    <!-- A5 Niño各区SST周度（带 select 选择区） -->
    <ChartTableCard
      title="Niño各区SST"
      :option="ninoWeeklyOption"
      :meta="CLIMATE_META.ninoWeekly"
      :latest-value="latestNinoWeekly"
      height="320px"
    >
      <template #actions>
        <ElSelect v-model="selectedRegion" size="small" style="width: 130px; margin-right: 6px">
          <ElOption v-for="r in NINO_REGIONS" :key="r.key" :label="r.label" :value="r.key" />
        </ElSelect>
      </template>
    </ChartTableCard>
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * EnsoSection — 气候主信号 ENSO 状态判断（5 张图）
   * 核心：ONI/SOI/MEI 交叉验证，Niño 4 区 SST 周度高频监测
   */
  defineOptions({ name: 'EnsoSection' })

  import { ref, computed, shallowRef, watch } from 'vue'
  import {
    buildAreaChart,
    buildMultiLineChart,
    buildSignedBarChart
  } from '@/utils/cattle-global/echarts-builder'
  import { CLIMATE_META, NINO_REGIONS } from '@/utils/cattle-global/country-aggregator'
  import { computeEnsoDiagnosis } from '@/utils/cattle-global/climate-aggregator'
  import ChainSection from './../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import EnsoPhaseCard from './EnsoPhaseCard.vue'
  import type { ClimateData, EnsoDiagnosis } from '@/types/cattle-global'

  const props = defineProps<{ data: ClimateData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  // ── ENSO 诊断 ──
  const ensoDiagnosis = computed<EnsoDiagnosis | null>(() => {
    if (!props.data) return null
    return computeEnsoDiagnosis(props.data)
  })

  // ── A5 周度区域选择（默认显示 Niño 3.4，ENSO 官方判定基准）──
  const selectedRegion = ref<(typeof NINO_REGIONS)[number]['key']>('nino34')

  // ── 最新值计算 ──
  const latestOni = computed(() => {
    const arr = props.data.oni
    return arr?.length ? arr[arr.length - 1].value : null
  })
  const latestSoi = computed(() => {
    const arr = props.data.soi
    return arr?.length ? arr[arr.length - 1].value : null
  })
  const latestMei = computed(() => {
    const arr = props.data.mei
    return arr?.length ? arr[arr.length - 1].value : null
  })
  const latestNinoSst = computed(() => {
    const arr = props.data.ninoSstAnom
    return arr?.length ? arr[arr.length - 1].nino34 : null
  })
  const latestNinoWeekly = computed(() => {
    const arr = props.data.ninoWeekly
    return arr?.length ? arr[arr.length - 1].nino34 : null
  })

  // ── A1 ONI：正负分色柱状图（±0.5 阈值）──
  const oniOption = computed(() =>
    buildSignedBarChart(props.data.oni, {
      title: 'ONI 海洋尼诺指数',
      meta: CLIMATE_META.oni,
      threshold: 0.5,
      yAxisLabel: 'SST异常 (℃)'
    })
  )

  // ── A2 SOI：双柱（原始 + 3月滑动平均）──
  // SOI 与 ENSO 反向：SOI<-8=厄尔尼诺，SOI>+8=拉尼娜。沿用 buildSignedBarChart 配色（红=正=拉尼娜，绿=负=厄尔尼诺）
  const soiOption = computed(() => {
    const merged = props.data.soi.map((p) => ({ date: p.date, value: p.value }))
    return buildSignedBarChart(merged, {
      title: 'SOI 南方涛动指数',
      meta: CLIMATE_META.soi,
      threshold: 8,
      yAxisLabel: 'SOI 指数',
      positiveColor: '#22c55e', // SOI正=拉尼娜=绿
      negativeColor: '#ef4444' // SOI负=厄尔尼诺=红
    })
  })

  // ── A3 MEI：正负分色柱状图（±0.5 阈值）──
  const meiOption = computed(() =>
    buildSignedBarChart(props.data.mei, {
      title: 'MEI 多变量ENSO指数',
      meta: CLIMATE_META.mei,
      threshold: 0.5,
      yAxisLabel: 'MEI 指数'
    })
  )

  // ── A4 Niño各区SST（异常值）多折线 ──
  const ninoSstAnomOption = computed(() => {
    const series = (['nino12', 'nino3', 'nino34', 'nino4'] as const).map((k) => ({
      name: NINO_REGIONS.find((r) => r.key === k)?.label ?? k,
      data: props.data.ninoSstAnom.map((p) => ({ date: p.date, value: p[k] })),
      unit: '℃'
    }))
    return buildMultiLineChart(series, 'Niño各区SST异常 (℃)', CLIMATE_META.ninoSst)
  })

  // ── A5 Niño各区SST周度：按选中区显示（用 area 增强趋势感）──
  const ninoWeeklyOption = computed(() => {
    const k = selectedRegion.value
    const regionLabel = NINO_REGIONS.find((r) => r.key === k)?.label ?? k
    const points = props.data.ninoWeekly.map((p) => ({ date: p.date, value: p[k] }))
    return buildAreaChart(points, `${regionLabel} 异常 (℃)`, '#ef4444', CLIMATE_META.ninoWeekly)
  })
</script>
