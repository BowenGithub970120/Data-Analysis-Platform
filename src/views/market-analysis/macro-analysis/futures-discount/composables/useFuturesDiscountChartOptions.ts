import { computed, type Ref } from 'vue'
import type { SpotConvertedPoint } from '@/api/market/futures-discount'
import type { EChartsOption } from 'echarts'

// ── 设计 Token ──
const CLR_SPOT = '#ef4444' // 现货价 — 红
const CLR_CONVERTED = '#378add' // 期货折算价 — 蓝
const CLR_SPREAD = '#8b5cf6' // 价差线 — 紫
const CLR_SPREAD_POS = '#10b981' // 正价差 — 绿
const CLR_SPREAD_NEG = '#ef4444' // 负价差 — 红
const CLR_ZERO_LINE = '#cbd5e1' // 零值参考线
const CLR_AXIS_LABEL = '#64748b' // 左轴标签色
const CLR_TOOLTIP_DIVIDER = '#e2e8f0'

/**
 * tooltip formatter 参数（echarts CallbackDataParams 的结构化子集）。
 * 声明为兼容回调入参的宽松类型，避免与 echarts 严格类型互相拉扯。
 */
interface TooltipFormatterParam {
  axisValue?: unknown
  marker?: unknown
  seriesName?: string
  value?: unknown
  dataIndex?: number
}

function formatPrice(v: number): string {
  return v.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

export function useFuturesDiscountChartOptions(
  data: Ref<SpotConvertedPoint[]>,
  futuresPart: Ref<string>,
  spotPart: Ref<string>
) {
  const titleText = computed(() => {
    const f = futuresPart.value
    const s = spotPart.value
    if (f && s) {
      if (f === s) return `${f}  期货折现货模型`
      return `${f}（期货）vs ${s}（现货）折价模型`
    }
    if (f) return `${f}（期货）折价现货模型`
    if (s) return `${s}（现货）折价模型`
    return '期货折价现货模型'
  })

  const chartOption = computed<EChartsOption>(() => {
    const points = data.value
    if (!points.length) {
      return {
        xAxis: { type: 'category', data: [], show: true },
        yAxis: [
          { type: 'value', name: '价格 (元/吨)', show: true },
          { type: 'value', name: '价差 (元/吨)', show: true }
        ],
        series: []
      }
    }

    const dates = points.map((p) => p.date)
    const convertedPrices = points.map((p) => p.convertedPrice)
    const spotPrices = points.map((p) => p.spotPrice)
    const spreadData = points.map((p) => p.spread)

    // ── 左右轴刻度对齐 ──
    const allPrices = [...convertedPrices, ...spotPrices]
    const priceMin = Math.min(...allPrices)
    const priceMax = Math.max(...allPrices)
    const pricePad = (priceMax - priceMin) * 0.08

    const spreadMin = Math.min(...spreadData)
    const spreadMax = Math.max(...spreadData)
    const spreadPad = Math.max((spreadMax - spreadMin) * 0.1, 50)

    // ── Tooltip ──

    const tooltipFormatter = (params: TooltipFormatterParam | TooltipFormatterParam[]) => {
      if (!Array.isArray(params) || !params.length) return ''
      const date = params[0].axisValue ?? ''
      const lines: string[] = [`<strong>${date}</strong>`]

      // 左轴系列（价格）
      for (const p of params) {
        if (p.value == null) continue
        if (p.seriesName === '价差 (右轴)') continue
        lines.push(
          `${p.marker} ${p.seriesName}: <strong>${formatPrice(Number(p.value))} 元/吨</strong>`
        )
      }

      // 分隔 + 价差
      const spreadParam = params.find((p) => p.seriesName === '价差 (右轴)')
      if (spreadParam && spreadParam.value != null) {
        lines.push(`<hr style="margin:4px 0; border-color:${CLR_TOOLTIP_DIVIDER}"/>`)
        const spVal = Number(spreadParam.value)
        const sign = spVal > 0 ? '+' : ''
        const color = spVal >= 0 ? CLR_SPREAD_POS : CLR_SPREAD_NEG
        const idx = spreadParam.dataIndex
        const point = idx != null ? points[idx] : undefined
        const rateStr = point
          ? `  (${point.spreadRate > 0 ? '+' : ''}${point.spreadRate.toFixed(2)}%)`
          : ''
        lines.push(
          `${spreadParam.marker} <strong>价差: <span style="color:${color}">${sign}${formatPrice(Math.abs(spVal))} 元/吨</span></strong>${rateStr}`
        )
      }

      return lines.join('<br/>')
    }

    return {
      title: {
        text: titleText.value,
        left: 'center',
        top: 8,
        textStyle: { fontSize: 20, fontWeight: 600, color: '#303133' }
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: tooltipFormatter
      },
      legend: {
        data: ['现货价', '期货折算价', '价差 (右轴)'],
        bottom: 0
      },
      grid: {
        left: '3%',
        right: '8%',
        bottom: 100,
        top: 56,
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: dates,
        boundaryGap: false
      },
      yAxis: [
        {
          type: 'value',
          name: '价格 (元/吨)',
          scale: true,
          splitNumber: 4,
          min: priceMin - pricePad,
          max: priceMax + pricePad,
          nameTextStyle: { fontSize: 12, color: CLR_AXIS_LABEL },
          axisLabel: { color: CLR_AXIS_LABEL, formatter: (val: number) => formatPrice(val) }
        },
        {
          type: 'value',
          name: '价差 (元/吨)',
          scale: true,
          splitNumber: 4,
          min: spreadMin - spreadPad,
          max: spreadMax + spreadPad,
          nameTextStyle: { fontSize: 12, color: CLR_SPREAD },
          axisLabel: { color: CLR_SPREAD, formatter: (val: number) => val.toFixed(0) }
        }
      ],
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 30 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series: [
        {
          name: '现货价',
          type: 'line',
          yAxisIndex: 0,
          data: spotPrices,
          smooth: true,
          lineStyle: { color: CLR_SPOT, width: 2 },
          itemStyle: { color: CLR_SPOT },
          symbol: 'none'
        },
        {
          name: '期货折算价',
          type: 'line',
          yAxisIndex: 0,
          data: convertedPrices,
          smooth: true,
          lineStyle: { color: CLR_CONVERTED, width: 2 },
          itemStyle: { color: CLR_CONVERTED },
          symbol: 'none'
        },
        {
          name: '价差 (右轴)',
          type: 'line',
          yAxisIndex: 1,
          data: spreadData,
          smooth: true,
          lineStyle: { color: CLR_SPREAD, width: 1.5, type: 'dashed', dashOffset: 0 },
          itemStyle: { color: CLR_SPREAD },
          symbol: 'none',
          areaStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(139,92,246,0.12)' },
                { offset: 1, color: 'rgba(139,92,246,0.02)' }
              ]
            }
          },
          markLine: {
            silent: true,
            symbol: 'none',
            lineStyle: { color: CLR_ZERO_LINE, type: 'dashed', width: 1 },
            data: [{ yAxis: 0 }]
          }
        }
      ]
    }
  })

  return { chartOption }
}
