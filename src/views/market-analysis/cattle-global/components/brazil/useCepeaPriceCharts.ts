/**
 * useCepeaPriceCharts — CEPEA 活牛价格图表（D1 双轴 / D2 多指标 BRL·USD 切换）
 *
 * 从 BrazilLiveCattleSection 抽出：两组 CEPEA 价格 option 拼装 + 单位切换状态。
 * 只依赖聚合数据 props，不触碰 B3 期货与股价。
 */

import { ref, computed, toValue } from 'vue'
import type { MaybeRefOrGetter } from 'vue'
import type { BrazilAggregatedData } from '@/types/cattle-global'
import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
import { makeTooltipFormatter, formatXAxisDate } from '@/utils/cattle-global/date-format'

/** CEPEA 指标名 → 中文名称映射 */
const ZH_NAMES: Record<string, string> = {
  'Boi Gordo CEPEA/ESALQ': '育肥牛价格（CEPEA/ESALQ）',
  'Boi Gordo SP A Prazo': '育肥牛远期价（圣保罗州）',
  'Bezerro MS Preço': '犊牛价格（南马托格罗索州）',
  'Bezerro SP': '犊牛价格（圣保罗州）'
}

export function useCepeaPriceCharts(data: MaybeRefOrGetter<BrazilAggregatedData | null>) {
  const cepeaUnit = ref<'BRL' | 'USD' | 'both'>('BRL')

  // D1：CEPEA 活牛价格 + IPEA 牛肉批发价指数 双轴
  const chart6DualOption = computed(() => {
    const d = toValue(data)
    if (!d) return null
    const cepeaData = d.cepeaIpeaDual.cepea || []
    const ipeaData = d.cepeaIpeaDual.ipea || []
    if (!cepeaData.length && !ipeaData.length) return null

    const sortedCepea = [...cepeaData].sort((a, b) => a.date.localeCompare(b.date))
    const cepeaDates = sortedCepea.map((p) => p.date)
    const ipeaMap = new Map(ipeaData.map((p) => [p.date, p.value]))
    const ipeaAligned: (number | null)[] = cepeaDates.map((dt) => {
      if (ipeaMap.has(dt)) return ipeaMap.get(dt)!
      const monthKey = dt.slice(0, 7)
      for (const [k, v] of ipeaMap) {
        if (k.startsWith(monthKey)) return v
      }
      return null
    })

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: makeTooltipFormatter(cepeaDates)
      },
      legend: {
        data: ['活牛价格', '批发价指数'],
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      xAxis: {
        type: 'category',
        data: cepeaDates,
        axisLabel: {
          rotate: cepeaDates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, cepeaDates)
        }
      },
      yAxis: [
        {
          type: 'value',
          name: '雷亚尔/阿罗巴',
          axisLabel: {
            formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
          }
        },
        {
          type: 'value',
          name: '指数',
          axisLabel: {
            formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
          }
        }
      ],
      series: [
        {
          name: '活牛价格',
          type: 'line',
          data: sortedCepea.map((p) => p.value),
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          areaStyle: { opacity: 0.1, color: '#5B8FF9' },
          lineStyle: { width: 2, color: '#5B8FF9' }
        },
        {
          name: '批发价指数',
          type: 'line',
          yAxisIndex: 1,
          data: ipeaAligned,
          smooth: true,
          connectNulls: false,
          symbol: 'none',
          lineStyle: { width: 2, color: '#F6903D', type: 'dashed' }
        }
      ],
      grid: { top: 40, right: 80, bottom: 60, left: 60, containLabel: true },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 30, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ]
    }
  })

  // D2：CEPEA 多指标（BRL/USD/Both 按 cepeaUnit 切换）
  const cepeaPriceOption = computed(() => {
    const d = toValue(data)
    if (!d) return null

    if (cepeaUnit.value === 'both') {
      const brlSeries = d.cepeaMultiPriceBrl
      const usdSeries = d.cepeaMultiPriceUsd
      if (!brlSeries.length || !usdSeries.length) return null

      // 以 BRL 第一个指标的日期为主轴
      const brlData0 = brlSeries[0]?.data ?? []
      if (!brlData0.length) return null
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const allDates = brlData0.map((p: any) => p.date)

      // 构建 series：遍历四个指标，每个指标 BRL+USD 两条线，同名（共享图例项）
      const legendData: string[] = []
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const seriesList: any[] = []

      for (let i = 0; i < brlSeries.length; i++) {
        const brlItem = brlSeries[i]
        const usdItem = usdSeries[i]
        if (!brlItem || !usdItem) continue
        const zhName = ZH_NAMES[brlItem.name] || brlItem.name
        legendData.push(zhName)

        // BRL 线
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const brlMap = new Map(brlItem.data.map((p: any) => [p.date, p.value]))
        const brlData = allDates.map((dt: string) => brlMap.get(dt) ?? null)
        seriesList.push({
          name: zhName,
          type: 'line',
          data: brlData,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          yAxisIndex: 0,
          lineStyle: { width: 2, color: '#5B8FF9' },
          areaStyle: { opacity: 0.05, color: '#5B8FF9' }
        })

        // USD 线（同名，共享图例）
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const usdMap = new Map(usdItem.data.map((p: any) => [p.date, p.value]))
        const usdData = allDates.map((dt: string) => usdMap.get(dt) ?? null)
        seriesList.push({
          name: zhName,
          type: 'line',
          data: usdData,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          yAxisIndex: 1,
          lineStyle: { width: 2, color: '#F6903D', type: 'dashed' }
        })
      }

      return {
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'cross' },
          formatter: makeTooltipFormatter(allDates)
        },
        legend: {
          data: legendData,
          bottom: 0,
          type: 'scroll',
          textStyle: { fontSize: 11 }
        },
        xAxis: {
          type: 'category',
          data: allDates,
          axisLabel: {
            rotate: allDates.length > 30 ? 45 : 0,
            formatter: (value: string) => formatXAxisDate(value, allDates)
          }
        },
        yAxis: [
          {
            type: 'value',
            name: '雷亚尔/阿罗巴',
            axisLabel: {
              formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
            }
          },
          {
            type: 'value',
            name: '美元/阿罗巴',
            axisLabel: {
              formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
            }
          }
        ],
        series: seriesList,
        grid: { top: 40, right: 80, bottom: 60, left: 60, containLabel: true },
        dataZoom: [
          { type: 'slider', start: 0, end: 100, bottom: 30, height: 16 },
          { type: 'inside', start: 0, end: 100 }
        ]
      }
    }

    const dataSource = cepeaUnit.value === 'BRL' ? d.cepeaMultiPriceBrl : d.cepeaMultiPriceUsd
    if (!dataSource.length) return null
    const unitLabel = cepeaUnit.value === 'BRL' ? 'BRL/arroba' : 'USD/arroba'
    return buildMultiLineChart(dataSource, `活牛价格（${unitLabel}）`, {
      frequency: '日度',
      source: 'CEPEA',
      unit: unitLabel
    })
  })

  return {
    cepeaUnit,
    chart6DualOption,
    cepeaPriceOption
  }
}
