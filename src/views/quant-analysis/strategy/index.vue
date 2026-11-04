<template>
  <div class="strategy-research quant-page art-full-height animate-slide-up">
    <PageHeader v-bind="header" />

    <!-- ── 策略概览卡片（整合工作区 + 状态栏） ── -->
    <StrategyOverviewCard
      :score="selectedStrategyScore"
      :strategy="selectedStrategy"
      :draft="draft"
      :bt-params="sharedStore.sharedBacktestParams"
      :version-count="strategyVersionHistory.length"
      :version-history="strategyVersionHistory"
      :current-version="draft.version"
      @go-to-backtest="goToResearchBacktest"
      @open-library="libraryDrawerVisible = true"
      @open-backtest-params="showBacktestParamsDrawer = true"
      @open-copilot="copilotVisible = true"
      @command="handleOverviewCommand"
      @save-version="createStrategyVersion"
      @rollback="handleRollback"
      @delete="handleDeleteVersion"
      @compare="handleCompareVersion"
      @promote="handlePromoteStrategy"
    />

    <!-- ── sr-layout 单栏编辑器 (v2 优化) ── -->
    <div class="sr-layout">
      <section class="glass-card sr-editor-panel">
        <div class="sr-panel-surface sr-panel-surface--editor">
          <!-- 面板头部：标题区 + 状态指示 + 快捷键 + 按钮 -->
          <div class="sr-panel__head sr-panel__head--editor">
            <div class="sr-panel__title-group">
              <div>
                <h2 class="sr-panel__title">策略编写</h2>
                <p v-if="draft.name" class="sr-panel__sub"
                  >{{ draft.name
                  }}<template v-if="draft.version"> · {{ draft.version }}</template></p
                >
                <p v-else class="sr-panel__sub">新建策略 — 填写表单开始编写</p>
              </div>
              <span
                class="sr-panel__draft-dot"
                :class="hasChanges ? 'is-dirty' : 'is-saved'"
                :title="hasChanges ? '有未保存的更改' : '已保存'"
              ></span>
            </div>
            <div class="sr-panel__actions">
              <span class="sr-panel__kbd-hints">
                <kbd>Ctrl</kbd>+<kbd>S</kbd> <kbd>Ctrl</kbd>+<kbd>N</kbd>
              </span>
              <button
                v-auth.explain="'quant-analysis:strategy:add'"
                class="sr-action-btn"
                type="button"
                @click="crudCreateStrategy"
              >
                <i class="ri-add-line"></i><span>新建</span>
              </button>
              <button
                class="sr-action-btn sr-action-btn--ghost"
                type="button"
                :disabled="!hasChanges"
                @click="resetDraft"
              >
                <i class="ri-restart-line"></i><span>重置</span>
              </button>
              <button
                v-if="canSaveStrategy"
                class="sr-action-btn sr-action-btn--primary"
                type="button"
                :disabled="!draft.name.trim()"
                @click="crudSaveStrategy()"
              >
                <i class="ri-save-line"></i><span>保存</span>
              </button>
            </div>
          </div>

          <!-- v2: 表单+标签合并为统一3列网格 -->
          <div class="sr-form-group-card">
            <StrategyFormGrid
              :model-value="draft"
              :categories="categories"
              :draft-tags="draftTags"
              @update:model-value="(val) => Object.assign(draft, val)"
              @update:tags="(tags) => (draftTags = tags)"
            />
          </div>

          <!-- 结构化参数（可折叠） -->
          <div class="sr-section-collapsible">
            <div class="sr-section-header" @click="paramsCollapsed = !paramsCollapsed">
              <div class="sr-section-title">
                <i
                  :class="[
                    'ri-arrow-right-s-line sr-section-toggle',
                    { 'is-collapsed': paramsCollapsed }
                  ]"
                ></i>
                <span>结构化参数</span>
                <el-tag size="small" effect="plain">{{ draft.params.length }} 个</el-tag>
              </div>
              <span class="sr-section-hint">回测表单将按此定义自动生成</span>
            </div>
            <div v-show="!paramsCollapsed" class="sr-section-body">
              <StrategyParamsBuilder
                ref="strategyParamsBuilderRef"
                :params="draft.params"
                :code="draft.code"
                @sync-from-code="syncParamKeysFromCode"
              />
            </div>
          </div>

          <!-- 高级模式 -->
          <div class="sr-section-divider"><span class="sr-section-divider__label">高级</span></div>
          <div class="sr-advanced-grid">
            <el-switch
              v-model="draftAdvancedConfig.useMultiTimeframe"
              active-text="启用参考周期"
              inactive-text="单周期"
            />
            <el-select
              v-model="draftAdvancedConfig.referencePeriod"
              :disabled="!draftAdvancedConfig.useMultiTimeframe"
              placeholder="参考周期"
              size="default"
            >
              <el-option label="日线 1d" value="1d" />
              <el-option label="周线 1w" value="1w" />
              <el-option label="1分钟" value="1m" />
              <el-option label="5分钟" value="5m" />
              <el-option label="15分钟" value="15m" />
              <el-option label="30分钟" value="30m" />
              <el-option label="60分钟" value="60m" />
            </el-select>
          </div>

          <!-- 策略代码编辑器 -->
          <div class="sr-section-divider"><span class="sr-section-divider__label">代码</span></div>
          <CodeEditorPanel
            ref="codeEditorPanelRef"
            :model-value="draft.code"
            @update:model-value="(code) => (draft.code = code)"
            @editor-ready="onEditorReady"
            @sync-from-code="syncParamKeysFromCode"
            @generate-from-code="generateDraftFromCode"
          />
        </div>
      </section>
    </div>

    <!-- ── Drawers & Dialogs ── -->
    <BacktestParamsDrawer
      v-model="showBacktestParamsDrawer"
      :params="draftBacktestParams"
      @apply="applyBacktestParams as any"
      @apply-and-backtest="applyBacktestParamsAndGoBacktest as any"
    />

    <StrategyLibraryDrawer
      v-model="libraryDrawerVisible"
      :load-to-editor="loadStrategyIntoEditor"
      :generate-stable-id="generateStableId"
      @create-strategy="crudCreateStrategy"
      @preview-code="handleLibraryPreviewCode"
      @select="(s) => loadStrategyIntoEditor(s)"
    />

    <CodePreviewDialog
      v-model="codePreviewVisible"
      :title="codePreviewTitle"
      :content="codePreviewContent"
    />

    <!-- AI Copilot 抽屉 -->
    <AICopilotDrawer
      :visible="copilotVisible"
      context="strategy"
      :quick-actions="copilotQuickActions"
      @action="handleCopilotAction"
      @close="copilotVisible = false"
    />

    <!-- 版本对比对话框（P2-5 新增） -->
    <el-dialog v-model="compareDialogVisible" title="版本对比" width="90%" top="5vh" append-to-body>
      <div v-if="compareLoading" class="sr-compare-loading">
        <i class="ri-loader-4-line spin"></i> 加载版本代码...
      </div>
      <div v-else-if="compareError" class="sr-compare-error">
        <i class="ri-error-warning-line"></i> {{ compareError }}
      </div>
      <div v-else ref="compareEditorRef" class="sr-compare-editor"></div>
      <template #footer>
        <span class="sr-compare-footer-info">
          左侧: 当前版本 ({{ compareCurrentLabel }}) | 右侧: {{ compareTargetLabel }}
        </span>
        <el-button @click="compareDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
  import { quantPageHeaderProps } from '@/views/quant-analysis/page-config'
  import PageHeader from '../components/PageHeader.vue'
  const header = quantPageHeaderProps('strategy')
  defineOptions({ name: 'QuantStrategy' })
  import { computed, ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import { useRoute, useRouter } from 'vue-router'
  import { ElMessage } from '@/utils/element'
  import { safeRandomId } from '@/utils'
  import { useQuantStrategyStore } from '@/store/modules/quant-strategy'
  import { useQuantSharedStore } from '@/store/modules/quant-shared'
  import { quantEventBus } from '@/store/modules/quant-event-bus'
  import { useButtonPermission } from '@/composables/useButtonPermission'
  import type { ResearchStrategy, StrategyVersionRecord } from '@/strategies'
  import {
    normalizeStrategyStatus,
    promoteTargetsOf,
    STRATEGY_STATUS_META
  } from '@/strategies/lifecycle'
  import BacktestParamsDrawer from './components/BacktestParamsDrawer.vue'
  import StrategyLibraryDrawer from './components/StrategyLibraryDrawer.vue'
  import StrategyParamsBuilder from './components/StrategyParamsBuilder.vue'
  import StrategyFormGrid from './components/StrategyFormGrid.vue'

  import CodeEditorPanel from './components/CodeEditorPanel.vue'
  import CodePreviewDialog from './components/CodePreviewDialog.vue'
  import StrategyOverviewCard from './components/StrategyOverviewCard.vue'
  import AICopilotDrawer from '@/views/quant-analysis/components/AICopilotDrawer.vue'
  import { useDraftSync, isLocalOnlyStrategyId } from './composables/useDraftSync'
  import { useStrategyCrud } from './composables/useStrategyCrud'
  import { useFactorHandoff } from './composables/useFactorHandoff'
  import { strategyApi, type QuantStrategy } from '@/api/quant/strategy'
  import { backtraderApi } from '@/api/quant/backtrader'
  import { useVersionHistory } from './composables/useVersionHistory'
  import { useEngineLibrary } from './composables/useEngineLibrary'
  import type { editor as MonacoEditor } from 'monaco-editor'
  import { useBacktestParamsDrawer } from './composables/useBacktestParamsDrawer'
  import type { BacktestParams } from './composables/useBacktestParamsDrawer'

  // ─── Store ───────────────────────────────────────────────────
  const strategyStore = useQuantStrategyStore()
  const sharedStore = useQuantSharedStore()
  const route = useRoute()
  const router = useRouter()

  // ─── Workspace State ─────────────────────────────────────────
  const researchStrategies = computed(() => strategyStore.researchStrategies ?? [])
  const selectedResearchStrategy = computed(() => strategyStore.selectedResearchStrategy ?? null)
  const strategies = researchStrategies
  const selectedStrategy = computed(() => selectedResearchStrategy.value)

  // ─── Draft State ─────────────────────────────────────────────
  const draft = ref<ResearchStrategy>({
    id: '',
    originStrategyId: '',
    originLibraryId: undefined,
    source: 'research',
    sourceLabel: '我的策略',
    name: '',
    category: '趋势',
    assetType: '股票',
    version: 'v1.0.0',
    summary: '',
    params: [],
    code: '',
    updatedAt: '',
    tags: [],
    status: 'draft',
    factorResearchLinks: [],
    advancedConfig: {
      useMultiTimeframe: false,
      referencePeriod: '1d'
    }
  })

  const draftTags = ref<string[]>([])

  const draftAdvancedConfig = computed({
    get: () =>
      draft.value.advancedConfig || {
        useMultiTimeframe: false,
        referencePeriod: '1d'
      },
    set: (value) => {
      draft.value.advancedConfig = {
        useMultiTimeframe: !!value.useMultiTimeframe,
        referencePeriod: value.referencePeriod || '1d'
      }
    }
  })

  // ─── Filter State ────────────────────────────────────────────
  const categories = ['趋势', '均值回归', '动量', '套利', '波动率', '做市', '高频']
  const selectedId = ref(strategyStore.selectedResearchStrategyId)

  // ─── Engine Library ─────────────────────────────────────────
  const engineSelectedId = ref<string | null>(null)
  const libraryDrawerVisible = ref(false)

  // ─── AI Copilot ────────────────────────────────────────────
  const copilotVisible = ref(false)
  const copilotQuickActions = [
    {
      icon: 'ri-code-box-line',
      label: '解释这段策略代码',
      prompt: '请解释当前策略代码的逻辑和关键参数。'
    },
    {
      icon: 'ri-lightbulb-line',
      label: '推荐优化方向',
      prompt: '根据当前策略，有什么优化建议？可以从参数调优、风控增强、信号过滤等角度分析。'
    },
    {
      icon: 'ri-bug-line',
      label: '检查代码问题',
      prompt: '请检查当前策略代码是否有逻辑错误、边界条件遗漏或性能问题。'
    },
    { icon: 'ri-translate-2', label: '代码注释', prompt: '请为当前策略代码添加详细的中文注释。' }
  ]

  function handleCopilotAction(action: { type: string; payload?: Record<string, unknown> }) {
    if (action.type === 'insert_code' && action.payload?.code) {
      draft.value.code = String(action.payload.code)
      ElMessage.success('代码已插入编辑器')
    }
  }

  // ─── Code Preview ───────────────────────────────────────────
  const codePreviewVisible = ref(false)
  const codePreviewTitle = ref('')
  const codePreviewContent = ref('')

  // ─── Version History ─────────────────────────────────────────
  const strategyVersionHistory = ref<StrategyVersionRecord[]>([])
  const paramsCollapsed = ref(false)

  // ─── Statistics ─────────────────────────────────────────────
  const selectedStrategyScore = computed(() => {
    const s = selectedStrategy.value
    if (!s?.latestBacktestScore && s?.latestBacktestScore !== 0) return '待评估'
    const grade = s.scoreGrade ? `${s.scoreGrade} · ` : ''
    return `${grade}${s.latestBacktestScore} 分`
  })

  // ─── Monaco Editor ──────────────────────────────────────────
  const editorReady = ref(false)
  const codeEditorPanelRef = ref<InstanceType<typeof CodeEditorPanel>>()

  const onEditorReady = () => {
    editorReady.value = true
  }
  const updateEditor = (code: string) => {
    codeEditorPanelRef.value?.updateEditor(code)
  }
  const forceLayoutEditor = () => {
    codeEditorPanelRef.value?.forceLayoutEditor()
  }

  // ─── Draft Sync ──────────────────────────────────────────────
  const draftSyncComposable = useDraftSync({
    draft: draft.value,
    draftTags,
    editorReady,
    updateEditor,
    isHydratingDraft: ref(false)
  })

  const { syncDraft, persistCurrentDraft, syncParamKeysFromCode } = draftSyncComposable

  // ─── Version History ─────────────────────────────────────────
  const versionHistoryComposable = useVersionHistory({
    draft: draft.value,
    strategyVersionHistory,
    syncDraft
  })

  const {
    refreshRemoteVersionHistory,
    handleRollback,
    handleDeleteVersion,
    handleArchive,
    handleUnarchive
  } = versionHistoryComposable

  // ─── 版本 Diff 对比（P2-5 新增）───
  const compareDialogVisible = ref(false)
  const compareLoading = ref(false)
  const compareError = ref('')
  const compareCurrentLabel = ref('')
  const compareTargetLabel = ref('')
  const compareEditorRef = ref<HTMLDivElement | null>(null)
  let compareEditorInstance: MonacoEditor.IStandaloneDiffEditor | null = null

  async function handleCompareVersion(targetVer: StrategyVersionRecord) {
    if (!selectedId.value) return
    if (!targetVer.id) {
      ElMessage.warning('该版本缺少唯一 ID，无法对比')
      return
    }
    // 当前版本也需要一个 UUID：优先取版本历史里最新一条（除了 targetVer 自己）的 id
    const currentVersionRecord = strategyVersionHistory.value.find(
      (v) => v.id && v.version !== targetVer.version
    )
    const currentVersionId = currentVersionRecord?.id
    if (!currentVersionId) {
      ElMessage.warning('没有可对比的当前版本，请先保存或创建一个版本快照')
      return
    }
    compareDialogVisible.value = true
    compareLoading.value = true
    compareError.value = ''
    compareTargetLabel.value = `v${targetVer.version}`
    compareCurrentLabel.value = `v${currentVersionRecord.version || '草稿'}`
    try {
      // 用 UUID 作为版本 ID 精确获取代码
      const [currentCode, targetCode] = await Promise.all([
        strategyApi.getVersionCode(selectedId.value, currentVersionId),
        strategyApi.getVersionCode(selectedId.value, targetVer.id)
      ])
      compareLoading.value = false
      await nextTick()
      if (!compareEditorRef.value) return
      const monaco = await import('monaco-editor')
      if (compareEditorInstance) {
        compareEditorInstance.dispose()
      }
      const originalModel = monaco.editor.createModel(targetCode?.code || '', 'python')
      const modifiedModel = monaco.editor.createModel(currentCode?.code || '', 'python')
      compareEditorInstance = monaco.editor.createDiffEditor(compareEditorRef.value, {
        originalEditable: false,
        renderSideBySide: true,
        fontSize: 13,
        minimap: { enabled: false },
        scrollBeyondLastLine: false
      })
      compareEditorInstance.setModel({ original: originalModel, modified: modifiedModel })
    } catch (error: unknown) {
      compareLoading.value = false
      compareError.value = (error as { message?: string })?.message || '加载版本代码失败'
    }
  }

  // ─── Backtest Params Drawer ─────────────────────────────────
  const {
    showBacktestParamsDrawer,
    draftBacktestParams,
    applyBacktestParams,
    applyBacktestParamsAndGoBacktest
  } = useBacktestParamsDrawer({
    store: {
      sharedBacktestParams: sharedStore.sharedBacktestParams as BacktestParams,
      updateSharedBacktestParams: sharedStore.updateSharedBacktestParams
    },
    goToResearchBacktest: () => goToResearchBacktest()
  })

  // ─── Strategy CRUD ───────────────────────────────────────────
  const crudComposable = useStrategyCrud({
    draft: draft.value,
    draftTags,
    draftBacktestParams,
    selectedId,
    engineSelectedId,
    strategyVersionHistory,
    loadEngineLibrary: () => engineLib.loadEngineLibrary(),
    refreshRemoteVersionHistory,
    syncDraft,
    updateEditor
  })

  const {
    hasChanges,
    createStrategy: crudCreateStrategy,
    resetDraft,
    generateDraftFromCode,
    createStrategyVersion,
    saveStrategy: crudSaveStrategy,
    goToResearchBacktest,
    loadPersistedStrategies
  } = crudComposable

  // ─── 写操作权限门控（2026-11-02）────────────────────────────────────────
  // 后端 /api/strategy/* 的 8 个写端点已挂 @require_perm_async，权限码与前端
  // 按钮权限表同名（quant-analysis:strategy:*）。前端必须同步门控，否则会出现
  // 「按钮可见但 API 403」的前后端不一致。
  //
  // ⚠️ 此前这三个按钮用的是 `quant:strategy:add/reset/save` —— 前缀与权限表里的
  // `quant-analysis:strategy:*` 不匹配，且 `quant:strategy:reset` 这个码根本不存在。
  // v-auth 是精确匹配，于是**非 R_SUPER 用户的「新建/重置/保存」三个按钮全部被
  // 移除 DOM**（实测：buttonPermissions 里不含这三个码）。此处一并修正：
  //   · 新建 → add（语义入口；真正的创建发生在「保存」）
  //   · 重置 → 纯本地草稿回滚，不落库，**不应**受权限约束（去掉 v-auth）
  //   · 保存 → 有 id 走 edit、新建走 add（v-auth 只接受静态值，故用 v-if + 计算属性）
  const { hasPermission } = useButtonPermission()
  const canSaveStrategy = computed(() =>
    draft.value.id
      ? hasPermission('quant-analysis:strategy:edit')
      : hasPermission('quant-analysis:strategy:add')
  )

  // ─── Engine Library ──────────────────────────────────────────
  const engineLib = useEngineLibrary({
    strategies,
    store: strategyStore,
    selectedId,
    engineSelectedId,
    libraryDrawerVisible,
    loadStrategyIntoEditor: (item: ResearchStrategy) => loadStrategyIntoEditor(item),
    codePreviewVisible,
    codePreviewTitle,
    codePreviewContent,
    codePreviewLoading: ref(null),
    crudRemoveStrategy: crudComposable.removeStrategy
  })

  // ─── Load Strategy ───────────────────────────────────────────
  const loadStrategyIntoEditor = async (item: ResearchStrategy) => {
    // 如果 item.code 为空，尝试从后端或策略库补拉代码
    let fullItem = item
    if (!item.code?.trim()) {
      let fetchedCode = ''
      // 1. 持久化策略（真实 UUID ID）→ 尝试 strategyApi.get
      if (!isLocalOnlyStrategyId(item.id)) {
        try {
          const remote = await strategyApi.get(item.id)
          const remoteData = ((remote as unknown as Record<string, unknown>)?.data ??
            remote) as QuantStrategy
          fetchedCode = remoteData?.code || ''
        } catch (error: unknown) {
          console.error('[index->remoteData] error:', error)
          // 后端获取失败，继续尝试策略库
        }
      }
      // 2. 策略库（source=library / originLibraryId 存在）→ 尝试 backtraderApi
      if (!fetchedCode && (item.source === 'library' || item.originLibraryId)) {
        try {
          const libId = item.originLibraryId || item.id
          const res = await backtraderApi.getLibraryStrategyCode(libId)
          const raw = res as unknown as Record<string, unknown>
          const data = (raw.data ?? raw) as Record<string, unknown>
          fetchedCode = typeof data.code === 'string' ? data.code : ''
        } catch (error: unknown) {
          console.error('[index->data] error:', error)
          // 策略库代码获取失败
        }
      }
      // 3. 桥接策略库 → 尝试 strategyApi.getBridgeStrategyDetail
      if (!fetchedCode && !isLocalOnlyStrategyId(item.id)) {
        try {
          const bridgeId = item.originLibraryId || item.id
          const detail = await strategyApi.getBridgeStrategyDetail(bridgeId)
          fetchedCode = detail?.code_snippet || detail?.readme || ''
        } catch {
          // 桥接策略详情不可用，忽略
        }
      }
      if (fetchedCode) {
        fullItem = { ...item, code: fetchedCode }
      }
    }

    // 始终写入 store 确保 store 中是最新完整数据（saveResearchStrategy 内部做 upsert + 规范化）
    strategyStore.saveResearchStrategy(fullItem)
    // saveResearchStrategy 已将 selectedResearchStrategyId 设为 payload.id，
    // 且 researchStrategies 已替换为新数组；从 store 取规范化后的版本做 sync
    const stored = researchStrategies.value.find((s) => s.id === fullItem.id)
    const payload = stored ?? fullItem
    selectedId.value = payload.id
    syncDraft(payload)
    nextTick(() => {
      forceLayoutEditor()
      persistCurrentDraft(selectedId, engineSelectedId)
    })
  }

  // ─── Library Preview ─────────────────────────────────────────
  const handleLibraryPreviewCode = (title: string, content: string) => {
    if (title && content) {
      codePreviewTitle.value = title
      codePreviewContent.value = content
      codePreviewVisible.value = true
    }
  }

  // ─── Factor Handoff (P0-3) ───────────────────────────────────
  // 因子页跳转过来时带 ?fromFactor=<strategyId>，据此把服务端草稿载入编辑器
  const hasLoadedFromQuery = ref(false)
  const { loadStrategyById, applyFactorPayload } = useFactorHandoff({
    draft,
    draftTags,
    loadStrategyIntoEditor: (item: ResearchStrategy) => loadStrategyIntoEditor(item),
    hasLoadedFromQuery
  })

  /** 消费 ?fromFactor 查询参数（因子 → 策略闭环的主通道） */
  async function consumeFromFactorQuery(): Promise<void> {
    const fromFactor = route.query.fromFactor
    const strategyId = Array.isArray(fromFactor) ? fromFactor[0] : fromFactor
    if (!strategyId || typeof strategyId !== 'string') return
    if (hasLoadedFromQuery.value) return
    const loaded = await loadStrategyById(strategyId)
    if (loaded) {
      hasLoadedFromQuery.value = true
      ElMessage.success('已从因子研究载入策略草稿')
      // 消费后清掉 query，避免刷新页面重复载入
      void router.replace({ path: route.path })
    }
  }

  // ─── Params Builder Ref ───────────────────────────────────────
  const strategyParamsBuilderRef = ref<HTMLElement>()

  // ─── Lifecycle ───────────────────────────────────────────────
  onMounted(async () => {
    await Promise.allSettled([loadPersistedStrategies(), strategyStore.syncLibraryStrategies()])
    // 因子 → 策略闭环：优先消费 ?fromFactor（服务端草稿为准）
    await consumeFromFactorQuery()
    forceLayoutEditor()
    window.addEventListener('keydown', handleKeydown)

    // 监听因子→策略事件（P0-3）：把因子表达式与参数真正写入草稿
    quantEventBus.on('factorToStrategy', (payload) => {
      applyFactorPayload(payload)
    })
  })

  onBeforeUnmount(() => {
    window.removeEventListener('keydown', handleKeydown)
    quantEventBus.off('factorToStrategy')
    if (compareEditorInstance) {
      compareEditorInstance.dispose()
      compareEditorInstance = null
    }
  })

  // ─── Keyboard Shortcuts ──────────────────────────────────────
  const handleKeydown = (e: KeyboardEvent) => {
    if (e.ctrlKey || e.metaKey) {
      switch (e.key.toLowerCase()) {
        case 's':
          e.preventDefault()
          // 快捷键会绕过按钮的 DOM 门控，必须在这里再判一次权限
          if (canSaveStrategy.value) {
            crudSaveStrategy()
          } else {
            ElMessage.warning('没有保存策略的权限')
          }
          break
        case 'n':
          e.preventDefault()
          if (hasPermission('quant-analysis:strategy:add')) {
            crudCreateStrategy()
          } else {
            ElMessage.warning('没有新建策略的权限')
          }
          break
      }
    }
  }

  // ─── Command Handlers ────────────────────────────────────────
  // 概览卡片的操作分发
  const handleOverviewCommand = (cmd: string) => {
    switch (cmd) {
      case 'save-version':
        createStrategyVersion()
        break
      case 'preview-code':
        if (draft.value.code) {
          codePreviewTitle.value = draft.value.name || '策略代码'
          codePreviewContent.value = draft.value.code
          codePreviewVisible.value = true
        }
        break
      case 'archive':
        handleArchive()
        break
      case 'unarchive':
        handleUnarchive()
        break
    }
  }

  /** 推进策略生命周期状态 */
  const handlePromoteStrategy = async () => {
    if (!draft.value.id) {
      ElMessage.warning('请先保存策略后再推进状态')
      return
    }
    const current = normalizeStrategyStatus(draft.value.status)
    const targets = promoteTargetsOf(current)
    if (!targets.length) {
      ElMessage.info(`策略当前状态为「${STRATEGY_STATUS_META[current].label}」，无可推进的目标状态`)
      return
    }
    // 当前状态下有多个目标时（如 backtesting → pass/fail），默认取第一个；
    // 后端会对非法迁移返回 400 并回吐允许的源状态集合。
    const target = targets[0]
    try {
      const { strategyApi } = await import('@/api/quant/strategy')
      const result = await strategyApi.promote(String(draft.value.id), target)
      if (result) {
        draft.value.status = normalizeStrategyStatus(result.status)
        // 同步 store，避免概览卡片与列表显示脱节
        strategyStore.saveResearchStrategy({
          ...draft.value,
          status: draft.value.status,
          tags: [...draftTags.value]
        })
        ElMessage.success(`策略已推进到「${STRATEGY_STATUS_META[draft.value.status].label}」`)
      }
    } catch (error: unknown) {
      ElMessage.error(error instanceof Error ? error.message : '状态推进失败')
    }
  }

  // ─── Watchers ────────────────────────────────────────────────
  watch(
    () => strategyStore.selectedResearchStrategyId,
    async (id) => {
      selectedId.value = id
      const matched = researchStrategies.value.find((item) => item.id === id)
      // 只有找到对应策略时才 syncDraft，避免 bridge-/临时 id 导致 draft 被清空
      if (matched) {
        syncDraft(matched)
        forceLayoutEditor()
      }
      if (!draftSyncComposable.isHydratingDraft.value) {
        persistCurrentDraft(selectedId, engineSelectedId)
      }
      if (id) {
        await refreshRemoteVersionHistory(id)
      } else {
        strategyVersionHistory.value = []
      }
    },
    { immediate: true }
  )

  // ─── Utils ────────────────────────────────────────────────────
  const generateStableId = (prefix = 'id') => safeRandomId(prefix)
</script>

<style lang="scss">
  @use './styles/index';
</style>
