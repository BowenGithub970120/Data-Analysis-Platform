// @ts-nocheck
import { computed, type Ref } from 'vue'
import type { ForecastPoint } from '@/api/market/macro-analysis'
import type { EChartsOption } from 'echarts'

function cssVar(n: string, fb: string): string {
  if (typeof document === 'undefined') return fb
  return getComputedStyle(document.documentElement).getPropertyValue(n).trim() || fb
}

export function useMacroChartOptions(forecastPoints: Ref<ForecastPoint[]>) {
  const chartOption = computed<EChartsOption>(() => {
    const points = forecastPoints.value
    if (!points.length) return {}

    const dates = points.map((p) => p.date)
    const actuals = points.map((p) => p.actual)
    const fitteds = points.map((p) => p.fitted)
    const forecasts = points.map((p) => p.forecast)
    const lowers = points.map((p) => p.lower ?? p.forecast)
    // ECharts stack 模式下，上界 series 的值会叠加到下界上，
    // 所以必须存差值 (upper - lower)，这样堆叠后实际显示 = lower + (upper - lower) = upper
    const upperDiffs = points.map((p) => {
      const l = p.lower ?? p.forecast
      const u = p.upper ?? p.forecast
      return l != null && u != null ? u - l : null
    })

    // ── 食品/非食品 CPI：拆分实际值（实线）与预测值（虚线） ──
    // 预测起始点 = 第一个 lower != null 的点（有置信区间 = 预测期）
    const forecastStartIdx = points.findIndex((p) => p.lower != null)
    const bridgeIdx = forecastStartIdx > 0 ? forecastStartIdx - 1 : -1

    // 历史期（含桥接点）显示实际值，预测期（含桥接点）显示预测值
    // 桥接点同时在两条线中出现，确保视觉衔接
    const foodActuals = points.map((p, i) =>
      bridgeIdx < 0 ? p.food_ring : i <= bridgeIdx ? p.food_ring : null
    )
    const foodForecasts = points.map((p, i) =>
      bridgeIdx < 0 ? null : i >= bridgeIdx ? p.food_ring : null
    )
    const nonfoodActuals = points.map((p, i) =>
      bridgeIdx < 0 ? p.nonfood_ring : i <= bridgeIdx ? p.nonfood_ring : null
    )
    const nonfoodForecasts = points.map((p, i) =>
      bridgeIdx < 0 ? null : i >= bridgeIdx ? p.nonfood_ring : null
    )

    // 预测起始日期（markLine 用）
    const forecastStartDate = forecastStartIdx >= 0 ? dates[forecastStartIdx] : null

    const option: EChartsOption = {
      title: {
        text: 'CPI 预测',
        left: 'center',
        top: 8,
        textStyle: {
          fontSize: 20,
          fontWeight: 600,
          color: cssVar('--el-text-color-primary', '#303133')
        }
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },

        formatter(params: Record<string, unknown>) {
          if (!Array.isArray(params) || !params.length) return ''
          const date = params[0].axisValue ?? ''
          const lines = [`<strong>${date}</strong>`]
          for (const p of params) {
            if (p.value == null || isNaN(Number(p.value))) continue
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${Number(p.value).toFixed(2)}%</strong>`
            )
          }
          return lines.join('<br/>')
        }
      },
      legend: {
        data: [
          'CPI实际值',
          'CPI拟合值',
          'CPI预测值',
          'CPI下限',
          'CPI上限',
          '食品CPI',
          '食品CPI预测',
          '非食品CPI',
          '非食品CPI预测'
        ],
        bottom: 0
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: 80,
        top: 48,
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: dates,
        boundaryGap: false
      },
      yAxis: {
        type: 'value',
        name: 'CPI 环比 (%)',
        axisLabel: {
          formatter: (val: number) => `${val.toFixed(2)}%`
        }
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 40 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series: [
        // CPI 实际值（蓝线）
        {
          name: 'CPI实际值',
          type: 'line',
          data: actuals,
          smooth: true,
          lineStyle: { color: '#1890ff', width: 2 },
          itemStyle: { color: '#1890ff' },
          symbol: 'none'
        },
        // CPI 拟合值（绿线）— connectNulls 跨越 SARIMAX 差分导致的头部 NaN
        {
          name: 'CPI拟合值',
          type: 'line',
          data: fitteds,
          smooth: true,
          connectNulls: true,
          lineStyle: { color: '#52c41a', width: 2 },
          itemStyle: { color: '#52c41a' },
          symbol: 'none'
        },
        // CPI 预测值（橙线虚线）
        {
          name: 'CPI预测值',
          type: 'line',
          data: forecasts,
          smooth: true,
          lineStyle: { color: '#fa8c16', width: 2, type: 'dashed' },
          itemStyle: { color: '#fa8c16' },
          symbol: 'circle',
          symbolSize: 4,
          ...(forecastStartDate
            ? {
                markLine: {
                  silent: true,
                  symbol: 'none',
                  lineStyle: { color: '#bbb', type: 'dashed', width: 1 },
                  data: [{ xAxis: forecastStartDate }],
                  label: {
                    show: true,
                    formatter: '← 预测起始',
                    position: 'insideStartTop',
                    fontSize: 11,
                    color: '#999'
                  }
                }
              }
            : {})
        },
        // 置信区间下界（透明线，堆叠用）
        {
          name: 'CPI下限',
          type: 'line',
          data: lowers,
          lineStyle: { opacity: 0 },
          itemStyle: { opacity: 0 },
          symbol: 'none',
          stack: 'confidence-band',
          areaStyle: { opacity: 0 }
        },
        // 置信区间上界（橙色填充）
        {
          name: 'CPI上限',
          type: 'line',
          data: upperDiffs,
          lineStyle: { opacity: 0 },
          itemStyle: { opacity: 0 },
          symbol: 'none',
          stack: 'confidence-band',
          areaStyle: { color: 'rgba(250,140,22,0.15)' }
        },
        // 食品 CPI 实际值（紫线实线）
        {
          name: '食品CPI',
          type: 'line',
          data: foodActuals,
          smooth: true,
          connectNulls: true,
          lineStyle: { color: '#722ed1', width: 1.5 },
          itemStyle: { color: '#722ed1' },
          symbol: 'none'
        },
        // 食品 CPI 预测值（紫线虚线）
        {
          name: '食品CPI预测',
          type: 'line',
          data: foodForecasts,
          smooth: true,
          connectNulls: true,
          lineStyle: { color: '#722ed1', width: 1.5, type: 'dashed' },
          itemStyle: { color: '#722ed1' },
          symbol: 'none'
        },
        // 非食品 CPI 实际值（青线实线）
        {
          name: '非食品CPI',
          type: 'line',
          data: nonfoodActuals,
          smooth: true,
          connectNulls: true,
          lineStyle: { color: '#13c2c2', width: 1.5 },
          itemStyle: { color: '#13c2c2' },
          symbol: 'none'
        },
        // 非食品 CPI 预测值（青线虚线）
        {
          name: '非食品CPI预测',
          type: 'line',
          data: nonfoodForecasts,
          smooth: true,
          connectNulls: true,
          lineStyle: { color: '#13c2c2', width: 1.5, type: 'dashed' },
          itemStyle: { color: '#13c2c2' },
          symbol: 'none'
        }
      ]
    }

    return option
  })

  return { chartOption }
}
