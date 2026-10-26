<template>
  <div class="risk-panel">
    <!-- 空状态 -->
    <QuantEmptyState
      v-if="!hasData"
      icon="ri-shield-check-line"
      title="暂无风险数据"
      description="运行回测后，风险分析结果将显示在此处"
    />

    <template v-else>
      <!-- 左侧配置面板（embedded=true 时隐藏） -->
      <RiskConfigPanel
        v-if="!embedded"
        v-model:var-confidence="varConfidence"
        v-model:risk-period="riskPeriod"
        v-model:benchmark="benchmark"
      />

      <!-- 风险概览 KPI -->
      <RiskKpiGrid
        :risk-metrics="riskMetrics"
        :active-var="activeVar"
        :active-c-var="activeCVar"
        :var-confidence="varConfidence"
        :risk-period="riskPeriod"
        :risk-grade="riskGrade"
        :risk-grade-class="riskGradeClass"
        :risk-grade-desc="riskGradeDesc"
        :format-percent="formatPercent"
      />

      <!-- 止损建议 -->
      <RiskAdviceCard icon="ri-alert-line" title="止损建议">
        <div class="advice-item">
          <span class="advice-label">激进止损</span>
          <span class="advice-value danger">{{ formatPercent(activeVar * 1.5) }}</span>
          <span class="advice-hint">日内最大容忍损失</span>
        </div>
        <div class="advice-item">
          <span class="advice-label">标准止损</span>
          <span class="advice-value warning">{{ formatPercent(activeVar * 2) }}</span>
          <span class="advice-hint">常规止损线</span>
        </div>
        <div class="advice-item">
          <span class="advice-label">保守止损</span>
          <span class="advice-value info">{{ formatPercent(riskMetrics.maxDrawdown * 0.5) }}</span>
          <span class="advice-hint">最大回撤 50% 时触发</span>
        </div>
      </RiskAdviceCard>

      <!-- 回撤曲线（复用） -->
      <div class="chart-card glass-card">
        <h3 class="chart-title">水下回撤曲线</h3>
        <div ref="drawdownChartRef" class="chart-container"></div>
      </div>

      <!-- 风险因子分解 -->
      <RiskFactorBreakdown :risk-metrics="riskMetrics" />

      <!-- P10: Alpha/Beta 基准对比解读 -->
      <RiskAdviceCard
        icon="ri-links-line"
        title="基准对比解读"
        style="background: linear-gradient(135deg, rgb(139 92 246 / 6%), rgb(30 41 59 / 2%))"
      >
        <template #header-extra>
          <span
            class="advice-hint"
            style="margin-left: auto; font-size: 11px; color: var(--text-muted)"
            >Alpha = 年化超额收益 · Beta = 市场敏感度</span
          >
        </template>
        <div class="advice-item">
          <span class="advice-label">Alpha</span>
          <span class="advice-value" :class="riskMetrics.alpha >= 0 ? 'success' : 'danger'">{{
            formatPercent(riskMetrics.alpha)
          }}</span>
          <span class="advice-hint">{{ alphaNarrative }}</span>
        </div>
        <div class="advice-item">
          <span class="advice-label">Beta</span>
          <span class="advice-value">{{ riskMetrics.beta.toFixed(3) }}</span>
          <span class="advice-hint">{{ betaNarrative }}</span>
        </div>
        <div class="advice-item">
          <span class="advice-label">信息比率</span>
          <span class="advice-value">{{ riskMetrics.infoRatio.toFixed(3) }}</span>
          <span class="advice-hint">{{ infoRatioNarrative }}</span>
        </div>
        <div class="advice-item">
          <span class="advice-label">跟踪误差</span>
          <span class="advice-value">{{ formatPercent(trackingError) }}</span>
          <span class="advice-hint">策略与基准的收益偏差程度</span>
        </div>
      </RiskAdviceCard>

      <!-- 历史日收益表 -->
      <div class="glass-card" style="padding: 20px">
        <h3 class="chart-title" style="margin-bottom: 14px">历史日收益（最近30日）</h3>
        <el-table :data="recentReturns" stripe size="small">
          <el-table-column prop="date" label="日期" width="120" />
          <el-table-column label="日收益率" width="120">
            <template #default="{ row }">
              <span :class="row.ret >= 0 ? 'up' : 'down'">{{ formatPercent(row.ret) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="nav" label="净值" />
        </el-table>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import QuantEmptyState from './QuantEmptyState.vue'
  import RiskKpiGrid from './RiskKpiGrid.vue'
  import RiskConfigPanel from './RiskConfigPanel.vue'
  import RiskAdviceCard from './RiskAdviceCard.vue'
  import RiskFactorBreakdown from './RiskFactorBreakdown.vue'
  import { useRiskMetrics } from './useRiskMetrics'
  import { formatPercent } from '@/utils/format'
  import { useRiskDrawdownChart } from './useRiskDrawdownChart'

  defineOptions({ name: 'RiskMetricsPanel' })

  withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false })

  // ── 风险指标与解读 ──
  const {
    lastResult,
    hasData,
    normalizedTimestamps,
    varConfidence,
    riskPeriod,
    benchmark,
    riskMetrics,
    activeVar,
    activeCVar,
    riskGrade,
    riskGradeClass,
    riskGradeDesc,
    alphaNarrative,
    betaNarrative,
    infoRatioNarrative,
    trackingError,
    recentReturns
  } = useRiskMetrics()

  // ── 水下回撤曲线 ──
  const { drawdownChartRef } = useRiskDrawdownChart({
    hasData,
    equityCurve: () => lastResult.value?.equityCurve,
    timestamps: normalizedTimestamps
  })
</script>

<style scoped lang="scss">
  /* ============================================================
     风险指标面板 - 全局主题统一配色
     完全对齐项目 design system，支持主题切换
     ============================================================ */
  .risk-panel {
    display: flex;
    flex-direction: column;
    gap: 16px;

    /* 使用项目全局主题变量 */
    --risk-ink: var(--art-gray-900);
    --risk-soft: var(--art-gray-600);
    --risk-line: var(--art-card-border);
    --risk-surface: var(--default-box-color);
    --risk-display-font: 'Bahnschrift', 'Aptos Display', 'Segoe UI', sans-serif;
  }

  .risk-kpi-grid {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 12px;
  }

  .risk-kpi-card {
    position: relative;
    min-height: 122px;
    padding: 16px;
    overflow: hidden;
    text-align: left;
    background: var(--risk-surface);
    border: 1px solid var(--risk-line);
    border-radius: var(--radius-lg);
    box-shadow:
      inset 0 1px 0 color-mix(in srgb, var(--art-gray-0) 76%, transparent),
      var(--shadow-lg);

    &::before {
      position: absolute;
      inset: 0 auto 0 0;
      width: 4px;
      content: '';
      background: linear-gradient(
        180deg,
        color-mix(in srgb, var(--el-color-warning) 80%, transparent),
        transparent
      );
    }

    .kpi-label {
      margin-bottom: 8px;
      font-size: 11px;
      font-weight: 800;
      color: var(--art-gray-500);
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }

    .kpi-value {
      font-family: var(--risk-display-font);
      font-size: 24px;
      font-weight: 800;
      line-height: 1.08;
      color: var(--risk-ink);
      letter-spacing: -0.03em;

      &.up {
        color: var(--el-color-success);
      }

      &.down {
        color: var(--el-color-danger);
      }
    }

    .kpi-hint {
      margin-top: 6px;
      font-size: 11px;
      line-height: 1.5;
      color: var(--risk-soft);
    }

    &--var {
      background:
        linear-gradient(
          180deg,
          color-mix(in srgb, var(--art-gray-0) 96%, transparent),
          color-mix(
            in srgb,
            var(--el-color-danger) 6%,
            color-mix(in srgb, var(--art-gray-0) 94%, transparent)
          )
        ),
        radial-gradient(
          circle at top right,
          color-mix(in srgb, var(--el-color-danger) 8%, transparent),
          transparent 28%
        );
      border-color: color-mix(in srgb, var(--el-color-danger) 16%, var(--risk-line));
    }

    &--cvar {
      background:
        linear-gradient(
          180deg,
          color-mix(in srgb, var(--art-gray-0) 96%, transparent),
          color-mix(
            in srgb,
            var(--el-color-warning) 6%,
            color-mix(in srgb, var(--art-gray-0) 94%, transparent)
          )
        ),
        radial-gradient(
          circle at top right,
          color-mix(in srgb, var(--el-color-warning) 8%, transparent),
          transparent 28%
        );
      border-color: color-mix(in srgb, var(--el-color-warning) 16%, var(--risk-line));
    }

    &--rating {
      grid-column: span 1;
    }
  }

  .risk-grade {
    font-size: 20px;

    &.grade-critical {
      color: var(--el-color-danger);
    }

    &.grade-high {
      color: var(--el-color-warning);
    }

    &.grade-medium {
      color: color-mix(in srgb, var(--el-color-warning) 85%, var(--art-gray-600));
    }

    &.grade-low {
      color: var(--el-color-success);
    }
  }

  .advice-item {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: 4px;
    min-width: 140px;
    padding: 14px;
    text-align: left;
    background: color-mix(in srgb, var(--art-gray-0) 72%, transparent);
    border: 1px solid color-mix(in srgb, var(--art-gray-400) 12%, transparent);
    border-radius: var(--radius-lg);

    .advice-label {
      font-size: 11px;
      font-weight: 800;
      color: var(--art-gray-500);
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }

    .advice-value {
      font-family: var(--risk-display-font);
      font-size: 20px;
      font-weight: 800;

      &.danger {
        color: var(--el-color-danger);
      }

      &.warning {
        color: var(--el-color-warning);
      }

      &.info {
        color: var(--theme-color);
      }

      &.success {
        color: var(--el-color-success);
      }
    }

    .advice-hint {
      font-size: 11px;
      line-height: 1.5;
      color: var(--risk-soft);
    }
  }

  .chart-card {
    padding: 20px;
    background: var(--risk-surface);
    border: 1px solid color-mix(in srgb, var(--art-gray-0) 72%, transparent);
    border-radius: var(--radius-xl);
    box-shadow: var(--shadow-xl);
  }

  .chart-title {
    margin: 0 0 16px;
    font-size: 15px;
    font-weight: 800;
    color: var(--risk-ink);
    letter-spacing: 0.02em;
  }

  .chart-container {
    height: 240px;
    overflow: visible;
  }

  .up {
    color: var(--el-color-success);
  }

  .down {
    color: var(--el-color-danger);
  }

  /* 暗黑主题适配 */
  :global(html.dark) {
    .risk-kpi-card {
      box-shadow:
        inset 0 1px 0 color-mix(in srgb, var(--art-gray-700) 30%, transparent),
        var(--shadow-lg);

      &::before {
        background: linear-gradient(
          180deg,
          color-mix(in srgb, var(--el-color-warning) 60%, transparent),
          transparent
        );
      }

      .kpi-label {
        color: var(--art-gray-400);
      }
    }

    .risk-kpi-card--var {
      background:
        linear-gradient(
          180deg,
          color-mix(in srgb, var(--art-gray-800) 80%, transparent),
          color-mix(in srgb, var(--el-color-danger) 8%, transparent)
        ),
        radial-gradient(
          circle at top right,
          color-mix(in srgb, var(--el-color-danger) 12%, transparent),
          transparent 28%
        );
      border-color: color-mix(in srgb, var(--el-color-danger) 25%, var(--art-gray-700));
    }

    .risk-kpi-card--cvar {
      background:
        linear-gradient(
          180deg,
          color-mix(in srgb, var(--art-gray-800) 80%, transparent),
          color-mix(in srgb, var(--el-color-warning) 8%, transparent)
        ),
        radial-gradient(
          circle at top right,
          color-mix(in srgb, var(--el-color-warning) 12%, transparent),
          transparent 28%
        );
      border-color: color-mix(in srgb, var(--el-color-warning) 25%, var(--art-gray-700));
    }

    .advice-item {
      background: color-mix(in srgb, var(--art-gray-800) 60%, transparent);
      border-color: color-mix(in srgb, var(--art-gray-700) 30%, transparent);

      .advice-label {
        color: var(--art-gray-400);
      }
    }

    .chart-card {
      border-color: color-mix(in srgb, var(--art-gray-700) 50%, transparent);
      box-shadow: var(--shadow-xl);
    }
  }

  @media (width <= 1800px) {
    .risk-kpi-grid {
      grid-template-columns: repeat(5, 1fr);
    }
  }

  @media (max-width: $breakpoint-wide) {
    .risk-kpi-grid {
      grid-template-columns: repeat(3, 1fr);
    }
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .risk-kpi-grid {
      grid-template-columns: repeat(2, 1fr);
    }
  }

  @media (max-width: ($breakpoint-sm - 1px)) {
    .risk-kpi-grid {
      grid-template-columns: 1fr;
    }
  }
</style>
