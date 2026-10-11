<template>
  <div ref="containerRef" class="mac-echarts" :style="{ height }">
    <div v-if="!loaded" class="mac-echarts__placeholder">
      <span>滚动至此加载图表...</span>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  /**
   * EChartsWrapper — 市场分析共享 ECharts 容器
   *
   * - IntersectionObserver 懒加载（rootMargin 200px）
   * - ResizeObserver 自适应
   * - 支持 chartEvents 监听（click / mouseover / legendselectchanged）
   * - 暴露 ensureLoaded / getDataURL 给弹窗/导出使用
   */
  defineOptions({ name: 'EChartsWrapper' })

  import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import { echarts, type EChartsCoreOption } from '@/plugins/echarts'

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
      height?: string
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      chartEvents?: Record<string, (params: any, chart?: any) => void>
      /** 表格数据（用于外部 CSV 导出） */
      tableData?: { rows: TableRow[]; cols: TableColumn[] }
      /** 是否启用 IntersectionObserver 懒加载 */
      lazy?: boolean
    }>(),
    { height: '360px', chartEvents: undefined, tableData: undefined, lazy: false }
  )

  const containerRef = ref<HTMLElement>()
  const loaded = ref(false)
  let chart: echarts.ECharts | null = null
  let observer: IntersectionObserver | null = null
  let resizeObserver: ResizeObserver | null = null
  // C4 (PR-2): 上次 option 的 fingerprint，用于在 watch 中跳过完全相同的更新，
  // 避免每次 props.option 浅变化都触发 setOption。
  let lastOptionFingerprint = ''
  // C4 (PR-2): 上次 series 数量 + 第一个 series 类型，用于判断是否需要 notMerge 重建。
  let lastSeriesKey = ''

  function initChart() {
    if (!containerRef.value || chart) return
    try {
      chart = echarts.init(containerRef.value)
      if (props.option && Object.keys(props.option).length > 0) {
        // 初始化用 notMerge: true 确保干净状态
        chart.setOption(cloneOption(props.option), true)
        lastOptionFingerprint = computeFingerprint(props.option)
        lastSeriesKey = computeSeriesKey(props.option)
      }
      bindEvents()
    } catch (e) {
      // 修复：之前静默吞错，导致 ECharts 6 time 轴数据格式不匹配等问题无法被定位
      console.error('[EChartsWrapper] initChart failed:', e)
    }
  }

  function bindEvents() {
    if (!chart || !props.chartEvents) return
    for (const [evt, handler] of Object.entries(props.chartEvents)) {
      chart.off(evt)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      chart.on(evt, (params: any) => handler(params, chart))
    }
  }

  /**
   * 浅层克隆 option 中会被 ECharts 内部修改的数组（series.data、xAxis.data），
   * 防止 ECharts 的原地修改触发 Vue deep watch，导致 chart.setOption({}, true) 清空图表。
   */
  function cloneOption(opt: EChartsCoreOption): EChartsCoreOption {
    if (!opt || typeof opt !== 'object') return opt
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const cloned = { ...opt } as Record<string, any>
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    if (Array.isArray((opt as any).series)) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      cloned.series = (opt as any).series.map((s: any) => {
        if (!s || typeof s !== 'object') return s
        const cs = { ...s }
        if (Array.isArray(s.data)) {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          cs.data = s.data.map((item: any) => {
            if (Array.isArray(item)) return [...item]
            if (item && typeof item === 'object') return { ...item }
            return item
          })
        }
        return cs
      })
    }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    if (Array.isArray((opt as any).xAxis?.data)) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      cloned.xAxis = { ...(opt as any).xAxis, data: [...(opt as any).xAxis.data] }
    }
    return cloned as EChartsCoreOption
  }

  function updateChart(opt: EChartsCoreOption) {
    if (!chart) return
    if (!opt || !Object.keys(opt).length) return
    try {
      // C4 (PR-2): 指纹比较，相同则跳过 setOption
      const fp = computeFingerprint(opt)
      if (fp === lastOptionFingerprint) return
      // C5 (PR-2): series 数量或类型变化时使用 notMerge: true 重建；否则增量更新
      const sk = computeSeriesKey(opt)
      const notMerge = sk !== lastSeriesKey
      chart.setOption(cloneOption(opt), notMerge)
      lastOptionFingerprint = fp
      lastSeriesKey = sk
      bindEvents()
    } catch (e) {
      console.error('[EChartsWrapper] updateChart setOption failed:', e)
    }
  }

  /**
   * C4 (PR-2): 用 JSON.stringify 计算 option 的浅指纹，仅当 series data / xAxis data
   * 等真正变化时才 setOption。
   *
   * 修复：option 中常含 `tooltip.formatter` / `axisLabel.formatter` 等函数字段，
   * JSON.stringify 直接序列化会抛 TypeError；抛错后返回 `''` 会和初始 `lastOptionFingerprint = ''`
   * 短路相等，导致后续 setOption 永远被跳过，图表无法更新。
   * 这里先用一个 replacer 把函数字段过滤掉再 stringify。
   */
  function computeFingerprint(opt: EChartsCoreOption): string {
    if (!opt || typeof opt !== 'object') return ''
    try {
      const safe = JSON.parse(
        JSON.stringify(opt, (_key, value) => (typeof value === 'function' ? undefined : value))
      )
      return JSON.stringify(safe)
    } catch (e) {
      console.error('[EChartsWrapper] computeFingerprint failed:', e)
      return ''
    }
  }

  /**
   * C5 (PR-2): series 数量 + 第一个 series 的 type，用于检测结构变化。
   * 增量更新（notMerge: false）下，series 增减会导致 ECharts 内部状态错乱，
   * 此时需要 notMerge: true 重建。
   */
  function computeSeriesKey(opt: EChartsCoreOption): string {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const o = opt as Record<string, any>
    const series = Array.isArray(o.series) ? o.series : []
    const firstType = series[0]?.type ?? ''
    const firstEmphasisFocus = series[0]?.emphasis?.focus ?? ''
    return `${series.length}|${firstType}|${firstEmphasisFocus}`
  }

  function disposeChart() {
    if (resizeObserver) {
      resizeObserver.disconnect()
      resizeObserver = null
    }
    if (chart) {
      try {
        chart.dispose()
      } catch {
        /* ignore */
      }
      chart = null
    }
    if (observer) {
      observer.disconnect()
      observer = null
    }
    window.removeEventListener('resize', handleWindowResize)
  }

  function setupResize() {
    if (!containerRef.value) return
    // 容器尺寸变化（侧栏折叠/卡片显示）→ ECharts 跟随
    if (typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver(() => {
        if (chart && !chart.isDisposed()) chart.resize()
      })
      resizeObserver.observe(containerRef.value)
    }
    // 浏览器窗口尺寸变化（兼容旧浏览器/侧边栏拖拽）
    window.addEventListener('resize', handleWindowResize)
  }

  function handleWindowResize() {
    if (chart && !chart.isDisposed()) chart.resize()
  }

  onMounted(() => {
    if (!containerRef.value) return
    if (props.lazy) {
      observer = new IntersectionObserver(
        (entries) => {
          const e = entries[0]
          if (e && e.isIntersecting && !loaded.value) {
            loaded.value = true
            nextTick(() => {
              initChart()
              setupResize()
              observer?.disconnect()
              observer = null
            })
          }
        },
        { rootMargin: '200px', threshold: 0.01 }
      )
      observer.observe(containerRef.value)
    } else {
      nextTick(() => {
        initChart()
        setupResize()
      })
    }
  })

  // C4 (PR-2): watch 保留 deep: true 以捕获嵌套变更（防御式）。
  // 实际去重由 updateChart 内的 fingerprint 完成，避免每次都 cloneOption + setOption。
  watch(
    () => props.option,
    (newOpt) => {
      // 空对象 {} 会通过 !newOpt 检查但 setOption({}) 会清空图表
      if (!newOpt || !Object.keys(newOpt).length) return
      if (!loaded.value && props.lazy) {
        // 还未懒加载 → 强制触发
        loaded.value = true
        if (observer) {
          observer.disconnect()
          observer = null
        }
        nextTick(() => {
          initChart()
          setupResize()
        })
        return
      }
      nextTick(() => {
        if (!chart) initChart()
        updateChart(newOpt)
      })
    },
    { deep: true }
  )

  onBeforeUnmount(() => disposeChart())

  async function ensureLoaded(): Promise<void> {
    if (loaded.value && chart) return
    loaded.value = true
    if (observer) {
      observer.disconnect()
      observer = null
    }
    await nextTick()
    initChart()
    setupResize()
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

<style lang="scss">
  .mac-echarts {
    position: relative;
    width: 100%;
  }

  .mac-echarts__placeholder {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 13px;
    color: var(--text-muted, #909399);
    background: var(--bg-secondary, #f5f7fa);
    border-radius: var(--radius-sm, 6px);
  }
</style>
