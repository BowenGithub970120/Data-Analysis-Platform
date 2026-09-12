<template>
  <div class="ctc-card">
    <!-- 左上角切换按钮 -->
    <button
      class="ctc-toggle"
      :title="viewMode === 'chart' ? '切换为表格' : '切换为图表'"
      @click="viewMode = viewMode === 'chart' ? 'table' : 'chart'"
    >
      <!-- 表格图标 -->
      <svg
        v-if="viewMode === 'chart'"
        viewBox="0 0 24 24"
        width="16"
        height="16"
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
        width="16"
        height="16"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
      >
        <polyline points="3 17 9 11 13 15 21 5" />
        <polyline points="17 5 21 5 21 9" />
      </svg>
    </button>

    <!-- 图表模式 -->
    <div v-show="viewMode === 'chart'" class="ctc-chart">
      <LazyChart
        ref="chartRef"
        :option="option"
        :height="height"
        :chart-events="chartEvents"
        :table-data="{ rows: tableMeta.rows, cols: tableCols }"
      />
    </div>

    <!-- 表格模式 -->
    <div v-show="viewMode === 'table'" class="ctc-table-wrap">
      <ElTable
        v-if="tableRows.length"
        :data="tableRows"
        stripe
        border
        size="small"
        max-height="420"
        @cell-click="handleCellClick"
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
        >
          <template #default="{ row }">
            <span
              :class="{
                'ctc-cell--date': col.key === 'date',
                'ctc-cell--expandable': isExpandableCell(col.key, row.date)
              }"
            >
              {{ row[col.key] }}
              <i
                v-if="isExpandableCell(col.key, row.date) && hasBreakdown(row.date)"
                class="ri:search-2-line ctc-cell__icon"
                title="点击展开「其他」明细"
              />
            </span>
          </template>
        </ElTableColumn>
      </ElTable>
      <div v-else class="ctc-empty">暂无数据</div>
    </div>

    <!-- 「其他」分组明细弹窗（点击单元格时展示） -->
    <ElDialog
      v-model="expandDialogVisible"
      :title="`「其他」分组明细 — ${expandDialogDate || ''}`"
      width="480px"
      :close-on-click-modal="true"
      append-to-body
      destroy-on-close
    >
      <div v-if="expandDialogItems.length" class="ctc-expand-list">
        <div v-for="(item, idx) in expandDialogItems" :key="item.name" class="ctc-expand-row">
          <span class="ctc-expand-rank">#{{ idx + 1 }}</span>
          <span class="ctc-expand-name">{{ item.name }}</span>
          <span class="ctc-expand-value">{{ formatValue(item.value) }}</span>
        </div>
      </div>
      <div v-else class="ctc-empty">当月「其他」分组无明细数据</div>
      <template #footer>
        <ElButton size="small" @click="expandDialogVisible = false">关闭</ElButton>
      </template>
    </ElDialog>

    <!-- 图表放大弹窗由 LazyChart 内置处理，无需额外弹窗 -->
  </div>
</template>

<script setup lang="ts">
  /**
   * ChartTableCard — macro-analysis 四件套卡片（共享版）
   *
   * 从 macro-analysis/components/ChartTableCard.vue 下沉至 _shared/chart-kit/，
   * 内含：放大弹窗（LazyChart）/ 导出 PNG / 导出 CSV / 图表表格切换。
   * props/events/expose 契约与原实现保持一致（含 expandableKey「其他」二次展开）。
   */
  import { ref, computed } from 'vue'
  import LazyChart from './LazyChart.vue'

  interface BreakdownItem {
    name: string
    value: number
  }

  const props = withDefaults(
    defineProps<{
      option: Record<string, unknown>
      height?: number // eslint-disable-line vue/require-default-prop -- 可选 prop（undefined 由组件内部处理）
      chartEvents?: Record<string, (params: any, chart: any) => void> // eslint-disable-line @typescript-eslint/no-explicit-any, vue/require-default-prop -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
      /** 需要支持「二次展开」的列名（如 "其他"）；留空则禁用展开 */
      expandableKey?: string
      /** 给定日期，返回该日期下「其他」分组包含的明细项（按值降序） */
      breakdownProvider?: (date: string) => BreakdownItem[]
    }>(),
    {
      expandableKey: '',
      breakdownProvider: undefined
    }
  )

  const viewMode = ref<'chart' | 'table'>('chart')
  const chartRef = ref<InstanceType<typeof LazyChart> | null>(null)

  async function getDataURL(): Promise<string | null> {
    return chartRef.value?.getDataURL() ?? null
  }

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

  /** 从 ECharts option 中自动提取表格数据 */
  const tableMeta = computed(() => {
    const opt = props.option as Record<string, any> // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态边界：echarts 事件/运行时结构未知（ADR-003）
    if (!opt) return { cols: [] as TableColumn[], rows: [] as TableRow[] }

    // 提取 x 轴标签（日期）
    const xData: string[] = opt.xAxis?.data ?? opt.xAxis?.[0]?.data ?? []

    // 提取 series
    const seriesArr = (opt.series ?? []) as Record<string, unknown>[]
    if (!xData.length || !seriesArr.length) {
      return { cols: [] as TableColumn[], rows: [] as TableRow[] }
    }

    // 列定义
    const cols: TableColumn[] = [{ key: 'date', label: '日期', width: '110', align: 'center' }]
    for (const s of seriesArr) {
      const name = String(s.name || `系列${cols.length}`)
      cols.push({ key: name, label: name, minWidth: '100' })
    }

    // 行数据
    const rows: TableRow[] = []
    for (let i = 0; i < xData.length; i++) {
      const row: TableRow = { date: xData[i] }
      for (const s of seriesArr) {
        const name = String(s.name || `系列${cols.length}`)
        const raw = Array.isArray(s.data) ? s.data[i] : null
        if (raw === null || raw === undefined) {
          row[name] = ''
        } else if (Array.isArray(raw)) {
          // scatter 数据 [x, y]
          row[name] = typeof raw[1] === 'number' ? raw[1].toFixed(2) : String(raw[1] ?? '')
        } else if (typeof raw === 'number') {
          row[name] = raw % 1 === 0 ? raw : Number(raw.toFixed(2))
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

  defineExpose({ getDataURL, tableMeta })

  // ==================== 「其他」单元格二次展开 ====================

  const expandDialogVisible = ref(false)
  const expandDialogDate = ref('')
  const expandDialogItems = ref<BreakdownItem[]>([])

  function isExpandableCell(colKey: string, _date: string): boolean {
    return !!props.expandableKey && colKey === props.expandableKey
  }

  /** 二次展开：仅在有明细数据时显示眼睛图标 */
  function hasBreakdown(date: string): boolean {
    if (!props.breakdownProvider) return false
    return props.breakdownProvider(date).length > 0
  }

  function handleCellClick(row: TableRow, column: { key?: string; label?: string }) {
    if (!props.expandableKey || column.key !== props.expandableKey) return
    if (!props.breakdownProvider) return
    const date = String(row.date)
    const items = props.breakdownProvider(date)
    if (!items.length) return
    expandDialogDate.value = date
    expandDialogItems.value = items
    expandDialogVisible.value = true
  }

  function formatValue(v: number): string {
    if (v == null || isNaN(Number(v))) return '-'
    const n = Number(v)
    return n % 1 === 0 ? String(n) : n.toFixed(2)
  }
</script>

<style scoped lang="scss">
  .ctc-card {
    position: relative;
  }

  .ctc-toggle {
    position: absolute;
    top: 6px;
    left: 6px;
    z-index: 10;
    display: flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    padding: 0;
    color: #606266;
    cursor: pointer;
    background: rgb(255 255 255 / 90%);
    border: 1px solid #dcdfe6;
    border-radius: 6px;
    opacity: 0.5;
    transition: opacity 0.2s;

    svg {
      display: block;
    }

    &:hover {
      opacity: 1;
    }
  }

  .ctc-card:hover .ctc-toggle {
    opacity: 0.85;
  }

  .ctc-chart {
    width: 100%;
  }

  .ctc-table-wrap {
    min-height: 200px;
  }

  .ctc-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    font-size: 14px;
    color: #c0c4cc;
  }

  .ctc-cell--date {
    font-weight: 600;
    color: var(--el-text-color-primary);
    white-space: nowrap;
  }

  .ctc-cell--expandable {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    color: var(--el-color-primary);
    text-decoration: underline dotted;
    text-underline-offset: 2px;
    cursor: pointer;

    &:hover {
      color: var(--el-color-primary-light-3);
    }
  }

  .ctc-cell__icon {
    font-size: 13px;
    color: var(--el-text-color-placeholder);
  }

  .ctc-expand-list {
    display: flex;
    flex-direction: column;
    gap: 6px;
    max-height: 50vh;
    overflow-y: auto;
  }

  .ctc-expand-row {
    display: grid;
    grid-template-columns: 36px 1fr 110px;
    gap: 12px;
    align-items: center;
    padding: 6px 8px;
    font-size: 13px;
    background: var(--art-gray-100);
    border-radius: 6px;

    html.dark & {
      background: rgb(31 41 55 / 60%);
    }
  }

  .ctc-expand-rank {
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--el-text-color-placeholder);
  }

  .ctc-expand-name {
    overflow: hidden;
    color: var(--el-text-color-primary);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .ctc-expand-value {
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--el-text-color-primary);
    text-align: right;
  }
</style>
