<template>
  <div class="console-runtime-summary" aria-label="运行态摘要">
    <div v-if="circuitBroken" class="console-runtime-summary__neutral">
      <span class="console-runtime-summary__muted">—</span>
      <span class="crawler-status-error">状态同步已暂停 · 立即重试</span>
      <ElButton link type="danger" size="small" @click="emit('retry')">立即重试</ElButton>
    </div>

    <div v-else-if="loading && !connected" class="console-runtime-summary__neutral">
      <span class="console-runtime-summary__muted">—</span>
      <span>连接中…</span>
    </div>

    <div v-else-if="activeRows.length === 0" class="console-runtime-summary__neutral">
      <span>全部数据源空闲</span>
      <button type="button" class="console-runtime-summary__link" @click="emit('open-all')">
        查看全部 {{ rows.length }} 项
      </button>
    </div>

    <template v-else>
      <div class="console-runtime-summary__list">
        <div v-for="row in activeRows" :key="row.key" class="console-runtime-summary__chip">
          <button
            type="button"
            class="console-runtime-summary__name"
            :title="`定位 ${row.name}`"
            @click="emit('locate', row.key)"
          >
            {{ row.name }}
          </button>
          <span
            class="console-runtime-summary__state"
            :class="{ 'crawler-status-error': row.state === 'error' }"
          >
            {{ stateLabel(row.state) }}
          </span>
          <button
            v-if="row.vAuth[uniqueAction(row)]"
            type="button"
            class="console-runtime-summary__action"
            :class="{ 'is-error': row.state === 'error' }"
            @click="emit('action', { action: uniqueAction(row), row })"
          >
            {{ actionLabel(uniqueAction(row)) }}
          </button>
        </div>
      </div>
      <button
        type="button"
        class="console-runtime-summary__link console-runtime-summary__all"
        @click="emit('open-all')"
      >
        查看全部 {{ rows.length }} 项
      </button>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type {
    ConsoleActionKey,
    ConsoleSourceState,
    ConsoleTableRow
  } from './composables/console-source-registry'

  const ACTIVE_STATES = new Set<string>([
    'running',
    'starting',
    'stopping',
    'paused',
    'warn_auth',
    'error'
  ])

  const props = withDefaults(
    defineProps<{
      rows: ConsoleTableRow[]
      loading?: boolean
      connected?: boolean
      circuitBroken?: boolean
    }>(),
    { loading: false, connected: false, circuitBroken: false }
  )

  const emit = defineEmits<{
    (e: 'locate', key: string): void
    (e: 'action', payload: { action: ConsoleActionKey; row: ConsoleTableRow }): void
    (e: 'open-all'): void
    (e: 'retry'): void
  }>()

  const activeRows = computed(() => props.rows.filter((row) => ACTIVE_STATES.has(row.state)))

  function stateLabel(state: ConsoleSourceState | string): string {
    const labels: Record<string, string> = {
      running: '运行中',
      starting: '启动中',
      stopping: '停止中',
      paused: '已暂停',
      warn_auth: '待授权',
      error: '异常'
    }
    return labels[state] ?? state
  }

  function uniqueAction(row: ConsoleTableRow): ConsoleActionKey {
    if (row.state === 'warn_auth') return 'auth'
    if (row.state === 'error') return 'retry'
    return 'log'
  }

  function actionLabel(action: ConsoleActionKey): string {
    if (action === 'auth') return '去授权'
    if (action === 'retry') return '重试'
    return '日志'
  }
</script>

<style scoped lang="scss">
  .console-runtime-summary {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
    height: 36px;
    min-height: 36px;
    padding: 0 12px;
    overflow: hidden;
    font-size: 12px;
    line-height: 18px;
    color: var(--art-gray-800);
    background: var(--art-bg-panel);
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-md);
  }

  .console-runtime-summary__neutral,
  .console-runtime-summary__list {
    display: flex;
    gap: 8px;
    align-items: center;
    min-width: 0;
  }

  .console-runtime-summary__list {
    flex: 1;
    overflow-x: auto;
    scrollbar-width: thin;
  }

  .console-runtime-summary__muted {
    color: var(--art-gray-600);
  }

  .console-runtime-summary__chip {
    display: inline-flex;
    flex-shrink: 0;
    gap: 8px;
    align-items: center;
    padding: 0 8px;
    background: var(--art-bg-elevated);
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-sm);
  }

  .console-runtime-summary__name {
    padding: 0;
    font-size: 12px;
    color: var(--art-gray-800);
    cursor: pointer;
    background: transparent;
    border: none;

    &:hover,
    &:focus-visible {
      color: var(--art-primary);
      outline: none;
    }
  }

  .console-runtime-summary__state {
    color: var(--art-gray-600);
  }

  .console-runtime-summary__action {
    padding: 0;
    font-size: 12px;
    color: var(--art-primary);
    cursor: pointer;
    background: transparent;
    border: none;

    &.is-error {
      color: var(--art-error);
    }

    &:hover,
    &:focus-visible {
      text-decoration: underline;
      outline: none;
    }
  }

  .console-runtime-summary__link {
    flex-shrink: 0;
    padding: 0;
    font-size: 12px;
    color: var(--art-primary);
    cursor: pointer;
    background: transparent;
    border: none;

    &:hover,
    &:focus-visible {
      text-decoration: underline;
      outline: none;
    }
  }

  .crawler-status-error {
    color: var(--art-error);
  }
</style>
