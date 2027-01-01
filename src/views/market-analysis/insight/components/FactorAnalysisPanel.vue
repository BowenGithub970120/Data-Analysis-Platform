<template>
  <section class="panel">
    <div class="panel-head">
      <div class="panel-head__title">
        <strong>因子贡献与公共因子分析</strong>
        <span>识别多个市场指标背后的公共驱动因子；选至少 2 个指标后运行</span>
      </div>
      <div class="panel-head__tools">
        <span class="model-tag">Factor Analysis</span>
      </div>
    </div>
    <div class="panel-body">
      <!-- 配置区 -->
      <div class="factor-config-row mb-3">
        <!-- 方法选择 -->
        <ElSelect v-model="selectedMethod" class="w-24" placeholder="方法">
          <ElOption label="PCA" value="pca" />
          <ElOption label="FAMD" value="famd" />
        </ElSelect>

        <!-- 指标选择 -->
        <ElTreeSelect
          v-model="selectedVariables"
          multiple
          show-checkbox
          check-on-click-node
          :data="featureColumnTree"
          :render-after-expand="false"
          class="flex-1 feature-tree-select"
          placeholder="选择分析指标（至少2个）"
          node-key="value"
          :props="{ label: 'label', children: 'children' }"
          collapse-tags
          collapse-tags-tooltip
          :max-collapse-tags="3"
          @change="onVariablesChange"
          @check="onFeatureTreeCheck"
        />

        <!-- 因子数 -->
        <div class="flex items-center gap-1">
          <span class="text-sm text-gray-500 whitespace-nowrap">因子数</span>
          <ElInputNumber
            v-model="nComponents"
            :min="1"
            :max="maxComponents"
            :placeholder="`自动(≤${maxComponents})`"
            class="w-28"
            controls-position="right"
            :disabled="selectedVariables.length < 2"
          />
        </div>

        <!-- 历史窗口 -->
        <div class="flex items-center gap-1">
          <ElInputNumber
            v-model="historyWindow"
            :min="6"
            :max="120"
            :step="6"
            class="w-20"
            controls-position="right"
          />
          <span class="text-sm text-gray-500">月</span>
        </div>

        <!-- 运行按钮 -->
        <ElButton
          type="primary"
          :loading="analyzing"
          :disabled="selectedVariables.length < 2 || hasDataQualityError"
          @click="runAnalysis"
        >
          运行分析
        </ElButton>
      </div>

      <!-- 数据质量诊断面板 -->
      <div v-if="dataQuality.length > 0" class="quality-panel mb-4">
        <div class="quality-header">
          <span class="quality-title">数据质量诊断</span>
          <ElTag v-if="hasDataQualityError" type="danger" size="small">
            {{ badVariables.length }} 项不满足要求
          </ElTag>
          <ElTag v-else type="success" size="small">全部通过</ElTag>
        </div>
        <div class="quality-grid">
          <div
            v-for="q in dataQuality"
            :key="q.variable"
            :class="['quality-item', q.ok ? 'quality-item--ok' : 'quality-item--bad']"
          >
            <span class="quality-label">{{ q.label }}</span>
            <span class="quality-meta">{{ q.valid_rows }}/{{ q.total_rows }}行</span>
            <span class="quality-pct">缺失{{ q.missing_pct }}%</span>
            <ElIcon v-if="q.ok" class="quality-icon ok"><CircleCheck /></ElIcon>
            <ElTooltip v-else :content="q.reason || '数据不足'" placement="top">
              <ElIcon class="quality-icon bad"><Warning /></ElIcon>
            </ElTooltip>
          </div>
        </div>
      </div>

      <!-- 全局错误提示 -->
      <ElAlert
        v-if="errorMsg"
        :title="errorMsg"
        type="error"
        show-icon
        closable
        class="mb-4"
        @close="errorMsg = ''"
      />

      <!-- 结果区 -->
      <div v-if="factorResult" class="factor-result-grid">
        <!-- 方差解释率 -->
        <div class="factor-chart-cell">
          <h4 class="chart-title">方差解释率（Scree Plot）</h4>
          <div ref="screePlotRef" class="chart-shell" />
        </div>

        <!-- 载荷矩阵热力图 -->
        <div v-if="factorResult.method === 'pca'" class="factor-chart-cell">
          <h4 class="chart-title">载荷矩阵（Factor Loadings）</h4>
          <div ref="loadingHeatmapRef" class="chart-shell" />
        </div>

        <!-- 双标图 -->
        <div
          v-if="resultsExpanded"
          class="factor-chart-cell"
          :class="factorResult.method !== 'pca' ? 'factor-chart-cell--wide' : ''"
        >
          <h4 class="chart-title">双标图（Biplot）</h4>
          <div ref="biplotRef" class="chart-shell" />
        </div>

        <!-- 因子得分时间序列 -->
        <div v-if="resultsExpanded" class="factor-chart-cell factor-chart-cell--wide">
          <h4 class="chart-title">因子得分时间序列</h4>
          <div ref="factorScoreRef" class="chart-shell" />
        </div>

        <!-- 因子命名建议 -->
        <div
          v-if="resultsExpanded && factorResult.namingSuggestions?.length"
          class="factor-chart-cell factor-chart-cell--full"
        >
          <h4 class="chart-title">因子解读</h4>
          <div class="naming-suggestions">
            <div v-for="n in factorResult.namingSuggestions" :key="n.component" class="naming-item">
              <span class="naming-label">{{ n.suggested_name }}</span>
              <span class="naming-vars">{{ n.top_variables.slice(0, 3).join(' · ') }}</span>
            </div>
          </div>
        </div>
      </div>

      <div v-if="factorResult" class="factor-toggle">
        <ElButton size="small" text @click="resultsExpanded = !resultsExpanded">{{
          resultsExpanded ? '收起扩展图表' : '展开扩展图表（双标图 / 因子得分 / 因子解读）'
        }}</ElButton>
      </div>

      <div v-else-if="!analyzing && !errorMsg" class="factor-hint">
        <span
          >选择至少 2 个指标并点击「运行分析」，默认展示方差解释率与载荷矩阵，双标图 /
          因子得分可展开查看。</span
        >
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
  // 审计#9批次3: 类型错误已修复
  import { ref, computed, onMounted, nextTick, watch, onBeforeUnmount } from 'vue'
  import { CircleCheck, Warning } from '@element-plus/icons-vue'
  import { getCssVar } from '@/utils/ui/colors'
  import { echarts } from '@/plugins/echarts'
  import type { EChartsCoreOption } from '@/plugins/echarts'
  import {
    getFactorAnalysis,
    getFactorDataQuality,
    type FactorAnalysisResult,
    type FactorDataQuality
  } from '@/api/market/market-insight'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { useInsightComputed } from '@/views/market-analysis/insight/composables/useInsightComputed'

  // ── 状态 ─────────────────────────────────────────────────────────────────────
  const _store = useMarketInsightStore()
  const selectedMethod = ref<'pca' | 'famd'>('pca')
  const selectedVariables = ref<string[]>([])
  const historyWindow = ref(36)
  const nComponents = ref<number | undefined>(undefined)
  const analyzing = ref(false)
  const factorResult = ref<FactorAnalysisResult | null>(null)
  /** 扩展结果图表（双标图 / 因子得分 / 因子解读）是否展开 */
  const resultsExpanded = ref(false)
  const errorMsg = ref('')

  const dataQuality = ref<FactorDataQuality[]>([])

  // ── 共享特征列树 ────────────────────────────────────────────────────────────
  // FactorAnalysisPanel 不依赖月份范围/预测窗口计算，传入兼容 stub 即可
  const computedHelper = useInsightComputed({
    buildMonthRangeFromList: (_values: string[]) => [],
    calculateForecastHorizon: () => 1
  })
  const { featureColumnTree } = computedHelper

  // ── 计算属性 ──────────────────────────────────────────────────────────────────
  const maxComponents = computed(() => Math.max(2, selectedVariables.value.length))

  const hasDataQualityError = computed(() => dataQuality.value.some((q) => !q.ok))

  const badVariables = computed(() => dataQuality.value.filter((q) => !q.ok))

  // ── 图表 refs ─────────────────────────────────────────────────────────────────
  const screePlotRef = ref<HTMLElement>()
  const loadingHeatmapRef = ref<HTMLElement>()
  const biplotRef = ref<HTMLElement>()
  const factorScoreRef = ref<HTMLElement>()

  let screeChart: echarts.ECharts | null = null
  let loadingChart: echarts.ECharts | null = null
  let biplotChart: echarts.ECharts | null = null
  let factorScoreChart: echarts.ECharts | null = null

  // ── 生命周期 ──────────────────────────────────────────────────────────────────
  onMounted(async () => {
    // 从 Store 共享的特征列树数据获取叶子节点，默认选中前4个
    const leafMap = computedHelper.featureColumnLeafMap.value
    if (leafMap.size > 0) {
      selectedVariables.value = Array.from(leafMap.keys()).slice(0, 4)
      await checkDataQuality()
    }
  })

  /** 树勾选后过滤掉非叶子节点（__ 前缀的分组节点） */
  const onFeatureTreeCheck = () => {
    selectedVariables.value = selectedVariables.value.filter((v) => !v.startsWith('__'))
  }

  onBeforeUnmount(() => {
    screeChart?.dispose()
    loadingChart?.dispose()
    biplotChart?.dispose()
    factorScoreChart?.dispose()
  })

  // ── 方法 ──────────────────────────────────────────────────────────────────────

  /** 选指标后自动诊断数据质量 */
  async function onVariablesChange() {
    errorMsg.value = ''
    factorResult.value = null
    if (selectedVariables.value.length < 2) {
      dataQuality.value = []
      return
    }
    await checkDataQuality()
  }

  async function checkDataQuality() {
    if (selectedVariables.value.length === 0) return
    try {
      const res = await getFactorDataQuality(selectedVariables.value, historyWindow.value)
      if (res.data) {
        dataQuality.value = res.data
      }
    } catch (e) {
      console.warn('数据质量诊断失败', e)
    }
  }

  async function runAnalysis() {
    if (selectedVariables.value.length < 2) return
    if (hasDataQualityError.value) return

    analyzing.value = true
    errorMsg.value = ''
    factorResult.value = null

    try {
      const res = await getFactorAnalysis({
        method: selectedMethod.value,
        variables: selectedVariables.value,
        n_components: nComponents.value,
        history_window: historyWindow.value
      })
      if (res.data) {
        factorResult.value = res.data
        await nextTick()
        renderCharts()
      } else if (res.error) {
        errorMsg.value = res.error
      }
    } catch (e: unknown) {
      errorMsg.value = e instanceof Error ? e.message : '分析失败，请重试'
    } finally {
      analyzing.value = false
    }
  }

  // ── 图表渲染 ──────────────────────────────────────────────────────────────────
  function renderCharts() {
    if (!factorResult.value) return
    const data = factorResult.value

    renderScreePlot(data)
    if (data.method === 'pca') renderLoadingHeatmap(data)
    renderBiplot(data)
    renderFactorScore(data)
  }

  // 展开扩展图表后容器才存在，需要重新渲染一次
  watch(resultsExpanded, async () => {
    await nextTick()
    renderCharts()
  })

  function renderScreePlot(data: FactorAnalysisResult) {
    if (!screePlotRef.value) return
    screeChart?.dispose()
    screeChart = echarts.init(screePlotRef.value)
    const option: EChartsCoreOption = {
      tooltip: { trigger: 'axis' },
      legend: { data: ['方差解释率%', '累计%'], top: 0, textStyle: { fontSize: 11 } },
      grid: { left: 50, right: 20, top: 36, bottom: 28 },
      xAxis: {
        type: 'category',
        data: data.eigenvalues.map((e) => `PC${e.component + 1}`)
      },
      yAxis: { type: 'value', max: 100, name: '%', nameTextStyle: { fontSize: 10 } },
      series: [
        {
          name: '方差解释率%',
          type: 'bar',
          data: data.eigenvalues.map((e) => +e.variance_pct.toFixed(1)),
          itemStyle: { color: getCssVar('--el-color-primary') },
          label: { show: true, position: 'top', fontSize: 10, formatter: '{c}%' }
        },
        {
          name: '累计%',
          type: 'line',
          data: data.eigenvalues.map((e) => +e.cumulative_pct.toFixed(1)),
          itemStyle: { color: getCssVar('--el-color-success') },
          smooth: true,
          symbol: 'circle',
          symbolSize: 6
        }
      ]
    }
    screeChart.setOption(option)
  }

  function renderLoadingHeatmap(data: FactorAnalysisResult) {
    if (!loadingHeatmapRef.value || !data.loadings.length) return
    loadingChart?.dispose()
    loadingChart = echarts.init(loadingHeatmapRef.value)

    const components = [...new Set(data.loadings.map((l) => `PC${l.component + 1}`))]
    const variables = [...new Set(data.loadings.map((l) => l.variable))]

    const option: EChartsCoreOption = {
      tooltip: {
        position: 'top',

        formatter: (p: Record<string, unknown>) => {
          const d = p.data as number[]
          return `${variables[d[1]]} × ${components[d[0]]}<br/>载荷: ${d[2].toFixed(3)}`
        }
      },
      grid: { left: 130, right: 60, top: 16, bottom: 32 },
      xAxis: { type: 'category', data: components, axisLabel: { fontSize: 11 } },
      yAxis: {
        type: 'category',
        data: variables,
        axisLabel: { fontSize: 10, width: 120, overflow: 'truncate' }
      },
      visualMap: {
        min: -1,
        max: 1,
        calculable: true,
        inRange: {
          color: [
            getCssVar('--el-color-danger'),
            getCssVar('--default-box-color'),
            getCssVar('--el-color-primary')
          ]
        },
        right: 4,
        top: 'center',
        itemHeight: 120,
        textStyle: { fontSize: 10 }
      },
      series: [
        {
          type: 'heatmap',
          data: data.loadings.map((l) => [
            l.component,
            variables.indexOf(l.variable),
            +l.loading.toFixed(3)
          ]),

          label: {
            show: true,
            fontSize: 10,
            formatter: (p: Record<string, unknown>) => (p.data as number[])[2].toFixed(2)
          },
          emphasis: {
            itemStyle: {
              shadowBlur: 8,
              shadowColor: 'color-mix(in srgb, var(--art-gray-900) 30%, transparent)'
            }
          }
        }
      ]
    }
    loadingChart.setOption(option)
  }

  function renderBiplot(data: FactorAnalysisResult) {
    if (!biplotRef.value) return
    biplotChart?.dispose()
    biplotChart = echarts.init(biplotRef.value)

    const ev = data.eigenvalues
    const rowPoints = data.biplot.rowPoints
    const colArrows = data.biplot.columnArrows
    const label0 = `PC1 (${ev[0]?.variance_pct.toFixed(1)}%)`
    const label1 = `PC2 (${ev[1]?.variance_pct.toFixed(1) ?? '?'}%)`

    const option: EChartsCoreOption = {
      tooltip: { trigger: 'item', formatter: (p: Record<string, unknown>) => p.name || '' },
      grid: { left: 56, right: 56, top: 36, bottom: 36 },
      xAxis: {
        type: 'value',
        name: label0,
        nameLocation: 'center',
        nameGap: 28,
        nameTextStyle: { fontSize: 11 }
      },
      yAxis: {
        type: 'value',
        name: label1,
        nameLocation: 'center',
        nameGap: 36,
        nameTextStyle: { fontSize: 11 }
      },
      series: [
        {
          name: '观测点',
          type: 'scatter',
          data: rowPoints.map((p) => ({ value: [p.x, p.y], name: p.date })),
          symbolSize: 7,
          itemStyle: { color: getCssVar('--el-color-primary'), opacity: 0.75 },
          emphasis: { scale: 1.5 },
          label: {
            show: rowPoints.length <= 30,
            position: 'right',
            fontSize: 9,

            formatter: (p: Record<string, unknown>) => p.name
          }
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
        } as any,
        ...(colArrows.map((arrow) => ({
          name: arrow.variable,
          type: 'line' as const,
          data: [
            [0, 0],
            [arrow.x, arrow.y]
          ] as [number, number][],
          lineStyle: { color: getCssVar('--el-color-warning'), width: 2 },
          symbol: ['none', 'arrow'],
          symbolSize: 8,
          label: {
            show: true,
            position: 'end',
            fontSize: 10,
            formatter: arrow.variable.split(':').pop() || arrow.variable
          },
          tooltip: { formatter: `${arrow.variable}` }
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
        })) as any[])
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
      ] as any[]
    }
    biplotChart.setOption(option)
  }

  function renderFactorScore(data: FactorAnalysisResult) {
    if (!factorScoreRef.value) return
    factorScoreChart?.dispose()
    factorScoreChart = echarts.init(factorScoreRef.value)

    const series = data.factorScoreSeries.slice(0, 4)
    const colors = [
      getCssVar('--el-color-primary'),
      getCssVar('--el-color-success'),
      getCssVar('--el-color-warning'),
      getCssVar('--el-color-danger')
    ]

    const option: EChartsCoreOption = {
      tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
      legend: { data: series.map((s) => s.component_label), top: 0, textStyle: { fontSize: 11 } },
      grid: { left: 52, right: 16, top: 36, bottom: 28 },
      xAxis: {
        type: 'category',
        data: series[0]?.dates ?? [],
        axisLabel: { rotate: 30, fontSize: 10 },
        boundaryGap: false
      },
      yAxis: { type: 'value', axisLabel: { fontSize: 10 } },
      series: series.map((s, idx) => ({
        name: s.component_label,
        type: 'line',
        data: s.values.map((v) => +v.toFixed(4)),
        smooth: true,
        symbolSize: 4,
        itemStyle: { color: colors[idx] }
      }))
    }
    factorScoreChart.setOption(option)
  }

  // ── Watch ─────────────────────────────────────────────────────────────────────
  watch(historyWindow, async () => {
    if (selectedVariables.value.length >= 2) {
      await checkDataQuality()
      if (factorResult.value) runAnalysis()
    }
  })
</script>

<style scoped>
  .factor-config-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }

  /* 数据质量诊断 */
  .quality-panel {
    padding: 10px 14px;
    background: var(--el-fill-color-lighter);
    border: 1px solid var(--el-border-color-light);
    border-radius: 8px;
  }

  .quality-header {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-bottom: 8px;
  }

  .quality-title {
    font-size: 12px;
    font-weight: 600;
    color: var(--el-text-color-secondary);
  }

  .quality-grid {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .quality-item {
    display: flex;
    gap: 5px;
    align-items: center;
    padding: 3px 8px;
    font-size: 12px;
    border: 1px solid transparent;
    border-radius: 4px;
  }

  .quality-item--ok {
    background: var(--el-color-success-light-9);
    border-color: var(--el-color-success-light-5);
  }

  .quality-item--bad {
    background: var(--el-color-danger-light-9);
    border-color: var(--el-color-danger-light-5);
  }

  .quality-label {
    font-weight: 500;
  }

  .quality-meta,
  .quality-pct {
    font-size: 11px;
    color: var(--el-text-color-secondary);
  }

  .quality-icon {
    font-size: 13px;
  }

  .quality-icon.ok {
    color: var(--el-color-success);
  }

  .quality-icon.bad {
    color: var(--el-color-danger);
  }

  /* 未运行时的紧凑提示（替代大块空状态，避免面板底部被撑高） */
  .factor-hint {
    padding: 10px 12px;
    font-size: 12px;
    line-height: 1.6;
    color: var(--text-muted);
    background: var(--el-fill-color-lighter);
    border: 1px dashed var(--el-border-color-light);
    border-radius: 8px;
  }

  .factor-toggle {
    display: flex;
    justify-content: center;
    margin-top: 10px;
  }

  /* 结果区 */
  .factor-result-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }

  .factor-chart-cell {
    display: flex;
    flex-direction: column;
    min-height: 260px;
    padding: 12px;
    background: var(--el-fill-color-lighter);
    border-radius: 8px;
  }

  .factor-chart-cell--wide {
    grid-column: span 2;
  }

  .factor-chart-cell--full {
    grid-column: span 2;
  }

  .chart-title {
    margin: 0 0 8px;
    font-size: 13px;
    font-weight: 600;
    color: var(--el-text-color-primary);
  }

  .chart-shell {
    flex: 1 1 auto;
    width: 100%;
    min-height: 200px;
  }

  /* 因子命名 */
  .naming-suggestions {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    padding: 4px 0;
  }

  .naming-item {
    display: flex;
    flex-direction: column;
    min-width: 160px;
    padding: 6px 10px;
    background: var(--el-color-primary-light-9);
    border: 1px solid var(--el-color-primary-light-5);
    border-radius: 6px;
  }

  .naming-label {
    font-size: 13px;
    font-weight: 600;
    color: var(--el-color-primary);
  }

  .naming-vars {
    margin-top: 2px;
    font-size: 11px;
    color: var(--el-text-color-secondary);
  }

  :deep(.el-select) {
    max-width: 420px;
  }
</style>
