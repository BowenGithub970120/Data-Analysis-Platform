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
  B3ContractGroup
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
