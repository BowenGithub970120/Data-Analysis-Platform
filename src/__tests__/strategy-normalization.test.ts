import { describe, it, expect, vi, beforeEach } from 'vitest'
import type { ResearchStrategy, StrategyParameterField } from '@/strategies/types'

// ─── hoisted mocks ──────────────────────────────────────────────────────────
const { mockNormalizeStrategyParamFields, mockDefaultStrategies } = vi.hoisted(() => ({
  mockNormalizeStrategyParamFields: vi.fn(),
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
  mockDefaultStrategies: [] as any[]
}))

vi.mock('@/strategies', () => ({
  defaultResearchStrategies: mockDefaultStrategies,
  normalizeStrategyParamFields: mockNormalizeStrategyParamFields
  // re-export types (erased at runtime)
}))

// ─── imports under test ─────────────────────────────────────────────────────
import {
  normalizeRuntimeType,
  normalizeAssetScope,
  normalizeStrategyParams,
  normalizeResearchStrategy,
  dedupeResearchStrategies,
  sanitizeResearchStrategies,
  normalizeResearchStrategyList,
  normalizeLibraryStrategyToResearchStrategy,
  defaultStrategyMap
} from '@/utils/quant/strategy-normalization'

import type { LibraryStrategy } from '@/api/quant/backtrader'

// ─── helpers ────────────────────────────────────────────────────────────────
const makeStrategy = (overrides: Partial<ResearchStrategy> = {}): ResearchStrategy => ({
  id: 'test-1',
  name: 'Test Strategy',
  category: '趋势',
  assetType: '期货',
  version: 'v1.0.0',
  summary: 'test',
  params: [],
  code: 'print("hi")',
  updatedAt: '2026-01-01',
  ...overrides
})

// ─── normalizeRuntimeType ───────────────────────────────────────────────────
describe('normalizeRuntimeType', () => {
  it('should return valid runtime types as-is', () => {
    expect(normalizeRuntimeType('signal_adapter')).toBe('signal_adapter')
    expect(normalizeRuntimeType('demo_strategy')).toBe('demo_strategy')
    expect(normalizeRuntimeType('single_feed_multi_period')).toBe('single_feed_multi_period')
  })

  it('should default to "standard" for unknown values', () => {
    expect(normalizeRuntimeType('unknown')).toBe('standard')
    expect(normalizeRuntimeType('')).toBe('standard')
    expect(normalizeRuntimeType(null)).toBe('standard')
    expect(normalizeRuntimeType(undefined)).toBe('standard')
  })
})

// ─── normalizeAssetScope ────────────────────────────────────────────────────
describe('normalizeAssetScope', () => {
  it('should return valid scopes as-is', () => {
    expect(normalizeAssetScope('stock')).toBe('stock')
    expect(normalizeAssetScope('bond')).toBe('bond')
    expect(normalizeAssetScope('futures')).toBe('futures')
    expect(normalizeAssetScope('crypto')).toBe('crypto')
  })

  it('should default to "general" for unknown values', () => {
    expect(normalizeAssetScope('options')).toBe('general')
    expect(normalizeAssetScope('')).toBe('general')
    expect(normalizeAssetScope(null)).toBe('general')
  })
})

// ─── normalizeStrategyParams ────────────────────────────────────────────────
describe('normalizeStrategyParams', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should normalize array of params via normalizeStrategyParamFields', () => {
    const normalized: StrategyParameterField[] = [
      { key: 'p1', label: 'P1', type: 'number', defaultValue: 1 }
    ]
    mockNormalizeStrategyParamFields.mockReturnValue(normalized)

    const result = normalizeStrategyParams([
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      { key: 'p1', label: 'P1', type: 'number', defaultValue: 1 } as any
    ])
    expect(mockNormalizeStrategyParamFields).toHaveBeenCalled()
    expect(result).toBe(normalized)
  })

  it('should parse JSON string of params', () => {
    const parsed: StrategyParameterField[] = [
      { key: 'x', label: 'X', type: 'text', defaultValue: '' }
    ]
    mockNormalizeStrategyParamFields.mockReturnValue(parsed)

    const json = JSON.stringify([{ key: 'x', label: 'X', type: 'text', defaultValue: '' }])
    const result = normalizeStrategyParams(json)
    expect(mockNormalizeStrategyParamFields).toHaveBeenCalled()
    expect(result).toEqual(parsed)
  })

  it('should return empty array for invalid JSON string', () => {
    mockNormalizeStrategyParamFields.mockReturnValue([])
    const result = normalizeStrategyParams('not json')
    expect(result).toEqual([])
  })

  it('should return empty array for non-array, non-string input', () => {
    expect(normalizeStrategyParams(null)).toEqual([])
    expect(normalizeStrategyParams(undefined)).toEqual([])
    expect(normalizeStrategyParams(42)).toEqual([])
    expect(normalizeStrategyParams({})).toEqual([])
  })

  it('should return empty array for JSON that parses to non-array', () => {
    mockNormalizeStrategyParamFields.mockReturnValue([])
    const result = normalizeStrategyParams('42')
    expect(result).toEqual([])
  })
})

// ─── normalizeResearchStrategy ─────────────────────────────────────────────
describe('normalizeResearchStrategy', () => {
  it('should fill defaults for a minimal strategy', () => {
    const s = normalizeResearchStrategy(
      makeStrategy({
        requiresSpecialData: undefined,
        source: undefined,
        sourceLabel: undefined,
        originStrategyId: undefined,
        originLibraryId: undefined,
        readme: undefined,
        status: undefined,
        templateSource: undefined,
        latestBacktestId: undefined,
        latestBacktestScore: undefined,
        latestEvaluation: undefined,
        passReason: undefined,
        failReason: undefined,
        factorResearchLinks: undefined,
        versionHistory: undefined
      })
    )

    expect(s.requiresSpecialData).toBe(false)
    expect(s.source).toBe('research')
    expect(s.sourceLabel).toBe('我的策略')
    expect(s.originStrategyId).toBe('test-1')
    expect(s.readme).toBe('')
    // 2026-11-02：状态不再由「有无代码」推断，统一走后端 9 态词汇
    expect(s.status).toBe('draft')
    expect(s.factorResearchLinks).toEqual([])
    expect(s.versionHistory).toEqual([])
  })

  it('should mark status "draft" when code is empty', () => {
    const s = normalizeResearchStrategy(makeStrategy({ code: '' }))
    expect(s.status).toBe('draft')
  })

  it('should preserve explicitly-set fields', () => {
    const s = normalizeResearchStrategy(
      makeStrategy({
        source: 'library',
        sourceLabel: '策略库',
        status: 'pass',
        readme: 'README'
      })
    )
    expect(s.source).toBe('library')
    expect(s.sourceLabel).toBe('策略库')
    expect(s.status).toBe('pass')
    expect(s.readme).toBe('README')
  })

  it('should handle source="library" → sourceLabel default', () => {
    const s = normalizeResearchStrategy(makeStrategy({ source: 'library', sourceLabel: undefined }))
    expect(s.sourceLabel).toBe('策略库')
  })

  it('should preserve factorResearchLinks as array', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const links: any = [{ name: 'test', url: 'http://example.com' }]
    const s = normalizeResearchStrategy(makeStrategy({ factorResearchLinks: links }))
    expect(s.factorResearchLinks).toEqual(links)
  })

  it('should preserve versionHistory as array', () => {
    const history = [{ version: 'v1.0.0', date: '2026-01-01' }]
    const s = normalizeResearchStrategy(makeStrategy({ versionHistory: history }))
    expect(s.versionHistory).toEqual(history)
  })
})

// ─── dedupeResearchStrategies ──────────────────────────────────────────────
describe('dedupeResearchStrategies', () => {
  it('should return empty array for empty input', () => {
    expect(dedupeResearchStrategies([])).toEqual([])
  })

  it('should dedupe by id, keeping the one with later updatedAt', () => {
    const s1 = makeStrategy({ id: 'dup', updatedAt: '2026-01-01' })
    const s2 = makeStrategy({ id: 'dup', updatedAt: '2026-06-01' })
    const result = dedupeResearchStrategies([s1, s2])
    expect(result).toHaveLength(1)
    expect(result[0].updatedAt).toBe('2026-06-01')
  })

  it('should keep s1 when s1.updatedAt > s2.updatedAt', () => {
    const s1 = makeStrategy({ id: 'dup', updatedAt: '2026-12-01' })
    const s2 = makeStrategy({ id: 'dup', updatedAt: '2026-01-01' })
    const result = dedupeResearchStrategies([s1, s2])
    expect(result).toHaveLength(1)
    expect(result[0].updatedAt).toBe('2026-12-01')
  })

  it('should normalize merged strategy with defaults', () => {
    // Seed defaultStrategyMap so mergeWithLatestDefaultStrategy takes the deep merge path
    defaultStrategyMap.set(
      'test-1',
      makeStrategy({
        id: 'test-1',
        name: 'Default Name',
        code: 'print("default")'
      })
    )
    const result = dedupeResearchStrategies([makeStrategy({ id: 'test-1', source: 'research' })])
    expect(result).toHaveLength(1)
    // name from default is preserved
    expect(result[0].name).toBe('Default Name')
    expect(result[0]).toHaveProperty('source', 'research')
    expect(result[0]).toHaveProperty('id', 'test-1')
    // cleanup
    defaultStrategyMap.delete('test-1')
  })
})

// ─── normalizeResearchStrategyList ─────────────────────────────────────────
describe('normalizeResearchStrategyList', () => {
  it('should return normalized list', () => {
    const result = normalizeResearchStrategyList([makeStrategy({ id: 'a' })])
    expect(result).toHaveLength(1)
    expect(result[0].id).toBe('a')
  })

  it('should return defaultResearchStrategies when input is empty', () => {
    // Mock defaultResearchStrategies
    mockDefaultStrategies.splice(
      0,
      mockDefaultStrategies.length,
      makeStrategy({ id: 'default-1' }),
      makeStrategy({ id: 'default-2' })
    )
    const result = normalizeResearchStrategyList([])
    expect(result.length).toBeGreaterThanOrEqual(2)
    expect(result[0].id).toBe('default-1')
  })
})

// ─── sanitizeResearchStrategies ────────────────────────────────────────────
describe('sanitizeResearchStrategies', () => {
  beforeEach(() => {
    mockDefaultStrategies.splice(
      0,
      mockDefaultStrategies.length,
      makeStrategy({ id: 'default-1', name: 'Default 1' })
    )
    mockNormalizeStrategyParamFields.mockImplementation((p: Record<string, unknown>) => p)
  })

  it('should exclude library-sourced strategies', () => {
    const libStrategy = makeStrategy({ id: 'lib-1', source: 'library' })
    const userStrategy = makeStrategy({ id: 'user-1', source: 'research' })
    const result = sanitizeResearchStrategies([libStrategy, userStrategy])
    expect(result.every((s) => s.id !== 'lib-1')).toBe(true)
  })

  it('should always include normalizedDefaults alongside userDefined', () => {
    const user = makeStrategy({ id: 'user-1' })
    const result = sanitizeResearchStrategies([user])
    const ids = result.map((s) => s.id)
    expect(ids).toContain('default-1')
    expect(ids).toContain('user-1')
  })

  it('should exclude bridge-prefixed ids', () => {
    const bridge = makeStrategy({ id: 'bridge-xyz' })
    const user = makeStrategy({ id: 'user-1' })
    const result = sanitizeResearchStrategies([bridge, user])
    expect(result.every((s) => !s.id.startsWith('bridge-'))).toBe(true)
  })

  it('should handle strategy with falsy id in userDefined filter', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const falsyId = makeStrategy({ id: '' as any })
    const result = sanitizeResearchStrategies([falsyId])
    // strategy with empty id is included (String('' || '') = '')
    expect(result).toBeDefined()
  })
})

// ─── normalizeLibraryStrategyToResearchStrategy ────────────────────────────
describe('normalizeLibraryStrategyToResearchStrategy', () => {
  const makeLib = (overrides: Partial<LibraryStrategy> = {}): LibraryStrategy =>
    ({
      id: 'lib-1',
      name: 'Lib Strategy',
      category: '趋势',
      runtime_type: 'standard',
      asset_scope: 'futures',
      requires_special_data: false,
      description: 'desc',
      readme: 'readme',
      params: [{ name: 'p1', label: 'P1', type: 'number', default: 10, min: 0, max: 100 }],
      data_profile: 'ohlcv',
      required_columns: ['close', 'volume'],
      ...overrides
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    }) as any

  it('should normalize runtime_type', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(
      makeLib({ runtime_type: 'demo_strategy' })
    )
    expect(result.runtimeType).toBe('demo_strategy')
  })

  it('should normalize asset_scope', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(makeLib({ asset_scope: 'stock' }))
    expect(result.assetScope).toBe('stock')
    expect(result.assetType).toBe('股票')
  })

  it('should map bond asset_scope to stock assetType', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(makeLib({ asset_scope: 'bond' }))
    expect(result.assetType).toBe('股票')
  })

  it('should map crypto asset_scope to stock assetType', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(makeLib({ asset_scope: 'crypto' }))
    expect(result.assetType).toBe('股票')
  })

  it('should map options asset_scope to general', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      makeLib({ asset_scope: 'options' as any })
    )
    expect(result.assetScope).toBe('general')
  })

  it('should normalize params from LibraryStrategy format', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(makeLib())
    expect(result.params).toBeInstanceOf(Array)
    expect(result.params[0]).toHaveProperty('key', 'p1')
    expect(result.params[0]).toHaveProperty('label', 'P1')
    expect(result.params[0]).toHaveProperty('type', 'number')
    expect(result.params[0]).toHaveProperty('defaultValue', 10)
    expect(result.params[0]).toHaveProperty('min', 0)
    expect(result.params[0]).toHaveProperty('max', 100)
  })

  it('should normalize boolean param type', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(
      makeLib({
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        params: [{ name: 'flag', label: 'Flag', type: 'boolean' as any, default: true as any }]
      })
    )
    expect(result.params[0].type).toBe('boolean')
  })

  it('should normalize select param type', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(
      makeLib({
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        params: [{ name: 'choice', label: 'Choice', type: 'select' as any, default: 'a' as any }]
      })
    )
    expect(result.params[0].type).toBe('select')
  })

  it('should default unknown param type to text', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(
      makeLib({
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        params: [{ name: 'x', label: 'X', type: 'custom' as any, default: '' as any }]
      })
    )
    expect(result.params[0].type).toBe('text')
  })

  it('should handle non-array params gracefully', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const result = normalizeLibraryStrategyToResearchStrategy(makeLib({ params: null as any }))
    expect(result.params).toBeInstanceOf(Array)
    expect(result.params).toEqual([])
  })

  it('should handle falsy asset_scope defaulting to empty string', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(makeLib({ asset_scope: undefined }))
    expect(result.assetScope).toBe('general')
  })

  it('should use param name as label when label is missing', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(
      makeLib({
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        params: [{ name: 'myParam', label: undefined as any, type: 'text', default: '' as any }]
      })
    )
    expect(result.params[0].key).toBe('myParam')
    expect(result.params[0].label).toBe('myParam')
  })

  it('should set source to "library" and status to draft', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(makeLib())
    expect(result.source).toBe('library')
    expect(result.sourceLabel).toBe('策略库')
    // 2026-11-02：状态统一到后端 9 态，库策略尚未回测 → draft
    expect(result.status).toBe('draft')
  })

  it('should set templateSource to backtrader-library', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(makeLib())
    expect(result.templateSource).toBe('backtrader-library')
  })

  it('should use category+assetScope+runtimeType as tags', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(
      makeLib({
        category: '动量',
        runtime_type: 'signal_adapter'
      })
    )
    expect(result.tags).toContain('动量')
    expect(result.tags).toContain('futures')
    expect(result.tags).toContain('signal_adapter')
  })

  it('should default category to 其他 when missing', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const result = normalizeLibraryStrategyToResearchStrategy(makeLib({ category: '' as any }))
    expect(result.category).toBe('其他')
  })

  it('should default data_profile to ohlcv when missing', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      makeLib({ data_profile: undefined as any })
    )
    expect(result.dataProfile).toBe('ohlcv')
  })

  it('should default required_columns to empty array when not an array', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      makeLib({ required_columns: null as any })
    )
    expect(result.requiredColumns).toEqual([])
  })

  it('should fall back to readme when description is missing', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(makeLib({ description: '' }))
    expect(result.summary).toBe('readme')
  })

  it('should default summary to empty when both description and readme are missing', () => {
    const result = normalizeLibraryStrategyToResearchStrategy(
      makeLib({ description: '', readme: '' })
    )
    expect(result.summary).toBe('')
  })
})
