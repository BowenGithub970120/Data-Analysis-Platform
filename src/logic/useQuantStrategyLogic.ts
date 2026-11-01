/**
 * 量化策略逻辑 Composable
 *
 * 提供策略列表、选中策略、CRUD、生命周期、归档、版本等管理逻辑（不含 Pinia 持久化）
 * 由 useQuantStrategyStore 引用作为 thin wrapper
 *
 * @module logic/useQuantStrategyLogic
 */
import { computed, ref } from 'vue'
import { backtraderApi } from '@/api/quant/backtrader'
import {
  defaultResearchStrategies,
  normalizeStrategyParamFields,
  type ResearchStrategy,
  type StrategyParameterField
} from '@/strategies'
import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
import {
  sanitizeResearchStrategies,
  normalizeResearchStrategy,
  normalizeLibraryStrategyToResearchStrategy,
  defaultStrategyMap,
  normalizeStrategyParams,
  dedupeResearchStrategies
} from '@/utils/quant/strategy-normalization'

// ── 常量映射 ──────────────────────────────────────────────────────────────────

const assetTypeMap = {
  股票: 'stock',
  期货: 'futures',
  期权: 'options'
} as const

// ── 状态 ──────────────────────────────────────────────────────────────────────

export const researchStrategies = ref<ResearchStrategy[]>(
  sanitizeResearchStrategies(defaultResearchStrategies)
)
// 预置策略已下线，初始无选中；列表加载后由首项兜底
export const selectedResearchStrategyId = ref('')

// ── 计算属性 ──────────────────────────────────────────────────────────────────

export const selectedResearchStrategy = computed(() => {
  return (
    researchStrategies.value.find((item) => item.id === selectedResearchStrategyId.value) ??
    researchStrategies.value[0] ??
    null
  )
})

// ── 生命周期 ──────────────────────────────────────────────────────────────────

/**
 * 更新策略生命周期状态
 */
export const updateStrategyLifecycle = (
  strategyId: string,
  updates: Partial<
    Pick<
      ResearchStrategy,
      | 'status'
      | 'latestBacktestId'
      | 'latestBacktestScore'
      | 'latestEvaluation'
      | 'passReason'
      | 'failReason'
    >
  >
) => {
  const normalizedList = sanitizeResearchStrategies(researchStrategies.value)
  const index = normalizedList.findIndex((item) => item.id === strategyId)
  if (index === -1) return
  normalizedList[index] = {
    ...normalizedList[index],
    ...updates,
    updatedAt: new Date().toISOString().slice(0, 10)
  }
  researchStrategies.value = normalizedList
}

/**
 * 将因子挂载到策略的 factorResearchLinks（供因子 Store 通过 EventBus 触发）
 */
export const linkFactorToStrategy = (payload: {
  factorId: string
  factorName: string
  strategyId: string
  researchNote?: string
  createdAt: string
}) => {
  const normalizedList = sanitizeResearchStrategies(researchStrategies.value)
  const index = normalizedList.findIndex((item) => item.id === payload.strategyId)
  if (index === -1) return

  const strategy = normalizedList[index]
  const links = Array.isArray(strategy.factorResearchLinks)
    ? [...(strategy.factorResearchLinks ?? [])]
    : []
  links.unshift({
    factorId: payload.factorId,
    factorName: payload.factorName,
    note: payload.researchNote,
    createdAt: payload.createdAt
  })

  normalizedList[index] = {
    ...strategy,
    factorResearchLinks: links,
    updatedAt: new Date().toISOString().slice(0, 10)
  }
  researchStrategies.value = normalizedList
}

/**
 * 归档策略
 */
export const archiveStrategy = (strategyId: string, reason?: string) => {
  const normalizedList = sanitizeResearchStrategies(researchStrategies.value)
  const index = normalizedList.findIndex((item) => item.id === strategyId)
  if (index === -1) return
  normalizedList[index] = {
    ...normalizedList[index],
    isArchived: true,
    archivedAt: new Date().toISOString(),
    archivedReason: reason,
    updatedAt: new Date().toISOString().slice(0, 10)
  }
  researchStrategies.value = normalizedList
}

/**
 * 取消归档策略
 */
export const unarchiveStrategy = (strategyId: string) => {
  const normalizedList = sanitizeResearchStrategies(researchStrategies.value)
  const index = normalizedList.findIndex((item) => item.id === strategyId)
  if (index === -1) return
  normalizedList[index] = {
    ...normalizedList[index],
    isArchived: false,
    archivedAt: undefined,
    archivedReason: undefined,
    updatedAt: new Date().toISOString().slice(0, 10)
  }
  researchStrategies.value = normalizedList
}

// ── 选中 ─────────────────────────────────────────────────────────────────────

/**
 * 设置当前选中的研究策略
 *
 * 注意：只更新 selectedResearchStrategyId，不做 fallback 切换。
 * 若传入 id 在列表中不存在（如 bridge- 临时草稿），仍以该 id 为准，
 * 由 index.vue 的 watch 决定如何处理。
 */
export const setSelectedResearchStrategy = (id: string) => {
  const normalized = sanitizeResearchStrategies(researchStrategies.value)
  researchStrategies.value = normalized
  // 精确设置：不做 fallback，让调用方控制最终 id
  selectedResearchStrategyId.value = id

  const strategy = normalized.find((item) => item.id === id)
  const dsStore = useQuantDataSourceStore()
  if (strategy) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    dsStore.setActiveAsset(assetTypeMap[strategy.assetType] as any)
  }
}

// ── CRUD ──────────────────────────────────────────────────────────────────────

/**
 * 保存研究策略
 */
export const saveResearchStrategy = (strategy: ResearchStrategy) => {
  const normalizedList = sanitizeResearchStrategies(researchStrategies.value)
  const index = normalizedList.findIndex((item) => item.id === strategy.id)
  const normalizedParams = normalizeStrategyParamFields(normalizeStrategyParams(strategy.params))
  const readyForBacktest = Boolean(
    strategy.name?.trim() &&
    strategy.summary?.trim() &&
    strategy.code?.trim() &&
    normalizedParams.length > 0 &&
    normalizedParams.every(
      (param: StrategyParameterField) => param.key?.trim() && param.label?.trim()
    )
  )
  const existing = index >= 0 ? normalizedList[index] : null
  const payload = normalizeResearchStrategy({
    ...strategy,
    params: normalizedParams,
    versionHistory: Array.isArray(strategy.versionHistory)
      ? strategy.versionHistory
      : Array.isArray(existing?.versionHistory)
        ? existing.versionHistory
        : [],
    status: strategy.status || (readyForBacktest ? 'ready_for_backtest' : 'draft'),
    updatedAt: strategy.updatedAt || new Date().toISOString().slice(0, 10)
  })

  if (index >= 0) {
    normalizedList[index] = payload
  } else {
    normalizedList.unshift(payload)
  }

  researchStrategies.value = normalizedList
  selectedResearchStrategyId.value = payload.id

  const dsStore = useQuantDataSourceStore()
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  dsStore.setActiveAsset(assetTypeMap[payload.assetType] as any)
  return payload.id
}

/**
 * 删除研究策略
 */
export const deleteResearchStrategy = (id: string) => {
  researchStrategies.value = sanitizeResearchStrategies(
    researchStrategies.value.filter((item) => item.id !== id)
  )
  if (selectedResearchStrategyId.value === id) {
    selectedResearchStrategyId.value = researchStrategies.value[0]?.id || ''
  }
}

/**
 * 删除策略版本
 */
export const deleteStrategyVersion = (strategyId: string, version: string) => {
  const normalizedList = sanitizeResearchStrategies(researchStrategies.value)
  const index = normalizedList.findIndex((item) => item.id === strategyId)
  if (index === -1) return
  const history = Array.isArray(normalizedList[index].versionHistory)
    ? normalizedList[index].versionHistory
    : []
  normalizedList[index] = {
    ...normalizedList[index],
    versionHistory: history.filter((item) => item.version !== version),
    updatedAt: new Date().toISOString().slice(0, 10)
  }
  researchStrategies.value = normalizedList
}

// ── 库同步 ────────────────────────────────────────────────────────────────────

/**
 * 同步策略库
 */
export const syncLibraryStrategies = async () => {
  try {
    const libraryStrategies = await backtraderApi.getLibraryStrategies()
    if (!Array.isArray(libraryStrategies) || !libraryStrategies.length) return

    const normalizedDefaults = defaultResearchStrategies.map(normalizeResearchStrategy)
    const libraryMapped = libraryStrategies.map(normalizeLibraryStrategyToResearchStrategy)
    const customStrategies = sanitizeResearchStrategies(researchStrategies.value).filter(
      (strategy) => {
        const id = String(strategy.id || '')
        return (
          strategy.source !== 'library' &&
          !defaultStrategyMap.has(strategy.id) &&
          !id.startsWith('bridge-')
        )
      }
    )

    researchStrategies.value = dedupeResearchStrategies([
      ...normalizedDefaults,
      ...libraryMapped,
      ...customStrategies
    ])

    if (!researchStrategies.value.some((item) => item.id === selectedResearchStrategyId.value)) {
      selectedResearchStrategyId.value = researchStrategies.value[0]?.id || ''
    }
  } catch (error) {
    console.warn('同步策略库失败', error)
  }
}

// ── 初始化 ────────────────────────────────────────────────────────────────────

researchStrategies.value = sanitizeResearchStrategies(researchStrategies.value)
void syncLibraryStrategies()

// ── 归一化函数重导出（供 store thin wrapper 使用）──────────────────────────────
export {
  sanitizeResearchStrategies,
  normalizeResearchStrategy,
  normalizeLibraryStrategyToResearchStrategy
} from '@/utils/quant/strategy-normalization'
export { dedupeResearchStrategies } from '@/utils/quant/strategy-normalization'
