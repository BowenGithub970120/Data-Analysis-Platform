<template>
  <ChainSection
    chain="tropical"
    title="热带主驱动 — ENSO + IOD 联合诊断"
    :count="11"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- ENSO 诊断卡片 -->
    <EnsoPhaseCard :diagnosis="ensoDiagnosis" :loading="false" />

    <!-- IOD 诊断卡片 -->
    <IodPhaseCard :diagnosis="iodDiag" :loading="false" />

    <!-- 叠加态判断卡片 -->
    <el-card class="tropical-section__superposition-card" shadow="hover">
      <div class="tropical-section__superposition-header">
        <span class="tropical-section__superposition-title">🔄 ENSO × IOD 叠加态诊断</span>
      </div>
      <div class="tropical-section__superposition-body">
        <p class="tropical-section__superposition-summary">{{ superpositionDiag?.summary }}</p>
        <div v-if="superpositionDiag" class="tropical-section__superposition-regions">
          <div
            v-for="(effect, region) in superpositionDiag.climateEffects"
            :key="region"
            class="tropical-section__superposition-region"
          >
            <span class="tropical-section__superposition-region-name">{{
              regionLabel(region)
            }}</span>
            <el-tag :type="effectTagType(effect.level)" size="small">{{
              effect.description
            }}</el-tag>
          </div>
        </div>
      </div>
    </el-card>

    <!-- A1 ONI 海洋尼诺指数 -->
    <ChartTableCard
      title="ONI 海洋尼诺指数"
      :option="oniOption"
      :meta="CLIMATE_META.oni"
      :latest-value="latestOni"
      height="320px"
    />
    <!-- A1b RONI 相对海洋尼诺指数 -->
    <ChartTableCard
      title="RONI 相对海洋尼诺指数"
      :option="roniOption"
      :meta="CLIMATE_META.roni"
      :latest-value="latestRoni"
      height="320px"
    />
    <!-- A2 SOI 南方涛动指数（月频/日频切换） -->
    <ChartTableCard
      title="SOI 南方涛动指数"
      :option="soiOption"
      :meta="soiMeta"
      :latest-value="latestSoi"
      height="320px"
    >
      <template #title-extra>
        <div class="control-group">
          <span class="control-label">频率：</span>
          <el-radio-group v-model="soiFrequency" size="small">
            <el-radio-button value="monthly">月频</el-radio-button>
            <el-radio-button value="daily">日频</el-radio-button>
          </el-radio-group>
        </div>
      </template>
    </ChartTableCard>
    <!-- A3 MEI 多变量ENSO指数 -->
    <ChartTableCard
      title="MEI 多变量ENSO指数"
      :option="meiOption"
      :meta="CLIMATE_META.mei"
      :latest-value="latestMei"
      height="320px"
    />
    <!-- A4 Niño各区SST月度 -->
    <ChartTableCard
      title="Niño各区SST 月度"
      :option="ninoSstAnomOption"
      :meta="CLIMATE_META.ninoSst"
      :latest-value="latestNinoSst"
      height="320px"
    />
    <!-- A5 Niño各区SST周度 -->
    <ChartTableCard
      title="Niño各区SST 周度"
      :option="ninoWeeklyOption"
      :meta="CLIMATE_META.ninoWeekly"
      :latest-value="latestNinoWeekly"
      height="320px"
    />
    <!-- IOD 周度指数 (BOM) — 主分析 -->
    <ChartTableCard
      title="IOD 周度指数 — 主分析"
      :option="iodWeeklyOption"
      :meta="CLIMATE_META.iodWeekly"
      :latest-value="latestIodWeekly"
      height="320px"
    />
    <!-- DMI 印度洋偶极子指数 (月度 · 验证参考) -->
    <ChartTableCard
      title="DMI 印度洋偶极子指数 (月度 · 验证参考)"
      :option="dmiOption"
      :meta="CLIMATE_META.iod"
      :latest-value="latestDmi"
      height="320px"
    />
    <!-- TNI 热带尼诺指数 -->
    <ChartTableCard
      title="TNI 热带尼诺指数"
      :option="tniOption"
      :meta="CLIMATE_META.tni"
      :latest-value="latestTni"
      height="320px"
    />
    <!-- BOM Niño-3.4 SST 距平 (NOAA CPC ERSSTv5 替代源，BOM 判定口径) -->
    <ChartTableCard
      title="Niño-3.4 SST 距平 — NOAA CPC (BOM 口径)"
      :option="nino34BomOption"
      :meta="CLIMATE_META.nino34Bom"
      :latest-value="latestNino34Bom"
      height="320px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  /**
   * TropicalSection — 热带主驱动诊断（ENSO + IOD 联合）
   * 3 张诊断卡（ENSO/IOD/叠加态）+ 9 张图（ONI/SOI/MEI/Niño SST 月/Niño SST 周/DMI/TNI/BOM Niño-3.4）
   */
  defineOptions({ name: 'TropicalSection' })

  import { computed, ref } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import {
    buildAreaChart,
    buildMultiLineChart,
    buildSignedBarChart
  } from '@/utils/cattle-global/echarts-builder'
  import {
    ZOOM_GRID,
    createDataZoom,
    formatAxisValue,
    formatTooltipDate,
    formatTooltipValue,
    formatXAxisLabels,
    climateXAxisFormatter
  } from '@/utils/cattle-global/echarts/common'
  import { CLIMATE_META, NINO_REGIONS } from '@/utils/cattle-global/country-aggregator'
  import {
    computeEnsoDiagnosis,
    computeIodDiagnosis,
    computeSuperpositionDiagnosis
  } from '@/utils/cattle-global/climate-aggregator'
  import ChainSection from './../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import EnsoPhaseCard from './EnsoPhaseCard.vue'
  import IodPhaseCard from './IodPhaseCard.vue'
  import type { ClimateData, ClimatePoint, EnsoDiagnosis } from '@/types/cattle-global'
  import type { IodDiagnosis } from '@/utils/cattle-global/climate-aggregator'

  const props = defineProps<{ data: ClimateData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  // ── ENSO 诊断 ──
  const ensoDiagnosis = computed<EnsoDiagnosis | null>(() => {
    if (!props.data) return null
    return computeEnsoDiagnosis(props.data)
  })

  // ── IOD 诊断 ──
  const iodDiag = computed<IodDiagnosis | null>(() => computeIodDiagnosis(props.data))

  // ── 叠加态诊断 ──
  const superpositionDiag = computed(() => {
    const e = ensoDiagnosis.value
    const i = iodDiag.value
    if (!e || !i) return null
    return computeSuperpositionDiagnosis(e, i)
  })

  // ── 区域中文名映射 ──
  const REGION_LABELS: Record<string, string> = {
    tropical_pacific: '热带太平洋',
    indian_ocean: '印度洋',
    maritime_continent: '海洋大陆',
    east_asia: '东亚',
    north_america: '北美'
  }
  const regionLabel = (key: string) => REGION_LABELS[key] || key

  // ── 效应等级 → el-tag type ──
  const effectTagType = (level: string): 'danger' | 'warning' | 'success' | 'info' | 'primary' => {
    const map: Record<string, 'danger' | 'warning' | 'success' | 'info' | 'primary'> = {
      strong_enhance: 'danger',
      enhance: 'warning',
      neutral: 'info',
      suppress: 'success',
      strong_suppress: 'primary',
      mixed: 'info'
    }
    return map[level] || 'info'
  }

  // ── 最新值（取 date 最大的那条，防御数据空洞）──
  const maxDateItem = <T extends { date: string }>(arr?: T[]): T | null =>
    arr?.length ? arr.reduce((a, b) => (a.date > b.date ? a : b)) : null

  const latestOni = computed(() => maxDateItem(props.data.oni)?.value ?? null)
  const latestRoni = computed(() => maxDateItem(props.data.roni)?.value ?? null)
  /** 最新 SOI：月频取 Long Paddock（与左轴/阈值 ±8 一致）；日频取 soiDaily */
  const latestSoi = computed(() => {
    if (soiFrequency.value === 'daily') return maxDateItem(props.data.soiDaily)?.value ?? null
    return maxDateItem(props.data.soiLpMonthly)?.value ?? null
  })
  const latestMei = computed(() => maxDateItem(props.data.mei)?.value ?? null)
  const latestNinoSst = computed(() => {
    const a = props.data.ninoSstAnom
    return a?.length ? a.reduce((x, y) => (x.date > y.date ? x : y)).nino34 : null
  })
  const latestNinoWeekly = computed(() => {
    const a = props.data.ninoWeekly
    return a?.length ? a.reduce((x, y) => (x.date > y.date ? x : y)).nino34 : null
  })
  const latestDmi = computed(() => maxDateItem(props.data.iod)?.value ?? null)
  const latestTni = computed(() => maxDateItem(props.data.tni)?.value ?? null)
  const latestNino34Bom = computed(() => maxDateItem(props.data.nino34Bom)?.value ?? null)

  // ── 图表 options ──
  const oniOption = computed(() =>
    buildSignedBarChart(props.data.oni, {
      title: 'ONI 海洋尼诺指数',
      meta: CLIMATE_META.oni,
      threshold: 0.5,
      yAxisLabel: 'SST异常 (℃)'
    })
  )
  const roniOption = computed(() =>
    buildSignedBarChart(props.data.roni, {
      title: 'RONI 相对海洋尼诺指数',
      meta: CLIMATE_META.roni,
      threshold: 0.5,
      yAxisLabel: 'SST异常 (℃)'
    })
  )
  // ── SOI 月频/日频切换（默认月频，保持现状）──
  const soiFrequency = ref<'monthly' | 'daily'>('monthly')

  /** SOI 日频 meta（Long Paddock QLD Gov） */
  const soiDailyMeta = {
    frequency: '日度',
    updateFrequency: '每日更新（Long Paddock 发布）',
    source: 'Long Paddock (QLD Gov)',
    unit: '指数'
  }

  /** SOI 卡片 meta：月频=Long Paddock（双源同图说明），日频=Long Paddock 日度 */
  const soiMeta = computed(() => {
    if (soiFrequency.value === 'daily') return soiDailyMeta
    return {
      ...CLIMATE_META.soiLp,
      note: '柱 = Long Paddock（1887-1989 基准，左轴 ±40，阈值 ±8）；线 = NOAA CPC（右轴 ±5）。两源同图对比，可观察重叠期口径差异与历史长度差异。'
    }
  })

  /**
   * 月度 SOI 双源双轴图：Long Paddock 柱（左轴 ±40，阈值 ±8）+ NOAA CPC 折线（右轴 ±5）。
   * x 轴日期取两序列并集（CPC 自 1951 起更长，LP 自 1991-06 起；缺失值以 null 占位）。
   */
  function buildSoiMonthlyDualAxisOption(
    lp: ClimatePoint[],
    cpc: ClimatePoint[]
  ): EChartsCoreOption {
    const dateSet = new Set<string>()
    lp.forEach((p) => dateSet.add(p.date))
    cpc.forEach((p) => dateSet.add(p.date))
    const allDates = Array.from(dateSet).sort((a, b) => a.localeCompare(b))
    const lpMap = new Map(lp.map((p) => [p.date, p.value]))
    const cpcMap = new Map(cpc.map((p) => [p.date, p.value]))
    const isMultiYear = allDates.length > 24
    const positiveColor = '#22c55e'
    const negativeColor = '#ef4444'

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || !params.length) return ''
          const rawDate = params[0].axisValue ?? ''
          const tooltipDate = formatTooltipDate(rawDate, allDates)
          const lines = [`<strong>${tooltipDate}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${formatTooltipValue(Number(p.value))}</strong>`
            )
          }
          return lines.join('<br/>')
        }
      },
      legend: {
        data: ['Long Paddock', 'NOAA CPC'],
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      xAxis: {
        type: 'category',
        data: formatXAxisLabels(allDates),
        axisLabel: {
          rotate: allDates.length > 30 ? 45 : 0,
          formatter: climateXAxisFormatter
        }
      },
      yAxis: [
        {
          type: 'value',
          name: 'SOI (LP)',
          min: -40,
          max: 40,
          axisLabel: { formatter: (v: number) => formatAxisValue(v) }
        },
        {
          type: 'value',
          name: 'SOI (CPC)',
          min: -5,
          max: 5,
          splitLine: { show: false },
          axisLabel: { formatter: (v: number) => formatAxisValue(v) }
        }
      ],
      series: [
        {
          name: 'Long Paddock',
          type: 'bar',
          xAxisIndex: 0,
          yAxisIndex: 0,
          data: allDates.map((d) => {
            const v = lpMap.get(d)
            if (v == null) return null
            return {
              value: v,
              itemStyle: {
                color: v >= 0 ? positiveColor : negativeColor,
                borderRadius: v >= 0 ? [2, 2, 0, 0] : [0, 0, 2, 2]
              }
            }
          }),
          markLine: {
            symbol: 'none',
            silent: true,
            data: [
              {
                yAxis: 8,
                lineStyle: { color: positiveColor, type: 'dashed', opacity: 0.5 },
                label: { formatter: '+8 拉尼娜' }
              },
              {
                yAxis: -8,
                lineStyle: { color: negativeColor, type: 'dashed', opacity: 0.5 },
                label: { formatter: '-8 厄尔尼诺' }
              }
            ]
          }
        },
        {
          name: 'NOAA CPC',
          type: 'line',
          xAxisIndex: 0,
          yAxisIndex: 1,
          data: allDates.map((d) => cpcMap.get(d) ?? null),
          color: getCssVar('--art-info') || '#3b82f6',
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 1.5 }
        }
      ],
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: 60, right: 60, top: 40, bottom: 40, containLabel: true },
      ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {})
    }
  }

  const soiOption = computed(() => {
    if (soiFrequency.value === 'daily') {
      // 日频 1.2 万点，柱状图不合适 → 面积图（buildAreaChart 对空数组安全）
      return buildAreaChart(props.data.soiDaily, 'SOI 南方涛动指数', '#f59e0b', soiDailyMeta)
    }
    // 月频：双源同图（LP 柱左轴 + CPC 线右轴），参考 buildSignedBarChart 的着色/markLine 逻辑
    return buildSoiMonthlyDualAxisOption(props.data.soiLpMonthly, props.data.soi)
  })
  const meiOption = computed(() =>
    buildSignedBarChart(props.data.mei, {
      title: 'MEI 多变量ENSO指数',
      meta: CLIMATE_META.mei,
      threshold: 0.5,
      yAxisLabel: 'MEI 指数'
    })
  )
  const ninoSstAnomOption = computed(() => {
    const series = (['nino12', 'nino3', 'nino34', 'nino4'] as const).map((k) => ({
      name: NINO_REGIONS.find((r) => r.key === k)?.label ?? k,
      data: props.data.ninoSstAnom.map((p) => ({ date: p.date, value: p[k] })),
      unit: '℃'
    }))
    return buildMultiLineChart(series, 'Niño各区SST异常 (℃)', CLIMATE_META.ninoSst)
  })
  const ninoWeeklyOption = computed(() => {
    const series = (['nino12', 'nino3', 'nino34', 'nino4'] as const).map((k) => ({
      name: NINO_REGIONS.find((r) => r.key === k)?.label ?? k,
      data: props.data.ninoWeekly.map((p) => ({ date: p.date, value: p[k] })),
      unit: '℃'
    }))
    return buildMultiLineChart(series, 'Niño各区SST异常 周度 (℃)', CLIMATE_META.ninoWeekly)
  })
  const dmiOption = computed(() =>
    buildAreaChart(props.data.iod, 'DMI 指数', '#f97316', CLIMATE_META.iod)
  )
  const iodWeeklyOption = computed(() =>
    buildAreaChart(props.data.iodWeekly, 'IOD 周度指数', '#fb923c', CLIMATE_META.iodWeekly)
  )
  const latestIodWeekly = computed(() => {
    const arr = props.data.iodWeekly
    return arr.length > 0 ? arr[arr.length - 1].value : null
  })
  const tniOption = computed(() =>
    buildAreaChart(props.data.tni, 'TNI 指数', '#a855f7', CLIMATE_META.tni)
  )
  const nino34BomOption = computed(() =>
    buildAreaChart(
      props.data.nino34Bom,
      'Niño-3.4 SST 距平 (BOM)',
      '#dc2626',
      CLIMATE_META.nino34Bom
    )
  )
</script>

<style scoped>
  .control-group {
    display: flex;
    gap: 6px;
    align-items: center;

    .control-label {
      font-size: 13px;
      color: var(--text-secondary, #666);
      white-space: nowrap;
    }
  }

  .tropical-section__superposition-card {
    margin-bottom: 16px;
    background: var(--card-bg, rgb(255 255 255 / 4%));
    border: 1px solid var(--border-color, rgb(255 255 255 / 6%));
    border-radius: 8px;
  }

  .tropical-section__superposition-card :deep(.el-card__body) {
    padding: 12px 16px;
  }

  .tropical-section__superposition-header {
    margin-bottom: 8px;
  }

  .tropical-section__superposition-title {
    font-size: 0.95rem;
    font-weight: 700;
    color: var(--text-primary);
  }

  .tropical-section__superposition-summary {
    margin: 0 0 10px;
    font-size: 0.84rem;
    line-height: 1.6;
    color: var(--text-secondary);
  }

  .tropical-section__superposition-regions {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .tropical-section__superposition-region {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .tropical-section__superposition-region-name {
    min-width: 80px;
    font-size: 0.78rem;
    font-weight: 600;
    color: var(--text-secondary);
  }
</style>
