/**
 * ECharts 地图图表 Builder（CP3 T06.3 子模块）
 * ==============================================
 * P0 地图需求：
 *   - 美国 B3 各州存栏（us-states.json）
 *   - 加拿大 B1 各省存栏（canada-provinces.json）
 *   - 欧盟轮廓（world.json，27 国下拉）
 *
 * 设计要点：
 *   - 不调用 `echarts.registerMap`（由调用方负责 map 资源懒加载）
 *   - 视觉映射 visualMap 连续型（min/max 可来自 params 或自动算）
 *   - 零新增 npm 依赖：仅引用 EChartsCoreOption 类型
 *
 * 抽离动机：避免 echarts-builder.ts 主文件继续膨胀成巨石。
 */
import { getCssVar } from '@/utils/ui/colors'
import type { EChartsCoreOption } from 'echarts/core'

/** 数值格式化（千分位，自适应精度） */
function formatAxisValue(v: number): string {
  if (v == null || isNaN(v)) return ''
  if (Math.abs(v) >= 1_000_000) return (v / 1_000_000).toFixed(2).replace(/\.?0+$/, '') + 'M'
  if (Math.abs(v) >= 10_000) return (v / 1_000).toFixed(1).replace(/\.?0+$/, '') + 'K'
  return v.toLocaleString('en-US', { maximumFractionDigits: 2 })
}

export interface BuildMapChartParams {
  /** ECharts 中已通过 `registerMap(mapName, geoJson)` 注册的地图名 */
  mapName: string
  /** 系列名称（tooltip / legend 显示） */
  seriesName: string
  /** 数据点：{ name: 区域名（与 geoJson properties.name 对应）, value: 数值 } */
  data: Array<{ name: string; value: number }>
  /** visualMap 最小值（缺省 = 自动从 data 算） */
  visualMapMin?: number
  /** visualMap 最大值（缺省 = 自动从 data 算） */
  visualMapMax?: number
  /** 标题（缺省 = 空） */
  title?: string
  /** 调色板：low/mid/high 三色（缺省 = 蓝绿色阶） */
  colorRange?: [string, string, string]
}

export function buildMapChart(params: BuildMapChartParams): EChartsCoreOption {
  const { mapName, seriesName, data, visualMapMin, visualMapMax, title, colorRange } = params
  // 自动算 min/max（data 非空时）
  let min = visualMapMin
  let max = visualMapMax
  if ((min == null || max == null) && data.length > 0) {
    const values = data.map((d) => d.value).filter((v) => Number.isFinite(v))
    if (values.length > 0) {
      const sorted = [...values].sort((a, b) => a - b)
      if (min == null) min = sorted[0]
      if (max == null)
        max = sorted[sorted.length - 1] === sorted[0] ? sorted[0] + 1 : sorted[sorted.length - 1]
    }
  }
  if (min == null) min = 0
  if (max == null) max = 1

  const [lowColor, midColor, highColor] = colorRange ?? ['#e8f4fd', '#5B8DEF', '#1d4ed8']

  return {
    title: title
      ? {
          text: title,
          left: 'center',
          top: 8,
          textStyle: { fontSize: 14, fontWeight: 500, color: 'var(--text-secondary, #606266)' }
        }
      : undefined,
    tooltip: {
      trigger: 'item',
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (p: any) =>
        `${p.name}<br/>${p.marker ?? ''} ${seriesName}: ${p.value == null ? '无数据' : formatAxisValue(p.value)}`
    },
    visualMap: {
      min,
      max,
      left: 16,
      bottom: 24,
      calculable: true,
      orient: 'horizontal',
      text: ['高', '低'],
      inRange: { color: [lowColor, midColor, highColor] },
      textStyle: { color: 'var(--text-muted, #909399)', fontSize: 11 }
    },
    geo: {
      map: mapName,
      roam: true,
      zoom: 1.15,
      scaleLimit: { min: 0.8, max: 6 },
      label: { show: false },
      itemStyle: {
        areaColor: 'var(--default-box-color, #f5f7fa)',
        borderColor: 'var(--default-border, #dcdfe6)',
        borderWidth: 0.6
      },
      emphasis: {
        label: { show: true, color: getCssVar('--art-gray-900') || '#fff' },
        itemStyle: { areaColor: 'var(--art-primary, #5B8DEF)' }
      }
    },
    series: [{ name: seriesName, type: 'map', geoIndex: 0, data }]
  }
}
