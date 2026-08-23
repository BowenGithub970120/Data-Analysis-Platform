/**
 * useFuturesCharts — 期货图表数据逻辑
 *
 * 从 use-nass-crop-data 模式提取：
 * - K线图 option 计算
 * - 价差图 option 计算
 * - API 数据获取
 */
import { ref, computed, watch } from 'vue'
import type { EChartsCoreOption } from 'echarts/core'
import { getTableData } from '@/api/market/cattle-global'
import {
  type FuturesRawRow,
  formatOhlcData,
  calcSpread,
  DEFAULT_SYMBOL,
  SYMBOL_GROUPS,
  getSymbolName
} from '@/utils/cattle-global/futures-formatter'
import {
  PALETTE,
  ZOOM_GRID,
  createDataZoom,
  formatAxisValue,
  formatTooltipValue,
  climateXAxisFormatter
} from '@/utils/cattle-global/echarts/common'
import { formatTooltipDate } from '@/utils/cattle-global/date-format'

export function useFuturesCharts() {
  // ── 状态 ──
  const loading = ref(false)
  const error = ref<string | null>(null)
  const rawData = ref<FuturesRawRow[]>([])

  // 当前选中的品种（默认活牛）
  const selectedSymbol = ref(DEFAULT_SYMBOL)
  // 价差分析：品种1 vs 品种2
  const spreadSymbol1 = ref('LE=F')
  const spreadSymbol2 = ref('GF=F')

  // ── 可用品种列表 ──
  const availableSymbols = computed(() => {
    const symbols = rawData.value.map((r) => r.symbol)
    const unique = [...new Set(symbols)]
    return unique.length > 0 ? unique : Object.keys(SYMBOL_GROUPS)
  })

  // ── K线图数据 ──
  const klineDates = ref<string[]>([])
  const klineOhlc = ref<[number, number, number, number][]>([])
  const klineVolumes = ref<number[]>([])

  watch([selectedSymbol, rawData], () => {
    if (rawData.value.length === 0) return
    const { dates, ohlc, volumes } = formatOhlcData(rawData.value, selectedSymbol.value)
    klineDates.value = dates
    klineOhlc.value = ohlc
    klineVolumes.value = volumes
  })

  // ── 价差图数据 ──
  const spreadDates = ref<string[]>([])
  const spreadValues = ref<number[]>([])
  const spreadPrice1 = ref<number[]>([])
  const spreadPrice2 = ref<number[]>([])

  watch([spreadSymbol1, spreadSymbol2, rawData], () => {
    if (rawData.value.length === 0) return
    const rows1 = rawData.value.filter((r) => r.symbol === spreadSymbol1.value)
    const rows2 = rawData.value.filter((r) => r.symbol === spreadSymbol2.value)
    const { dates, spread, price1, price2 } = calcSpread(rows1, rows2)
    spreadDates.value = dates
    spreadValues.value = spread
    spreadPrice1.value = price1
    spreadPrice2.value = price2
  })

  // ── K线图 ECharts option ──
  const klineOption = computed<EChartsCoreOption>(() => {
    const symbolName = getSymbolName(selectedSymbol.value)
    const allDates = klineDates.value

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || !params.length) return ''
          const rawDate = params[0].axisValue ?? ''
          const lines = [`<strong>${formatTooltipDate(String(rawDate), allDates)}</strong>`]
          for (const p of params) {
            if (p.seriesType === 'candlestick') {
              const d = p.data
              lines.push(
                `开盘: ${d[1] != null ? formatTooltipValue(d[1]) : '--'} | 收盘: ${d[2] != null ? formatTooltipValue(d[2]) : '--'}`
              )
              lines.push(
                `最低: ${d[3] != null ? formatTooltipValue(d[3]) : '--'} | 最高: ${d[4] != null ? formatTooltipValue(d[4]) : '--'}`
              )
            } else {
              lines.push(
                `${p.marker} ${p.seriesName}: <strong>${formatTooltipValue(p.value)}</strong>`
              )
            }
          }
          return lines.join('<br/>')
        }
      },
      grid: ZOOM_GRID,
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          rotate: allDates.length > 30 ? 45 : 0,
          formatter: climateXAxisFormatter
        }
      },
      yAxis: [
        {
          type: 'value',
          scale: true,
          name: '价格',
          nameTextStyle: { fontSize: 11 },
          axisLabel: { formatter: (v: number) => formatAxisValue(v) }
        },
        {
          type: 'value',
          scale: true,
          name: '成交量',
          nameTextStyle: { fontSize: 11 },
          axisLabel: { formatter: (v: number) => formatAxisValue(v) }
        }
      ],
      series: [
        {
          type: 'candlestick',
          name: symbolName,
          data: klineOhlc.value,
          yAxisIndex: 0,
          itemStyle: {
            color: '#ef5350',
            color0: '#26a69a',
            borderColor: '#ef5350',
            borderColor0: '#26a69a'
          }
        },
        {
          type: 'bar',
          name: '成交量',
          data: klineVolumes.value,
          yAxisIndex: 1,
          itemStyle: { color: 'rgba(128,128,128,0.25)' }
        }
      ],
      dataZoom: createDataZoom(allDates)
    }
  })

  // ── 价差图 ECharts option ──
  const spreadOption = computed<EChartsCoreOption>(() => {
    const name1 = getSymbolName(spreadSymbol1.value)
    const name2 = getSymbolName(spreadSymbol2.value)

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || !params.length) return ''
          const rawDate = params[0].axisValue ?? ''
          const lines = [
            `<strong>${formatTooltipDate(String(rawDate), spreadDates.value)}</strong>`
          ]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${formatTooltipValue(p.value)}</strong>`
            )
          }
          return lines.join('<br/>')
        }
      },
      legend: {
        data: [name1, name2, '价差'],
        bottom: 0,
        textStyle: { fontSize: 11 }
      },
      grid: { ...ZOOM_GRID, right: 60 },
      xAxis: {
        type: 'category',
        data: spreadDates.value,
        axisLabel: {
          rotate: spreadDates.value.length > 30 ? 45 : 0,
          formatter: climateXAxisFormatter
        }
      },
      yAxis: [
        {
          type: 'value',
          scale: true,
          axisLabel: { formatter: (v: number) => formatAxisValue(v) }
        },
        {
          type: 'value',
          scale: true,
          axisLabel: { formatter: (v: number) => formatAxisValue(v) }
        }
      ],
      series: [
        {
          type: 'line',
          name: name1,
          data: spreadPrice1.value,
          yAxisIndex: 0,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          lineStyle: { width: 1.5, color: PALETTE[0] },
          itemStyle: { color: PALETTE[0] }
        },
        {
          type: 'line',
          name: name2,
          data: spreadPrice2.value,
          yAxisIndex: 0,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          lineStyle: { width: 1.5, color: PALETTE[3] },
          itemStyle: { color: PALETTE[3] }
        },
        {
          type: 'bar',
          name: '价差',
          data: spreadValues.value,
          yAxisIndex: 1,
          itemStyle: {
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
            color: (params: any) => (params.value >= 0 ? '#ef5350' : '#26a69a')
          }
        }
      ],
      dataZoom: createDataZoom(spreadDates.value)
    }
  })

  // ── API 数据获取 ──
  async function fetchFuturesData() {
    loading.value = true
    error.value = null
    try {
      const result = await getTableData('grain_futures', 'grain_futures', 1, 50000)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      rawData.value = (result.rows ?? []).map((row: any[]) => ({
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        date: row[result.columns.findIndex((c: any) => c.name === 'date')] ?? '',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        symbol: row[result.columns.findIndex((c: any) => c.name === 'symbol')] ?? '',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        symbol_name: row[result.columns.findIndex((c: any) => c.name === 'symbol_name')] ?? '',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        open: row[result.columns.findIndex((c: any) => c.name === 'open')],
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        high: row[result.columns.findIndex((c: any) => c.name === 'high')],
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        low: row[result.columns.findIndex((c: any) => c.name === 'low')],
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        close: row[result.columns.findIndex((c: any) => c.name === 'close')],
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        volume: row[result.columns.findIndex((c: any) => c.name === 'volume')]
      }))
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '获取期货数据失败'
    } finally {
      loading.value = false
    }
  }

  return {
    // 状态
    loading,
    error,
    rawData,
    selectedSymbol,
    spreadSymbol1,
    spreadSymbol2,
    // 派生
    availableSymbols,
    // ECharts options
    klineOption,
    spreadOption,
    // 方法
    fetchFuturesData
  }
}
