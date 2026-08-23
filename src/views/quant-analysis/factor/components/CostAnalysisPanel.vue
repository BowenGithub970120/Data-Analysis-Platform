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
  import { ref, watch, onMounted, onBeforeUnmount } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import { factorApi } from '@/api/quant/factor'
  import FactorEmptyState from './shared/FactorEmptyState.vue'
  import { useCostAnalysisKpi } from '../composables/analysis/useCostAnalysisKpi'
  import {
    turnoverRef,
    netReturnRef,
    sensitivityRef,
    rebalanceRef,
    capacityRef,
    renderAllCharts,
    renderCollapseCharts,
    setupResizeObserver,
    disposeCharts
  } from '../composables/analysis/useCostAnalysisCharts'

  const { state: globalState, modeParams, markStepComplete } = useGlobalParams()

  const loading = ref(false)
  const result = ref<Awaited<ReturnType<typeof factorApi.costAnalysis>> | null>(null)
  const openCollapse = ref<string[]>([])

  // ── KPI 计算属性 ─────────────────────────────────────────────────────
  const {
    turnoverLabel,
    netReturnLabel,
    netReturnClass,
    grossReturnLabel,
    capacityLabel,
    capitalLabel,
    costRatioLabel,
    rebalanceFreqLabel
  } = useCostAnalysisKpi(
    result,
    () => modeParams.cost.capital,
    () => modeParams.cost.rebalanceFreq
  )

  // ── 折叠面板打开时渲染 ──────────────────────────────────────────────
  watch(openCollapse, (opened) => {
    renderCollapseCharts(result.value, opened)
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
        renderAllCharts(result.value)
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '实盘评估失败'
      ElMessage.error(msg)
    } finally {
      loading.value = false
    }
  }

  // ── Resize + Cleanup ─────────────────────────────────────────────────────────

  onMounted(() => {
    setupResizeObserver('.cap-shell')
  })

  onBeforeUnmount(() => {
    disposeCharts()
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
    display: flex;
    gap: 6px;
    align-items: center;
    margin: 0 0 12px;
    font-size: 13px;
    font-weight: 700;
    color: var(--art-gray-800);

    i {
      color: var(--el-color-primary);
    }
  }

  .cap-params-row {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
  }

  .cap-param-field {
    display: flex;
    flex-shrink: 0;
    gap: 6px;
    align-items: center;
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
    flex-shrink: 0;
    margin-left: auto;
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
    padding: 12px 16px;
    border-radius: var(--radius-lg);

    &--blue {
      background: rgb(59 130 246 / 8%);
      border: 1px solid rgb(59 130 246 / 20%);
    }

    &--green {
      background: rgb(34 197 94 / 8%);
      border: 1px solid rgb(34 197 94 / 20%);
    }

    &--red {
      background: rgb(239 68 68 / 8%);
      border: 1px solid rgb(239 68 68 / 20%);
    }

    &--purple {
      background: rgb(168 85 247 / 8%);
      border: 1px solid rgb(168 85 247 / 20%);
    }

    &--orange {
      background: rgb(249 115 22 / 8%);
      border: 1px solid rgb(249 115 22 / 20%);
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
    margin-top: 4px;
    font-size: 20px;
    font-weight: 700;
    color: var(--art-gray-800);
  }

  .cap-kpi-hint {
    margin-top: 2px;
    font-size: 11px;
    color: var(--art-gray-400);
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
    gap: 8px;
    align-items: center;
    justify-content: center;
    padding: 60px 0;

    &__icon {
      font-size: 48px;
      color: var(--el-border-color);
    }

    &__title {
      margin: 0;
      font-size: 15px;
      font-weight: 600;
      color: var(--art-gray-600);
    }

    &__desc {
      margin: 0;
      font-size: 12px;
      color: var(--art-gray-400);
    }
  }
</style>
