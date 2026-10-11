/**
 * BeefSetArbitrageChart 图表 option 构建逻辑
 *
 * 从 BeefSetArbitrageChart.vue（1072 行）外提的 getChartOption 函数，
 * 将 ECharts option 构建逻辑独立为 composable。
 */
import { getCssVar } from '@/utils/ui/colors'
import type { ComputedRef } from 'vue'

export interface ArbitrageChartRow {
  date: string
  setPrice: number | null
  synthPrice: number | null
  spread: number | null
  isSetFilled?: boolean
  isSynthFilled?: boolean
}

export function useBeefSetArbitrageChartOption(
  chartData: ComputedRef<ArbitrageChartRow[]>,
  activeSetName: ComputedRef<string>
) {
  function getChartOption(): Record<string, unknown> {
    const dates = chartData.value.map((d) => d.date)
    const setPrices = chartData.value.map((d) => d.setPrice)
    const synthPrices = chartData.value.map((d) => d.synthPrice)
    const spreads = chartData.value.map((d) => d.spread)

    return {
      title: {
        text: `件套套利图 - ${activeSetName.value}`,
        left: 'center',
        top: 0,
        textStyle: { fontSize: 16, fontWeight: 'normal', color: '#333' }
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: function (params: unknown) {
          const pArr = params as Array<{
            axisValue: string
            dataIndex: number
            marker: string
            seriesName: string
            value: number | null
          }>
          if (!pArr || !pArr.length) return ''
          const dataIndex = pArr[0].dataIndex
          const dataItem = chartData.value[dataIndex]
          let html = `<div style="margin-bottom:4px;font-weight:bold;">${pArr[0].axisValue}</div>`
          pArr.forEach((p) => {
            const val = p.value !== null && p.value !== undefined ? Number(p.value).toFixed(2) : '-'
            let suffix = ''
            if (p.seriesName === '件套成品价格' && dataItem?.isSetFilled) {
              suffix = ' <span style="color:#e6a23c;font-size:12px">(前向填充)</span>'
            }
            if (p.seriesName === '散件合成价格' && dataItem?.isSynthFilled) {
              suffix = ' <span style="color:#e6a23c;font-size:12px">(前向填充)</span>'
            }
            html += `<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;">
              <span>${p.marker} ${p.seriesName}:</span>
              <span><b>${val}</b>${suffix}</span>
            </div>`
          })
          return html
        }
      },
      legend: {
        data: ['件套成品价格', '散件合成价格', '价差(合成-成品)'],
        top: 30,
        left: 'center'
      },
      grid: {
        top: 80,
        left: '3%',
        right: '4%',
        bottom: '15%',
        containLabel: true
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 10, height: 20 },
        { type: 'inside', start: 0, end: 100 }
      ],
      xAxis: {
        type: 'category',
        boundaryGap: true,
        data: dates,
        axisLine: { lineStyle: { color: '#dcdfe6' } }
      },
      yAxis: [
        {
          type: 'value',
          name: '价格(元/公斤)',
          scale: true,
          splitLine: { lineStyle: { type: 'dashed', color: '#ebeef5' } }
        },
        {
          type: 'value',
          name: '价差',
          splitLine: { show: false },
          axisLabel: { formatter: '{value}' }
        }
      ],
      series: [
        {
          name: '价差(合成-成品)',
          type: 'bar',
          yAxisIndex: 1,
          data: spreads,
          barMaxWidth: 20,
          itemStyle: {
            color: (params: { value: number }) => (params.value >= 0 ? '#67c23a' : '#f56c6c'),
            opacity: 0.6
          }
        },
        {
          name: '件套成品价格',
          type: 'line',
          data: setPrices,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: getCssVar('--art-info') || '#3b82f6' },
          itemStyle: { color: getCssVar('--art-info') || '#3b82f6' },
          connectNulls: true
        },
        {
          name: '散件合成价格',
          type: 'line',
          data: synthPrices,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: getCssVar('--art-warning') || '#f59e0b' },
          itemStyle: { color: getCssVar('--art-warning') || '#f59e0b' },
          connectNulls: true
        }
      ]
    }
  }

  return { getChartOption }
}
