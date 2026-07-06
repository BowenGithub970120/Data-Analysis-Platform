<template>
  <div class="csp-shell">
    <!-- 截面分析专属参数行（在全局参数条之下、输出区之上） -->
    <div class="glass-card csp-params">
      <div class="csp-params__row">
        <!-- 多标的选股池 -->
        <div class="csp-param-field csp-param-field--symbols">
          <span class="csp-param-label">选股池</span>
          <el-select
            v-model="modeParams.crossSection.symbols"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            size="small"
            class="csp-symbols-select"
            placeholder="输入标的代码，如 000001.SZ"
          >
            <el-option
              v-for="s in symbolOptions"
              :key="s.value"
              :label="s.label"
              :value="s.value"
            />
          </el-select>
          <el-button size="small" :icon="Plus" title="加入全局标的" @click="addCurrentSymbol" />
        </div>

        <!-- 分组数 -->
        <div class="csp-param-field">
          <span class="csp-param-label">分组数</span>
          <el-select
            v-model="modeParams.crossSection.quantiles"
            size="small"
            class="csp-select--sm"
          >
            <el-option label="3组" :value="3" />
            <el-option label="5组" :value="5" />
            <el-option label="10组" :value="10" />
          </el-select>
        </div>

        <!-- 前向收益期 -->
        <div class="csp-param-field">
          <span class="csp-param-label">前向收益期</span>
          <el-checkbox-group v-model="modeParams.crossSection.periods" size="small">
            <el-checkbox :value="1">1日</el-checkbox>
            <el-checkbox :value="5">5日</el-checkbox>
            <el-checkbox :value="10">10日</el-checkbox>
            <el-checkbox :value="20">20日</el-checkbox>
          </el-checkbox-group>
        </div>

        <!-- 开关 -->
        <div class="csp-param-field csp-param-field--switches">
          <label class="csp-switch-item">
            <el-switch v-model="modeParams.crossSection.demeaned" size="small" />
            <span>demeaned</span>
          </label>
          <label class="csp-switch-item">
            <el-switch v-model="modeParams.crossSection.groupAdjust" size="small" />
            <span>group_adjust</span>
          </label>
          <label class="csp-switch-item">
            <el-switch v-model="modeParams.crossSection.zeroAware" size="small" />
            <span>zero_aware</span>
          </label>
        </div>

        <!-- 操作按钮 -->
        <div class="csp-actions">
          <el-button type="primary" size="small" :loading="alphaLoading" @click="runTearSheet">
            <i :class="alphaLoading ? 'ri-loader-4-line animate-spin' : 'ri-play-circle-line'" />
            {{ alphaLoading ? '分析中...' : '运行截面分析' }}
          </el-button>
          <el-button
            type="warning"
            size="small"
            plain
            :disabled="!alphalensResult"
            @click="handleSaveAndGoBacktest"
          >
            <i class="ri-rocket-line" /> 导出到回测
          </el-button>
        </div>
      </div>
    </div>

    <!-- IC 统计 KPI 卡片行（默认展开） -->
    <div v-if="icSummaryCards.length > 0" class="glass-card csp-kpi-row">
      <div class="csp-kpi-grid">
        <ResultKpiCard
          v-for="(card, idx) in icSummaryCards"
          :key="idx"
          :label="card.label"
          :value="card.value"
          :hint="card.hint"
          :bg-class="card.bgClass"
          :hint-class="card.hintClass"
        />
      </div>
    </div>

    <!-- 空状态提示 -->
    <FactorEmptyState
      v-if="!alphalensResult && !alphaLoading"
      icon="ri-microscope-line"
      title="截面因子分析"
      desc="配置选股池和参数后，点击「运行截面分析」"
    />

    <!-- 图表区域 -->
    <template v-if="alphalensResult">
      <!-- IC 时序（默认展开） -->
      <div class="glass-card csp-chart-card">
        <div class="csp-chart-header">
          <h4 class="csp-chart-title">IC 时序 (Rolling IC)</h4>
        </div>
        <div ref="icTimeRef" class="csp-chart-area"></div>
      </div>

      <!-- 分层收益（默认展开） -->
      <div class="glass-card csp-chart-card">
        <div class="csp-chart-header">
          <h4 class="csp-chart-title">分组累计收益</h4>
        </div>
        <div ref="quantRetRef" class="csp-chart-area"></div>
      </div>

      <!-- 可折叠：IC 自相关 -->
      <el-collapse v-model="openCollapse">
        <el-collapse-item name="fac" title="IC 自相关 (FAC)">
          <div ref="facRef" class="csp-chart-area csp-chart-area--sm"></div>
        </el-collapse-item>
        <el-collapse-item name="turnover" title="换手率时序">
          <div ref="turnoverRef" class="csp-chart-area csp-chart-area--sm"></div>
        </el-collapse-item>
        <el-collapse-item name="alpha" title="Alpha / Beta 归因">
          <div ref="alphaBetaRef" class="csp-chart-area csp-chart-area--sm"></div>
        </el-collapse-item>
      </el-collapse>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, watch, nextTick } from 'vue'
  import { Plus } from '@element-plus/icons-vue'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import { useMultiFactor } from '../composables/analysis/useMultiFactor'
  import { useFactorFormatters } from '../composables/core/useFactorFormatters'
  import FactorEmptyState from './shared/FactorEmptyState.vue'
  import ResultKpiCard from './shared/ResultKpiCard.vue'

  const { state: globalState, modeParams, markStepComplete } = useGlobalParams()
  const { formatNum } = useFactorFormatters()

  // 复用 useMultiFactor 的已有逻辑（截面分析部分）
  const {
    alphaLoading,
    alphalensResult,
    icSummaryCards,
    alphaParams,
    runTearSheet: _runTearSheet,
    renderAlphaCharts,
    handleSaveAndGoBacktest,
    alphaIcChartRef,
    alphaQuantileRetRef,
    alphaFACRef,
    alphaTurnoverRef,
    multiReturnsChartEl: alphaBetaRef
  } = useMultiFactor()

  // 将 CrossSectionPanel 模板中使用的别名映射到 useMultiFactor 的实际导出
  const icTimeRef = alphaIcChartRef
  const quantRetRef = alphaQuantileRetRef
  const facRef = alphaFACRef
  const turnoverRef = alphaTurnoverRef

  // 已展开的折叠面板
  const openCollapse = ref<string[]>([])

  // 标的选项（最近常用 + 全局标的）
  const symbolOptions = computed(() => {
    const syms =
      modeParams.crossSection.symbols.length > 0
        ? modeParams.crossSection.symbols
        : [globalState.symbol]
    return syms.map((s) => ({ value: s, label: s }))
  })

  // 将全局主标的加入选股池
  function addCurrentSymbol() {
    const sym = globalState.symbol.trim().toUpperCase()
    if (sym && !modeParams.crossSection.symbols.includes(sym)) {
      modeParams.crossSection.symbols.push(sym)
    }
  }

  // 运行截面分析（同步参数到 alphaParams 后调用）
  async function runTearSheet() {
    // 将全局参数 + 截面模式专属参数同步到 alphaParams
    alphaParams.symbols =
      modeParams.crossSection.symbols.length > 0
        ? modeParams.crossSection.symbols
        : [globalState.symbol]
    alphaParams.factorName = globalState.factorName
    alphaParams.period = globalState.period
    alphaParams.count = globalState.count
    alphaParams.quantiles = modeParams.crossSection.quantiles
    alphaParams.periods = modeParams.crossSection.periods
    alphaParams.demeaned = modeParams.crossSection.demeaned
    alphaParams.group_adjust = modeParams.crossSection.groupAdjust
    alphaParams.zero_aware = modeParams.crossSection.zeroAware

    await _runTearSheet()
    markStepComplete('crossSection')
    // 渲染图表
    await nextTick()
    renderAlphaCharts()
  }
</script>

<style lang="scss" scoped>
  .csp-shell {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .csp-params {
    padding: 16px;
  }

  .csp-params__row {
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    align-items: center;
  }

  .csp-param-field {
    display: flex;
    flex-shrink: 0;
    gap: 6px;
    align-items: center;

    &--symbols {
      flex: 1;
      min-width: 240px;
    }

    &--switches {
      gap: 10px;
    }
  }

  .csp-param-label {
    font-size: 12px;
    font-weight: 600;
    color: var(--art-gray-600);
    white-space: nowrap;
  }

  .csp-symbols-select {
    flex: 1;
  }

  .csp-select--sm {
    width: 90px;
  }

  .csp-switch-item {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    font-size: 11px;
    color: var(--art-gray-600);
    white-space: nowrap;
    cursor: pointer;
  }

  .csp-actions {
    display: flex;
    flex-shrink: 0;
    gap: 8px;
    margin-left: auto;
  }

  /* KPI 行 */
  .csp-kpi-row {
    padding: 14px 16px;
  }

  .csp-kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
    gap: 10px;
  }

  .csp-kpi-card {
    padding: 14px 16px;
    text-align: center;
    border-radius: var(--radius-lg);

    &__label {
      font-size: 11px;
      opacity: 0.7;
    }

    &__value {
      margin-top: 4px;
      font-size: 18px;
      font-weight: 700;
    }

    &__hint {
      margin-top: 2px;
      font-size: 11px;
    }
  }

  /* 图表卡片 */
  .csp-chart-card {
    padding: 14px 16px;
  }

  .csp-chart-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 10px;
  }

  .csp-chart-title {
    margin: 0;
    font-size: 13px;
    font-weight: 700;
    color: var(--art-gray-800);
  }

  .csp-chart-area {
    height: 240px;

    &--sm {
      height: 180px;
    }
  }

  /* 空状态 */
  .csp-empty {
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
