/**
 * klineChartOptions — BeefImportKlineChart 的 ECharts option 构建纯函数
 *
 * 从 BeefImportKlineChart.vue 内闭包 buildOption 抽取的核心逻辑：
 * - grid / xAxis / yAxis / series 的索引分配（含主图右轴 + 副图 yAxisIndex = gi + 1）
 * - 指标数据由本函数根据 items + config 自行计算（与 useKlineIndicators 使用同一组 calc* 纯函数）
 * - 不包含 tooltip 字符串拼接等渲染细节（组件内仍持有 formatter）
 *
 * 设计目的：将"上一轮修复副图 yAxisIndex 错位"的轴映射规则固化为可单测的纯函数，
 * 防止未来插入新轴（如主图右轴）再次破坏 grid/xAxis/yAxis/series 的索引一致性。
 */

import { getCssVar } from '@/utils/ui/colors'
import { echarts } from '@/plugins/echarts'
import {
  calcMA,
  calcEMA,
  calcRSI,
  calcBollinger,
  calcATR,
  calcMACD,
  calcKDJ
} from '@/utils/indicators'
import type { KlineItem } from './useBeefImportKline'
import type { IndicatorConfig } from './useKlineIndicators'

/** 副图指标 key（顺序即副图从上到下的展示顺序） */
type SubIndicatorKey = 'rsi' | 'macd' | 'kdj' | 'atr'

/** ECharts series 条目（仅索引相关字段需要强类型，其余保持宽松） */
interface KlineSeriesLike {
  name?: string
  xAxisIndex?: number
  yAxisIndex?: number
}

/**
 * buildKlineOption 的返回类型（仅声明实际使用到的顶层字段）。
 * 字段类型保持宽松（Record<string, unknown>），避免与 echarts 严格 option
 * 类型互相拉扯；setOption 接受任意 ECBasicOption 兼容结构。
 */
export interface KlineChartOption {
  title: Record<string, unknown>
  tooltip: Record<string, unknown>
  grid: Record<string, unknown>[]
  xAxis: Record<string, unknown>[]
  yAxis: Record<string, unknown>[]
  dataZoom: Record<string, unknown>[]
  legend: Record<string, unknown>
  series: Record<string, unknown>[]
  /** 兼容 echarts ECBasicOption 的字符串索引签名（setOption 需要） */
  [key: string]: unknown
}

/**
 * 版式覆盖：嵌入图沿用默认字号与 3%/4% 留白；放大弹窗传更大字号和对称留白，
 * 使绘图区在弹窗中居中、文字更易读。轴映射逻辑不受影响。
 */
export interface KlineOptionStyle {
  /** 轴标签 / 轴名 / 图例的文字基准字号，默认 10 */
  fontSize?: number
  /** 绘图区左右对称留白百分比（如 '6%'）；不传则保持原 3%/4% */
  gridSide?: string
}

/**
 * 构建牛肉 K 线图 ECharts option。
 *
 * 轴映射规则（核心，勿随意改动）：
 * - 主图 grid = 0，主图 xAxis index = 0，主图左轴 yAxis index = 0；
 * - 主图右轴（比值）yAxis index = 1，右轴 3 条比值 series 的 yAxisIndex 固定为 1；
 * - 第 i 个副图 grid = i + 1，xAxis index = i + 1；
 * - 第 i 个副图 yAxis index = i + 2（yAxes 数组为 [主图左轴, 主图右轴, 副图0, 副图1, ...]），
 *   即副图 series 的 yAxisIndex = gi + 1（gi = gridIndex）。
 *
 * @param items K 线数据（空数组返回 null）
 * @param config 指标开关与参数（来自 useKlineIndicators 的 indicatorHook.config）
 * @param style 可选版式覆盖（放大弹窗用更大字号 + 对称留白）
 * @returns ECharts option；items 为空时返回 null
 */
export function buildKlineOption(
  items: KlineItem[],
  config: IndicatorConfig,
  style: KlineOptionStyle = {}
): KlineChartOption | null {
  if (!items.length) return null

  const fontSize = style.fontSize ?? 10
  const gridSide = style.gridSide
  const enlarged = fontSize > 10

  const dates = items.map((d) => d.date)
  const lows = items.map((d) => d.low)
  const highs = items.map((d) => d.high)
  const ranges = items.map((d) => d.high - d.low)
  const medians = items.map((d, i) => [i, d.median])
  const averages = items.map((d, i) => [i, d.average])
  const hlRatios = items.map((d) => (d.low > 0 ? +(d.high / d.low).toFixed(4) : null))
  const haRatios = items.map((d) => (d.median > 0 ? +(d.high / d.median).toFixed(4) : null))
  const laRatios = items.map((d) => (d.low > 0 ? +(d.median / d.low).toFixed(4) : null))

  // ============ grid 布局（顺序累加，杜绝重叠） ============
  // 布局示意（subCount = 2）：
  //   0% ─── chartTop ───────────────────
  //                      主图
  //   ─── mainEnd ───────────────────────
  //              gapH
  //   ─── sub0 top ──────────────────────
  //                      副图0
  //   ─── sub0 end ──────────────────────
  //              gapH
  //   ─── sub1 top ──────────────────────
  //                      副图1
  //   ─── sub1 end ──────────────────────
  //        reservedBottom = legend + dataZoom
  // 100% ─────────────────────────────────
  const subActive: SubIndicatorKey[] = []
  if (config.rsi.enabled) subActive.push('rsi')
  if (config.macd.enabled) subActive.push('macd')
  if (config.kdj.enabled) subActive.push('kdj')
  if (config.atr.enabled) subActive.push('atr')

  const subCount = subActive.length
  const grids: { top: string; bottom: string }[] = []

  const dataZoomH = 5 // %
  const legendH = 9 // %
  const reservedBottom = dataZoomH + legendH // 14%
  const subH = 10 // %
  const gapH = 7 // %   副图之间的间距
  const mainGapH = 6 // %   主图与第一个副图之间的间距
  const chartTop = 2 // %

  // 可用于图表的总高度
  const chartAreaH = 100 - chartTop - reservedBottom

  // 主图高度 = 剩余空间扣除所有副图 + 主图与副图间距 + 副图之间的间距
  const mainH =
    subCount > 0 ? chartAreaH - subCount * subH - (subCount - 1) * gapH - mainGapH : chartAreaH

  // 主图
  grids.push({
    top: `${chartTop}%`,
    bottom: `${100 - chartTop - mainH}%`
  })

  // 副图：从主图下方依次向下排列（主图与第一个副图使用 mainGapH）
  let cursor = chartTop + mainH + mainGapH
  for (let i = 0; i < subCount; i++) {
    grids.push({
      top: `${cursor}%`,
      bottom: `${100 - cursor - subH}%`
    })
    cursor += subH + gapH
  }

  // ============ xAxis / yAxis ============
  // 主图 xAxis index 0；副图 xAxis index = gi（gi 从 1 开始）
  // yAxes 数组下标：0 = 主图左轴，1 = 主图右轴（比值），2.. = 副图 y 轴
  const xAxes: Record<string, unknown>[] = []
  const yAxes: Record<string, unknown>[] = []

  // 主图 xAxis + yAxis（左轴）
  xAxes.push({
    type: 'category',
    data: dates,
    boundaryGap: true,
    gridIndex: 0,
    axisLabel: {
      formatter: (val: string) => (val.length > 7 ? val.substring(5) : val),
      fontSize
    },
    axisLine: { lineStyle: { color: '#dcdfe6' } },
    splitLine: { show: false }
  })
  yAxes.push({
    type: 'value',
    name: '元/公斤',
    scale: true,
    gridIndex: 0,
    nameTextStyle: { fontSize },
    axisLabel: { fontSize },
    splitArea: { show: true, areaStyle: { color: ['rgba(0,0,0,0.02)', 'rgba(0,0,0,0)'] } }
  })
  // 主图右轴：比值（占用 yAxes index 1 —— 这是副图 yAxisIndex = gi + 1 的原因）
  yAxes.push({
    type: 'value',
    name: '比值',
    scale: true,
    gridIndex: 0,
    position: 'right',
    nameTextStyle: { fontSize },
    axisLabel: { fontSize, formatter: (v: number) => v.toFixed(2) },
    splitLine: { show: false }
  })

  // 副图 xAxis / yAxis
  const nameMap: Record<SubIndicatorKey, string> = {
    rsi: 'RSI',
    macd: 'MACD',
    kdj: 'KDJ',
    atr: 'ATR'
  }
  for (let i = 0; i < subActive.length; i++) {
    const gi = i + 1 // gridIndex
    xAxes.push({
      type: 'category',
      data: dates,
      boundaryGap: true,
      gridIndex: gi,
      axisLabel: {
        show: i === subActive.length - 1,
        formatter: (v: string) => (v.length > 7 ? v.substring(5) : v),
        fontSize
      },
      axisLine: { lineStyle: { color: '#dcdfe6' } },
      splitLine: { show: false }
    })
    const yAxisCfg: Record<string, unknown> = {
      type: 'value',
      name: nameMap[subActive[i]],
      nameTextStyle: { fontSize },
      nameGap: 3,
      gridIndex: gi,
      scale: true,
      axisLabel: { fontSize }
    }
    // RSI 加 30/70 参考线
    if (subActive[i] === 'rsi') {
      yAxisCfg.min = 0
      yAxisCfg.max = 100
      yAxisCfg.splitLine = { show: true }
    }
    yAxes.push(yAxisCfg)
  }

  // dataZoom：底部一个滑动条，一个 inside；联动所有 gridIndex 的 x
  const dataZoom: Record<string, unknown>[] = [
    {
      type: 'slider',
      xAxisIndex: xAxes.map((_, i) => i),
      start: 0,
      end: 100,
      bottom: 12,
      height: enlarged ? 20 : 14,
      textStyle: { fontSize },
      ...(gridSide ? { left: gridSide, right: gridSide } : {})
    },
    { type: 'inside', xAxisIndex: xAxes.map((_, i) => i), start: 0, end: 100 }
  ]

  // ============ 指标计算（与 useKlineIndicators 同源） ============
  const closes = items.map((d) => d.median)
  const ma =
    config.ma.enabled && items.length
      ? {
          short: calcMA(closes, config.ma.shortPeriod),
          long: calcMA(closes, config.ma.longPeriod)
        }
      : null
  const ema = config.ema.enabled ? calcEMA(closes, config.ema.period) : null
  const boll = config.boll.enabled
    ? calcBollinger(closes, config.boll.period, config.boll.stdDev)
    : null
  const rsi = config.rsi.enabled ? calcRSI(closes, config.rsi.period) : null
  const macd = config.macd.enabled
    ? calcMACD(closes, config.macd.fast, config.macd.slow, config.macd.signal)
    : null
  const kdj = config.kdj.enabled
    ? calcKDJ(highs, lows, closes, config.kdj.n, config.kdj.m1, config.kdj.m2)
    : null
  const atr = config.atr.enabled ? calcATR(highs, lows, closes, config.atr.period) : null

  // ============ series ============
  const series: Record<string, unknown>[] = []

  // 主图：low 柱（透明）+ range 柱（蓝）+ median/average 散点 + 右轴比值线 + MA/EMA/布林线
  series.push(
    {
      name: '最低价',
      type: 'bar',
      stack: 'price',
      data: lows,
      itemStyle: { color: 'transparent' },
      xAxisIndex: 0,
      yAxisIndex: 0,
      silent: true,
      tooltip: { show: false }
    },
    {
      name: '价格区间',
      type: 'bar',
      stack: 'price',
      data: ranges,
      itemStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(59,130,246,0.85)' },
          { offset: 1, color: 'rgba(59,130,246,0.3)' }
        ]),
        borderColor: getCssVar('--art-info') || '#3b82f6',
        borderWidth: 0.5
      }
    },
    {
      name: '中位数',
      type: 'scatter',
      data: medians,
      symbol: 'diamond',
      symbolSize: 8,
      itemStyle: { color: getCssVar('--art-warning') || '#f59e0b' },
      z: 5
    },
    {
      name: '平均数',
      type: 'scatter',
      data: averages,
      symbol: 'circle',
      symbolSize: 7,
      itemStyle: { color: getCssVar('--chart-4') || '#8b5cf6' },
      z: 5
    },
    {
      name: '高低价比',
      type: 'line',
      data: hlRatios,
      symbol: 'none',
      smooth: true,
      lineStyle: { width: 1.5, color: '#e11d48' },
      yAxisIndex: 1,
      markLine: {
        symbol: 'none',
        lineStyle: { color: '#e11d48', width: 0.5, type: 'dashed' },
        data: [{ yAxis: 1, label: { formatter: '1.0', color: '#e11d48', fontSize } }]
      }
    },
    {
      name: '高价/中位数',
      type: 'line',
      data: haRatios,
      symbol: 'none',
      smooth: true,
      lineStyle: { width: 1.3, color: '#0ea5e9' },
      yAxisIndex: 1
    },
    {
      name: '中位数/低价',
      type: 'line',
      data: laRatios,
      symbol: 'none',
      smooth: true,
      lineStyle: { width: 1.3, color: getCssVar('--chart-2') || '#10b981' },
      yAxisIndex: 1
    }
  )

  // 主图叠加双均线（MA）
  if (ma) {
    const maShort = ma.short
    const maLong = ma.long
    const visibleShort: (number | null)[] = maShort.ma.map((v) => (v === 0 || isNaN(v) ? null : v))
    const visibleLong: (number | null)[] = maLong.ma.map((v) => (v === 0 || isNaN(v) ? null : v))
    series.push({
      name: maShort.name,
      type: 'line',
      data: visibleShort,
      smooth: true,
      symbol: 'none',
      lineStyle: { width: 1.2, color: '#ff8c00' },
      xAxisIndex: 0,
      yAxisIndex: 0
    })
    series.push({
      name: maLong.name,
      type: 'line',
      data: visibleLong,
      smooth: true,
      symbol: 'none',
      lineStyle: { width: 1.5, color: '#ff6b6b' },
      xAxisIndex: 0,
      yAxisIndex: 0
    })
  }

  // 主图叠加 EMA
  if (ema) {
    const visible: (number | null)[] = ema.ema.map((v) => (v === 0 || isNaN(v) ? null : v))
    series.push({
      name: `EMA${config.ema.period}`,
      type: 'line',
      data: visible,
      smooth: true,
      symbol: 'none',
      lineStyle: { width: 1.5, color: '#1abc9c' },
      xAxisIndex: 0,
      yAxisIndex: 0
    })
  }

  // 主图叠加布林带（三条线：上轨 / 中轨 / 下轨）
  if (boll) {
    const visibleMid: (number | null)[] = boll.mid.map((v) => (v === 0 ? null : v))
    const visibleUp: (number | null)[] = boll.upper.map((v) => (v === 0 ? null : v))
    const visibleLow: (number | null)[] = boll.lower.map((v) => (v === 0 ? null : v))
    series.push({
      name: 'BOLL 中轨',
      type: 'line',
      data: visibleMid,
      smooth: true,
      symbol: 'none',
      lineStyle: { width: 1.2, color: '#2c3e50' }
    })
    series.push({
      name: 'BOLL 上轨',
      type: 'line',
      data: visibleUp,
      smooth: true,
      symbol: 'none',
      lineStyle: { width: 1, color: '#e67e22', type: 'dashed' }
    })
    series.push({
      name: 'BOLL 下轨',
      type: 'line',
      data: visibleLow,
      smooth: true,
      symbol: 'none',
      lineStyle: { width: 1, color: '#e67e22', type: 'dashed' }
    })
  }

  // 副图 series
  for (let idx = 0; idx < subActive.length; idx++) {
    const gi = idx + 1 // gridIndex（主图是 0）；xAxes 数组下标 = gi（x 轴未插入新轴）
    // yAxes 数组下标 = gi + 1：主图右轴（比值）占用了 yAxes index 1，副图 y 轴从 index 2 开始。
    // 因此 series 的 yAxisIndex 必须用 gi + 1，保证与 xAxisIndex: gi 落在同一 grid 上。
    const key = subActive[idx]
    if (key === 'rsi' && rsi) {
      const visible: (number | null)[] = rsi.rsi.map((v) => (v === 0 || isNaN(v) ? null : v))
      series.push({
        name: `RSI${config.rsi.period}`,
        type: 'line',
        data: visible,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color: '#9b59b6' },
        xAxisIndex: gi,
        yAxisIndex: gi + 1,
        markLine: {
          symbol: 'none',
          lineStyle: { color: '#e74c3c', width: 0.5, type: 'dashed' },
          data: [
            { yAxis: 70, label: { formatter: '70 超买', color: '#e74c3c', fontSize } },
            { yAxis: 30, label: { formatter: '30 超卖', color: '#27ae60', fontSize } }
          ]
        }
      })
    } else if (key === 'macd' && macd) {
      const dif: (number | null)[] = macd.dif.map((v) => (v === 0 || isNaN(v) ? null : v))
      const dea: (number | null)[] = macd.dea.map((v) => (v === 0 || isNaN(v) ? null : v))
      const hist: (number | null)[] = macd.macd.map((v) => (v === 0 || isNaN(v) ? null : v))
      series.push({
        name: 'MACD 柱',
        type: 'bar',
        data: hist,
        xAxisIndex: gi,
        yAxisIndex: gi + 1,
        itemStyle: {
          color: (p: Record<string, unknown>) => ((p.value as number) >= 0 ? '#e74c3c' : '#27ae60')
        }
      })
      series.push({
        name: 'DIF',
        type: 'line',
        data: dif,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.2, color: '#34495e' },
        xAxisIndex: gi,
        yAxisIndex: gi + 1
      })
      series.push({
        name: 'DEA',
        type: 'line',
        data: dea,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.2, color: '#f39c12' },
        xAxisIndex: gi,
        yAxisIndex: gi + 1
      })
    } else if (key === 'kdj' && kdj) {
      const kLine: (number | null)[] = kdj.k.map((v) => (v === 0 || isNaN(v) ? null : v))
      const dLine: (number | null)[] = kdj.d.map((v) => (v === 0 || isNaN(v) ? null : v))
      const jLine: (number | null)[] = kdj.j.map((v) => (v === 0 || isNaN(v) ? null : v))
      series.push({
        name: 'K',
        type: 'line',
        data: kLine,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.2, color: '#e74c3c' },
        xAxisIndex: gi,
        yAxisIndex: gi + 1
      })
      series.push({
        name: 'D',
        type: 'line',
        data: dLine,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.2, color: '#3498db' },
        xAxisIndex: gi,
        yAxisIndex: gi + 1
      })
      series.push({
        name: 'J',
        type: 'line',
        data: jLine,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.2, color: '#9b59b6' },
        xAxisIndex: gi,
        yAxisIndex: gi + 1
      })
    } else if (key === 'atr' && atr) {
      const visible: (number | null)[] = atr.atr.map((v) => (v === 0 || isNaN(v) ? null : v))
      series.push({
        name: `ATR${config.atr.period}`,
        type: 'line',
        data: visible,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color: '#8e44ad' },
        xAxisIndex: gi,
        yAxisIndex: gi + 1,
        areaStyle: { color: 'rgba(142,68,173,0.1)' }
      })
    }
  }

  return {
    title: { text: '', left: 'center' },
    // 基础 tooltip（不含 formatter 字符串拼接细节；组件内会覆盖为带指标详情的 formatter）
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: grids.map((g) => ({
      ...g,
      left: gridSide ?? '3%',
      right: gridSide ?? '4%',
      containLabel: true
    })),
    xAxis: xAxes,
    yAxis: yAxes,
    dataZoom,
    legend: {
      data: series.map((s) => (s as KlineSeriesLike).name),
      bottom: enlarged ? 48 : 44,
      type: 'scroll',
      left: 'center',
      itemGap: enlarged ? 10 : 6,
      itemWidth: enlarged ? 18 : 14,
      itemHeight: enlarged ? 12 : 10,
      textStyle: { fontSize }
    },
    series
  }
}
