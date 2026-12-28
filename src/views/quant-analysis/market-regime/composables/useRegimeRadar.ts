/**
 * useRegimeRadar
 * 负责雷达图的状态与渲染：
 * - radarChartRef / radarData / radarIsFallback
 * - buildRadarFromRegime
 * - renderRadarChart / disposeRadarChart
 * - 依赖 useSettingStore 获取 isDark 主题
 */

import { ref, onUnmounted } from 'vue'
import { useSettingStore } from '@/store/modules/setting'
import { echarts } from '@/plugins/echarts'
import type { EChartsType } from '@/plugins/echarts'
import { primaryColor, withAlpha } from '@/utils/ui/runtime-theme'

export function useRegimeRadar() {
  const settingStore = useSettingStore()

  const radarChartRef = ref<HTMLElement | null>(null)
  const radarData = ref<Record<string, number> | null>(null)
  const radarIsFallback = ref(false)
  let radarChart: EChartsType | null = null

  /** 从 regime 数据中提取多维度评分 */
  function buildRadarFromRegime(regime: Record<string, unknown>): Record<string, number> {
    const indicators = [
      'trend_strength',
      'volatility',
      'momentum',
      'volume_profile',
      'mean_reversion'
    ]
    const data: Record<string, number> = {}
    for (const key of indicators) {
      const val = regime[key]
      if (typeof val === 'number') {
        data[key] = Math.min(1, Math.max(0, val))
      }
    }
    // 如果字段不足，补充默认值
    if (Object.keys(data).length < 3) {
      radarIsFallback.value = true
      data['trend_strength'] =
        typeof regime.trend_strength === 'number' ? (regime.trend_strength as number) : 0.5
      data['volatility'] =
        typeof regime.volatility === 'number' ? Math.min(1, (regime.volatility as number) * 5) : 0.5
      data['momentum'] = data['momentum'] || 0.5
      data['volume_profile'] = data['volume_profile'] || 0.5
      data['mean_reversion'] = data['mean_reversion'] || 0.5
    } else {
      radarIsFallback.value = false
    }
    return data
  }

  /** 渲染雷达图 */
  function renderRadarChart() {
    if (!radarChartRef.value || !radarData.value) return
    if (!radarChart) {
      radarChart = echarts.init(radarChartRef.value)
    }
    const indicatorLabels: Record<string, string> = {
      trend_strength: '趋势强度',
      volatility: '波动率',
      momentum: '动量',
      volume_profile: '成交量',
      mean_reversion: '均值回归'
    }
    const keys = Object.keys(radarData.value)
    const isDark = settingStore.isDark
    radarChart.setOption(
      {
        radar: {
          indicator: keys.map((k) => ({ name: indicatorLabels[k] || k, max: 1 })),
          shape: 'polygon',
          splitNumber: 4,
          axisName: { color: isDark ? '#94a3b8' : '#475569', fontSize: 12 },
          splitArea: {
            areaStyle: {
              color: isDark
                ? ['rgba(255,255,255,0.02)', 'rgba(255,255,255,0.05)']
                : ['rgba(0,0,0,0.02)', 'rgba(0,0,0,0.05)']
            }
          }
        },
        series: [
          {
            type: 'radar',
            data: [
              {
                value: keys.map((k) => radarData.value![k]),
                name: '评分',
                areaStyle: { color: withAlpha(primaryColor(), 0.2) },
                lineStyle: { color: primaryColor() },
                itemStyle: { color: primaryColor() }
              }
            ]
          }
        ]
      },
      true
    )
  }

  /** 销毁雷达图实例 */
  function disposeRadarChart() {
    if (radarChart) {
      radarChart.dispose()
      radarChart = null
    }
  }

  onUnmounted(() => {
    disposeRadarChart()
  })

  return {
    radarChartRef,
    radarData,
    radarIsFallback,
    buildRadarFromRegime,
    renderRadarChart,
    disposeRadarChart
  }
}
