<template>
  <ElDrawer
    :model-value="modelValue"
    direction="rtl"
    :size="DRAWER_WIDTH"
    :with-header="false"
    :close-on-click-modal="true"
    class="console-log-drawer"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="console-log-drawer__inner">
      <div class="console-log-drawer__header">
        <div class="min-w-0">
          <div class="console-log-drawer__title">运行日志</div>
          <div class="console-log-drawer__sub text-xs text-g-600">
            {{ connectionLabel }} · 最多保留 {{ CONSOLE_LOG_MAX_LINES }} 行
          </div>
        </div>
        <ElButton
          link
          size="small"
          aria-label="关闭日志抽屉"
          @click="emit('update:modelValue', false)"
        >
          <ArtSvgIcon icon="ri:close-line" aria-hidden="true" />
        </ElButton>
      </div>

      <div class="console-log-drawer__source">
        <span class="text-xs text-g-700">数据源</span>
        <ElSelect
          v-model="selectedKey"
          size="small"
          class="console-log-drawer__select"
          aria-label="选择日志数据源"
        >
          <ElOption
            v-for="option in sources"
            :key="option.key"
            :label="option.label"
            :value="option.key"
          />
        </ElSelect>
        <ElTag
          v-if="!supported"
          size="small"
          type="info"
          effect="plain"
          class="crawler-status-error"
        >
          无接口
        </ElTag>
      </div>

      <div class="console-log-drawer__toolbar">
        <div class="console-log-drawer__levels" role="group" aria-label="日志级别筛选">
          <button
            v-for="chip in levelChips"
            :key="chip.value"
            type="button"
            class="console-log-drawer__chip"
            :class="{ 'is-active': levelFilter === chip.value }"
            :aria-pressed="levelFilter === chip.value"
            @click="levelFilter = chip.value"
          >
            {{ chip.label }}
          </button>
        </div>

        <ElInput
          v-model="keyword"
          size="small"
          clearable
          placeholder="搜索日志关键词"
          class="console-log-drawer__search"
        >
          <template #prefix>
            <ArtSvgIcon icon="ri:search-line" aria-hidden="true" />
          </template>
        </ElInput>

        <label class="console-log-drawer__autoscroll">
          <ElSwitch v-model="autoScroll" size="small" aria-label="自动滚动" />
          <span class="text-xs text-g-700">自动滚动</span>
        </label>

        <div class="console-log-drawer__actions">
          <ElButton size="small" :disabled="!supported" @click="refresh">
            <ArtSvgIcon icon="ri:refresh-line" class="mr-1" aria-hidden="true" />
            刷新
          </ElButton>
          <ElPopconfirm
            title="确认清空当前数据源的日志？"
            confirm-button-text="确认清空"
            cancel-button-text="取消"
            :disabled="!supported"
            @confirm="clearLogs"
          >
            <template #reference>
              <ElButton v-auth="'system:crawler-console:clear'" size="small" :disabled="!supported">
                清空
              </ElButton>
            </template>
          </ElPopconfirm>
          <ElButton
            v-auth="'system:crawler-console:export'"
            size="small"
            type="primary"
            :disabled="!supported"
            @click="exportLogs"
          >
            <ArtSvgIcon icon="ri:download-line" class="mr-1" aria-hidden="true" />
            导出
          </ElButton>
        </div>
      </div>

      <div ref="viewportRef" class="console-log-drawer__viewport" aria-live="polite">
        <ElEmpty v-if="!supported" :image-size="60">
          <template #description>
            <div class="text-sm text-g-700">{{ unsupportedMessage }}</div>
            <div class="text-xs text-g-600 mt-1">请选择其他数据源查看实时日志</div>
          </template>
        </ElEmpty>

        <ElEmpty v-else-if="loading && filteredLines.length === 0" :image-size="60">
          <template #description>
            <div class="text-sm text-g-700">连接中…</div>
            <div class="text-xs text-g-600 mt-1">正在获取 {{ activeSource.label }} 的日志</div>
          </template>
        </ElEmpty>

        <ElEmpty v-else-if="buffer.length === 0" :image-size="60">
          <template #description>
            <div class="text-sm text-g-700">暂无日志</div>
            <div class="text-xs text-g-600 mt-1">启动采集后将在此显示实时输出</div>
          </template>
        </ElEmpty>

        <ElEmpty v-else-if="filteredLines.length === 0" :image-size="60">
          <template #description>
            <div class="text-sm text-g-700">未找到匹配的日志</div>
            <div class="text-xs text-g-600 mt-1">试试调整级别筛选或清空搜索关键词</div>
            <ElButton size="small" class="mt-2" @click="resetFilters">重置筛选</ElButton>
          </template>
        </ElEmpty>

        <div v-else class="console-log-drawer__lines">
          <div
            v-for="entry in filteredLines"
            :key="entry.id"
            class="console-log-drawer__line"
            :class="`is-${entry.level.toLowerCase()}`"
          >
            <span class="console-log-drawer__level">{{ entry.level }}</span>
            <span class="console-log-drawer__text">{{ entry.text }}</span>
          </div>
        </div>
      </div>

      <div class="console-log-drawer__footer text-xs text-g-600">
        显示 {{ filteredLines.length }} / {{ buffer.length }} 行
        <span v-if="errorMessage"> · {{ errorMessage }}</span>
      </div>
    </div>
  </ElDrawer>
</template>

<script setup lang="ts">
  import { computed, nextTick, onDeactivated, onUnmounted, ref, watch } from 'vue'
  import type { ConsoleRegistryViewModel } from './composables/console-source-registry'
  import {
    CONSOLE_LOG_MAX_LINES,
    useConsoleLogStream,
    type ConsoleLogLevelFilter
  } from './composables/useConsoleLogStream'

  const DRAWER_WIDTH = 'min(640px, calc(100vw - 32px))'

  const props = withDefaults(
    defineProps<{
      modelValue: boolean
      viewModel: ConsoleRegistryViewModel
      initialSourceKey?: string | null
    }>(),
    { initialSourceKey: null }
  )

  const emit = defineEmits<{
    (e: 'update:modelValue', value: boolean): void
  }>()

  const {
    sources,
    selectedKey,
    activeSource,
    supported,
    loading,
    connectionState,
    errorMessage,
    buffer,
    filteredLines,
    levelFilter,
    keyword,
    autoScroll,
    unsupportedMessage,
    open,
    close,
    dispose,
    refresh,
    clearLogs,
    exportLogs
  } = useConsoleLogStream(() => props.viewModel)

  const viewportRef = ref<HTMLElement | null>(null)

  const levelChips: Array<{ value: ConsoleLogLevelFilter; label: string }> = [
    { value: 'ALL', label: '全部' },
    { value: 'INFO', label: 'INFO' },
    { value: 'WARN', label: 'WARN' },
    { value: 'ERROR', label: 'ERROR' }
  ]

  const connectionLabel = computed(() => {
    switch (connectionState.value) {
      case 'live':
        return '实时连接'
      case 'connecting':
        return '连接中…'
      case 'polling':
        return '3s 轮询'
      case 'unsupported':
        return '无日志接口'
      default:
        return '未连接'
    }
  })

  function resetFilters(): void {
    levelFilter.value = 'ALL'
    keyword.value = ''
  }

  async function scrollToBottom(): Promise<void> {
    if (!autoScroll.value) return
    await nextTick()
    const el = viewportRef.value
    if (el) el.scrollTop = el.scrollHeight
  }

  watch(filteredLines, () => {
    void scrollToBottom()
  })

  watch(autoScroll, (enabled) => {
    if (enabled) void scrollToBottom()
  })

  watch(
    () => props.modelValue,
    (visible) => {
      if (visible) {
        open(props.initialSourceKey ?? undefined)
        void scrollToBottom()
      } else {
        close()
      }
    },
    { immediate: true }
  )

  watch(
    () => props.initialSourceKey,
    (key) => {
      if (props.modelValue && key) open(key)
    }
  )

  onDeactivated(() => dispose())
  onUnmounted(() => dispose())
</script>

<style scoped lang="scss">
  .console-log-drawer__inner {
    display: flex;
    flex-direction: column;
    gap: 12px;
    height: 100%;
    min-height: 0;
  }

  .console-log-drawer__header {
    display: flex;
    gap: 8px;
    align-items: flex-start;
    justify-content: space-between;
  }

  .console-log-drawer__title {
    font-size: 16px;
    font-weight: 600;
    line-height: 24px;
    color: var(--art-gray-900);
  }

  .console-log-drawer__source,
  .console-log-drawer__toolbar,
  .console-log-drawer__actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }

  .console-log-drawer__select {
    width: 220px;
  }

  .console-log-drawer__levels {
    display: flex;
    gap: 4px;
    align-items: center;
  }

  .console-log-drawer__chip {
    padding: 4px 8px;
    font-size: 12px;
    line-height: 16px;
    color: var(--art-gray-700);
    cursor: pointer;
    background: transparent;
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-sm);

    &.is-active {
      color: var(--art-primary);
      background: var(--art-hover-color);
      border-color: var(--art-primary);
    }
  }

  .console-log-drawer__search {
    flex: 1;
    min-width: 160px;
  }

  .console-log-drawer__autoscroll {
    display: inline-flex;
    gap: 4px;
    align-items: center;
  }

  .console-log-drawer__viewport {
    flex: 1;
    min-height: 0;
    padding: 12px;
    overflow: auto;
    background: var(--art-bg-panel);
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-md);
  }

  .console-log-drawer__lines {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .console-log-drawer__line {
    display: flex;
    gap: 8px;
    align-items: flex-start;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 12px;
    line-height: 18px;
    color: var(--art-gray-800);
    word-break: break-all;
  }

  .console-log-drawer__level {
    flex-shrink: 0;
    width: 40px;
    font-weight: 600;
    color: var(--art-gray-600);
  }

  .console-log-drawer__line.is-warn .console-log-drawer__level,
  .console-log-drawer__line.is-warn .console-log-drawer__text {
    color: var(--state-warning);
  }

  .console-log-drawer__line.is-error .console-log-drawer__level,
  .console-log-drawer__line.is-error .console-log-drawer__text {
    color: var(--state-error);
  }

  .console-log-drawer__footer {
    flex-shrink: 0;
  }

  .crawler-status-error {
    color: var(--state-error);
  }
</style>
