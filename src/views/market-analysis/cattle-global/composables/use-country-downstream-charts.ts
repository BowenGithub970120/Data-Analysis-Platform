/**
 * useCountryDownstreamCharts — 下游段图表 option 计算
 *
 * 从 CountryDownstreamSection.vue 提取：
 * - 基础价格多线（按 unit 分组）
 * - Canada 专属 PPI 肉牛图表
 * - USA 专属 extended 数据字段（奶业 + 肉类产量）
 * - price.prices / price.ohlc / price.calendarHeatmap（通用下游图表）
 */
import { computed, ref } from 'vue'
import type { CountrySectionProps } from '@/views/market-analysis/cattle-global/components/sections/country-section-types'
import type { PriceSeries } from '@/types/cattle-global'
import type { EChartsCoreOption } from 'echarts/core'
import { buildMultiLineChart, buildStackedBarChart } from '@/utils/cattle-global/echarts-builder'
import { buildCandlestickChart } from '@/utils/cattle-global/echarts'
import { makeTooltipFormatter } from '@/utils/cattle-global/date-format'
import {
  MIDSTREAM_LABELS,
  DAIRY_ANNUAL_LABELS,
  DAIRY_ANNUAL_UNITS,
  DAIRY_SUPPLY_LABELS
} from '@/utils/cattle-global/midstream-labels'

/** 下游价格系列名翻译 */
const MULTILINE_LABEL_MAP: Record<string, string> = {
  'Boi Gordo CEPEA/ESALQ': '育肥牛 CEPEA/ESALQ',
  Bezerro: '犊牛',
  Novilho: '小公牛',
  Vaca: '母牛',
  TERNERO: '犊牛',
  NOVILLOS: '阉牛 / 育肥牛',
  'Novillos gordos (En pie)': '育肥公牛（活体价）',
  'Novillos gordos (Cuarta balanza)': '育肥公牛（4 段称重）',
  'Vacas gordas (Cuarta balanza)': '育肥母牛（4 段称重）',
  'Vaca Media Res (En gancho de carniceria)': '母牛半胴（胴体价）',
  'Novillo Media Res (En gancho de carniceria)': '公牛半胴（胴体价）',
  'Corderos (En gancho)': '羊羔（胴体价）',
  'Meat and edible meat offal': '肉类及可食用杂碎',
  'Meat and meat preparations': '肉及肉制品',
  'Live animals': '活动物',
  'Live animals, animal products (01)': '活动物及动物产品 (01)',
  'Steers 35-65 percent Choice': '公牛 35-65% Choice',
  'Steers 65-80 percent Choice': '公牛 65-80% Choice',
  'Heifers: medium and large #1 450-500 pounds': '母牛 中大号 #1 450-500磅',
  'Heifers: medium and large #1 700-750 pounds': '母牛 中大号 #1 700-750磅',
  'Terneros (En pie)': '犊牛（活体价）',
  'Toros (En pie)': '公牛（活体价）',
  'Vaquillonas (En pie)': '青年母牛（活体价）',
  'Terneros (Cuarta balanza)': '犊牛（4段称重）',
  'Toros (Cuarta balanza)': '公牛（4段称重）',
  'Vaquillonas (Cuarta balanza)': '青年母牛（4段称重）'
}

function tMulti(s: string): string {
  return MULTILINE_LABEL_MAP[s] || s
}

export function useCountryDownstreamCharts(
  data: () => CountrySectionProps['data'],
  countryId: () => string
) {
  const hasMultiLine = computed(() => data().price.multiLine.length > 0)

  /** 非 Canada 国家空态变体 */
  const downstreamEmptyVariant = computed<'source-uncovered' | 'db-missing' | 'no-plan'>(() =>
    countryId() === 'europe' || countryId() === 'new_zealand' ? 'no-plan' : 'db-missing'
  )

  // ── 非 Canada：基础分类价格多线 — 按 unit 分组 ──
  const multiLineUnitGroups = computed(() => {
    const groups: Record<string, PriceSeries[]> = {}
    for (const s of data().price.multiLine) {
      const unit = s.unit || '未知单位'
      if (!groups[unit]) groups[unit] = []
      groups[unit].push(s)
    }
    return groups
  })

  const multiLineGroupOptions = computed(() => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const map = new Map<string, any>()
    for (const [unit, group] of Object.entries(multiLineUnitGroups.value)) {
      if (group.length > 0) {
        map.set(
          unit,
          buildMultiLineChart(
            group.map((s) => ({ name: tMulti(s.name), data: s.data, unit: s.unit })),
            countryId() === 'australia' ? '分类价格对比' : '分类价格对比'
          )
        )
      }
    }
    return map
  })

  // ── Canada 专属：FAO PPI 肉牛 ──
  const findSeries = (name: string) => data().price.multiLine.find((s) => s.name === name)

  const ppiIndexSeries = computed<PriceSeries | undefined>(() =>
    findSeries('PPI 肉牛 (2014-2016=100)')
  )

  const ppiIndexOption = computed(() => {
    if (!ppiIndexSeries.value) return {}
    return buildMultiLineChart(
      [
        { name: 'PPI 肉牛 (以2014-2016年为基准100)', data: ppiIndexSeries.value.data, unit: '指数' }
      ],
      'PPI 肉牛价格指数'
    )
  })

  // 图2：PPI 肉牛 CAD + USD 双轴图
  const cadUsdDualOption = computed(() => {
    const cad = findSeries('PPI 肉牛 (CAD/吨)')
    const usd = findSeries('PPI 肉牛 (USD/吨)')
    if (!cad && !usd) return null

    const xData = [
      ...new Set([...(cad?.data.map((d) => d.date) ?? []), ...(usd?.data.map((d) => d.date) ?? [])])
    ].sort()

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const series: any[] = []
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const yAxis: any[] = []

    if (cad) {
      const dataMap = new Map(cad.data.map((d) => [d.date, d.value]))
      series.push({
        name: '加元/吨',
        type: 'line',
        data: xData.map((d) => dataMap.get(d) ?? null),
        smooth: true,
        symbol: 'none',
        yAxisIndex: 0
      })
      yAxis.push({ type: 'value', name: '加元/吨', nameTextStyle: { fontSize: 12 } })
    }

    if (usd) {
      const dataMap = new Map(usd.data.map((d) => [d.date, d.value]))
      series.push({
        name: '美元/吨',
        type: 'line',
        data: xData.map((d) => dataMap.get(d) ?? null),
        smooth: true,
        symbol: 'none',
        yAxisIndex: cad ? 1 : 0
      })
      yAxis.push({ type: 'value', name: '美元/吨', nameTextStyle: { fontSize: 12 } })
    }

    return {
      tooltip: { trigger: 'axis', formatter: makeTooltipFormatter(xData) },
      legend: { top: 10, data: series.map((s) => s.name) },
      grid: {
        left: '3%',
        right: cad && usd ? '8%' : '3%',
        bottom: '3%',
        top: 60,
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: xData,
        boundaryGap: false,
        axisLabel: { formatter: (value: string) => String(value).slice(0, 4) }
      },
      yAxis,
      series
    }
  })

  // ═══════════════════════════════════════════════════════════════
  // USA 专属：extended 数据字段图表计算
  // ═══════════════════════════════════════════════════════════════

  /** 翻译 helper */
  const t = (s: string): string =>
    MIDSTREAM_LABELS[s] || DAIRY_ANNUAL_LABELS[s] || DAIRY_SUPPLY_LABELS[s] || s

  const usaDairyMeta = {
    frequency: '年度',
    source: 'USDA',
    unit: '',
    updateFrequency: '每年（USDA 年度报告发布后）'
  }
  const usaMeatMeta = {
    frequency: '年度',
    source: 'ABS',
    unit: '吨',
    updateFrequency: '每年（USDA 年度报告发布后）'
  }

  /** 当前选中的奶业图表 key */
  const currentDairyChart = ref<string>('')

  // ── D1：奶业年度多指标 — 按 unit 分组 ──
  const usaDairyAnnualGroups = computed(() => {
    const items = data().extended?.dairyAnnual
    if (!items?.length)
      return {} as Record<string, { name: string; data: { date: string; value: number }[] }[]>
    const groups = new Map<string, Map<string, { date: string; value: number }[]>>()
    for (const r of items) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const rawUnit = (r as any).unit || '未知单位'
      const unit = DAIRY_ANNUAL_UNITS[rawUnit] || rawUnit
      if (!groups.has(unit)) groups.set(unit, new Map())
      const unitMap = groups.get(unit)!
      const key = t(r.dataItem)
      if (!unitMap.has(key)) unitMap.set(key, [])
      unitMap.get(key)!.push({ date: r.date, value: r.value })
    }
    const result: Record<string, { name: string; data: { date: string; value: number }[] }[]> = {}
    for (const [unit, unitMap] of groups) {
      result[unit] = []
      for (const [name, chartData] of unitMap) {
        result[unit].push({ name, data: chartData })
      }
    }
    return result
  })

  const usaDairyAnnualUnitCategories = computed(() => {
    const items = data().extended?.dairyAnnual
    const map = new Map<string, string>()
    if (!items) return map
    for (const r of items) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const rawUnit = (r as any).unit || '未知单位'
      const unit = DAIRY_ANNUAL_UNITS[rawUnit] || rawUnit
      if (!map.has(unit)) {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        map.set(unit, (r as any).category || '')
      }
    }
    return map
  })

  const CATEGORY_TITLES: Record<string, string> = {
    'Production indicators': '关联市场：奶业 — 生产指标',
    'Milk and feed price indicators': '关联市场：奶业 — 奶价与饲料指标',
    'Dairy cow indicators': '关联市场：奶业 — 奶牛指标',
    'January 1 inventory': '关联市场：奶业 — 1月1日存栏',
    'Other indicators': '关联市场：奶业 — 其他指标'
  }

  const usaDairyAnnualTitles = computed(() => {
    const map = new Map<string, string>()
    for (const unit of Object.keys(usaDairyAnnualGroups.value)) {
      const cat = usaDairyAnnualUnitCategories.value.get(unit) || ''
      map.set(unit, CATEGORY_TITLES[cat] || `USA 奶业 — ${unit}`)
    }
    return map
  })

  const usaDairyAnnualGroupOptions = computed(() => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const map = new Map<string, any>()
    for (const [unit, series] of Object.entries(usaDairyAnnualGroups.value)) {
      if (series.length > 0) {
        map.set(
          unit,
          buildMultiLineChart(
            series.map((s) => ({ name: s.name, data: s.data, unit })),
            `USA 奶业年度指标（${unit}）`
          )
        )
      }
    }
    return map
  })

  // ── D2：50 州奶用母牛（堆叠柱状图）──
  const usaDairyByStateOption = computed(() => {
    const items = data().extended?.dairyByState
    if (!items?.length) return {}
    const m: Record<string, Record<string, number>> = {}
    for (const r of items) {
      m[r.date] ||= {}
      m[r.date][t(r.state)] = (m[r.date][t(r.state)] || 0) + r.value
    }
    return buildStackedBarChart(
      Object.entries(m).map(([date, categories]) => ({ date, categories })),
      {
        frequency: '年度',
        source: 'USDA',
        unit: '千头',
        updateFrequency: '每年（USDA 年度报告发布后）'
      }
    )
  })

  const usaDairySupplyOption = computed(() => {
    const items = data().extended?.dairySupply
    if (!items?.length) return {}
    return buildMultiLineChart(
      items.map((s) => ({ name: t(s.name), data: s.data, unit: '' })),
      'USA 奶品供给多指标'
    )
  })

  // ═══════════════════════════════════════════════════════════════
  // 奶业合并层：将 D1/D2/D3 统一为一个 option map，通过下拉切换
  // ═══════════════════════════════════════════════════════════════

  interface DairyChartEntry {
    key: string
    label: string
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    option: any
    meta: { frequency: string; source: string; unit: string; updateFrequency?: string }
  }

  const usaDairyOptionMap = computed<Map<string, DairyChartEntry>>(() => {
    const map = new Map<string, DairyChartEntry>()

    // D1: 奶业年度 — 按 unit 分组（每 unit 一个选项）
    for (const [unit, option] of usaDairyAnnualGroupOptions.value) {
      const title = usaDairyAnnualTitles.value.get(unit) || `USA 奶业 — ${unit}`
      map.set(`dairy-annual:${unit}`, {
        key: `dairy-annual:${unit}`,
        label: title,
        option,
        meta: { ...usaDairyMeta, unit }
      })
    }

    // D2: 50 州奶用母牛
    if (data().extended?.dairyByState?.length) {
      map.set('dairy-by-state', {
        key: 'dairy-by-state',
        label: '关联市场：奶业 — 50 州奶用母牛存栏（按州堆叠）',
        option: usaDairyByStateOption.value,
        meta: {
          frequency: '年度',
          source: 'USDA',
          unit: '千头',
          updateFrequency: '每年（USDA 年度报告发布后）'
        }
      })
    }
    if (data().extended?.dairySupply?.length) {
      map.set('dairy-supply', {
        key: 'dairy-supply',
        label: '关联市场：奶业 — 奶品供给多指标',
        option: usaDairySupplyOption.value,
        meta: { ...usaDairyMeta, unit: '' }
      })
    }

    // 默认选中第一个
    if (map.size > 0 && !currentDairyChart.value) {
      currentDairyChart.value = [...map.keys()][0]
    }

    return map
  })

  const usaDairySelectOptions = computed(() =>
    [...usaDairyOptionMap.value.entries()].map(([key, entry]) => ({
      value: key,
      label: entry.label
    }))
  )

  const currentDairyEntry = computed(() => {
    if (!currentDairyChart.value) return null
    return usaDairyOptionMap.value.get(currentDairyChart.value) || null
  })

  // ── D6：澳大利亚各州牛肉产量 ──
  const usaStateMeatProdOption = computed(() => {
    const items = data().extended?.stateMeatProd
    if (!items?.length) return {}
    const m: Record<string, Record<string, number>> = {}
    for (const r of items) {
      m[r.date] ||= {}
      m[r.date][t(r.state)] = (m[r.date][t(r.state)] || 0) + r.value
    }
    return buildStackedBarChart(
      Object.entries(m).map(([date, categories]) => ({ date, categories })),
      {
        frequency: '年度',
        source: 'ABS',
        unit: '吨',
        updateFrequency: '每年（USDA 年度报告发布后）'
      }
    )
  })

  const oecdConsumptionOption = computed(() => {
    const items = data().extended?.oecdMeatConsumption
    if (!items?.length) return null
    return {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      xAxis: { type: 'category', data: items.map((d: any) => d.year + (d.is_forecast ? 'E' : '')) },
      yAxis: { type: 'value', name: '千克/人' },
      series: [
        {
          type: 'line',
          name: '人均消费量',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: items.map((d: any) => d.value),
          smooth: true,
          areaStyle: { opacity: 0.2 },
          itemStyle: { color: '#fc8452' }
        }
      ],
      tooltip: { trigger: 'axis' },
      grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true }
    } as EChartsCoreOption
  })

  // ── EU 专属：Agridata 牛肉胴体价格（按成员国多折线）──
  const agridataCarcassOption = computed(() => {
    const series = data().extended?.agridataCarcassPrices as PriceSeries[] | undefined
    if (!series?.length) return null
    return buildMultiLineChart(series, 'EU 活牛价格（Young bulls，按成员国）', {
      frequency: '周度',
      source: 'Agridata EU',
      unit: '€/100Kg'
    })
  })

  // ── 下游价格趋势（price.prices）──
  const hasPricePrices = computed(() => (data().price.prices?.length ?? 0) > 0)
  const pricePricesOption = computed(() => {
    const prices = data().price.prices
    if (!prices?.length) return null
    return buildMultiLineChart(
      [{ name: '牛肉价格', data: prices, unit: data().price.pricesMeta?.unit || '' }],
      '下游牛肉价格趋势'
    )
  })
  const pricePricesMeta = computed(
    () =>
      data().price.pricesMeta ?? {
        frequency: '月度',
        source: '',
        unit: '',
        updateFrequency: '每月15号左右'
      }
  )

  // ── K线图（price.ohlc）──
  const hasOHLC = computed(() => (data().price.ohlc?.length ?? 0) > 0)
  const ohlcOption = computed(() => {
    const ohlc = data().price.ohlc
    if (!ohlc?.length) return null
    return buildCandlestickChart(ohlc, undefined, data().price.ohlcMeta)
  })

  // ── 月度趋势图（原 calendarHeatmap，改为折线趋势图更直观）──
  const hasCalendarHeatmap = computed(() => (data().price.calendarHeatmap?.length ?? 0) > 0)
  const calendarHeatmapOption = computed(() => {
    const heatmap = data().price.calendarHeatmap
    if (!heatmap?.length) return null
    return buildMultiLineChart(
      [{ name: '牛肉价格', data: heatmap, unit: data().price.calendarHeatmapMeta?.unit || '' }],
      '牛肉价格趋势',
      data().price.calendarHeatmapMeta
    )
  })

  // ── 图表数量 ──
  const chartCount = computed(() => {
    let n = 0
    if (countryId() === 'canada' && ppiIndexSeries.value) n++
    if (countryId() === 'canada' && cadUsdDualOption.value) n++
    if (countryId() !== 'canada' && countryId() !== 'new_zealand' && countryId() !== 'europe') {
      n += Object.values(multiLineUnitGroups.value).filter((g) => g.length > 0).length
    }
    if (usaDairyOptionMap.value.size > 0) n++
    if (data().extended?.stateMeatProd?.length) n++
    if (oecdConsumptionOption.value) n++
    if (agridataCarcassOption.value) n++
    if ((data().extended?.countryPrices?.length ?? 0) > 0) n++
    if (countryId() === 'japan' && (data().extended?.japanEstatPricePoints?.length ?? 0) > 0) n++
    if (hasPricePrices.value) n++
    if (hasOHLC.value) n++
    if (hasCalendarHeatmap.value) n++
    return n
  })

  return {
    hasMultiLine,
    downstreamEmptyVariant,
    multiLineUnitGroups,
    multiLineGroupOptions,
    ppiIndexSeries,
    ppiIndexOption,
    cadUsdDualOption,
    usaDairyMeta,
    usaMeatMeta,
    currentDairyChart,
    usaDairyOptionMap,
    usaDairySelectOptions,
    currentDairyEntry,
    usaStateMeatProdOption,
    oecdConsumptionOption,
    agridataCarcassOption,
    hasPricePrices,
    pricePricesOption,
    pricePricesMeta,
    hasOHLC,
    ohlcOption,
    hasCalendarHeatmap,
    calendarHeatmapOption,
    chartCount
  }
}
