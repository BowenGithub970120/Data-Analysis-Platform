<template>
  <div class="bh-gate-kpi">
    <div v-for="item in kpis" :key="item.key" class="bh-gate-kpi__cell glass-card">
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
      <div
        class="bh-gate-kpi__value"
        :class="item.tone === 'up' ? 'is-up' : item.tone === 'down' ? 'is-down' : ''"
      >
        {{ item.value }}
      </div>
      <div class="bh-gate-kpi__hint">{{ item.hint }}</div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { ResultKpi } from '../composables/useBacktestGate'

  defineProps<{ kpis: ResultKpi[] }>()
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
    font-size: 28px;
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
