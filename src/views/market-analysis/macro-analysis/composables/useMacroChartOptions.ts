// @ts-nocheck
import { computed, type Ref } from 'vue'
import type { ForecastPoint, SubItemForecastPoint } from '@/api/market/macro-analysis'
import type { EChartsOption } from 'echarts'

function cssVar(n: string, fb: string): string {
  if (typeof document === 'undefined') return fb
  return getComputedStyle(document.documentElement).getPropertyValue(n).trim() || fb
}

const SUB_ITEM_COLORS: Record<string, string> = {
  食用油: '#f5222d',
  畜肉: '#fa541c',
  蛋类: '#faad14',
  鲜菜: '#52c41a',
  鲜果: '#2f54eb',
  水产品: '#13c2c2'
}

export function useMacroChartOptions(
  forecastPoints: Ref<ForecastPoint[]>,
  subItemForecasts: Ref<SubItemForecastPoint[]>
) {
  const chartOption = computed<EChartsOption>(() => {
    const points = forecastPoints.value
    if (!points.length) return {}

    const dates = points.map((p) => p.date)
    const actuals = points.map((p) => p.actual)

    // ── 预测起始点 = 第一个 lower != null 的点（有置信区间 = 预测期） ──
    const forecastStartIdx = points.findIndex((p) => p.lower != null)
    const bridgeIdx = forecastStartIdx > 0 ? forecastStartIdx - 1 : -1

    // CPI 拟合值（绿线）：截断到桥接点（与食品/非食品子项逻辑一致）
    const fitteds = points.map((p, i) =>
      bridgeIdx < 0 ? p.fitted : i <= bridgeIdx ? p.fitted : null
    )
    // 桥接点可能缺 fitted（SARIMAX d=1 损失），前向填充
    if (bridgeIdx >= 0 && (fitteds[bridgeIdx] == null || isNaN(fitteds[bridgeIdx]!))) {
      for (let i = bridgeIdx - 1; i >= 0; i--) {
        if (fitteds[i] != null && !isNaN(fitteds[i]!)) {
          fitteds[bridgeIdx] = fitteds[i]
          break
        }
      }
    }
    // CPI 预测值（橙线虚线）：从桥接点开始，与拟合值在桥接点衔接
    const forecasts = points.map((p, i) =>
      bridgeIdx < 0 ? p.forecast : i >= bridgeIdx ? p.forecast : null
    )
    const lowers = points.map((p) => p.lower ?? p.forecast)
    // ECharts stack 模式下，上界 series 的值会叠加到下界上，
    // 所以必须存差值 (upper - lower)，这样堆叠后实际显示 = lower + (upper - lower) = upper
    const upperDiffs = points.map((p) => {
      const l = p.lower ?? p.forecast
      const u = p.upper ?? p.forecast
      return l != null && u != null ? u - l : null
    })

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

    // ── 食品子项：分实际（实线）、拟合（细虚线）、预测（虚线），三个系列共用一个图例名控制 ──
    const subItemLabels = Object.keys(SUB_ITEM_COLORS)
    const subItemActDataMap: Record<string, (number | null)[]> = {}
    const subItemFitDataMap: Record<string, (number | null)[]> = {}
    const subItemFcstDataMap: Record<string, (number | null)[]> = {}
    for (const label of subItemLabels) {
      subItemActDataMap[label] = dates.map(() => null)
      subItemFitDataMap[label] = dates.map(() => null)
      subItemFcstDataMap[label] = dates.map(() => null)
    }
    for (const si of subItemForecasts.value) {
      const idx = dates.indexOf(si.date)
      if (idx < 0) continue
      const actArr = subItemActDataMap[si.sub_item]
      const fitArr = subItemFitDataMap[si.sub_item]
      const fcstArr = subItemFcstDataMap[si.sub_item]
      if (!actArr || !fitArr || !fcstArr) continue
      // 历史期（含桥接点）：实际值
      if (bridgeIdx < 0 || idx <= bridgeIdx) {
        if (si.actual != null) actArr[idx] = si.actual
      }
      // 全历史期：拟合值
      if (bridgeIdx < 0 || idx <= bridgeIdx) {
        if (si.fitted != null) fitArr[idx] = si.fitted
      }
      // 预测期（桥接点之后）：forecast
      if (bridgeIdx < 0 || idx > bridgeIdx) {
        if (si.forecast != null) fcstArr[idx] = si.forecast
      }
      // 桥接点：用 actual 作为桥梁，同时放入预测线，确保两条线在此连接
      if (bridgeIdx >= 0 && idx === bridgeIdx) {
        const bridgeVal = si.actual ?? si.fitted
        if (bridgeVal != null) fcstArr[idx] = bridgeVal
      }
    }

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
        type: 'scroll',
        data: [
          'CPI实际值',
          'CPI拟合值',
          'CPI预测值',
          'CPI下限',
          'CPI上限',
          '食品CPI',
          '食品CPI预测',
          '非食品CPI',
          '非食品CPI预测',
          ...subItemLabels
        ],
        selected: Object.fromEntries(
          subItemLabels.flatMap((label) => [
            [label, false],
            [label + '拟合', false],
            [label + '预测', false]
          ])
        ),
        bottom: 0
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: 90,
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
        // CPI 拟合值（绿线）— 截断到桥接点，与预测值在桥接点衔接
        {
          name: 'CPI拟合值',
          type: 'line',
          data: fitteds,
          smooth: true,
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
        },
        // ── 食品子项：实线（实际） + 细虚线（拟合） + 虚线（预测） ──
        ...subItemLabels.flatMap((label) => [
          {
            name: label,
            type: 'line' as const,
            data: subItemActDataMap[label],
            smooth: true,
            connectNulls: true,
            lineStyle: { color: SUB_ITEM_COLORS[label], width: 1.5 },
            itemStyle: { color: SUB_ITEM_COLORS[label] },
            symbol: 'none'
          },
          {
            name: `${label}拟合`,
            type: 'line' as const,
            data: subItemFitDataMap[label],
            smooth: true,
            connectNulls: true,
            lineStyle: {
              color: SUB_ITEM_COLORS[label],
              width: 0.8,
              type: 'dotted' as const,
              opacity: 0.45
            },
            itemStyle: { color: SUB_ITEM_COLORS[label], opacity: 0.45 },
            symbol: 'none'
          },
          {
            name: `${label}预测`,
            type: 'line' as const,
            data: subItemFcstDataMap[label],
            smooth: true,
            connectNulls: true,
            lineStyle: { color: SUB_ITEM_COLORS[label], width: 1.2, type: 'dashed' as const },
            itemStyle: { color: SUB_ITEM_COLORS[label] },
            symbol: 'none'
          }
        ])
      ]
    }

    return option
  })

  /** 子项图例联动：点击基名同步切换拟合和预测系列 */
  function subItemLegendLink(params: any, chart: any) {
    const baseNames = Object.keys(SUB_ITEM_COLORS)
    const name: string = params.name
    if (baseNames.includes(name)) {
      // 用户切换基名 → 同步切换拟合和预测变体
      chart.setOption({
        legend: {
          selected: {
            [name + '拟合']: params.selected[name],
            [name + '预测']: params.selected[name]
          }
        }
      })
    }
  }

  return { chartOption, subItemLegendLink }
}
