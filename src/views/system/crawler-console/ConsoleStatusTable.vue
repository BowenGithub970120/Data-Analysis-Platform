<template>
  <section class="console-status-table" aria-label="数据源状态表">
    <div class="console-status-table__toolbar">
      <input
        v-model="keyword"
        type="search"
        class="console-status-table__search"
        placeholder="搜索来源"
        aria-label="按来源搜索"
      />
      <div class="console-status-table__chips" role="group" aria-label="状态筛选">
        <button
          v-for="chip in statusChips"
          :key="chip.value"
          type="button"
          class="console-status-table__chip"
          :aria-pressed="filterStatus === chip.value"
          @click="handleStatusChip(chip.value)"
        >
          {{ chip.label }} <span>{{ chip.count }}</span>
        </button>
      </div>
      <div class="console-status-table__right">
        <span v-if="loading && !connected" class="console-status-table__discovered">连接中…</span>
        <span v-else-if="newKeys.length > 0" class="console-status-table__discovered">
          本次新发现：
          <template v-for="key in newKeys.slice(0, 2)" :key="key">
            <span class="console-status-table__discovered-name">
              {{ displayConsoleSourceLabel(key) }}
            </span>
            <button type="button" class="console-status-table__link" @click="locateNewKey(key)">
              定位
            </button>
          </template>
        </span>
        <button type="button" class="console-status-table__link" @click="clearFilters">
          清除筛选
        </button>
        <button
          type="button"
          class="console-status-table__link"
          :aria-expanded="!collapsed"
          @click="emit('update:collapsed', !collapsed)"
        >
          {{ collapsed ? '展开状态表' : '收起状态表' }}
        </button>
      </div>
    </div>
    <template v-if="!collapsed">
      <div v-if="groupOptions.length > 1" class="console-status-table__groups-wrap">
        <div class="console-status-table__groups" role="group" aria-label="域分组筛选">
          <button
            v-for="group in groupOptions"
            :key="group"
            type="button"
            class="console-status-table__chip"
            :aria-pressed="filterGroup === group"
            @click="filterGroup = group"
          >
            {{ group }}
          </button>
        </div>
      </div>

      <div class="console-status-table__wrap">
        <table
          class="console-status-table__data"
          :aria-busy="loading && !connected"
          aria-label="数据源状态明细"
        >
          <thead>
            <tr>
              <th scope="col">来源</th>
              <th scope="col">域</th>
              <th scope="col">状态</th>
              <th scope="col">进度</th>
              <th scope="col" class="num">今日新增</th>
              <th scope="col" class="num col-total">累计记录</th>
              <th scope="col" class="num col-time">最近更新</th>
              <th scope="col" class="num">操作</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="row in filteredRows" :key="row.key">
              <tr :class="{ 'crawler-status-error': row.state === 'error' && row.errorReason }">
                <td class="col-name" data-label="来源" :title="row.key">
                  <span class="flex items-center gap-2 min-w-0 text-sm font-medium text-g-900">
                    <ArtSvgIcon :icon="row.icon" class="shrink-0 text-primary" aria-hidden="true" />
                    {{ row.name }}
                    <span v-if="row.isNew" class="text-xs font-normal text-g-700">新增</span>
                    <span
                      v-else-if="row.isAggregate && row.aggregateCount > 0"
                      class="text-xs font-normal text-g-700"
                    >
                      {{ row.aggregateCount }} 源
                    </span>
                  </span>
                </td>
                <td data-label="域">{{ row.group }}</td>
                <td data-label="状态"><ConsoleStateMark :state="row.state" /></td>
                <td data-label="进度">
                  <ConsoleLineProgress
                    v-if="row.progress?.percent !== null && row.progress?.percent !== undefined"
                    class="w-[120px]"
                    :percent="row.progress.percent"
                    variant="single"
                    :tone="progressTone(row)"
                    :label="`${row.name} 采集进度`"
                  />
                  <span v-else>—</span>
                </td>
                <td class="num" data-label="今日新增">
                  {{ row.today === null ? '—' : `+${row.today.toLocaleString()}` }}
                </td>
                <td class="num col-total" data-label="累计记录">
                  {{ row.total === null ? '—' : row.total.toLocaleString() }}
                </td>
                <td class="num col-time" data-label="最近更新">
                  {{ row.lastUpdate?.slice(5, 16) || '—' }}
                </td>
                <td class="num" data-label="操作">
                  <span class="inline-flex flex-nowrap items-center justify-end gap-2">
                    <ConsoleRowActions :row="row" @action="emit('action', $event)" />
                  </span>
                </td>
              </tr>
              <tr
                v-if="row.errorReason && (row.state === 'error' || row.state === 'warn_auth')"
                class="console-status-table__err-row"
                :class="{ 'console-status-table__err-row--warn': row.state === 'warn_auth' }"
              >
                <td colspan="8">
                  <span class="font-medium">错误详情</span> {{ row.errorReason }}
                </td>
              </tr>
            </template>
            <tr v-if="filteredRows.length === 0">
              <td class="console-status-table__empty" colspan="8">
                <div>未找到匹配的数据源</div>
                <div class="mt-1 text-xs text-g-700">试试调整关键词或状态筛选</div>
                <button type="button" class="console-status-table__link" @click="clearFilters">
                  清除筛选
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
  /**
   * ConsoleStatusTable — 状态表本体（.quiet-band）
   * - 状态列 ConsoleStateMark / 进度列 ConsoleLineProgress（6px 档）/ 动作列
   *   ConsoleRowActions（emit action 带 {action,row,target}，target 由
   *   console-row-actions.ts 的 resolveActionTarget 给出）——判定逻辑不在此复制
   * - 保留现网能力：搜索框、状态 chips（与指标行异常筛选同步，裁定 C1）、空态、
   *   crawler-status-error 错误行变体、≤1180px 隐藏累计列、≤480px 卡片化；
   *   新增域分组 chips（row.group）；错误详情行紧跟主行（2px 左细条）
   */
  import { computed, ref, watch } from 'vue'
  import ConsoleRowActions from './ConsoleRowActions.vue'
  import ConsoleStateMark from './ConsoleStateMark.vue'
  import ConsoleLineProgress from './ConsoleLineProgress.vue'
  import type { ConsoleConfigTarget } from './console-price-sub'
  import type { ConsoleActionKey, ConsoleTableRow } from './composables/console-source-registry'
  import { displayConsoleSourceLabel } from './console-source-labels'

  type StatusFilter = 'all' | 'running' | 'exception' | 'warn_auth' | 'idle'

  const props = withDefaults(
    defineProps<{
      rows: ConsoleTableRow[]
      loading?: boolean
      connected?: boolean
      newKeys?: string[]
      exceptionFilterActive?: boolean
      /** 折叠为工具栏条：主舞台按 demo 单屏呈现，展开后保留完整明细 */
      collapsed?: boolean
    }>(),
    {
      loading: false,
      connected: false,
      newKeys: () => [],
      exceptionFilterActive: false,
      collapsed: false
    }
  )

  const emit = defineEmits<{
    (
      e: 'action',
      payload: {
        action: ConsoleActionKey
        row: ConsoleTableRow
        target: ConsoleConfigTarget | null
      }
    ): void
    (e: 'update:collapsed', value: boolean): void
    (e: 'update:exception-filter', value: boolean): void
    (e: 'acknowledge-new'): void
    (e: 'locate-key', key: string): void
  }>()

  const keyword = ref('')
  const filterStatus = ref<StatusFilter>('all')
  const filterGroup = ref('all')
  /** 口径与状态列一致：异常 = error + warn_auth */
  const cnt = (states: string[]) => props.rows.filter((r) => states.includes(r.state)).length
  const statusChips = computed(() => [
    { value: 'all' as StatusFilter, label: '全部状态', count: props.rows.length },
    { value: 'running' as StatusFilter, label: '运行中', count: cnt(['running', 'starting']) },
    { value: 'exception' as StatusFilter, label: '异常', count: cnt(['error', 'warn_auth']) },
    { value: 'warn_auth' as StatusFilter, label: '待授权', count: cnt(['warn_auth']) },
    { value: 'idle' as StatusFilter, label: '空闲', count: cnt(['idle']) }
  ])

  /** 域分组 chips（row.group，ConsoleTableRow.group） */
  const groupOptions = computed(() => ['all', ...new Set(props.rows.map((row) => row.group))])
  /** 指标行「异常」与状态表「异常」chip 是同一筛选状态的两个视图（裁定 C1） */
  watch(
    () => props.exceptionFilterActive,
    (active) => {
      filterStatus.value = active ? 'exception' : 'all'
      if (active) emit('update:collapsed', false)
    }
  )

  const filteredRows = computed(() => {
    const needle = keyword.value.trim().toLowerCase()
    return props.rows.filter((row) => {
      const hit =
        !needle || row.name.toLowerCase().includes(needle) || row.key.toLowerCase().includes(needle)
      if (!hit) return false
      if (filterGroup.value !== 'all' && row.group !== filterGroup.value) return false
      if (filterStatus.value === 'running')
        return row.state === 'running' || row.state === 'starting'
      if (filterStatus.value === 'exception')
        return row.state === 'error' || row.state === 'warn_auth'
      if (filterStatus.value === 'warn_auth') return row.state === 'warn_auth'
      if (filterStatus.value === 'idle') return row.state === 'idle'
      return true
    })
  })

  function handleStatusChip(value: StatusFilter): void {
    filterStatus.value = value
    emit('update:exception-filter', value === 'exception')
  }

  function clearFilters(): void {
    keyword.value = ''
    filterStatus.value = 'all'
    filterGroup.value = 'all'
    emit('update:exception-filter', false)
  }

  function locateNewKey(key: string): void {
    emit('acknowledge-new')
    emit('locate-key', key)
  }

  /** 进度条三态：失败态不谎报宽度（ConsoleLineProgress 内部处理） */
  function progressTone(row: ConsoleTableRow): 'running' | 'done' | 'failed' {
    if (row.state === 'error') return 'failed'
    return (row.progress?.percent ?? 0) >= 100 ? 'done' : 'running'
  }
</script>

<style scoped lang="scss" src="./styles/console-table.scss"></style>
<style scoped lang="scss" src="./styles/console-table-data.scss"></style>
