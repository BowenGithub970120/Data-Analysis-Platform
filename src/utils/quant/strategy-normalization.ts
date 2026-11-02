/**
 * 策略数据归一化纯函数
 *
 * 提供 ResearchStrategy / LibraryStrategy 的数据归一化、清洗、去重逻辑
 * 这些函数均为纯函数，无响应式状态依赖，可独立复用
 *
 * @module utils/quant/strategyNormalization
 */
import {
  defaultResearchStrategies,
  normalizeStrategyParamFields,
  type ResearchStrategy,
  type StrategyParameterField,
  type StrategyAssetType,
  type StrategyRuntimeType,
  type StrategyAssetScope
} from '@/strategies'
import { normalizeStrategyStatus } from '@/strategies/lifecycle'
import type { LibraryStrategy } from '@/api/quant/backtrader'
import { logger } from '@/utils/logger'

// ── 常量映射 ──────────────────────────────────────────────────────────────────

const _assetTypeScopeMap: Record<StrategyAssetType, StrategyAssetScope> = {
  股票: 'stock',
  期货: 'futures',
  期权: 'general'
}

const assetScopeToStrategyAssetTypeMap: Record<StrategyAssetScope, StrategyAssetType> = {
  general: '期权',
  stock: '股票',
  bond: '股票',
  futures: '期货',
  crypto: '股票'
}

// ── 归一化工具 ────────────────────────────────────────────────────────────────

export const normalizeRuntimeType = (value: unknown): StrategyRuntimeType => {
  if (
    value === 'signal_adapter' ||
    value === 'demo_strategy' ||
    value === 'single_feed_multi_period'
  ) {
    return value
  }
  return 'standard'
}

export const normalizeAssetScope = (value: unknown): StrategyAssetScope => {
  if (value === 'stock' || value === 'bond' || value === 'futures' || value === 'crypto') {
    return value
  }
  return 'general'
}

export const normalizeStrategyParams = (params: unknown): StrategyParameterField[] => {
  const normalized = Array.isArray(params)
    ? (params as StrategyParameterField[])
    : typeof params === 'string'
      ? (() => {
          try {
            const parsed = JSON.parse(params)
            return Array.isArray(parsed) ? (parsed as StrategyParameterField[]) : []
          } catch (error: unknown) {
            logger.error('[strategyNormalization->parsed] error:', error)
            return []
          }
        })()
      : []

  return normalizeStrategyParamFields(normalized)
}

// ── 默认策略映射 ─────────────────────────────────────────────────────────────

const defaultStrategyMap = new Map(
  defaultResearchStrategies.map((strategy) => [strategy.id, strategy])
)

export { defaultStrategyMap }

// ── 单条归一化 ────────────────────────────────────────────────────────────────

export const normalizeResearchStrategy = (strategy: ResearchStrategy): ResearchStrategy => ({
  ...strategy,
  params: normalizeStrategyParams(strategy.params),
  runtimeType: normalizeRuntimeType(strategy.runtimeType),
  assetScope: normalizeAssetScope(strategy.assetScope),
  requiresSpecialData: !!strategy.requiresSpecialData,
  source: strategy.source || 'research',
  sourceLabel: strategy.sourceLabel || (strategy.source === 'library' ? '策略库' : '我的策略'),
  originStrategyId: strategy.originStrategyId || strategy.id,
  originLibraryId: strategy.originLibraryId,
  readme: strategy.readme || '',
  // ⚠️ 2026-11-02：状态统一走后端 9 态词汇（见 strategies/lifecycle.ts）。
  // 原先此处推断出 `ready_for_backtest`（前端自造词，后端状态机无此状态），
  // 且 `toResearchStatus` 把 `archived` 抹成 `draft`（丢归档语义）→ 一并修正。
  status: normalizeStrategyStatus(strategy.status),
  templateSource: strategy.templateSource,
  latestBacktestId: strategy.latestBacktestId,
  latestBacktestScore: strategy.latestBacktestScore,
  latestEvaluation: strategy.latestEvaluation,
  passReason: strategy.passReason,
  failReason: strategy.failReason,
  factorResearchLinks: Array.isArray(strategy.factorResearchLinks)
    ? strategy.factorResearchLinks
    : [],
  versionHistory: Array.isArray(strategy.versionHistory) ? strategy.versionHistory : []
})

const mergeWithLatestDefaultStrategy = (strategy: ResearchStrategy): ResearchStrategy => {
  const defaultStrategy = defaultStrategyMap.get(strategy.id)
  if (!defaultStrategy) {
    return normalizeResearchStrategy(strategy)
  }

  return normalizeResearchStrategy({
    ...defaultStrategy,
    ...strategy,
    name: defaultStrategy.name,
    category: defaultStrategy.category,
    assetType: defaultStrategy.assetType,
    version: defaultStrategy.version,
    summary: defaultStrategy.summary,
    code: defaultStrategy.code,
    params: defaultStrategy.params,
    tags: defaultStrategy.tags,
    note: defaultStrategy.note,
    advancedConfig: defaultStrategy.advancedConfig,
    templateSource: defaultStrategy.templateSource
  })
}

// ── 列表去重 ──────────────────────────────────────────────────────────────────

export const dedupeResearchStrategies = (strategies: ResearchStrategy[]): ResearchStrategy[] => {
  const deduped = new Map<string, ResearchStrategy>()

  for (const strategy of strategies) {
    const normalized = mergeWithLatestDefaultStrategy(strategy)
    const existing = deduped.get(normalized.id)

    if (!existing) {
      deduped.set(normalized.id, normalized)
      continue
    }

    // 优先保留有 code 的版本；若都有 code 则按 updatedAt 取较新的
    const existingHasCode = !!existing.code?.trim()
    const normalizedHasCode = !!normalized.code?.trim()
    let preferred: ResearchStrategy
    if (normalizedHasCode && !existingHasCode) {
      preferred = normalized
    } else if (!normalizedHasCode && existingHasCode) {
      preferred = existing
    } else {
      preferred = normalized.updatedAt >= existing.updatedAt ? normalized : existing
    }
    deduped.set(normalized.id, preferred)
  }

  return [...deduped.values()].map(normalizeResearchStrategy)
}

export const sanitizeResearchStrategies = (strategies: ResearchStrategy[]): ResearchStrategy[] => {
  const defaultIds = new Set(defaultResearchStrategies.map((strategy) => strategy.id))
  const normalizedDefaults = defaultResearchStrategies.map(normalizeResearchStrategy)
  const normalizedStrategies = normalizeResearchStrategyList(strategies)
  const userDefined = normalizedStrategies.filter((strategy) => {
    const id = String(strategy.id || '')
    return (
      strategy.source !== 'library' && !defaultIds.has(strategy.id) && !id.startsWith('bridge-')
    )
  })
  return dedupeResearchStrategies([...normalizedDefaults, ...userDefined])
}

export const normalizeResearchStrategyList = (
  strategies: ResearchStrategy[]
): ResearchStrategy[] => {
  const normalized = dedupeResearchStrategies(strategies)
  return normalized.length ? normalized : defaultResearchStrategies.map(normalizeResearchStrategy)
}

// ── 库策略转换 ────────────────────────────────────────────────────────────────

export const normalizeLibraryStrategyToResearchStrategy = (
  strategy: LibraryStrategy
): ResearchStrategy => {
  const runtimeType = normalizeRuntimeType(strategy.runtime_type)
  const rawAssetScope = String(strategy.asset_scope || '')
    .trim()
    .toLowerCase()
  const assetScope = normalizeAssetScope(rawAssetScope === 'options' ? 'general' : rawAssetScope)
  const params = normalizeStrategyParamFields(
    (Array.isArray(strategy.params) ? strategy.params : []).map(
      (param): StrategyParameterField => ({
        key: param.name,
        label: param.label || param.name,
        type:
          param.type === 'integer' ||
          param.type === 'number' ||
          param.type === 'boolean' ||
          param.type === 'select'
            ? param.type
            : 'text',
        defaultValue: param.default,
        min: param.min,
        max: param.max,
        description: undefined
      })
    )
  )

  return normalizeResearchStrategy({
    id: strategy.id,
    originStrategyId: strategy.id,
    originLibraryId: strategy.id,
    name: strategy.name,
    category: strategy.category || '其他',
    assetType: assetScopeToStrategyAssetTypeMap[assetScope],
    version: runtimeType === 'demo_strategy' ? 'library-demo' : 'library',
    summary: strategy.description || strategy.readme || '',
    params,
    code: '',
    updatedAt: new Date().toISOString().slice(0, 10),
    // 库策略尚未经用户回测，生命周期处于 draft（可发起回测）
    status: 'draft',
    templateSource: 'backtrader-library',
    runtimeType,
    assetScope,
    requiresSpecialData: !!strategy.requires_special_data,
    dataProfile: strategy.data_profile || 'ohlcv',
    requiredColumns: Array.isArray(strategy.required_columns) ? strategy.required_columns : [],
    source: 'library',
    sourceLabel: '策略库',
    readme: strategy.readme || '',
    note: strategy.description || strategy.readme || '',
    tags: [strategy.category, assetScope, runtimeType].filter(Boolean)
  })
}
