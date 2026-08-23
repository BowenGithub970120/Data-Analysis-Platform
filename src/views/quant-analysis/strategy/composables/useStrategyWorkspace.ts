/**
 * useStrategyWorkspace.ts
 * 策略研究工作区状态管理
 * 管理统计、筛选器、选中策略等响应式状态
 */
import { computed, reactive, ref } from 'vue'
import { useQuantStrategyStore } from '@/store/modules/quant-strategy'
import type { ResearchStrategy } from '@/strategies'

export interface UseStrategyWorkspaceOptions {
  /** 回测参数（从 useBacktestParamsDrawer 传入） */
  btParams: { startDate: string; endDate: string; period: string }
  /** 策略版本历史数量（用于 Badge 显示） */
  versionCount?: number
}

export function useStrategyWorkspace(_options: UseStrategyWorkspaceOptions) {
  const strategyStore = useQuantStrategyStore()

  // ─── Store Refs ──────────────────────────────────────────────
  const researchStrategies = computed(() => strategyStore.researchStrategies ?? [])
  const selectedResearchStrategy = computed(() => strategyStore.selectedResearchStrategy ?? null)
  const selectedId = ref(strategyStore.selectedResearchStrategyId)

  // ─── Statistics ──────────────────────────────────────────────
  const engineLibraryTotal = ref(0) // 由父组件注入

  const mineStrategyTotal = computed(
    () => researchStrategies.value.filter((s) => s.source !== 'library' && !s.isArchived).length
  )
  const libraryTotal = computed(() => mineStrategyTotal.value + engineLibraryTotal.value)

  const selectedStrategy = computed(() => selectedResearchStrategy.value)

  const selectedStrategyScore = computed(() => {
    const s = selectedStrategy.value
    if (!s?.latestBacktestScore && s?.latestBacktestScore !== 0) return '待评估'
    return `${s.latestBacktestScore} 分`
  })

  const selectedStrategyConclusion = computed(() => {
    const s = selectedStrategy.value
    if (s?.latestEvaluation === 'pass') return '最近一次回测已通过门槛'
    if (s?.latestEvaluation === 'fail') return '最近一次回测未通过门槛'
    if (s?.latestEvaluation === 'warning') return '最近一次回测结果待进一步确认'
    if (s?.status === 'backtesting') return '策略正在回测中'
    return '尚无最近回测结论'
  })

  const selectedStrategyReason = computed(
    () =>
      selectedStrategy.value?.passReason ||
      selectedStrategy.value?.failReason ||
      '完成回测后将自动生成通过/失败原因'
  )

  const selectedStrategyFactorSummary = computed(() => {
    const links = selectedStrategy.value?.factorResearchLinks || []
    if (!links.length) return '暂无因子研究反哺记录'
    return links
      .slice(0, 2)
      .map((item) => item.factorName)
      .join(' / ')
  })

  // ─── Draft State ─────────────────────────────────────────────
  const draft = reactive<ResearchStrategy>({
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
      draft.advancedConfig || {
        useMultiTimeframe: false,
        referencePeriod: '1d'
      },
    set: (value) => {
      draft.advancedConfig = {
        useMultiTimeframe: !!value.useMultiTimeframe,
        referencePeriod: value.referencePeriod || '1d'
      }
    }
  })

  // ─── Filter State ────────────────────────────────────────────
  const categories = ['趋势', '均值回归', '动量', '套利', '波动率', '做市', '高频']
  const keyword = ref('')
  const filterCategory = ref('')
  const showArchived = ref(false)

  const filteredStrategies = computed(() => {
    let list = researchStrategies.value.filter((s) => s.source !== 'library')
    if (!showArchived.value) {
      list = list.filter((s) => !s.isArchived)
    }
    if (keyword.value) {
      const kw = keyword.value.toLowerCase()
      list = list.filter(
        (s) =>
          s.name.toLowerCase().includes(kw) ||
          s.category.toLowerCase().includes(kw) ||
          (s.tags || []).some((tag) => tag.toLowerCase().includes(kw))
      )
    }
    if (filterCategory.value) {
      list = list.filter((s) => s.category === filterCategory.value)
    }
    return list
  })

  // ─── UI State ────────────────────────────────────────────────
  const libraryDrawerVisible = ref(false)
  const paramsCollapsed = ref(false)

  // ─── Computed ────────────────────────────────────────────────
  const strategyVersionHistory = computed(() => {
    // 从 draft.versionHistory 提取，或返回空数组
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    return (draft as any).versionHistory || []
  })

  const versionCount = computed(() => strategyVersionHistory.value.length)

  return {
    // Store refs
    researchStrategies,
    selectedResearchStrategy,
    selectedStrategy,
    selectedId,
    // Stats
    mineStrategyTotal,
    engineLibraryTotal,
    libraryTotal,
    selectedStrategyScore,
    selectedStrategyConclusion,
    selectedStrategyReason,
    selectedStrategyFactorSummary,
    // Draft
    draft,
    draftTags,
    draftAdvancedConfig,
    // Filters
    categories,
    keyword,
    filterCategory,
    showArchived,
    filteredStrategies,
    // UI State
    libraryDrawerVisible,
    paramsCollapsed,
    // Version History
    strategyVersionHistory,
    versionCount
  }
}
