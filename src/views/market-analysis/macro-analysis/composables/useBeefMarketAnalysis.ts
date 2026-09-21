/**
 * useBeefMarketAnalysis — 牛肉市场宏观分析 composable
 *
 * 统一调用 /market-data/macro 接口，获取"牧集数据-宏观数据"分类下的所有字段，
 * 按 factor_name 分组构建时间序列，为各组图表生成 ECharts 配置。
 *
 * 图表完全继承 CPI 折线图的样式基准：配色体系、坐标轴格式、图例样式、tooltip 交互。
 */
import { ref, computed, watch } from 'vue'
import { getMacroData, type MacroDataRecord } from '@/api/market/macro-data'
import { getMarketPrices, type MarketPriceRecord } from '@/api/market/market-price'
import { normalizePartName } from './usePartNameMap'
import { extractDate } from './beef/merged-record'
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
      '澳大利亚牛肉（不含下水）出口量',
      '美国牛肉（不含下水）出口量',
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
      '美国对华牛肉（不含下水）出口量',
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
    factorNames: ['波罗的海干散货指数', '巴拿马型运费指数', '海岬型运费指数', '超灵便型船运价指数']
  }
]

// ==================== 模块级共享状态 ====================
//
// P0 优化：useBeefMarketAnalysis 被 index.vue (CPI Tab) 和 BeefMarketTab.vue
// (海外市场 Tab) 各实例化一次，原本各自独立拉取相同宏观数据（2,749 条 / 6 页）。
// 现将数据状态提升为模块级单例，两个实例共享同一份数据，init() 只执行一次。
//

const _shared = {
  loading: ref(false),
  error: ref<string | null>(null),
  allData: ref<Record<string, MacroTimeSeries>>({}),
  exportReady: ref(false),
  importedBeef8pc: ref<{ dates: string[]; values: (number | null)[] }>({
    dates: [],
    values: []
  }),
  brazilExportData: ref<{
    dates: string[]
    quantity: (number | null)[]
    price: (number | null)[]
    unit_quantity: string
    unit_price: string
  } | null>(null),
  initialized: false,
  _fetchMacroPromise: null as Promise<void> | null,
  _fetch8pcPromise: null as Promise<void> | null,
  _fetchBrazilPromise: null as Promise<void> | null,
  _cachedStart: '' as string,
  _cachedEnd: '' as string
}

// ==================== Composable ====================

export function useBeefMarketAnalysis() {
  const loading = _shared.loading
  const error = _shared.error
  const allData = _shared.allData
  const chartGroups = ref<ChartGroup[]>(CHART_GROUPS)
  const exportReady = _shared.exportReady

  // 进口牛肉八件套中位数（必孚数据 / 巴西 / 牛前八件套 / 中间价），单位 元/公斤
  // 与"牛肉各部位价格走势"图取数口径一致
  const importedBeef8pc = _shared.importedBeef8pc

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
    // 牛肉-猪肉对比图所需因子（不属于任何静态 CHART_GROUP 分组，单独补齐取数）
    names.add('猪肉批发价格')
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
   * 优化：
   * - 防重复请求（多 composable 实例并发调用只发一次）
   * - 日期范围缓存：相同范围不重复请求
   * - 首请求探总量 → 剩余页并发拉取
   */
  async function fetchAllData(startDate?: string, endDate?: string) {
    // 日期范围缓存命中 → 跳过
    if (_shared._fetchMacroPromise) return _shared._fetchMacroPromise
    if (
      _shared.allData.value &&
      Object.keys(_shared.allData.value).length > 0 &&
      (!startDate || _shared._cachedStart <= startDate) &&
      (!endDate || _shared._cachedEnd >= endDate)
    ) {
      return
    }

    loading.value = true
    error.value = null

    _shared._fetchMacroPromise = (async () => {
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

      const processPage = (data: MacroDataRecord[]) => {
        for (const item of data) {
          const name = item.factor_name
          if (!name) continue
          if (!factorMap[name]) {
            factorMap[name] = {
              dates: [],
              values: [],
              unit: item.unit,
              source: (item.source || (item as unknown as Record<string, unknown>).macro_source) as
                | string
                | undefined
            }
          }
          factorMap[name].dates.push(item.date)
          factorMap[name].values.push(item.metric_value)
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
      _shared._cachedStart = startDate || ''
      _shared._cachedEnd = endDate || ''
    } catch (e: unknown) {
      error.value = (e as Error)?.message || '数据加载失败'
    } finally {
      loading.value = false
      _shared._fetchMacroPromise = null
    }
    })()
    return _shared._fetchMacroPromise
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

  // ==================== 进口牛肉八件套中位数（必孚数据口径） ====================

  /** 取中位数（中间价） */
  function medianOf(values: number[]): number {
    if (!values.length) return 0
    const sorted = [...values].sort((a, b) => a - b)
    const mid = Math.floor(sorted.length / 2)
    if (sorted.length % 2 === 0) return (sorted[mid - 1] + sorted[mid]) / 2
    return sorted[mid]
  }

  /**
   * 拉取"进口牛肉八件套中位数"：必孚数据 + 巴西 + 牛前8件套（归一化为牛前八件套）+ 现货，
   * 按日计算所有厂号价格的中位数（中间价），单位由 元/吨 换算为 元/公斤。
   * 取数口径与"牛肉各部位价格走势"图保持一致。
   *
   * P1 优化：直接调用 getMarketPrices 传入 dataSource/origin/supplyType/productName
   * 服务端过滤，返回 ~4K 条（vs 原 store.fetchAll 拉全量 266K 条再前端过滤，98.3% 减少）。
   * 单页即可完成（pageSize=10000），无需游标分页。
   * 防重复（同 _shared 模块级单例）。
   */
  async function fetchImportedBeef8pcPrice(startDate?: string, endDate?: string) {
    if (_shared._fetch8pcPromise) return _shared._fetch8pcPromise

    _shared._fetch8pcPromise = (async () => {
      try {
        const targetPart = normalizePartName('牛前8件套')
        // 归一化映射表中所有映射到"牛前八件套"的原始名（含空格/全半角变体）
        const productNameVariants = '牛前8件套,牛前八件套,八件套,前八,八切,牛前 8 件套'
        const params: Record<string, unknown> = {
          page: 1,
          pageSize: 10000,
          productCategory: '牛产品',
          dataSource: '必孚数据',
          origin: '巴西',
          supplyType: '现货',
          productName: productNameVariants
        }
        if (startDate) params.startDate = startDate
        if (endDate) params.endDate = endDate

        const res = await getMarketPrices(params)
        if (!res || !res.data) throw new Error('进口八件套数据获取失败')

        const allRecords: MarketPriceRecord[] = [...res.data]

        // 后续页：游标分页（数据量 ~4K，通常 1 页即可，保留游标以处理边界）
        if (res.total > res.data.length) {
          let cursorDate: string | null = null
          let cursorId: number | null = null
          if (res.data.length > 0) {
            const last = res.data[res.data.length - 1]
            cursorDate = String(last.date ?? '')
            cursorId = Number(last.id ?? 0)
          }
          const totalPages = Math.ceil(res.total / 10000)
          for (let p = 2; p <= totalPages; p++) {
            if (!cursorDate || !cursorId) break
            try {
              const pageRes = await getMarketPrices({
                ...params,
                cursorDate,
                cursorId
              })
              if (!pageRes || !pageRes.data || pageRes.data.length === 0) break
              allRecords.push(...pageRes.data)
              const last = pageRes.data[pageRes.data.length - 1]
              cursorDate = String(last.date ?? '')
              cursorId = Number(last.id ?? 0)
            } catch (err) {
              console.warn(`[BeefMarket] 8pc cursor page ${p} failed:`, err)
              break
            }
          }
        }

        // 前端过滤：归一化 product_name 匹配牛前8件套
        const grouped = new Map<string, number[]>()
        for (const r of allRecords) {
          if (normalizePartName(String(r.product_name ?? '')) !== targetPart) continue
          const d = extractDate(String(r.date ?? ''))
          const price = Number(r.price ?? 0)
          if (!d || !price || price <= 0) continue
          if (!grouped.has(d)) grouped.set(d, [])
          grouped.get(d)!.push(price)
        }

        const sortedDates = Array.from(grouped.keys()).sort()
        const values = sortedDates.map((d) => Number((medianOf(grouped.get(d)!) / 1000).toFixed(2)))
        importedBeef8pc.value = { dates: sortedDates, values }
      } catch (e) {
        console.warn('[BeefMarket] 进口牛肉八件套均价加载失败:', e)
        importedBeef8pc.value = { dates: [], values: [] }
      } finally {
        _shared._fetch8pcPromise = null
      }
    })()
    return _shared._fetch8pcPromise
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
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        name: (overrides.yAxis as any)?.name,
        axisLabel: {
          fontSize: 11,
          formatter:
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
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
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    } as any)
  })

  /** 图6：牛肉批发价格走势（叠加进口八件套、价差折线、比值折线）
   *  左轴①（元/公斤）：牛肉批发价格
   *  左轴②（元/公斤，offset 55）：进口八件套中位数（独立轴）
   *  右轴①：批发/八件套比值 折线（锚定右轴，scale:true 不强制从 0 起）
   *  右轴②（offset 50）：批发-八件套价差 折线（独立轴，scale:true 不强制从 0 起）
   */
  const wholesalePriceOption = computed<EChartsCoreOption>(() => {
    const group = CHART_GROUPS[5]
    const wholesale = alignSeries(dates.value, allData.value['牛肉批发价格'])
    const imported = alignSeries(dates.value, {
      factorName: '进口牛肉八件套中位数',
      dates: importedBeef8pc.value.dates,
      values: importedBeef8pc.value.values,
      unit: '元/公斤',
      source: '必孚数据'
    } as MacroTimeSeries)

    // 价差（元/公斤）= 批发 − 八件套
    const diff = dates.value.map((_, i) => {
      const a = wholesale[i]
      const b = imported[i]
      if (a == null || b == null || isNaN(Number(a)) || isNaN(Number(b))) return null
      return Number(a) - Number(b)
    })
    // 比值 = 批发 ÷ 八件套
    const ratio = dates.value.map((_, i) => {
      const a = wholesale[i]
      const b = imported[i]
      if (a == null || b == null || isNaN(Number(a)) || isNaN(Number(b)) || Number(b) === 0)
        return null
      return Number(a) / Number(b)
    })

    const series = [
      {
        name: '牛肉批发价格',
        type: 'line',
        yAxisIndex: 0,
        data: wholesale,
        smooth: true,
        connectNulls: true,
        lineStyle: { color: CHART_COLORS[0], width: 1.5 },
        itemStyle: { color: CHART_COLORS[0] },
        symbol: 'none'
      },
      {
        name: '进口牛肉八件套中位数',
        type: 'line',
        yAxisIndex: 1,
        data: imported,
        smooth: true,
        connectNulls: true,
        lineStyle: { color: CHART_COLORS[1], width: 1.5 },
        itemStyle: { color: CHART_COLORS[1] },
        symbol: 'none'
      },
      {
        name: '批发-八件套价差',
        type: 'line',
        yAxisIndex: 3,
        data: diff,
        smooth: true,
        connectNulls: true,
        lineStyle: { color: 'rgba(230,162,60,0.9)', width: 1.5 },
        itemStyle: { color: 'rgba(230,162,60,0.9)' },
        symbol: 'none'
      },
      {
        name: '批发/八件套比值',
        type: 'line',
        yAxisIndex: 2,
        data: ratio,
        smooth: true,
        connectNulls: true,
        lineStyle: { color: '#909399', width: 1.5, type: 'dashed' },
        itemStyle: { color: '#909399' },
        symbol: 'none'
      }
    ]

    return createBaseOption(group.title, dates.value, [], {
      legend: {
        data: series.map((s) => s.name),
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: {
        left: '5%',
        right: '3%',
        bottom: 60,
        top: 50,
        containLabel: true
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: (params: Record<string, unknown>) => {
          if (!Array.isArray(params) || !params.length) return ''
          const date = params[0].axisValue ?? ''
          const lines = [`<strong>${date}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            const v = Number(p.value)
            const digits = p.seriesName === '批发/八件套比值' ? 3 : 2
            const unit = p.seriesName === '批发/八件套比值' ? '' : ' 元/公斤'
            lines.push(`${p.marker} ${p.seriesName}: <strong>${v.toFixed(digits)}${unit}</strong>`)
          }
          return lines.join('<br/>')
        }
      },
      yAxis: [
        {
          // 左轴①：牛肉批发价格
          type: 'value',
          name: '牛肉 元/公斤',
          position: 'left',
          scale: true,
          axisLabel: { formatter: (val: number) => val?.toFixed(0) ?? val }
        },
        {
          // 左轴②：八件套中位数（offset向右偏移）
          type: 'value',
          name: '八件套 元/公斤',
          position: 'left',
          offset: 55,
          scale: true,
          splitLine: { show: false },
          axisLabel: { formatter: (val: number) => val?.toFixed(0) ?? val }
        },
        {
          // 右轴①：比值
          type: 'value',
          name: '比值',
          position: 'right',
          scale: true,
          splitLine: { show: false },
          axisLabel: { formatter: (val: number) => val?.toFixed(1) ?? val }
        },
        {
          // 右轴②：价差（offset）
          type: 'value',
          name: '价差 元/公斤',
          position: 'right',
          offset: 50,
          scale: true,
          splitLine: { show: false },
          axisLabel: { formatter: (val: number) => val?.toFixed(0) ?? val }
        }
      ],
      series
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    } as any)
  })

  /** 图7：牛肉 vs 猪肉 批发价格对比
   *  左轴（元/公斤）：牛肉批发价格、猪肉批发价格 折线
   *  右轴①：牛肉 ÷ 猪肉 比值 折线（不强制从 0 起）
   *  右轴②（offset 独立轴）：牛肉-猪肉价差 折线（不锚定左轴、不强制从 0 起，使用自身数值范围）
   *  图例置于图表底部（上方仅标题/副标题）；支持 dataZoom（内置滚轮缩放 + 底部滑块）
   */
  const beefPorkComparisonOption = computed<EChartsCoreOption>(() => {
    const beef = alignSeries(dates.value, allData.value['牛肉批发价格'])
    const pork = alignSeries(dates.value, allData.value['猪肉批发价格'])

    // 价差（元/公斤）= 牛肉 − 猪肉
    const diff = dates.value.map((_, i) => {
      const a = beef[i]
      const b = pork[i]
      if (a == null || b == null || isNaN(Number(a)) || isNaN(Number(b))) return null
      return Number((Number(a) - Number(b)).toFixed(2))
    })
    // 比值 = 牛肉 ÷ 猪肉
    const ratio = dates.value.map((_, i) => {
      const a = beef[i]
      const b = pork[i]
      if (a == null || b == null || isNaN(Number(a)) || isNaN(Number(b)) || Number(b) === 0)
        return null
      return Number((Number(a) / Number(b)).toFixed(3))
    })

    const series = [
      {
        name: '牛肉批发价格',
        type: 'line',
        yAxisIndex: 0,
        data: beef,
        smooth: true,
        connectNulls: true,
        lineStyle: { color: CHART_COLORS[0], width: 1.8 },
        itemStyle: { color: CHART_COLORS[0] },
        symbol: 'none'
      },
      {
        name: '猪肉批发价格',
        type: 'line',
        yAxisIndex: 1,
        data: pork,
        smooth: true,
        connectNulls: true,
        lineStyle: { color: CHART_COLORS[1], width: 1.8 },
        itemStyle: { color: CHART_COLORS[1] },
        symbol: 'none'
      },
      {
        name: '牛肉-猪肉价差',
        type: 'line',
        yAxisIndex: 3,
        data: diff,
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        lineStyle: { color: 'rgba(250,140,22,0.9)', width: 1.6 },
        itemStyle: { color: 'rgba(250,140,22,0.9)' }
      },
      {
        name: '牛肉/猪肉比值',
        type: 'line',
        yAxisIndex: 2,
        data: ratio,
        smooth: true,
        connectNulls: true,
        lineStyle: { color: CHART_COLORS[4], width: 1.8, type: 'dashed' },
        itemStyle: { color: CHART_COLORS[4] },
        symbol: 'none'
      }
    ]

    return {
      title: {
        text: '牛肉 vs 猪肉 批发价格对比',
        subtext: '左轴：牛肉批发价 / 猪肉批发价 (元/公斤)；右轴：比值 / 价差',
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
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any[]) => {
          if (!Array.isArray(params) || !params.length) return ''
          const date = params[0].axisValue ?? ''
          const lines = [`<strong>${date}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            const isRatio = p.seriesName === '牛肉/猪肉比值'
            const decimals = isRatio ? 3 : 2
            const unit = isRatio ? '' : ' 元/公斤'
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${Number(p.value).toFixed(decimals)}</strong>${unit}`
            )
          }
          return lines.join('<br/>')
        }
      },
      legend: {
        data: ['牛肉批发价格', '猪肉批发价格', '牛肉-猪肉价差', '牛肉/猪肉比值'],
        bottom: 6,
        type: 'scroll'
      },
      grid: { left: '5%', right: '3%', bottom: 58, top: 76, containLabel: true },
      dataZoom: [
        { type: 'inside', start: 0, end: 100 },
        {
          type: 'slider',
          start: 0,
          end: 100,
          bottom: 30,
          height: 18,
          borderColor: cssVar('--el-border-color-lighter', '#ebeef5'),
          fillerColor: 'rgba(64,158,255,0.12)',
          handleStyle: { color: cssVar('--el-color-primary', '#409eff') }
        }
      ],
      xAxis: {
        type: 'category',
        data: dates.value,
        boundaryGap: true,
        axisLabel: { formatter: (v: string) => (v ? v.substring(0, 7) : v) }
      },
      yAxis: [
        {
          // 左轴①：牛肉批发价格
          type: 'value',
          name: '牛肉 元/公斤',
          position: 'left',
          scale: true,
          axisLabel: { formatter: (v: number) => v?.toFixed(0) ?? v }
        },
        {
          // 左轴②：猪肉批发价格（offset向右偏移）
          type: 'value',
          name: '猪肉 元/公斤',
          position: 'left',
          offset: 55,
          scale: true,
          splitLine: { show: false },
          axisLabel: { formatter: (v: number) => v?.toFixed(0) ?? v }
        },
        {
          // 右轴①：比值
          type: 'value',
          name: '比值',
          position: 'right',
          scale: true,
          splitLine: { show: false },
          axisLabel: { formatter: (v: number) => v?.toFixed(1) ?? v }
        },
        {
          // 右轴②：价差（offset）
          type: 'value',
          name: '价差(元/公斤)',
          scale: true,
          position: 'right',
          offset: 50,
          splitLine: { show: false },
          axisLabel: { formatter: (v: number) => v?.toFixed(0) ?? v }
        }
      ],
      series
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    } as any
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

  const brazilExportData = _shared.brazilExportData

  async function fetchBrazilExportData() {
    if (_shared._fetchBrazilPromise) return _shared._fetchBrazilPromise
    _shared._fetchBrazilPromise = (async () => {
      const { data, error } = await getBrazilExportChartData()
      if (error || !data) {
        console.warn('[BeefMarket] 巴西出口数据加载失败:', error)
        return
      }
      brazilExportData.value = data
    })()
    return _shared._fetchBrazilPromise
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

    // 按数据周期控制器裁剪
    const dateStart = cpiStore.displayDateStart || ''
    const dateEnd = cpiStore.displayDateEnd || ''
    const keptIndices: number[] = raw.dates
      .map((d, i) => ({ d, i }))
      .filter(({ d }) => (!dateStart || d >= dateStart) && (!dateEnd || d <= dateEnd))
      .map(({ i }) => i)
    if (!keptIndices.length) {
      return {
        title: {
          text: '巴西牛肉出口',
          left: 'center',
          top: 4,
          textStyle: { fontSize: 14, fontWeight: 600, color: cssVar('--el-text-color-primary', '#303133') }
        },
        xAxis: { type: 'category', data: [] },
        yAxis: [{ type: 'value' }, { type: 'value' }],
        series: []
      } as EChartsCoreOption
    }
    const dates = keptIndices.map((i) => raw.dates[i])
    const quantity = keptIndices.map((i) => raw.quantity[i])
    const price = keptIndices.map((i) => raw.price[i])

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
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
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
        data: dates,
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
          data: quantity,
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
          data: price,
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

  /** 父组件调用，加载默认日期范围的数据（模块级单例，仅执行一次） */
  function init() {
    if (_shared.initialized) return
    _shared.initialized = true
    const start = cpiStore.displayDateStart || dayjs().subtract(1, 'year').format('YYYY-MM-DD')
    const end = cpiStore.displayDateEnd || dayjs().format('YYYY-MM-DD')
    fetchAllData(start, end)
    fetchBrazilExportData()
    fetchImportedBeef8pcPrice(start, end)
  }

  // 日期变化 → 重新加载（防重复：fetch 内部有 _fetchPromise 去重）
  watch(
    () => [cpiStore.displayDateStart, cpiStore.displayDateEnd] as const,
    ([start, end]) => {
      if (start && end && _shared.initialized) {
        fetchAllData(start, end)
        fetchImportedBeef8pcPrice(start, end)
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
    beefPorkComparisonOption,
    init,
    fetchAllData,
    exportToExcel
  }
}
