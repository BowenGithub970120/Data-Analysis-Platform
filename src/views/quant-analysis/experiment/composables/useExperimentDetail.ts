/**
 * useExperimentDetail — 详情 Drawer + 收益曲线图表 + 评分雷达图
 * 从 index.vue 拆出的 composable
 */

import { ref, nextTick, onBeforeUnmount, watch } from 'vue'
import { useQuantExperimentStore } from '@/store/modules/quant-experiment'
import { echarts, type LineSeriesOption } from '@/plugins/echarts'
import type { Experiment, ExperimentResult, EquityCurvePoint } from '../types'
import { primaryColor, withAlpha } from '@/utils/ui/runtime-theme'

export function useExperimentDetail() {
  const store = useQuantExperimentStore()

  const detailDrawerVisible = ref(false)
  const detailData = ref<Experiment | null>(null)
  const equityChartRef = ref<HTMLElement | null>(null)
  let equityChartInstance: ReturnType<typeof echarts.init> | null = null

  async function viewDetail(row: Experiment) {
    try {
      const detail = (await store.fetchExperiment(row.id)) as Experiment | null
      detailData.value = detail ?? row
    } catch (error: unknown) {
      console.error('[useExperimentDetail->detail] error:', error)
      detailData.value = row
    }
    detailDrawerVisible.value = true
  }

  /** 收益曲线是否可用 */
  function hasEquityCurve(data: Experiment | null): boolean {
    if (!data) return false
    const curve = data.equity_curve
    return Array.isArray(curve) && curve.length > 0
  }

  /** 渲染收益曲线 ECharts 图 */
  function renderEquityCurve(curve: EquityCurvePoint[]) {
    nextTick(() => {
      if (!equityChartRef.value) return
      // 销毁旧实例
      if (equityChartInstance) {
        equityChartInstance.dispose()
        equityChartInstance = null
      }
      equityChartInstance = echarts.init(equityChartRef.value)

      const dates = curve.map((p) => p.date)
      const equities = curve.map((p) => p.equity)
      const benchmarks = curve.map((p) => p.benchmark)

      const series: LineSeriesOption[] = [
        {
          name: '策略收益',
          type: 'line',
          data: equities,
          smooth: true,
          lineStyle: { width: 2 },
          itemStyle: { color: primaryColor() },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: withAlpha(primaryColor(), 0.25) },
              { offset: 1, color: withAlpha(primaryColor(), 0.02) }
            ])
          }
        }
      ]

      // 如果有基准曲线，加一条
      if (benchmarks.some((v) => v != null)) {
        series.push({
          name: '基准',
          type: 'line' as const,
          data: benchmarks,
          smooth: true,
          lineStyle: { width: 1.5, type: 'dashed' as const },
          itemStyle: { color: '#E6A23C' }
        })
      }

      equityChartInstance.setOption({
        tooltip: {
          trigger: 'axis',
          formatter(params: unknown) {
            const arr = Array.isArray(params) ? params : [params]
            const param = arr[0] as { name?: string; seriesName?: string; value?: number }
            let html = `<div style="font-size:12px">${param?.name ?? ''}</div>`
            for (const p of arr) {
              const item = p as { seriesName?: string; value?: number; marker?: string }
              html += `<div>${item.marker ?? ''} ${item.seriesName ?? ''}: ${(item.value ?? 0).toFixed(4)}</div>`
            }
            return html
          }
        },
        legend: {
          data: benchmarks.some((v) => v != null) ? ['策略收益', '基准'] : ['策略收益'],
          bottom: 0,
          textStyle: { fontSize: 11 }
        },
        grid: {
          left: 50,
          right: 16,
          top: 16,
          bottom: 36
        },
        xAxis: {
          type: 'category',
          data: dates,
          axisLabel: {
            fontSize: 10,
            formatter(val: string) {
              // 日期太长只显示月-日
              return val.length > 10 ? val.slice(5, 10) : val
            }
          },
          boundaryGap: false
        },
        yAxis: {
          type: 'value',
          axisLabel: { fontSize: 10 },
          splitLine: { lineStyle: { type: 'dashed' } }
        },
        series
      })
    })
  }

  // ── 评分雷达图 ──────────────────────────────────────────────
  const scoreRadarRef = ref<HTMLElement | null>(null)
  let scoreRadarInstance: ReturnType<typeof echarts.init> | null = null

  /** 判断是否有评分指标数据（取第一个 result 的 total_return/sharpe_ratio/max_drawdown/score） */
  function hasScoreMetrics(data: Experiment | null): boolean {
    if (!data) return false
    const results = data.results
    if (!Array.isArray(results) || results.length === 0) return false
    const r = results[0] as ExperimentResult
    return (
      typeof r.total_return === 'number' ||
      typeof r.sharpe_ratio === 'number' ||
      typeof r.max_drawdown === 'number' ||
      typeof r.score === 'number'
    )
  }

  /** 归一化指标值到 0~100 区间（雷达图需要统一量纲） */
  function normalizeMetric(key: string, value: number): number {
    switch (key) {
      case 'total_return':
        return Math.max(0, Math.min(100, (value + 1) * 50)) // -100%~+100% → 0~100
      case 'sharpe_ratio':
        return Math.max(0, Math.min(100, (value + 2) * 25)) // -2~+2 → 0~100
      case 'max_drawdown':
        return Math.max(0, Math.min(100, (1 - Math.abs(value)) * 100)) // 回撤越小分越高
      case 'score':
        return Math.max(0, Math.min(100, value)) // 假设 score 已是 0~100
      default:
        return Math.max(0, Math.min(100, value))
    }
  }

  /** 渲染评分雷达图 */
  function renderScoreRadar(data: Experiment) {
    nextTick(() => {
      if (!scoreRadarRef.value) return
      if (scoreRadarInstance) {
        scoreRadarInstance.dispose()
        scoreRadarInstance = null
      }
      scoreRadarInstance = echarts.init(scoreRadarRef.value)

      const results = data.results!
      const indicators = [
        { name: '总收益', max: 100 },
        { name: '夏普比率', max: 100 },
        { name: '回撤控制', max: 100 },
        { name: '综合评分', max: 100 }
      ]

      // 取前 5 个 result 做对比
      const seriesData = results.slice(0, 5).map((r) => ({
        value: [
          normalizeMetric('total_return', r.total_return),
          normalizeMetric('sharpe_ratio', r.sharpe_ratio),
          normalizeMetric('max_drawdown', r.max_drawdown),
          normalizeMetric('score', r.score)
        ],
        name: r.strategy_name || r.strategy_id.slice(0, 8)
      }))

      scoreRadarInstance.setOption({
        tooltip: {
          trigger: 'item'
        },
        legend: {
          data: seriesData.map((s) => s.name),
          bottom: 0,
          textStyle: { fontSize: 11 }
        },
        radar: {
          indicator: indicators,
          radius: '60%',
          splitNumber: 4,
          axisName: { fontSize: 11, color: 'var(--quant-text-muted, #64748b)' },
          splitArea: {
            areaStyle: { color: [withAlpha(primaryColor(), 0.02), withAlpha(primaryColor(), 0.05)] }
          }
        },
        series: [
          {
            type: 'radar',
            data: seriesData,
            lineStyle: { width: 1.5 },
            areaStyle: { opacity: 0.15 }
          }
        ]
      })
    })
  }

  /** 当 detailData 变化且 Drawer 打开时渲染图表 */
  watch(
    () => [detailData.value, detailDrawerVisible.value] as const,
    ([data, visible]) => {
      if (visible && data) {
        if (hasEquityCurve(data)) {
          renderEquityCurve(data.equity_curve!)
        }
        if (hasScoreMetrics(data)) {
          renderScoreRadar(data)
        }
      }
    }
  )

  /** Drawer 关闭时清理 */
  watch(detailDrawerVisible, (visible) => {
    if (!visible) {
      if (equityChartInstance) {
        equityChartInstance.dispose()
        equityChartInstance = null
      }
      if (scoreRadarInstance) {
        scoreRadarInstance.dispose()
        scoreRadarInstance = null
      }
    }
  })

  onBeforeUnmount(() => {
    if (equityChartInstance) {
      equityChartInstance.dispose()
      equityChartInstance = null
    }
    if (scoreRadarInstance) {
      scoreRadarInstance.dispose()
      scoreRadarInstance = null
    }
  })

  function formatJson(data: unknown): string {
    if (!data) return '-'
    try {
      return JSON.stringify(data, null, 2)
    } catch (error: unknown) {
      console.error('[useExperimentDetail->formatJson] error:', error)
      return String(data)
    }
  }

  return {
    detailDrawerVisible,
    detailData,
    equityChartRef,
    scoreRadarRef,
    viewDetail,
    hasEquityCurve,
    hasScoreMetrics,
    formatJson
  }
}
