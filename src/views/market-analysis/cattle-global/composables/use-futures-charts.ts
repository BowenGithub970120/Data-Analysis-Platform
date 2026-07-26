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
  getSymbolName,
} from '@/utils/cattle-global/futures-formatter'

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
    return {
      title: { text: `${symbolName} K线图`, left: 'center', textStyle: { fontSize: 14 } },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
      },
      grid: [
        { left: '8%', right: '8%', top: '15%', height: '55%' },
        { left: '8%', right: '8%', top: '75%', height: '15%' },
      ],
      xAxis: [
        {
          type: 'category',
          data: klineDates.value,
          gridIndex: 0,
          axisLabel: { rotate: 45 },
        },
        {
          type: 'category',
          data: klineDates.value,
          gridIndex: 1,
          axisLabel: { show: false },
        },
      ],
      yAxis: [
        {
          type: 'value',
          gridIndex: 0,
          name: '价格',
          scale: true,
        },
        {
          type: 'value',
          gridIndex: 1,
          name: '成交量',
        },
      ],
      series: [
        {
          type: 'candlestick',
          name: symbolName,
          data: klineOhlc.value,
          xAxisIndex: 0,
          yAxisIndex: 0,
          itemStyle: {
            color: '#ef5350',
            color0: '#26a69a',
            borderColor: '#ef5350',
            borderColor0: '#26a69a',
          },
        },
        {
          type: 'bar',
          name: '成交量',
          data: klineVolumes.value,
          xAxisIndex: 1,
          yAxisIndex: 1,
          itemStyle: { color: 'rgba(128,128,128,0.3)' },
        },
      ],
      dataZoom: [
        { type: 'inside', xAxisIndex: [0, 1] },
        { type: 'slider', xAxisIndex: [0, 1], bottom: 0 },
      ],
    }
  })

  // ── 价差图 ECharts option ──
  const spreadOption = computed<EChartsCoreOption>(() => {
    const name1 = getSymbolName(spreadSymbol1.value)
    const name2 = getSymbolName(spreadSymbol2.value)
    return {
      title: {
        text: `${name1} - ${name2} 价差`,
        left: 'center',
        textStyle: { fontSize: 14 },
      },
      tooltip: { trigger: 'axis' },
      legend: { data: [name1, name2, '价差'], bottom: 0 },
      grid: { left: '8%', right: '8%', top: '15%', bottom: '12%' },
      xAxis: {
        type: 'category',
        data: spreadDates.value,
        axisLabel: { rotate: 45 },
      },
      yAxis: [
        { type: 'value', name: '价格' },
        { type: 'value', name: '价差' },
      ],
      series: [
        {
          type: 'line',
          name: name1,
          data: spreadPrice1.value,
          yAxisIndex: 0,
          smooth: true,
          lineStyle: { color: '#ef5350' },
        },
        {
          type: 'line',
          name: name2,
          data: spreadPrice2.value,
          yAxisIndex: 0,
          smooth: true,
          lineStyle: { color: '#42a5f5' },
        },
        {
          type: 'bar',
          name: '价差',
          data: spreadValues.value,
          yAxisIndex: 1,
          itemStyle: {
            color: (params: any) => (params.value >= 0 ? '#ef5350' : '#26a69a'),
          },
        },
      ],
      dataZoom: [{ type: 'inside' }, { type: 'slider' }],
    }
  })

  // ── API 数据获取 ──
  async function fetchFuturesData() {
    loading.value = true
    error.value = null
    try {
      const result = await getTableData('grain_futures', 'grain_futures', 1, 50000)
      rawData.value = (result.rows ?? []).map((row: any[]) => ({
        date: row[result.columns.findIndex((c: any) => c.name === 'date')] ?? '',
        symbol: row[result.columns.findIndex((c: any) => c.name === 'symbol')] ?? '',
        symbol_name: row[result.columns.findIndex((c: any) => c.name === 'symbol_name')] ?? '',
        open: row[result.columns.findIndex((c: any) => c.name === 'open')],
        high: row[result.columns.findIndex((c: any) => c.name === 'high')],
        low: row[result.columns.findIndex((c: any) => c.name === 'low')],
        close: row[result.columns.findIndex((c: any) => c.name === 'close')],
        volume: row[result.columns.findIndex((c: any) => c.name === 'volume')],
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
    fetchFuturesData,
  }
}
