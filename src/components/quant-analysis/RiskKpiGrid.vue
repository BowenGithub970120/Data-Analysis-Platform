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
      <div class="kpi-value">{{ formatPercent(riskMetrics.volatility) }}</div>
      <div class="kpi-hint">收益波动程度</div>
    </div>
    <div class="risk-kpi-card">
      <div class="kpi-label">最大回撤</div>
      <div class="kpi-value down">{{ formatPercent(riskMetrics.maxDrawdown) }}</div>
      <div class="kpi-hint">持续 {{ riskMetrics.maxDrawdownDuration }} 天</div>
    </div>
    <div class="risk-kpi-card">
      <div class="kpi-label">Beta</div>
      <div class="kpi-value" :class="riskMetrics.beta > 1 ? 'down' : ''">{{
        riskMetrics.beta.toFixed(2)
      }}</div>
      <div class="kpi-hint">市场敏感度</div>
    </div>
    <div class="risk-kpi-card">
      <div class="kpi-label">Alpha</div>
      <div class="kpi-value" :class="riskMetrics.alpha >= 0 ? 'up' : 'down'">{{
        formatPercent(riskMetrics.alpha)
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
      <div class="kpi-value">{{ riskMetrics.correlation.toFixed(2) }}</div>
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
  }>()
</script>
