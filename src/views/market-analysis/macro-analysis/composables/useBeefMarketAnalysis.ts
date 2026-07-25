// eslint-disable-next-line @typescript-eslint/ban-ts-comment
// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
/**
 * useBeefMarketAnalysis — 牛肉市场宏观分析 composable
 *
 * 统一调用 /market-data/macro 接口，获取"牧集数据-宏观数据"分类下的所有字段，
 * 按 factor_name 分组构建时间序列，为各组图表生成 ECharts 配置。
 *
 * 图表完全继承 CPI 折线图的样式基准：配色体系、坐标轴格式、图例样式、tooltip 交互。
 */
import { ref, computed, watch } from 'vue'
import { getMacroData } from '@/api/market/macro-data'
import { getBrazilExportChartData } from '@/api/market/market-insight'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import type { EChartsCoreOption } from 'echarts'
import dayjs from 'dayjs'

// ==================== Theme-aware helpers ====================

function cssVar(name: string, fallback: string): string {
  if (typeof document === 'undefined') return fallback
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
}

// ==================== 类型定义 ====================

export interface MacroTimeSeries {
  factorName: string
  dates: string[]
  values: (number | null)[]
  unit?: string
  source?: string
}

export interface ChartGroup {
  title: string
  factorNames: string[]
  yAxisName?: string
  yAxisFormatter?: (val: number) => string
  tooltipFormatter?: (params: Record<string, unknown>) => string
  tooltipValuePrecision?: number
  /** 子图分组（用于屠宰量多图并列），每组 { title, factorNames } */
  subGroups?: { title: string; factorNames: string[] }[]
}

// ==================== 颜色体系（继承 CPI 配色） ====================

const CHART_COLORS = [
  '#1890ff', // 蓝色
  '#52c41a', // 绿色
  '#fa8c16', // 橙色
  '#722ed1', // 紫色
  '#ef4444', // 红色
  '#06b6d4', // 青色
  '#ec4899', // 粉色
  '#f59e0b', // 琥珀
  '#10b981', // 翠绿
  '#8b5cf6', // 紫罗兰
  '#f97316', // 橘色
  '#6366f1', // 靛蓝
  '#14b8a6', // 蓝绿
  '#e11d48', // 玫红
  '#0ea5e9' // 天蓝
]

// ==================== 图表分组定义 ====================

const CHART_GROUPS: ChartGroup[] = [
  {
    title: '全球主要产牛国活牛价格指数',
    factorNames: [
      '巴西当地活牛胴体价格指数',
      '澳洲当地活牛价格指数',
      '乌拉圭当地活牛价格指数',
      '阿根廷当地活牛价格指数',
      '美国当地活牛价格指数',
      '乌拉圭当地牛肉出口价格指数'
    ]
  },
  {
    title: '各国牛屠宰量',
    factorNames: [],
    subGroups: [
      {
        title: '乌拉圭屠宰量',
        factorNames: [
          '乌拉圭总屠宰量',
          '乌拉圭成年母牛屠宰量',
          '乌拉圭未成年阉割公牛屠宰量',
          '乌拉圭未成年母牛屠宰量',
          '乌拉圭成年未阉割公牛屠宰量',
          '乌拉圭小牛屠宰量'
        ]
      },
      {
        title: '阿根廷屠宰量',
        factorNames: [
          '阿根廷总屠宰量',
          '阿根廷未成年阉割公牛屠宰量',
          '阿根廷未成年母牛屠宰量',
          '阿根廷成年母牛屠宰量',
          '阿根廷成年阉割公牛屠宰量',
          '阿根廷未成年未阉割公牛屠宰量',
          '阿根廷成年未阉割公牛屠宰量',
          '阿根廷牛月度屠宰均重',
          '阿根廷牛肉月度产量'
        ]
      }
    ]
  },
  {
    title: '全球主要国家牛肉总出口量',
    factorNames: [
      '巴西牛肉出口量',
      '阿根廷牛肉出口量',
      '乌拉圭牛肉出口量',
      '澳大利亚牛肉 (不含下水) 出口量',
      '美国牛肉 (不含下水) 出口量',
      '新西兰牛肉出口量',
      '印度牛肉出口量',
      '加拿大牛肉出口量',
      '欧盟牛肉出口量'
    ]
  },
  {
    title: '主要国家对华牛肉出口量（含香港）',
    factorNames: [
      '巴西对华牛肉出口量',
      '巴西对美国牛肉出口量',
      '阿根廷对华牛肉出口量',
      '乌拉圭对华牛肉出口量',
      '澳大利亚对华牛肉出口量',
      '美国对华牛肉 (不含下水) 出口量',
      '新西兰对华牛肉出口量',
      '印度对香港牛肉出口量',
      '印度对越南牛肉出口量',
      '加拿大对华牛肉出口量',
      '欧盟对华牛肉出口量'
    ]
  },
  {
    title: '主要国家对华牛肉出口均价',
    factorNames: ['巴西对华牛肉出口均价', '乌拉圭对华牛肉出口均价', '美国对华牛肉出口均价'],
    yAxisName: '美元/吨'
  },
  {
    title: '牛肉批发价格走势',
    factorNames: ['牛肉批发价格'],
    tooltipValuePrecision: 2
  },
  {
    title: '海运市场指数',
    factorNames: [
      '波罗的海干散货指数 (BDI)',
      '巴拿马型运费指数',
      '海岬型运费指数',
      '超灵便型船运价指数'
    ]
  }
]

// ==================== Composable ====================

export function useBeefMarketAnalysis() {
  const loading = ref(false)
  const error = ref<string | null>(null)
  const allData = ref<Record<string, MacroTimeSeries>>({})
  const chartGroups = ref<ChartGroup[]>(CHART_GROUPS)
  const exportReady = ref(false)

  // 所有图表用到的全部 factorNames
  const allFactorNames = computed(() => {
    const names = new Set<string>()
    for (const group of CHART_GROUPS) {
      if (group.subGroups) {
        for (const sg of group.subGroups) {
          sg.factorNames.forEach((n) => names.add(n))
        }
      } else {
        group.factorNames.forEach((n) => names.add(n))
      }
    }
    return Array.from(names)
  })

  // 统一时间轴：所有数据的日期并集，排序去重
  const unifiedDates = computed(() => {
    const dateSet = new Set<string>()
    for (const series of Object.values(allData.value)) {
      series.dates.forEach((d) => dateSet.add(d))
    }
    return Array.from(dateSet).sort()
  })

  /**
   * 加载所有宏观数据（分页拉取全量，按日期范围过滤）
   *
   * 优化：首请求探总量 → 剩余页并发拉取（原串行 do-while 在 10 页场景下耗时 = 10×单页延迟）
   */
  async function fetchAllData(startDate?: string, endDate?: string) {
    loading.value = true
    error.value = null
    const factorMap: Record<
      string,
      { dates: string[]; values: number[]; unit?: string; source?: string }
    > = {}

    try {
      const pageSize = 500
      const buildParams = (page: number): Record<string, unknown> => {
        const p: Record<string, unknown> = {
          page,
          pageSize,
          factorName: allFactorNames.value.join(','),
          sortBy: 'date',
          sortOrder: 'asc'
        }
        if (startDate) p.startDate = startDate
        if (endDate) p.endDate = endDate
        return p
      }

      const processPage = (data: Record<string, unknown>[]) => {
        for (const item of data) {
          const name = (item as Record<string, unknown>).factor_name as string | undefined
          if (!name) continue
          if (!factorMap[name]) {
            factorMap[name] = {
              dates: [],
              values: [],
              unit: (item as Record<string, unknown>).unit as string | undefined,
              source: ((item as Record<string, unknown>).source ||
                (item as Record<string, unknown>).macro_source) as string | undefined
            }
          }
          factorMap[name].dates.push(((item as Record<string, unknown>).date || '') as string)
          factorMap[name].values.push(
            ((item as Record<string, unknown>).metric_value ?? 0) as number
          )
        }
      }

      // 第一步：请求第 1 页，获取 total 和首页数据
      const firstResult = await getMacroData(buildParams(1))
      if (!firstResult || !firstResult.data) {
        error.value = '数据加载失败'
        loading.value = false
        return
      }
      const firstData = firstResult.data || []
      const totalCount = firstResult.total || 0
      processPage(firstData)

      if (totalCount === 0 || firstData.length >= totalCount) {
        // 只有一页数据，直接完成
      } else {
        // 第二步：剩余页并发拉取（最多 49 页）
        const totalPages = Math.ceil(totalCount / pageSize)
        if (totalPages > 1) {
          const remainingPages = Array.from({ length: totalPages - 1 }, (_, i) => i + 2)
          const results = await Promise.all(
            remainingPages.map((page) => getMacroData(buildParams(page)))
          )
          for (const result of results) {
            if (!result || !result.data) {
              // 单页失败不阻断，记录日志后继续
              console.warn(`[MacroAnalysis] 第 ${result.page || '?'} 页加载失败`)
              continue
            }
            processPage(result.data || [])
          }
        }
      }

      // 转换为 MacroTimeSeries 格式
      const seriesMap: Record<string, MacroTimeSeries> = {}
      for (const [name, entry] of Object.entries(factorMap)) {
        seriesMap[name] = {
          factorName: name,
          dates: entry.dates,
          values: entry.values,
          unit: entry.unit,
          source: entry.source
        }
      }

      allData.value = seriesMap
      exportReady.value = true
    } catch (e: unknown) {
      error.value = e?.message || '数据加载失败'
    } finally {
      loading.value = false
    }
  }

  /**
   * 将 factorName 对应的时间序列对齐到统一日期轴
   */
  function alignSeries(dates: string[], series: MacroTimeSeries | undefined): (number | null)[] {
    if (!series) return dates.map(() => null)
    const valueMap = new Map<string, number | null>()
    series.dates.forEach((d, i) => {
      const key = d?.substring(0, 10) // 截取到日期
      valueMap.set(key, series.values[i] ?? null)
    })
    return dates.map((d) => {
      const key = d?.substring(0, 10)
      const v = valueMap.get(key)
      return v !== undefined ? v : null
    })
  }

  // ==================== 通用 ECharts 配置生成器 ====================

  /**
   * 裁剪日期范围：去除首尾全为 null 的日期，只从有数据的日期开始/结束显示
   */
  function trimDataRange(
    dates: string[],
    seriesData: { name: string; data: (number | null)[] }[]
  ): { dates: string[]; seriesData: { name: string; data: (number | null)[] }[] } {
    if (!dates.length || !seriesData.length) return { dates, seriesData }

    let startIdx = 0
    for (let i = 0; i < dates.length; i++) {
      if (seriesData.some((s) => s.data[i] != null)) {
        startIdx = i
        break
      }
    }

    let endIdx = dates.length - 1
    for (let i = dates.length - 1; i >= 0; i--) {
      if (seriesData.some((s) => s.data[i] != null)) {
        endIdx = i
        break
      }
    }

    // 留一点呼吸空间：前后各扩展1个空位（如果有的话）
    const padStart = Math.max(0, startIdx - 1)
    const padEnd = Math.min(dates.length - 1, endIdx + 1)

    return {
      dates: dates.slice(padStart, padEnd + 1),
      seriesData: seriesData.map((s) => ({
        name: s.name,
        data: s.data.slice(padStart, padEnd + 1)
      }))
    }
  }

  /**
   * 根据日期间隔判断数据更新频率
   */
  function _detectFrequency(dates: string[]): string {
    if (dates.length < 2) return '更新频率：未知'
    let totalGap = 0
    let count = 0
    for (let i = 1; i < Math.min(dates.length, 30); i++) {
      const d1 = dayjs(dates[i - 1])
      const d2 = dayjs(dates[i])
      if (d1.isValid() && d2.isValid()) {
        totalGap += d2.diff(d1, 'day', true)
        count++
      }
    }
    if (count === 0) return '更新频率：未知'
    const avgGap = totalGap / count
    if (avgGap <= 2) return '更新频率：日度'
    if (avgGap <= 10) return '更新频率：周度'
    if (avgGap <= 45) return '更新频率：月度'
    if (avgGap <= 100) return '更新频率：季度'
    return '更新频率：年度'
  }

  function createBaseOption(
    title: string,
    dates: string[],
    seriesData: { name: string; data: (number | null)[] }[],
    overrides: Partial<EChartsCoreOption> = {}
  ): EChartsCoreOption {
    // 裁剪空头空尾
    const trimmed = trimDataRange(dates, seriesData)
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const tooltipOverride = (overrides as any).tooltip
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const overrideTitleText = (overrides as any).title?.text
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const overrideFontSize = (overrides as any).title?.textStyle?.fontSize
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const overrideSubtext = (overrides as any).title?.subtext

    // 动态判断更新频率（基于日期间隔）
    const freqText = overrideSubtext || _detectFrequency(trimmed.dates)

    return {
      title: {
        text: overrideTitleText || title,
        subtext: freqText,
        left: 'center',
        top: 4,
        textStyle: {
          fontSize: overrideFontSize || 14,
          fontWeight: 600,
          color: cssVar('--el-text-color-primary', '#303133')
        },
        subtextStyle: {
          fontSize: 11,
          color: cssVar('--el-text-color-secondary', '#909399')
        }
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter:
          tooltipOverride?.formatter ||
          ((params: Record<string, unknown>) => {
            if (!Array.isArray(params) || !params.length) return ''
            const date = params[0].axisValue ?? ''
            const lines = [`<strong>${date}</strong>`]
            for (const p of params) {
              if (p.value == null || isNaN(Number(p.value))) continue
              lines.push(
                `${p.marker} ${p.seriesName}: <strong>${Number(p.value).toFixed(2)}</strong>`
              )
            }
            return lines.join('<br/>')
          })
      },
      legend: {
        data: trimmed.seriesData.map((s) => s.name),
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: 60,
        top: 50,
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: trimmed.dates,
        boundaryGap: false,
        axisLabel: {
          fontSize: 11,
          formatter: (val: string) => {
            return val?.length > 10 ? val.substring(0, 10) : val
          }
        }
      },
      yAxis: {
        type: 'value',
        name: (overrides.yAxis as any)?.name,
        axisLabel: {
          fontSize: 11,
          formatter:
            (overrides.yAxis as any)?.axisLabel?.formatter || ((val: number) => val.toFixed(2))
        }
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 32, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series: trimmed.seriesData.map((s, i) => ({
        name: s.name,
        type: 'line',
        data: s.data,
        smooth: true,
        connectNulls: true,
        lineStyle: { color: CHART_COLORS[i % CHART_COLORS.length], width: 1.5 },
        itemStyle: { color: CHART_COLORS[i % CHART_COLORS.length] },
        symbol: 'none'
      })),
      ...overrides
    }
  }

  // ==================== 各图表配置计算属性 ====================

  const dates = computed(() => unifiedDates.value)

  /** 图1：全球主要产牛国活牛价格指数对比 */
  const liveCattlePriceOption = computed<EChartsCoreOption>(() => {
    const group = CHART_GROUPS[0]
    const seriesData = group.factorNames.map((name) => ({
      name,
      data: alignSeries(dates.value, allData.value[name])
    }))
    return createBaseOption(group.title, dates.value, seriesData)
  })

  /** 图2：各国牛屠宰量分图（乌拉圭 + 阿根廷） */
  const slaughterSubOptions = computed<EChartsCoreOption[]>(() => {
    const group = CHART_GROUPS[1]
    if (!group.subGroups) return []

    return group.subGroups.map((sg) => {
      const seriesData = sg.factorNames.map((name) => ({
        name,
        data: alignSeries(dates.value, allData.value[name])
      }))
      return createBaseOption(sg.title, dates.value, seriesData, {
        title: {
          text: sg.title,
          left: 'center',
          top: 4,
          textStyle: {
            fontSize: 13,
            fontWeight: 600,
            color: cssVar('--el-text-color-primary', '#303133')
          }
        }
      } as any)
    })
  })

  /** 图3：全球主要国家牛肉总出口量 */
  const globalExportOption = computed<EChartsCoreOption>(() => {
    const group = CHART_GROUPS[2]
    const seriesData = group.factorNames.map((name) => ({
      name,
      data: alignSeries(dates.value, allData.value[name])
    }))
    return createBaseOption(group.title, dates.value, seriesData)
  })

  /** 图4：主要国家对华牛肉出口量 */
  const chinaExportOption = computed<EChartsCoreOption>(() => {
    const group = CHART_GROUPS[3]
    const seriesData = group.factorNames.map((name) => ({
      name,
      data: alignSeries(dates.value, allData.value[name])
    }))
    return createBaseOption(group.title, dates.value, seriesData)
  })

  /** 图5：主要国家对华牛肉出口均价对比 */
  const chinaExportPriceOption = computed<EChartsCoreOption>(() => {
    const group = CHART_GROUPS[4]
    const seriesData = group.factorNames.map((name) => ({
      name,
      data: alignSeries(dates.value, allData.value[name])
    }))
    return createBaseOption(group.title, dates.value, seriesData, {
      yAxis: {
        type: 'value',
        name: '美元/吨',
        axisLabel: {
          formatter: (val: number) => val?.toFixed(2) ?? val
        }
      }
    } as any)
  })

  /** 图6：牛肉批发价格走势 */
  const wholesalePriceOption = computed<EChartsCoreOption>(() => {
    const group = CHART_GROUPS[5]
    const seriesData = group.factorNames.map((name) => ({
      name,
      data: alignSeries(dates.value, allData.value[name])
    }))
    return createBaseOption(group.title, dates.value, seriesData, {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: (params: Record<string, unknown>) => {
          if (!Array.isArray(params) || !params.length) return ''
          const date = params[0].axisValue ?? ''
          const lines = [`<strong>${date}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${Number(p.value).toFixed(2)}</strong>`
            )
          }
          return lines.join('<br/>')
        }
      },
      yAxis: {
        type: 'value',
        scale: true,
        axisLabel: {
          formatter: (val: number) => val?.toFixed(2) ?? val
        }
      }
    } as any)
  })

  /** 图7：海运市场指数对比 */
  const shippingIndexOption = computed<EChartsCoreOption>(() => {
    const group = CHART_GROUPS[6]
    const seriesData = group.factorNames.map((name) => ({
      name,
      data: alignSeries(dates.value, allData.value[name])
    }))
    return createBaseOption(group.title, dates.value, seriesData)
  })

  // ==================== 巴西牛肉出口（双轴图，数据来自 market_insight DB） ====================

  const brazilExportData = ref<{
    dates: string[]
    quantity: (number | null)[]
    price: (number | null)[]
    unit_quantity: string
    unit_price: string
  } | null>(null)

  async function fetchBrazilExportData() {
    const { data, error } = await getBrazilExportChartData()
    if (error || !data) {
      console.warn('[BeefMarket] 巴西出口数据加载失败:', error)
      return
    }
    brazilExportData.value = data
  }

  /** 图8：巴西牛肉出口 — 左轴出口数量(千吨)，右轴出口单价(美元/吨) */
  const brazilExportOption = computed<EChartsCoreOption>(() => {
    const raw = brazilExportData.value
    if (!raw || !raw.dates.length) {
      return {
        title: {
          text: '巴西牛肉出口',
          left: 'center',
          top: 4,
          textStyle: {
            fontSize: 14,
            fontWeight: 600,
            color: cssVar('--el-text-color-primary', '#303133')
          }
        },
        xAxis: { type: 'category', data: [] },
        yAxis: [{ type: 'value' }, { type: 'value' }],
        series: []
      } as EChartsCoreOption
    }

    const colorQuantity = '#1890ff'
    const colorPrice = '#fa8c16'

    return {
      title: {
        text: '巴西牛肉出口',
        subtext: '更新频率：月度',
        left: 'center',
        top: 4,
        textStyle: {
          fontSize: 14,
          fontWeight: 600,
          color: cssVar('--el-text-color-primary', '#303133')
        },
        subtextStyle: { fontSize: 11, color: cssVar('--el-text-color-secondary', '#909399') }
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: (params: any[]) => {
          if (!Array.isArray(params) || !params.length) return ''
          const date = params[0].axisValue ?? ''
          const lines = [`<strong>${date}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            const unit = p.seriesName === '出口数量' ? raw.unit_quantity : raw.unit_price
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${Number(p.value).toFixed(2)}</strong> ${unit}`
            )
          }
          return lines.join('<br/>')
        }
      },
      legend: {
        data: ['出口数量', '出口单价'],
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: { left: '3%', right: '4%', bottom: 60, top: 50, containLabel: true },
      xAxis: {
        type: 'category',
        data: raw.dates,
        boundaryGap: false,
        axisLabel: { fontSize: 11 }
      },
      yAxis: [
        {
          type: 'value',
          name: `出口数量(${raw.unit_quantity})`,
          position: 'left',
          axisLabel: { fontSize: 11, formatter: (val: number) => val?.toFixed(0) ?? val },
          axisLine: { lineStyle: { color: colorQuantity } }
        },
        {
          type: 'value',
          name: `出口单价(${raw.unit_price})`,
          position: 'right',
          axisLabel: { fontSize: 11, formatter: (val: number) => val?.toFixed(0) ?? val },
          axisLine: { lineStyle: { color: colorPrice } },
          splitLine: { show: false }
        }
      ],
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 32, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series: [
        {
          name: '出口数量',
          type: 'line',
          data: raw.quantity,
          smooth: true,
          connectNulls: true,
          yAxisIndex: 0,
          lineStyle: { color: colorQuantity, width: 1.5 },
          itemStyle: { color: colorQuantity },
          symbol: 'none'
        },
        {
          name: '出口单价',
          type: 'line',
          data: raw.price,
          smooth: true,
          connectNulls: true,
          yAxisIndex: 1,
          lineStyle: { color: colorPrice, width: 1.5 },
          itemStyle: { color: colorPrice },
          symbol: 'none'
        }
      ]
    } as EChartsCoreOption
  })

  // ==================== 数据导出 ====================

  function exportToExcel() {
    const allDates = dates.value
    if (allDates.length === 0) return

    // 收集所有图表的数据
    const headers = ['日期']
    const dataMap = new Map<string, Record<string, string | number>>()

    // 初始化行
    for (const d of allDates) {
      dataMap.set(d, { 日期: d })
    }

    // 遍历所有图表分组
    for (const group of CHART_GROUPS) {
      const names = group.subGroups
        ? group.subGroups.flatMap((sg) => sg.factorNames)
        : group.factorNames

      for (const name of names) {
        headers.push(name)
        const series = allData.value[name]
        if (!series) {
          for (const d of allDates) {
            dataMap.get(d)![name] = ''
          }
          continue
        }
        const valueMap = new Map<string, number | null>()
        series.dates.forEach((d, i) => {
          valueMap.set(d?.substring(0, 10), series.values[i])
        })
        for (const d of allDates) {
          const key = d?.substring(0, 10)
          const v = valueMap.get(key)
          dataMap.get(d)![name] = v != null ? v : ''
        }
      }
    }

    const rows = Array.from(dataMap.values())
    const csvContent = [
      headers.join(','),
      ...rows.map((row) => headers.map((h) => row[h] ?? '').join(','))
    ].join('\n')

    const BOM = '\uFEFF'
    const blob = new Blob([BOM + csvContent], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `牛肉市场宏观分析_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
    link.click()
    URL.revokeObjectURL(url)
  }

  // ==================== 初始化（由父组件显式调用 init） ====================

  const cpiStore = useMacroAnalysisStore()
  let _initialized = false

  /** 父组件调用，加载默认日期范围的数据 */
  function init() {
    if (_initialized) return
    _initialized = true
    const start = cpiStore.displayDateStart || dayjs().subtract(1, 'year').format('YYYY-MM-DD')
    const end = cpiStore.displayDateEnd || dayjs().format('YYYY-MM-DD')
    fetchAllData(start, end)
    fetchBrazilExportData()
  }

  // 日期变化 → 重新加载
  watch(
    () => [cpiStore.displayDateStart, cpiStore.displayDateEnd] as const,
    ([start, end]) => {
      if (start && end && _initialized) {
        fetchAllData(start, end)
      }
    }
  )

  return {
    loading,
    error,
    allData,
    dates,
    exportReady,
    chartGroups,
    liveCattlePriceOption,
    slaughterSubOptions,
    globalExportOption,
    chinaExportOption,
    chinaExportPriceOption,
    wholesalePriceOption,
    shippingIndexOption,
    brazilExportOption,
    init,
    fetchAllData,
    exportToExcel
  }
}
