<template>
  <ErrorBoundary fallback-title="回测对比图表加载失败">
    <div class="comparison-panel">
      <!-- 工具栏 -->
      <div class="glass-card cp-toolbar">
        <div class="cp-toolbar__left">
          <h3 class="cp-toolbar__title"><i class="ri-git-compare-line"></i> 回测对比</h3>
          <el-tag type="info" size="small">{{ comparisons.length }} 个对比</el-tag>
        </div>
        <el-button type="primary" size="small" @click="showCreateDialog = true">
          <i class="ri-add-line"></i> 新建对比
        </el-button>
      </div>

      <!-- 对比列表 -->
      <div v-if="!currentComparison" class="glass-card">
        <el-table v-loading="loading" :data="comparisons" stripe size="small">
          <el-table-column prop="name" label="对比名称" min-width="180">
            <template #default="{ row }">
              <span class="cp-link" @click="openComparison(row as any)">{{ row.name }}</span>
            </template>
          </el-table-column>
          <el-table-column label="关联回测" width="110" align="center">
            <template #default="{ row }">
              <el-tag size="small" type="info">{{ row.backtest_task_ids?.length || 0 }} 个</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="类型" width="90" align="center">
            <template #default="{ row }">
              <el-tag size="small" :type="row.comparison_type === 'full' ? 'warning' : 'info'">
                {{ row.comparison_type === 'full' ? '完整' : '指标' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="收藏" width="65" align="center">
            <template #default="{ row }">
              <el-icon
                :class="row.is_favorite ? 'cp-star is-active' : 'cp-star'"
                @click="handleToggleFavorite(row.id)"
              >
                <StarFilled />
              </el-icon>
            </template>
          </el-table-column>
          <el-table-column label="更新时间" width="165">
            <template #default="{ row }">
              <span class="cp-time">{{ formatTime(row.updated_at) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="140" fixed="right">
            <template #default="{ row }">
              <el-button size="small" type="primary" text @click="openComparison(row as any)"
                >查看</el-button
              >
              <el-popconfirm title="确定删除此对比？" @confirm="handleDelete(row.id)">
                <template #reference>
                  <el-button size="small" type="danger" text>删除</el-button>
                </template>
              </el-popconfirm>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 对比详情 -->
      <template v-if="currentComparison">
        <div class="glass-card cp-detail-header">
          <div class="cp-detail-header__left">
            <el-button :icon="ArrowLeft" size="small" @click="currentComparison = null"
              >返回列表</el-button
            >
            <span class="cp-detail-header__name">{{ currentComparison.name }}</span>
            <el-tag size="small" type="info"
              >{{ currentComparison.backtest_task_ids?.length || 0 }} 个回测</el-tag
            >
          </div>
          <el-button size="small" type="success" plain @click="syncDataFromBacktests">
            <i class="ri-refresh-line"></i> 同步数据
          </el-button>
        </div>

        <el-tabs v-model="detailTab" type="border-card" class="cp-detail-tabs">
          <el-tab-pane label="指标对比" name="metrics">
            <div class="glass-card">
              <div ref="metricsTableRef" style="width: 100%"></div>
              <div v-if="!hasMetricsData" class="cp-empty">
                <i class="ri-bar-chart-grouped-line"></i>
                <p>暂无指标数据，请点击「同步数据」从关联的回测结果拉取</p>
              </div>
            </div>
          </el-tab-pane>

          <el-tab-pane label="资金曲线" name="equity">
            <div class="glass-card">
              <div ref="equityChartRef" style="width: 100%; height: 420px"></div>
              <div v-if="!hasEquityData" class="cp-empty">
                <i class="ri-line-chart-line"></i>
                <p>暂无资金曲线数据</p>
              </div>
            </div>
          </el-tab-pane>

          <el-tab-pane label="回撤曲线" name="drawdown">
            <div class="glass-card">
              <div ref="drawdownChartRef" style="width: 100%; height: 300px"></div>
              <div v-if="!hasDrawdownData" class="cp-empty">
                <i class="ri-arrow-down-line"></i>
                <p>暂无回撤数据</p>
              </div>
            </div>
          </el-tab-pane>

          <el-tab-pane label="交易记录" name="trades">
            <div class="glass-card">
              <div ref="tradesTableRef" style="width: 100%"></div>
              <div v-if="!hasTradesData" class="cp-empty">
                <i class="ri-list-ordered"></i>
                <p>暂无交易数据</p>
              </div>
            </div>
          </el-tab-pane>
        </el-tabs>
      </template>

      <!-- 新建对比对话框 -->
      <el-dialog v-model="showCreateDialog" title="新建回测对比" width="500px">
        <el-form :model="createForm" label-width="100px">
          <el-form-item label="对比名称" required>
            <el-input
              v-model="createForm.name"
              placeholder="如：双均线 vs 布林带"
              maxlength="200"
              show-word-limit
            />
          </el-form-item>
          <el-form-item label="描述">
            <el-input
              v-model="createForm.description"
              type="textarea"
              :rows="2"
              placeholder="可选描述"
            />
          </el-form-item>
          <el-form-item label="对比类型">
            <el-radio-group v-model="createForm.comparison_type">
              <el-radio value="metrics">仅指标</el-radio>
              <el-radio value="full">完整对比（含图表）</el-radio>
            </el-radio-group>
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="showCreateDialog = false">取消</el-button>
          <el-button type="primary" :loading="creating" @click="handleCreate">创建</el-button>
        </template>
      </el-dialog>
    </div>
  </ErrorBoundary>
</template>

<script setup lang="ts">
  import { ref, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
  import { ArrowLeft, StarFilled } from '@element-plus/icons-vue'
  import { ElMessage } from '@/utils/element'
  import { echarts, type SeriesOption } from '@/plugins/echarts'
  import { comparisonApi } from '@/api/quant/comparison'
  import type { ComparisonItem } from '@/api/quant/comparison'
  import ErrorBoundary from '@/components/core/feedback/ErrorBoundary.vue'

  const loading = ref(false)
  const creating = ref(false)
  const showCreateDialog = ref(false)
  const comparisons = ref<ComparisonItem[]>([])
  const currentComparison = ref<ComparisonItem | null>(null)
  const detailTab = ref('metrics')

  // 创建表单
  const createForm = ref({
    name: '',
    description: '',
    comparison_type: 'full'
  })

  // Chart refs
  const metricsTableRef = ref<HTMLElement | null>(null)
  const equityChartRef = ref<HTMLElement | null>(null)
  const drawdownChartRef = ref<HTMLElement | null>(null)
  const tradesTableRef = ref<HTMLElement | null>(null)
  let metricsTableChart: echarts.ECharts | null = null
  let equityChart: echarts.ECharts | null = null
  let drawdownChart: echarts.ECharts | null = null
  let tradesTableChart: echarts.ECharts | null = null

  // 数据可用性判断
  const hasMetricsData = computed(() => {
    if (!currentComparison.value) return false
    const d = currentComparison.value.comparison_data?.metrics_comparison
    return d && Object.keys(d).length > 0
  })
  const hasEquityData = computed(() => {
    if (!currentComparison.value) return false
    const d = currentComparison.value.comparison_data?.equity_comparison
    return d && Object.keys(d).length > 0
  })
  const hasDrawdownData = computed(() => {
    if (!currentComparison.value) return false
    const d = currentComparison.value.comparison_data?.drawdown_comparison
    return d && Object.keys(d).length > 0
  })
  const hasTradesData = computed(() => {
    if (!currentComparison.value) return false
    const d = currentComparison.value.comparison_data?.trades_comparison
    return d && Object.keys(d).length > 0
  })

  function formatTime(iso: string) {
    try {
      return new Date(iso).toLocaleString('zh-CN')
    } catch (error: unknown) {
      console.error('[ComparisonPanel->formatTime] error:', error)
      return iso
    }
  }

  // ── CRUD ────────────────────────────────────────────────────────────────────

  async function loadList() {
    loading.value = true
    try {
      const res = await comparisonApi.list({ limit: 100 })
      comparisons.value = res.items
    } catch (error: unknown) {
      console.error('[ComparisonPanel->res] error:', error)
      // silent
    } finally {
      loading.value = false
    }
  }

  async function handleCreate() {
    if (!createForm.value.name.trim()) {
      ElMessage.warning('请输入对比名称')
      return
    }
    creating.value = true
    try {
      await comparisonApi.create({
        name: createForm.value.name,
        description: createForm.value.description,
        comparison_type: createForm.value.comparison_type
      })
      ElMessage.success('创建成功')
      showCreateDialog.value = false
      createForm.value = { name: '', description: '', comparison_type: 'full' }
      await loadList()
    } catch (e: unknown) {
      ElMessage.error(`创建失败: ${e instanceof Error ? e.message : e}`)
    } finally {
      creating.value = false
    }
  }

  async function handleDelete(id: string) {
    try {
      await comparisonApi.delete(id)
      ElMessage.success('已删除')
      if (currentComparison.value?.id === id) currentComparison.value = null
      await loadList()
    } catch (e: unknown) {
      ElMessage.error(`删除失败: ${e instanceof Error ? e.message : e}`)
    }
  }

  async function handleToggleFavorite(id: string) {
    try {
      await comparisonApi.toggleFavorite(id)
      await loadList()
    } catch (error: unknown) {
      console.error('[ComparisonPanel->handleToggleFavorite] error:', error)
      /* silent */
    }
  }

  function openComparison(cmp: ComparisonItem) {
    currentComparison.value = cmp
    detailTab.value = 'metrics'
  }

  async function syncDataFromBacktests() {
    if (!currentComparison.value) return
    try {
      ElMessage.info('正在从回测结果同步数据...')
      await comparisonApi.syncData(currentComparison.value.id)
      const updated = await comparisonApi.get(currentComparison.value.id)
      currentComparison.value = updated
      ElMessage.success('数据已同步')
      renderCurrentTab()
    } catch (e: unknown) {
      ElMessage.error(`同步失败: ${e instanceof Error ? e.message : e}`)
    }
  }

  // ── 图表渲染 ───────────────────────────────────────────────────────────────

  function disposeAllCharts() {
    metricsTableChart?.dispose()
    metricsTableChart = null
    equityChart?.dispose()
    equityChart = null
    drawdownChart?.dispose()
    drawdownChart = null
    tradesTableChart?.dispose()
    tradesTableChart = null
  }

  function renderMetricsTable() {
    if (!metricsTableRef.value || !currentComparison.value) return
    if (!metricsTableChart) metricsTableChart = echarts.init(metricsTableRef.value)

    const data = currentComparison.value.comparison_data.metrics_comparison as
      | Record<string, unknown>
      | undefined
    if (!data || Object.keys(data).length === 0) return

    const strategies = Object.keys(data)
    const metricNames = new Set<string>()
    for (const s of strategies) {
      const m = (data[s] as Record<string, number>) || {}
      Object.keys(m).forEach((k) => metricNames.add(k))
    }
    const metrics = Array.from(metricNames)

    const header = ['指标', ...strategies]
    const rows: string[][] = []
    for (const metric of metrics) {
      const row: string[] = [metric]
      for (const s of strategies) {
        const val = (data[s] as Record<string, number>)?.[metric]
        row.push(typeof val === 'number' ? formatMetricValue(metric, val) : '-')
      }
      rows.push(row)
    }

    metricsTableChart.setOption(
      {
        tooltip: {},
        legend: { top: 0, data: strategies },
        series: [
          {
            type: 'table',
            header: { values: header },
            body: { values: rows }
          }
        ]
      } as unknown as echarts.EChartsCoreOption,
      true
    )
  }

  function formatMetricValue(key: string, val: number | null | undefined): string {
    // Q-P0.8 / V0.2：不可用值显示 '—'，不伪装成 0
    if (val === null || val === undefined || Number.isNaN(val)) return '—'
    // 夏普 / 索提诺是无量纲比率，不是百分数；此处曾把它们 ×100（V0.2 量纲修复）
    const pctKeys = ['total_return', 'annual_return', 'max_drawdown', 'win_rate', 'pnl_pct']
    if (pctKeys.some((k) => key.includes(k))) {
      return (val * 100).toFixed(2) + '%'
    }
    if (Math.abs(val) >= 1e4) return (val / 1e4).toFixed(2) + '万'
    return val.toFixed(2)
  }

  function renderEquityChart() {
    if (!equityChartRef.value || !currentComparison.value) return
    if (!equityChart) equityChart = echarts.init(equityChartRef.value)

    const data = currentComparison.value.comparison_data.equity_comparison as
      | Record<string, unknown>
      | undefined
    if (!data || Object.keys(data).length === 0) return

    const series: SeriesOption[] = []
    let xAxisData: string[] = []

    for (const [name, d] of Object.entries(data)) {
      const item = d as { dates?: string[]; values?: number[] }
      if (item.dates) xAxisData = item.dates
      if (item.values) {
        series.push({
          name,
          type: 'line',
          data: item.values,
          symbol: 'none',
          lineStyle: { width: 2 }
        })
      }
    }

    equityChart.setOption(
      {
        tooltip: { trigger: 'axis' },
        legend: { top: 0, type: 'scroll' },
        grid: { left: 80, right: 20, top: 40, bottom: 30 },
        xAxis: { type: 'category', data: xAxisData, boundaryGap: false },
        yAxis: { type: 'value', name: '资产值' },
        series
      },
      true
    )
  }

  function renderDrawdownChart() {
    if (!drawdownChartRef.value || !currentComparison.value) return
    if (!drawdownChart) drawdownChart = echarts.init(drawdownChartRef.value)

    const data = currentComparison.value.comparison_data.drawdown_comparison as
      | Record<string, unknown>
      | undefined
    if (!data || Object.keys(data).length === 0) return

    const series: SeriesOption[] = []
    let xAxisData: string[] = []

    for (const [name, d] of Object.entries(data)) {
      const item = d as { dates?: string[]; values?: number[] }
      if (item.dates) xAxisData = item.dates
      if (item.values) {
        series.push({
          name,
          type: 'line',
          data: item.values.map((v: number) => v * 100),
          areaStyle: { opacity: 0.15 },
          symbol: 'none',
          lineStyle: { width: 1 }
        })
      }
    }

    drawdownChart.setOption(
      {
        tooltip: {
          trigger: 'axis',
          formatter: (params: unknown) => {
            const p = Array.isArray(params)
              ? params[0]
              : (params as { axisValue?: string; value?: number })
            return `${p.axisValue ?? ''}<br/>回撤: ${(p.value ?? 0).toFixed(2)}%`
          }
        },
        legend: { top: 0, type: 'scroll' },
        grid: { left: 80, right: 20, top: 40, bottom: 30 },
        xAxis: { type: 'category', data: xAxisData, boundaryGap: false },
        yAxis: { type: 'value', axisLabel: { formatter: '{value}%' }, name: '回撤 (%)' },
        series
      } as unknown as echarts.EChartsCoreOption,
      true
    )
  }

  function renderTradesTable() {
    if (!tradesTableRef.value || !currentComparison.value) return
    if (!tradesTableChart) tradesTableChart = echarts.init(tradesTableRef.value)

    const data = currentComparison.value.comparison_data.trades_comparison as
      | Record<string, unknown>
      | undefined
    if (!data || Object.keys(data).length === 0) return

    const strategies = Object.keys(data)
    const statKeys = new Set<string>()
    for (const s of strategies) {
      const m = (data[s] as Record<string, number>) || {}
      Object.keys(m).forEach((k) => statKeys.add(k))
    }
    const stats = Array.from(statKeys)

    const header = ['统计项', ...strategies]
    const rows: string[][] = []
    for (const stat of stats) {
      const row: string[] = [stat]
      for (const s of strategies) {
        const val = (data[s] as Record<string, number>)?.[stat]
        row.push(typeof val === 'number' ? String(val) : '-')
      }
      rows.push(row)
    }

    tradesTableChart.setOption(
      {
        tooltip: {},
        series: [
          {
            type: 'table',
            header: { values: header },
            body: { values: rows }
          }
        ]
      } as unknown as echarts.EChartsCoreOption,
      true
    )
  }

  function renderCurrentTab() {
    nextTick(() => {
      switch (detailTab.value) {
        case 'metrics':
          renderMetricsTable()
          break
        case 'equity':
          renderEquityChart()
          break
        case 'drawdown':
          renderDrawdownChart()
          break
        case 'trades':
          renderTradesTable()
          break
      }
    })
  }

  function handleResize() {
    metricsTableChart?.resize()
    equityChart?.resize()
    drawdownChart?.resize()
    tradesTableChart?.resize()
  }

  watch(detailTab, () => renderCurrentTab())

  onMounted(() => {
    loadList()
    window.addEventListener('resize', handleResize)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize)
    disposeAllCharts()
  })
</script>

<style scoped lang="scss">
  .comparison-panel {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 0;
  }

  .cp-toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 20px;

    &__left {
      display: flex;
      gap: 10px;
      align-items: center;
    }

    &__title {
      display: flex;
      gap: 6px;
      align-items: center;
      margin: 0;
      font-size: 16px;
      font-weight: 700;
    }
  }

  .cp-link {
    font-weight: 600;
    color: var(--el-color-primary);
    cursor: pointer;

    &:hover {
      text-decoration: underline;
    }
  }

  .cp-star {
    font-size: 16px;
    color: var(--el-text-color-placeholder);
    cursor: pointer;
    transition: color 0.2s;

    &.is-active {
      color: var(--el-color-warning);
    }

    &:hover {
      color: var(--el-color-warning);
    }
  }

  .cp-time {
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }

  .cp-detail-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 20px;

    &__left {
      display: flex;
      gap: 10px;
      align-items: center;
    }

    &__name {
      font-size: 15px;
      font-weight: 700;
    }
  }

  .cp-detail-tabs {
    :deep(.el-tabs__content) {
      padding: 12px 0 0;
    }

    :deep(.el-tab-pane) {
      > .glass-card {
        min-height: 120px;
      }
    }
  }

  .cp-empty {
    padding: 40px 20px;
    color: var(--el-text-color-placeholder);
    text-align: center;

    i {
      display: block;
      margin-bottom: 8px;
      font-size: 36px;
    }

    p {
      margin: 0;
      font-size: 13px;
    }
  }
</style>
