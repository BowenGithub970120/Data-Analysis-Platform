<template>
  <div class="kpi-cards">
    <div
      v-for="(item, idx) in items"
      :key="idx"
      class="kpi-cards__item"
      :class="{
        'kpi-cards__item--up': item.trend === 'up',
        'kpi-cards__item--down': item.trend === 'down',
        'kpi-cards__item--flat': item.trend === 'flat'
      }"
    >
      <span class="kpi-cards__label">{{ item.label }}</span>
      <div class="kpi-cards__value-row">
        <span class="kpi-cards__value">{{ formatNum(item.value) }}</span>
        <span v-if="item.unit" class="kpi-cards__unit">{{ item.unit }}</span>
      </div>
      <div v-if="item.yoy !== null" class="kpi-cards__change">
        <span
          class="kpi-cards__change-value"
          :class="{
            'text-success': item.trend === 'up',
            'text-danger': item.trend === 'down',
            'text-muted': item.trend === 'flat'
          }"
        >
          <i v-if="item.trend === 'up'" class="ri:arrow-up-line" style="margin-right: 2px" />
          <i
            v-else-if="item.trend === 'down'"
            class="ri:arrow-down-line"
            style="margin-right: 2px"
          />
          <span v-else style="margin-right: 2px">→</span>
          {{ formatPercent(item.yoy) }}
        </span>
        <span v-if="item.yoyLabel" class="kpi-cards__change-label">{{ item.yoyLabel }}</span>
      </div>
      <!-- 迷你折线图（解决"卡片只显示单点"问题） -->
      <div v-if="item.sparkline && item.sparkline.length >= 2" class="kpi-cards__sparkline" :ref="el => (sparklineRefs[idx] = el as HTMLElement)" />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * KpiCards - KPI 指标卡片组
   *
   * ⚠️ 已废弃（2026-07-09）：用户拒绝单值卡片，要求直接用折线图展示后端数据。
   * 新实现见 `CountryKeyMetricTrend.vue`（折线图，按 series 聚合 KPI sparkline）。
   * 本组件仅保留向后兼容，新代码请使用 CountryKeyMetricTrend。
   *
   * 横向排列的 KPI 卡片，每张显示标签、数值、变化率、单位、迷你折线图。
   * 响应式网格：小屏 2 列，大屏 4-5 列。
   *
   * v1.1 新增：sparkline 迷你折线图（取自 KpiItem.sparkline）。
   * 解决"卡片只显示单点"问题——每张卡内置 ECharts mini chart 展示近 N 期趋势。
   */
  defineOptions({ name: 'KpiCards', deprecated: true })

  import { onMounted, onBeforeUnmount, ref, watch, nextTick } from 'vue'
  import type { KpiItem } from '@/types/cattle-global'
  import { formatNum, formatPercent } from '@/utils/cattle-global/formatters'
  import * as echarts from 'echarts/core'
  import { LineChart } from 'echarts/charts'
  import { GridComponent, TooltipComponent } from 'echarts/components'
  import { CanvasRenderer } from 'echarts/renderers'

  echarts.use([LineChart, GridComponent, TooltipComponent, CanvasRenderer])

  const props = defineProps<{
    /** KPI 数据项数组 */
    items: KpiItem[]
  }>()

  /** 卡片 sparkline 容器引用（按 idx 索引） */
  const sparklineRefs = ref<(HTMLElement | null)[]>([])
  const chartInstances: echarts.ECharts[] = []
  const currentItems = ref(props.items)

  function getCssVar(name: string, fallback: string): string {
    if (typeof document === 'undefined') return fallback
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  /** 渲染单张 sparkline */
  function renderSparkline(idx: number) {
    const el = sparklineRefs.value[idx]
    const item = currentItems.value[idx]
    if (!el || !item?.sparkline || item.sparkline.length < 2) {
      if (chartInstances[idx]) {
        chartInstances[idx].dispose()
        chartInstances[idx] = null as any
      }
      return
    }
    const data = item.sparkline
    const isUp = item.trend === 'up'
    const isDown = item.trend === 'down'
    const lineColor = isUp
      ? getCssVar('--art-success', '#67c23a')
      : isDown
        ? getCssVar('--art-error', '#f56c6c')
        : getCssVar('--art-primary', '#5B8DEF')

    if (chartInstances[idx]) chartInstances[idx].dispose()
    const inst = echarts.init(el, undefined, { renderer: 'canvas' })
    chartInstances[idx] = inst
    inst.setOption({
      grid: { top: 6, right: 8, bottom: 6, left: 8, containLabel: false },
      tooltip: {
        trigger: 'axis',
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          if (!p) return ''
          return `${p.axisValue}<br/>${p.marker} ${p.value != null ? formatNum(Number(p.value)) : '--'}`
        },
        confine: true
      },
      xAxis: {
        type: 'category',
        data: data.map((d) => d.date),
        show: false,
        boundaryGap: false
      },
      yAxis: {
        type: 'value',
        show: false,
        scale: true
      },
      series: [
        {
          type: 'line',
          data: data.map((d) => d.value),
          smooth: true,
          symbol: 'circle',
          symbolSize: 4,
          showSymbol: false,
          lineStyle: { width: 2, color: lineColor },
          itemStyle: { color: lineColor },
          areaStyle: {
            opacity: 0.18,
            color: lineColor
          }
        }
      ]
    })
  }

  /** 渲染所有 sparkline */
  function renderAll() {
    for (let i = 0; i < currentItems.value.length; i++) {
      renderSparkline(i)
    }
  }

  onMounted(async () => {
    currentItems.value = props.items
    await nextTick()
    renderAll()
  })

  onBeforeUnmount(() => {
    chartInstances.forEach((c) => c && c.dispose())
    chartInstances.length = 0
  })

  watch(
    () => props.items,
    async (val) => {
      currentItems.value = val
      await nextTick()
      renderAll()
    },
    { deep: true }
  )
</script>

<style scoped lang="scss">
  .kpi-cards {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 12px;

    @media (min-width: 768px) {
      grid-template-columns: repeat(4, 1fr);
    }

    @media (min-width: 1200px) {
      grid-template-columns: repeat(5, 1fr);
    }
  }

  .kpi-cards__item {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 14px 16px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
    transition: border-color 0.2s;

    &--up {
      border-left: 3px solid var(--art-success);
    }

    &--down {
      border-left: 3px solid var(--art-error);
    }

    &--flat {
      border-left: 3px solid var(--default-border);
    }
  }

  .kpi-cards__label {
    font-size: 12px;
    color: var(--text-muted);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .kpi-cards__value-row {
    display: flex;
    align-items: baseline;
    gap: 4px;
  }

  .kpi-cards__value {
    font-size: 22px;
    font-weight: 700;
    color: var(--text-primary);
    line-height: 1.2;
  }

  .kpi-cards__unit {
    font-size: 12px;
    color: var(--text-muted);
  }

  .kpi-cards__change {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .kpi-cards__change-value {
    font-size: 12px;
    font-weight: 500;

    &.text-success {
      color: var(--art-success);
    }

    &.text-danger {
      color: var(--art-error);
    }

    &.text-muted {
      color: var(--text-muted);
    }
  }

  .kpi-cards__change-label {
    font-size: 11px;
    color: var(--text-muted);
  }

  .kpi-cards__sparkline {
    width: 100%;
    height: 56px;
    margin-top: 4px;
  }
</style>
