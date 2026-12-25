<template>
  <div ref="bodyRef" class="console-settings-body">
    <!-- ① 资讯调度与翻译（720px） -->
    <div v-show="activeDomain === 'article-schedule'" data-settings-domain="article-schedule">
      <CrawlerPanelSettings
        embedded
        :scheduler-config="crawlerStore.schedulerConfig"
        :spider-schedules="spiderSchedules"
        :spider-list="spiderList"
        :translate-status="translateStatus"
        :translate-config="translateConfig"
        @save-base-config="markDirty('article-schedule')"
        @init-spider-schedules="handleInitSchedules"
        @update-spider-schedule="handleUpdateSchedule"
        @update-spider-limit="markDirty('article-schedule')"
        @sync-global-limit="markDirty('article-schedule')"
        @save-translate-config="handleTranslateDraft"
      />
    </div>

    <!-- ② 核心价格源（880px） -->
    <div v-show="activeDomain === 'core-price'" data-settings-domain="core-price">
      <div class="flex items-center gap-2 flex-wrap mb-3" role="group" aria-label="核心价格源">
        <button
          v-for="item in CORE_SOURCE_TABS"
          :key="item.name"
          type="button"
          class="console-settings-body__chip"
          :class="{ 'is-active': coreActiveName === item.name }"
          :aria-pressed="coreActiveName === item.name"
          @click="switchCoreSource(item.name)"
        >
          {{ item.label }}
        </button>
      </div>
      <ElAlert
        type="info"
        :closable="false"
        show-icon
        class="mb-3"
        title="保存后即时生效；mooket_macro 归属牧集子组，与牧集配置一并保存。"
      />
      <CrawlerConfig
        v-if="coreConfig"
        ref="coreConfigRef"
        embedded
        :name="coreActiveName"
        :config="coreDraft"
        @dirty="markDirty('core-price')"
      />
    </div>

    <!-- ③ 小程序配置（720px） -->
    <div v-show="activeDomain === 'mini-program'" data-settings-domain="mini-program">
      <MiniProgramConfigForm
        ref="miniappFormRef"
        v-model="miniappItems"
        @dirty="markDirty('mini-program')"
      />
    </div>

    <!-- ④ 过滤规则（880px / 60 秒生效） -->
    <div v-show="activeDomain === 'filter-rules'" data-settings-domain="filter-rules">
      <FilterConfig embedded @saved="emit('rules-saved')" />
    </div>

    <!-- ⑤ 牧集授权（440px / 即时生效） -->
    <div v-show="activeDomain === 'mooket-auth'" data-settings-domain="mooket-auth">
      <div class="flex items-center justify-between gap-2 mb-3">
        <ElTag
          size="small"
          :type="mooketAuthStatus.has_auth ? 'success' : 'warning'"
          effect="light"
        >
          {{ mooketAuthStatus.has_auth ? '已授权' : '待授权' }}
        </ElTag>
        <ElPopconfirm
          title="确认清除牧集授权数据？清除后需重新扫码或短信登录"
          confirm-button-text="确认清除"
          cancel-button-text="取消"
          @confirm="handleClearMooketAuth"
        >
          <template #reference>
            <ElButton size="small" type="danger" plain :loading="clearingMooketAuth">
              清除授权
            </ElButton>
          </template>
        </ElPopconfirm>
      </div>
      <MooketLoginDialog
        embedded
        :visible="true"
        :qr-status="mooketQrStatus"
        :opening-browser="mooketOpeningBrowser"
        :generate-qr-error="mooketQrError"
        @manual-login="handleMooketManualLogin"
        @open-qrcode="handleMooketOpenQrcode"
        @confirm-login="handleMooketConfirmLogin"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import {
    computed,
    nextTick,
    onActivated,
    onMounted,
    onUnmounted,
    onDeactivated,
    reactive,
    ref
  } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { useCrawlerStore } from '@/store/modules/industry-news'
  import {
    getCrawlerConfig,
    updateCrawlerConfig,
    getMooketAuthStatus,
    getMooketQrcodeStatus,
    deleteMooketAuth,
    startMooketQrcodeLogin,
    startMooketManualLogin,
    confirmMooketQrcodeLogin,
    type CrawlerConfig as CrawlerConfigType,
    type CrawlerName,
    type MooketAuthStatus,
    type MooketQrcodeStatus
  } from '@/api/system/crawler-manage'
  import CrawlerPanelSettings from './CrawlerPanelSettings.vue'
  import CrawlerConfig from './CrawlerConfig.vue'
  import FilterConfig from './FilterConfig.vue'
  import MiniProgramConfigForm, {
    type MiniProgramConfigItem
  } from './components/MiniProgramConfigForm.vue'
  import MooketLoginDialog from './components/MooketLoginDialog.vue'
  import { useCrawlerSchedules } from './composables/useCrawlerSchedules'
  import { useCrawlerTranslate, type TranslateConfigData } from './composables/useCrawlerTranslate'
  import type { ConsoleSourceContext } from './ConsoleSettingsDialog.vue'
  import { useConsoleSettingsDrafts } from './composables/useConsoleSettingsDraft'

  const CORE_SOURCE_TABS: Array<{ name: CrawlerName; label: string }> = [
    { name: 'roujiaosuo', label: '肉交所' },
    { name: 'beeftochina', label: '必孚' },
    { name: 'mooket', label: '牧集' },
    { name: 'mooket_macro', label: '牧集宏观' },
    { name: 'wechat_price', label: '公众号价格' },
    { name: 'niuxiaohao', label: '牛小号' }
  ]

  const props = defineProps<{
    activeDomain: string
    sourceContext?: ConsoleSourceContext | null
  }>()

  const drafts = useConsoleSettingsDrafts()

  const emit = defineEmits<{
    (e: 'dirty-change', domainKey: string, dirty: boolean): void
    (e: 'rules-saved'): void
  }>()

  const bodyRef = ref<HTMLElement | null>(null)
  const coreConfigRef = ref<InstanceType<typeof CrawlerConfig> | null>(null)
  const miniappFormRef = ref<InstanceType<typeof MiniProgramConfigForm> | null>(null)
  const dirtyMap = reactive<Record<string, boolean>>({})

  // ── ① 资讯调度与翻译 ──
  const crawlerStore = useCrawlerStore()
  const {
    spiderSchedules,
    spiderList,
    loadSpiderSchedules,
    updateSpiderSchedule,
    initSpiderSchedules
  } = useCrawlerSchedules()
  const {
    translateStatus,
    translateConfig,
    checkTranslateStatus,
    fetchTranslateConfig,
    saveTranslateConfig
  } = useCrawlerTranslate()

  function markDirty(domainKey: string, dirty = true): void {
    if (dirtyMap[domainKey] === dirty) return
    dirtyMap[domainKey] = dirty
    emit('dirty-change', domainKey, dirty)
  }

  function handleInitSchedules(): void {
    void initSpiderSchedules()
    markDirty('article-schedule')
  }

  function handleUpdateSchedule(schedule: {
    spider_name: string
    spider_title: string
    enabled: boolean
    interval_hours: number
    last_run_time: string | null
  }): void {
    void updateSpiderSchedule(schedule)
    markDirty('article-schedule')
  }

  function handleTranslateDraft(config: TranslateConfigData): void {
    drafts['article-schedule'] = {
      ...(drafts['article-schedule'] ?? {}),
      translateConfig: config
    }
    markDirty('article-schedule')
  }

  // ── ② 核心价格源 ──
  const coreConfig = ref<CrawlerConfigType | null>(null)
  const coreActiveName = ref<CrawlerName>('roujiaosuo')
  const coreDraft = computed<CrawlerConfigType>(() => {
    const bySource = (drafts['core-price']?.bySource ?? {}) as Record<string, CrawlerConfigType>
    return bySource[coreActiveName.value] ?? coreConfig.value ?? ({} as CrawlerConfigType)
  })

  let coreLoadSeq = 0
  async function loadCoreConfig(): Promise<void> {
    const seq = ++coreLoadSeq
    try {
      const cfg = await getCrawlerConfig()
      if (seq !== coreLoadSeq) return
      coreConfig.value = cfg
      const draft = drafts['core-price']
      if (!draft || !draft.bySource) {
        drafts['core-price'] = { bySource: {}, active: 'roujiaosuo' }
      } else if (typeof draft.active === 'string') {
        coreActiveName.value = draft.active as CrawlerName
      }
    } catch (error: unknown) {
      console.error('[ConsoleSettingsBody->core] error:', error)
    }
  }

  function snapshotCoreDraft(): void {
    const form = coreConfigRef.value?.getForm()
    if (!form || !coreConfig.value) return
    const bySource = (drafts['core-price']?.bySource ?? {}) as Record<string, CrawlerConfigType>
    bySource[coreActiveName.value] = JSON.parse(JSON.stringify(form)) as CrawlerConfigType
    drafts['core-price'] = { ...drafts['core-price'], bySource }
  }

  function switchCoreSource(name: CrawlerName): void {
    if (name === coreActiveName.value) return
    snapshotCoreDraft()
    coreActiveName.value = name
    drafts['core-price'] = { ...drafts['core-price'], active: name }
  }

  // ── ③ 小程序配置 ──
  const miniappItems = computed<MiniProgramConfigItem[]>({
    get: () => (drafts['mini-program']?.items ?? []) as MiniProgramConfigItem[],
    set: (value) => {
      drafts['mini-program'] = { items: value }
    }
  })

  async function loadMiniProgramItems(): Promise<void> {
    if (miniappItems.value.length > 0 || !miniappFormRef.value) return
    miniappItems.value = await miniappFormRef.value.load()
  }

  // ── ⑤ 牧集授权 ──
  const mooketAuthStatus = ref<MooketAuthStatus>({
    has_auth: false,
    captured_at: null,
    has_local_storage: false,
    has_cookies: false
  })
  const mooketQrStatus = ref<MooketQrcodeStatus>({ running: false, status: null, message: '' })
  const mooketOpeningBrowser = ref(false)
  const mooketQrError = ref('')
  const clearingMooketAuth = ref(false)
  let mooketQrTimer: ReturnType<typeof setInterval> | null = null

  function stopMooketQrPoll(): void {
    if (mooketQrTimer !== null) {
      clearInterval(mooketQrTimer)
      mooketQrTimer = null
    }
  }

  function startMooketQrPoll(): void {
    stopMooketQrPoll()
    mooketQrTimer = setInterval(async () => {
      try {
        mooketQrStatus.value = await getMooketQrcodeStatus()
        if (
          mooketQrStatus.value.status === 'completed' ||
          mooketQrStatus.value.status === 'timeout' ||
          mooketQrStatus.value.status === 'error'
        ) {
          stopMooketQrPoll()
        }
      } catch {
        stopMooketQrPoll()
      }
    }, 2000)
  }

  async function refreshMooketAuth(): Promise<void> {
    try {
      mooketAuthStatus.value = await getMooketAuthStatus()
    } catch {
      // 静默失败，保留上次状态
    }
  }

  async function handleMooketOpenQrcode(): Promise<void> {
    mooketOpeningBrowser.value = true
    mooketQrError.value = ''
    try {
      await startMooketQrcodeLogin()
      mooketQrStatus.value = await getMooketQrcodeStatus()
      startMooketQrPoll()
    } catch (error: unknown) {
      mooketQrError.value = error instanceof Error ? error.message : '二维码生成失败'
    } finally {
      mooketOpeningBrowser.value = false
    }
  }

  async function handleMooketManualLogin(): Promise<void> {
    mooketOpeningBrowser.value = true
    try {
      await startMooketManualLogin()
    } catch (error: unknown) {
      ElMessage.error(error instanceof Error ? error.message : '无法打开登录页')
    } finally {
      mooketOpeningBrowser.value = false
    }
  }

  async function handleMooketConfirmLogin(): Promise<void> {
    try {
      await confirmMooketQrcodeLogin()
      await refreshMooketAuth()
      ElMessage.success('牧集授权已生效')
    } catch (error: unknown) {
      ElMessage.error(error instanceof Error ? error.message : '确认登录失败')
    }
  }

  async function handleClearMooketAuth(): Promise<void> {
    clearingMooketAuth.value = true
    try {
      await deleteMooketAuth()
      mooketAuthStatus.value = {
        has_auth: false,
        captured_at: null,
        has_local_storage: false,
        has_cookies: false
      }
      ElMessage.success('牧集认证数据已清除，下次爬取需重新登录')
    } catch (error: unknown) {
      ElMessage.error(error instanceof Error ? error.message : '清除失败')
    } finally {
      clearingMooketAuth.value = false
    }
  }

  // ── 统一加载与保存 ──
  async function loadActiveDomain(domainKey: string): Promise<void> {
    if (domainKey === 'core-price') await loadCoreConfig()
    if (domainKey === 'mini-program') await nextTick().then(() => loadMiniProgramItems())
    if (domainKey === 'mooket-auth') await refreshMooketAuth()
  }

  async function saveDomain(domainKey: string): Promise<void> {
    if (domainKey === 'article-schedule') {
      const res = await crawlerStore.saveSchedulerConfig()
      if (res.code !== 200) throw new Error(res.msg || '调度配置保存失败')
      const pending = drafts['article-schedule']?.translateConfig as TranslateConfigData | undefined
      if (pending) {
        const translated = await saveTranslateConfig(pending)
        if (!translated.success) throw new Error(translated.message)
      }
    } else if (domainKey === 'core-price') {
      snapshotCoreDraft()
      const bySource = (drafts['core-price']?.bySource ?? {}) as Record<string, CrawlerConfigType>
      const full: CrawlerConfigType = JSON.parse(
        JSON.stringify(coreConfig.value ?? {})
      ) as CrawlerConfigType
      for (const [name, cfg] of Object.entries(bySource)) {
        const key = name as CrawlerName
        if (full[key]) Object.assign(full[key], cfg[key])
      }
      await updateCrawlerConfig(full)
      coreConfig.value = full
      drafts['core-price'] = { bySource: {}, active: coreActiveName.value }
    } else if (domainKey === 'mini-program') {
      await miniappFormRef.value?.save(miniappItems.value)
    } else if (domainKey === 'filter-rules') {
      emit('rules-saved')
    }
    markDirty(domainKey, false)
  }

  function isDirty(domainKey: string): boolean {
    return Boolean(dirtyMap[domainKey])
  }

  function hasAnyDirty(): boolean {
    return Object.values(dirtyMap).some(Boolean)
  }

  /** 按源行入口自动展开分组 + 滚动 + 2s 高亮 */
  async function focusAnchor(context: ConsoleSourceContext | null): Promise<void> {
    if (!context) return
    await nextTick()
    const anchor = context.anchor ?? context.nativeKey ?? context.domainKey ?? ''
    if (!anchor) return
    const escaped = typeof CSS !== 'undefined' && CSS.escape ? CSS.escape(anchor) : anchor
    const target =
      bodyRef.value?.querySelector<HTMLElement>(`[data-console-source-key="${escaped}"]`) ??
      bodyRef.value?.querySelector<HTMLElement>(`[data-settings-domain="${props.activeDomain}"]`)
    if (!target) return
    target.scrollIntoView({ behavior: 'smooth', block: 'center' })
    target.classList.add('crawler-console-located')
    target.setAttribute('tabindex', '-1')
    target.focus({ preventScroll: true })
    setTimeout(() => target.classList.remove('crawler-console-located'), 2000)
  }

  function release(): void {
    stopMooketQrPoll()
  }

  onMounted(async () => {
    await Promise.all([
      crawlerStore.fetchSchedulerConfig(),
      loadSpiderSchedules(),
      checkTranslateStatus(),
      fetchTranslateConfig(),
      loadActiveDomain(props.activeDomain)
    ])
  })

  onActivated(async () => {
    await loadActiveDomain(props.activeDomain)
  })

  onDeactivated(() => release())
  onUnmounted(() => release())

  defineExpose({ saveDomain, isDirty, hasAnyDirty, focusAnchor, loadActiveDomain })
</script>

<style scoped lang="scss">
  .console-settings-body__chip {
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
      background: var(--art-active-color);
      border-color: var(--art-primary);
    }
  }

  :deep(.console-settings-embedded) {
    min-width: 0;
  }
</style>
