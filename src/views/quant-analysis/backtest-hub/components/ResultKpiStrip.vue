<template>
  <div class="bh-gate-kpi" role="group" aria-label="回测准入证据指标">
    <div
      v-for="item in kpis"
      :key="item.key"
      class="bh-gate-kpi__cell glass-card"
      role="group"
      :aria-label="`${item.label} ${item.value}；${item.admission === null ? '参考指标' : item.admission ? '达到准入红线' : '未达到准入红线'}；${item.hint}`"
    >
      <div class="bh-gate-kpi__label">
        <span>{{ item.label }}</span>
        <span
          v-if="item.admission !== null"
          class="bh-gate-kpi__flag"
          :class="item.admission ? 'is-ok' : 'is-bad'"
        >
          {{ item.admission ? '✓ 达标' : '✕ 未达标' }}
        </span>
      </div>
      <div class="bh-gate-kpi__value" :class="valueTone(item)">
        {{ item.value }}
      </div>
      <div class="bh-gate-kpi__hint">{{ item.hint }}</div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { ResultKpi } from '../composables/useBacktestGate'

  defineProps<{ kpis: ResultKpi[] }>()

  // 仅总收益率承担涨跌语义；回撤/夏普/胜率保持中性，达标判定独立在 label 行
  const valueTone = (item: ResultKpi): string =>
    item.key !== 'totalReturn'
      ? ''
      : item.tone === 'up'
        ? 'is-up'
        : item.tone === 'down'
          ? 'is-down'
          : ''
</script>

<style lang="scss" scoped>
  .bh-gate-kpi {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: var(--qa-space-4);
    margin-top: var(--qa-space-4);
  }

  .bh-gate-kpi__cell {
    padding: var(--qa-space-4) var(--qa-space-5);
    border-radius: var(--radius-lg);
  }

  .bh-gate-kpi__label {
    display: flex;
    gap: var(--qa-space-2);
    align-items: center;
    justify-content: space-between;
    font-size: 12px;
    font-weight: 600;
    color: var(--qa-text-sub);
    letter-spacing: 0.02em;
  }

  .bh-gate-kpi__flag {
    font-size: 11px;
    font-weight: 600;
    white-space: nowrap;
  }

  .bh-gate-kpi__flag.is-ok {
    color: var(--el-color-success);
  }

  .bh-gate-kpi__flag.is-bad {
    color: var(--el-color-danger);
  }

  .bh-gate-kpi__value {
    margin-top: var(--qa-space-2);
    font-size: var(--qa-font-display);
    font-weight: 650;
    font-variant-numeric: tabular-nums;
    line-height: 1.2;
    color: var(--qa-text);
    letter-spacing: -0.02em;
  }

  .bh-gate-kpi__value.is-up {
    color: var(--el-color-danger);
  }

  .bh-gate-kpi__value.is-down {
    color: var(--el-color-success);
  }

  .bh-gate-kpi__hint {
    margin-top: var(--qa-space-1);
    font-size: 12px;
    font-variant-numeric: tabular-nums;
    color: var(--qa-text-sub);
  }

  @media (width <= 960px) {
    .bh-gate-kpi {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }

  @media (width <= 560px) {
    .bh-gate-kpi {
      grid-template-columns: 1fr;
    }
  }
</style>
