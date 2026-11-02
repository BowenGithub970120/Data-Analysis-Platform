<template>
  <div class="fa-module">
    <div class="grid grid-cols-12 gap-4">
      <!-- 左侧：单因子专属参数（全局参数已在 GlobalParamBar 统一管理） -->
      <div class="col-span-12 lg:col-span-3">
        <div class="glass-card p-4 fa-sticky-card">
          <div class="fa-panel-header">
            <h3 class="fa-panel-title">分析选项</h3>
          </div>
          <div class="space-y-4">
            <!-- 全局参数摘要（只读展示，修改请点击顶栏） -->
            <div class="fa-param-summary">
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">标的</span>
                <span class="fa-param-summary__val">{{ globalState.symbol }}</span>
              </div>
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">周期</span>
                <span class="fa-param-summary__val">{{ periodLabel }}</span>
              </div>
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">K线</span>
                <span class="fa-param-summary__val">{{ globalState.count }} 根</span>
              </div>
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">因子</span>
                <span class="fa-param-summary__val-group">
                  <span class="fa-param-summary__val">{{ globalState.factorName }}</span>
                  <FactorFormulaTooltip :factor-name="globalState.factorName" />
                </span>
              </div>
            </div>
            <!-- 单因子模式专属参数 -->
            <div>
              <label class="quant-label">预测天数: {{ singleModeParams.forwardDays }}</label>
              <el-slider
                v-model="singleModeParams.forwardDays"
                :min="1"
                :max="20"
                :step="1"
                :show-tooltip="true"
              />
            </div>
            <div>
              <label class="quant-label">分层数量</label>
              <el-select v-model="singleModeParams.quantiles" size="default" class="w-full">
                <el-option label="3 组" :value="3" />
                <el-option label="5 组" :value="5" />
                <el-option label="10 组" :value="10" />
              </el-select>
            </div>
            <div class="fa-single-action-group">
              <el-button
                type="primary"
                class="fa-single-action-btn"
                :loading="loading"
                @click="loadData"
              >
                <i :class="loading ? 'ri-loader-4-line animate-spin' : 'ri-refresh-line'"></i>
                {{ loading ? '加载中...' : '运行分析' }}
              </el-button>
              <el-button
                v-if="factorStats.length > 0"
                class="fa-single-action-btn"
                @click="handleSaveFactor"
              >
                <i class="ri-save-line"></i> 保存到因子库
              </el-button>
              <el-button
                v-if="factorStats.length > 0"
                class="fa-single-action-btn"
                @click="handleSaveFactorAndGoBacktest"
              >
                <i class="ri-flask-line"></i> 保存并回测验证
              </el-button>
              <el-button
                v-if="factorStats.length > 0 && canCreateStrategy"
                class="fa-single-action-btn fa-single-action-btn--accent"
                @click="handleExportToStrategy"
              >
                <i class="ri-send-plane-line"></i> 导出到策略
              </el-button>
              <!-- 恢复上次分析（B4） -->
              <el-button
                v-if="hasHistory"
                class="fa-single-action-btn"
                @click="emit('restoreLast')"
              >
                <i class="ri-history-line"></i> 恢复上次分析
              </el-button>
            </div>
          </div>
        </div>
      </div>

      <!-- 右侧指标 + 图表 -->
      <div class="col-span-12 lg:col-span-9">
        <!-- IC 统计卡片（单行 KPI 条，含因子评分） -->
        <div class="fa-single-kpi-grid mb-4">
          <ResultKpiCard
            icon="ri-focus-3-line"
            label="IC 均值"
            :value="icStats.icMean"
            hint="IC 越接近 0，区分能力通常越弱"
          />
          <ResultKpiCard
            icon="ri-bar-chart-2-line"
            label="ICIR"
            :value="icStats.icir"
            hint="ICIR 越高，稳定性通常越好"
          />
          <ResultKpiCard
            icon="ri-checkbox-circle-line"
            label="IC 胜率"
            :value="`${icStats.icWinRate}%`"
            :hint="parseFloat(icStats.icWinRate || '0') > 50 ? '正向样本占优' : '方向性一般'"
          />
          <ResultKpiCard
            icon="ri-database-2-line"
            label="有效数据"
            :value="icStats.dataPoints"
            hint="用于评价当前研究样本密度"
          />
          <!-- 因子质量评分（A2 新增） -->
          <ResultKpiCard
            icon="ri-medal-line"
            label="因子评分"
            bg-class="fa-kpi-score-card"
            :value-class="getGradeColorClass(qualityGrade)"
            hint="ICIR×40 + IC×30 + 胜率×20 + 低换手×10"
          >
            {{ qualityScore !== null ? qualityScore : '--' }}
            <span
              v-if="qualityGrade !== '--'"
              class="fa-grade-badge"
              :class="getGradeColorClass(qualityGrade)"
              >{{ qualityGrade }}</span
            >
          </ResultKpiCard>
        </div>

        <!-- 主图表区（6 个子 Tab） -->
        <div class="glass-card p-4 fa-single-chart-shell">
          <el-tabs v-model="activeChartTab" class="factor-tabs">
            <el-tab-pane label="K线 + 因子" name="kline">
              <div ref="klineChartRef" class="w-full" style="height: 450px" />
            </el-tab-pane>
            <el-tab-pane label="Rolling IC" name="ic">
              <div ref="icChartRef" class="w-full" style="height: 400px" />
            </el-tab-pane>
            <el-tab-pane label="分层收益" name="layer">
              <div ref="layerChartRef" class="w-full" style="height: 400px" />
            </el-tab-pane>
            <el-tab-pane label="IC衰减" name="ic_decay">
              <IcDecayChart
                v-if="icSeries.length > 0"
                ref="icDecayChartComp"
                :ic-series="icSeries"
              />
              <div v-else class="fa-chart-empty">暂无 IC 衰减数据，请先加载因子数据</div>
            </el-tab-pane>
            <el-tab-pane label="IC密度" name="ic_density">
              <IcDensityChart
                v-if="icSeries.length > 0"
                ref="icDensityChartComp"
                :ic-series="icSeries"
              />
              <div v-else class="fa-chart-empty">暂无 IC 密度数据，请先加载因子数据</div>
            </el-tab-pane>
            <el-tab-pane label="IC自相关" name="ic_autocorr">
              <IcAutocorrChart
                v-if="icSeries.length > 0"
                ref="icAutocorrChartComp"
                :ic-series="icSeries"
              />
              <div v-else class="fa-chart-empty">暂无 IC 自相关数据，请先加载因子数据</div>
            </el-tab-pane>
          </el-tabs>
        </div>

        <!-- 因子描述统计 + 所有因子 IC 概览 + 选股输出（三列） -->
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-4 mt-4">
          <!-- 因子描述统计 -->
          <div class="glass-card p-4 fa-section-card">
            <div class="fa-section-header">
              <div>
                <h3 class="fa-panel-title">因子描述统计</h3>
                <p class="fa-section-subtitle"
                  >保留当前单因子样本的核心统计摘要，便于快速导出复核。</p
                >
              </div>
              <el-dropdown @command="handleExportReport">
                <el-button size="small" text> <i class="ri-download-line"></i> 导出 </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="csv">导出 CSV</el-dropdown-item>
                    <el-dropdown-item command="json">导出 JSON</el-dropdown-item>
                    <el-dropdown-item command="pdf">导出 PDF</el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
            <el-table :data="factorStats" stripe size="small">
              <el-table-column prop="name" label="统计量" width="120" />
              <el-table-column prop="value" label="值" />
            </el-table>
          </div>

          <!-- 所有因子 IC 概览 -->
          <div class="glass-card p-4 fa-section-card">
            <div class="fa-section-header">
              <div>
                <h3 class="fa-panel-title">所有因子 IC 概览</h3>
                <p class="fa-section-subtitle"
                  >用于横向比较当前资产类型下的内置因子表现，并快速跳转详情。</p
                >
              </div>
            </div>
            <el-table :data="allFactorsOverview" stripe size="small" max-height="300">
              <el-table-column prop="name" label="因子名称" width="160" />
              <el-table-column prop="icMean" label="IC均值" width="100">
                <template #default="{ row }">
                  <span :class="getICClass(row.icMean)">{{ row.icMean }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="icir" label="ICIR" width="100">
                <template #default="{ row }">
                  <span :class="getICIRClass(row.icir)">{{ row.icir }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="icWinRate" label="IC胜率(%)" width="120" />
              <el-table-column label="操作" width="80">
                <template #default="{ row }">
                  <el-button
                    size="small"
                    text
                    type="primary"
                    @click="handleViewFactorIC(row as any)"
                  >
                    查看
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
          </div>

          <!-- 选股输出（A4 新增） -->
          <div class="glass-card p-4 fa-section-card">
            <div class="fa-section-header">
              <div>
                <h3 class="fa-panel-title"> <i class="ri-stock-line"></i> 选股结果 </h3>
                <p class="fa-section-subtitle"
                  >基于因子评分的 Top/Bottom N 股票（{{ nPeers }} 只截面标的）</p
                >
              </div>
            </div>
            <div v-if="stockPicksLoading" class="fa-chart-empty">
              <i class="ri-loader-4-line animate-spin"></i> 加载选股数据中...
            </div>
            <el-table
              v-else-if="stockPicks.length > 0"
              :data="stockPicks"
              stripe
              size="small"
              max-height="300"
            >
              <el-table-column prop="symbol" label="标的" width="120">
                <template #default="{ row }">
                  <span
                    :class="
                      row.group === 'top'
                        ? 'text-green-500 font-bold'
                        : row.group === 'bottom'
                          ? 'text-red-500 font-bold'
                          : ''
                    "
                  >
                    {{ row.symbol }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column prop="score" label="评分" width="80">
                <template #default="{ row }">
                  {{ typeof row.score === 'number' ? row.score.toFixed(2) : '--' }}
                </template>
              </el-table-column>
              <el-table-column prop="rank" label="排名" width="60" />
              <el-table-column label="组" width="70">
                <template #default="{ row }">
                  <el-tag
                    :type="
                      row.group === 'top' ? 'success' : row.group === 'bottom' ? 'danger' : 'info'
                    "
                    size="small"
                  >
                    {{ row.group === 'top' ? '头部' : row.group === 'bottom' ? '尾部' : '中段' }}
                  </el-tag>
                </template>
              </el-table-column>
            </el-table>
            <div v-else class="fa-chart-empty">运行分析后查看选股结果</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, watch, onMounted, onBeforeUnmount, computed } from 'vue'
  import { useSingleFactor } from '../composables/analysis/useSingleFactor'
  import { useFactorFormatters } from '../composables/core/useFactorFormatters'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import { useButtonPermission } from '@/composables/useButtonPermission'
  import FactorFormulaTooltip from './FactorFormulaTooltip.vue'
  import IcDecayChart from './charts/IcDecayChart.vue'
  import IcDensityChart from './charts/IcDensityChart.vue'
  import IcAutocorrChart from './charts/IcAutocorrChart.vue'
  import ResultKpiCard from './shared/ResultKpiCard.vue'

  // ── 全局参数接入 ─────────────────────────────────────────────────────────────
  const { state: globalState, modeParams, periodLabel } = useGlobalParams()
  const singleModeParams = modeParams.single

  // 「导出到策略」→ POST /api/strategy（后端挂 quant-analysis:strategy:add）
  const { hasPermission } = useButtonPermission()
  const canCreateStrategy = computed(() => hasPermission('quant-analysis:strategy:add'))

  const {
    params,
    loading,
    activeChartTab,
    klineChartRef,
    icChartRef,
    layerChartRef,
    icStats,
    factorStats,
    allFactorsOverview,
    icSeries,
    qualityScore,
    qualityGrade,
    stockPicks,
    stockPicksLoading,
    nPeers,
    loadData,
    handleSaveFactor,
    handleSaveFactorAndGoBacktest,
    handleExportToStrategy,
    handleExportReport,
    handleViewFactorIC,
    handleResize,
    disposeCharts
  } = useSingleFactor()

  const { getICClass, getICIRClass, getGradeColorClass } = useFactorFormatters()

  // Props & Emits（B4 恢复历史）
  const _props = defineProps({
    hasHistory: { type: Boolean, default: false }
  })
  const emit = defineEmits<{
    restoreLast: []
  }>()

  // ── 全局参数 → 本地 params 同步 ─────────────────────────────────────────────
  // 初始同步
  params.symbol = globalState.symbol
  params.period = globalState.period
  params.count = globalState.count
  params.factorName = globalState.factorName
  params.forwardDays = singleModeParams.forwardDays

  // 监听全局参数变化，自动同步
  watch(
    () => globalState.symbol,
    (v) => {
      params.symbol = v
    }
  )
  watch(
    () => globalState.period,
    (v) => {
      params.period = v
    }
  )
  watch(
    () => globalState.count,
    (v) => {
      params.count = v
    }
  )
  watch(
    () => globalState.factorName,
    (v) => {
      params.factorName = v
    }
  )
  watch(
    () => singleModeParams.forwardDays,
    (v) => {
      params.forwardDays = v
    }
  )

  // 图表组件 ref（用于 resize 调用）
  const icDecayChartComp = ref<InstanceType<typeof IcDecayChart>>()
  const icDensityChartComp = ref<InstanceType<typeof IcDensityChart>>()
  const icAutocorrChartComp = ref<InstanceType<typeof IcAutocorrChart>>()

  // ResizeObserver
  let resizeObserver: ResizeObserver | null = null

  onMounted(() => {
    resizeObserver = new ResizeObserver(() => {
      handleResize()
      icDecayChartComp.value?.resize()
      icDensityChartComp.value?.resize()
      icAutocorrChartComp.value?.resize()
    })
    // Observe the parent element
    const parentEl = document.querySelector('.fa-module')
    if (parentEl) resizeObserver.observe(parentEl)
  })

  onBeforeUnmount(() => {
    resizeObserver?.disconnect()
    disposeCharts()
  })

  defineOptions({ name: 'SingleFactorPanel' })
</script>

<style lang="scss" scoped>
  @use '../factor-common';
  @use '../../quant-common' as *;

  .fa-single-action-group {
    display: flex;
    flex-direction: column;
    gap: 10px;
    margin-top: 6px;
  }

  /* 左侧参数卡片 — sticky 固定 */
  .fa-sticky-card {
    position: sticky;
    top: 80px;
    align-self: start;
  }

  .fa-single-action-btn {
    justify-content: center;
    width: 100%;
    margin: 0 !important;
  }

  .fa-single-action-btn--accent {
    color: rgb(139 92 246);
    border-color: rgb(139 92 246 / 40%);
  }

  .fa-single-action-btn--accent:hover {
    background: rgb(139 92 246 / 6%);
    border-color: rgb(139 92 246 / 70%);
  }

  // 全局参数摘要展示区
  .fa-param-summary {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 12px 14px;
    background: rgb(99 102 241 / 4%);
    border: 1px solid rgb(99 102 241 / 12%);
    border-radius: 12px;
  }

  .fa-param-summary__row {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    font-size: 12px;
    line-height: 1.5;
  }

  .fa-param-summary__label {
    font-weight: 600;
    color: var(--el-text-color-secondary, var(--art-gray-700));
  }

  .fa-param-summary__val {
    font-family: var(--font-mono);
    font-size: 11px;
    font-weight: 700;
    color: var(--el-text-color-primary, var(--art-gray-900));
  }

  .fa-param-summary__val-group {
    display: inline-flex;
    gap: 4px;
    align-items: center;
  }

  :deep(.fa-single-chart-shell) {
    background: linear-gradient(180deg, rgb(255 255 255 / 98.5%), rgb(244 247 251 / 0.95%));
    border-radius: var(--radius-xl);
    box-shadow:
      inset 0 1px 0 rgb(255 255 255 / 7%),
      var(--shadow-md);
  }

  :deep(.factor-tabs .el-tabs__header) {
    margin-bottom: 14px;
  }

  :deep(.factor-tabs .el-tabs__nav-wrap::after) {
    background: rgb(148 163 184 / 16%);
  }

  :deep(.factor-tabs .el-tabs__item) {
    font-weight: 600;
    color: var(--el-text-color-secondary, var(--art-gray-700));
  }

  :deep(.factor-tabs .el-tabs__item.is-active) {
    color: var(--el-color-primary-light-3, var(--art-primary));
  }

  :deep(.factor-tabs .el-tabs__active-bar) {
    background: linear-gradient(90deg, var(--art-primary), var(--art-primary));
  }

  .fa-chart-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    font-size: 14px;
    color: var(--el-text-color-placeholder, var(--art-gray-600));
  }

  /* 因子评分卡片增强 */
  .fa-kpi-score-card {
    border-left: 3px solid var(--chart-4);
  }

  .fa-grade-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 22px;
    height: 22px;
    margin-left: 6px;
    font-size: 12px;
    font-weight: 800;
    vertical-align: middle;
    background: rgb(139 92 246 / 10%);
    border: 1px solid rgb(139 92 246 / 20%);
    border-radius: 6px;
  }

  .fa-grade-badge.text-green-500 {
    background: rgb(34 197 94 / 10%);
    border-color: rgb(34 197 94 / 20%);
  }

  .fa-grade-badge.text-blue-500 {
    background: rgb(59 130 246 / 10%);
    border-color: rgb(59 130 246 / 20%);
  }

  .fa-grade-badge.text-yellow-500 {
    background: rgb(234 179 8 / 10%);
    border-color: rgb(234 179 8 / 20%);
  }

  .fa-grade-badge.text-red-500 {
    background: rgb(239 68 68 / 10%);
    border-color: rgb(239 68 68 / 20%);
  }
</style>
