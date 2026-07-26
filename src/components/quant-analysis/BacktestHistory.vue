<template>
  <el-drawer
    v-model="visible"
    title="回测历史"
    direction="rtl"
    size="560px"
    :before-close="handleClose"
  >
    <div class="history-container">
      <div class="history-toolbar">
        <div>
          <strong>{{ backtestStore.sortedBacktestHistory.length }} 条记录</strong>
          <p>支持参数快照、数据源溯源、一键复现与导出。</p>
        </div>
        <div class="toolbar-right">
          <template v-if="selectedDeleteIds.length > 0">
            <el-button size="small" type="danger" @click="handleBatchDelete">
              <i class="ri-delete-bin-line"></i>
              批量删除（{{ selectedDeleteIds.length }}）
            </el-button>
            <el-button size="small" @click="selectedDeleteIds = []"> 取消选择 </el-button>
          </template>
          <el-button
            size="small"
            :disabled="backtestStore.sortedBacktestHistory.length === 0"
            @click="handleExport"
          >
            <i class="ri-download-line"></i>
            导出
          </el-button>
          <el-button
            size="small"
            :disabled="backtestStore.sortedBacktestHistory.length === 0"
            @click="handleClear"
          >
            <i class="ri-delete-bin-line"></i>
            清空
          </el-button>
        </div>
      </div>

      <div v-if="showExportMenu" class="export-menu">
        <el-button size="small" @click="exportData('csv')">导出 CSV</el-button>
        <el-button size="small" @click="exportData('json')">导出 JSON</el-button>
        <el-button size="small" @click="showExportMenu = false">取消</el-button>
      </div>

      <div v-if="backtestStore.sortedBacktestHistory.length > 0" class="history-list">
        <article v-for="record in enrichedHistory" :key="record.id" class="history-item glass-card">
          <div class="item-header">
            <el-checkbox
              v-if="selectedDeleteIds.length > 0"
              v-model="record._selected"
              class="item-checkbox"
              @change="(val: boolean) => toggleDeleteSelect(record.id, val)"
            />
            <div>
              <div class="item-title">
                <strong class="strategy-name">{{ record.strategyName }}</strong>
                <el-tag size="small" :type="getAssetTagType(record.assetType)">{{
                  getAssetLabel(record.assetType)
                }}</el-tag>
                <el-tag size="small" effect="dark">{{ record.runMode }}</el-tag>
              </div>
              <p class="item-subtitle"
                >{{ record.stockName || record.stockCode }} · {{ record.startDate }} ~
                {{ record.endDate }}</p
              >
            </div>
            <div class="item-actions">
              <el-button size="small" circle @click="handleAnalyze(record)">
                <i class="ri-line-chart-line"></i>
              </el-button>
              <el-button size="small" circle type="primary" plain @click="handleReplay(record)">
                <i class="ri-refresh-line"></i>
              </el-button>
              <el-button size="small" circle @click="handleDelete(record.id)">
                <i class="ri-close-line"></i>
              </el-button>
            </div>
          </div>

          <div class="item-metrics">
            <div class="metric positive">
              <span class="metric-label">收益率</span>
              <span class="metric-value">{{ formatReturn(record.totalReturn) }}</span>
            </div>
            <div class="metric danger">
              <span class="metric-label">最大回撤</span>
              <span class="metric-value">{{ formatReturn(record.maxDrawdown) }}</span>
            </div>
            <div class="metric">
              <span class="metric-label">夏普比率</span>
              <span class="metric-value">{{ record.sharpeRatio.toFixed(2) }}</span>
            </div>
            <div class="metric">
              <span class="metric-label">胜率</span>
              <span class="metric-value">{{ (record.winRate * 100).toFixed(1) }}%</span>
            </div>
          </div>

          <div class="trace-grid">
            <div class="trace-card">
              <span class="trace-card__label">数据源溯源</span>
              <strong>{{ record.trace.dataSource }}</strong>
              <small>{{ record.trace.strategyId }}</small>
            </div>
            <div class="trace-card">
              <span class="trace-card__label">参数快照</span>
              <strong>{{ record.trace.snapshotTitle }}</strong>
              <small>{{ record.trace.snapshotText }}</small>
            </div>
            <div class="trace-card">
              <span class="trace-card__label">创建时间</span>
              <strong>{{ formatTime(record.createdAt) }}</strong>
              <small>{{ record.createdAt }}</small>
            </div>
          </div>

          <div class="item-footer">
            <span v-if="record.note" class="note">{{ record.note }}</span>
            <span class="created-time">{{ formatTime(record.createdAt) }}</span>
          </div>
        </article>
      </div>

      <QuantEmptyState
        v-else
        type="history"
        title="暂无回测历史"
        description="开始第一次回测后，可在这里查看溯源信息并一键复现。"
        show-default-action
        primary-action="开始回测"
        @primary-action="handleStartBacktest"
      />
    </div>
  </el-drawer>
</template>

<script setup lang="ts">
  // @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
  import { computed, ref, onMounted, watch } from 'vue'
  import { ElMessage, ElMessageBox } from '@/utils/element'
  import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
  import { useQuantStrategyStore } from '@/store/modules/quant-strategy'
  import { useQuantBacktestStore } from '@/store/modules/quant-backtest'
  import { useQuantSharedStore } from '@/store/modules/quant-shared'
  import type { BacktestResult, AssetType } from '@/types/quant-analysis'
  import QuantEmptyState from './QuantEmptyState.vue'

  const props = defineProps<{
    modelValue: boolean
  }>()

  const emit = defineEmits<{
    'update:modelValue': [value: boolean]
    'start-backtest': []
    'show-evaluation': []
    'replay-record': [record: BacktestResult]
  }>()

  const dsStore = useQuantDataSourceStore()
  const strategyStore = useQuantStrategyStore()
  const backtestStore = useQuantBacktestStore()
  const sharedStore = useQuantSharedStore()
  const showExportMenu = ref(false)

  const visible = computed({
    get: () => props.modelValue,
    set: (val) => emit('update:modelValue', val)
  })

  const enrichedHistory = computed(() =>
    backtestStore.sortedBacktestHistory.map((record) => {
      const mode = record.stockCode.includes(',') ? '批量回测' : '单次回测'
      const inferredDataSource = record.note?.includes('csv')
        ? 'CSV / 本地文件'
        : dsStore.activeDataSource === 'xtquant'
          ? 'xtquant / QMT'
          : 'akshare / 系统行情'
      return {
        ...record,
        _selected: false,
        runMode: mode,
        trace: {
          dataSource: inferredDataSource,
          strategyId: record.strategyType,
          snapshotTitle: `${record.stockCode} · ${record.startDate}`,
          snapshotText: `初始资金 ${sharedStore.sharedBacktestParams.initialCapital.toLocaleString()} / 周期 ${sharedStore.sharedBacktestParams.period}`
        }
      }
    })
  )

  const getAssetLabel = (asset: AssetType) =>
    ({ stock: '股票', futures: '期货', options: '期权' })[asset]
  const getAssetTagType = (asset: AssetType) =>
    (({ stock: 'info', futures: 'warning', options: 'success' }) as const)[asset]
  const formatReturn = (value: number) => `${value >= 0 ? '+' : ''}${(value * 100).toFixed(2)}%`

  const formatTime = (time: string) => {
    const date = new Date(time)
    const diff = Date.now() - date.getTime()
    if (diff < 60_000) return '刚刚'
    if (diff < 3_600_000) return `${Math.floor(diff / 60_000)} 分钟前`
    if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)} 小时前`
    return date.toLocaleDateString('zh-CN')
  }

  const handleClose = () => {
    visible.value = false
  }

  const handleDelete = async (id: string) => {
    try {
      await ElMessageBox.confirm('确定要删除这条回测记录吗？', '确认删除', {
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        type: 'warning'
      })
      backtestStore.deleteBacktestRecord(id)
      ElMessage.success('删除成功')
    } catch (error: unknown) {
      console.error('[BacktestHistory->handleDelete] error:', error)
      // ignore
    }
  }

  // ── 批量删除（P3-6 新增）──
  const selectedDeleteIds = ref<string[]>([])

  function toggleDeleteSelect(id: string, selected: boolean) {
    if (selected) {
      if (!selectedDeleteIds.value.includes(id)) {
        selectedDeleteIds.value.push(id)
      }
    } else {
      selectedDeleteIds.value = selectedDeleteIds.value.filter((sid) => sid !== id)
    }
  }

  async function handleBatchDelete() {
    if (selectedDeleteIds.value.length === 0) return
    try {
      await ElMessageBox.confirm(
        `确定要删除选中的 ${selectedDeleteIds.value.length} 条回测记录吗？`,
        '批量删除',
        { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
      )
      for (const id of selectedDeleteIds.value) {
        backtestStore.deleteBacktestRecord(id)
      }
      ElMessage.success(`已删除 ${selectedDeleteIds.value.length} 条记录`)
      selectedDeleteIds.value = []
    } catch (error: unknown) {
      console.error('[BacktestHistory->handleBatchDelete] error:', error)
      // ignore
    }
  }

  const handleClear = async () => {
    try {
      await ElMessageBox.confirm('确定要清空所有回测历史吗？此操作不可恢复。', '确认清空', {
        confirmButtonText: '清空',
        cancelButtonText: '取消',
        type: 'warning'
      })
      backtestStore.clearBacktestHistory()
      ElMessage.success('已清空历史记录')
    } catch (error: unknown) {
      console.error('[BacktestHistory->handleClear] error:', error)
      // ignore
    }
  }

  const handleExport = () => {
    showExportMenu.value = true
  }

  const exportData = (format: 'csv' | 'json') => {
    const data = backtestStore.exportBacktestHistory(format)
    if (!data) {
      ElMessage.warning('暂无数据可导出')
      return
    }
    const blob = new Blob([data], {
      type: format === 'json' ? 'application/json' : 'text/csv;charset=utf-8'
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `backtest_history_${Date.now()}.${format}`
    link.click()
    URL.revokeObjectURL(url)
    ElMessage.success(`已导出 ${format.toUpperCase()} 文件`)
    showExportMenu.value = false
  }

  const handleAnalyze = (record: BacktestResult) => {
    sharedStore.setEvalDataFromBacktest(record.id)
    sharedStore.setLastBacktestResult(record)
    visible.value = false
    emit('show-evaluation')
  }

  const handleReplay = (record: BacktestResult) => {
    strategyStore.setSelectedResearchStrategy(record.strategyType)
    sharedStore.updateSharedBacktestParams({
      startDate: record.startDate,
      endDate: record.endDate
    })
    dsStore.setActiveAsset(record.assetType)
    visible.value = false
    emit('replay-record', record)
    ElMessage.success('已回填该条记录，可直接重新执行回测')
  }

  const handleStartBacktest = () => {
    visible.value = false
    emit('start-backtest')
  }

  onMounted(() => {
    void backtestStore.loadBacktestHistory()
  })

  watch(
    () => props.modelValue,
    (val) => {
      if (val) {
        void backtestStore.loadBacktestHistory()
      }
    }
  )
</script>

<style scoped lang="scss">
  .history-container {
    display: flex;
    flex-direction: column;
    height: 100%;
  }

  .history-toolbar {
    display: flex;
    gap: 16px;
    align-items: flex-start;
    justify-content: space-between;
    padding-bottom: 16px;
    margin-bottom: 16px;
    border-bottom: 1px solid rgb(255 255 255 / 8%);

    p {
      margin: 6px 0 0;
      font-size: 12px;
      color: var(--art-gray-600);
    }
  }

  .toolbar-right,
  .item-actions,
  .item-title,
  .item-metrics,
  .trace-grid {
    display: flex;
    gap: 10px;
  }

  .export-menu {
    display: flex;
    gap: 8px;
    margin-bottom: 14px;
  }

  .history-list {
    display: flex;
    flex-direction: column;
    gap: 14px;
    overflow-y: auto;
  }

  .history-item {
    padding: 16px;
    background: linear-gradient(180deg, rgb(248 250 252 / 80%), rgb(241 245 249 / 60%));
    border: 1px solid rgb(148 163 184 / 14%);
    border-radius: var(--radius-xl);

    html.dark & {
      background: linear-gradient(180deg, rgb(255 255 255 / 4%), rgb(15 23 42 / 3%));
      border-color: rgb(255 255 255 / 8%);
    }
  }

  .item-header,
  .item-footer {
    display: flex;
    gap: 12px;
    justify-content: space-between;
  }

  .item-subtitle,
  .note,
  .created-time,
  .trace-card small {
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .item-metrics {
    flex-wrap: wrap;
    margin: 14px 0;
  }

  .metric {
    min-width: 96px;
    padding: 10px 12px;
    background: rgb(241 245 249 / 60%);
    border-radius: 12px;

    html.dark & {
      background: rgb(15 23 42 / 8%);
    }
  }

  .metric-label {
    display: block;
    font-size: 11px;
    color: var(--art-gray-600);
  }

  .metric-value {
    font-size: 18px;
    font-weight: 700;
    color: var(--art-gray-900);
  }

  .metric.positive .metric-value {
    color: var(--art-error);
  }

  .metric.danger .metric-value {
    color: var(--art-success);
  }

  .trace-grid {
    flex-wrap: wrap;
  }

  .trace-card {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: 4px;
    min-width: 140px;
    padding: 12px;
    background: rgb(255 255 255 / 4%);
    border: 1px solid rgb(255 255 255 / 6%);
    border-radius: var(--radius-lg);
  }

  .trace-card__label {
    font-size: 11px;
    color: var(--art-gray-500);
  }

  @media (width <= 720px) {
    .history-toolbar,
    .item-header,
    .item-footer {
      flex-direction: column;
    }
  }
</style>
