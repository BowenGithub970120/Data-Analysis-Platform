/**
 * 库存分析图表统一配置
 * 提供与仪表盘一致的图表风格
 */

import { echarts, type EChartsCoreOption } from '@/plugins/echarts'
import { useSettingStore } from '@/store/modules/setting'

/**
 * 获取统一的图表配置
 */
export function useInventoryChart() {
  const settingStore = useSettingStore()

  /**
   * 获取主题色
   */
  const getPrimaryColor = () => settingStore.systemThemeColor

  /**
   * 获取圆角值
   */
  const getBorderRadius = () => Number(settingStore.customRadius) * 4

  /**
   * 获取统一的 grid 配置
   */
  const getGridConfig = (options?: {
    left?: number
    right?: number
    top?: number
    bottom?: number
    containLabel?: boolean
  }) => ({
    left: options?.left ?? 50,
    right: options?.right ?? 30,
    top: options?.top ?? 40,
    bottom: options?.bottom ?? 80,
    containLabel: options?.containLabel ?? true
  })

  /**
   * 获取统一的 dataZoom 配置
   */
  const getDataZoomConfig = (xAxisIndex: number = 0) => {
    const primaryColor = getPrimaryColor()
    const borderRadius = getBorderRadius()

    return [
      {
        type: 'inside' as const,
        xAxisIndex,
        start: 0,
        end: 100
      },
      {
        type: 'slider' as const,
        xAxisIndex,
        start: 0,
        end: 100,
        height: 24,
        bottom: 10,
        borderColor: 'transparent',
        fillerColor: `${primaryColor}33`,
        handleStyle: {
          color: primaryColor,
          borderRadius: borderRadius / 2
        },
        moveHandleSize: 8,
        textStyle: {
          fontSize: 12,
          color: 'inherit'
        }
      }
    ]
  }

  /**
   * 获取统一的垂直 dataZoom 配置
   */
  const getVerticalDataZoomConfig = (yAxisIndex: number = 0) => {
    const primaryColor = getPrimaryColor()

    return [
      {
        type: 'inside' as const,
        yAxisIndex,
        start: 0,
        end: 100,
        zoomOnMouseWheel: false,
        moveOnMouseWheel: true
      },
      {
        type: 'slider' as const,
        yAxisIndex,
        orient: 'vertical' as const,
        start: 0,
        end: 100,
        left: 16,
        top: 50,
        bottom: 90,
        width: 28,
        borderColor: 'transparent',
        fillerColor: `${primaryColor}40`,
        handleStyle: {
          color: primaryColor
        },
        moveHandleSize: 14,
        textStyle: {
          fontSize: 11
        },
        dataBackground: {
          lineStyle: { opacity: 0.3 },
          areaStyle: { opacity: 0.1 }
        }
      }
    ]
  }

  /**
   * 获取统一的 tooltip 配置
   */
  const getTooltipConfig = () => ({
    trigger: 'axis' as const,
    backgroundColor: 'rgba(255, 255, 255, 0.95)',
    borderColor: '#e4e7ed',
    borderWidth: 1,
    textStyle: {
      color: '#606266'
    },
    padding: 12
  })

  /**
   * 获取统一的折线图配置
   */
  const getLineSeriesConfig = (options: {
    name?: string
    data: number[]
    color?: string
    smooth?: boolean
    showArea?: boolean
  }) => {
    const color = options.color || getPrimaryColor()
    const borderRadius = getBorderRadius()

    return {
      name: options.name,
      type: 'line' as const,
      data: options.data,
      smooth: options.smooth ?? true,
      itemStyle: { color },
      lineStyle: { width: 2, color },
      areaStyle: options.showArea
        ? {
            color: `${color}33`
          }
        : undefined,
      emphasis: {
        focus: 'series' as const,
        lineStyle: { width: 3 }
      }
    }
  }

  /**
   * 获取统一的柱状图配置
   */
  const getBarSeriesConfig = (options: {
    name?: string
    data: number[]
    color?: string
    stack?: string
    barWidth?: string | number
  }) => {
    const color = options.color || getPrimaryColor()
    const borderRadius = getBorderRadius()

    return {
      name: options.name,
      type: 'bar' as const,
      data: options.data,
      stack: options.stack,
      barWidth: options.barWidth,
      itemStyle: {
        color,
        borderRadius: options.stack ? [0, borderRadius, borderRadius, 0] : borderRadius
      }
    }
  }

  /**
   * 获取统一的仪表盘配置
   */
  const getGaugeConfig = (value: number, max: number = 1) => {
    const primaryColor = getPrimaryColor()
    const borderRadius = getBorderRadius()

    return {
      series: [
        {
          type: 'gauge' as const,
          startAngle: 200,
          endAngle: -20,
          min: 0,
          max,
          splitNumber: 5,
          itemStyle: { color: primaryColor },
          progress: {
            show: true,
            width: 18,
            roundCap: true
          },
          pointer: { show: false },
          axisLine: {
            lineStyle: {
              width: 18,
              borderRadius
            }
          },
          axisTick: { show: false },
          splitLine: { show: false },
          axisLabel: { show: false },
          detail: { show: false },
          data: [{ value }]
        }
      ]
    }
  }

  /**
   * 获取颜色数组
   */
  const getColorArray = () => {
    const primaryColor = getPrimaryColor()
    return [primaryColor, '#5AD8A6', '#5D7092', '#F6BD16', '#E86452']
  }

  return {
    getPrimaryColor,
    getBorderRadius,
    getGridConfig,
    getDataZoomConfig,
    getVerticalDataZoomConfig,
    getTooltipConfig,
    getLineSeriesConfig,
    getBarSeriesConfig,
    getGaugeConfig,
    getColorArray
  }
}
