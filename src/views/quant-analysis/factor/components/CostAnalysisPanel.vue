<template>
  <div class="cap-shell">
    <!-- 成本参数区 -->
    <div class="glass-card cap-params-card">
      <h4 class="cap-section-title"><i class="ri-money-cny-circle-line" /> 实盘可行性评估</h4>
      <div class="cap-params-row">
        <div class="cap-param-field">
          <span class="cap-param-label">手续费</span>
          <el-select v-model="modeParams.cost.commission" size="small" class="cap-select--sm">
            <el-option label="0.01%" :value="0.0001" />
            <el-option label="0.03%" :value="0.0003" />
            <el-option label="0.05%" :value="0.0005" />
            <el-option label="0.10%" :value="0.001" />
          </el-select>
        </div>

        <div class="cap-param-field">
          <span class="cap-param-label">滑点</span>
          <el-select v-model="modeParams.cost.slippage" size="small" class="cap-select--sm">
            <el-option label="0.05%" :value="0.0005" />
            <el-option label="0.10%" :value="0.001" />
            <el-option label="0.20%" :value="0.002" />
            <el-option label="0.50%" :value="0.005" />
          </el-select>
        </div>

        <div class="cap-param-field">
          <span class="cap-param-label">资金规模</span>
          <el-select v-model="modeParams.cost.capital" size="small" class="cap-select--md">
            <el-option label="100 万" :value="1000000" />
            <el-option label="500 万" :value="5000000" />
            <el-option label="1000 万" :value="10000000" />
            <el-option label="1 亿" :value="100000000" />
          </el-select>
        </div>

        <div class="cap-param-field">
          <span class="cap-param-label">调仓频率</span>
          <el-select v-model="modeParams.cost.rebalanceFreq" size="small" class="cap-select--sm">
            <el-option label="日度" value="daily" />
            <el-option label="周度" value="weekly" />
            <el-option label="月度" value="monthly" />
          </el-select>
        </div>

        <div class="cap-param-field">
          <span class="cap-param-label">预测期</span>
          <el-select v-model="modeParams.cost.forwardDays" size="small" class="cap-select--xs">
            <el-option label="1天" :value="1" />
            <el-option label="3天" :value="3" />
            <el-option label="5天" :value="5" />
            <el-option label="10天" :value="10" />
            <el-option label="20天" :value="20" />
          </el-select>
        </div>

        <div class="cap-param-field">
          <span class="cap-param-label">同行数</span>
          <el-select v-model="modeParams.cost.nPeers" size="small" class="cap-select--xs">
            <el-option label="10" :value="10" />
            <el-option label="20" :value="20" />
            <el-option label="30" :value="30" />
            <el-option label="50" :value="50" />
          </el-select>
        </div>

        <div class="cap-actions">
          <el-button type="primary" size="small" :loading="loading" @click="runCostAnalysis">
            <i :class="loading ? 'ri-loader-4-line animate-spin' : 'ri-play-circle-line'" />
            {{ loading ? '计算中...' : '运行评估' }}
          </el-button>
        </div>
      </div>
    </div>

    <!-- 空状态 -->
    <FactorEmptyState
      v-if="!result && !loading"
      icon="ri-money-cny-circle-line"
      title="实盘可行性评估"
      desc="配置成本参数后，点击「运行评估」分析策略实盘可行性"
    />

    <!-- KPI 卡片行（默认展开） -->
    <div v-if="result" class="glass-card cap-kpi-row">
      <div class="cap-kpi-grid">
        <div class="cap-kpi-card cap-kpi-card--blue">
          <div class="cap-kpi-label">换手率（年化）</div>
          <div class="cap-kpi-value">{{ turnoverLabel }}</div>
          <div class="cap-kpi-hint">{{ rebalanceFreqLabel }}调仓</div>
        </div>
        <div class="cap-kpi-card" :class="netReturnClass">
          <div class="cap-kpi-label">扣费净收益（年化）</div>
          <div class="cap-kpi-value">{{ netReturnLabel }}</div>
          <div class="cap-kpi-hint">vs 毛收益 {{ grossReturnLabel }}</div>
        </div>
        <div class="cap-kpi-card cap-kpi-card--purple">
          <div class="cap-kpi-label">策略容量估算</div>
          <div class="cap-kpi-value">{{ capacityLabel }}</div>
          <div class="cap-kpi-hint">{{ capitalLabel }}规模下</div>
        </div>
        <div class="cap-kpi-card cap-kpi-card--orange">
          <div class="cap-kpi-label">成本占比</div>
          <div class="cap-kpi-value">{{ costRatioLabel }}</div>
          <div class="cap-kpi-hint">手续费+滑点/毛收益</div>
        </div>
      </div>
    </div>

    <!-- 图表区域 -->
    <template v-if="result">
      <!-- 换手率时序（默认展开） -->
      <div class="glass-card cap-chart-card">
        <h4 class="cap-section-title">换手率时序</h4>
        <div ref="turnoverRef" class="cap-chart-area"></div>
      </div>

      <!-- 净收益对比（默认展开） -->
      <div class="glass-card cap-chart-card">
        <h4 class="cap-section-title">净收益 vs 毛收益对比</h4>
        <div ref="netReturnRef" class="cap-chart-area"></div>
      </div>

      <!-- 可折叠 -->
      <el-collapse v-model="openCollapse">
        <el-collapse-item name="sensitivity" title="成本敏感性矩阵（手续费 x 滑点 -> 净收益）">
          <div ref="sensitivityRef" class="cap-chart-area"></div>
        </el-collapse-item>
        <el-collapse-item name="rebalance" title="调仓频率优化">
          <div ref="rebalanceRef" class="cap-chart-area cap-chart-area--sm"></div>
        </el-collapse-item>
        <el-collapse-item name="capacity" title="容量估算分析">
          <div ref="capacityRef" class="cap-chart-area cap-chart-area--sm"></div>
        </el-collapse-item>
      </el-collapse>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { ElMessage } from '@/utils/element'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import { factorApi } from '@/api/quant/factor'
  import FactorEmptyState from './shared/FactorEmptyState.vue'

  const { state: globalState, modeParams, markStepComplete } = useGlobalParams()

  const loading = ref(false)
  const result = ref<Awaited<ReturnType<typeof factorApi.costAnalysis>> | null>(null)
  const openCollapse = ref<string[]>([])

  // ── 图表 ref 和实例 ──────────────────────────────────────────────────────────

  const turnoverRef = ref<HTMLDivElement | null>(null)
  const netReturnRef = ref<HTMLDivElement | null>(null)
  const sensitivityRef = ref<HTMLDivElement | null>(null)
  const rebalanceRef = ref<HTMLDivElement | null>(null)
  const capacityRef = ref<HTMLDivElement | null>(null)

  type ChartInst = ReturnType<typeof echarts.init>
  let turnoverChart: ChartInst | null = null
  let netReturnChart: ChartInst | null = null
  let sensitivityChart: ChartInst | null = null
  let rebalanceChart: ChartInst | null = null
  let capacityChart: ChartInst | null = null

  /** 安全初始化 ECharts */
  function safeInit(
    el: HTMLElement | null | undefined,
    existing: ChartInst | null
  ): ChartInst | null {
    if (!el) return existing
    if (existing) existing.dispose()
    const { clientWidth, clientHeight } = el
    if (clientWidth > 0 && clientHeight > 0) {
      return echarts.init(el)
    }
    return existing
  }

  // ── 计算显示值 ────────────────────────────────────────────────────────────────

  const turnoverLabel = computed(() => {
    const t = result.value?.annualized_turnover
    return t != null ? `${(t * 100).toFixed(1)}%` : '-'
  })

  const netReturnLabel = computed(() => {
    const r = result.value?.net_return_annualized
    return r != null ? `${(r * 100).toFixed(2)}%` : '-'
  })

  const netReturnClass = computed(() => {
    const r = result.value?.net_return_annualized
    if (r == null) return 'cap-kpi-card--gray'
    return r >= 0 ? 'cap-kpi-card--green' : 'cap-kpi-card--red'
  })

  const grossReturnLabel = computed(() => {
    const r = result.value?.gross_return_annualized
    return r != null ? `${(r * 100).toFixed(2)}%` : '-'
  })

  const capacityLabel = computed(() => {
    const c = result.value?.capacity_rmb
    if (c == null) return '-'
    if (c >= 1e8) return `¥${(c / 1e8).toFixed(1)} 亿`
    if (c >= 1e4) return `¥${(c / 1e4).toFixed(0)} 万`
    return `¥${c.toLocaleString()}`
  })

  const capitalLabel = computed(() => {
    const c = modeParams.cost.capital
    if (c >= 1e8) return `${c / 1e8} 亿`
    if (c >= 1e4) return `${c / 1e4} 万`
    return `${c}`
  })

  const costRatioLabel = computed(() => {
    const r = result.value?.cost_ratio
    return r != null ? `${(r * 100).toFixed(1)}%` : '-'
  })

  const rebalanceFreqLabel = computed(() => {
    const map: Record<string, string> = { daily: '日度', weekly: '周度', monthly: '月度' }
    return map[modeParams.cost.rebalanceFreq] || '-'
  })

  // ── 图表渲染 ─────────────────────────────────────────────────────────────────

  function renderTurnoverChart() {
    if (!turnoverRef.value || !result.value) return
    turnoverChart = safeInit(turnoverRef.value, turnoverChart)
    if (!turnoverChart) return

    const series = result.value.turnover_series
    turnoverChart.setOption({
      tooltip: {
        trigger: 'axis',
        formatter: (p: Array<{ name?: string; value?: number }>) =>
          `第 ${p[0]?.name} 期: ${((p[0]?.value ?? 0) * 100).toFixed(2)}%`
      },
      grid: { left: '10%', right: '4%', top: '10%', bottom: '15%' },
      xAxis: { type: 'category', data: series.map((_, i) => i + 1), name: '期数' },
      yAxis: {
        type: 'value',
        name: '换手率',
        axisLabel: { formatter: (v: number) => `${(v * 100).toFixed(1)}%` }
      },
      series: [
        {
          type: 'bar',
          data: series,
          itemStyle: { color: '#3b82f6', borderRadius: [3, 3, 0, 0] }
        }
      ]
    })
  }

  function renderNetReturnChart() {
    if (!netReturnRef.value || !result.value) return
    netReturnChart = safeInit(netReturnRef.value, netReturnChart)
    if (!netReturnChart) return

    const gross = result.value.gross_return_annualized
    const net = result.value.net_return_annualized
    const cost = gross - net

    netReturnChart.setOption({
      tooltip: {
        trigger: 'axis',
        formatter: (p: Array<{ seriesName?: string; value?: number }>) =>
          `${p[0]?.seriesName}: ${((p[0]?.value ?? 0) * 100).toFixed(2)}%`
      },
      grid: { left: '12%', right: '4%', top: '10%', bottom: '15%' },
      xAxis: { type: 'category', data: ['毛收益', '交易成本', '净收益'] },
      yAxis: {
        type: 'value',
        name: '年化收益',
        axisLabel: { formatter: (v: number) => `${(v * 100).toFixed(1)}%` }
      },
      series: [
        {
          type: 'bar',
          data: [
            { value: gross, itemStyle: { color: '#6366f1' } },
            { value: cost, itemStyle: { color: '#ef4444' } },
            { value: net, itemStyle: { color: net >= 0 ? '#22c55e' : '#ef4444' } }
          ],
          barWidth: '40%',
          label: {
            show: true,
            position: 'top',
            formatter: (p: { value: number }) => `${(p.value * 100).toFixed(2)}%`,
            fontSize: 11
          }
        }
      ]
    })
  }

  function renderSensitivityChart() {
    if (!sensitivityRef.value || !result.value) return
    sensitivityChart = safeInit(sensitivityRef.value, sensitivityChart)
    if (!sensitivityChart) return

    const sens = result.value.cost_sensitivity
    if (!sens) return

    const heatData: [number, number, number][] = []
    for (let i = 0; i < sens.slippages.length; i++) {
      for (let j = 0; j < sens.commissions.length; j++) {
        heatData.push([j, i, sens.net_returns[i][j]])
      }
    }

    sensitivityChart.setOption({
      tooltip: {
        position: 'top',
        formatter: (p: { value: [number, number, number] }) =>
          `手续费 ${sens.commissions[p.value[0]]} × 滑点 ${sens.slippages[p.value[1]]}: 净收益 ${(p.value[2] * 100).toFixed(2)}%`
      },
      grid: { left: '15%', right: '12%', top: '8%', bottom: '20%' },
      xAxis: {
        type: 'category',
        data: sens.commissions,
        name: '手续费',
        nameLocation: 'middle',
        nameGap: 28
      },
      yAxis: {
        type: 'category',
        data: sens.slippages,
        name: '滑点',
        nameLocation: 'middle',
        nameGap: 50
      },
      visualMap: {
        min: -0.3,
        max: 0.3,
        calculable: true,
        orient: 'horizontal',
        left: 'center',
        bottom: 0,
        inRange: { color: ['#ef4444', '#fef2f2', '#22c55e'] }
      },
      series: [
        {
          type: 'heatmap',
          data: heatData,
          label: {
            show: true,
            fontSize: 10,
            formatter: (p: { value: [number, number, number] }) =>
              `${(p.value[2] * 100).toFixed(1)}%`
          }
        }
      ]
    })
  }

  function renderRebalanceChart() {
    if (!rebalanceRef.value || !result.value) return
    rebalanceChart = safeInit(rebalanceRef.value, rebalanceChart)
    if (!rebalanceChart) return

    const opt = result.value.rebalance_optimization
    if (!opt) return

    const labels = opt.frequencies.map((f) => f.label)
    const grossData = opt.frequencies.map((f) => f.gross)
    const costData = opt.frequencies.map((f) => f.cost)
    const netData = opt.frequencies.map((f) => f.net)

    rebalanceChart.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { data: ['毛收益', '成本', '净收益'], top: 0 },
      grid: { left: '10%', right: '4%', top: '14%', bottom: '12%' },
      xAxis: { type: 'category', data: labels },
      yAxis: { type: 'value', axisLabel: { formatter: (v: number) => `${(v * 100).toFixed(1)}%` } },
      series: [
        { name: '毛收益', type: 'bar', data: grossData, itemStyle: { color: '#6366f1' } },
        { name: '成本', type: 'bar', data: costData, itemStyle: { color: '#ef4444' } },
        {
          name: '净收益',
          type: 'bar',
          data: netData,
          itemStyle: { color: '#22c55e' },
          label: {
            show: true,
            position: 'top',
            formatter: (p: { value: number }) => `${(p.value * 100).toFixed(1)}%`,
            fontSize: 10
          }
        }
      ]
    })
  }

  function renderCapacityChart() {
    if (!capacityRef.value || !result.value) return
    capacityChart = safeInit(capacityRef.value, capacityChart)
    if (!capacityChart) return

    const capital = result.value.capital
    const capacity = result.value.capacity_rmb

    capacityChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: '15%', right: '4%', top: '10%', bottom: '15%' },
      xAxis: { type: 'category', data: ['当前资金', '策略容量'] },
      yAxis: {
        type: 'value',
        axisLabel: {
          formatter: (v: number) =>
            v >= 1e8 ? `${(v / 1e8).toFixed(1)}亿` : v >= 1e4 ? `${(v / 1e4).toFixed(0)}万` : `${v}`
        }
      },
      series: [
        {
          type: 'bar',
          data: [
            { value: capital, itemStyle: { color: '#3b82f6' } },
            { value: capacity, itemStyle: { color: '#a855f7' } }
          ],
          barWidth: '35%',
          label: {
            show: true,
            position: 'top',
            formatter: (p: { value: number }) =>
              p.value >= 1e8
                ? `¥${(p.value / 1e8).toFixed(1)}亿`
                : p.value >= 1e4
                  ? `¥${(p.value / 1e4).toFixed(0)}万`
                  : `¥${p.value}`,
            fontSize: 11
          }
        }
      ]
    })
  }

  function renderAllCharts() {
    nextTick(() => {
      renderTurnoverChart()
      renderNetReturnChart()
    })
  }

  // 监听折叠面板打开
  watch(openCollapse, async (opened) => {
    await nextTick()
    if (opened.includes('sensitivity')) renderSensitivityChart()
    if (opened.includes('rebalance')) renderRebalanceChart()
    if (opened.includes('capacity')) renderCapacityChart()
  })

  // ── 运行评估 ─────────────────────────────────────────────────────────────────

  async function runCostAnalysis() {
    loading.value = true
    result.value = null

    try {
      const res = await factorApi.costAnalysis({
        symbol: globalState.symbol,
        factor_name: globalState.factorName,
        period: globalState.period,
        count: globalState.count,
        forward_days: modeParams.cost.forwardDays ?? 5,
        n_peers: modeParams.cost.nPeers ?? 20,
        commission: modeParams.cost.commission,
        slippage: modeParams.cost.slippage,
        capital: modeParams.cost.capital,
        rebalance_freq: modeParams.cost.rebalanceFreq
      })

      if (res) {
        result.value = res
        markStepComplete('cost')
        ElMessage.success('实盘评估完成')
        renderAllCharts()
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '实盘评估失败'
      ElMessage.error(msg)
    } finally {
      loading.value = false
    }
  }

  // ── Resize + Cleanup ─────────────────────────────────────────────────────────

  let resizeObserver: ResizeObserver | null = null

  onMounted(() => {
    resizeObserver = new ResizeObserver(() => {
      turnoverChart?.resize()
      netReturnChart?.resize()
      sensitivityChart?.resize()
      rebalanceChart?.resize()
      capacityChart?.resize()
    })
    const shell = document.querySelector('.cap-shell')
    if (shell) resizeObserver.observe(shell)
  })

  onBeforeUnmount(() => {
    resizeObserver?.disconnect()
    turnoverChart?.dispose()
    netReturnChart?.dispose()
    sensitivityChart?.dispose()
    rebalanceChart?.dispose()
    capacityChart?.dispose()
  })

  defineOptions({ name: 'CostAnalysisPanel' })
</script>

<style lang="scss" scoped>
  .cap-shell {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .cap-params-card {
    padding: 16px;
  }

  .cap-section-title {
    font-size: 13px;
    font-weight: 700;
    color: var(--art-gray-800);
    margin: 0 0 12px;
    display: flex;
    align-items: center;
    gap: 6px;

    i {
      color: var(--el-color-primary);
    }
  }

  .cap-params-row {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
  }

  .cap-param-field {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-shrink: 0;
  }

  .cap-param-label {
    font-size: 12px;
    font-weight: 600;
    color: var(--art-gray-600);
    white-space: nowrap;
  }

  .cap-select--sm {
    width: 90px;
  }
  .cap-select--md {
    width: 110px;
  }

  .cap-actions {
    margin-left: auto;
    flex-shrink: 0;
  }

  /* KPI */
  .cap-kpi-row {
    padding: 14px 16px;
  }

  .cap-kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
    gap: 10px;
  }

  .cap-kpi-card {
    border-radius: 10px;
    padding: 12px 16px;

    &--blue {
      background: rgba(59, 130, 246, 0.08);
      border: 1px solid rgba(59, 130, 246, 0.2);
    }
    &--green {
      background: rgba(34, 197, 94, 0.08);
      border: 1px solid rgba(34, 197, 94, 0.2);
    }
    &--red {
      background: rgba(239, 68, 68, 0.08);
      border: 1px solid rgba(239, 68, 68, 0.2);
    }
    &--purple {
      background: rgba(168, 85, 247, 0.08);
      border: 1px solid rgba(168, 85, 247, 0.2);
    }
    &--orange {
      background: rgba(249, 115, 22, 0.08);
      border: 1px solid rgba(249, 115, 22, 0.2);
    }
    &--gray {
      background: var(--el-fill-color-extra-light);
      border: 1px solid var(--el-border-color);
    }
  }

  .cap-kpi-label {
    font-size: 11px;
    color: var(--art-gray-500);
  }
  .cap-kpi-value {
    font-size: 20px;
    font-weight: 700;
    color: var(--art-gray-800);
    margin-top: 4px;
  }
  .cap-kpi-hint {
    font-size: 11px;
    color: var(--art-gray-400);
    margin-top: 2px;
  }

  /* 图表 */
  .cap-chart-card {
    padding: 16px;
  }
  .cap-chart-area {
    height: 240px;
    &--sm {
      height: 180px;
    }
  }

  /* 空状态 */
  .cap-empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 60px 0;
    gap: 8px;

    &__icon {
      font-size: 48px;
      color: var(--el-border-color);
    }
    &__title {
      font-size: 15px;
      font-weight: 600;
      color: var(--art-gray-600);
      margin: 0;
    }
    &__desc {
      font-size: 12px;
      color: var(--art-gray-400);
      margin: 0;
    }
  }
</style>
