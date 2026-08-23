/**
 * ECharts K线图 / B3 连续合约图构造器
 * =======================================
 * buildCandlestickChart / buildB3ContinuousChart
 */

import type { EChartsCoreOption } from 'echarts/core'
import type { ChartMeta, PricePoint, OHLCPoint, B3ContinuousByMonth } from '@/types/cattle-global'
import {
  ZOOM_GRID,
  injectEmphasis,
  createDataZoom,
  cssVar,
  formatAxisValue,
  formatTooltipValue,
  formatXAxisLabels,
  formatTooltipDate,
  buildTitle,
  climateXAxisFormatter,
  type B3ContractGroup
} from './common'

export type { B3ContractGroup }

// ── 1. K线图（价格-期货OHLC + 持仓量） ──

export function buildCandlestickChart(
  ohlcData: OHLCPoint[],
  oiData?: PricePoint[],
  meta?: ChartMeta,
  priceUnit?: string,
  oiUnit?: string
): EChartsCoreOption {
  const sorted = [...ohlcData].sort((a, b) => a.date.localeCompare(b.date))
  const isMultiYear = sorted.length > 24
  const allDates = sorted.map((d) => d.date)

  const priceAxisName = priceUnit ? `价格（${priceUnit}）` : '价格'
  const oiAxisName = oiUnit ? `持仓量（${oiUnit}）` : '持仓量'

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const yAxisArr: any[] = [
    {
      type: 'value',
      name: priceAxisName,
      alignTicks: true,
      scale: true,
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    }
  ]
  if (oiData && oiData.length > 0) {
    yAxisArr.push({
      type: 'value',
      name: oiAxisName,
      alignTicks: true,
      scale: true,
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
    title: buildTitle(undefined, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const rawDate = params[0].axisValue ?? ''
        const tooltipDate = formatTooltipDate(rawDate, allDates)
        const lines = [`<strong>${tooltipDate}</strong>`]
        for (const p of params) {
          if (p.seriesType === 'candlestick') {
            const d = p.data
            lines.push(`开盘: ${d[1] ?? '--'} | 收盘: ${d[2] ?? '--'}`)
            lines.push(`最低: ${d[3] ?? '--'} | 最高: ${d[4] ?? '--'}`)
          } else {
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${formatTooltipValue(p.value)}</strong>`
            )
          }
        }
        return lines.join('<br/>')
      }
    },
    xAxis: {
      type: 'category',
      data: formatXAxisLabels(sorted.map((d) => d.date)),
      axisLabel: { rotate: sorted.length > 30 ? 45 : 0 }
    },
    yAxis: yAxisArr,
    series: injectEmphasis(seriesArr),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {})
  }
}

// ── 2. B3 连续合约图（K线 + 成交量右轴） ──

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
    title: buildTitle(undefined, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const rawDate = params[0].axisValue ?? ''
        const tooltipDate = formatTooltipDate(rawDate, xAxisData)
        const symbol = dateSymbolMap.get(rawDate) || ''
        const lines = [`<strong>${tooltipDate}</strong>${symbol ? ` | 合约: ${symbol}` : ''}`]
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
      axisLabel: {
        rotate: xAxisData.length > 30 ? 45 : 0,
        formatter: climateXAxisFormatter
      }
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
    series: injectEmphasis([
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
    ]),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(xAxisData) } : {})
  }
}

// ── 3. Renko 砖型图（价格驱动，忽略时间轴） ──

export interface RenkoBrick {
  /** 砖底价 */
  bottom: number
  /** 砖顶价 */
  top: number
  /** 涨砖 true / 跌砖 false */
  up: boolean
  /** 该砖形成（收盘触发）的日期 */
  date: string
}

/** 自适应砖大小：取收盘价中位绝对变动的 0.5 倍，下限为价格的 0.2% */
export function calcRenkoBrickSize(ohlc: OHLCPoint[]): number {
  const closes = ohlc.map((d) => d.close)
  if (!closes.length) return 0.5
  const changes: number[] = []
  for (let i = 1; i < closes.length; i++) changes.push(Math.abs(closes[i] - closes[i - 1]))
  if (!changes.length) return 0.5
  const mid = changes.slice().sort((a, b) => a - b)[Math.floor(changes.length / 2)]
  const avgClose = closes.reduce((s, v) => s + v, 0) / closes.length
  // 砖大小：中位日变动一半，下限为均价的 0.2%，保证不过碎也不过大
  const size = Math.max(mid * 0.5, avgClose * 0.002)
  return Math.round(size * 100) / 100
}

/** 从 OHLC 收盘价序列生成 Renko 砖序列（经典算法：单砖大小，反转一格即翻砖） */
export function buildRenkoBricks(ohlc: OHLCPoint[], brickSize: number): RenkoBrick[] {
  if (!ohlc.length) return []
  const bricks: RenkoBrick[] = []
  // 初始化锚点：首根收盘价向下取整到砖的整数倍（避免首砖方向偏差）
  let anchor = Math.floor(ohlc[0].close / brickSize) * brickSize

  for (const d of ohlc) {
    const close = d.close
    // 向下：价格跌破 anchor - brickSize 时逐块铺跌砖（方向反转一格即翻砖）
    while (close <= anchor - brickSize) {
      bricks.push({ bottom: anchor - brickSize, top: anchor, up: false, date: d.date })
      anchor -= brickSize
    }
    // 向上：价格突破 anchor + brickSize 时逐块铺涨砖
    while (close >= anchor + brickSize) {
      bricks.push({ bottom: anchor, top: anchor + brickSize, up: true, date: d.date })
      anchor += brickSize
    }
  }
  return bricks
}

/**
 * Renko 砖型图（B3 活牛期货等日度 OHLC 数据）
 *
 * 砖型图是时点图：x 轴不表示等距时间，而是砖的序号。
 * 为弥补时间信息缺失：
 *   - x 轴 category 标签直接使用砖的**形成日期**（formatXAxisLabels）
 *   - tooltip 显示砖的日期与价格区间
 *   - 砖数较多时提供 dataZoom 时间窗口滑动（日期动态变化）
 */
export function buildRenkoChart(
  ohlc: OHLCPoint[],
  meta?: ChartMeta,
  priceUnit?: string,
  brickSize?: number
): EChartsCoreOption {
  const sorted = [...ohlc].sort((a, b) => a.date.localeCompare(b.date))
  if (!sorted.length) {
    return {
      xAxis: { type: 'category', data: [] },
      yAxis: [{ type: 'value' }],
      series: []
    }
  }
  const size = brickSize ?? calcRenkoBrickSize(sorted)
  const bricks = buildRenkoBricks(sorted, size)
  if (!bricks.length) {
    return {
      title: buildTitle(undefined, meta),
      xAxis: { type: 'category', data: [] },
      yAxis: [{ type: 'value' }],
      series: [],
      graphic: [
        {
          type: 'text',
          left: 'center',
          top: 'middle',
          style: { text: '数据量不足，无法生成砖型图（需至少 1 块砖的价格波动）', fill: '#999' }
        }
      ]
    }
  }
  const dates = bricks.map((b) => b.date)
  const isManyBricks = bricks.length > 24
  const priceAxisName = priceUnit ? `价格（${priceUnit}）` : '价格'

  return {
    title: buildTitle(`砖型图（砖大小 ${size} ${priceUnit ?? ''}）`, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const idx = params[0].dataIndex
        const brick = bricks[idx]
        if (!brick) return ''
        const tooltipDate = formatTooltipDate(brick.date, dates)
        const dir = brick.up ? '上涨' : '下跌'
        return (
          `<strong>${tooltipDate}</strong><br/>` +
          `${dir}砖: ${brick.bottom.toFixed(2)} → ${brick.top.toFixed(2)} (${priceUnit ?? ''})`
        )
      }
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: {
        rotate: dates.length > 30 ? 45 : 0,
        formatter: (v: string) => climateXAxisFormatter(v)
      }
    },
    yAxis: {
      type: 'value',
      name: priceAxisName,
      scale: true,
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    series: [
      {
        name: '砖',
        type: 'candlestick',
        // 砖块 = 实心矩形（无影线）：涨砖 [open=底, close=顶]，跌砖反之
        data: bricks.map((b) =>
          b.up ? [b.bottom, b.top, b.bottom, b.top] : [b.top, b.bottom, b.bottom, b.top]
        ),
        // 砖墙效果：砖宽占满分类格，砖间仅留极细缝隙
        barWidth: '98%',
        barCategoryGap: '2%',
        itemStyle: {
          color: cssVar('--art-error', '#ef4444'),
          color0: cssVar('--art-success', '#22c55e'),
          borderColor: cssVar('--art-error', '#ef4444'),
          borderColor0: cssVar('--art-success', '#22c55e'),
          borderWidth: 0
        }
      }
    ],
    grid: isManyBricks
      ? { ...ZOOM_GRID }
      : { left: 60, right: 30, top: 30, bottom: 60, containLabel: true },
    ...(isManyBricks ? { dataZoom: createDataZoom(dates) } : {})
  }
}

// ── 4. 两月合约价差走势图（B3 活牛期货） ──

/** 按日期对齐两个月连续合约的收盘价，计算价差（A - B），仅取共同交易日 */
export function computeFuturesSpread(
  groupA: B3ContractGroup,
  groupB: B3ContractGroup
): { date: string; spread: number }[] {
  const closeA = new Map(groupA.ohlc.map((d) => [d.date, d.close]))
  const closeB = new Map(groupB.ohlc.map((d) => [d.date, d.close]))
  const dates = Array.from(new Set([...closeA.keys(), ...closeB.keys()])).sort()
  const out: { date: string; spread: number }[] = []
  for (const date of dates) {
    const a = closeA.get(date)
    const b = closeB.get(date)
    if (a == null || b == null) continue
    out.push({ date, spread: a - b })
  }
  return out
}

export function buildFuturesSpreadChart(
  groupA: B3ContractGroup,
  groupB: B3ContractGroup,
  meta?: ChartMeta,
  priceUnit?: string
): EChartsCoreOption {
  const points = computeFuturesSpread(groupA, groupB)
  if (!points.length) {
    return {
      title: buildTitle(undefined, meta),
      xAxis: { type: 'category', data: [] },
      yAxis: [{ type: 'value' }],
      series: [],
      graphic: [
        {
          type: 'text',
          left: 'center',
          top: 'middle',
          style: { text: '两个合约没有共同交易日，无法计算价差', fill: '#999' }
        }
      ]
    }
  }
  const dates = points.map((p) => p.date)
  const isMultiYear = dates.length > 24
  const unit = priceUnit ?? ''
  const seriesName = `${groupA.label} − ${groupB.label} 价差`

  return {
    title: buildTitle(seriesName, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const rawDate = params[0].axisValue ?? ''
        const tooltipDate = formatTooltipDate(rawDate, dates)
        const lines = [`<strong>${tooltipDate}</strong>`]
        for (const p of params) {
          const v = p.value
          lines.push(
            `${p.marker} ${p.seriesName}: <strong>${v != null ? Number(v).toFixed(2) : '--'} ${unit}</strong>`
          )
        }
        return lines.join('<br/>')
      }
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: {
        rotate: dates.length > 30 ? 45 : 0,
        formatter: (v: string) => climateXAxisFormatter(v)
      }
    },
    yAxis: {
      type: 'value',
      name: unit ? `价差（${unit}）` : '价差',
      scale: true,
      splitLine: { show: true },
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    series: [
      {
        name: seriesName,
        type: 'line',
        data: points.map((p) => p.spread),
        smooth: true,
        symbol: 'none',
        connectNulls: true,
        lineStyle: { width: 2, color: cssVar('--art-info', '#185fa5') },
        itemStyle: { color: cssVar('--art-info', '#185fa5') },
        markLine: {
          symbol: 'none',
          lineStyle: { type: 'dashed', color: '#999' },
          label: { formatter: '0', position: 'insideEndTop' },
          data: [{ yAxis: 0 }]
        }
      }
    ],
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 30, top: 30, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(dates) } : {})
  }
}

// ── 5. 日历价差矩阵热力图（B3 活牛期货） ──
// 对角线 = 各月份合约当日价格；下半部分 = 近月 − 远月 价差（红=backwardation，绿=contango）
// 上半部分为灰色占位（对称区）。日期可动态切换。

/** 收集所有"至少两个月合约同时有数据"的交易日（倒序，最新在前），供矩阵日期选择 */
export function getFuturesMatrixDates(months: B3ContinuousByMonth[], maxCount = 120): string[] {
  const dateCount = new Map<string, number>()
  for (const m of months) {
    if (!m.monthNum) continue // 跳过非标准月份合约
    for (const d of m.ohlc) {
      dateCount.set(d.date, (dateCount.get(d.date) ?? 0) + 1)
    }
  }
  return Array.from(dateCount.entries())
    .filter(([, c]) => c >= 2)
    .map(([d]) => d)
    .sort((a, b) => b.localeCompare(a))
    .slice(0, maxCount)
}

export function buildFuturesMatrixHeatmap(
  months: B3ContinuousByMonth[],
  date: string,
  meta?: ChartMeta,
  priceUnit?: string
): EChartsCoreOption {
  const unit = priceUnit ?? ''
  const active = months
    .filter((m) => m.monthNum > 0)
    .map((m) => {
      const pt = m.ohlc.find((d) => d.date === date)
      return pt ? { label: m.label, monthNum: m.monthNum, close: pt.close } : null
    })
    .filter((x): x is { label: string; monthNum: number; close: number } => x != null)
    .sort((a, b) => a.monthNum - b.monthNum)

  const empty = (text: string): EChartsCoreOption => ({
    title: buildTitle(`价差矩阵（${date}）`, meta),
    xAxis: { type: 'category', data: [] },
    yAxis: { type: 'category', data: [] },
    series: [],
    graphic: [
      {
        type: 'text',
        left: 'center',
        top: 'middle',
        style: { text, fill: '#999' }
      }
    ]
  })

  if (active.length < 2) {
    return empty('该日期可交易的月份合约不足 2 个，无法生成价差矩阵')
  }

  const labels = active.map((a) => a.label)
  const n = active.length

  // 对角线：价格；下三角：近月(列 j) − 远月(行 i) 价差；上三角：占位
  // labels 近→远排列 + yAxis inverse（顶部=最近月）：下三角区域 x<j<y=i，列比行更近
  const diagData: [number, number, number][] = []
  const spreadData: [number, number, number][] = []
  const emptyData: [number, number, number][] = []
  for (let i = 0; i < n; i++) {
    diagData.push([i, i, active[i].close])
    for (let j = 0; j < n; j++) {
      if (i === j) continue
      if (i > j) {
        // 列 j 更近月、行 i 更远月：近月价 − 远月价
        spreadData.push([j, i, active[j].close - active[i].close])
      } else {
        emptyData.push([j, i, 0])
      }
    }
  }
  const spreads = spreadData.map((d) => d[2])
  const maxAbs = Math.max(...spreads.map((v) => Math.abs(v)), 0.0001)

  return {
    title: buildTitle(`价差矩阵（${date}，${unit}）`, meta),
    tooltip: {
      trigger: 'item',
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!params || !Array.isArray(params.data)) return ''
        const [x, y, v] = params.data
        const rowLabel = labels[y]
        const colLabel = labels[x]
        if (x === y) {
          return `<strong>${rowLabel} 合约</strong><br/>当日价格: <strong>${v.toFixed(2)} ${unit}</strong>`
        }
        // 下三角：y > x 即列近月、行远月 → 价差 = 近月 − 远月
        const kind = y > x ? `${colLabel} − ${rowLabel}` : `${rowLabel} − ${colLabel}`
        const direction = y > x ? '近月 − 远月' : '远月 − 近月'
        const spread = y > x ? v : -v
        return `<strong>${direction}（${kind}）</strong><br/>价差: <strong>${spread.toFixed(2)} ${unit}</strong>`
      }
    },
    xAxis: {
      type: 'category',
      data: labels,
      splitArea: { show: true },
      axisLabel: { fontSize: 11 },
      name: '远月 →',
      nameLocation: 'end',
      nameTextStyle: { fontSize: 11 }
    },
    yAxis: {
      type: 'category',
      data: labels,
      inverse: true,
      splitArea: { show: true },
      axisLabel: { fontSize: 11 },
      name: '近月 ↓',
      nameLocation: 'end',
      nameTextStyle: { fontSize: 11 }
    },
    visualMap: [
      {
        // 下三角：价差 diverging（红=近月升水 backwardation，绿=贴水 contango）
        min: -maxAbs,
        max: maxAbs,
        seriesIndex: 1,
        orient: 'horizontal',
        left: 'center',
        bottom: 0,
        calculable: true,
        inRange: { color: ['#22c55e', '#f5f5f5', '#ef4444'] },
        text: ['近月升水', '近月贴水'],
        textStyle: { fontSize: 11 }
      },
      {
        // 对角线：价格（单色渐变，深=高）
        min: Math.min(...diagData.map((d) => d[2])),
        max: Math.max(...diagData.map((d) => d[2])),
        seriesIndex: 0,
        orient: 'horizontal',
        right: 0,
        bottom: 0,
        itemWidth: 10,
        itemHeight: 80,
        calculable: false,
        show: false
      }
    ],
    series: [
      {
        name: '当日价格',
        type: 'heatmap',
        data: diagData,
        label: { show: true, fontSize: 11, fontWeight: 'bold' },
        itemStyle: { borderColor: '#fff', borderWidth: 2 },
        emphasis: { itemStyle: { shadowBlur: 6, shadowColor: 'rgba(0,0,0,0.3)' } }
      },
      {
        name: '近月−远月价差',
        type: 'heatmap',
        data: spreadData,
        label: {
          show: true,
          fontSize: 11,
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
          formatter: (p: any) => {
            const v = p.data[2]
            return v > 0 ? `+${v.toFixed(2)}` : v.toFixed(2)
          }
        },
        itemStyle: { borderColor: '#fff', borderWidth: 2 },
        emphasis: { itemStyle: { shadowBlur: 6, shadowColor: 'rgba(0,0,0,0.3)' } }
      },
      {
        name: '',
        type: 'heatmap',
        data: emptyData,
        itemStyle: {
          color: 'rgba(0,0,0,0.04)',
          borderColor: '#fff',
          borderWidth: 2
        },
        emphasis: { disabled: true },
        silent: true
      }
    ],
    grid: { left: 60, right: 60, top: 30, bottom: 60, containLabel: true }
  }
}
