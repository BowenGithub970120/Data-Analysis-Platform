<template>
  <div
    class="lazy-chart"
    :style="{ height: (height || 350) + 'px', minHeight: (height || 350) + 'px' }"
  >
    <div v-if="!loaded" class="lazy-chart__placeholder">
      <span>滚动至此加载图表...</span>
    </div>
    <div ref="containerRef" class="lazy-chart__inner" />
    <!-- 全屏按钮 -->
    <button v-if="loaded" class="lazy-chart__expand" title="放大查看" @click.stop="openModal">
      <svg
        viewBox="0 0 24 24"
        width="16"
        height="16"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
      >
        <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
      </svg>
    </button>
  </div>

  <!-- 放大弹窗 -->
  <ElDialog v-model="showModal" width="85%" top="4vh" :close-on-click-modal="true" destroy-on-close>
    <template #header>
      <div class="expand-dialog-header">{{ chartTitle }}</div>
    </template>
    <div ref="modalContainerRef" class="lazy-chart__modal-body" />
    <template #footer>
      <div class="lazy-chart__modal-footer">
        <ElButton v-auth="authPermission" size="small" @click="downloadModalImage">
          <i class="ri:image-line" style="margin-right: 4px" />下载图片
        </ElButton>
        <ElButton
          v-if="tableData && tableData.rows.length"
          v-auth="authPermission"
          size="small"
          @click="downloadModalCSV"
        >
          <i class="ri:file-excel-2-line" style="margin-right: 4px" />下载数据(CSV)
        </ElButton>
        <ElButton type="primary" size="small" @click="showModal = false">关闭</ElButton>
      </div>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  /**
   * LazyChart — 支持懒加载的 ECharts 图表组件（共享版）
   *
   * 使用 IntersectionObserver 检测可见性，仅在进入视口时才初始化图表。
   * 完全继承项目统一的 ECharts 配置和 CPI 图表的交互逻辑。
   * 支持点击放大按钮在弹窗中查看大图。
   *
   * 从 macro-analysis/components/LazyChart.vue 下沉至 _shared/chart-kit/，
   * 供 macro-analysis 等模块复用；props/expose 契约与原实现保持一致。
   */
  defineOptions({ name: 'LazyChart' })

  import { ref, watch, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import type { EChartsCoreOption } from 'echarts'
  import dayjs from 'dayjs'

  interface TableColumn {
    key: string
    label: string
    width?: string
    minWidth?: string
    align?: 'left' | 'center' | 'right'
  }

  interface TableRow {
    date: string
    [key: string]: string | number
  }

  const props = withDefaults(
    defineProps<{
      option: EChartsCoreOption
      height?: number
      /** 表格数据，用于在放大弹窗中导出 CSV */
      tableData?: { rows: TableRow[]; cols: TableColumn[] }
      /** ECharts 事件监听器，键为事件名，值为处理函数 */
      chartEvents?: Record<string, (params: unknown, chart?: echarts.ECharts) => void>
      /**
       * 弹窗下载按钮的 v-auth 权限标识；传空字符串则不做权限限制。
       * 默认保持原 macro-analysis 页面权限，跨页复用时按需覆盖。
       */
      authPermission?: string
    }>(),
    {
      authPermission: 'market-analysis:macro-analysis'
    }
  )

  const containerRef = ref<HTMLElement>()
  const loaded = ref(false)
  let chart: echarts.ECharts | null = null
  let observer: IntersectionObserver | null = null
  let resizeHandler: (() => void) | null = null

  // ==================== 弹窗放大 ====================

  const showModal = ref(false)
  const modalContainerRef = ref<HTMLElement>()
  let modalChart: echarts.ECharts | null = null

  const chartTitle = computed(() => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    return ((props.option as any)?.title?.text as string) || '图表'
  })

  function openModal() {
    showModal.value = true
    nextTick(() => {
      if (!modalContainerRef.value || modalChart) return
      modalChart = echarts.init(modalContainerRef.value)
      if (props.option && Object.keys(props.option).length > 0) {
        modalChart.setOption(props.option)
      }
    })
  }

  function closeModalChart() {
    if (modalChart) {
      modalChart.dispose()
      modalChart = null
    }
  }

  function handleResize() {
    chart?.resize()
  }

  function initChart() {
    if (!containerRef.value || chart) return

    try {
      chart = echarts.init(containerRef.value)
      resizeHandler = handleResize
      window.addEventListener('resize', resizeHandler)

      // 绑定自定义事件
      bindEvents()

      // 设置初始配置
      if (props.option && Object.keys(props.option).length > 0) {
        chart.setOption(props.option)
      }
    } catch (_e) {
      // ignore
    }
  }

  function bindEvents() {
    if (!chart || !props.chartEvents) return
    for (const [eventName, handler] of Object.entries(props.chartEvents)) {
      chart.off(eventName)
      chart.on(eventName, (params: unknown) => handler(params, chart ?? undefined))
    }
  }

  function updateChart(opt: EChartsCoreOption) {
    if (!chart) return
    try {
      chart.clear()
      chart.setOption(opt, true)
      // 每次 setOption 后重新绑定事件（chart.clear 不会解绑，但安全起见刷新）
      bindEvents()
    } catch (_e) {
      // ignore
    }
  }

  function destroyChart() {
    if (resizeHandler) {
      window.removeEventListener('resize', resizeHandler)
      resizeHandler = null
    }
    if (chart) {
      chart.dispose()
      chart = null
    }
    if (observer) {
      observer.disconnect()
      observer = null
    }
    closeModalChart()
  }

  onMounted(() => {
    if (!containerRef.value) return

    observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[0]
        if (entry && entry.isIntersecting && !loaded.value) {
          loaded.value = true
          nextTick(() => {
            initChart()
            // 断开观察器，只触发一次
            observer?.disconnect()
            observer = null
          })
        }
      },
      { rootMargin: '200px', threshold: 0.01 }
    )

    observer.observe(containerRef.value)
  })

  // 监听 option 变化，实时更新图表
  watch(
    () => props.option,
    (newOpt) => {
      if (loaded.value && newOpt && Object.keys(newOpt).length > 0) {
        nextTick(() => {
          if (!chart) {
            initChart()
          }
          updateChart(newOpt)
        })
      }
    },
    { deep: true }
  )

  onBeforeUnmount(() => {
    destroyChart()
  })

  // 弹窗关闭时销毁图表
  watch(showModal, (val) => {
    if (!val) {
      closeModalChart()
    }
  })

  // ==================== 弹窗下载 ====================

  function downloadModalImage() {
    if (!modalChart) return
    try {
      const url = modalChart.getDataURL({
        type: 'png',
        pixelRatio: 2,
        backgroundColor: getCssVar('--default-box-color') || '#fff'
      })
      const link = document.createElement('a')
      link.download = `图表_${dayjs().format('YYYYMMDD_HHmmss')}.png`
      link.href = url
      link.click()
    } catch (_e) {
      // ignore
    }
  }

  function downloadModalCSV() {
    const data = props.tableData
    if (!data || !data.cols.length || !data.rows.length) return
    try {
      const header = data.cols.map((c) => c.label).join(',')
      const body = data.rows
        .map((r) => data.cols.map((c) => `"${r[c.key] ?? ''}"`).join(','))
        .join('\n')
      const blob = new Blob(['\uFEFF' + header + '\n' + body], {
        type: 'text/csv;charset=utf-8'
      })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `图表数据_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
      a.click()
      URL.revokeObjectURL(url)
    } catch (_e) {
      // ignore
    }
  }

  // ==================== 导出接口 ====================

  async function ensureLoaded(): Promise<void> {
    if (loaded.value && chart) return
    // 强制加载
    loaded.value = true
    if (observer) {
      observer.disconnect()
      observer = null
    }
    await nextTick()
    initChart()
  }

  async function getDataURL(pixelRatio = 2): Promise<string | null> {
    await ensureLoaded()
    if (!chart) return null
    return chart.getDataURL({
      type: 'png',
      pixelRatio,
      backgroundColor: getCssVar('--default-box-color') || '#fff'
    })
  }

  defineExpose({ ensureLoaded, getDataURL })
</script>

<style scoped lang="scss">
  // 弹窗 teleport 到 body，标题样式必须放在顶层才能命中 slot 节点
  .expand-dialog-header {
    width: 100%;
    font-size: 22px;
    font-weight: 600;
    line-height: 1.4;
    color: var(--el-text-color-primary, #303133);
    text-align: center;
  }

  .lazy-chart {
    position: relative;
    width: 100%;

    &__inner {
      width: 100%;
      height: 100%;
    }

    &__placeholder {
      position: absolute;
      inset: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 14px;
      color: #c0c4cc;
      background: var(--bg-panel);
      border-radius: 4px;
    }

    &__expand {
      position: absolute;
      top: 6px;
      right: 6px;
      z-index: 10;
      display: flex;
      align-items: center;
      justify-content: center;
      width: 28px;
      height: 28px;
      padding: 0;
      color: var(--text-muted);
      cursor: pointer;
      background: var(--default-box-color);
      border: 1px solid var(--default-border);
      border-radius: 4px;
      opacity: 0;
      transition:
        opacity 0.2s,
        color 0.2s,
        border-color 0.2s;

      &:hover {
        color: #1890ff;
        border-color: #1890ff;
      }
    }

    &:hover &__expand {
      opacity: 1;
    }

    &__modal-body {
      width: 100%;
      height: 70vh;
      min-height: 400px;
    }

    &__modal-footer {
      display: flex;
      gap: 8px;
      align-items: center;
      justify-content: flex-end;
    }
  }
</style>
