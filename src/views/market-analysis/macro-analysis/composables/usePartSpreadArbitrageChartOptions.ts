import { computed, type Ref } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import type { PartSpreadItem } from './usePartSpreadArbitrage'

export function usePartSpreadArbitrageChartOptions(
  chartData: Ref<PartSpreadItem[]>,
  activeFactoryCodes: Ref<string[]>,
  chartTitle: Ref<string> | string = '部位价差套利图'
) {
  const chartOption = computed<EChartsCoreOption>(() => {
    const data = chartData.value
    const factories = activeFactoryCodes.value
    const title = typeof chartTitle === 'string' ? chartTitle : chartTitle.value

    if (!data.length || !factories.length) {
      return {}
    }

    const dates = data.map((d) => d.date)

    const series = factories.map((fc) => {
      return {
        name: fc,
        type: 'line',
        data: data.map((d) => d[fc] ?? null),
        smooth: true,
        symbol: 'none',
        connectNulls: false, // 我们已经在数据层做了前向填充，这里不需要 ECharts 连线
        lineStyle: { width: 1.5 }
      }
    })

    return {
      title: {
        text: title,
        left: 'center',
        top: 4,
        textStyle: { fontSize: 15, fontWeight: 'normal', color: '#333' }
      },
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any[]) => {
          if (!params || !params.length) return ''
          const date = params[0].axisValue
          let html = `<strong>${date}</strong><br/>`

          // 按价格从高到低排序
          const sortedParams = [...params].sort((a, b) => {
            const valA = a.value !== null && a.value !== undefined ? Number(a.value) : -Infinity
            const valB = b.value !== null && b.value !== undefined ? Number(b.value) : -Infinity
            return valB - valA
          })

          sortedParams.forEach((p) => {
            if (p.value !== null && p.value !== undefined) {
              html += `${p.marker} ${p.seriesName}: <span style="font-weight:600">${Number(p.value).toFixed(2)}</span> 元/公斤<br/>`
            }
          })
          return html
        }
      },
      legend: {
        type: 'scroll',
        bottom: 44,
        data: factories,
        itemGap: 10,
        textStyle: { fontSize: 12 }
      },
      grid: {
        top: '10%',
        left: '3%',
        right: '4%',
        bottom: '18%', // 留出空间给 legend 和 dataZoom
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: dates,
        boundaryGap: false,
        axisLine: { lineStyle: { color: '#dcdfe6' } },
        axisLabel: {
          formatter: (val: string) => (val.length > 7 ? val.substring(5) : val),
          fontSize: 10
        }
      },
      yAxis: {
        type: 'value',
        name: '元/公斤',
        scale: true,
        splitLine: { lineStyle: { type: 'dashed', color: '#ebeef5' } }
      },
      dataZoom: [
        {
          type: 'slider',
          start: 0,
          end: 100,
          bottom: 12,
          height: 14
        },
        {
          type: 'inside',
          start: 0,
          end: 100
        }
      ],
      series
    } as EChartsCoreOption
  })

  return { chartOption }
}
