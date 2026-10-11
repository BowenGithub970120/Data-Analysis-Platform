<template>
  <div class="mac-chart-card" :class="{ 'is-loading': loading }">
    <!-- 标题栏（始终在容器内可见，按钮 hover 显隐） -->
    <div class="mac-chart-card__header">
      <div class="mac-chart-card__title-group">
        <h3 class="mac-chart-card__title">
          {{ title }}
          <span v-if="badge" class="mac-chart-card__badge">{{ badge }}</span>
        </h3>
        <div v-if="hasMetaContent || lastUpdatedLabel" class="mac-chart-card__meta">
          <span v-if="meta?.frequency">频率: {{ meta.frequency }}</span>
          <span v-if="meta?.source">来源: {{ meta.source }}</span>
          <span v-if="meta?.unit">单位: {{ meta.unit }}</span>
          <span v-if="meta?.updateFrequency" class="mac-chart-card__meta-updated"
            >更新周期: {{ meta.updateFrequency }}</span
          >
          <span v-else-if="lastUpdatedLabel" class="mac-chart-card__meta-updated"
            >更新: {{ lastUpdatedLabel }}</span
          >
          <span v-if="meta?.note" class="mac-chart-card__meta-note">⚠️ {{ meta.note }}</span>
        </div>
      </div>

      <!-- 标题右侧扩展区（slot） -->
      <div class="mac-chart-card__title-extra">
        <slot name="title-extra" />
      </div>

      <!-- 浮在卡片内的按钮区（hover 显隐） -->
      <div class="mac-chart-card__actions">
        <!-- 图表/表格切换 -->
        <button
          v-if="canHaveTable"
          class="mac-icon-btn"
          :title="viewMode === 'chart' ? '切换为表格' : '切换为图表'"
          @click="toggleView"
        >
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
        <!-- 放大查看 -->
        <button
          v-if="viewMode === 'chart' && hasChart"
          class="mac-icon-btn"
          title="放大查看"
          @click="openModal"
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

    <!-- 控件工具栏（slot）：渲染于标题栏与图表之间，使筛选控件内嵌于卡片 -->
    <div v-if="$slots.controls" class="mac-chart-card__controls">
      <slot name="controls" />
    </div>

    <!-- 加载骨架 -->
    <div v-if="loading" class="mac-chart-card__skeleton" :style="{ height: computedHeight }">
      <ElSkeleton animated>
        <template #template>
          <el-skeleton-item variant="rect" style="width: 100%; height: 100%; border-radius: 6px" />
        </template>
      </ElSkeleton>
    </div>

    <EmptyState
      v-else-if="error"
      :type="'error'"
      :title="error || '暂无数据'"
      :description="'数据加载失败，请稍后重试'"
      :action-text="'重试'"
      :style="{ height: computedHeight }"
      @action="emit('retry')"
    />

    <!-- 图表（即使 isEmpty 也渲染空骨架；提供 emptyText 时由空态占位） -->
    <div
      v-show="viewMode === 'chart' && !loading && !error && !(isEmpty && emptyText)"
      class="mac-chart-card__body"
      :style="{ height: computedHeight }"
    >
      <EChartsWrapper
        :option="option"
        :height="computedHeight"
        :chart-events="chartEvents"
        :lazy="false"
        :table-data="{ rows: tableRows, cols: tableCols }"
      />
    </div>

    <!-- 空态占位（仅当提供 emptyText 且无图表数据时） -->
    <div
      v-if="!loading && !error && isEmpty && emptyText"
      v-show="viewMode === 'chart'"
      class="mac-chart-card__empty"
      :style="{ height: computedHeight }"
    >
      <span class="mac-chart-card__empty-text">{{ emptyText }}</span>
    </div>

    <!-- 指标解读（可折叠） -->
    <div
      v-if="
        (meta?.interpretation || (meta?.interpretLatest && latestValue != null)) &&
        !loading &&
        !error &&
        !hideInterpretation
      "
      v-show="viewMode === 'chart'"
      class="mac-chart-card__interpretation"
    >
      <button
        class="mac-chart-card__interpretation-toggle"
        @click="showInterpretation = !showInterpretation"
      >
        <span>📖 指标解读</span>
        <svg
          :class="{ 'is-expanded': showInterpretation }"
          viewBox="0 0 24 24"
          width="12"
          height="12"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
        >
          <polyline points="6 9 12 15 18 9" />
        </svg>
      </button>
      <div v-show="showInterpretation" class="mac-chart-card__interpretation-body">
        <p v-if="meta?.interpretation">{{ meta.interpretation }}</p>
        <p
          v-if="meta?.interpretLatest && latestValue != null"
          class="mac-chart-card__interpretation-dynamic"
        >
          {{ meta.interpretLatest(latestValue) }}
        </p>
      </div>
    </div>

    <!-- 表格 -->
    <div v-show="viewMode === 'table' && !loading && !error" class="mac-chart-card__table">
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
      <div ref="modalContainerRef" class="mac-chart-card__modal-body" />
      <template #footer>
        <div class="mac-chart-card__modal-footer">
          <AuthButton
            size="small"
            :page-auth-mark="pageAuthMark || undefined"
            :perm="pageAuthMark ? undefined : 'market-analysis:charts:download'"
            action="download"
            @click="downloadModalImage"
          >
            <i class="ri:image-line" style="margin-right: 4px" />下载图片
          </AuthButton>
          <AuthButton
            v-if="canHaveTable"
            size="small"
            :page-auth-mark="pageAuthMark || undefined"
            :perm="pageAuthMark ? undefined : 'market-analysis:charts:export'"
            action="export"
            @click="downloadModalCSV"
          >
            <i class="ri:file-excel-2-line" style="margin-right: 4px" />下载数据(CSV)
          </AuthButton>
          <ElButton type="primary" size="small" @click="showModal = false">关闭</ElButton>
        </div>
      </template>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  /**
   * ChartTableCard — 市场分析共享图表卡片
   *
   * 用法：
   *   <ChartTableCard
   *     title="价格趋势"
   *     :option="echartOption"
   *     :meta="{ frequency: '月度', source: 'CEPEA', unit: 'BRL/arroba' }"
   *     height="360px"
   *   />
   *
   * 特性：
   *   - 标题/图表/表格一体；图表/表格一键切换
   *   - 加载/空/错 三态统一
   *   - 放大弹窗 + PNG/CSV 下载
   *   - 内部 EChartsWrapper 懒加载 + ResizeObserver
   *   - 标题区常驻；按钮区 hover 显隐（与 macro 行为一致）
   */
  defineOptions({ name: 'ChartTableCard' })

  import { ref, computed, watch, nextTick } from 'vue'
  import { echarts, type EChartsCoreOption } from '@/plugins/echarts'
  import dayjs from 'dayjs'
  import EChartsWrapper from './EChartsWrapper.vue'
  import EmptyState from './EmptyState.vue'
  import AuthButton from '@/components/AuthButton.vue'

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
      title: string
      option: EChartsCoreOption
      loading?: boolean
      error?: string | null
      height?: string
      meta?: {
        frequency?: string
        source?: string
        unit?: string
        /** 数据发布周期，如 "每月20-25号（次月发布）"。优先于 lastUpdatedLabel 显示 */
        updateFrequency?: string
        /** 数据备注/警告，如"官方源已停发，本表冻结"。渲染为灰色小标签 */
        note?: string
        interpretation?: string
        interpretLatest?: (v: number | null) => string
      }
      badge?: string
      chartEvents?: Record<string, (params: any, chart?: any) => void> // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
      /** 最新数据值，用于动态解读 */
      latestValue?: number | null
      /** 隐藏指标解读面板 */
      hideInterpretation?: boolean
      /** 显式指定页面 authMark（用于跨页面复用组件时的权限控制） */
      pageAuthMark?: string // eslint-disable-line vue/require-default-prop -- 可选 prop（undefined 由组件内部处理）
      /** 空数据占位文案（提供后，option 为空时显示该文案而非空白图表） */
      emptyText?: string
    }>(),
    {
      loading: false,
      error: null,
      height: '360px',
      meta: undefined,
      badge: '',
      chartEvents: undefined,
      latestValue: null,
      hideInterpretation: false,
      emptyText: ''
    }
  )

  const emit = defineEmits<{ (e: 'retry'): void }>()

  const viewMode = ref<'chart' | 'table'>('chart')
  const showModal = ref(false)
  const showInterpretation = ref(true)
  const modalContainerRef = ref<HTMLElement>()
  let modalChart: echarts.ECharts | null = null

  const computedHeight = computed(() => props.height)
  const hasChart = computed(() => !!props.option && Object.keys(props.option).length > 0)
  const isEmpty = computed(() => !hasChart.value)

  /** 精确判断 meta 是否有可显示内容（避免空对象 {} 触发空容器渲染） */
  const hasMetaContent = computed(() => {
    const m = props.meta
    if (!m) return false
    return !!(m.frequency || m.source || m.unit || m.updateFrequency || m.note)
  })

  /**
   * 数据最新时间点（从 xAxis.data 最后一项提取），作为 updateFrequency 缺失时的 fallback。
   */
  const lastUpdatedLabel = computed(() => {
    const opt = props.option as Record<string, any> // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
    if (!opt) return ''
    const xAxis = opt.xAxis
    if (!xAxis) return ''
    const axis = Array.isArray(xAxis) ? xAxis.find((a: any) => a?.data?.length) : xAxis // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
    const data: unknown[] = axis?.data ?? []
    if (!data.length) return ''
    const last = data[data.length - 1]
    if (last === null || last === undefined) return ''
    if (typeof last === 'object') return String((last as any).value ?? '') // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
    return String(last)
  })

  // C8 (PR-2): 仅判断 option 是否含有可被转表格的结构（xData + series），
  // 用于控制"切换为表格"按钮的可见性。真正的 rows/cols 计算交给 tableMeta。
  const canHaveTable = computed(() => {
    const opt = props.option as Record<string, any> // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
    if (!opt) return false
    const xData: unknown[] = opt.xAxis?.data ?? opt.xAxis?.[0]?.data ?? []
    const seriesArr: unknown[] = opt.series ?? []
    return xData.length > 0 && seriesArr.length > 0
  })

  // ── 表格数据自动提取 ────────────────────────────────────────
  // C8 (PR-2): 仅在 viewMode === 'table' 时才计算，否则返回空。
  // 这样默认 chart 视图下不会反复重建 rows。
  const tableMeta = computed(() => {
    // 强制依赖追踪
    const mode = viewMode.value
    if (mode !== 'table') return { cols: [] as TableColumn[], rows: [] as TableRow[] }
    const opt = props.option as Record<string, any> // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
    if (!opt) return { cols: [] as TableColumn[], rows: [] as TableRow[] }
    const xData: string[] = opt.xAxis?.data ?? opt.xAxis?.[0]?.data ?? []
    const seriesArr: unknown[] = opt.series ?? []
    if (!xData.length || !seriesArr.length) return { cols: [], rows: [] }

    const cols: TableColumn[] = [{ key: 'date', label: '日期', width: '110', align: 'center' }]
    for (const s of seriesArr) {
      const name = (s as any).name || `系列${cols.length}` // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
      cols.push({ key: name, label: name, minWidth: '100' })
    }

    const rows: TableRow[] = []
    for (let i = 0; i < xData.length; i++) {
      const row: TableRow = { date: xData[i] }
      for (const s of seriesArr) {
        const sn = s as any // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
        const name = sn.name || ''
        const raw = Array.isArray(sn.data) ? sn.data[i] : null
        if (raw == null) row[name] = ''
        else if (Array.isArray(raw))
          row[name] = typeof raw[1] === 'number' ? Number(raw[1].toFixed(2)) : String(raw[1] ?? '')
        else if (typeof raw === 'number') row[name] = raw % 1 === 0 ? raw : Number(raw.toFixed(2))
        else if (typeof raw === 'object' && 'value' in raw) {
          row[name] =
            typeof raw.value === 'number'
              ? raw.value % 1 === 0
                ? raw.value
                : Number(raw.value.toFixed(2))
              : String(raw.value ?? '')
        } else row[name] = String(raw)
      }
      rows.push(row)
    }
    return { cols, rows }
  })

  const tableCols = computed(() => tableMeta.value.cols)
  const tableRows = computed(() => [...tableMeta.value.rows].reverse())

  // ── 视图切换 / 弹窗 ────────────────────────────────────────
  function toggleView() {
    viewMode.value = viewMode.value === 'chart' ? 'table' : 'chart'
  }
  function openModal() {
    showModal.value = true
    nextTick(() => {
      if (!modalContainerRef.value || modalChart) return
      modalChart = echarts.init(modalContainerRef.value)
      if (hasChart.value) {
        // C13 (PR-2): 必须 cloneOption，避免 ECharts 内部修改 props.option
        // 污染父组件的数据，导致原图丢失。
        modalChart.setOption(cloneOptionForModal(props.option), false)
      }
    })
  }
  function closeModalChart() {
    if (modalChart) {
      modalChart.dispose()
      modalChart = null
    }
  }
  watch(showModal, (v) => {
    if (!v) closeModalChart()
  })

  /**
   * C13 (PR-2): 深克隆 option 中可被 ECharts 内部原地修改的数组字段，
   * 防止父组件的 props.option 被修改（这是 PR-1 报告的弹窗数据污染问题）。
   */
  function cloneOptionForModal(opt: EChartsCoreOption): EChartsCoreOption {
    if (!opt || typeof opt !== 'object') return opt
    try {
      return JSON.parse(JSON.stringify(opt)) as EChartsCoreOption
    } catch {
      return opt
    }
  }

  function downloadModalImage() {
    if (!modalChart) return
    try {
      const url = modalChart.getDataURL({
        type: 'png',
        pixelRatio: 2,
        backgroundColor: getCssVar('--default-box-color') || '#fff'
      })
      const a = document.createElement('a')
      a.download = `${props.title || '图表'}_${dayjs().format('YYYYMMDD_HHmmss')}.png`
      a.href = url
      a.click()
    } catch {
      /* ignore */
    }
  }
  function downloadModalCSV() {
    // C8 (PR-2): tableMeta 在 chart 视图下不会计算，这里走 computeTableMeta 按需计算一次。
    const data = computeTableMeta()
    if (!data.cols.length || !data.rows.length) return
    try {
      const header = data.cols.map((c) => c.label).join(',')
      const body = data.rows
        .map((r) => data.cols.map((c) => `"${r[c.key] ?? ''}"`).join(','))
        .join('\n')
      const blob = new Blob(['\uFEFF' + header + '\n' + body], { type: 'text/csv;charset=utf-8' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${props.title || '图表数据'}_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
      a.click()
      URL.revokeObjectURL(url)
    } catch {
      /* ignore */
    }
  }

  /**
   * C8 (PR-2): 不依赖 viewMode 的纯计算函数，供 downloadModalCSV 调用。
   */
  function computeTableMeta(): { cols: TableColumn[]; rows: TableRow[] } {
    const opt = props.option as Record<string, any> // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
    if (!opt) return { cols: [], rows: [] }
    const xData: string[] = opt.xAxis?.data ?? opt.xAxis?.[0]?.data ?? []
    const seriesArr: unknown[] = opt.series ?? []
    if (!xData.length || !seriesArr.length) return { cols: [], rows: [] }
    const cols: TableColumn[] = [{ key: 'date', label: '日期', width: '110', align: 'center' }]
    for (const s of seriesArr) {
      const name = (s as any).name || `系列${cols.length}` // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
      cols.push({ key: name, label: name, minWidth: '100' })
    }
    const rows: TableRow[] = []
    for (let i = 0; i < xData.length; i++) {
      const row: TableRow = { date: xData[i] }
      for (const s of seriesArr) {
        const sn = s as any // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
        const name = sn.name || ''
        const raw = Array.isArray(sn.data) ? sn.data[i] : null
        if (raw == null) row[name] = ''
        else if (Array.isArray(raw))
          row[name] = typeof raw[1] === 'number' ? Number(raw[1].toFixed(2)) : String(raw[1] ?? '')
        else if (typeof raw === 'number') row[name] = raw % 1 === 0 ? raw : Number(raw.toFixed(2))
        else if (typeof raw === 'object' && 'value' in raw) {
          row[name] =
            typeof raw.value === 'number'
              ? raw.value % 1 === 0
                ? raw.value
                : Number(raw.value.toFixed(2))
              : String(raw.value ?? '')
        } else row[name] = String(raw)
      }
      rows.push(row)
    }
    return { cols, rows }
  }

  defineExpose({ viewMode, tableMeta })
</script>

<style lang="scss">
  /**
 * 全局可复用样式（不 scoped，方便 cattle/macro 现有覆盖）
 * 命名空间：.mac-xxx (market analysis chart)
 */

  /* ── 图表卡片 ── */
  .mac-chart-card {
    position: relative;
    display: flex;
    flex-direction: column;
    padding: var(--space-4, 16px);
    background: var(--default-box-color, #fff);
    border: 1px solid var(--default-border, #ebeef5);
    border-radius: var(--radius-lg, 12px);
    transition:
      box-shadow 0.2s ease,
      border-color 0.2s ease;
  }

  .mac-chart-card:hover {
    box-shadow: var(--shadow-sm);
  }

  .mac-chart-card__header {
    display: flex;
    flex-shrink: 0;
    gap: 8px;
    align-items: flex-start;
    justify-content: space-between;

    /* 确保标题区域与下方图表有足够间距，避免重叠 */
    min-height: fit-content;
    margin-bottom: var(--space-4, 16px);
  }

  .mac-chart-card__title-group {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
  }

  .mac-chart-card__title {
    display: flex;
    gap: 6px;
    align-items: center;
    margin: 0;
    font-size: 15px;
    font-weight: 600;
    color: var(--text-primary, #303133);
  }

  .mac-chart-card__badge {
    display: inline-flex;
    align-items: center;
    padding: 1px 6px;
    font-size: 11px;
    font-weight: 500;
    color: var(--art-primary, #5b8def);
    background: var(--art-primary-10, rgb(91 141 239 / 10%));
    border-radius: var(--radius-xs, 4px);
  }

  .mac-chart-card__meta {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    font-size: 11px;
    line-height: 1.4;
    color: var(--text-secondary, #909399);
  }

  .mac-chart-card__meta span {
    white-space: nowrap;
  }

  .mac-chart-card__meta-note {
    display: inline-flex;
    align-items: center;
    padding: 0 6px;
    font-size: 11px;
    color: #b88230;
    white-space: nowrap;
    background: #fdf6ec;
    border: 1px solid #faecd8;
    border-radius: var(--radius-xs, 4px);
  }

  .mac-meta-tag {
    display: inline-flex;
    align-items: center;
    padding: 1px 8px;
    font-size: 12px;
    color: var(--text-muted, #909399);
    white-space: nowrap;
    background: var(--bg-secondary, #f5f7fa);
    border: 1px solid var(--default-border, #ebeef5);
    border-radius: var(--radius-sm, 4px);
  }

  .mac-chart-card__title-extra {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-right: 8px;
    margin-left: auto;
  }

  .mac-chart-card__actions {
    display: flex;
    gap: 4px;
    align-items: center;
    opacity: 0;
    transition: opacity 0.2s ease;
  }

  .mac-chart-card:hover .mac-chart-card__actions,
  .mac-chart-card:focus-within .mac-chart-card__actions {
    opacity: 1;
  }

  .mac-icon-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    padding: 0;
    color: var(--text-muted, #909399);
    cursor: pointer;
    background: var(--default-box-color, #fff);
    border: 1px solid var(--default-border, #ebeef5);
    border-radius: var(--radius-sm, 6px);
    transition:
      color 0.2s,
      border-color 0.2s,
      background 0.2s;
  }

  .mac-icon-btn:hover {
    color: var(--art-primary, #5b8def);
    background: var(--art-primary-10, rgb(91 141 239 / 6%));
    border-color: var(--art-primary, #5b8def);
  }

  .mac-chart-card__skeleton,
  .mac-chart-card__body,
  .mac-chart-card__table,
  .mac-chart-card__empty {
    flex-shrink: 0;
    width: 100%;
  }

  .mac-chart-card__controls {
    flex-shrink: 0;
    padding-bottom: 12px;
    margin-bottom: 12px;
    border-bottom: 1px dashed var(--default-border, #ebeef5);
  }

  .mac-chart-card__body {
    /* 确保 ECharts 实例与上方标题区域有足够间距 */
    padding-top: var(--space-1, 4px);
  }

  .mac-chart-card__empty {
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .mac-chart-card__empty-text {
    font-size: 14px;
    color: var(--text-muted, #999);
  }

  .mac-chart-card__modal-body {
    width: 100%;
    height: 70vh;
    min-height: 400px;
  }

  .mac-chart-card__modal-footer {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: flex-end;
  }

  @media (width <= 767.98px) {
    .mac-chart-card {
      padding: 12px;
    }

    .mac-chart-card__title {
      font-size: 14px;
    }
  }

  /* ── 指标解读 ── */
  .mac-chart-card__interpretation {
    padding-top: 8px;
    margin-top: 8px;
    border-top: 1px dashed var(--default-border, #ebeef5);
  }

  .mac-chart-card__interpretation-toggle {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    padding: 2px 0;
    font-size: 12px;
    color: var(--text-muted, #909399);
    cursor: pointer;
    background: none;
    border: none;
    transition: color 0.2s;

    &:hover {
      color: var(--art-primary, #5b8def);
    }

    svg {
      transition: transform 0.2s;

      &.is-expanded {
        transform: rotate(180deg);
      }
    }
  }

  .mac-chart-card__interpretation-body {
    padding: 10px 12px;
    margin-top: 6px;
    font-size: 12px;
    line-height: 1.7;
    color: var(--text-secondary, #606266);
    background: var(--bg-secondary, #f5f7fa);
    border-left: 3px solid var(--art-primary, #5b8def);
    border-radius: 0 var(--radius-sm, 6px) var(--radius-sm, 6px) 0;

    p {
      margin: 0;
    }

    p + p {
      padding-top: 8px;
      margin-top: 8px;
      border-top: 1px dashed var(--default-border, #ebeef5);
    }
  }

  .mac-chart-card__interpretation-dynamic {
    font-weight: 500;
    color: var(--art-primary, #5b8def);
  }
</style>
