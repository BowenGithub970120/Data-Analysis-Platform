<template>
  <div class="tm-status" role="status" aria-live="polite">
    <div class="tm-status__main">
      <span v-if="verdict.showCode" class="tm-status__code" :class="`is-${verdict.cls}`">
        {{ verdict.code }}
      </span>
      <strong class="tm-status__headline">{{ verdict.headline }}</strong>
      <span v-if="checks.length" class="tm-status__checks">
        <span v-for="c in checks" :key="c.key" class="tm-status__check">
          {{ c.label }} <b>{{ c.value }}</b> <i>{{ c.threshold }}</i>
          <em :class="c.ok ? 'is-ok' : 'is-bad'">{{ c.ok ? '✓' : '✕' }}</em>
        </span>
      </span>
      <p
        v-for="(line, i) in verdict.details"
        :key="i"
        class="tm-status__detail"
        :class="{ 'is-error': line.isError }"
      >
        {{ line.text }}
      </p>
      <div class="tm-status__source">
        <span>{{ sourceText }}</span>
        <span>{{ resultMeta.strategyName }}</span>
        <span>{{ resultMeta.stockCode }}</span>
        <span>{{ resultMeta.startDate }} ~ {{ resultMeta.endDate }}</span>
        <span v-if="sourceLabel" class="tm-status__source-tag">指标口径 {{ sourceLabel }}</span>
      </div>
    </div>
    <div class="tm-status__actions">
      <slot name="actions" />
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { GateCheck } from '../../composables/useBacktestGate'
  import type { HeroVerdict } from '../../composables/useBacktestHero'

  defineProps<{
    verdict: HeroVerdict
    checks: GateCheck[]
    sourceText: string
    sourceLabel?: string
    resultMeta: {
      strategyName: string
      stockCode: string
      startDate: string
      endDate: string
    }
  }>()
</script>
