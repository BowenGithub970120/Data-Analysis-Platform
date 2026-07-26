<template>
  <div v-if="testResult" class="fe-result-card glass-card">
    <h4 class="fe-props-title">测试结果</h4>
    <template v-if="testResult.valid">
      <div class="fe-result-row">
        <span class="fe-result-label">IC 均值</span>
        <span class="fe-result-value" :class="getICClass(testResult.ic_mean)">{{
          testResult.ic_mean?.toFixed(4) ?? '-'
        }}</span>
      </div>
      <div class="fe-result-row">
        <span class="fe-result-label">ICIR</span>
        <span class="fe-result-value" :class="getICIRClass(testResult.icir)">{{
          testResult.icir?.toFixed(2) ?? '-'
        }}</span>
      </div>
      <div class="fe-result-row">
        <span class="fe-result-label">IC 胜率</span>
        <span class="fe-result-value"
          >{{ ((testResult.ic_win_rate ?? 0) * 100).toFixed(1) }}%</span
        >
      </div>
      <div class="fe-result-row">
        <span class="fe-result-label">样本数</span>
        <span class="fe-result-value">{{ testResult.sample_size ?? '-' }}</span>
      </div>
    </template>
    <div v-else class="fe-result-error">
      <i class="ri-error-warning-line"></i> {{ testResult.error }}
    </div>
  </div>
</template>

<script setup lang="ts">
  interface TestFormulaResult {
    valid?: boolean
    error?: string
    ic_mean?: number
    icir?: number
    ic_win_rate?: number
    sample_size?: number
  }

  defineProps<{
    testResult: TestFormulaResult | null
    getICClass: (v?: number) => string
    getICIRClass: (v?: number) => string
  }>()
</script>

<style lang="scss" scoped>
  @use '../../factor-common';

  .fe-result-card {
    padding: 14px 16px;
  }

  .fe-props-title {
    display: flex;
    gap: 6px;
    align-items: center;
    margin: 0 0 12px;
    font-size: 14px;
    font-weight: 700;
    color: var(--qa-text, #0f172a);
  }

  .fe-result-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 6px 0;
    border-bottom: 1px solid var(--qa-border, rgb(148 163 184 / 12%));

    &:last-child {
      border-bottom: none;
    }
  }

  .fe-result-label {
    font-size: 13px;
    color: var(--qa-text-sub, #64748b);
  }

  .fe-result-value {
    font-size: 14px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
  }

  .fe-result-error {
    display: flex;
    gap: 6px;
    align-items: center;
    font-size: 13px;
    color: var(--art-error);
  }

  .ic-good,
  .icir-good {
    color: var(--art-success);
  }

  .ic-ok,
  .icir-ok {
    color: var(--art-warning);
  }

  .ic-weak,
  .icir-weak {
    color: var(--text-muted);
  }
</style>
