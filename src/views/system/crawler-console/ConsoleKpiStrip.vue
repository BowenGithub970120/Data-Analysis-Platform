<template>
  <ElCard shadow="never" class="console-kpi-strip" :aria-busy="loading && !connected">
    <div class="console-kpi-strip__grid">
      <div class="console-kpi-strip__item">
        <div class="text-xs text-g-700">今日新增总量</div>
        <ElTooltip v-if="kpi.totalToday === null" content="该数据源暂无此项统计" placement="top">
          <span class="console-kpi-strip__value text-g-700">{{
            displayNumber(kpi.totalToday)
          }}</span>
        </ElTooltip>
        <div v-else class="console-kpi-strip__value text-primary">
          +{{ kpi.totalToday.toLocaleString() }}
        </div>
        <div class="console-kpi-strip__sub text-xs text-g-600">
          <template v-if="kpi.totalRecords !== null">
            累计 {{ kpi.totalRecords.toLocaleString() }} · 资讯 + 6 核心源
          </template>
          <template v-else>累计 — · 资讯 + 6 核心源</template>
        </div>
      </div>

      <div class="console-kpi-strip__item">
        <div class="text-xs text-g-700">运行中任务</div>
        <ElTooltip
          v-if="kpi.activeCount === null || kpi.sourceCount === null"
          content="该数据源暂无此项统计"
          placement="top"
        >
          <span class="console-kpi-strip__value text-g-700">{{ displayRatio() }}</span>
        </ElTooltip>
        <div v-else class="console-kpi-strip__value text-g-900">
          {{ kpi.activeCount }} / {{ kpi.sourceCount }}
        </div>
        <div class="console-kpi-strip__sub text-xs text-g-600">
          {{ loading && !connected ? '连接中…' : '自动刷新中 · 5s' }}
        </div>
      </div>

      <div
        class="console-kpi-strip__item console-kpi-strip__item--action"
        :class="{ 'is-pressed': exceptionFilterActive }"
        role="button"
        tabindex="0"
        :aria-pressed="exceptionFilterActive"
        aria-label="点击筛选异常与待授权数据源"
        @click="emit('toggle-exception-filter')"
        @keydown.enter.prevent="emit('toggle-exception-filter')"
        @keydown.space.prevent="emit('toggle-exception-filter')"
      >
        <div class="text-xs text-g-700">异常待处理</div>
        <ElTooltip
          v-if="kpi.exceptionCount === null"
          content="该数据源暂无此项统计"
          placement="top"
        >
          <span class="console-kpi-strip__value text-g-700">{{
            displayNumber(kpi.exceptionCount)
          }}</span>
        </ElTooltip>
        <div
          v-else
          class="console-kpi-strip__value"
          :class="kpi.exceptionCount > 0 ? 'crawler-status-error' : 'text-g-900'"
        >
          {{ kpi.exceptionCount }}
        </div>
        <div class="console-kpi-strip__sub text-xs text-g-600">
          {{ exceptionFilterActive ? '再次点击取消筛选' : '点击筛选异常与待授权' }}
        </div>
      </div>

      <div class="console-kpi-strip__item">
        <div class="text-xs text-g-700">全局最近更新</div>
        <ElTooltip v-if="!kpi.latestUpdate" content="该数据源暂无此项统计" placement="top">
          <span class="console-kpi-strip__value text-g-700">—</span>
        </ElTooltip>
        <div v-else class="console-kpi-strip__value console-kpi-strip__time">
          {{ formatTime(kpi.latestUpdate) }}
        </div>
        <div class="console-kpi-strip__sub text-xs text-g-600 truncate">
          来源：{{ kpi.latestSource ?? '—' }}
        </div>
      </div>
    </div>
  </ElCard>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { ConsoleKpiSummary } from './composables/console-source-registry'

  const props = withDefaults(
    defineProps<{
      kpi: ConsoleKpiSummary
      loading?: boolean
      connected?: boolean
      exceptionFilterActive?: boolean
    }>(),
    {
      loading: false,
      connected: false,
      exceptionFilterActive: false
    }
  )

  const emit = defineEmits<{
    (e: 'toggle-exception-filter'): void
  }>()

  const isConnecting = computed(() => props.loading && !props.connected)

  function displayNumber(value: number | null): string {
    if (isConnecting.value) return '—'
    return value === null ? '—' : value.toLocaleString()
  }

  function displayRatio(): string {
    if (isConnecting.value || props.kpi.activeCount === null || props.kpi.sourceCount === null) {
      return '—'
    }
    return `${props.kpi.activeCount} / ${props.kpi.sourceCount}`
  }

  function formatTime(value: string): string {
    const trimmed = value.slice(5, 16)
    return trimmed || '—'
  }
</script>

<style scoped lang="scss">
  .console-kpi-strip {
    border: 1px solid var(--el-card-border-color);
    border-radius: var(--radius-lg);
  }

  .console-kpi-strip :deep(.el-card__body) {
    padding: 0;
  }

  .console-kpi-strip__grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }

  .console-kpi-strip__item {
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
    padding: 16px;
    border-left: 1px solid var(--el-card-border-color);
  }

  .console-kpi-strip__item:first-child {
    border-left: none;
  }

  .console-kpi-strip__item--action {
    cursor: pointer;
    transition: background-color 150ms ease;
  }

  .console-kpi-strip__item--action:hover,
  .console-kpi-strip__item--action.is-pressed {
    background: var(--art-hover-color);
  }

  .console-kpi-strip__item--action:focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: -2px;
  }

  .console-kpi-strip__value {
    font-size: 24px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    line-height: 32px;
  }

  .console-kpi-strip__time {
    font-size: 20px;
  }

  .console-kpi-strip__sub {
    line-height: 16px;
  }

  .crawler-status-error {
    color: var(--state-error);
  }

  @media (width <= 1024px) {
    .console-kpi-strip__grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .console-kpi-strip__item:nth-child(3) {
      border-left: none;
    }

    .console-kpi-strip__item:nth-child(n + 3) {
      border-top: 1px solid var(--el-card-border-color);
    }
  }

  @media (width <= 480px) {
    .console-kpi-strip__grid {
      grid-template-columns: 1fr;
    }

    .console-kpi-strip__item {
      border-top: 1px solid var(--el-card-border-color);
      border-left: none;
    }

    .console-kpi-strip__item:first-child {
      border-top: none;
    }
  }
</style>
