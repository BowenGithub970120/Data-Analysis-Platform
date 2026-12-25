<template>
  <div class="crawler-console">
    <div class="crawler-console__header">
      <div class="min-w-0">
        <h1 class="text-2xl font-semibold text-g-900">爬虫控制台</h1>
        <p class="text-xs text-g-600 mt-1">
          {{ circuitBroken ? '状态同步已暂停' : '自动刷新中 · 5s' }}
          <template v-if="lastUpdated"> · 更新于 {{ lastUpdated }}</template>
        </p>
      </div>
      <div class="flex items-center gap-2">
        <ElButton
          v-auth="'system:crawler-console:refresh'"
          size="small"
          :loading="syncing"
          @click="refresh(true)"
        >
          <ArtSvgIcon icon="ri:refresh-line" class="mr-1" aria-hidden="true" />
          刷新状态
        </ElButton>
        <ElButton
          v-auth="'system:crawler-console:fetch-all'"
          size="small"
          type="primary"
          plain
          @click="fetchAllVisible = true"
        >
          <ArtSvgIcon icon="ri:flashlight-line" class="mr-1" aria-hidden="true" />
          一键采集
        </ElButton>
        <ElDropdown
          v-auth="'system:crawler-console:config'"
          trigger="click"
          @command="openSettings"
        >
          <ElButton size="small">
            <ArtSvgIcon icon="ri:settings-line" class="mr-1" aria-hidden="true" />
            设置
            <ArtSvgIcon icon="ri:arrow-down-s-line" class="ml-1" aria-hidden="true" />
          </ElButton>
          <template #dropdown>
            <ElDropdownMenu>
              <ElDropdownItem
                v-for="domain in viewModel.settingsDomains"
                :key="domain.domainKey"
                :command="domain.domainKey"
              >
                <ArtSvgIcon :icon="domain.icon" class="mr-1" aria-hidden="true" />
                {{ domain.title }}
              </ElDropdownItem>
            </ElDropdownMenu>
          </template>
        </ElDropdown>
      </div>
    </div>

    <ElAlert
      v-if="circuitBroken"
      type="error"
      show-icon
      :closable="false"
      class="crawler-console__alert"
      aria-live="assertive"
    >
      <template #title>
        <span>状态同步已暂停 · 立即重试：连续 3 次请求失败（{{ circuitReason }}）。</span>
        <ElButton link type="danger" size="small" @click="retry">立即重试</ElButton>
      </template>
    </ElAlert>

    <ElAlert
      v-if="ruleEffectActive"
      type="info"
      show-icon
      :closable="false"
      class="crawler-console__alert"
      role="status"
      aria-live="polite"
    >
      <template #title>
        <span>过滤规则将在 {{ ruleEffectRemaining }} 秒后生效，期间命中新文章仍按旧规则过滤。</span>
      </template>
    </ElAlert>

    <ConsoleRuntimeSummary
      :rows="viewModel.rows"
      :loading="loading"
      :connected="connected"
      :circuit-broken="circuitBroken"
      @locate="locateByKey"
      @action="handleSourceAction"
      @open-all="scrollToStatusTable"
      @retry="retry"
    />

    <ConsoleKpiStrip
      :kpi="viewModel.kpi"
      :loading="loading"
      :connected="connected"
      :exception-filter-active="exceptionFilterActive"
      @toggle-exception-filter="toggleExceptionFilter"
    />

    <ConsoleCategoryChips
      :selected="categoryFilter"
      @update:selected="handleCategoryChange"
      @open-filter-rules="openSettings('filter-rules')"
    />

    <div ref="sourceTableAnchor" class="crawler-console__section">
      <ConsoleSourceTable
        :rows="viewModel.rows"
        :loading="loading"
        :connected="connected"
        :last-updated="lastUpdated"
        :new-keys="newSourceKeys"
        :exception-filter-active="exceptionFilterActive"
        @update:exception-filter="exceptionFilterActive = $event"
        @acknowledge-new="acknowledgeNewSources"
        @locate-key="locateByKey"
        @action="handleSourceAction"
      />
    </div>

    <div ref="workspaceAnchor" class="crawler-console__section">
      <ConsoleWorkspace v-model:active-tab="activeTab" />
    </div>

    <ConsoleSettingsDialog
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
  import { nextTick, onUnmounted, ref, watch } from 'vue'
  import ConsoleKpiStrip from './ConsoleKpiStrip.vue'
  import ConsoleCategoryChips from './ConsoleCategoryChips.vue'
  import ConsoleRuntimeSummary from './ConsoleRuntimeSummary.vue'
  import ConsoleSourceTable from './ConsoleSourceTable.vue'
  import ConsoleWorkspace from './ConsoleWorkspace.vue'
  import ConsoleSettingsDialog, { type ConsoleSourceContext } from './ConsoleSettingsDialog.vue'
  import ConsoleLogDrawer from './ConsoleLogDrawer.vue'
  import ConsoleFetchAllDialog from './ConsoleFetchAllDialog.vue'
  import { useCrawlerConsoleController } from './composables/useCrawlerConsoleController'
  import { useConsoleSettingsEffect } from './composables/useConsoleSettingsEffect'
  import { useConsoleSourceActions } from './composables/useConsoleSourceActions'
  import { provideConsoleBridge } from './composables/useConsoleBridge'
  import { requestConsoleLocate } from './composables/useConsoleLocate'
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
    categoryFilter,
    newSourceKeys,
    tickSeq,
    refresh,
    retry,
    acknowledgeNewSources,
    setSuspended
  } = useCrawlerConsoleController()

  provideConsoleBridge({ viewModel, refresh, tickSeq })

  /** 页面级唯一「60 秒生效」banner：过滤规则保存后覆盖式激活，归零自动刷新 */
  const {
    remainingSeconds: ruleEffectRemaining,
    active: ruleEffectActive,
    activateEffect: activateRuleEffect
  } = useConsoleSettingsEffect({ onEffect: () => refresh(true) })

  const exceptionFilterActive = ref(false)
  const sourceTableAnchor = ref<HTMLElement | null>(null)
  const workspaceAnchor = ref<HTMLElement | null>(null)
  const settingsVisible = ref(false)
  const settingsDomain = ref('article-schedule')
  const sourceContext = ref<ConsoleSourceContext | null>(null)
  const logDrawerVisible = ref(false)
  const logSourceKey = ref<string | null>(null)
  const fetchAllVisible = ref(false)
  const fetchAllDialogRef = ref<{ finishSubmit: () => void } | null>(null)
  let locateHighlightTimer: ReturnType<typeof setTimeout> | null = null
  let locatedElement: HTMLElement | null = null

  /** chips 只过滤左栏来源分布，严禁切 Tab；分类与源维度不可相加 */
  watch(settingsVisible, (visible) => setSuspended(visible))

  function clearLocateHighlight(): void {
    if (locateHighlightTimer !== null) clearTimeout(locateHighlightTimer)
    locateHighlightTimer = null
    locatedElement?.classList.remove('crawler-console-located')
    locatedElement = null
  }

  onUnmounted(() => clearLocateHighlight())

  function scrollToStatusTable(): void {
    sourceTableAnchor.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  function toggleExceptionFilter(): void {
    exceptionFilterActive.value = !exceptionFilterActive.value
    scrollToStatusTable()
  }

  function handleCategoryChange(value: string | null): void {
    categoryFilter.value = value
  }

  function openSettings(domainKey: string, context: ConsoleSourceContext | null = null): void {
    settingsDomain.value = domainKey
    sourceContext.value = context
    settingsVisible.value = true
  }

  function handleSettingsSaved(domainKey: string): void {
    if (domainKey === 'filter-rules') activateRuleEffect()
    void refresh(true)
  }

  const DOMAIN_TO_TAB: Record<string, string> = {
    article: 'market-price',
    'market-price': 'market-price',
    customs: 'customs',
    'mini-program': 'mini-program',
    'cg-global': 'cg-global',
    other: 'more'
  }

  async function locateByKey(key: string): Promise<void> {
    const row = viewModel.value.rows.find((item) => item.nativeKey === key || item.key === key)
    if (!row) return
    const sourceKey = row.nativeKey ?? row.key
    activeTab.value = DOMAIN_TO_TAB[row.domainKey] ?? 'more'
    requestConsoleLocate({ key: sourceKey, domainKey: row.domainKey, group: row.group })
    await nextTick()
    await nextTick()
    const container = workspaceAnchor.value
    const escaped = typeof CSS !== 'undefined' && CSS.escape ? CSS.escape(sourceKey) : sourceKey
    const target =
      container?.querySelector<HTMLElement>(`[data-console-source-key="${escaped}"]`) ??
      container?.querySelector<HTMLElement>(`[data-console-domain="${activeTab.value}"]`) ??
      container
    clearLocateHighlight()
    target?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    if (target) {
      locatedElement = target
      target.classList.add('crawler-console-located')
      target.setAttribute('tabindex', '-1')
      target.focus({ preventScroll: true })
      locateHighlightTimer = setTimeout(() => clearLocateHighlight(), 2000)
    }
  }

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
      fetchAllVisible.value = false
    } finally {
      fetchAllDialogRef.value?.finishSubmit()
    }
  }

  function handleSourceAction({
    action,
    row
  }: {
    action: ConsoleActionKey
    row: ConsoleTableRow
  }): void {
    if (action === 'config') {
      openSettings(row.settingsDomain ?? 'article-schedule', {
        domainKey: row.settingsDomain,
        nativeKey: row.nativeKey,
        group: row.group,
        anchor: row.key
      })
      return
    }
    if (action === 'locate') {
      void locateByKey(row.key)
      return
    }
    if (action === 'log') {
      openLogDrawer(row.nativeKey ?? row.key)
      return
    }
    if (action === 'retry' && circuitBroken.value) {
      retry()
      return
    }
    // start / stop / retry / auth 统一交由 useConsoleSourceActions 分发
    void runAction({ action, row })
  }
</script>

<style scoped lang="scss">
  .crawler-console {
    --el-color-primary: var(--art-primary);
    --el-color-success: var(--art-success);
    --el-color-warning: var(--art-warning);
    --el-color-danger: var(--art-danger);
    --el-color-info: var(--art-info);
    --el-color-error: var(--art-error);
    --el-card-border-color: var(--art-card-border);
    --el-card-border-radius: var(--radius-lg);

    display: flex;
    flex-direction: column;
    gap: 16px;
    min-width: 0;
    min-height: 100%;
  }

  .crawler-console__header {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
  }

  .crawler-console__alert {
    border-radius: var(--radius-md);
  }

  .crawler-console__section {
    scroll-margin-top: 16px;
  }
</style>

<style lang="scss">
  /* 窄作用域：仅异常状态标签桥接 danger 语义色，不污染危险操作按钮 */
  .crawler-status-error {
    --el-color-danger: var(--art-error);
  }

  /* 「定位」联动 2s 高亮，仅作用于当前目标元素 */
  .crawler-console-located {
    border-radius: var(--radius-md);
    outline: 2px solid var(--art-primary);
    outline-offset: 2px;
    transition: outline-color 150ms ease;
  }
</style>
