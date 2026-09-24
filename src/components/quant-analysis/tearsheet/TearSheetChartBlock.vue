<template>
  <div class="tsp-chart-block" :class="{ 'tsp-chart-block--full': full }">
    <div class="tsp-chart-title">{{ title }}</div>
    <div v-if="message" class="tsp-msg-hint">
      <i class="ri-information-line"></i>
      {{ message }}
    </div>
    <div v-else ref="chartEl" class="tsp-chart" :class="{ 'tsp-chart--short': short }"></div>
  </div>
</template>

<script setup lang="ts">
  import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { normalizeChartOption } from './tearsheet-chart'

  defineOptions({ name: 'TearSheetChartBlock' })

  const props = withDefaults(
    defineProps<{
      /** 图表标题 */
      title: string
      /** 后端下发的 ECharts option；为空时不渲染 */
      option?: unknown
      /** 后端返回的提示文案（如「无基准数据」）；非空时以提示替代图表 */
      message?: string
      /** 整行独占（tsp-chart-block--full） */
      full?: boolean
      /** 矮版高度（200px，默认 260px） */
      short?: boolean
    }>(),
    { option: undefined, message: '', full: false, short: false }
  )

  const chartEl = ref<HTMLElement | null>(null)
  let chart: ReturnType<typeof echarts.init> | null = null
  let resize: (() => void) | null = null

  function isRenderable(option: unknown): boolean {
    return (
      !!option &&
      typeof option === 'object' &&
      Object.keys(option as Record<string, unknown>).length > 0
    )
  }

  function disposeChart() {
    if (resize) {
      window.removeEventListener('resize', resize)
      resize = null
    }
    chart?.dispose()
    chart = null
  }

  function render() {
    if (!isRenderable(props.option) || !chartEl.value) {
      disposeChart()
      return
    }
    if (!chart) {
      chart = echarts.init(chartEl.value)
      resize = () => chart?.resize()
      window.addEventListener('resize', resize)
    }
    chart.setOption(normalizeChartOption(props.option), true)
  }

  onMounted(render)
  watch(() => props.option, render)
  onBeforeUnmount(disposeChart)
</script>

<style scoped lang="scss">
  .tsp-chart-block {
    flex: 1;
    min-width: 0;
    padding: 12px;
    background: var(--el-bg-color);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: var(--radius-lg);

    &--full {
      flex: none;
      width: 100%;
    }
  }

  .tsp-chart-title {
    margin-bottom: 8px;
    font-size: 13px;
    font-weight: 600;
    color: var(--el-text-color-primary);
  }

  .tsp-chart {
    width: 100%;
    height: 260px;

    &--short {
      height: 200px;
    }
  }

  .tsp-msg-hint {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: center;
    padding: 20px;
    font-size: 13px;
    color: var(--el-text-color-secondary);
    text-align: center;
  }
</style>
