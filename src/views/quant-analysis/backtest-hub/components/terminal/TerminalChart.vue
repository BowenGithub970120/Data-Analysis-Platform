<template>
  <div ref="chartEl" class="tm-chart" :style="{ height: height }" role="img" :aria-label="label" />
</template>

<script setup lang="ts">
  import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import type { EChartsCoreOption } from '@/api/quant/performance'

  const props = withDefaults(
    defineProps<{
      option: EChartsCoreOption
      height?: string
      label?: string
    }>(),
    { height: '220px', label: '指标图表' }
  )

  const chartEl = ref<HTMLElement>()
  let instance: ReturnType<typeof echarts.init> | null = null
  let observer: ResizeObserver | null = null

  const render = async () => {
    await nextTick()
    if (!chartEl.value) return
    if (!instance) instance = echarts.init(chartEl.value)
    instance.setOption(props.option as Parameters<typeof instance.setOption>[0], true)
    instance.resize()
  }

  onMounted(() => {
    void render()
    if (chartEl.value && typeof ResizeObserver !== 'undefined') {
      observer = new ResizeObserver(() => instance?.resize())
      observer.observe(chartEl.value)
    }
  })

  watch(
    () => props.option,
    () => void render(),
    { deep: true }
  )

  onBeforeUnmount(() => {
    observer?.disconnect()
    observer = null
    instance?.dispose()
    instance = null
  })
</script>
