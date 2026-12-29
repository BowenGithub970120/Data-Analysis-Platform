<template>
  <div class="crawler-console">
    <ConsoleHead
      :last-updated="lastUpdated"
      :syncing="syncing"
      :circuit-broken="circuitBroken"
      @refresh="handleRefresh"
      @fetch-all="fetchAllVisible = true"
      @settings="openSettings('article-schedule')"
    />
    <ConsoleBanner
      :circuit-broken="circuitBroken"
      :circuit-reason="circuitReason"
      :rule-effect-active="ruleEffectActive"
      :rule-effect-remaining="ruleEffectRemaining"
      @retry="retry"
    />

    <ConsoleMetrics
      :kpi="viewModel.kpi"
      :loading="loading"
      :connected="connected"
      :exception-filter-active="exceptionFilterActive"
      @toggle-exception-filter="toggleExceptionFilter"
      @show-active="scrollToStatusTable"
    />

    <div ref="sourceTableAnchor" class="crawler-console__section crawler-console__section--status">
      <ConsoleStatusTable
        :rows="viewModel.rows"
        :loading="loading"
        :connected="connected"
        :new-keys="newSourceKeys"
        :exception-filter-active="exceptionFilterActive"
        :collapsed="statusTableCollapsed"
        @update:collapsed="statusTableCollapsed = $event"
        @update:exception-filter="exceptionFilterActive = $event"
        @acknowledge-new="acknowledgeNewSources"
        @locate-key="locateByKey"
        @action="handleSourceAction"
      />
    </div>

    <div ref="workspaceAnchor" class="crawler-console__section crawler-console__section--workspace">
      <ConsoleWorkspace
        v-model:active-tab="activeTab"
        :view-model="viewModel"
        :echo-message="echoMessage"
        @open-settings="openWorkspaceSettings"
        @echo="echo"
      />
    </div>

    <ConsoleEchoLine :message="echoMessage" />

    <ConsoleSettingsDrawer
      v-model="settingsVisible"
      :initial-domain="settingsDomain"
      :source-context="sourceContext"
      @saved="handleSettingsSaved"
    />

    <ConsoleLogDrawer
      v-model="logDrawerVisible"
      :view-model="viewModel"
      :initial-source-key="logSourceKey"
    />

    <ConsoleFetchAllDialog
      ref="fetchAllDialogRef"
      v-model="fetchAllVisible"
      :sources="viewModel.sources"
      @confirm="handleFetchAllConfirm"
    />
  </div>
</template>

<script setup lang="ts">
  import { nextTick, ref, watch } from 'vue'
  import ConsoleHead from './ConsoleHead.vue'
  import ConsoleBanner from './ConsoleBanner.vue'
  import ConsoleMetrics from './ConsoleMetrics.vue'
  import ConsoleStatusTable from './ConsoleStatusTable.vue'
  import ConsoleWorkspace from './ConsoleWorkspace.vue'
  import ConsoleEchoLine from './ConsoleEchoLine.vue'
  import ConsoleSettingsDrawer, { type ConsoleSourceContext } from './ConsoleSettingsDrawer.vue'
  import ConsoleLogDrawer from './ConsoleLogDrawer.vue'
  import ConsoleFetchAllDialog from './ConsoleFetchAllDialog.vue'
  import { useCrawlerConsoleController } from './composables/useCrawlerConsoleController'
  import { useConsoleSettingsEffect } from './composables/useConsoleSettingsEffect'
  import { useConsoleSourceActions } from './composables/useConsoleSourceActions'
  import { provideConsoleBridge } from './composables/useConsoleBridge'
  import { createConsoleLocate } from './console-locate'
  import type { ConsoleConfigTarget } from './console-price-sub'
  import { actionLabel } from './console-row-actions'
  import type { ConsoleActionKey, ConsoleTableRow } from './composables/console-source-registry'

  defineOptions({ name: 'SystemBeefConsole' })

  const {
    viewModel,
    loading,
    connected,
    syncing,
    circuitBroken,
    circuitReason,
    lastUpdated,
    activeTab,
    newSourceKeys,
    tickSeq,
    refresh,
    retry,
    acknowledgeNewSources,
    setSuspended
  } = useCrawlerConsoleController()

  provideConsoleBridge({ viewModel, refresh, tickSeq })

  const {
    remainingSeconds: ruleEffectRemaining,
    active: ruleEffectActive,
    activateEffect: activateRuleEffect
  } = useConsoleSettingsEffect({ onEffect: () => refresh(true) })

  const exceptionFilterActive = ref(false)
  /** 状态表默认折叠为工具栏条，让视口锁定后主舞台与 demo 同屏可见；定位/异常筛选时自动展开 */
  const statusTableCollapsed = ref(true)
  const sourceTableAnchor = ref<HTMLElement | null>(null)
  const workspaceAnchor = ref<HTMLElement | null>(null)
  const settingsVisible = ref(false)
  const settingsDomain = ref('article-schedule')
  const sourceContext = ref<ConsoleSourceContext | null>(null)
  const logDrawerVisible = ref(false)
  const logSourceKey = ref<string | null>(null)
  const fetchAllVisible = ref(false)
  const fetchAllDialogRef = ref<{ finishSubmit: () => void } | null>(null)
  const echoMessage = ref<string | null>(null)

  function echo(text: string): void {
    echoMessage.value = text
  }

  watch(settingsVisible, (visible) => setSuspended(visible))

  async function scrollToStatusTable(): Promise<void> {
    statusTableCollapsed.value = false
    await nextTick()
    sourceTableAnchor.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  function toggleExceptionFilter(): void {
    exceptionFilterActive.value = !exceptionFilterActive.value
    scrollToStatusTable()
  }

  function handleRefresh(): void {
    echo('已请求刷新全部数据源')
    void refresh(true)
  }

  function openSettings(domainKey: string, context: ConsoleSourceContext | null = null): void {
    settingsDomain.value = domainKey
    sourceContext.value = context
    settingsVisible.value = true
  }

  /** 工作区左栏 / 域面板的「配置」入口（C3：域面板开默认子源，不锁定牧集） */
  function openWorkspaceSettings(domainKey: string, sub?: string | null): void {
    openSettings(domainKey, sub ? { domainKey, sub } : null)
  }

  function handleSettingsSaved(domainKey: string): void {
    echo(`设置已保存 · ${domainKey}`)
    if (domainKey === 'filter-rules') activateRuleEffect()
    void refresh(true)
  }

  const { locateByKey } = createConsoleLocate({
    viewModel,
    activeTab,
    workspaceAnchor,
    onEcho: echo
  })

  function openLogDrawer(sourceKey: string | null = null): void {
    logSourceKey.value = sourceKey
    logDrawerVisible.value = true
  }

  const { runAction, runBatchFetch } = useConsoleSourceActions({
    viewModel,
    refresh,
    openMooketAuth: () => openSettings('mooket-auth')
  })

  async function handleFetchAllConfirm(keys: string[]): Promise<void> {
    try {
      await runBatchFetch(keys)
      echo(`一键采集已提交 ${keys.length} 个数据源`)
      fetchAllVisible.value = false
    } finally {
      fetchAllDialogRef.value?.finishSubmit()
    }
  }

  function handleSourceAction({
    action,
    row,
    target
  }: {
    action: ConsoleActionKey
    row: ConsoleTableRow
    target?: ConsoleConfigTarget | null
  }): void {
    if (action === 'config') {
      const domainKey = target?.domainKey ?? row.settingsDomain ?? 'article-schedule'
      echo(`打开设置中心 · ${domainKey}`)
      const ctx = { domainKey: row.settingsDomain, nativeKey: row.nativeKey, group: row.group }
      openSettings(domainKey, { ...ctx, anchor: row.key, sub: target?.sub ?? undefined })
      return
    }
    if (action === 'locate') {
      void locateByKey(row.key)
      return
    }
    if (action === 'log') {
      echo(`打开「${row.name}」日志`)
      openLogDrawer(row.nativeKey ?? row.key)
      return
    }
    if (action === 'retry' && circuitBroken.value) {
      echo('已请求重试状态同步')
      retry()
      return
    }
    echo(`「${row.name}」${actionLabel(action)}指令已下发`)
    void runAction({ action, row })
  }
</script>

<style scoped lang="scss" src="./styles/console-sheet.scss"></style>

<style lang="scss">
  /* 窄作用域：仅异常状态标签桥接 danger 语义色，不污染危险操作按钮 */
  .crawler-status-error {
    --el-color-danger: var(--art-error);
  }

  /* 「定位」联动 2s 高亮，仅作用于当前目标元素（现网保留，勿删） */
  .crawler-console-located {
    border-radius: var(--radius-md);
    outline: 2px solid var(--art-primary);
    outline-offset: 2px;
    transition: outline-color 150ms ease;
  }
</style>
