/**
 * ECharts Option 构造器 — Brazil Dashboard 子集
 * ============================================
 *
 * PR-3 构建层优化（A2）：从原 echarts-builder.ts 抽出仅 BrazilDashboard 使用的 8 个函数，
 * 独立打包为异步 chunk，让 Brazil Tab 之外的页面（climate / country / global）首屏不必
 * 拉取这些图表逻辑。
 *
 * 使用方式（异步加载）：
 *   const {
 *     buildAreaChart,
 *     buildStackedLineChart,
 *     buildMultiLineChart,
 *     buildDualAxisLineChart,
 *     buildDualAxisMultiLineChart,
 *     buildCandlestickChart,
 *     buildB3ContinuousChart,
 *     buildCumulativeLineChart,
 *   } = await import('@/utils/cattle-global/echarts-builder-brazil')
 *
 * 原 `echarts-builder.ts` 保留所有原函数并 re-export 此处的 brazil 子集，
 * 因此其它页面（climate / country / industry）继续从原路径导入不会有 breaking change。
 *
 * 函数语义与原文件保持 100% 一致；本文件不修改任何业务逻辑。
 */

import type { EChartsCoreOption } from 'echarts/core'
import type { ChartMeta, PricePoint, PriceSeries, OHLCPoint } from '@/types/cattle-global'

/**
 * B3 连续合约组（PR-2 引入，用于 B3 期货 K 线 + 成交量右轴图）
 *
 * 临时在此处声明以保持 PR-3 brazil 子集可独立编译。
 * 完整定义应迁入 `@/types/cattle-global.ts`（PR-2 的待提交改动）。
 */
export interface B3ContractGroup {
  /** 合约标识 (e.g. "BGIK25") */
  monthCode: string
  /** 用户可读标签 (e.g. "5月2025") */
  label: string
  /** K线 OHLC 序列 */
  ohlc: OHLCPoint[]
  /** 成交量序列 */
  volume: PricePoint[]
  /** 每日对应的合约代码（用于 tooltip） */
  contractPoints: Array<{ date: string; symbol: string }>
}

// ── 内部共享工具（PALETTE / formatAxisValue / STD_DATAZOOM / ZOOM_GRID / DEFAULT_GRID 等）
//    由于原文件未导出这些常量，本文件做"自包含副本"，避免循环依赖；
//    数据结构与原文件保持完全一致，后续如有需要可统一抽到独立的 constants.ts。

/** 含 dataZoom 的 Grid 配置（bottom 80px + containLabel 确保 x轴标签/legend/dataZoom 不重叠） */
const ZOOM_GRID = { top: 40, right: 20, bottom: 80, left: 50, containLabel: true } as const

/** 标准 dataZoom 配置（slider + inside） */
const STD_DATAZOOM: Array<Record<string, unknown>> = [
  { type: 'slider', start: 0, end: 100, bottom: 30, height: 16 },
  { type: 'inside', start: 0, end: 100 }
]

/** 涨跌色令牌（通过 CSS 变量支持主题切换） */
function cssVar(name: string, fallback: string): string {
  if (typeof document === 'undefined') return fallback
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
}

/** 低饱和度多系列调色板（对齐 macro-analysis beef/chartColors.ts） */
const PALETTE = [
  '#5B8FF9',
  '#85A5FF',
  '#B4C6FF',
  '#5AD8A6',
  '#87E8DE',
  '#B5F5EC',
  '#F6903D',
  '#FFBA7C',
  '#FFE0C7',
  '#9270CA',
  '#B49FDF',
  '#D8C5F4',
  '#6DC284',
  '#95DEA3',
  '#C6EBD3',
  '#F66C6C',
  '#FF9F9F',
  '#FFD8D8',
  '#F6BD16',
  '#FAD870',
  '#FFF1C4'
] as const

/** 数值格式化（千分位，自适应精度） */
function formatAxisValue(v: number): string {
  if (v == null || isNaN(v)) return ''
  if (Math.abs(v) >= 1_000_000) return (v / 1_000_000).toFixed(2).replace(/\.?0+$/, '') + 'M'
  if (Math.abs(v) >= 10_000) return (v / 1_000).toFixed(1).replace(/\.?0+$/, '') + 'K'
  return v.toLocaleString('en-US', { maximumFractionDigits: 2 })
}

/**
 * 将非标准日期字符串规范化为 ECharts time 轴可解析的 ISO 日期。
 * - '2016'       → '2016-01-01'（年度数据）
 * - '1990-01'    → '1990-01-01'（月度数据）
 * - '2004-08-16' → '2004-08-16'（日度数据，保持不变）
 * - 季度 '2023Q1' → '2023-01-01' 等（后续扩展）
 */
function normalizeDate(dateStr: string): string {
  if (!dateStr) return dateStr
  // 已经是完整日期 YYYY-MM-DD
  if (/^\d{4}-\d{2}-\d{2}$/.test(dateStr)) return dateStr
  // YYYY-MM → YYYY-MM-01
  if (/^\d{4}-\d{2}$/.test(dateStr)) return dateStr + '-01'
  // YYYY → YYYY-01-01
  if (/^\d{4}$/.test(dateStr)) return dateStr + '-01-01'
  // 季度 YYYYQN → YYYY-MM-01
  const qMatch = dateStr.match(/^(\d{4})Q([1-4])$/)
  if (qMatch) {
    const qMonth = (parseInt(qMatch[2]) - 1) * 3 + 1
    return `${qMatch[1]}-${String(qMonth).padStart(2, '0')}-01`
  }
  return dateStr
}

/**
 * 根据数据频率返回 ECharts time 轴标签格式化函数。
 * - 年度: 仅显示年份 '2023'
 * - 季度: 显示 '2023Q1'
 * - 月度: 显示 '2023-01'
 * - 日度: 显示 '01-15'（同一年内）或 '2023-01-15'
 */
function makeTimeAxisLabelFormatter(frequency?: string): (value: number) => string {
  return (timestamp: number) => {
    const d = new Date(timestamp)
    const y = d.getFullYear()
    const m = String(d.getMonth() + 1).padStart(2, '0')
    const day = String(d.getDate()).padStart(2, '0')
    switch (frequency) {
      case '年度':
        return String(y)
      case '季度':
        return `${y}Q${Math.ceil((d.getMonth() + 1) / 3)}`
      case '月度':
        return `${y}-${m}`
      case '日度':
        return `${m}-${day}`
      default:
        return `${y}-${m}-${day}`
    }
  }
}

// ── 1. 面积折线图（概览-价格趋势） ──

export function buildAreaChart(
  data: PricePoint[],
  title?: string,
  color?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
  const clr = color || cssVar('--art-primary', '#5B8DEF')
  const dates = sorted.map((d) => d.date)
  const freq = meta?.frequency
  const isMultiYear = dates.length > 24
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' }
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: {
        rotate: dates.length > 30 ? 45 : 0,
        formatter: (value: string) => {
          if (freq === '年度') return value.slice(0, 4)
          if (freq === '季度') {
            const m = parseInt(value.slice(5, 7)) || 1
            return `${value.slice(0, 4)}Q${Math.ceil(m / 3)}`
          }
          if (freq === '月度') return value.slice(0, 7)
          if (freq === '日度') return value.slice(5, 10)
          return value
        }
      }
    },
    yAxis: { type: 'value', axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
    series: [
      {
        name: title || '',
        type: 'line',
        data: sorted.map((d) => d.value),
        areaStyle: { opacity: 0.15 },
        smooth: true,
        showSymbol: false,
        connectNulls: true,
        lineStyle: { width: 2, color: clr },
        itemStyle: { color: clr }
      }
    ],
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 30, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {})
  }
}

// ── 2. 双Y轴双折线图（CEPEA+IPEA 双折线） ──

export function buildDualAxisLineChart(
  leftData: PricePoint[],
  rightData: PricePoint[],
  leftName: string,
  rightName: string,
  leftColor?: string,
  rightColor?: string,
  leftUnit?: string,
  rightUnit?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const sortedLeft = [...leftData].sort((a, b) => a.date.localeCompare(b.date))
  const sortedRight = [...rightData].sort((a, b) => a.date.localeCompare(b.date))
  const isMultiYear = sortedLeft.length > 24

  const leftAxisName = leftUnit ? `${leftName}（${leftUnit}）` : leftName
  const rightAxisName = rightUnit ? `${rightName}（${rightUnit}）` : rightName

  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const date = params[0].axisValue ?? ''
        const lines = [`<strong>${date}</strong>`]
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          lines.push(`${p.marker} ${p.seriesName}: <strong>${Number(p.value).toFixed(2)}</strong>`)
        }
        return lines.join('<br/>')
      }
    },
    legend: {
      data: [leftName, rightName],
      bottom: 0,
      type: 'scroll',
      textStyle: { fontSize: 11, color: cssVar('--el-text-color-primary', '#303133') }
    },
    xAxis: {
      type: 'category',
      data: sortedLeft.map((d) => d.date),
      axisLabel: { rotate: sortedLeft.length > 30 ? 45 : 0 }
    },
    yAxis: [
      {
        type: 'value',
        name: leftAxisName,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      },
      {
        type: 'value',
        name: rightAxisName,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      }
    ],
    series: [
      {
        name: leftName,
        type: 'line',
        data: sortedLeft.map((d) => d.value),
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        lineStyle: { width: 2, color: leftColor || cssVar('--art-primary', '#5B8DEF') },
        itemStyle: { color: leftColor || cssVar('--art-primary', '#5B8DEF') }
      },
      {
        name: rightName,
        type: 'line',
        yAxisIndex: 1,
        data: sortedRight.map((d) => d.value),
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        lineStyle: { width: 2, color: rightColor || cssVar('--art-error', '#ef4444') },
        itemStyle: { color: rightColor || cssVar('--art-error', '#ef4444') }
      }
    ],
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {})
  }
}

// ── 2c. 双Y轴多系列折线图（左轴多系列BRL + 右轴多系列USD） ──

export function buildDualAxisMultiLineChart(
  leftSeries: PriceSeries[],
  rightSeries: PriceSeries[],
  title?: string,
  meta?: ChartMeta,
  leftUnit?: string,
  rightUnit?: string
): EChartsCoreOption {
  // 使用 category 轴 + 日期并集，各 series 按日期映射（缺失=null，connectNulls=false）
  const allDatesSet = new Set<string>()
  for (const s of [...leftSeries, ...rightSeries]) {
    for (const d of s.data) allDatesSet.add(d.date)
  }
  const allDates = [...allDatesSet].sort()
  const freq = meta?.frequency
  const isMultiYear = allDates.length > 24

  const leftChartSeries = leftSeries.map((s, i) => {
    const valueMap = new Map(s.data.map((d) => [d.date, d.value]))
    return {
      name: s.name,
      type: 'line' as const,
      yAxisIndex: 0,
      data: allDates.map((d) => valueMap.get(d) ?? null),
      smooth: true,
      showSymbol: false,
      connectNulls: false,
      lineStyle: { width: 1.5, color: PALETTE[i % PALETTE.length] },
      itemStyle: { color: PALETTE[i % PALETTE.length] }
    }
  })

  const rightChartSeries = rightSeries.map((s, i) => {
    const valueMap = new Map(s.data.map((d) => [d.date, d.value]))
    return {
      name: `${s.name} (USD)`,
      type: 'line' as const,
      yAxisIndex: 1,
      data: allDates.map((d) => valueMap.get(d) ?? null),
      smooth: true,
      showSymbol: false,
      connectNulls: false,
      lineStyle: {
        width: 1.5,
        color: PALETTE[(leftSeries.length + i) % PALETTE.length],
        type: 'dashed' as const
      },
      itemStyle: { color: PALETTE[(leftSeries.length + i) % PALETTE.length] }
    }
  })

  const allLegendData = [
    ...leftChartSeries.map((s) => s.name),
    ...rightChartSeries.map((s) => s.name)
  ]

  const leftAxisName = leftUnit ? `BRL价格（${leftUnit}）` : 'BRL价格'
  const rightAxisName = rightUnit ? `USD价格（${rightUnit}）` : 'USD价格'

  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' }
    },
    legend: {
      data: allLegendData,
      bottom: 0,
      type: 'scroll',
      textStyle: { fontSize: 11, color: cssVar('--el-text-color-primary', '#303133') }
    },
    xAxis: {
      type: 'category',
      data: allDates,
      axisLabel: {
        rotate: allDates.length > 30 ? 45 : 0,
        formatter: (value: string) => {
          if (freq === '年度') return value.slice(0, 4)
          if (freq === '季度') {
            const m = parseInt(value.slice(5, 7)) || 1
            return `${value.slice(0, 4)}Q${Math.ceil(m / 3)}`
          }
          if (freq === '月度') return value.slice(0, 7)
          if (freq === '日度') return value.slice(5, 10)
          return value
        }
      }
    },
    yAxis: [
      {
        type: 'value',
        name: leftAxisName,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      },
      {
        type: 'value',
        name: rightAxisName,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      }
    ],
    series: [...leftChartSeries, ...rightChartSeries],
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {})
  }
}

// ── 3. K线图（价格-期货OHLC + 持仓量） ──

export function buildCandlestickChart(
  ohlcData: OHLCPoint[],
  oiData?: PricePoint[],
  meta?: ChartMeta,
  priceUnit?: string,
  oiUnit?: string
): EChartsCoreOption {
  const sorted = [...ohlcData].sort((a, b) => a.date.localeCompare(b.date))
  const isMultiYear = sorted.length > 24

  const priceAxisName = priceUnit ? `价格（${priceUnit}）` : '价格'
  const oiAxisName = oiUnit ? `持仓量（${oiUnit}）` : '持仓量'

  const seriesArr: any[] = [
    {
      name: 'K线',
      type: 'candlestick',
      data: sorted.map((d) => [d.open, d.close, d.low, d.high]),
      itemStyle: {
        color: cssVar('--art-error', '#ef4444'),
        color0: cssVar('--art-success', '#22c55e'),
        borderColor: cssVar('--art-error', '#ef4444'),
        borderColor0: cssVar('--art-success', '#22c55e')
      }
    }
  ]
  const yAxisArr: any[] = [
    {
      type: 'value',
      name: priceAxisName,
      scale: true,
      alignTicks: true,
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    }
  ]
  if (oiData && oiData.length > 0) {
    yAxisArr.push({
      type: 'value',
      name: oiAxisName,
      scale: true,
      alignTicks: true,
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    })
    seriesArr.push({
      name: '持仓量',
      type: 'line',
      yAxisIndex: 1,
      data: oiData.map((d) => d.value),
      smooth: true,
      connectNulls: true,
      symbol: 'none',
      lineStyle: { width: 1, color: cssVar('--art-warning', '#f59e0b') },
      itemStyle: { color: cssVar('--art-warning', '#f59e0b') }
    })
  }
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const date = params[0].axisValue ?? ''
        const lines = [`<strong>${date}</strong>`]
        for (const p of params) {
          if (p.seriesType === 'candlestick') {
            const d = p.data
            lines.push(`开盘: ${d[1] ?? '--'} | 收盘: ${d[2] ?? '--'}`)
            lines.push(`最低: ${d[3] ?? '--'} | 最高: ${d[4] ?? '--'}`)
          } else {
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${p.value != null ? Number(p.value).toFixed(2) : '--'}</strong>`
            )
          }
        }
        return lines.join('<br/>')
      }
    },
    xAxis: {
      type: 'category',
      data: sorted.map((d) => d.date),
      axisLabel: { rotate: sorted.length > 30 ? 45 : 0 }
    },
    yAxis: yAxisArr,
    series: seriesArr,
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {})
  }
}

// ── 3b. B3 连续合约图（K线 + 成交量右轴 + 合约信息 tooltip） ──

export function buildB3ContinuousChart(
  group: B3ContractGroup,
  meta?: ChartMeta,
  priceUnit?: string,
  volUnit?: string
): EChartsCoreOption {
  const sorted = [...group.ohlc].sort((a, b) => a.date.localeCompare(b.date))
  const sortedVol = [...group.volume].sort((a, b) => a.date.localeCompare(b.date))

  if (!sorted.length) {
    return {
      xAxis: { type: 'category', data: [] },
      yAxis: [{ type: 'value' }, { type: 'value' }],
      series: []
    }
  }

  const isMultiYear = sorted.length > 24

  const priceAxisName = priceUnit ? `价格（${priceUnit}）` : '价格'
  const volAxisName = volUnit ? `成交量（${volUnit}）` : '成交量'

  const dateSymbolMap = new Map<string, string>()
  for (const cp of group.contractPoints) {
    dateSymbolMap.set(cp.date, cp.symbol)
  }

  const xAxisData = sorted.map((d) => d.date)

  const volValueMap = new Map<string, number>()
  for (const v of sortedVol) {
    volValueMap.set(v.date, v.value)
  }

  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const date = params[0].axisValue ?? ''
        const symbol = dateSymbolMap.get(date) || ''
        const lines = [`<strong>${date}</strong>${symbol ? ` | 合约: ${symbol}` : ''}`]
        for (const p of params) {
          if (p.seriesType === 'candlestick') {
            const d = p.data
            lines.push(`开盘: ${d[1] != null ? d[1] : '--'} | 收盘: ${d[2] != null ? d[2] : '--'}`)
            lines.push(`最低: ${d[3] != null ? d[3] : '--'} | 最高: ${d[4] != null ? d[4] : '--'}`)
          } else {
            const v = p.value
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${v != null ? Number(v).toLocaleString('en-US', { maximumFractionDigits: 0 }) : '--'}</strong>`
            )
          }
        }
        return lines.join('<br/>')
      }
    },
    xAxis: {
      type: 'category',
      data: xAxisData,
      axisLabel: { rotate: xAxisData.length > 30 ? 45 : 0 }
    },
    yAxis: [
      {
        type: 'value',
        name: priceAxisName,
        scale: true,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      },
      {
        type: 'value',
        name: volAxisName,
        scale: true,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      }
    ],
    series: [
      {
        name: group.label,
        type: 'candlestick',
        yAxisIndex: 0,
        data: sorted.map((d) => [d.open, d.close, d.low, d.high]),
        itemStyle: {
          color: cssVar('--art-error', '#ef4444'),
          color0: cssVar('--art-success', '#22c55e'),
          borderColor: cssVar('--art-error', '#ef4444'),
          borderColor0: cssVar('--art-success', '#22c55e')
        }
      },
      {
        name: '成交量',
        type: 'bar',
        yAxisIndex: 1,
        data: xAxisData.map((d) => volValueMap.get(d) ?? null),
        itemStyle: {
          color: cssVar('--art-warning-light', 'rgba(245, 158, 11, 0.3)')
        }
      }
    ],
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {})
  }
}

// ── 8. 多系列折线图（价格-分类价格对比） ──

export function buildMultiLineChart(
  series: PriceSeries[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  // 使用 category 轴：取所有 series 日期并集，各 series 按日期映射（缺失=null，connectNulls=true 跨空连接）
  const allDatesSet = new Set<string>()
  for (const s of series) {
    for (const d of s.data) allDatesSet.add(d.date)
  }
  const allDates = [...allDatesSet].sort()
  const freq = meta?.frequency
  const isMultiYear = allDates.length > 24

  // ── 数量级分组：max/min 比 > 5 倍的 series 放右轴 ──
  // 用户场景：FAO 牛肉 USD 图 — 生鲜牛奶（100-500）vs 牛肉（1000-3700）数量级差 5-30 倍
  // 单 yAxis 时低量级被压成贴 0 平线；拆双轴解决
  const seriesMax = series.map((s) => {
    let m = 0
    for (const d of s.data) if (d.value > m) m = d.value
    return m
  })
  const globalMax = Math.max(0, ...seriesMax)
  // 阈值：右轴 candidate 的 max < globalMax / 5（数量级差距 ≥ 5 倍）
  const useDualAxis = series.length >= 2 && globalMax > 0
    && seriesMax.some((m) => m > 0 && m < globalMax / 5)
  const seriesYAxisIndex: number[] = series.map((s, i) => {
    // 1. 显式 yAxisIndex 优先
    if (s.yAxisIndex != null) return s.yAxisIndex
    // 2. 双轴模式 + 数量级 < globalMax/5 → 右轴
    if (useDualAxis && seriesMax[i] > 0 && seriesMax[i] < globalMax / 5) return 1
    // 3. 默认左轴
    return 0
  })

  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' }
    },
    legend: {
      data: series.map((s) => s.name),
      bottom: 0,
      type: 'scroll',
      textStyle: { fontSize: 11 }
    },
    xAxis: {
      type: 'category',
      data: allDates,
      axisLabel: {
        rotate: allDates.length > 30 ? 45 : 0,
        formatter: (value: string) => {
          if (freq === '年度') return value.slice(0, 4)
          if (freq === '季度') {
            const m = parseInt(value.slice(5, 7)) || 1
            return `${value.slice(0, 4)}Q${Math.ceil(m / 3)}`
          }
          if (freq === '月度') return value.slice(0, 7)
          if (freq === '日度') return value.slice(5, 10)
          return value
        }
      }
    },
    yAxis: useDualAxis
      ? [
          { type: 'value', axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
          { type: 'value', axisLabel: { formatter: (v: number) => formatAxisValue(v) } }
        ]
      : { type: 'value', axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
    series: series.map((s, i) => {
      const valueMap = new Map(s.data.map((d) => [d.date, d.value]))
      return {
        name: s.name,
        type: 'line' as const,
        yAxisIndex: seriesYAxisIndex[i],
        data: allDates.map((d) => valueMap.get(d) ?? null),
        smooth: true,
        showSymbol: false,
        connectNulls: true,
        lineStyle: { width: 1.5, color: PALETTE[i % PALETTE.length] },
        itemStyle: { color: PALETTE[i % PALETTE.length] }
      }
    }),
    grid: isMultiYear
      ? useDualAxis ? { ...ZOOM_GRID, right: 60 } : { ...ZOOM_GRID }
      : useDualAxis ? { left: 60, right: 60, top: 40, bottom: 60, containLabel: true } : { left: 60, right: 30, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {})
  }
}

// ── 8.1 堆叠折线图（多系列堆叠面积折线） ──

export function buildStackedLineChart(
  series: PriceSeries[],
  title?: string,
  meta?: ChartMeta,
  yMin?: number,
  yMax?: number
): EChartsCoreOption {
  const firstData = series[0]?.data || []
  const isMultiYear = firstData.length > 24
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const date = params[0].axisValue ?? ''
        const lines = [`<strong>${date}</strong>`]
        let total = 0
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          const v = Number(p.value)
          total += v
          lines.push(`${p.marker} ${p.seriesName}: <strong>${v.toFixed(2)}</strong>`)
        }
        lines.push('<hr style="margin:4px 0; border-color:var(--default-border)"/>')
        lines.push(`<span style="font-weight:600">合计: ${total.toFixed(2)}</span>`)
        return lines.join('<br/>')
      }
    },
    legend: {
      data: series.map((s) => s.name),
      bottom: 0,
      type: 'scroll',
      textStyle: { fontSize: 11 }
    },
    xAxis: {
      type: 'category',
      data: firstData.map((d) => d.date),
      axisLabel: { rotate: firstData.length > 30 ? 45 : 0 }
    },
    yAxis: {
      type: 'value',
      min: yMin,
      max: yMax,
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    series: series.map((s, i) => ({
      name: s.name,
      type: 'line' as const,
      stack: 'total',
      smooth: true,
      connectNulls: true,
      symbol: 'none',
      areaStyle: { opacity: 0.5, color: PALETTE[i % PALETTE.length] },
      lineStyle: { width: 1.5, color: PALETTE[i % PALETTE.length] },
      itemStyle: { color: PALETTE[i % PALETTE.length] },
      data: s.data.map((d) => d.value)
    })),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {})
  }
}

// ── 10. 累计折线图（多系列，每个系列按时间累计叠加） ──

export function buildCumulativeLineChart(
  series: PriceSeries[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  if (!series.length) {
    return {
      xAxis: { type: 'category', data: [] },
      yAxis: { type: 'value' },
      series: []
    }
  }

  const allDatesSet = new Set<string>()
  for (const s of series) {
    for (const d of s.data) {
      allDatesSet.add(d.date)
    }
  }
  const allDates = Array.from(allDatesSet).sort()

  const isMultiYear = allDates.length > 24

  const seriesData: Array<{
    name: string
    cumulativeValues: number[]
  }> = series.map((s, i) => {
    const valueMap = new Map<string, number>()
    for (const d of s.data) {
      valueMap.set(d.date, d.value)
    }

    let runningTotal = 0
    const cumulativeValues: number[] = []
    for (const date of allDates) {
      const v = valueMap.get(date) || 0
      runningTotal += v
      cumulativeValues.push(runningTotal)
    }

    return {
      name: s.name,
      cumulativeValues
    }
  })

  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const date = params[0].axisValue ?? ''
        const lines = [`<strong>${date}</strong>`]
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          lines.push(
            `${p.marker} ${p.seriesName}: <strong>${formatAxisValue(Number(p.value))}</strong>`
          )
        }
        return lines.join('<br/>')
      }
    },
    legend: {
      data: seriesData.map((s) => s.name),
      bottom: 0,
      type: 'scroll',
      textStyle: { fontSize: 11, color: cssVar('--el-text-color-primary', '#303133') }
    },
    xAxis: {
      type: 'category',
      data: allDates,
      axisLabel: { rotate: allDates.length > 30 ? 45 : 0 }
    },
    yAxis: {
      type: 'value',
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    series: seriesData.map((s, i) => ({
      name: s.name,
      type: 'line' as const,
      data: s.cumulativeValues,
      smooth: true,
      connectNulls: true,
      symbol: 'none',
      areaStyle: { opacity: 0.1 },
      lineStyle: { width: 1.5, color: PALETTE[i % PALETTE.length] },
      itemStyle: { color: PALETTE[i % PALETTE.length] }
    })),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {})
  }
}

// ── 11. 简单单系列折线图 ──

export function buildSimpleLineChart(
  data: { date: string; value: number }[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  if (!data.length)
    return { xAxis: { type: 'category', data: [] }, yAxis: { type: 'value' }, series: [] }

  const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
  const dates = sorted.map((d) => d.date)
  const values = sorted.map((d) => d.value)
  const isMultiYear = dates.length > 24

  return {
    tooltip: {
      trigger: 'axis',
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const p = params[0]
        return `<strong>${p.axisValue}</strong><br/>${p.marker} <strong>${formatAxisValue(Number(p.value))}</strong>`
      }
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: { rotate: dates.length > 30 ? 45 : 0 }
    },
    yAxis: {
      type: 'value',
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    series: [
      {
        type: 'line',
        data: values,
        smooth: true,
        symbol: 'none',
        areaStyle: { opacity: 0.15, color: PALETTE[0] },
        lineStyle: { width: 2, color: PALETTE[0] },
        itemStyle: { color: PALETTE[0] }
      }
    ],
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {})
  }
}

// ── 12. 横向柱状图 (Bar chart) ──

export function buildBarChart(
  categories: string[],
  values: number[],
  title?: string,
  unit?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  if (!categories.length)
    return { xAxis: { type: 'category', data: [] }, yAxis: { type: 'value' }, series: [] }

  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const p = params[0]
        return `<strong>${p.name}</strong><br/>${p.marker} <strong>${formatAxisValue(Number(p.value))}</strong> ${unit || ''}`
      }
    },
    xAxis: {
      type: 'value',
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    yAxis: {
      type: 'category',
      data: categories,
      inverse: true,
      axisLabel: { width: 120, overflow: 'truncate' }
    },
    series: [
      {
        type: 'bar',
        data: values.map((v, i) => ({
          value: v,
          itemStyle: { color: PALETTE[i % PALETTE.length] }
        })),
        barMaxWidth: 24
      }
    ],
    grid: { left: 130, right: 30, top: 20, bottom: 20, containLabel: true }
  }
}

// ── 13. 分组柱状图 (Grouped Bar chart) ──

export function buildGroupedBarChart(
  categories: string[],
  groups: { name: string; data: number[] }[],
  title?: string,
  unit?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  if (!categories.length || !groups.length)
    return { xAxis: { type: 'category', data: [] }, yAxis: { type: 'value' }, series: [] }

  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
    },
    legend: {
      data: groups.map((g) => g.name),
      bottom: 0,
      textStyle: { fontSize: 11, color: cssVar('--el-text-color-primary', '#303133') }
    },
    xAxis: {
      type: 'category',
      data: categories,
      axisLabel: { rotate: 30, width: 100, overflow: 'truncate' }
    },
    yAxis: {
      type: 'value',
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    series: groups.map((g, i) => ({
      name: g.name,
      type: 'bar' as const,
      data: g.data,
      itemStyle: { color: PALETTE[i % PALETTE.length] },
      barMaxWidth: 32
    })),
    grid: { left: 60, right: 20, top: 20, bottom: 60, containLabel: true }
  }
}
