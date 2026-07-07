<template>
  <div class="ctc-card">
    <!-- 标题栏 -->
    <div class="ctc-card__header">
      <div class="ctc-card__title-group">
        <h3 class="ctc-card__title">{{ title }}</h3>
        <!-- 元数据标签：频率 / 数据源 / 单位 -->
        <div class="ctc-card__meta" v-if="meta">
          <span class="ctc-meta-tag">频率: {{ meta.frequency }}</span>
          <span class="ctc-meta-tag">数据源: {{ meta.source }}</span>
          <span class="ctc-meta-tag">单位: {{ meta.unit }}</span>
        </div>
      </div>
      <div class="ctc-card__header-right">
        <!-- 图表/表格切换按钮 -->
        <button
          class="ctc-toggle"
          :title="viewMode === 'chart' ? '切换为表格' : '切换为图表'"
          @click="viewMode = viewMode === 'chart' ? 'table' : 'chart'"
        >
          <!-- 表格图标 -->
          <svg
            v-if="viewMode === 'chart'"
            viewBox="0 0 24 24"
            width="14"
            height="14"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
          >
            <rect x="3" y="3" width="18" height="18" rx="2" />
            <line x1="3" y1="9" x2="21" y2="9" />
            <line x1="3" y1="15" x2="21" y2="15" />
            <line x1="9" y1="3" x2="9" y2="21" />
          </svg>
          <!-- 折线图图标 -->
          <svg
            v-else
            viewBox="0 0 24 24"
            width="14"
            height="14"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
          >
            <polyline points="3 17 9 11 13 15 21 5" />
            <polyline points="17 5 21 5 21 9" />
          </svg>
        </button>
        <!-- 放大按钮 -->
        <button
          v-if="viewMode === 'chart' && loaded"
          class="ctc-expand"
          title="放大查看"
          @click.stop="openModal"
        >
          <svg
            viewBox="0 0 24 24"
            width="14"
            height="14"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
          >
            <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
          </svg>
        </button>
        <slot name="actions" />
      </div>
    </div>

    <!-- Loading 骨架屏 -->
    <div v-if="loading" class="ctc-card__skeleton">
      <ElSkeleton animated>
        <template #template>
          <div :style="{ height: computedHeight }" class="ctc-card__skeleton-inner">
            <el-skeleton-item variant="rect" style="width: 100%; height: 100%; border-radius: 6px" />
          </div>
        </template>
      </ElSkeleton>
    </div>

    <!-- Error 状态 -->
    <div v-else-if="error" class="ctc-card__error">
      <ElResult icon="warning" :sub-title="error">
        <template #extra>
          <ElButton type="primary" size="small" @click="emit('retry')">重试</ElButton>
        </template>
      </ElResult>
    </div>

    <!-- 图表模式 -->
    <div
      v-show="viewMode === 'chart'"
      class="ctc-card__body"
      :style="{ height: computedHeight }"
    >
      <EChartsWrapper
        ref="chartWrapperRef"
        :option="option"
        :loading="false"
        :height="computedHeight"
      />
    </div>

    <!-- 表格模式 -->
    <div v-show="viewMode === 'table'" class="ctc-card__table-wrap">
      <ElTable
        v-if="tableRows.length"
        :data="tableRows"
        stripe
        border
        size="small"
        max-height="420"
      >
        <ElTableColumn
          v-for="col in tableCols"
          :key="col.key"
          :prop="col.key"
          :label="col.label"
          :width="col.width"
          :min-width="col.minWidth"
          :align="col.align ?? (col.key === 'date' ? 'center' : 'right')"
          :sortable="col.key === 'date' ? false : 'custom'"
        />
      </ElTable>
      <div v-else class="ctc-card__empty">暂无数据</div>
    </div>

    <!-- 放大弹窗 -->
    <ElDialog
      v-model="showModal"
      :title="title || '图表'"
      width="85%"
      top="4vh"
      :close-on-click-modal="true"
      destroy-on-close
    >
      <div ref="modalContainerRef" class="ctc-card__modal-body" />
      <template #footer>
        <div class="ctc-card__modal-footer">
          <ElButton size="small" @click="downloadModalImage">
            <i class="ri:image-line" style="margin-right: 4px" />下载图片
          </ElButton>
          <ElButton v-if="tableRows.length" size="small" @click="downloadModalCSV">
            <i class="ri:file-excel-2-line" style="margin-right: 4px" />下载数据(CSV)
          </ElButton>
          <ElButton type="primary" size="small" @click="showModal = false">关闭</ElButton>
        </div>
      </template>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  /**
   * ChartTableCard — 图表/表格切换卡片（对齐 macro-analysis ChartTableCard）
   *
   * 功能：
   *   1. 图表/表格一键切换（自动从 ECharts option 提取表格数据）
   *   2. 放大弹窗 + 下载PNG(2x DPR) + 导出CSV
   *   3. 骨架屏加载 + 错误状态
   */
  defineOptions({ name: 'ChartTableCard' })

  import { ref, computed, watch, nextTick } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import type { EChartsCoreOption } from 'echarts'
  import type { ChartMeta } from '@/types/cattle-global'
  import dayjs from 'dayjs'
  import EChartsWrapper from './EChartsWrapper.vue'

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

  const props = withDefaults(defineProps<{
    title: string
    option: EChartsCoreOption
    loading?: boolean
    error?: string
    height?: string
    meta?: ChartMeta
  }>(), {
    loading: false,
    error: undefined,
    height: '360px',
    meta: undefined,
  })

  const emit = defineEmits<{
    (e: 'retry'): void
  }>()

  const viewMode = ref<'chart' | 'table'>('chart')
  const chartWrapperRef = ref<InstanceType<typeof EChartsWrapper> | null>(null)
  const loaded = ref(false)
  const showModal = ref(false)
  const modalContainerRef = ref<HTMLElement>()
  let modalChart: echarts.ECharts | null = null

  const computedHeight = computed(() => props.height)

  // ==================== 表格数据提取（从 ECharts option 自动解析） ====================

  const tableMeta = computed(() => {
    const opt = props.option as Record<string, any>
    if (!opt) return { cols: [] as TableColumn[], rows: [] as TableRow[] }

    // 提取 x 轴标签（日期）
    const xData: string[] = opt.xAxis?.data ?? opt.xAxis?.[0]?.data ?? []

    // 提取 series
    const seriesArr: unknown[] = opt.series ?? []
    if (!xData.length || !seriesArr.length) {
      return { cols: [] as TableColumn[], rows: [] as TableRow[] }
    }

    // 列定义
    const cols: TableColumn[] = [{ key: 'date', label: '日期', width: '110', align: 'center' }]
    for (const s of seriesArr) {
      const sn = s as Record<string, any>
      const name = sn.name || `系列${cols.length}`
      cols.push({ key: name, label: name, minWidth: '100' })
    }

    // 行数据
    const rows: TableRow[] = []
    for (let i = 0; i < xData.length; i++) {
      const row: TableRow = { date: xData[i] }
      for (const s of seriesArr) {
        const sn = s as Record<string, any>
        const name = sn.name || `系列${cols.length}`
        const raw = Array.isArray(sn.data) ? sn.data[i] : null
        if (raw === null || raw === undefined) {
          row[name] = ''
        } else if (Array.isArray(raw)) {
          row[name] = typeof raw[1] === 'number' ? Number(raw[1].toFixed(2)) : String(raw[1] ?? '')
        } else if (typeof raw === 'number') {
          row[name] = raw % 1 === 0 ? raw : Number(raw.toFixed(2))
        } else if (typeof raw === 'object' && raw !== null && 'value' in raw) {
          // 处理 { value: xxx, itemStyle: ... } 格式（柱状图等）
          row[name] = typeof raw.value === 'number'
            ? (raw.value % 1 === 0 ? raw.value : Number(raw.value.toFixed(2)))
            : String(raw.value ?? '')
        } else {
          row[name] = String(raw)
        }
      }
      rows.push(row)
    }

    return { cols, rows }
  })

  const tableCols = computed(() => tableMeta.value.cols)
  const tableRows = computed(() => [...tableMeta.value.rows].reverse())

  // ==================== 放大弹窗 ====================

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

  // 弹窗关闭时销毁图表
  watch(showModal, (val) => {
    if (!val) closeModalChart()
  })

  function downloadModalImage() {
    if (!modalChart) return
    try {
      const url = modalChart.getDataURL({
        type: 'png',
        pixelRatio: 2,
        backgroundColor: '#fff'
      })
      const link = document.createElement('a')
      link.download = `图表_${dayjs().format('YYYYMMDD_HHmmss')}.png`
      link.href = url
      link.click()
    } catch {
      // ignore
    }
  }

  function downloadModalCSV() {
    const data = tableMeta.value
    if (!data.cols.length || !data.rows.length) return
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
    } catch {
      // ignore
    }
  }

  // 监听图表加载完成
  watch(() => props.option, (opt) => {
    if (opt && Object.keys(opt).length > 0) {
      loaded.value = true
    }
  }, { immediate: true })

  defineExpose({ viewMode, tableMeta })
</script>

<style scoped lang="scss">
  .ctc-card {
    display: flex;
    flex-direction: column;
    padding: 16px;
    background: var(--el-bg-color, var(--default-box-color));
    border: 1px solid var(--el-border-color-lighter, var(--default-border));
    border-radius: var(--radius-lg, 12px);
  }

  .ctc-card__header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    margin-bottom: 8px;
  }

  .ctc-card__title-group {
    display: flex;
    flex-direction: column;
    gap: 4px;
    flex: 1;
    min-width: 0;
  }

  .ctc-card__title {
    margin: 0;
    font-size: 15px;
    font-weight: 600;
    color: var(--el-text-color-primary, var(--text-primary));
  }

  .ctc-card__meta {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .ctc-meta-tag {
    display: inline-flex;
    align-items: center;
    padding: 2px 8px;
    font-size: 12px;
    color: var(--text-muted);
    background: var(--bg-secondary, #f5f7fa);
    border: 1px solid var(--default-border);
    border-radius: var(--radius-sm, 4px);
    white-space: nowrap;
  }

  .ctc-card__header-right {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  // ── 切换按钮 ──

  .ctc-toggle {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    padding: 0;
    color: var(--text-muted);
    cursor: pointer;
    background: var(--bg-secondary, #f5f7fa);
    border: 1px solid var(--default-border);
    border-radius: var(--radius-sm, 6px);
    opacity: 0.6;
    transition: opacity 0.2s, color 0.2s, border-color 0.2s;

    svg {
      display: block;
    }

    &:hover {
      opacity: 1;
      color: var(--art-primary, #5B8DEF);
      border-color: var(--art-primary, #5B8DEF);
    }
  }

  .ctc-card:hover .ctc-toggle {
    opacity: 0.85;
  }

  // ── 放大按钮 ──

  .ctc-expand {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    padding: 0;
    color: var(--text-muted);
    cursor: pointer;
    background: var(--bg-secondary, #f5f7fa);
    border: 1px solid var(--default-border);
    border-radius: var(--radius-sm, 6px);
    opacity: 0;
    transition: opacity 0.2s, color 0.2s, border-color 0.2s;

    svg {
      display: block;
    }

    &:hover {
      opacity: 1;
      color: var(--art-primary, #5B8DEF);
      border-color: var(--art-primary, #5B8DEF);
    }
  }

  .ctc-card:hover .ctc-expand {
    opacity: 0.85;
  }

  // ── 骨架屏 ──

  .ctc-card__skeleton {
    padding: 4px 0;
  }

  .ctc-card__skeleton-inner {
    width: 100%;
    border-radius: 6px;
    overflow: hidden;
  }

  // ── 错误 ──

  .ctc-card__error {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
  }

  // ── 图表区域 ──

  .ctc-card__body {
    position: relative;
    width: 100%;
  }

  // ── 表格区域 ──

  .ctc-card__table-wrap {
    min-height: 200px;
  }

  .ctc-card__empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    font-size: 14px;
    color: var(--text-muted);
  }

  // ── 放大弹窗 ──

  .ctc-card__modal-body {
    width: 100%;
    height: 70vh;
    min-height: 400px;
  }

  .ctc-card__modal-footer {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: flex-end;
  }

  // ── 响应式 ──

  @media (max-width: 767.98px) {
    .ctc-card {
      padding: 12px;
    }

    .ctc-card__title {
      font-size: 14px;
    }

    .ctc-card__body {
      min-height: 260px;
    }
  }
</style>
