<!--
  TrendChart — 海运运价趋势折线图

  多系列折线图，X 轴日期，Y 轴指数值/美元。
  使用项目共享 EChartsWrapper 组件渲染，支持 legend 切换、toolbox 区域缩放/还原/导出。
-->
<template>
  <div class="shipping-trend-chart art-card">
    <div class="trend-chart__header">
      <h3 class="trend-chart__title">运价趋势</h3>
      <span v-if="unitLabel" class="trend-chart__unit">单位：{{ unitLabel }}</span>
    </div>

    <!-- 加载态 -->
    <div v-if="loading" class="trend-chart__body">
      <el-skeleton :rows="4" animated />
    </div>

    <!-- 空态 -->
    <div v-else-if="!series.length" class="trend-chart__body">
      <EmptyState title="暂无趋势数据" description="请先选择航线并查询" />
    </div>

    <!-- 图表 -->
    <EChartsWrapper v-else :option="chartOption" height="400px" />
  </div>
</template>

<script setup lang="ts">
  /**
   * TrendChart — 海运运价趋势折线图
   *
   * 将 prices 按 route_code 分组为多系列折线图。
   * 使用项目共享 EChartsWrapper（懒加载 + ResizeObserver + fingerprint 去重）。
   */
  import { computed } from 'vue'
  import EChartsWrapper from '@/views/market-analysis/_shared/EChartsWrapper.vue'
  import EmptyState from '@/views/market-analysis/_shared/EmptyState.vue'
  import type { EChartsCoreOption } from '@/plugins/echarts'
  import type { ShippingPrice, ShippingRoute } from '@/types/shipping'

  defineOptions({ name: 'ShippingTrendChart' })

  const props = defineProps<{
    /** 运价历史数据 */
    prices: ShippingPrice[]
    /** 航线列表（用于显示名称映射） */
    routes: ShippingRoute[]
    /** 加载状态 */
    loading?: boolean
  }>()

  /** 按 route_code 分组后的系列数据 */
  const series = computed(() => {
    const grouped = new Map<string, ShippingPrice[]>()
    for (const p of props.prices) {
      const key = p.routeCode
      if (!grouped.has(key)) grouped.set(key, [])
      grouped.get(key)!.push(p)
    }

    // 转为 ECharts series 格式
    const result: Array<{
      routeCode: string
      routeName: string
      unit: string
      data: [string, number][]
    }> = []

    for (const [code, items] of grouped) {
      // 按日期排序
      items.sort((a, b) => a.priceDate.localeCompare(b.priceDate))
      result.push({
        routeCode: code,
        routeName: items[0]?.routeName || code,
        unit: items[0]?.unit || '',
        data: items.map((item) => [item.priceDate, item.indexValue])
      })
    }

    return result
  })

  /** Y 轴单位标签 */
  const unitLabel = computed(() => {
    if (!series.value.length) return ''
    return series.value[0]?.unit || ''
  })

  /** 折线图调色板（使用项目设计令牌颜色） */
  const COLOR_PALETTE = [
    '#5b8def', // 蓝
    '#22c55e', // 绿
    '#f59e0b', // 琥珀
    '#ef4444', // 红
    '#8b5cf6', // 紫
    '#06b6d4', // 青
    '#f97316', // 橙
    '#ec4899', // 粉
    '#64748b', // 灰
    '#10b981' // 翠绿
  ]

  /** ECharts 配置 */
  const chartOption = computed<EChartsCoreOption>(() => {
    const allDates = new Set<string>()
    for (const s of series.value) {
      for (const [date] of s.data) {
        allDates.add(date)
      }
    }
    const sortedDates = Array.from(allDates).sort()

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--default-border, #ebeef5)',
        textStyle: {
          fontSize: 12,
          color: 'var(--text-primary, #303133)'
        },
        formatter: (params: any) => {
          if (!Array.isArray(params) || !params.length) return ''
          const date = params[0].axisValueLabel || params[0].name || ''
          let html = `<div style="font-weight:600;margin-bottom:4px">${date}</div>`
          for (const item of params) {
            html += `<div style="display:flex;align-items:center;gap:6px;margin:2px 0">
            <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${item.color}"></span>
            <span>${item.seriesName}</span>
            <span style="font-weight:600;margin-left:auto">${item.value?.[1]?.toLocaleString?.() ?? item.value}</span>
          </div>`
          }
          return html
        }
      },
      legend: {
        type: 'scroll',
        bottom: 0,
        textStyle: {
          fontSize: 11,
          color: 'var(--text-secondary, #606266)'
        }
      },
      grid: {
        left: 50,
        right: 30,
        top: 20,
        bottom: 40
      },
      xAxis: {
        type: 'category',
        data: sortedDates,
        axisLine: { lineStyle: { color: 'var(--default-border, #ebeef5)' } },
        axisTick: { show: false },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-muted, #909399)',
          formatter: (value: string) => {
            // 只显示月-日，避免过长
            if (!value) return ''
            const parts = value.split('-')
            if (parts.length >= 3) return `${parts[1]}/${parts[2]}`
            return value
          }
        }
      },
      yAxis: {
        type: 'value',
        name: unitLabel.value || undefined,
        nameTextStyle: {
          fontSize: 11,
          color: 'var(--text-muted, #909399)'
        },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-muted, #909399)',
          formatter: (value: number) => {
            if (Math.abs(value) >= 10000) return (value / 1000).toFixed(0) + 'K'
            return value.toLocaleString('en-US', { maximumFractionDigits: 0 })
          }
        },
        splitLine: {
          lineStyle: {
            color: 'var(--default-border, #ebeef5)',
            type: 'dashed'
          }
        }
      },
      toolbox: {
        feature: {
          dataZoom: { yAxisIndex: 'none', title: { zoom: '区域缩放', back: '还原' } },
          restore: { title: '还原' },
          saveAsImage: { title: '导出图片', pixelRatio: 2 }
        },
        right: 10,
        top: 0,
        iconStyle: { borderColor: 'var(--text-muted, #909399)' }
      },
      dataZoom: [
        {
          type: 'inside',
          start: 0,
          end: 100
        },
        {
          type: 'slider',
          start: 0,
          end: 100,
          height: 20,
          bottom: 30
        }
      ],
      series: series.value.map((s, idx) => ({
        name: s.routeName,
        type: 'line',
        data: s.data,
        smooth: true,
        symbol: 'circle',
        symbolSize: 4,
        lineStyle: {
          width: 2,
          color: COLOR_PALETTE[idx % COLOR_PALETTE.length]
        },
        itemStyle: {
          color: COLOR_PALETTE[idx % COLOR_PALETTE.length]
        },
        emphasis: {
          focus: 'series'
        }
      }))
    }
  })
</script>

<style scoped lang="scss">
  .shipping-trend-chart {
    padding: 16px;
  }

  .trend-chart__header {
    display: flex;
    gap: 10px;
    align-items: baseline;
    margin-bottom: 12px;
  }

  .trend-chart__title {
    margin: 0;
    font-size: 15px;
    font-weight: 600;
    color: var(--text-primary, #303133);
  }

  .trend-chart__unit {
    font-size: 12px;
    color: var(--text-muted, #909399);
  }

  .trend-chart__body {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 360px;
    padding: 24px;
  }
</style>
