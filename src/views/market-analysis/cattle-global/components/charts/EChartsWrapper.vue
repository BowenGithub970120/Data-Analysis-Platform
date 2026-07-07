<template>
  <div
    ref="chartContainerRef"
    class="echarts-wrapper"
    :style="{ height: computedHeight }"
  >
    <!-- D3: 加载中状态（区分"加载中"和"无数据"） -->
    <div v-if="isLoading" class="echarts-wrapper__loading">
      <span>加载中...</span>
    </div>
    <!-- 空状态占位 -->
    <div v-else-if="isEmpty" class="echarts-wrapper__empty">
      <span>暂无数据</span>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * EChartsWrapper - ECharts 初始化/销毁/响应式封装
   *
   * 封装 echarts.init() + setOption() + ResizeObserver 的完整生命周期。
   * 使用项目统一的 echarts 插件（@/plugins/echarts），按需注册图表类型。
   *
   * 用法：
   *   <EChartsWrapper :option="chartOption" :loading="loading" height="400px" />
   */
  defineOptions({ name: 'EChartsWrapper' })

  import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import { echarts, type EChartsCoreOption, type EChartsType } from '@/plugins/echarts'

  const props = withDefaults(defineProps<{
    /** ECharts 配置项 */
    option: EChartsCoreOption
    /** 是否加载中 */
    loading?: boolean
    /** 图表高度 */
    height?: string
  }>(), {
    loading: false,
    height: '360px'
  })

  const chartContainerRef = ref<HTMLElement>()
  let chartInstance: EChartsType | null = null
  let resizeObserver: ResizeObserver | null = null

  const computedHeight = computed(() => props.height)

  /** D3: 判断 option 中是否有有效数据 */
  const hasData = computed(() => {
    const opt = props.option
    if (!opt) return false

    // 检查 series 是否有数据
    const series = opt.series
    if (!series || !Array.isArray(series) || series.length === 0) return false

    return series.some((s: any) => {
      const data = s?.data
      return data && Array.isArray(data) && data.length > 0
    })
  })

  /** D3: 空状态——非加载中且无数据 */
  const isEmpty = computed(() => !props.loading && !hasData.value)

  /** D3: 加载中状态——加载中且尚未有数据 */
  const isLoading = computed(() => props.loading && !hasData.value)

  /** 初始化图表 */
  function initChart(): void {
    if (!chartContainerRef.value || isEmpty.value) return

    // 销毁旧实例
    disposeChart()

    try {
      chartInstance = echarts.init(chartContainerRef.value)
      chartInstance.setOption(props.option)

      // 设置 ResizeObserver 监听容器大小变化
      resizeObserver = new ResizeObserver(() => {
        if (chartInstance && !chartInstance.isDisposed()) {
          chartInstance.resize()
        }
      })
      resizeObserver.observe(chartContainerRef.value)
    } catch (err) {
      console.error('[EChartsWrapper] 图表初始化失败:', err)
    }
  }

  /** 更新图表配置 */
  function updateChart(): void {
    if (isEmpty.value) {
      disposeChart()
      return
    }

    if (!chartInstance || chartInstance.isDisposed()) {
      initChart()
      return
    }

    try {
      chartInstance.setOption(props.option, { notMerge: true })
    } catch (err) {
      console.error('[EChartsWrapper] 图表更新失败:', err)
    }
  }

  /** 销毁图表 */
  function disposeChart(): void {
    if (resizeObserver) {
      resizeObserver.disconnect()
      resizeObserver = null
    }
    if (chartInstance) {
      try {
        if (!chartInstance.isDisposed()) {
          chartInstance.dispose()
        }
      } catch (err) {
        console.error('[EChartsWrapper] 图表销毁失败:', err)
      }
      chartInstance = null
    }
  }

  // 监听 option 变化
  watch(
    () => props.option,
    () => {
      nextTick(() => updateChart())
    },
    { deep: true }
  )

  // 监听 loading 状态
  watch(
    () => props.loading,
    (newLoading) => {
      if (newLoading) {
        // loading 时显示 loading 状态，不清空图表
        if (chartInstance && !chartInstance.isDisposed()) {
          chartInstance.showLoading()
        }
      } else {
        if (chartInstance && !chartInstance.isDisposed()) {
          chartInstance.hideLoading()
        }
      }
    }
  )

  onMounted(() => {
    // 延迟初始化，确保父容器（ChartCard __body）的 height 已渲染
    nextTick(() => {
      if (isEmpty.value) return
      // 再等一个 tick 确保 computedHeight 的 CSS 已应用
      requestAnimationFrame(() => {
        if (chartContainerRef.value && chartContainerRef.value.clientHeight > 0) {
          initChart()
        } else {
          // 容器高度为 0 时延迟重试（v-show 切换场景）
          setTimeout(() => {
            if (chartContainerRef.value && chartContainerRef.value.clientHeight > 0) {
              initChart()
            }
          }, 100)
        }
      })
    })
  })

  onBeforeUnmount(() => {
    disposeChart()
  })
</script>

<style scoped lang="scss">
  .echarts-wrapper {
    position: relative;
    width: 100%;
    min-height: 200px;

    &__empty {
      position: absolute;
      inset: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 13px;
      color: var(--text-muted);
      user-select: none;
    }

    &__loading {
      position: absolute;
      inset: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 13px;
      color: var(--text-muted);
      user-select: none;
    }
  }

  // ── 响应式 ──
  @media (max-width: 767.98px) {
    .echarts-wrapper {
      min-height: 160px;
    }
  }
</style>
