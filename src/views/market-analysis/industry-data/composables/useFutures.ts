/**
 * useFutures — 期货数据 Composable
 *
 * 管理 CME 活牛期货 + B3 活牛期货 K线图 + 价差分析。
 *
 * v1.3 重构：
 *   - K线图采用专业金融图表布局：K线 + MA5/MA10/MA20 均线 + 成交量副图
 *   - 自定义 OHLC tooltip：开盘/最高/最低/收盘/涨跌额/涨跌幅/成交量
 *   - dataZoom 滑块默认收尾（首屏聚焦最近 90 个交易日）
 *   - 颜色全部走设计令牌 CSS 变量（与项目其他图表一致）
 *   - 红涨绿跌（A 股惯例）
 */

import { ref, computed, shallowRef } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import { getTableData } from '@/api/market/industry-data'

/** 期货日线数据行 */
export interface FuturesRow {
  date?: string
  open?: number
  high?: number
  low?: number
  close?: number
  volume?: number
  [key: string]: unknown
}

export interface FuturesData {
  cme: FuturesRow[]
  b3: FuturesRow[]
}

/** 涨跌色（A股惯例：红涨绿跌），通过 CSS 变量支持主题切换 */
const COLORS = {
  up: 'var(--art-error, #ef4444)',
  down: 'var(--art-success, #22c55e)',
  upAlpha: 'var(--art-error-10, rgba(239, 68, 68, 0.30))',
  downAlpha: 'var(--art-success-10, rgba(34, 197, 94, 0.30))',
  cme: 'var(--art-primary, #5B8DEF)',
  b3: 'var(--art-warning, #f59e0b)',
  axis: 'var(--el-border-color-lighter, #ebeef5)',
  textMuted: 'var(--text-muted, #909399)',
  textSecondary: 'var(--text-secondary, #4b5563)',
  textPrimary: 'var(--text-primary, #1f2937)'
}

/** 简易移动均线（MA N） */
function calculateMA(closes: (number | null)[], n: number): (number | null)[] {
  const result: (number | null)[] = []
  for (let i = 0; i < closes.length; i++) {
    if (i < n - 1) {
      result.push(null)
      continue
    }
    let sum = 0
    let valid = true
    for (let j = i - n + 1; j <= i; j++) {
      const v = closes[j]
      if (v == null) {
        valid = false
        break
      }
      sum += v
    }
    result.push(valid ? Number((sum / n).toFixed(4)) : null)
  }
  return result
}

/** 数字千分位 */
function formatNumber(v: number | null | undefined, digits = 2): string {
  if (v == null || isNaN(Number(v))) return '--'
  const n = Number(v)
  return n.toLocaleString('en-US', { maximumFractionDigits: digits, minimumFractionDigits: digits })
}

/** 构建专业 K线 + MA + 成交量 组合图 */
function buildKlineOption(
  rows: FuturesRow[],
  title: string,
  unitLabel: string,
  isCme: boolean
): EChartsCoreOption {
  const sorted = [...rows].sort((a, b) => (a.date ?? '').localeCompare(b.date ?? ''))
  const dates = sorted.map((r) => r.date ?? '')
  const closes = sorted.map((r) => (r.close != null ? Number(r.close) : null))
  const opens = sorted.map((r) => (r.open != null ? Number(r.open) : null))
  const highs = sorted.map((r) => (r.high != null ? Number(r.high) : null))
  const lows = sorted.map((r) => (r.low != null ? Number(r.low) : null))
  const volumes = sorted.map((r) => (r.volume != null ? Number(r.volume) : 0))

  // K线数据格式：ECharts 要求 [open, close, low, high]
  const klineData: Array<[number, number, number, number]> = sorted.map((r) => [
    Number(r.open ?? 0),
    Number(r.close ?? 0),
    Number(r.low ?? 0),
    Number(r.high ?? 0)
  ])

  // 涨跌状态：[0]=跌, [1]=涨（用于 tooltip 配色）
  const trendData = closes.map((c, i) => (i === 0 ? '-' : (c ?? 0) >= (closes[i - 1] ?? 0) ? 1 : 0))

  // 移动均线
  const ma5 = calculateMA(closes, 5)
  const ma10 = calculateMA(closes, 10)
  const ma20 = calculateMA(closes, 20)

  // 成交量涨跌着色
  const volData = volumes.map((v, i) => ({
    value: v,
    itemStyle: {
      color: trendData[i] === 1 ? COLORS.upAlpha : COLORS.downAlpha
    }
  }))

  // dataZoom：默认聚焦最近 90 个交易日
  const total = dates.length
  const zoomStart = total > 90 ? Math.round(((total - 90) / total) * 100) : 0
  const zoomEnd = 100

  return {
    animation: false,
    legend: {
      data: [{ name: title, icon: 'rect' }, { name: 'MA5' }, { name: 'MA10' }, { name: 'MA20' }],
      top: 4,
      right: 16,
      itemGap: 16,
      textStyle: { color: COLORS.textSecondary, fontSize: 12 }
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross', link: [{ xAxisIndex: 'all' }] },
      borderWidth: 0,
      backgroundColor: 'var(--default-box-color, #fff)',
      textStyle: { color: COLORS.textPrimary, fontSize: 12 },
      extraCssText:
        'box-shadow: 0 4px 16px rgba(0,0,0,0.10); border-radius: 8px; padding: 12px 16px;',
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const date = params[0]?.axisValue ?? ''
        const idx = dates.indexOf(date)
        if (idx < 0) return ''
        const open = opens[idx]
        const close = closes[idx]
        const high = highs[idx]
        const low = lows[idx]
        const vol = volumes[idx]
        const prevClose = idx > 0 ? closes[idx - 1] : null
        const change = close != null && prevClose != null ? close - prevClose : null
        const changePct =
          change != null && prevClose != null && prevClose !== 0 ? (change / prevClose) * 100 : null
        const upColor = trendData[idx] === 1 ? COLORS.up : COLORS.down
        const arrow = change != null ? (change >= 0 ? '▲' : '▼') : '-'
        const changeStr =
          change != null
            ? `${change >= 0 ? '+' : ''}${formatNumber(change)} (${changePct != null ? (changePct >= 0 ? '+' : '') + formatNumber(changePct) + '%' : '--'})`
            : '--'
        return `
          <div style="font-weight:600;margin-bottom:8px;color:${COLORS.textPrimary}">${date}</div>
          <table style="font-size:12px;line-height:1.7;border-collapse:collapse">
            <tr><td style="padding-right:12px;color:${COLORS.textMuted}">开盘</td><td style="text-align:right;font-weight:500">${formatNumber(open)}</td></tr>
            <tr><td style="padding-right:12px;color:${COLORS.textMuted}">收盘</td><td style="text-align:right;font-weight:500;color:${upColor}">${formatNumber(close)}</td></tr>
            <tr><td style="padding-right:12px;color:${COLORS.textMuted}">最高</td><td style="text-align:right">${formatNumber(high)}</td></tr>
            <tr><td style="padding-right:12px;color:${COLORS.textMuted}">最低</td><td style="text-align:right">${formatNumber(low)}</td></tr>
            <tr><td style="padding-right:12px;color:${COLORS.textMuted}">涨跌</td><td style="text-align:right;color:${upColor}">${arrow} ${changeStr}</td></tr>
            <tr><td style="padding-right:12px;color:${COLORS.textMuted}">成交量</td><td style="text-align:right">${formatNumber(vol, 0)}</td></tr>
          </table>
        `
      }
    },
    axisPointer: {
      link: [{ xAxisIndex: 'all' }],
      label: { backgroundColor: COLORS.cme }
    },
    grid: [
      { left: 50, right: 16, top: 36, height: '60%' },
      { left: 50, right: 16, top: '74%', height: '18%' }
    ],
    xAxis: [
      {
        type: 'category',
        data: dates,
        scale: true,
        boundaryGap: false,
        axisLine: { lineStyle: { color: COLORS.axis } },
        axisLabel: { color: COLORS.textMuted, fontSize: 11 },
        splitLine: { show: false },
        axisPointer: { z: 100 }
      },
      {
        type: 'category',
        gridIndex: 1,
        data: dates,
        scale: true,
        boundaryGap: false,
        axisLine: { lineStyle: { color: COLORS.axis } },
        axisTick: { show: false },
        axisLabel: { show: false },
        splitLine: { show: false }
      }
    ],
    yAxis: [
      {
        type: 'value',
        scale: true,
        position: 'left',
        name: `${unitLabel}`,
        nameTextStyle: { color: COLORS.textMuted, fontSize: 11, padding: [0, 0, 0, -28] },
        axisLabel: { color: COLORS.textMuted, fontSize: 11, inside: false },
        splitLine: { lineStyle: { color: COLORS.axis, type: 'dashed' } },
        axisLine: { show: false },
        axisTick: { show: false }
      },
      {
        type: 'value',
        scale: true,
        position: 'right',
        axisLabel: { show: false },
        splitLine: { show: false },
        axisLine: { show: false },
        axisTick: { show: false }
      },
      {
        type: 'value',
        gridIndex: 1,
        scale: true,
        name: '成交量',
        nameTextStyle: { color: COLORS.textMuted, fontSize: 10 },
        axisLabel: {
          color: COLORS.textMuted,
          fontSize: 10,
          formatter: (v: number) => (v >= 1000 ? (v / 1000).toFixed(0) + 'K' : String(v))
        },
        splitLine: { show: false },
        axisLine: { show: false },
        axisTick: { show: false }
      }
    ],
    dataZoom: [
      {
        type: 'inside',
        xAxisIndex: [0, 1],
        start: zoomStart,
        end: zoomEnd,
        zoomOnMouseWheel: true,
        moveOnMouseMove: true,
        moveOnMouseWheel: false
      },
      {
        type: 'slider',
        xAxisIndex: [0, 1],
        start: zoomStart,
        end: zoomEnd,
        height: 18,
        bottom: 4,
        borderColor: 'transparent',
        backgroundColor: 'var(--bg-secondary, #f5f7fa)',
        fillerColor: isCme ? 'rgba(91, 141, 239, 0.20)' : 'rgba(245, 158, 11, 0.20)',
        handleStyle: {
          color: isCme ? COLORS.cme : COLORS.b3,
          borderColor: isCme ? COLORS.cme : COLORS.b3
        },
        textStyle: { color: COLORS.textMuted, fontSize: 10 }
      }
    ],
    series: [
      {
        name: title,
        type: 'candlestick',
        data: klineData,
        itemStyle: {
          color: COLORS.up,
          color0: COLORS.down,
          borderColor: COLORS.up,
          borderColor0: COLORS.down,
          borderWidth: 1
        }
      },
      {
        name: 'MA5',
        type: 'line',
        data: ma5,
        smooth: true,
        symbol: 'none',
        lineStyle: { color: '#fbbf24', width: 1, opacity: 0.85 }
      },
      {
        name: 'MA10',
        type: 'line',
        data: ma10,
        smooth: true,
        symbol: 'none',
        lineStyle: { color: '#a78bfa', width: 1, opacity: 0.85 }
      },
      {
        name: 'MA20',
        type: 'line',
        data: ma20,
        smooth: true,
        symbol: 'none',
        lineStyle: { color: '#60a5fa', width: 1, opacity: 0.85 }
      },
      {
        name: '成交量',
        type: 'bar',
        xAxisIndex: 1,
        yAxisIndex: 2,
        data: volData,
        barWidth: '60%'
      }
    ]
  }
}

export function useFutures() {
  // ── 状态 ──
  const loading = ref(false)
  const error = ref<string>()
  const rawData = shallowRef<FuturesData>({ cme: [], b3: [] })

  // ── CME K线图（专业版） ──
  const cmeChartOption = computed<EChartsCoreOption>(() => {
    const data = rawData.value.cme
    if (!data.length) return {}
    return buildKlineOption(data, 'CME 活牛期货', '美分/磅', true)
  })

  // ── B3 K线图（专业版） ──
  const b3ChartOption = computed<EChartsCoreOption>(() => {
    const data = rawData.value.b3
    if (!data.length) return {}
    return buildKlineOption(data, 'B3 活牛期货', '雷亚尔/@', false)
  })

  // ── 价差分析图（CME - B3 收盘价对比） ──
  const spreadChartOption = computed<EChartsCoreOption>(() => {
    const cme = rawData.value.cme
    const b3 = rawData.value.b3
    if (!cme.length && !b3.length) return {}

    const dateSet = new Set<string>()
    cme.forEach((r) => r.date && dateSet.add(r.date))
    b3.forEach((r) => r.date && dateSet.add(r.date))
    const dates = Array.from(dateSet).sort()

    const cmeMap = new Map(cme.map((r) => [r.date, r.close]))
    const b3Map = new Map(b3.map((r) => [r.date, r.close]))

    const cmeCloseData = dates.map((d) => cmeMap.get(d) ?? null)
    const b3CloseData = dates.map((d) => b3Map.get(d) ?? null)

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' }
      },
      legend: {
        data: ['CME 收盘价', 'B3 收盘价'],
        top: 4,
        textStyle: { color: COLORS.textSecondary, fontSize: 12 }
      },
      grid: { left: 50, right: 50, top: 36, bottom: 8, containLabel: true },
      xAxis: {
        type: 'category',
        data: dates,
        boundaryGap: false,
        axisLine: { lineStyle: { color: COLORS.axis } },
        axisLabel: { color: COLORS.textMuted, fontSize: 11 }
      },
      yAxis: [
        {
          type: 'value',
          name: 'CME (美分/磅)',
          nameTextStyle: { color: COLORS.cme, fontSize: 11 },
          axisLabel: { color: COLORS.textMuted, fontSize: 11 },
          splitLine: { lineStyle: { color: COLORS.axis, type: 'dashed' } }
        },
        {
          type: 'value',
          name: 'B3 (雷亚尔/@)',
          nameTextStyle: { color: COLORS.b3, fontSize: 11 },
          axisLabel: { color: COLORS.textMuted, fontSize: 11 }
        }
      ],
      series: [
        {
          name: 'CME 收盘价',
          type: 'line',
          data: cmeCloseData,
          itemStyle: { color: COLORS.cme },
          lineStyle: { color: COLORS.cme, width: 2 },
          smooth: true,
          symbol: 'none'
        },
        {
          name: 'B3 收盘价',
          type: 'line',
          yAxisIndex: 1,
          data: b3CloseData,
          itemStyle: { color: COLORS.b3 },
          lineStyle: { color: COLORS.b3, width: 2 },
          smooth: true,
          symbol: 'none'
        }
      ]
    }
  })

  // ── 数据获取 ──
  async function fetchAll(): Promise<void> {
    loading.value = true
    error.value = undefined
    try {
      const [cmeRes, b3Res] = await Promise.all([
        getTableData('cme_futures', 'cme_live_cattle', { page_size: 500 }),
        getTableData('b3_futures', 'b3_live_cattle', { page_size: 500 })
      ])
      rawData.value = {
        cme: cmeRes.rows as FuturesRow[],
        b3: b3Res.rows as FuturesRow[]
      }
    } catch (err: unknown) {
      error.value = (err instanceof Error ? err.message : '数据加载失败') as string
    } finally {
      loading.value = false
    }
  }

  return {
    cmeData: computed(() => rawData.value.cme),
    b3Data: computed(() => rawData.value.b3),
    loading,
    error,
    cmeChartOption,
    b3ChartOption,
    spreadChartOption,
    fetchAll
  }
}
