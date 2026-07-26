/**
 * useStrategyLibrary.ts
 * 策略库逻辑共享（StrategyLibraryDrawer + index.vue）
 * 支持 research 模式和 chooser 模式
 */
import { computed, nextTick, ref } from 'vue'
import { ElMessage, ElMessageBox } from '@/utils/element'
import { useRouter } from 'vue-router'
import { useQuantStrategyStore } from '@/store/modules/quant-strategy'
import { backtraderApi, type LibraryStrategy } from '@/api/quant/backtrader'
import { strategyApi } from '@/api/quant/strategy'
import { evaluateStrategy } from '@/api/quant/scoring'
import { type EngineStrategyMeta } from '@/constants/engine-strategies'
import { normalizeStrategyParamFields, type ResearchStrategy } from '@/strategies'
import {
  getStrategyCategoryLabel,
  normalizeStrategyCategoryKey
} from '@/constants/strategy-categories'
import {
  strategyStatusMeta,
  createParamField,
  humanizeParamLabel
} from '../utils/strategyTransformers'

// ─── 类型 ─────────────────────────────────────────────────────────────────

export interface MineLibraryEntry {
  key: string
  source: 'mine'
  item: ResearchStrategy
}

export interface EngineLibraryEntry {
  key: string
  source: 'engine'
  item: EngineStrategyMeta
}

export type MergedLibraryEntry = MineLibraryEntry | EngineLibraryEntry

export interface UseStrategyLibraryOptions {
  loadToEditor: (strategy: ResearchStrategy) => void
  generateStableId: (prefix: string) => string
  /** 预览代码时的回调（用于父组件渲染对话框） */
  onPreviewCode?: (title: string, content: string) => void
  /** 模式：research=策略研究页(完整功能) / chooser=选择器(简化) */
  mode?: 'research' | 'chooser'
  /** chooser 模式：选中策略时的回调 */
  onSelect?: (strategy: ResearchStrategy) => void
}

// ─── Composable ─────────────────────────────────────────────────────────────

export function useStrategyLibrary(options: UseStrategyLibraryOptions) {
  const router = useRouter()
  const strategyStore = useQuantStrategyStore()
  const researchStrategies = computed(() => strategyStore.researchStrategies)
  const mode = options.mode || 'research'

  // ── 引擎策略库 ──────────────────────────────────────────────────────────
  const engineLibraryList = ref<EngineStrategyMeta[]>([])
  const engineCategories = computed(() => {
    const keys = new Set(
      engineLibraryList.value.map((i) => normalizeStrategyCategoryKey(i.category))
    )
    return [...keys]
  })

  // ── 库列表筛选 ────────────────────────────────────────────────────────────
  const libraryKeyword = ref('')
  const librarySource = ref<'mine' | 'engine' | ''>('')
  const libraryCategory = ref('')

  // ── 选中状态 ─────────────────────────────────────────────────────────────
  const selectedId = computed({
    get: () => strategyStore.selectedResearchStrategyId,
    set: (id: string) => strategyStore.setSelectedResearchStrategy(id)
  })
  const selectedStrategies = ref<string[]>([])
  const engineSelectedId = ref<string | null>(null)
  const showArchived = ref(false)

  // ── 代码预览（加载状态） ─────────────────────────────────────────────────
  const codePreviewLoading = ref<string | null>(null)

  // ── 我的策略列表 ─────────────────────────────────────────────────────────
  const filteredStrategies = computed(() => {
    const list = researchStrategies.value
    if (showArchived.value) return list
    return list.filter((s) => !s.isArchived)
  })

  // ── 统一分类 ─────────────────────────────────────────────────────────────
  const allLibraryCategories = computed(() => {
    const cats = new Set<string>()
    // categories 来自父组件传入，此处仅处理引擎分类
    engineCategories.value.forEach((c) => cats.add(c))
    return [...cats].sort((a, b) =>
      normalizeStrategyCategoryKey(a).localeCompare(normalizeStrategyCategoryKey(b), 'zh-CN')
    )
  })

  // ── 合并列表 ─────────────────────────────────────────────────────────────
  const mergedLibraryItems = computed<MergedLibraryEntry[]>(() => {
    const kw = libraryKeyword.value.toLowerCase()
    const src = librarySource.value
    const cat = libraryCategory.value
    const result: MergedLibraryEntry[] = []
    const seenKeys = new Set<string>()

    // 在 chooser 模式下，如果 onlyResearch 可以过滤
    const onlyResearch = mode === 'chooser'

    if (!src || src === 'mine') {
      for (const s of filteredStrategies.value) {
        const matchKw =
          !kw || s.name.toLowerCase().includes(kw) || (s.summary || '').toLowerCase().includes(kw)
        const matchCat = !cat || getStrategyCategoryLabel(s.category) === cat
        if (!matchKw || !matchCat) continue
        const key = `mine-${s.id}`
        if (seenKeys.has(key)) continue
        seenKeys.add(key)
        result.push({ key, source: 'mine', item: s })
      }
    }

    // chooser 模式下不显示引擎策略
    if (!onlyResearch && (!src || src === 'engine')) {
      for (const e of engineLibraryList.value) {
        const matchKw =
          !kw ||
          e.name.toLowerCase().includes(kw) ||
          (e.description || '').toLowerCase().includes(kw)
        const matchCat = !cat || normalizeStrategyCategoryKey(e.category) === cat
        if (!matchKw || !matchCat) continue
        const key = `engine-${e.id}`
        if (seenKeys.has(key)) continue
        seenKeys.add(key)
        result.push({ key, source: 'engine', item: e })
      }
    }

    return result
  })

  // ── 加载引擎策略库 ───────────────────────────────────────────────────────
  const loadEngineLibrary = async () => {
    try {
      const list = await backtraderApi.getLibraryStrategies()
      engineLibraryList.value = Array.isArray(list)
        ? list
            .filter((item): item is LibraryStrategy => Boolean(item?.id))
            .map((item) => ({
              id: item.id,
              name: item.name,
              description: item.description,
              category: item.category,
              params: Array.isArray(item.params)
                ? item.params.map((param) => ({ name: param.name, default: param.default }))
                : [],
              requires_special_data: Boolean(item.requires_special_data),
              hasCode: true
            }))
        : []
    } catch (error) {
      engineLibraryList.value = []
    }
  }

  // ── 辅助函数 ─────────────────────────────────────────────────────────────
  const getDisplayCategory = (item: ResearchStrategy | EngineStrategyMeta) =>
    getStrategyCategoryLabel(item?.category)
  const getDisplaySourceLabel = (item: ResearchStrategy | EngineStrategyMeta) =>
    'sourceLabel' in item && item.sourceLabel
      ? item.sourceLabel
      : 'source' in item && item.source === 'library'
        ? '引擎策略'
        : '我的策略'
  const getDisplayAssetType = (item: ResearchStrategy | EngineStrategyMeta) =>
    'assetType' in item ? (item as ResearchStrategy).assetType : '股票'
  const getDisplayUpdatedAt = (item: ResearchStrategy | EngineStrategyMeta) =>
    'updatedAt' in item
      ? (item as ResearchStrategy).updatedAt
      : new Date().toISOString().slice(0, 10)
  const getDisplayVersion = (item: ResearchStrategy | EngineStrategyMeta) =>
    'version' in item ? (item as ResearchStrategy).version : 'v1.0.0'
  const getDisplayParamCount = (item: ResearchStrategy | EngineStrategyMeta) =>
    Array.isArray(item?.params) ? item.params.length : 0
  const getStrategyEvaluationTone = (item: ResearchStrategy) => {
    if (item.latestEvaluation === 'pass') return 'up'
    if (item.latestEvaluation === 'fail') return 'down'
    return ''
  }

  // ── 构建引擎策略草稿 ─────────────────────────────────────────────────────
  const buildEngineDraft = (item: EngineStrategyMeta, code = ''): ResearchStrategy => {
    const normalizedParams = normalizeStrategyParamFields(
      Array.isArray(item.params)
        ? item.params.map((param, index) => ({
            ...createParamField(),
            key: param.name,
            label: humanizeParamLabel(param.name),
            defaultValue: param.default,
            type:
              typeof param.default === 'boolean'
                ? 'boolean'
                : typeof param.default === 'number'
                  ? Number.isInteger(param.default)
                    ? 'integer'
                    : 'number'
                  : 'text',
            description: `来自引擎策略 ${item.name}`,
            __uiId: `engine-preview-param-${item.id}-${index}`
          }))
        : []
    ) as unknown as ResearchStrategy['params']

    const existing = researchStrategies.value.find(
      (s) => s.originLibraryId === item.id || s.id === item.id
    )
    const baseVersion = getDisplayVersion(item)
    return {
      id: existing?.id || `bridge-${item.id}-${Date.now()}`,
      name: existing?.name || item.name,
      category: existing?.category || item.category || '趋势跟踪',
      assetType: existing?.assetType || '股票',
      version: existing?.version || baseVersion,
      status: existing?.status || 'draft',
      code: existing?.code || code,
      params: existing?.params || normalizedParams,
      summary: existing?.summary || item.description || '',
      tags: existing?.tags || [],
      advancedConfig: existing?.advancedConfig || {
        useMultiTimeframe: false,
        referencePeriod: '1d'
      },
      versionHistory: existing?.versionHistory || [],
      latestBacktestId: existing?.latestBacktestId,
      latestBacktestScore: existing?.latestBacktestScore,
      latestEvaluation: existing?.latestEvaluation,
      passReason: existing?.passReason,
      failReason: existing?.failReason,
      originLibraryId: item.id,
      originStrategyId: existing?.originStrategyId || item.id,
      isArchived: existing?.isArchived || false,
      sourceLabel: '引擎策略',
      updatedAt: existing?.updatedAt || new Date().toISOString().slice(0, 10)
    }
  }

  // ── 选中我的策略 ─────────────────────────────────────────────────────────
  const handleSelectStrategy = (item: ResearchStrategy) => {
    if (mode === 'chooser') {
      // chooser 模式：触发回调，不加载到编辑器
      if (options.onSelect) {
        options.onSelect(item)
      }
      return
    }
    // research 模式：由 loadToEditor 统一管理 store 更新 + draft 同步 + 编辑器更新
    // 不在此处单独调用 setSelectedResearchStrategy，避免触发 watch 与 loadToEditor 竞争
    options.loadToEditor(item)
  }

  // ── 引擎策略 → 载入编辑器 ─────────────────────────────────────────────────
  const loadEngineToEditor = async (item: EngineStrategyMeta) => {
    if (mode === 'chooser') {
      // chooser 模式下引擎策略需要先导入
      ElMessage.info(`引擎策略「${item.name}」请先在策略研究页导入后再选择`)
      return
    }
    codePreviewLoading.value = item.id
    engineSelectedId.value = item.id
    try {
      const res = await backtraderApi.getLibraryStrategyCode(item.id)
      const data = (res as { data?: { code?: string } })?.data ?? (res as { code?: string })
      const code = typeof data?.code === 'string' ? data.code : ''
      options.loadToEditor(buildEngineDraft(item, code))
    } catch (e) {
      ElMessage.error(e instanceof Error ? e.message : '获取策略代码失败')
    } finally {
      codePreviewLoading.value = null
    }
  }

  // ── 引擎策略 → 回测 ──────────────────────────────────────────────────────
  const goBacktestWithEngine = async (item: EngineStrategyMeta) => {
    if (mode === 'chooser') return // chooser 模式下不执行回测

    engineSelectedId.value = item.id
    const existing = researchStrategies.value.find(
      (s) => s.originLibraryId === item.id || s.id === item.id || s.name === item.name
    )
    if (existing) {
      strategyStore.setSelectedResearchStrategy(existing.id)
      selectedId.value = existing.id
      options.loadToEditor(existing)
      ElMessage.success(`已载入策略「${item.name}」到当前研究页`)
      return
    }
    try {
      const res = await backtraderApi.getLibraryStrategyCode(item.id)
      const data = (res as { data?: { code?: string } })?.data ?? (res as { code?: string })
      const code = data?.code || ''
      if (!code) {
        ElMessage.warning('该策略暂无可用代码，请确认后端已启动')
        return
      }
      const draftStrategy = buildEngineDraft(item, code)
      strategyStore.saveResearchStrategy(draftStrategy)
      strategyStore.setSelectedResearchStrategy(draftStrategy.id)
      selectedId.value = draftStrategy.id
      options.loadToEditor(draftStrategy)
      ElMessage.success(`策略「${item.name}」已进入统一研究链路`)
    } catch (e) {
      ElMessage.error(e instanceof Error ? e.message : '加载策略代码失败')
    }
  }

  // ── 我的策略 → 选中（供回测使用，不导航；实际导航由 useStrategyCrud.goToBacktest 处理）──
  const selectForBacktest = (item: ResearchStrategy) => {
    if (!item.id) {
      ElMessage.warning('请先保存策略后再进入回测')
      return
    }
    selectedId.value = item.id
    strategyStore.setSelectedResearchStrategy(item.id)
    ElMessage.success(`已选中策略「${item.name}」`)
  }

  // ── 删除我的策略 ─────────────────────────────────────────────────────────
  const removeStrategy = async (id: string) => {
    try {
      await strategyApi.remove(id)
    } catch (error: unknown) {
      console.error('[useStrategyLibrary->removeStrategy] error:', error)
      /* ignore */
    }
    strategyStore.deleteResearchStrategy(id)
    ElMessage.success('策略已删除')
  }

  // ── 复制我的策略 ─────────────────────────────────────────────────────────
  const duplicateStrategy = (item: ResearchStrategy) => {
    const newItem: ResearchStrategy = {
      ...item,
      id: options.generateStableId('strategy'),
      name: `${item.name} (副本)`,
      version: 'v1.0.0',
      status: 'draft',
      latestBacktestId: undefined,
      latestBacktestScore: undefined,
      latestEvaluation: undefined,
      passReason: undefined,
      failReason: undefined,
      params: item.params.map((p) => ({ ...p, options: p.options ? [...p.options] : undefined })),
      advancedConfig: item.advancedConfig
        ? { ...item.advancedConfig }
        : { useMultiTimeframe: false, referencePeriod: '1d' },
      updatedAt: new Date().toISOString().slice(0, 10)
    }
    strategyStore.saveResearchStrategy(newItem)
    ElMessage.success('策略已复制')
  }

  // ── 删除引擎策略（清理已导入副本）────────────────────────────────────────
  const removeEngineStrategy = async (id: string) => {
    const existing = researchStrategies.value.find((s) => s.originLibraryId === id || s.id === id)
    if (existing?.id) {
      await removeStrategy(existing.id)
      return
    }
    engineLibraryList.value = engineLibraryList.value.filter((item) => item.id !== id)
    if (engineSelectedId.value === id) engineSelectedId.value = null
    ElMessage.success('引擎策略已移除')
  }

  // ── 复制引擎策略到我的 ───────────────────────────────────────────────────
  const duplicateEngineStrategy = async (item: EngineStrategyMeta) => {
    try {
      const res = await backtraderApi.getLibraryStrategyCode(item.id)
      const data = (res as { data?: { code?: string } })?.data ?? (res as { code?: string })
      const code = data?.code || ''
      if (!code) {
        ElMessage.warning('该策略暂无可用代码，请确认后端已启动')
        return
      }
      const sourceDraft = buildEngineDraft(item, code)
      const newItem: ResearchStrategy = {
        ...sourceDraft,
        id: options.generateStableId('strategy'),
        originStrategyId: sourceDraft.originStrategyId || item.id,
        originLibraryId: item.id,
        source: 'research',
        sourceLabel: '我的策略',
        name: `${item.name} (副本)`,
        version: 'v1.0.0',
        status: 'draft',
        latestBacktestId: undefined,
        latestBacktestScore: undefined,
        latestEvaluation: undefined,
        passReason: undefined,
        failReason: undefined,
        factorResearchLinks: [],
        versionHistory: [
          {
            version: 'v1.0.0',
            date: new Date().toISOString().slice(0, 10),
            summary: `从引擎策略 ${item.name} 复制创建`,
            snapshot: { ...sourceDraft, source: 'research', sourceLabel: '我的策略' }
          }
        ],
        tags: ['引擎导入']
      }
      strategyStore.saveResearchStrategy(newItem)
      ElMessage.success(`已复制引擎策略「${item.name}」到我的策略`)
    } catch (e) {
      ElMessage.error(e instanceof Error ? e.message : '复制引擎策略失败')
    }
  }

  // ── 预览我的策略代码 ─────────────────────────────────────────────────────
  const previewStrategyCode = async (item: ResearchStrategy) => {
    const title = item.name
    let content = typeof item.code === 'string' && item.code.trim() ? item.code : ''

    // 如果 store 中的代码为空（列表接口未返回完整 code），从后端获取
    if (!content && item.id && !item.id.startsWith('bridge-') && !item.id.startsWith('strategy_')) {
      try {
        const res = await strategyApi.get(item.id)
        const data = (res as unknown as { code?: string }) ?? {}
        content = data.code || ''
        // 回填 store 中的策略数据
        if (content) {
          const stored = researchStrategies.value.find((s) => s.id === item.id)
          if (stored) stored.code = content
        }
      } catch (error: unknown) {
        console.error('[useStrategyLibrary->stored] error:', error)
        // 获取失败则使用本地缓存
      }
    }

    if (options.onPreviewCode) {
      options.onPreviewCode(title, content || '暂无代码')
    }
    if (item.id) {
      selectedId.value = item.id
      strategyStore.setSelectedResearchStrategy(item.id)
    }
    // 若已从后端获取 code，将含 code 的完整 item 传给 loadToEditor，
    // 避免 loadStrategyIntoEditor 再做一次冗余 GET
    const editorItem = content ? { ...item, code: content } : item
    options.loadToEditor(editorItem)
  }

  // ── 预览引擎策略代码 ─────────────────────────────────────────────────────
  const previewEngineCode = async (item: EngineStrategyMeta) => {
    codePreviewLoading.value = item.id
    engineSelectedId.value = item.id
    try {
      const res = await backtraderApi.getLibraryStrategyCode(item.id)
      const data = (res as { data?: { code?: string } })?.data ?? (res as { code?: string })
      const code = typeof data?.code === 'string' ? data.code : ''
      const title = item.name
      const content = code || '暂无代码'
      if (options.onPreviewCode) {
        options.onPreviewCode(title, content)
      }
      options.loadToEditor(buildEngineDraft(item, code))
    } catch (e) {
      ElMessage.error(e instanceof Error ? e.message : '获取策略代码失败')
    } finally {
      codePreviewLoading.value = null
    }
  }

  // ── API 评分 ─────────────────────────────────────────────────────────
  const apiScoringLoading = ref<string | null>(null)

  const fetchApiScore = async (item: ResearchStrategy) => {
    if (!item.latestBacktestId) {
      ElMessage.info('该策略暂无回测结果，请先运行回测')
      return
    }
    apiScoringLoading.value = item.id
    try {
      // 从 store 获取最近回测结果，构造评分请求
      const backtestStore = await import('@/store/modules/quant-backtest').then((m) =>
        m.useQuantBacktestStore()
      )
      const lastResult = backtestStore.sortedBacktestHistory.find(
        (r) => r.id === item.latestBacktestId
      )
      const payload = lastResult ?? {}
      const res = await evaluateStrategy({ backtest_result: payload as Record<string, unknown> })
      const data = (res as Record<string, unknown>)?.data as Record<string, unknown> | undefined
      if (data) {
        const overallScore = typeof data.overallScore === 'number' ? data.overallScore : undefined
        const grade = typeof data.grade === 'string' ? data.grade : undefined
        // 回写到 store 中的策略
        const stored = researchStrategies.value.find((s) => s.id === item.id)
        if (stored) {
          if (overallScore !== undefined) stored.latestBacktestScore = Math.round(overallScore)
          if (grade) stored.scoreGrade = grade
        }
        ElMessage.success(`评分完成：${grade ?? '--'} 级 / ${overallScore?.toFixed(1) ?? '--'} 分`)
      }
    } catch (e) {
      ElMessage.error(e instanceof Error ? e.message : '评分请求失败')
    } finally {
      apiScoringLoading.value = null
    }
  }

  // ── 评分等级颜色 ─────────────────────────────────────────────────────
  const getScoreGradeColor = (grade?: string) => {
    switch (grade) {
      case 'A':
        return '#16a34a'
      case 'B':
        return '#2563eb'
      case 'C':
        return '#d97706'
      case 'D':
        return '#ea580c'
      case 'E':
        return '#dc2626'
      default:
        return '#94a3b8'
    }
  }

  const getScoreGradeBg = (grade?: string) => {
    switch (grade) {
      case 'A':
        return 'rgba(22,163,74,0.12)'
      case 'B':
        return 'rgba(37,99,235,0.12)'
      case 'C':
        return 'rgba(217,119,6,0.12)'
      case 'D':
        return 'rgba(234,88,12,0.12)'
      case 'E':
        return 'rgba(220,38,38,0.12)'
      default:
        return 'rgba(148,163,184,0.12)'
    }
  }

  // ── 批量操作 ─────────────────────────────────────────────────────────────
  const batchDelete = async () => {
    const count = selectedStrategies.value.length
    if (!count) return
    try {
      await ElMessageBox.confirm(
        `确认删除选中的 ${count} 个策略？此操作不可撤销。`,
        '批量删除确认',
        {
          confirmButtonText: '确认删除',
          cancelButtonText: '取消',
          type: 'warning',
          confirmButtonClass: 'el-button--danger'
        }
      )
    } catch (error: unknown) {
      console.error('[useStrategyLibrary->count] error:', error)
      return
    }
    for (const id of selectedStrategies.value) strategyStore.deleteResearchStrategy(id)
    selectedStrategies.value = []
    ElMessage.success(`已删除 ${count} 个策略`)
  }

  return {
    // state
    libraryKeyword,
    librarySource,
    libraryCategory,
    allLibraryCategories,
    mergedLibraryItems,
    filteredStrategies,
    engineLibraryList,
    selectedId,
    selectedStrategies,
    engineSelectedId,
    showArchived,
    codePreviewLoading,
    apiScoringLoading,
    mode,
    // methods
    loadEngineLibrary,
    getDisplayCategory,
    getDisplaySourceLabel,
    getDisplayAssetType,
    getDisplayUpdatedAt,
    getDisplayVersion,
    getDisplayParamCount,
    getStrategyEvaluationTone,
    getScoreGradeColor,
    getScoreGradeBg,
    fetchApiScore,
    handleSelectStrategy,
    loadEngineToEditor,
    goBacktestWithEngine,
    selectForBacktest,
    removeStrategy,
    duplicateStrategy,
    removeEngineStrategy,
    duplicateEngineStrategy,
    previewStrategyCode,
    previewEngineCode,
    batchDelete,
    // store ref
    researchStrategies
  }
}
