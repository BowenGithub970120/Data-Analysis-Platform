/**
 * useMjoPhaseData — MJO 相位空间数据处理与图表构建
 *
 * 从 MjoPhaseDiagram.vue 提取：
 * - MJO 相位标签与常量
 * - buildOption() ECharts option 构建
 * - CSV 下载逻辑
 * - 弹窗图表生命周期管理
 */
import { getCssVar } from '@/utils/ui/colors'
import { computed } from 'vue'
import type { EChartsCoreOption } from 'echarts/core'
import type { ClimateData } from '@/types/cattle-global'
import dayjs from 'dayjs'

/** MJO 8 相位标签 */
export const MJO_PHASE_LABELS: Record<number, string> = {
  1: '西非/大西洋',
  2: '印度洋西部',
  3: '印度洋东部',
  4: '海洋大陆（印尼）',
  5: '海洋大陆（澳洲北）',
  6: '西太平洋',
  7: '太平洋中部',
  8: '东太平洋/南美'
}

/** 8相位角度 */
const PHASE_ANGLES = [22.5, 67.5, 112.5, 157.5, 202.5, 247.5, 292.5, 337.5]
const PHASE_LABELS = ['1', '2', '3', '4', '5', '6', '7', '8']

/** 相位分区扇形线方向向量 */
const SECTOR_LINES: [number, number][] = [
  [0, 0],
  [0.707, 0.707],
  [1, 0],
  [0.707, -0.707],
  [0, -1],
  [-0.707, -0.707],
  [-1, 0],
  [-0.707, 0.707]
]

export function useMjoPhaseData(data: () => ClimateData) {
  const hasData = computed(() => (data()?.mjoRmm?.length ?? 0) > 0)

  const latestAmplitude = computed(() => {
    const points = data()?.mjoRmm ?? []
    if (points.length === 0) return null
    const sorted = [...points].sort((a, b) => a.date.localeCompare(b.date))
    return sorted[sorted.length - 1]?.amplitude ?? null
  })

  const latestPhase = computed(() => {
    const points = data()?.mjoRmm ?? []
    if (points.length === 0) return null
    const sorted = [...points].sort((a, b) => a.date.localeCompare(b.date))
    return sorted[sorted.length - 1]?.phase ?? null
  })

  /** 构建 ECharts option */
  function buildOption(): EChartsCoreOption {
    const points = data()?.mjoRmm ?? []
    if (points.length === 0) return {}

    const sorted = [...points].sort((a, b) => a.date.localeCompare(b.date))
    const lastDate = sorted[sorted.length - 1]?.date ?? ''
    const ninetyDaysAgo = new Date(lastDate)
    ninetyDaysAgo.setDate(ninetyDaysAgo.getDate() - 90)
    const cutoff = ninetyDaysAgo.toISOString().split('T')[0]
    const recent90d = sorted.filter((p) => p.date >= cutoff)

    // 散点数据 + 颜色渐变
    const scatterData = recent90d.map((p, i) => ({
      value: [p.rmm1, p.rmm2],
      date: p.date,
      phase: p.phase,
      amplitude: p.amplitude,
      itemStyle: {
        color: `rgba(147, 51, 234, ${0.2 + (i / recent90d.length) * 0.6})`
      }
    }))

    // 当前点高亮
    const latest = recent90d.length > 0 ? recent90d[recent90d.length - 1] : null
    const highlightData = latest
      ? [
          {
            value: [latest.rmm1, latest.rmm2],
            date: latest.date,
            phase: latest.phase,
            amplitude: latest.amplitude
          }
        ]
      : []

    // 单位圆
    const circlePoints: number[][] = []
    for (let i = 0; i <= 360; i += 5) {
      const rad = (i * Math.PI) / 180
      circlePoints.push([Math.cos(rad), Math.sin(rad)])
    }

    return {
      toolbox: {
        right: 10,
        top: 0,
        feature: {
          saveAsImage: { title: '保存图片', pixelRatio: 2 },
          dataView: { title: '数据视图', readOnly: true, lang: ['数据视图', '关闭', '刷新'] }
        }
      },
      grid: { left: 40, right: 40, top: 30, bottom: 40 },
      xAxis: {
        type: 'value',
        name: 'RMM1 指数',
        nameLocation: 'middle',
        nameGap: 25,
        min: -3.5,
        max: 3.5,
        axisLine: { lineStyle: { color: '#666' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: 'RMM2 指数',
        nameLocation: 'middle',
        nameGap: 35,
        min: -3.5,
        max: 3.5,
        axisLine: { lineStyle: { color: '#666' } },
        splitLine: { show: false }
      },
      tooltip: {
        trigger: 'item',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (p: any) => {
          const d = p.data
          const phaseDesc = d.phase && MJO_PHASE_LABELS[d.phase] ? MJO_PHASE_LABELS[d.phase] : '—'
          return `日期: ${d.date}<br/>RMM1: ${d.value?.[0]?.toFixed(2)}<br/>RMM2: ${d.value?.[1]?.toFixed(2)}<br/>相位: ${d.phase || '—'} (${phaseDesc})<br/>振幅: ${d.amplitude?.toFixed(2) || '—'}`
        }
      },
      series: [
        // 单位圆
        {
          type: 'line',
          data: [circlePoints],
          lineStyle: { color: 'rgba(255,255,255,0.15)', width: 1, type: 'dashed' },
          symbol: 'none',
          silent: true,
          z: 1
        },
        // 8条分区线
        ...SECTOR_LINES.map(([x, y]) => ({
          type: 'line' as const,
          data: [
            [0, 0],
            [x * 3.5, y * 3.5]
          ],
          lineStyle: { color: 'rgba(255,255,255,0.08)', width: 1 },
          symbol: 'none',
          silent: true,
          z: 1
        })),
        // 分区标签
        {
          type: 'scatter',
          data: PHASE_ANGLES.map((angle, i) => {
            const rad = (angle * Math.PI) / 180
            return { value: [Math.cos(rad) * 2.8, Math.sin(rad) * 2.8], label: PHASE_LABELS[i] }
          }),
          symbolSize: 0,

          label: {
            show: true,
            formatter: (p: { data: { label: string } }) => p.data.label,
            color: 'rgba(255,255,255,0.3)',
            fontSize: 11
          },
          silent: true,
          z: 1
        },
        // 90天轨迹散点
        {
          type: 'scatter',
          data: scatterData,
          symbolSize: 6,
          z: 2,
          emphasis: {
            scale: 2,
            itemStyle: { borderColor: getCssVar('--art-gray-900') || '#fff', borderWidth: 2 }
          }
        },
        // 当前点高亮
        {
          type: 'scatter',
          data: highlightData,
          symbolSize: 14,
          itemStyle: {
            color: '#c084fc',
            borderColor: getCssVar('--art-gray-900') || '#fff',
            borderWidth: 2
          },
          z: 3,
          emphasis: {
            scale: 2.5,
            itemStyle: { borderColor: getCssVar('--art-gray-900') || '#fff', borderWidth: 3 }
          }
        }
      ]
    }
  }

  /** 下载 CSV */
  function downloadCsv() {
    const points = data()?.mjoRmm ?? []
    if (points.length === 0) return
    const sorted = [...points].sort((a, b) => a.date.localeCompare(b.date))
    const headers = ['date', 'rmm1', 'rmm2', 'phase', 'amplitude']
    const rows = sorted.map((p) => [
      p.date,
      p.rmm1.toFixed(3),
      p.rmm2.toFixed(3),
      String(p.phase),
      p.amplitude.toFixed(3)
    ])
    const csv = [headers.join(','), ...rows.map((r) => r.join(','))].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `MJO_RMM_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  /** 深拷贝 option */
  function cloneOption(opt: EChartsCoreOption): EChartsCoreOption {
    if (!opt || typeof opt !== 'object') return opt
    try {
      return JSON.parse(JSON.stringify(opt)) as EChartsCoreOption
    } catch {
      return opt
    }
  }

  return {
    hasData,
    latestAmplitude,
    latestPhase,
    MJO_PHASE_LABELS,
    buildOption,
    downloadCsv,
    cloneOption
  }
}
