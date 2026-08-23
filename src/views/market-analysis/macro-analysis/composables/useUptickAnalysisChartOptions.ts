/**
 * 进口牛肉「每日涨跌统计」图表配置
 *
 * 输出堆叠柱状（涨/跌/平 厂号数）+ 次坐标轴折线（上涨比例%）组合图，
 * 风格与现有两张图（部位价差 / 同厂号部位）保持一致：
 * dataZoom(slider+inside) / tooltip(trigger:'axis') / legend(scroll) /
 * xAxis 日期 MM-DD 截断 / 网格留白。
 */
import { computed, type Ref } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import type { UptickChartSource } from './beef/uptick-types'
import {
  UPTICK_UP_COLOR,
  UPTICK_DOWN_COLOR,
  UPTICK_FLAT_COLOR,
  UPTICK_SECONDARY_AXIS
} from './beef/uptick-theme'

export function useUptickAnalysisChartOptions(
  chartSource: Ref<UptickChartSource>,
  chartTitle: Ref<string> | string = '进口牛肉每日涨跌统计'
) {
  const chartOption = computed<EChartsCoreOption>(() => {
    const src = chartSource.value
    const title = typeof chartTitle === 'string' ? chartTitle : chartTitle.value

    if (!src.dates.length) {
      return {}
    }

    const dates = src.dates

    const series = [
      {
        name: '涨',
        type: 'bar',
        stack: 'count',
        data: src.upSeries,
        itemStyle: { color: UPTICK_UP_COLOR },
        barMaxWidth: 28
      },
      {
        name: '跌',
        type: 'bar',
        stack: 'count',
        data: src.downSeries,
        itemStyle: { color: UPTICK_DOWN_COLOR },
        barMaxWidth: 28
      },
      {
        name: '平',
        type: 'bar',
        stack: 'count',
        data: src.flatSeries,
        itemStyle: { color: UPTICK_FLAT_COLOR },
        barMaxWidth: 28
      },
      {
        name: '上涨比例',
        type: 'line',
        yAxisIndex: 1,
        data: src.upRatioSeries,
        smooth: true,
        symbol: 'circle',
        symbolSize: 5,
        connectNulls: false,
        lineStyle: { width: 2, color: UPTICK_UP_COLOR },
        itemStyle: { color: UPTICK_UP_COLOR },
        z: 10
      }
    ]

    return {
      title: {
        text: title,
        left: 'center',
        top: 4,
        textStyle: { fontSize: 15, fontWeight: 'normal', color: '#333' }
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any[]) => {
          if (!params || !params.length) return ''
          const date = params[0].axisValue
          let html = `<strong>${date}</strong><br/>`
          for (const p of params) {
            if (p.value === undefined || p.value === null) continue
            const unit = p.seriesName === '上涨比例' ? '%' : ' 家'
            html += `${p.marker} ${p.seriesName}: <span style="font-weight:600">${Number(p.value).toFixed(2)}${unit}</span><br/>`
          }
          return html
        }
      },
      legend: {
        type: 'scroll',
        bottom: 44,
        data: ['涨', '跌', '平', '上涨比例'],
        itemGap: 12,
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
        boundaryGap: true,
        axisLine: { lineStyle: { color: '#dcdfe6' } },
        axisLabel: {
          formatter: (val: string) => (val.length > 7 ? val.substring(5) : val),
          fontSize: 10
        }
      },
      yAxis: [
        {
          type: 'value',
          name: '厂号数',
          minInterval: 1,
          splitLine: { lineStyle: { type: 'dashed', color: '#ebeef5' } }
        },
        { ...UPTICK_SECONDARY_AXIS }
      ],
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
