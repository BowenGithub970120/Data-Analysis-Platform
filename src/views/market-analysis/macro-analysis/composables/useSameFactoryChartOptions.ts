import { computed, type Ref } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import type { SameFactoryPartItem } from './useSameFactoryPart'
import { SAME_FACTORY_PART_CHART_TITLE } from './useSameFactoryPart'

export function useSameFactoryPartChartOptions(
  chartData: Ref<SameFactoryPartItem[]>,
  activeParts: Ref<string[]>,
  chartTitle: Ref<string> | string = SAME_FACTORY_PART_CHART_TITLE,
  viewMode?: Ref<'chart' | 'table'>
) {
  const chartOption = computed<EChartsCoreOption>(() => {
    // 表格模式下跳过 ECharts option 计算，节省资源
    if (viewMode && viewMode.value !== 'chart') {
      return {}
    }

    const data = chartData.value
    const parts = activeParts.value
    const title = typeof chartTitle === 'string' ? chartTitle : chartTitle.value

    if (!data.length || !parts.length) {
      return {}
    }

    const dates = data.map((d) => d.date)

    const series = parts.map((part) => {
      return {
        name: part,
        type: 'line',
        data: data.map((d) => d[part] ?? null),
        smooth: true,
        symbol: 'none',
        connectNulls: false,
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
        formatter: (
          params: { axisValue: string; value: unknown; marker: string; seriesName: string }[]
        ) => {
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
        data: parts,
        itemGap: 10,
        textStyle: { fontSize: 12 }
      },
      grid: {
        top: '10%',
        left: '3%',
        right: '4%',
        bottom: '18%',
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
