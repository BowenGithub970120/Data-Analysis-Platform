<script setup lang="ts">
  /**
   * OecdMeatConsumptionChart — OECD-FAO 牛肉人均消费量折线图
   *
   * 展示 10 个主要国家的人均牛肉消费量（含历史+预测数据）。
   * 历史年份为实线，预测年份为虚线。
   *
   * 用法：
   *   <OecdMeatConsumptionChart
   *     :data="oecdData"
   *     :loading="loading"
   *   />
   */
  import { computed, ref, watch, onMounted, onUnmounted, nextTick } from 'vue'
  import * as echarts from 'echarts/core'
  import { LineChart } from 'echarts/charts'
  import {
    TitleComponent,
    TooltipComponent,
    LegendComponent,
    GridComponent
  } from 'echarts/components'
  import type { EChartsCoreOption } from 'echarts/core'
  import type { OecdMeatConsumptionRecord } from '@/types/cattle-global'

  echarts.use([
    LineChart,
    TitleComponent,
    TooltipComponent,
    LegendComponent,
    GridComponent,
    CanvasRenderer
  ])

  defineOptions({ name: 'OecdMeatConsumptionChart' })

  // ── 国家配色（使用项目设计令牌风格，不硬编码色值） ──
  const COUNTRY_COLORS: Record<string, string> = {
    USA: '#5470c6',
    BRA: '#91cc75',
    ARG: '#fac858',
    URY: '#ee6666',
    AUS: '#73c0de',
    CAN: '#3ba272',
    EU: '#fc8452',
    GBR: '#9a60b4',
    NZL: '#ea7ccc',
    CHN: '#c1232b'
  }

  const props = defineProps<{
    data: OecdMeatConsumptionRecord[] | null
    loading?: boolean
  }>()

  const chartContainer = ref<HTMLDivElement | null>(null)
  let chartInstance: echarts.ECharts | null = null
  const chartWidth = ref<number>(0)

  // ── 响应式宽度监听 ──
  let resizeObserver: ResizeObserver | null = null

  function initResizeObserver() {
    if (!chartContainer.value) return
    resizeObserver = new ResizeObserver((entries) => {
      for (const entry of entries) {
        chartWidth.value = entry.contentRect.width
      }
    })
    resizeObserver.observe(chartContainer.value)
  }

  onMounted(() => {
    nextTick(() => {
      initResizeObserver()
      if (chartContainer.value) {
        chartInstance = echarts.init(chartContainer.value)
        if (props.data) {
          chartInstance.setOption(buildOption(props.data))
        }
      }
    })
  })

  onUnmounted(() => {
    resizeObserver?.disconnect()
    chartInstance?.dispose()
    chartInstance = null
  })

  // ── 监听数据和宽度变化 ──
  watch(
    () => [props.data, chartWidth.value] as const,
    ([newData]) => {
      if (!chartInstance || !newData || newData.length === 0) return
      chartInstance.setOption(buildOption(newData), true)
    },
    { deep: false }
  )

  // ── 构建 ECharts 配置 ──
  function buildOption(records: OecdMeatConsumptionRecord[]): EChartsCoreOption {
    // 按国家分组
    const countryMap = new Map<string, OecdMeatConsumptionRecord[]>()
    for (const rec of records) {
      if (!countryMap.has(rec.country_code)) {
        countryMap.set(rec.country_code, [])
      }
      countryMap.get(rec.country_code)!.push(rec)
    }

    // 收集所有年份
    const allYears = [...new Set(records.map((r) => r.year))].sort((a, b) => a - b)

    // 找出预测起始年份
    const forecastStartYear =
      records
        .filter((r) => r.is_forecast)
        .map((r) => r.year)
        .sort((a, b) => a - b)[0] ?? Infinity

    // 构建 series
    const series: echarts.SeriesOption[] = []
    for (const [code, countryRecords] of countryMap) {
      // 按年份排序
      countryRecords.sort((a, b) => a.year - b.year)

      // 分离历史和预测
      const historical = countryRecords.filter((r) => !r.is_forecast)
      const forecast = countryRecords.filter((r) => r.is_forecast)

      const color = COUNTRY_COLORS[code] ?? '#999'

      // 历史数据（实线）
      if (historical.length > 0) {
        series.push({
          name: code,
          type: 'line',
          data: historical.map((r) => [r.year, r.value]),
          smooth: true,
          symbol: 'circle',
          symbolSize: 4,
          lineStyle: { color, width: 2, type: 'solid' as const },
          itemStyle: { color },
          // 只在图例中显示一次
          ...(forecast.length > 0 ? {} : {})
        })
      }

      // 预测数据（虚线）
      if (forecast.length > 0) {
        // 连接点：最后一条历史数据
        const connectPoint = historical.length > 0 ? historical[historical.length - 1] : null
        const forecastData: [number, number][] = []
        if (connectPoint) {
          forecastData.push([connectPoint.year, connectPoint.value])
        }
        forecastData.push(...forecast.map((r) => [r.year, r.value] as [number, number]))

        series.push({
          name: code,
          type: 'line',
          data: forecastData,
          smooth: true,
          symbol: 'diamond',
          symbolSize: 4,
          lineStyle: { color, width: 2, type: 'dashed' as const },
          itemStyle: { color },
          connectNulls: true
        })
      }
    }

    return {
      title: {
        text: 'OECD-FAO 牛肉人均消费量（含预测）',
        left: 'center',
        top: 8,
        textStyle: {
          fontSize: 15,
          fontWeight: 600,
          color: 'var(--text-primary, #e0e0e0)'
        }
      },
      tooltip: {
        trigger: 'axis',
        formatter: (params: any) => {
          if (!Array.isArray(params)) return ''
          const year = params[0]?.axisValue ?? ''
          let html = `<div style="font-weight:600;margin-bottom:4px">${year}</div>`
          for (const p of params) {
            const isFc = p.seriesName && forecastStartYear && parseInt(year) >= forecastStartYear
            html += `<div style="display:flex;align-items:center;gap:6px">
            <span style="width:10px;height:10px;border-radius:50%;background:${p.color};display:inline-block"></span>
            <span>${p.seriesName}: <b>${p.value[1]?.toFixed(2)} kg/人</b>${isFc ? ' <i>(预测)</i>' : ''}</span>
          </div>`
          }
          return html
        }
      },
      legend: {
        bottom: 4,
        type: 'scroll',
        textStyle: {
          fontSize: 11,
          color: 'var(--text-secondary, #aaa)'
        }
      },
      grid: {
        left: 48,
        right: 24,
        top: 48,
        bottom: 40
      },
      xAxis: {
        type: 'category',
        data: allYears.map(String),
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #aaa)',
          rotate: allYears.length > 25 ? 45 : 0
        },
        axisLine: {
          lineStyle: { color: 'var(--art-border, rgba(255,255,255,0.1))' }
        },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: 'kg/人',
        nameTextStyle: {
          fontSize: 11,
          color: 'var(--text-secondary, #aaa)'
        },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #aaa)'
        },
        axisLine: {
          lineStyle: { color: 'var(--art-border, rgba(255,255,255,0.1))' }
        },
        splitLine: {
          lineStyle: {
            color: 'var(--art-border, rgba(255,255,255,0.06))',
            type: 'dashed' as const
          }
        }
      },
      series
    }
  }

  // ── 空数据状态 ──
  const isEmpty = computed(() => !props.loading && (!props.data || props.data.length === 0))
</script>

<template>
  <div class="oecd-meat-chart">
    <!-- 加载状态 -->
    <div v-if="loading" class="oecd-meat-chart__loading">
      <div class="oecd-meat-chart__spinner" />
      <span>正在加载 OECD 牛肉消费数据...</span>
    </div>

    <!-- 空状态 -->
    <div v-else-if="isEmpty" class="oecd-meat-chart__empty">
      <svg
        width="40"
        height="40"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="1.5"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <line x1="18" y1="20" x2="18" y2="10" />
        <line x1="12" y1="20" x2="12" y2="4" />
        <line x1="6" y1="20" x2="6" y2="14" />
      </svg>
      <span>暂无 OECD 牛肉消费数据</span>
      <span class="oecd-meat-chart__empty-hint">请先通过爬虫控制台触发 OECD 数据采集</span>
    </div>

    <!-- 图表容器 -->
    <div v-show="!loading && !isEmpty" ref="chartContainer" class="oecd-meat-chart__container" />
  </div>
</template>

<style scoped lang="scss">
  .oecd-meat-chart {
    position: relative;
    width: 100%;
    min-height: 380px;
    background: var(--art-bg-panel, rgb(255 255 255 / 2%));
    border: 1px solid var(--art-border, rgb(255 255 255 / 6%));
    border-radius: var(--radius-lg, 8px);
    overflow: hidden;
  }

  .oecd-meat-chart__container {
    width: 100%;
    height: 420px;
  }

  /* ── 加载状态 ── */
  .oecd-meat-chart__loading {
    display: flex;
    flex-direction: column;
    gap: 10px;
    align-items: center;
    justify-content: center;
    height: 380px;
    font-size: 13px;
    color: var(--text-muted, #888);
  }

  .oecd-meat-chart__spinner {
    width: 28px;
    height: 28px;
    border: 3px solid var(--art-border, rgb(255 255 255 / 10%));
    border-top-color: var(--art-primary, #409eff);
    border-radius: 50%;
    animation: oecd-spin 0.8s linear infinite;
  }

  @keyframes oecd-spin {
    to {
      transform: rotate(360deg);
    }
  }

  /* ── 空状态 ── */
  .oecd-meat-chart__empty {
    display: flex;
    flex-direction: column;
    gap: 6px;
    align-items: center;
    justify-content: center;
    height: 380px;
    color: var(--text-muted, #888);
    font-size: 13px;

    svg {
      opacity: 0.4;
      margin-bottom: 4px;
    }
  }

  .oecd-meat-chart__empty-hint {
    font-size: 11px;
    opacity: 0.6;
  }
</style>
