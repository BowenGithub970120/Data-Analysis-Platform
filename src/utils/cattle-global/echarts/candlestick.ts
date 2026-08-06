/**
 * ECharts K线图 / B3 连续合约图构造器
 * =======================================
 * buildCandlestickChart / buildB3ContinuousChart
 */

import type { EChartsCoreOption } from 'echarts/core'
import type { ChartMeta, PricePoint, OHLCPoint } from '@/types/cattle-global'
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
        data: bricks.map((b) =>
          b.up ? [b.bottom, b.top, b.bottom, b.top] : [b.top, b.bottom, b.bottom, b.top]
        ),
        itemStyle: {
          color: cssVar('--art-error', '#ef4444'),
          color0: cssVar('--art-success', '#22c55e'),
          borderColor: cssVar('--art-error', '#ef4444'),
          borderColor0: cssVar('--art-success', '#22c55e')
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
