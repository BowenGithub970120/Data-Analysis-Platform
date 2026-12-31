<template>
  <div class="tm-kpi-band" role="group" aria-label="回测准入核心指标">
    <div
      v-for="item in kpis"
      :key="item.key"
      class="tm-kpi"
      role="group"
      :aria-label="`${item.label} ${item.value}；${item.admission === null ? '参考指标' : item.admission ? '达到准入红线' : '未达到准入红线'}；${item.hint}`"
    >
      <div class="tm-kpi__label">
        <span>{{ item.label }}</span>
        <em v-if="item.admission !== null" :class="item.admission ? 'is-ok' : 'is-bad'">
          {{ item.admission ? '✓ 达标' : '✕ 未达标' }}
        </em>
      </div>
      <div class="tm-kpi__value" :class="valueTone(item)">{{ item.value }}</div>
      <div class="tm-kpi__hint">{{ item.hint }}</div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { ResultKpi } from '../../composables/useBacktestGate'

  defineProps<{ kpis: ResultKpi[] }>()

  // 仅总收益率承担涨跌语义（A 股口径：涨红跌绿），达标判定独立于色值
  const valueTone = (item: ResultKpi): string =>
    item.key === 'totalReturn'
      ? item.tone === 'up'
        ? 'is-up'
        : item.tone === 'down'
          ? 'is-down'
          : ''
      : ''
</script>
