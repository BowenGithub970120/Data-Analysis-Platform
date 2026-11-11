<template>
  <div class="pf-compare-panel">
    <!-- 顶部选择区域 -->
    <div class="pf-compare-panel__toolbar">
      <el-select
        v-model="selectedIds"
        multiple
        filterable
        placeholder="选择要对比的回测任务"
        style="width: 480px"
        :loading="loading"
        collapse-tags
        collapse-tags-tooltip
      >
        <el-option
          v-for="item in availableBacktests"
          :key="item.id"
          :label="`${item.strategyName} · ${item.symbol}`"
          :value="item.id"
        />
      </el-select>
      <button
        class="quant-btn-primary"
        :disabled="selectedIds.length < 1 || loading"
        @click="handleCompare"
      >
        <i class="ri-git-compare-line"></i>
        <span>对比</span>
      </button>
    </div>

    <!-- 对比表格 -->
    <div v-if="comparisons.length > 0" class="pf-compare-panel__table-wrap">
      <el-table :data="comparisons" stripe size="small" :border="false" class="pf-compare-table">
        <el-table-column prop="strategyName" label="策略名" min-width="120" />
        <el-table-column prop="symbol" label="标的" min-width="110" />
        <el-table-column prop="startDate" label="起始日期" min-width="110" />
        <el-table-column prop="endDate" label="结束日期" min-width="110" />
        <el-table-column label="总收益" min-width="100" align="right">
          <template #default="{ row }">
            <span :class="(row.metrics.totalReturn ?? 0) >= 0 ? 'up' : 'down'">
              {{ formatPercent(row.metrics.totalReturn) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="年化收益" min-width="100" align="right">
          <template #default="{ row }">
            <span :class="(row.metrics.annualReturn ?? 0) >= 0 ? 'up' : 'down'">
              {{ formatPercent(row.metrics.annualReturn) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="Sharpe" min-width="80" align="right">
          <template #default="{ row }">
            {{ formatRatio(row.metrics.sharpeRatio) }}
          </template>
        </el-table-column>
        <el-table-column label="MaxDD" min-width="90" align="right">
          <template #default="{ row }">
            <span class="down">
              {{ formatPercent(row.metrics.maxDrawdown) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="胜率" min-width="80" align="right">
          <template #default="{ row }">
            {{ formatPercent(row.metrics.winRate) }}
          </template>
        </el-table-column>
        <el-table-column label="盈亏比" min-width="80" align="right">
          <template #default="{ row }">
            {{ formatRatio(row.metrics.profitLossRatio) }}
          </template>
        </el-table-column>
        <el-table-column label="交易次数" min-width="80" align="right">
          <template #default="{ row }">
            {{ row.metrics.totalTrades }}
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 资金曲线叠加图 -->
    <div v-if="comparisons.length > 0" class="pf-compare-panel__chart-wrap glass-card">
      <h3 class="pf-compare-panel__chart-title">
        <i class="ri-line-chart-line"></i>
        资金曲线叠加
      </h3>
      <div ref="equityChartRef" class="pf-compare-panel__chart"></div>
    </div>

    <!-- V0.2 / D5：未命中的 ID 显式可见，不伪装成「全部命中」 -->
    <div v-if="(unmatchedCount ?? 0) > 0" class="pf-compare-panel__notice" role="status">
      <i class="ri-error-warning-line" aria-hidden="true"></i>
      有 {{ unmatchedCount }} 个回测 ID 未命中，下方仅展示已命中的记录
      <span v-if="missingIds?.length" class="pf-compare-panel__missing-ids">
        未命中 ID：{{ missingIds.slice(0, 3).join('、')
        }}<template v-if="missingIds.length > 3"> 等</template>
      </span>
    </div>

    <!-- 空状态：查询失败与「尚无数据」分开（None ≠ 0） -->
    <div v-if="comparisons.length === 0 && !loading" class="pf-compare-panel__empty">
      <template v-if="error">
        <i class="ri-error-warning-line" aria-hidden="true"></i>
        <p>查询失败：{{ error }}</p>
        <p class="pf-compare-panel__empty-hint">请稍后重试；此处不显示 0% 兜底值</p>
      </template>
      <template v-else>
        <i class="ri-git-compare-line"></i>
        <p>选择 1 个及以上的回测任务，点击"对比"按钮开始分析</p>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import * as echarts from 'echarts'
  import type { ComparisonItem } from '../types'
  import { formatPercent, formatRatio } from '@/utils/format'
  import { normalizeEquityCurve } from '../utils/equityCurve'

  // 与全局 @/components/quant-analysis/ComparisonPanel.vue（对比记录管理）同名但语义不同：
  // 本组件是「选择多个回测 → 即时发起对比」的受控选择器，故显式改用独立组件名。
  defineOptions({ name: 'BacktestCompareSelector' })

  const props = defineProps<{
    comparisons: ComparisonItem[]
    loading: boolean
    availableBacktests: ComparisonItem[]
    /** 页面按 backtest_id 深链进入时预选的回测 ID（A5 同 ID 复查） */
    initialIds?: string[]
    /** V0.2：查询失败原因，用于区分「无数据」与「查询失败」 */
    error?: string | null
    /** V0.2：请求数与命中数之差 */
    unmatchedCount?: number
    /** V0.3 / D5：后端回吐的具体未命中 ID */
    missingIds?: string[]
  }>()

  const emit = defineEmits<{
    compare: [backtestIds: string[]]
  }>()

  /** 选中的回测 ID 列表 */
  const selectedIds = ref<string[]>([])

  // 深链 / 自动复查时把目标 ID 同步到选择器，避免「数据已加载但选择器为空」的错觉
  watch(
    () => props.initialIds,
    (ids) => {
      if (ids?.length) selectedIds.value = [...ids]
    },
    { immediate: true }
  )

  /** ECharts 图表容器 */
  const equityChartRef = ref<HTMLDivElement | null>(null)
  let equityChart: echarts.ECharts | null = null
  let resizeObserver: ResizeObserver | null = null

  /** 触发对比 */
  function handleCompare(): void {
    if (selectedIds.value.length < 1) return
    emit('compare', [...selectedIds.value])
  }

  /** 初始化资金曲线图表 */
  function initEquityChart(): void {
    if (!equityChartRef.value) return

    const container = equityChartRef.value
    if (container.clientWidth === 0 || container.clientHeight === 0) return

    if (equityChart) {
      equityChart.dispose()
    }

    equityChart = echarts.init(container)

    const chartColors = [
      '#378add',
      '#1d9e75',
      '#f59e0b',
      '#8b5cf6',
      '#ef4444',
      '#06b6d4',
      '#ec4899',
      '#6366f1'
    ]

    const series = props.comparisons.map((item, idx) => ({
      name: `${item.strategyName} · ${item.symbol}`,
      type: 'line' as const,
      smooth: true,
      symbol: 'none',
      lineStyle: { width: 2, color: chartColors[idx % chartColors.length] },
      data: normalizeEquityCurve(item.equityCurve).map((p) => p.value)
    }))

    // 基准线（初始资金 = 1.0）
    if (props.comparisons.length > 0) {
      const firstCurve = props.comparisons[0].equityCurve
      if (firstCurve && firstCurve.length > 0) {
        series.push({
          name: '基准 (1.0)',
          type: 'line' as const,
          smooth: true,
          symbol: 'none',
          lineStyle: {
            width: 1.5,
            color: 'var(--art-gray-500)',
            type: 'dashed'
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          } as any,
          data: firstCurve.map(() => 1.0)
        })
      }
    }

    equityChart.setOption({
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color)',
        borderColor: 'var(--art-card-border)',
        textStyle: {
          color: 'var(--text-primary)',
          fontSize: 12
        }
      },
      legend: {
        bottom: 0,
        textStyle: {
          color: 'var(--text-secondary)',
          fontSize: 12
        }
      },
      grid: {
        top: 16,
        right: 16,
        bottom: 36,
        left: 56
      },
      xAxis: {
        type: 'category',
        data: normalizeEquityCurve(props.comparisons[0]?.equityCurve).map((p) => p.date),
        axisLine: { lineStyle: { color: 'var(--art-card-border)' } },
        axisLabel: { color: 'var(--text-muted)', fontSize: 11 }
      },
      yAxis: {
        type: 'value',
        axisLabel: {
          color: 'var(--text-muted)',
          fontSize: 11,
          // D6：轴值是资金净值 / 金额，不是收益率，不得乘 100 加 %
          formatter: (val: number) => val.toFixed(2)
        },
        splitLine: { lineStyle: { color: 'var(--art-card-border)', type: 'dashed' } }
      },
      series
    })
  }

  /** ResizeObserver 回调 */
  function setupResizeObserver(): void {
    if (!equityChartRef.value) return
    resizeObserver = new ResizeObserver(() => {
      if (equityChartRef.value) {
        const { clientWidth, clientHeight } = equityChartRef.value
        if (clientWidth > 0 && clientHeight > 0) {
          if (!equityChart) {
            initEquityChart()
          } else {
            equityChart.resize()
          }
        }
      }
    })
    resizeObserver.observe(equityChartRef.value)
  }

  watch(
    () => props.comparisons,
    () => {
      nextTick(() => {
        initEquityChart()
      })
    },
    { deep: true }
  )

  onMounted(() => {
    nextTick(() => {
      setupResizeObserver()
      initEquityChart()
    })
  })

  onBeforeUnmount(() => {
    resizeObserver?.disconnect()
    equityChart?.dispose()
  })
</script>

<style lang="scss" scoped>
  @use '../../quant-common';

  .pf-compare-panel {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  /* ── 工具栏 ── */
  .pf-compare-panel__toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
  }

  /* ── 表格容器 ── */
  .pf-compare-panel__table-wrap {
    overflow-x: auto;
  }

  .pf-compare-table {
    font-size: 13px;

    :deep(.el-table__header th) {
      font-size: 11px;
      font-weight: 600;
      color: var(--text-secondary);
      text-transform: uppercase;
      letter-spacing: 0.03em;
      background: transparent;
      border-bottom: 1px solid var(--art-card-border);
    }

    :deep(.el-table__body td) {
      color: var(--text-primary);
      border-bottom: 1px solid var(--art-card-border);
    }

    :deep(.el-table__body tr:hover > td) {
      background: var(--art-hover-color);
    }
  }

  /* ── 图表区域 ── */
  .pf-compare-panel__chart-wrap {
    padding: 16px;
  }

  .pf-compare-panel__chart-title {
    display: flex;
    gap: 8px;
    align-items: center;
    margin: 0 0 12px;
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary);

    i {
      color: var(--art-primary);
    }
  }

  .pf-compare-panel__chart {
    width: 100%;
    height: 320px;
  }

  /* ── V0.2 未命中提示 ── */
  .pf-compare-panel__missing-ids {
    display: block;
    margin-top: var(--qa-space-1);
    word-break: break-all;
    opacity: 0.8;
  }

  .pf-compare-panel__notice {
    display: flex;
    gap: var(--qa-space-2);
    align-items: center;
    padding: 8px 12px;
    margin-bottom: 12px;
    font-size: 13px;
    color: #b45309;
    background: rgb(245 158 11 / 12%);
    border: 1px solid rgb(245 158 11 / 30%);
    border-radius: var(--radius-sm);
  }

  /* ── 空状态 ── */
  .pf-compare-panel__empty {
    display: flex;
    flex-direction: column;
    gap: 12px;
    align-items: center;
    justify-content: center;
    padding: 48px 20px;
    color: var(--text-muted);
    text-align: center;

    i {
      font-size: 48px;
      color: var(--art-gray-400);
    }

    p {
      margin: 0;
      font-size: 14px;
      line-height: 1.6;
    }

    .pf-compare-panel__empty-hint {
      font-size: 12px;
      color: var(--text-muted);
    }
  }
</style>
