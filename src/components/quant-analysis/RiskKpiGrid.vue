<template>
  <div class="risk-kpi-grid">
    <div class="risk-kpi-card risk-kpi-card--var">
      <div class="kpi-label">VaR ({{ (varConfidence * 100).toFixed(0) }}%)</div>
      <div class="kpi-value down">{{ formatPercent(activeVar) }}</div>
      <div class="kpi-hint"
        >单{{ riskPeriod === 'daily' ? '日' : '周' }}最大损失（概率
        {{ (varConfidence * 100).toFixed(0) }}%）</div
      >
    </div>
    <div class="risk-kpi-card risk-kpi-card--cvar">
      <div class="kpi-label">CVaR</div>
      <div class="kpi-value down">{{ formatPercent(activeCVar) }}</div>
      <div class="kpi-hint">超出 VaR 的平均损失</div>
    </div>
    <div class="risk-kpi-card">
      <div class="kpi-label">年化波动率</div>
      <div class="kpi-value">{{
        riskMetrics.volatility > 0 ? formatPercent(riskMetrics.volatility) : '—'
      }}</div>
      <div class="kpi-hint">收益波动程度</div>
    </div>
    <div class="risk-kpi-card">
      <div class="kpi-label">最大回撤</div>
      <div class="kpi-value down">{{ formatPercent(riskMetrics.maxDrawdown) }}</div>
      <div class="kpi-hint">持续 {{ riskMetrics.maxDrawdownDuration }} 天</div>
    </div>
    <div class="risk-kpi-card">
      <div class="kpi-label">Beta</div>
      <div class="kpi-value" :class="hasBenchmark && riskMetrics.beta > 1 ? 'down' : ''">{{
        hasBenchmark ? riskMetrics.beta.toFixed(2) : '—'
      }}</div>
      <div class="kpi-hint">市场敏感度</div>
    </div>
    <div class="risk-kpi-card">
      <div class="kpi-label">Alpha</div>
      <div class="kpi-value" :class="hasBenchmark && riskMetrics.alpha >= 0 ? 'up' : 'down'">{{
        hasBenchmark ? formatPercent(riskMetrics.alpha) : '—'
      }}</div>
      <div class="kpi-hint">年化超额收益</div>
    </div>
    <div class="risk-kpi-card risk-kpi-card--rating">
      <div class="kpi-label">风险评级</div>
      <div class="kpi-value risk-grade" :class="riskGradeClass">{{ riskGrade }}</div>
      <div class="kpi-hint">{{ riskGradeDesc }}</div>
    </div>
    <div class="risk-kpi-card risk-kpi-card--secondary">
      <div class="kpi-label">相关系数</div>
      <div class="kpi-value">{{ hasBenchmark ? riskMetrics.correlation.toFixed(2) : '—' }}</div>
      <div class="kpi-hint">策略与基准联动程度</div>
    </div>
    <div class="risk-kpi-card risk-kpi-card--secondary">
      <div class="kpi-label">Omega Ratio</div>
      <div class="kpi-value" :class="riskMetrics.omegaRatio >= 1 ? 'up' : 'down'">{{
        riskMetrics.omegaRatio.toFixed(2)
      }}</div>
      <div class="kpi-hint">正收益总和 / 负收益总和</div>
    </div>
    <div class="risk-kpi-card risk-kpi-card--secondary">
      <div class="kpi-label">Stability</div>
      <div class="kpi-value">{{ riskMetrics.stability.toFixed(2) }}</div>
      <div class="kpi-hint">收益曲线平滑性</div>
    </div>
  </div>
</template>

<script setup lang="ts">
  interface RiskMetrics {
    volatility: number
    maxDrawdown: number
    maxDrawdownDuration: number
    beta: number
    alpha: number
    correlation: number
    omegaRatio: number
    stability: number
  }

  defineProps<{
    riskMetrics: RiskMetrics
    activeVar: number
    activeCVar: number
    varConfidence: number
    riskPeriod: string
    riskGrade: string
    riskGradeClass: string
    riskGradeDesc: string
    formatPercent: (v: number) => string
    /** 结果是否带基准（无基准时 Alpha/Beta/相关系数无意义，显示 —） */
    hasBenchmark?: boolean
  }>()
</script>

<style scoped lang="scss">
  @use '@styles/core/variables.scss' as *;

  /* 说明：这些样式原先写在 RiskMetricsPanel 的 scoped 块里，但卡片是子组件内部节点，
     父组件的 scoped 选择器命中不到（只有子组件根节点会继承父作用域），
     导致栅格内的卡片退化成无样式的纯文本堆叠。样式归位到卡片自己的组件。 */
  .risk-kpi-grid {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: var(--qa-space-3);
  }

  .risk-kpi-card {
    position: relative;
    min-height: 122px;
    padding: var(--qa-space-4);
    overflow: hidden;
    text-align: left;
    background: var(--risk-surface, var(--default-box-color));
    border: 1px solid var(--risk-line, var(--art-card-border));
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
      margin-bottom: var(--qa-space-2);
      font-size: 11px;
      font-weight: 800;
      color: var(--art-gray-500);
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }

    .kpi-value {
      font-family: var(--risk-display-font, 'Bahnschrift', 'Segoe UI', sans-serif);
      font-size: 24px;
      font-weight: 800;
      line-height: 1.08;
      color: var(--risk-ink, var(--art-gray-900));
      letter-spacing: -0.03em;

      &.up {
        color: var(--el-color-success);
      }

      &.down {
        color: var(--el-color-danger);
      }
    }

    .kpi-hint {
      margin-top: var(--qa-space-1);
      font-size: 11px;
      line-height: 1.5;
      color: var(--risk-soft, var(--art-gray-600));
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
      border-color: color-mix(in srgb, var(--el-color-danger) 16%, var(--risk-line, #fff));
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
      border-color: color-mix(in srgb, var(--el-color-warning) 16%, var(--risk-line, #fff));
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
