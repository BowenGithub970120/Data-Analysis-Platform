<template>
  <ChainSection
    chain="slaughter"
    title="S3 屠宰"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <ChartTableCard
      v-if="b1DualAxisOption"
      title="全国屠宰量 + 全国产量"
      :meta="{
        frequency: '月度',
        source: 'MAGyP',
        unit: '头 / 千吨',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="b1DualAxisOption"
      height="400px"
    />
    <ChartTableCard
      v-if="calfPriceOption"
      title="犊牛与轻型牛活重价格 (ARS/kg)"
      :meta="{
        frequency: '月度',
        source: 'MAGyP',
        unit: 'ARS/kg',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="calfPriceOption"
      height="360px"
    />
    <ChartTableCard
      v-if="b1cOption"
      title="全国胴体重"
      :meta="{
        frequency: '月度',
        source: 'MAGyP',
        unit: 'kg/头',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="b1cOption"
      height="360px"
    />
    <ChartTableCard
      v-if="avgWeightCategoryOption"
      title="分品类平均胴体重 (kg)"
      :meta="{
        frequency: '月度',
        source: 'IPCVA',
        unit: 'kg',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="avgWeightCategoryOption"
      height="360px"
    />
    <ChartTableCard
      v-if="b2Option"
      :title="b2Title"
      :meta="b2Meta"
      :option="b2Option"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="slaughterMode" size="small">
          <el-radio-button value="absolute">绝对值</el-radio-button>
          <el-radio-button value="share">占比</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>
    <!-- B8: 牛各类别价格趋势（月度, ARS/kg） -->
    <ChartTableCard
      v-if="b8MonthlySummaryOption"
      title="牛各类别价格趋势"
      :meta="{
        frequency: '月度',
        source: 'MAGyP',
        unit: 'ARS/kg',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="b8MonthlySummaryOption"
      height="400px"
    >
    </ChartTableCard>

    <!-- B7a 行业结构：母牛占比 -->
    <ChartTableCard
      v-if="b7aHembrasOption"
      title="行业结构：母牛占比"
      :meta="{
        frequency: '月度',
        source: 'MAGyP',
        unit: '%',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="b7aHembrasOption"
      height="380px"
    />
    <ChartTableCard
      v-if="b3Option"
      title="平均胴体重历史"
      :meta="{
        frequency: '月度',
        source: 'IPCVA',
        unit: 'kg/头',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="b3Option"
      height="300px"
    />
    <!-- B4: 产量变化趋势（ipcva_production） -->
    <ChartTableCard
      v-if="b4Option"
      title="产量变化趋势"
      :meta="{
        frequency: '月度',
        source: 'IPCVA',
        unit: '变幅 / 头',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="b4Option"
      height="360px"
    >
      <template #actions>
        <div v-if="b4Indicator" class="production-indicator">
          <span class="indicator-label">最新统计总头数：</span>
          <span class="indicator-value">{{ b4Indicator }}</span>
        </div>
      </template>
    </ChartTableCard>
    <ChartTableCard
      v-if="monthlyProductionOption"
      title="月度总产量 (吨带骨)"
      :meta="{
        frequency: '月度',
        source: 'IPCVA',
        unit: '吨带骨',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="monthlyProductionOption"
      height="360px"
    />
    <ChartTableCard
      v-if="productionCategoryOption"
      title="分品类月度产量 (吨带骨)"
      :meta="{
        frequency: '月度',
        source: 'IPCVA',
        unit: '吨带骨',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      :option="productionCategoryOption"
      height="380px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ArgentinaMidstream' })

  import { ref, computed } from 'vue'
  import type { ChartMeta, PriceSeries } from '@/types/cattle-global'
  import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
  import { buildPriceSeries } from '@/utils/cattle-global/argentina-data'
  import { SLAUGHTER_LABELS } from '@/utils/cattle-global/argentina-labels'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import {
    buildMultiLineChart,
    buildStackedLineChart,
    buildSimpleLineChart,
    buildDualAxisLineChart
  } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: ArgentinaDashboardData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const slaughterMode = ref<'absolute' | 'share'>('absolute')

  // B1: 屠宰量+产量+胴体重
  const b1Data = computed(() => {
    const d = props.data
    if (!d) return null
    const ind = d.industryIndicators
    const timeArrRaw: unknown[] = ind['period'] || []
    const timeArr: string[] = timeArrRaw.map((t: unknown) => String(t ?? ''))
    const faena = ind['transformacion / faena total pais (cabezas)'] || []
    const prod = ind['transformacion / produccion    (en miles de toneladas res con hueso)'] || []
    const peso = ind['transformacion / peso promedio res'] || []

    const validIdx = timeArr
      .map((_, i) => i)
      .filter((i) => !isNaN(faena[i]) || !isNaN(prod[i]) || !isNaN(peso[i]))
    if (!validIdx.length) return null

    return { timeArr, validIdx, faena, prod, peso }
  })

  // B1 双轴图：屠宰量 + 产量
  const b1DualAxisOption = computed(() => {
    const b = b1Data.value
    if (!b) return null
    const validIdx = b.validIdx.filter((i) => !isNaN(b.faena[i]) || !isNaN(b.prod[i]))
    const dates = validIdx.map((i) => b.timeArr[i])
    const faenaValues = validIdx.map((i) => b.faena[i])
    const prodValues = validIdx.map((i) => b.prod[i])
    return buildDualAxisLineChart(
      dates.map((d, i) => ({ date: d, value: faenaValues[i] })),
      dates.map((d, i) => ({ date: d, value: prodValues[i] })),
      '屠宰量(头)',
      '产量(千吨)',
      undefined,
      undefined,
      '头',
      '千吨',
      { frequency: '月度', source: 'MAGyP', unit: '', updateFrequency: '每月15号左右' }
    )
  })

  const b1cOption = computed(() => {
    const b = b1Data.value
    if (!b) return null
    const series: PriceSeries[] = [
      {
        name: '胴体重(千克/头)',
        data: b.validIdx
          .map((i) => ({ date: b.timeArr[i], value: b.peso[i] }))
          .filter((p) => !isNaN(p.value)),
        unit: '千克/头'
      }
    ]
    return buildMultiLineChart(series, undefined, {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'kg/头'
    })
  })

  /** 从 Record<string, number[]> 构建 { date, value } 数组 */
  function buildPoints(
    d: Record<string, number[]>,
    timeKey: string,
    valKey: string
  ): { date: string; value: number }[] {
    const times = d[timeKey] || []
    const vals = d[valKey] || []
    return times
      .map((t, i) => ({ date: String(t), value: Number(vals[i]) }))
      .filter((p) => !isNaN(p.value))
  }

  // 犊牛+轻型牛价格图
  const calfPriceOption = computed(() => {
    const d = props.data?.industryIndicators
    if (!d) return null
    const timeKey = 'period'
    const keys = Object.keys(d).filter((k) => k !== timeKey && k !== 'year' && k !== 'month')
    const terKey = keys.find((k) => k.includes('ternero'))
    const livKey = keys.find((k) => k.includes('liviano'))
    if (!terKey || !livKey) return null
    const series: PriceSeries[] = [
      { name: '犊牛 160-180kg', data: buildPoints(d, timeKey, terKey), unit: 'ARS/kg' },
      { name: '轻型牛 ≤390kg', data: buildPoints(d, timeKey, livKey), unit: 'ARS/kg' }
    ]
    return buildMultiLineChart(series, undefined, {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'ARS/kg'
    })
  })

  // 分品类平均胴体重
  const avgWeightCategoryOption = computed(() => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const d = (props.data as any)?.avgWeightByCategory
    if (!d) return null
    const timeKey = 'period'
    const CATEGORIES = [
      'novillos',
      'novillitos',
      'vacas',
      'vaquillonas',
      'toros',
      'terneros',
      'terneras'
    ]
    const series: PriceSeries[] = []
    for (const cat of CATEGORIES) {
      const key = Object.keys(d).find((k) => k === cat)
      if (key) {
        series.push({
          name: SLAUGHTER_LABELS[cat as keyof typeof SLAUGHTER_LABELS] || cat,
          data: buildPoints(d, timeKey, key),
          unit: 'kg'
        })
      }
    }
    if (series.length === 0) return null
    return buildMultiLineChart(series, undefined, {
      frequency: '月度',
      source: 'IPCVA',
      unit: 'kg'
    })
  })

  // 月度总产量图
  const monthlyProductionOption = computed(() => {
    const d = props.data?.ipcvaProductionFull
    if (!d) return null
    const timeKey = 'period'
    const prodKey = Object.keys(d).find((k) => k === 'total_mensualtn_res_c_hueso')
    if (!prodKey) return null
    return buildSimpleLineChart(buildPoints(d, timeKey, prodKey), undefined, {
      frequency: '月度',
      source: 'IPCVA',
      unit: '吨带骨'
    })
  })

  // 分品类产量堆叠图
  const productionCategoryOption = computed(() => {
    const d = props.data?.ipcvaProductionFull
    if (!d) return null
    const timeKey = 'period'
    const CATEGORIES = [
      'novillos',
      'novillitos',
      'toros',
      'vacas',
      'vaquillonas',
      'terneros',
      'terneras',
      'sin_clasificar'
    ]
    const series: PriceSeries[] = []
    for (const cat of CATEGORIES) {
      const key = Object.keys(d).find((k) => k === cat)
      if (key) {
        series.push({
          name: SLAUGHTER_LABELS[cat as keyof typeof SLAUGHTER_LABELS] || cat,
          data: buildPoints(d, timeKey, key),
          unit: '吨带骨'
        })
      }
    }
    if (series.length === 0) return null
    return buildStackedLineChart(series, undefined, {
      frequency: '月度',
      source: 'IPCVA',
      unit: '吨带骨'
    })
  })

  // B2: 屠宰量按性别年龄
  const b2Title = computed(() =>
    slaughterMode.value === 'share'
      ? '屠宰量按性别年龄分类（占比）'
      : '屠宰量按性别年龄分类（绝对值）'
  )
  const b2Meta = computed<ChartMeta>(() => ({
    frequency: '月度',
    source: 'MAGyP',
    unit: slaughterMode.value === 'share' ? '%' : '头',
    updateFrequency: '每月15号左右',
    note: '历史数据，截至 2026-05，MAGyP 已停更此序列（magyp_cattle_slaughter）'
  }))

  const b2Option = computed(() => {
    const d = props.data
    if (!d) return null
    const sd = d.slaughterData
    const _timeArr = sd['period'] || []
    const categories = ['vaquillonas', 'vacas', 'mej', 'novillitos', 'novillos', 'toros']
    const series = buildPriceSeries(sd, 'period', categories, SLAUGHTER_LABELS)

    if (!series.length) return null

    if (slaughterMode.value === 'share') {
      // 计算占比
      const shareSeries = series.map((s) => {
        const shareData = s.data.map((p, i) => {
          const total = series.reduce((sum, ss) => sum + (ss.data[i]?.value || 0), 0)
          return { date: p.date, value: total > 0 ? (p.value / total) * 100 : 0 }
        })
        return { ...s, data: shareData }
      })
      return buildStackedLineChart(shareSeries, b2Title.value, b2Meta.value, 0, 100)
    }
    return buildStackedLineChart(series, b2Title.value, b2Meta.value)
  })

  // B3: 胴体重
  const b3Option = computed(() => {
    if (!props.data?.avgWeightData.length) return null
    return buildSimpleLineChart(props.data.avgWeightData, '平均胴体重', {
      frequency: '月度',
      source: 'IPCVA',
      unit: 'kg/头'
    })
  })

  // B4: 产量变化趋势（ipcva_production）
  const b4Option = computed(() => {
    const d = props.data
    if (!d) return null
    const pd = d.ipcvaProductionData
    const timeArrRaw: unknown[] = pd['periodo'] || []
    const timeArr: string[] = timeArrRaw.map((t: unknown) => String(t ?? ''))
    if (!timeArr.length) return null

    // DB 无 variacion_produccion 列；由 total_mensualtn_res_c_hueso（月产量·去骨吨）派生环比变幅
    const totalTons = (pd['total_mensualtn_res_c_hueso'] || []) as number[]
    const variacion = timeArr.map((_, i) => {
      const cur = Number(totalTons[i])
      const prev = i > 0 ? Number(totalTons[i - 1]) : NaN
      if (isNaN(cur) || isNaN(prev) || prev === 0) return NaN
      return ((cur - prev) / prev) * 100
    })
    const validIdx = timeArr.map((_, i) => i).filter((i) => !isNaN(variacion[i]))
    if (!validIdx.length) return null

    const series: PriceSeries[] = [
      {
        name: '产量变化量',
        data: validIdx
          .map((i) => ({ date: timeArr[i], value: variacion[i] }))
          .filter((p) => !isNaN(p.value)),
        unit: '变幅'
      }
    ]
    return buildMultiLineChart(series, '产量变化趋势', {
      frequency: '月度',
      source: 'IPCVA',
      unit: '变幅'
    })
  })

  /** B4 指标卡：最新月产量（去骨，吨）— 注：ipcva_production 无"头数"列，原始 participacion_categoria_total 键已失效 */
  const b4Indicator = computed(() => {
    const d = props.data
    if (!d) return null
    const pd = d.ipcvaProductionData
    const totalTons = (pd['Total_MensualTN_res_c_hueso'] || []) as number[]
    // 取最后一个非NaN值
    for (let i = totalTons.length - 1; i >= 0; i--) {
      if (!isNaN(Number(totalTons[i]))) {
        return Number(totalTons[i]).toLocaleString('zh-CN') + ' 吨'
      }
    }
    return null
  })

  // DUAL_AXIS_IMPORT_REMOVED: b6/b7b 已移入 ArgentinaBeefPriceSection / ArgentinaTradeSection
  // B7a: 行业结构（母牛占比，%）
  const b7aHembrasOption = computed(() => {
    const d = props.data
    if (!d) return null
    const ind = d.industryIndicators
    const timeArrRaw: unknown[] = ind['period'] || []
    const timeArr: string[] = timeArrRaw.map((t: unknown) => String(t ?? ''))
    if (!timeArr.length) return null

    const hembras = ind['transformacion / % hembras'] || []
    const validIdx = timeArr.map((_, i) => i).filter((i) => !isNaN(hembras[i]))
    if (!validIdx.length) return null

    const series: PriceSeries[] = [
      {
        name: '母牛占比',
        data: validIdx
          .map((i) => ({ date: timeArr[i], value: hembras[i] }))
          .filter((p) => !isNaN(p.value)),
        unit: '%'
      }
    ]

    return buildMultiLineChart(series, '行业结构：母牛占比', {
      frequency: '月度',
      source: 'MAGyP',
      unit: '%'
    })
  })

  // B7b 已移入 ArgentinaTradeSection

  // B8: 牛各类别价格趋势
  const MONTHLY_CATEGORY_LABELS: Record<string, string> = {
    igmag: '综合价格指数',
    novillos: '公牛',
    novillitos: '小公牛',
    vacas: '母牛',
    vaquillonas: '青年母牛',
    terneros: '犊牛',
    terneras: '母犊牛',
    toros: '种公牛',
    mej: '其他'
  }

  const b8MonthlySummaryOption = computed(() => {
    const d = props.data
    if (!d) return null
    const ms = d.monthlySummaryData
    const timeArr = ms['PeriodoMonth'] || []
    if (!timeArr.length) return null

    const series: PriceSeries[] = []
    const categories = Object.keys(MONTHLY_CATEGORY_LABELS)

    for (const cat of categories) {
      const values = ms[cat]
      if (!values || values.length === 0) continue

      const data: { date: string; value: number }[] = []
      for (let i = 0; i < timeArr.length; i++) {
        const date = timeArr[i]
        if (!date) continue
        const v = values[i]
        if (!isNaN(v)) {
          data.push({ date: String(date), value: v })
        }
      }

      if (data.length > 0) {
        series.push({
          name: MONTHLY_CATEGORY_LABELS[cat] || cat,
          data,
          unit: 'ARS/kg'
        })
      }
    }

    if (!series.length) return null
    return buildMultiLineChart(series, '牛类别价格', {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'ARS/kg'
    })
  })

  /** B8 最新月度 KPI 摘要 */
  interface MonthlyKpiChip {
    label: string
    value: string
    trend: 'up' | 'down' | 'flat'
  }
  const _b8LatestKpis = computed<MonthlyKpiChip[]>(() => {
    const d = props.data
    if (!d) return []
    const ms = d.monthlySummaryData
    const timeArr = ms['PeriodoMonth'] || []
    if (!timeArr.length) return []

    const categories = ['igmag', 'novillos', 'vacas', 'novillitos', 'vaquillonas', 'toros']
    const result: MonthlyKpiChip[] = []

    for (const cat of categories) {
      const values = ms[cat]
      if (!values || values.length === 0) continue

      // 取最后有效值
      let latest = NaN
      let prev = NaN
      for (let i = values.length - 1; i >= 0; i--) {
        if (!isNaN(values[i])) {
          if (isNaN(latest)) {
            latest = values[i]
          } else if (isNaN(prev)) {
            prev = values[i]
            break
          }
        }
      }

      if (!isNaN(latest)) {
        let trend: 'up' | 'down' | 'flat' = 'flat'
        if (!isNaN(prev)) {
          if (latest > prev) trend = 'up'
          else if (latest < prev) trend = 'down'
        }
        result.push({
          label: MONTHLY_CATEGORY_LABELS[cat] || cat,
          value: latest.toFixed(2),
          trend
        })
      }
    }

    return result
  })

  const chartCount = computed(() => {
    let n = 0
    if (b1DualAxisOption.value) n++
    if (calfPriceOption.value) n++
    if (b1cOption.value) n++
    if (avgWeightCategoryOption.value) n++
    if (b2Option.value) n++
    if (b3Option.value) n++
    if (b4Option.value) n++
    if (monthlyProductionOption.value) n++
    if (productionCategoryOption.value) n++
    if (b8MonthlySummaryOption.value) n++
    if (b7aHembrasOption.value) n++
    return n
  })
</script>

<style scoped lang="scss">
  .monthly-summary-kpis {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .kpi-chip {
    display: inline-flex;
    gap: 2px;
    align-items: center;
    padding: 2px 8px;
    font-size: 11px;
    color: var(--text-secondary, #666);
    background: var(--bg-secondary, #f5f7fa);
    border: 1px solid var(--default-border, #ebeef5);
    border-radius: 4px;

    strong {
      color: var(--text-primary, #303133);
    }
  }

  .kpi-chip--up {
    border-left: 2px solid var(--art-success, #22c55e);
  }

  .kpi-chip--down {
    border-left: 2px solid var(--art-error, #ef4444);
  }

  .kpi-chip--flat {
    border-left: 2px solid var(--default-border, #ebeef5);
  }

  .production-indicator {
    display: flex;
    gap: 4px;
    align-items: center;
    font-size: 13px;

    .indicator-label {
      color: var(--text-muted, #909399);
    }

    .indicator-value {
      font-weight: 600;
      color: var(--art-primary, #5b8def);
    }
  }
</style>
