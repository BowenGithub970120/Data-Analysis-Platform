<template>
  <!-- 风险因子分解 -->
  <div class="glass-card" style="padding: 20px">
    <h3 class="chart-title" style="margin-bottom: 14px">风险因子分解</h3>
    <div class="factor-grid">
      <div class="factor-item">
        <div class="factor-name">系统性风险 (Beta)</div>
        <div class="factor-bar">
          <div
            class="factor-fill"
            :style="{
              width: Math.min(100, Math.abs(riskMetrics.beta) * 80) + '%',
              background: riskMetrics.beta > 1 ? 'var(--art-error)' : 'var(--art-success)'
            }"
          ></div>
        </div>
        <div class="factor-value">{{ riskMetrics.beta.toFixed(3) }}</div>
      </div>
      <div class="factor-item">
        <div class="factor-name">波动率风险</div>
        <div class="factor-bar">
          <div
            class="factor-fill"
            :style="{
              width: Math.min(100, riskMetrics.volatility * 500) + '%',
              background: 'var(--art-warning)'
            }"
          ></div>
        </div>
        <div class="factor-value">{{ (riskMetrics.volatility * 100).toFixed(2) }}%</div>
      </div>
      <div class="factor-item">
        <div class="factor-name">最大回撤风险</div>
        <div class="factor-bar">
          <div
            class="factor-fill"
            :style="{
              width: Math.min(100, Math.abs(riskMetrics.maxDrawdown) * 200) + '%',
              background: 'var(--art-error)'
            }"
          ></div>
        </div>
        <div class="factor-value">{{ formatPercent(riskMetrics.maxDrawdown) }}</div>
      </div>
      <div class="factor-item">
        <div class="factor-name">尾部风险 (Tail Ratio)</div>
        <div class="factor-bar">
          <div
            class="factor-fill"
            :style="{
              width: Math.min(100, riskMetrics.tailRatio * 50) + '%',
              background: 'var(--art-purple, #8b5cf6)'
            }"
          ></div>
        </div>
        <div class="factor-value">{{ riskMetrics.tailRatio.toFixed(3) }}</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { formatPercent } from './useRiskMetrics'

  defineOptions({ name: 'RiskFactorBreakdown' })

  defineProps<{
    riskMetrics: {
      beta: number
      volatility: number
      maxDrawdown: number
      tailRatio: number
    }
  }>()
</script>

<style scoped lang="scss">
  .chart-title {
    margin: 0 0 16px;
    font-size: 15px;
    font-weight: 800;
    color: var(--risk-ink);
    letter-spacing: 0.02em;
  }

  .factor-grid {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .factor-item {
    display: grid;
    grid-template-columns: 140px 1fr 80px;
    gap: 12px;
    align-items: center;

    .factor-name {
      font-size: 12px;
      color: var(--risk-soft);
    }

    .factor-bar {
      height: 8px;
      overflow: hidden;
      background: color-mix(in srgb, var(--art-gray-400) 18%, transparent);
      border-radius: 999px;
    }

    .factor-fill {
      height: 100%;
      border-radius: 999px;
      transition: width 0.4s;
    }

    .factor-value {
      font-size: 13px;
      font-weight: 700;
      color: var(--risk-ink);
      text-align: right;
    }
  }

  /* 暗黑主题适配 */
  :global(html.dark) {
    .factor-bar {
      background: color-mix(in srgb, var(--art-gray-600) 25%, transparent);
    }
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .factor-item {
      grid-template-columns: 1fr;
      gap: 4px;
    }
  }
</style>
