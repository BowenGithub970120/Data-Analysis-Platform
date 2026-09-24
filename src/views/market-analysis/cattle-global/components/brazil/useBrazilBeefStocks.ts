/**
 * useBrazilBeefStocks — B3 牛肉上市企业股价（D7）
 *
 * 从 BrazilLiveCattleSection 抽出：自带数据获取（b3_beef_stocks 表）+ K 线 option 拼装，
 * 与巴西聚合数据 props 无耦合，是本节唯一「自己取数」的图表。
 */

import { ref, computed, onMounted } from 'vue'
import { getTableData } from '@/api/market/cattle-global'

export interface BeefStockRow {
  date: string
  symbol: string
  symbol_name: string
  open: number | null
  high: number | null
  low: number | null
  close: number | null
  volume: number | null
}

export const BEEF_STOCK_NAMES: Record<string, string> = {
  'JBSS3.SA': 'JBS',
  'MBRF3.SA': 'MBRF (ex-Marfrig)',
  'BEEF3.SA': 'Minerva'
}

export function useBrazilBeefStocks() {
  const beefStocksLoading = ref(false)
  const beefStocksError = ref<string | null>(null)
  const beefStocksData = ref<BeefStockRow[]>([])
  const selectedStockSymbol = ref<string>('')
  // 用户是否手动选过企业；未选过时按「数据最新」自动选默认，
  // 避免默认退市代码 JBSS3.SA（库内仅到 2025-08）导致图表显示陈旧数据
  const userSelectedStock = ref<boolean>(false)

  async function fetchBeefStocks() {
    beefStocksLoading.value = true
    beefStocksError.value = null
    try {
      const result = await getTableData('brazil', 'b3_beef_stocks', 1, 50000)
      const cols = result.columns ?? []
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const idx = (name: string) => cols.findIndex((c: any) => c.name === name)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      beefStocksData.value = (result.rows ?? []).map((row: any[]) => ({
        date: row[idx('date')] ?? '',
        symbol: row[idx('symbol')] ?? '',
        symbol_name: row[idx('symbol_name')] ?? '',
        open: row[idx('open')],
        high: row[idx('high')],
        low: row[idx('low')],
        close: row[idx('close')],
        volume: row[idx('volume')]
      }))
      // 首次加载（用户未手动选择）时，自动选中「数据最新」的企业代码，
      // 避免默认 JBSS3.SA（已退市，库内仅到 2025-08）导致图表显示陈旧数据
      if (!userSelectedStock.value && beefStocksData.value.length) {
        const bySymMax = new Map<string, string>()
        for (const r of beefStocksData.value) {
          if (!r.date) continue
          const cur = bySymMax.get(r.symbol)
          if (!cur || r.date > cur) bySymMax.set(r.symbol, r.date)
        }
        let best = ''
        let bestDate = ''
        for (const [s, d] of bySymMax) {
          if (d > bestDate) {
            bestDate = d
            best = s
          }
        }
        if (best) selectedStockSymbol.value = best
      }
    } catch (e: unknown) {
      beefStocksError.value = e instanceof Error ? e.message : '获取 B3 牛肉企业股价失败'
    } finally {
      beefStocksLoading.value = false
    }
  }

  function onStockSymbolChange(val: string) {
    selectedStockSymbol.value = val
    userSelectedStock.value = true
  }

  const availableStockSymbols = computed(() => {
    const symbols = [...new Set(beefStocksData.value.map((r) => r.symbol))]
    return symbols.length > 0 ? symbols : Object.keys(BEEF_STOCK_NAMES)
  })

  const beefStockKlineOption = computed(() => {
    if (!beefStocksData.value.length) return null
    const filtered = beefStocksData.value
      .filter((r) => r.symbol === selectedStockSymbol.value && r.date)
      .sort((a, b) => a.date.localeCompare(b.date))
    if (!filtered.length) return null

    const dates = filtered.map((r) => r.date)
    const ohlc: [number, number, number, number][] = filtered.map((r) => [
      r.open ?? 0,
      r.close ?? 0,
      r.low ?? 0,
      r.high ?? 0
    ])
    const volumes = filtered.map((r) => r.volume ?? 0)
    const closes = filtered.map((r) => r.close ?? null)

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any[]) => {
          if (!params.length) return ''
          const date = params[0].axisValue
          const item = filtered.find((r) => r.date === date)
          if (!item) return date
          const fmt = (v: number | null) => (v != null ? v.toFixed(2) : '-')
          return (
            `<strong>${date}</strong><br/>` +
            `<span style="color:#e74c3c">●</span> 开盘: <strong>${fmt(item.open)}</strong><br/>` +
            `<span style="color:#27ae60">●</span> 收盘: <strong>${fmt(item.close)}</strong><br/>` +
            `<span style="color:#f39c12">●</span> 最高: <strong>${fmt(item.high)}</strong><br/>` +
            `<span style="color:#3498db">●</span> 最低: <strong>${fmt(item.low)}</strong><br/>` +
            `成交量: <strong>${item.volume != null ? (item.volume / 1e6).toFixed(2) + 'M' : '-'}</strong>`
          )
        }
      },
      legend: { data: ['K线', '收盘价', '成交量'], bottom: 0, textStyle: { fontSize: 11 } },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: { fontSize: 11, formatter: (v: string) => (v.length > 10 ? v.slice(0, 10) : v) },
        boundaryGap: true
      },
      yAxis: [
        {
          type: 'value',
          name: 'BRL',
          scale: true,
          axisLabel: { fontSize: 11, formatter: (v: number) => v.toFixed(2) }
        },
        {
          type: 'value',
          name: '成交量',
          scale: true,
          axisLabel: { fontSize: 11, formatter: (v: number) => (v / 1e6).toFixed(0) + 'M' },
          splitLine: { show: false }
        }
      ],
      dataZoom: [
        { type: 'slider', start: 60, end: 100, bottom: 30, height: 16 },
        { type: 'inside', start: 60, end: 100 }
      ],
      series: [
        {
          name: 'K线',
          type: 'candlestick',
          data: ohlc,
          itemStyle: {
            color: '#e74c3c',
            color0: '#27ae60',
            borderColor: '#e74c3c',
            borderColor0: '#27ae60'
          }
        },
        {
          name: '收盘价',
          type: 'line',
          data: closes,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 1, color: '#95a5a6', type: 'dashed' },
          yAxisIndex: 0
        },
        {
          name: '成交量',
          type: 'bar',
          data: volumes,
          yAxisIndex: 1,
          itemStyle: { color: 'rgba(91,143,249,0.3)' }
        }
      ],
      grid: { top: 20, right: 60, bottom: 60, left: 60, containLabel: true }
    }
  })

  onMounted(() => {
    fetchBeefStocks()
  })

  return {
    beefStocksLoading,
    beefStocksError,
    availableStockSymbols,
    selectedStockSymbol,
    onStockSymbolChange,
    beefStockKlineOption
  }
}
