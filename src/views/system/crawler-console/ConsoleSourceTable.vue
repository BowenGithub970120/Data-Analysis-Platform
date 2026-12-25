<template>
  <ConsolePanel title="数据源状态" icon="ri:database-2-line" flush>
    <template #extra>
      <div class="flex items-center gap-2">
        <ElPopover
          v-if="newKeys.length > 0"
          trigger="click"
          :width="240"
          placement="bottom-end"
          @show="emit('acknowledge-new')"
        >
          <template #reference>
            <ElTag size="small" type="primary" effect="light">新增 {{ newKeys.length }}</ElTag>
          </template>
          <div class="console-source-table__new-list">
            <div class="text-xs text-g-700 mb-2">本次自动发现</div>
            <div
              v-for="key in newKeys"
              :key="key"
              class="console-source-table__new-item text-xs text-g-700"
            >
              <span class="truncate">{{ key }}</span>
              <ElButton link type="primary" size="small" @click="locateNewKey(key)">定位</ElButton>
            </div>
          </div>
        </ElPopover>
        <span v-if="loading && !connected" class="text-xs text-g-600">连接中…</span>
        <span v-else-if="lastUpdated" class="text-xs text-g-600">更新于 {{ lastUpdated }}</span>
      </div>
    </template>

    <div class="console-source-table__toolbar">
      <ElInput
        v-model="keyword"
        size="small"
        clearable
        placeholder="按数据源名称搜索"
        class="console-source-table__search"
      >
        <template #prefix>
          <ArtSvgIcon icon="ri:search-line" aria-hidden="true" />
        </template>
      </ElInput>
      <div class="console-source-table__chips" role="group" aria-label="状态筛选">
        <button
          v-for="chip in statusChips"
          :key="chip.value"
          type="button"
          class="console-source-table__chip"
          :class="{ 'is-active': filterStatus === chip.value }"
          :aria-pressed="filterStatus === chip.value"
          @click="handleStatusChip(chip.value)"
        >
          {{ chip.label }}
        </button>
      </div>
    </div>

    <ElTable
      :data="filteredRows"
      size="small"
      class="console-source-table"
      :aria-busy="loading && !connected"
      empty-text="未找到匹配的数据源"
    >
      <ElTableColumn label="数据源" min-width="180">
        <template #default="{ row }">
          <div class="flex items-center gap-2 min-w-0" :data-label="'数据源'">
            <ArtSvgIcon
              :icon="asRow(row).icon"
              class="console-source-table__row-icon"
              aria-hidden="true"
            />
            <span class="text-sm text-g-700 truncate">{{ asRow(row).name }}</span>
            <ElTag
              v-if="asRow(row).isAggregate && asRow(row).aggregateCount > 0"
              size="small"
              effect="plain"
            >
              {{ asRow(row).aggregateCount }} 源
            </ElTag>
          </div>
        </template>
      </ElTableColumn>

      <ElTableColumn label="状态" width="110" align="center">
        <template #default="{ row }">
          <div class="console-source-table__state" :data-label="'状态'">
            <span
              class="console-source-table__dot"
              :class="`is-${asRow(row).state}`"
              aria-hidden="true"
            />
            <ElTag
              size="small"
              effect="light"
              :type="tagType(asRow(row).state)"
              :class="{ 'crawler-status-error': asRow(row).state === 'error' }"
            >
              {{ stateLabel(asRow(row).state) }}
            </ElTag>
          </div>
        </template>
      </ElTableColumn>

      <ElTableColumn label="今日新增" width="110" align="right">
        <template #default="{ row }">
          <div :data-label="'今日新增'">
            <ElTooltip
              v-if="asRow(row).today === null"
              content="该数据源暂无此项统计"
              placement="top"
            >
              <span class="text-xs text-g-600">—</span>
            </ElTooltip>
            <span v-else class="text-sm font-medium tabular-nums text-g-700"
              >+{{ asRow(row).today?.toLocaleString() }}</span
            >
          </div>
        </template>
      </ElTableColumn>

      <ElTableColumn
        label="累计记录"
        width="120"
        align="right"
        class-name="console-source-table__total-col"
      >
        <template #default="{ row }">
          <div :data-label="'累计记录'">
            <ElTooltip
              v-if="asRow(row).total === null"
              content="该数据源暂无此项统计"
              placement="top"
            >
              <span class="text-xs text-g-600">—</span>
            </ElTooltip>
            <span v-else class="text-sm tabular-nums text-g-700">{{
              asRow(row).total?.toLocaleString()
            }}</span>
          </div>
        </template>
      </ElTableColumn>

      <ElTableColumn label="最近更新" width="120" align="center">
        <template #default="{ row }">
          <div :data-label="'最近更新'">
            <ElTooltip v-if="!asRow(row).lastUpdate" content="该数据源暂无此项统计" placement="top">
              <span class="text-xs text-g-600">—</span>
            </ElTooltip>
            <span v-else class="text-xs tabular-nums text-g-700">{{
              asRow(row).lastUpdate?.slice(5, 16)
            }}</span>
          </div>
        </template>
      </ElTableColumn>

      <ElTableColumn label="健康" width="110" align="center">
        <template #default="{ row }">
          <div :data-label="'健康'">
            <ElTooltip
              v-if="!asRow(row).healthStatus"
              content="该数据源暂无健康数据"
              placement="top"
            >
              <span class="text-xs text-g-600">—</span>
            </ElTooltip>
            <ElTooltip v-else :content="healthTooltip(asRow(row))" placement="top">
              <ElTag
                size="small"
                effect="plain"
                :type="healthTagType(asRow(row).healthStatus ?? '')"
                :class="{ 'crawler-status-error': asRow(row).healthStatus === 'failed' }"
              >
                {{ healthLabel(asRow(row).healthStatus ?? '') }}
              </ElTag>
            </ElTooltip>
          </div>
        </template>
      </ElTableColumn>

      <ElTableColumn label="操作" width="180" align="right">
        <template #default="{ row }">
          <div class="console-source-table__actions" :data-label="'操作'">
            <template v-for="action in visibleActions(asRow(row))" :key="action">
              <ElTooltip
                :content="actionTooltip(asRow(row), action)"
                :disabled="!actionTooltip(asRow(row), action)"
              >
                <span>
                  <ElButton
                    link
                    size="small"
                    :type="action === 'start' ? 'primary' : undefined"
                    :disabled="isActionDisabled(asRow(row), action)"
                    @click="emit('action', { action, row: asRow(row) })"
                  >
                    {{ actionLabel(action) }}
                  </ElButton>
                </span>
              </ElTooltip>
            </template>
          </div>
        </template>
      </ElTableColumn>

      <template #empty>
        <ElEmpty :image-size="60">
          <template #description>
            <div class="text-sm text-g-700">未找到匹配的数据源</div>
            <div class="text-xs text-g-600 mt-1">试试调整关键词或状态筛选</div>
            <ElButton size="small" class="mt-2" @click="clearFilters">清除筛选</ElButton>
          </template>
        </ElEmpty>
      </template>
    </ElTable>
  </ConsolePanel>
</template>

<script setup lang="ts">
  import { computed, ref, watch } from 'vue'
  import ConsolePanel from './ConsolePanel.vue'
  import { supportsIndividualStop } from './composables/useConsoleSourceActions'
  import type {
    ConsoleActionKey,
    ConsoleSourceState,
    ConsoleTableRow
  } from './composables/console-source-registry'

  type StatusFilter = 'all' | 'running' | 'exception' | 'warn_auth' | 'idle'

  const props = withDefaults(
    defineProps<{
      rows: ConsoleTableRow[]
      loading?: boolean
      connected?: boolean
      lastUpdated?: string | null
      newKeys?: string[]
      exceptionFilterActive?: boolean
    }>(),
    {
      loading: false,
      connected: false,
      lastUpdated: null,
      newKeys: () => [],
      exceptionFilterActive: false
    }
  )

  const emit = defineEmits<{
    (e: 'action', payload: { action: ConsoleActionKey; row: ConsoleTableRow }): void
    (e: 'update:exception-filter', value: boolean): void
    (e: 'acknowledge-new'): void
    (e: 'locate-key', key: string): void
  }>()

  /** ElTable 插槽行类型为宽松 DefaultRow，收敛到注册表视图行 */
  function asRow(value: unknown): ConsoleTableRow {
    return value as ConsoleTableRow
  }

  const keyword = ref('')
  const filterStatus = ref<StatusFilter>('all')

  const statusChips: Array<{ value: StatusFilter; label: string }> = [
    { value: 'all', label: '全部' },
    { value: 'running', label: '运行中' },
    { value: 'exception', label: '异常' },
    { value: 'warn_auth', label: '待授权' },
    { value: 'idle', label: '空闲' }
  ]

  watch(
    () => props.exceptionFilterActive,
    (active) => {
      filterStatus.value = active ? 'exception' : 'all'
    }
  )

  const filteredRows = computed(() => {
    const needle = keyword.value.trim().toLowerCase()
    return props.rows.filter((row) => {
      if (needle && !row.name.toLowerCase().includes(needle)) return false
      switch (filterStatus.value) {
        case 'running':
          return row.state === 'running' || row.state === 'starting'
        case 'exception':
          return row.state === 'error' || row.state === 'warn_auth'
        case 'warn_auth':
          return row.state === 'warn_auth'
        case 'idle':
          return row.state === 'idle'
        default:
          return true
      }
    })
  })

  function handleStatusChip(value: StatusFilter): void {
    filterStatus.value = value
    emit('update:exception-filter', value === 'exception')
  }

  function clearFilters(): void {
    keyword.value = ''
    filterStatus.value = 'all'
    emit('update:exception-filter', false)
  }

  function locateNewKey(key: string): void {
    emit('locate-key', key)
  }

  function stateLabel(state: ConsoleSourceState): string {
    const labels: Record<ConsoleSourceState, string> = {
      idle: '空闲',
      starting: '启动中',
      running: '运行中',
      stopping: '停止中',
      error: '异常',
      warn_auth: '待授权',
      disabled: '已禁用'
    }
    return labels[state] ?? '空闲'
  }

  function tagType(
    state: ConsoleSourceState
  ): 'success' | 'warning' | 'danger' | 'info' | 'primary' {
    switch (state) {
      case 'running':
        return 'success'
      case 'starting':
      case 'stopping':
        return 'primary'
      case 'error':
        return 'danger'
      case 'warn_auth':
        return 'warning'
      default:
        return 'info'
    }
  }

  function healthLabel(status: string): string {
    const labels: Record<string, string> = {
      healthy: '正常',
      degraded: '降级',
      failed: '失败',
      unknown: '未知'
    }
    return labels[status] ?? status
  }

  function healthTagType(status: string): 'success' | 'warning' | 'danger' | 'info' {
    switch (status) {
      case 'healthy':
        return 'success'
      case 'degraded':
        return 'warning'
      case 'failed':
        return 'danger'
      default:
        return 'info'
    }
  }

  function healthTooltip(row: ConsoleTableRow): string {
    const parts: string[] = []
    if (row.errorReason) parts.push(row.errorReason)
    return parts.length > 0 ? parts.join('；') : `健康状态：${healthLabel(row.healthStatus ?? '')}`
  }

  const ACTION_LABELS: Record<ConsoleActionKey, string> = {
    start: '启动',
    stop: '停止',
    auth: '授权',
    retry: '重试',
    locate: '定位',
    log: '日志',
    config: '配置'
  }

  function actionLabel(action: ConsoleActionKey): string {
    return ACTION_LABELS[action]
  }

  function visibleActions(row: ConsoleTableRow): ConsoleActionKey[] {
    const stateActions: ConsoleActionKey[] = ['locate', 'log', 'config']
    if (row.state === 'idle' || row.state === 'disabled') stateActions.push('start')
    if (row.state === 'running' || row.state === 'starting') stateActions.push('stop')
    if (row.state === 'warn_auth') stateActions.push('auth')
    if (row.state === 'error') stateActions.push('retry')
    return row.actions.filter((action) => stateActions.includes(action))
  }

  function actionTooltip(row: ConsoleTableRow, action: ConsoleActionKey): string {
    if (!row.enabledKnown || !row.enabled) return '该数据源已禁用，请在设置中启用'
    if (row.state === 'warn_auth' && (action === 'start' || action === 'retry')) {
      return '需先完成授权'
    }
    if (!row.vAuth[action]) return '暂无操作权限'
    if (action === 'stop' && !supportsIndividualStop(row)) {
      return '该数据源不支持单独停止'
    }
    if (action === 'config' && !row.settingsDomain) return '该数据源暂不支持可视化配置'
    return ''
  }

  function isActionDisabled(row: ConsoleTableRow, action: ConsoleActionKey): boolean {
    if (!row.enabledKnown || !row.enabled) return true
    if (row.state === 'warn_auth' && (action === 'start' || action === 'retry')) return true
    if (!row.vAuth[action]) return true
    if (action === 'stop' && !supportsIndividualStop(row)) return true
    if (action === 'config' && !row.settingsDomain) return true
    return false
  }
</script>

<style scoped lang="scss">
  .console-source-table__toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    border-bottom: 1px solid var(--el-card-border-color);
  }

  .console-source-table__search {
    width: 240px;
    max-width: 100%;
  }

  .console-source-table__chips {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    align-items: center;
  }

  .console-source-table__chip {
    padding: 4px 8px;
    font-size: 12px;
    color: var(--art-gray-700);
    cursor: pointer;
    background: transparent;
    border: 1px solid transparent;
    border-radius: var(--radius-md);
  }

  .console-source-table__chip:hover {
    background: var(--art-hover-color);
  }

  .console-source-table__chip.is-active {
    color: var(--el-color-primary);
    background: var(--art-active-color);
    border-color: var(--el-card-border-color);
  }

  .console-source-table__row-icon {
    font-size: 16px;
    color: var(--el-color-primary);
  }

  .console-source-table__state,
  .console-source-table__actions {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    justify-content: flex-end;
  }

  .console-source-table__state {
    justify-content: center;
  }

  .console-source-table__dot {
    width: 6px;
    height: 6px;
    border-radius: var(--radius-sm);
  }

  .console-source-table__dot.is-running {
    background: var(--art-success);
  }

  .console-source-table__dot.is-error {
    background: var(--art-error);
  }

  .console-source-table__dot.is-warn_auth {
    background: var(--art-warning);
  }

  .console-source-table__dot.is-idle,
  .console-source-table__dot.is-disabled {
    background: var(--art-gray-500);
  }

  .console-source-table__new-list {
    max-height: 220px;
    overflow-y: auto;
  }

  .console-source-table__new-item {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
    padding: 4px 0;
  }

  .crawler-status-error {
    --el-color-danger: var(--art-error);
  }

  @media (width <= 1180px) {
    .console-source-table :deep(.console-source-table__total-col) {
      display: none;
    }
  }

  @media (width <= 480px) {
    .console-source-table__toolbar {
      flex-direction: column;
      align-items: stretch;
    }

    .console-source-table__search {
      width: 100%;
    }

    .console-source-table :deep(.el-table__header-wrapper) {
      display: none;
    }

    .console-source-table :deep(.el-table__body),
    .console-source-table :deep(.el-table__body-wrapper),
    .console-source-table :deep(tbody),
    .console-source-table :deep(tr),
    .console-source-table :deep(td) {
      display: block;
      width: 100% !important;
    }

    .console-source-table :deep(tr) {
      padding: 12px;
      margin-bottom: 12px;
      border: 1px solid var(--el-card-border-color);
      border-radius: var(--radius-md);
    }

    .console-source-table :deep(td) {
      display: flex;
      gap: 12px;
      align-items: center;
      justify-content: space-between;
      padding: 8px 0;
      border-bottom: none;
    }

    .console-source-table :deep(td::before) {
      font-size: 12px;
      color: var(--art-gray-700);
      content: attr(data-label);
    }

    .console-source-table__actions {
      flex-wrap: wrap;
      justify-content: flex-end;
    }
  }
</style>
