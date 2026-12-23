<template>
  <div class="pf-page quant-page art-full-height animate-slide-up">
    <PageHeader v-bind="header" v-model="activeTab" @retry="retryPerformanceQuery" />

    <div class="pf-content">
      <!-- 回测对比 Tab -->
      <div
        v-if="mountedTabs.has('comparison')"
        v-show="activeTab === 'comparison'"
        class="pf-tab-content glass-card"
      >
        <div class="pf-tab-header">
          <h3><i class="ri-git-compare-line"></i> 回测对比</h3>
          <el-button size="small" type="primary" @click="loadComparisons">
            <i class="ri-refresh-line"></i> 刷新对比记录
          </el-button>
        </div>

        <!-- 绩效摘要 KPI 卡片（getPerformanceSummary） -->
        <div v-if="summary" class="pf-summary-grid">
          <div class="pf-summary-card glass-card">
            <span class="pf-summary-card__label">总收益</span>
            <span
              class="pf-summary-card__value"
              :class="(summary.totalReturn ?? 0) >= 0 ? 'up' : 'down'"
            >
              {{ formatPercent(summary.totalReturn) }}
            </span>
          </div>
          <div class="pf-summary-card glass-card">
            <span class="pf-summary-card__label">年化收益</span>
            <span
              class="pf-summary-card__value"
              :class="(summary.annualReturn ?? 0) >= 0 ? 'up' : 'down'"
            >
              {{ formatPercent(summary.annualReturn) }}
            </span>
          </div>
          <div class="pf-summary-card glass-card">
            <span class="pf-summary-card__label">夏普比率</span>
            <span class="pf-summary-card__value">{{ formatRatio(summary.sharpeRatio) }}</span>
          </div>
          <div class="pf-summary-card glass-card">
            <span class="pf-summary-card__label">最大回撤</span>
            <span class="pf-summary-card__value down">{{
              formatPercent(summary.maxDrawdown)
            }}</span>
          </div>
          <div class="pf-summary-card glass-card">
            <span class="pf-summary-card__label">胜率</span>
            <span class="pf-summary-card__value">{{ formatPercent(summary.winRate) }}</span>
          </div>
          <div class="pf-summary-card glass-card">
            <span class="pf-summary-card__label">盈亏比</span>
            <span class="pf-summary-card__value">{{ formatRatio(summary.profitLossRatio) }}</span>
          </div>
        </div>

        <!-- 多回测对比面板（compareBacktests） -->
        <BacktestCompareSelector
          :comparisons="comparisons"
          :loading="loading"
          :available-backtests="availableBacktests"
          :initial-ids="autoSelectedIds"
          :error="error"
          :unmatched-count="unmatchedCount"
          :missing-ids="missingIds"
          @compare="handleCompare"
        />

        <!-- 已保存的对比记录 -->
        <div v-if="comparisonList.length > 0" class="pf-saved-section">
          <div class="pf-saved-section__title">
            <h4><i class="ri-bookmark-line"></i> 已保存的对比记录</h4>
          </div>
          <div class="pf-comparison-grid">
            <div
              v-for="item in comparisonList"
              :key="item.id"
              class="pf-comparison-card glass-card"
            >
              <div class="pf-comparison-card__header">
                <strong>{{ item.name }}</strong>
                <el-tag size="small">{{ item.comparison_type }}</el-tag>
              </div>
              <div class="pf-comparison-card__meta">
                <span>{{ item.backtest_task_ids?.length || 0 }} 个任务</span>
                <span>{{ formatTime(item.created_at) }}</span>
              </div>
              <div
                v-if="item.comparison_data?.metrics_comparison"
                class="pf-comparison-card__metrics"
              >
                <div
                  v-for="(val, key) in item.comparison_data.metrics_comparison as Record<
                    string,
                    number
                  >"
                  :key="key"
                  class="pf-metric-row"
                >
                  <span class="pf-metric-row__label">{{ key }}</span>
                  <span class="pf-metric-row__value">{{
                    typeof val === 'number' ? val.toFixed(4) : val
                  }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 因子表现 Tab：后端 /performance/factors 从未实现，且真实 IC 分析需要
           标的参数（与本页语义不匹配），完整能力已收敛至「因子研究」菜单。
           此处不再渲染永不工作的表格，仅保留入口引导。 -->
      <div
        v-if="mountedTabs.has('factors')"
        v-show="activeTab === 'factors'"
        class="pf-tab-content glass-card"
      >
        <div class="pf-tab-header">
          <h3><i class="ri-flashlight-line"></i> 因子表现</h3>
          <el-button size="small" type="primary" @click="$router.push('/quant-analysis/factor')">
            <i class="ri-arrow-right-line"></i> 进入因子研究
          </el-button>
        </div>

        <div class="pf-factor-guide">
          <i class="ri-flashlight-line"></i>
          <p>
            因子 IC / ICIR / 分层收益等表现分析已在
            <strong>量化分析 → 因子研究</strong> 提供，请前往该菜单查看。
          </p>
        </div>
      </div>

      <!-- 策略归因 Tab -->
      <div
        v-if="mountedTabs.has('attribution')"
        v-show="activeTab === 'attribution'"
        class="pf-tab-content glass-card"
      >
        <div class="pf-tab-header">
          <h3><i class="ri-pie-chart-2-line"></i> 策略归因</h3>
        </div>

        <!-- 归因类型切换 -->
        <div class="pf-attribution-types">
          <el-radio-group v-model="attributionType" size="small">
            <el-radio-button value="industry">行业归因</el-radio-button>
            <el-radio-button value="style">风格归因</el-radio-button>
            <el-radio-button value="stock">个股归因</el-radio-button>
          </el-radio-group>
        </div>

        <!-- 归因瀑布图（占位框架，数据接口未就绪） -->
        <div class="pf-attribution-chart">
          <QuantEmptyState
            type="no-data"
            title="归因分析图表"
            :description="attributionChartDescription"
            icon="ri-bar-chart-box-line"
          />
        </div>

        <!-- 归因明细表（占位） -->
        <div class="pf-attribution-table">
          <h4><i class="ri-table-line"></i> 归因明细</h4>
          <el-table :data="attributionTableData" size="small" stripe>
            <el-table-column prop="name" label="归因项" min-width="120" />
            <el-table-column prop="contribution" label="贡献收益" min-width="100">
              <template #default="{ row }">
                <span :class="row.contribution >= 0 ? 'up' : 'down'">
                  {{ formatPercent(row.contribution / 100) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="contributionPct" label="贡献占比" min-width="100">
              <template #default="{ row }">
                {{ formatPercent(row.contributionPct / 100) }}
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { useQuantPageHeader } from '@/views/quant-analysis/page-config'
  import { ref, onMounted, watch, computed } from 'vue'
  import { useRoute } from 'vue-router'
  import PageHeader from '../components/PageHeader.vue'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import BacktestCompareSelector from './components/ComparisonPanel.vue'
  import { comparisonApi, type ComparisonItem } from '@/api/quant/comparison'
  import { usePerformanceDashboard } from './composables/usePerformanceDashboard'
  import { useQuantBacktestStore } from '@/store/modules/quant-backtest'
  import type { BacktestResult } from '@/types/quant-analysis'
  import type { ComparisonItem as LocalComparisonItem } from './types'
  import { formatQuantTime } from '../quant-common'
  import { formatPercent, formatRatio } from '@/utils/format'

  defineOptions({ name: 'QuantPerformance' })

  const activeTab = ref('comparison')
  const route = useRoute()

  // ── Tab 状态保持：首次访问才挂载，之后用 v-show 保留表单输入/滚动位置/分页 ──
  const mountedTabs = ref(new Set<string>([activeTab.value]))
  watch(activeTab, (key) => {
    mountedTabs.value.add(key)
  })

  // ── 绩效分析 composable（performanceApi） ──
  const {
    summary,
    comparisons,
    loading,
    error,
    unmatchedCount,
    missingIds,
    fetchSummary,
    fetchCompare
  } = usePerformanceDashboard()
  const header = useQuantPageHeader('performance', { loading, error })

  // ── 已保存的对比记录（comparisonApi） ──
  const comparisonList = ref<ComparisonItem[]>([])
  const loadingComparison = ref(false)

  // ── 可选回测列表（供 ComparisonPanel 选择） ──
  const availableBacktests = ref<LocalComparisonItem[]>([])
  /** 自动复查时预选的 ID，保持选择器与已加载数据一致 */
  const autoSelectedIds = ref<string[]>([])
  const backtestStore = useQuantBacktestStore()

  // ── 策略归因 Tab（UI 框架，数据接口未就绪） ──
  const attributionType = ref<'industry' | 'style' | 'stock'>('industry')
  const attributionTableData = ref<
    Array<{ name: string; contribution: number; contributionPct: number }>
  >([])
  const attributionChartDescription = computed(
    () =>
      `完成回测后，此处将展示${
        attributionType.value === 'industry'
          ? '行业归因'
          : attributionType.value === 'style'
            ? '风格归因'
            : '个股归因'
      }瀑布图。数据接口尚未就绪，当前为占位框架。`
  )

  async function loadAvailableBacktests() {
    try {
      const history = await backtestStore.loadBacktestHistory()
      availableBacktests.value = (history || []).map((r: BacktestResult) => ({
        id: r.id,
        name: `${r.strategyName} · ${r.stockCode}`,
        strategyName: r.strategyName,
        symbol: r.stockCode,
        startDate: r.startDate,
        endDate: r.endDate,
        metrics: {
          totalReturn: r.totalReturn,
          annualReturn: r.annualReturn,
          sharpeRatio: r.sharpeRatio,
          maxDrawdown: r.maxDrawdown,
          winRate: r.winRate,
          profitLossRatio: r.profitLossRatio,
          totalTrades: 0
        }
      }))
    } catch {
      availableBacktests.value = []
    }
  }

  /** 多回测对比 + 摘要 */
  async function handleCompare(backtestIds: string[]): Promise<void> {
    await fetchCompare(backtestIds)
    // 对比完成后，获取第一个回测的绩效摘要
    if (backtestIds.length > 0) {
      await fetchSummary(backtestIds[0])
    }
  }

  /** V0.2：查询失败不被空态吞掉，重试回到最近一次查询 */
  function retryPerformanceQuery() {
    const ids = autoSelectedIds.value.length ? [...autoSelectedIds.value] : []
    if (ids.length) void handleCompare(ids)
  }

  /** 加载已保存的对比记录 */
  async function loadComparisons() {
    loadingComparison.value = true
    try {
      const res = await comparisonApi.list()
      comparisonList.value = res?.items ?? []
    } catch {
      comparisonList.value = []
    } finally {
      loadingComparison.value = false
    }
  }

  function formatTime(t: string): string {
    return formatQuantTime(t) || t?.slice(0, 16) || '-'
  }

  /**
   * A5 · 同 ID 复查：打开绩效页即按 backtest_id 读取同一条记录。
   * 优先使用路由 query（支持深链直接定位某次回测），否则回退到最新一条历史记录。
   * handleCompare 内部同时触发 fetchCompare 与 fetchSummary，两个读接口都会被覆盖；
   * 每次 onMounted 都重新查询，等价于「刷新不丢」。
   */
  async function loadByIdOnMount(): Promise<void> {
    await loadAvailableBacktests()
    const queryId = route.query.backtestId
    const targetId =
      (typeof queryId === 'string' ? queryId : '') || availableBacktests.value[0]?.id || ''
    if (!targetId) return
    autoSelectedIds.value = [targetId]
    await handleCompare([targetId])
  }

  onMounted(() => {
    loadComparisons()
    void loadByIdOnMount()
  })
</script>

<style lang="scss" scoped>
  @use '../quant-common' as *;

  .pf-page {
    padding: 18px;
  }

  .pf-content {
    margin-top: 16px;
  }

  .pf-tab-content {
    padding: 16px;
    border-radius: var(--radius-lg);
  }

  .pf-tab-header {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 16px;

    h3 {
      display: flex;
      gap: 6px;
      align-items: center;
      margin: 0;
      font-size: 15px;
      font-weight: 600;
    }
  }

  /* ── 绩效摘要 KPI 卡片 ── */
  .pf-summary-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
    gap: 10px;
    margin-bottom: 16px;
  }

  .pf-summary-card {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 12px 14px;
    border-radius: var(--radius-md);

    &__label {
      font-size: 12px;
      color: var(--text-secondary);
    }

    &__value {
      font-size: 20px;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      color: var(--text-primary);

      &.up {
        color: var(--art-error);
      }

      &.down {
        color: var(--art-success);
      }
    }
  }

  /* ── 已保存对比记录 ── */
  .pf-saved-section {
    padding-top: 16px;
    margin-top: 20px;
    border-top: 1px solid var(--el-border-color-lighter);

    &__title h4 {
      display: flex;
      gap: 6px;
      align-items: center;
      margin: 0 0 12px;
      font-size: 14px;
      font-weight: 600;
    }
  }

  .pf-comparison-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 12px;
  }

  .pf-comparison-card {
    padding: 14px;
    border-radius: var(--radius-lg);

    &__header {
      display: flex;
      gap: 8px;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 8px;
    }

    &__meta {
      display: flex;
      gap: 12px;
      margin-bottom: 10px;
      font-size: 12px;
      color: var(--text-muted);
    }

    &__metrics {
      display: flex;
      flex-direction: column;
      gap: 4px;
      padding-top: 10px;
      border-top: 1px solid var(--el-border-color-lighter);
    }
  }

  .pf-metric-row {
    display: flex;
    justify-content: space-between;
    font-size: 12px;

    &__label {
      color: var(--text-secondary);
    }

    &__value {
      font-weight: 600;
      font-variant-numeric: tabular-nums;
    }
  }

  // 因子表现 Tab 的入口引导卡（替代原永不工作的 FactorPerformancePanel 表格）
  .pf-factor-guide {
    display: flex;
    gap: 12px;
    align-items: center;
    padding: 16px 18px;
    font-size: 13px;
    line-height: 1.7;
    color: var(--text-secondary);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 8px;

    i {
      flex-shrink: 0;
      font-size: 18px;
      color: var(--el-color-primary);
    }

    p {
      margin: 0;
    }

    strong {
      color: var(--text-primary);
    }
  }

  // 策略归因 Tab
  .pf-attribution-types {
    margin: 12px 0 16px;
  }

  .pf-attribution-chart {
    margin-bottom: 16px;
  }

  .pf-attribution-table {
    h4 {
      display: flex;
      gap: 4px;
      align-items: center;
      margin-bottom: 8px;
      font-size: 14px;
      font-weight: 600;
      color: var(--text-primary);
    }
  }
</style>
