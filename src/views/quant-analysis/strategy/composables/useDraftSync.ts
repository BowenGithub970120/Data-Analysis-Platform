import { computed, type Ref } from 'vue'
import { ElMessage } from '@/utils/element'
import { safeRandomId } from '@/utils'
import { useQuantStrategyStore } from '@/store/modules/quant-strategy'
import type { StrategyLifecycleStatus } from '@/strategies'
import {
  type ResearchStrategy,
  type StrategyParameterField,
  normalizeStrategyParamFields,
  normalizeStrategyParamField
} from '@/strategies'
import {
  createParamField,
  createParamFieldFromCode,
  getCodeParamKeys,
  getCodeParamTuples
} from '../utils/strategyTransformers'

export const LOCAL_DRAFT_CACHE_KEY = 'quant_strategy_editor_draft_v1'
export const HAS_VISITED_BEFORE_KEY = 'quant_strategy_visited_v1'

export interface UseDraftSyncOptions {
  draft: ResearchStrategy
  draftTags: Ref<string[]>
  editorReady: Ref<boolean>
  updateEditor: (code: string) => void
  isHydratingDraft: Ref<boolean>
}

export function emptyDraft(): ResearchStrategy {
  return {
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
    status: 'draft' as StrategyLifecycleStatus,
    factorResearchLinks: [],
    advancedConfig: {
      useMultiTimeframe: false,
      referencePeriod: '1d'
    }
  }
}

export function isLocalOnlyStrategyId(strategyId?: string | null): boolean {
  if (!strategyId) return true
  const raw = String(strategyId)
  if (raw.startsWith('strategy_') || raw.startsWith('bridge-')) return true
  return !/^[0-9a-fA-F-]{32,36}$/.test(raw)
}

export function mergeParamsWithCode(
  params: StrategyParameterField[],
  code: string
): StrategyParameterField[] {
  const normalizedExisting = normalizeStrategyParamFields(
    params.map((param, index) => ({
      ...createParamField(),
      ...normalizeStrategyParamField(param, index),
      key: param.key?.trim() || `field_${index + 1}`,
      label: param.label?.trim() || param.key?.trim() || `字段 ${index + 1}`
    }))
  ) as StrategyParameterField[]

  const existingMap = new Map<string, StrategyParameterField>()
  normalizedExisting.forEach((param) => {
    if (param.key?.trim()) {
      existingMap.set(param.key.trim(), param)
    }
  })

  const tupleParams = getCodeParamTuples(code)
  const tupleParamMap = new Map(tupleParams.map((item) => [item.key, item.rawValue]))
  const codeKeys = getCodeParamKeys(code)

  if (!codeKeys.length) {
    return normalizedExisting
  }

  const merged: StrategyParameterField[] = []
  const usedKeys = new Set<string>()

  codeKeys.forEach((key, index) => {
    const existing = existingMap.get(key)
    if (existing) {
      merged.push({
        ...createParamField(),
        ...normalizeStrategyParamField(existing, index),
        key,
        label: existing.label?.trim() || key
      })
    } else {
      merged.push({
        ...createParamField(),
        ...createParamFieldFromCode(key, tupleParamMap.get(key), index),
        key,
        label: key
      })
    }
    usedKeys.add(key)
  })

  normalizedExisting.forEach((param, index) => {
    const normalized = normalizeStrategyParamField(param, index)
    const key = normalized.key?.trim()
    if (!key || usedKeys.has(key)) return
    merged.push({
      ...createParamField(),
      ...normalized,
      key,
      label: normalized.label?.trim() || key
    })
  })

  return normalizeStrategyParamFields(merged) as StrategyParameterField[]
}

export function useDraftSync(options: UseDraftSyncOptions) {
  const { draft, draftTags, updateEditor, isHydratingDraft } = options
  const strategyStore = useQuantStrategyStore()
  const _researchStrategies = computed(() => strategyStore.researchStrategies)

  function syncParamAutoKeys(): void {
    const hasExistingKeys = draft.params.some((param) => param.key?.trim())
    if (hasExistingKeys) {
      draft.params = draft.params.map((param, index) => ({
        ...param,
        key: param.key?.trim() || `field_${index + 1}`
      })) as StrategyParameterField[]
      return
    }

    const hasCode = !!draft.code.trim()
    if (hasCode) {
      syncParamKeysFromCode(false)
      return
    }
    draft.params = draft.params.map((param, index) => ({
      ...param,
      key: param.key?.trim() || `field_${index + 1}`
    })) as StrategyParameterField[]
  }

  function syncParamKeysFromCode(showSuccess = true): void {
    const code = draft.code || ''
    const codeKeys = getCodeParamKeys(code)

    if (!codeKeys.length) {
      if (showSuccess) {
        ElMessage.warning('未从策略代码中识别到 params 或 self.p.xxx，无法同步键名')
      }
      return
    }

    draft.params = mergeParamsWithCode(draft.params, code)
    if (showSuccess) {
      ElMessage.success(`已按策略代码同步 ${codeKeys.length} 个参数键名`)
    }
  }

  function syncSelectOptionsText(paramOptionsText: Ref<string[]>): void {
    paramOptionsText.value = draft.params.map((param) =>
      Array.isArray(param.options)
        ? param.options.map((option) => `${option.value ?? option.label ?? ''}`).join('\n')
        : ''
    )
  }

  function syncDraft(item: ResearchStrategy | null | undefined): void {
    const payload = item || emptyDraft()
    const payloadParams = Array.isArray(payload.params)
      ? payload.params
      : typeof payload.params === 'string'
        ? (() => {
            try {
              const parsed = JSON.parse(payload.params)
              return Array.isArray(parsed) ? parsed : []
            } catch (error: unknown) {
              console.error('[useDraftSync->parsed] error:', error)
              return []
            }
          })()
        : []

    draft.code = payload.code || ''
    draft.id = payload.id
    draft.name = payload.name
    draft.category = payload.category
    draft.assetType = payload.assetType
    draft.version = payload.version
    draft.summary = payload.summary
    draft.updatedAt = payload.updatedAt
    draft.status = payload.status || 'draft'
    draft.templateSource = payload.templateSource
    draft.latestBacktestId = payload.latestBacktestId
    draft.latestBacktestScore = payload.latestBacktestScore
    draft.latestEvaluation = payload.latestEvaluation
    draft.passReason = payload.passReason
    draft.failReason = payload.failReason
    draft.factorResearchLinks = Array.isArray(payload.factorResearchLinks)
      ? payload.factorResearchLinks
      : []
    draftTags.value = Array.isArray(payload.tags) ? [...payload.tags] : []
    draft.advancedConfig = {
      useMultiTimeframe: payload.advancedConfig?.useMultiTimeframe || false,
      referencePeriod: payload.advancedConfig?.referencePeriod || '1d'
    }

    const normalizedParams = normalizeStrategyParamFields(
      (payloadParams.length ? payloadParams : []).map((param, index) => ({
        ...createParamField(),
        ...normalizeStrategyParamField(param, index),
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        __uiId: (param as any).__uiId || `param-${safeRandomId('param')}-${index}`,
        options: Array.isArray(param.options) ? [...param.options] : undefined
      }))
    ) as StrategyParameterField[]

    draft.params = normalizedParams
    syncParamAutoKeys()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    syncSelectOptionsText({ value: [] } as any) // placeholder, will be set by caller
    updateEditor(draft.code)
  }

  function persistCurrentDraft(
    selectedId: Ref<string>,
    engineSelectedId: Ref<string | null>
  ): void {
    try {
      const payload = {
        selectedId: selectedId.value || '',
        engineSelectedId: engineSelectedId.value || '',
        draft: {
          ...draft,
          tags: [...draftTags.value]
        }
      }
      localStorage.setItem(LOCAL_DRAFT_CACHE_KEY, JSON.stringify(payload))
    } catch (error: unknown) {
      console.error('[useDraftSync->payload] error:', error)
      // ignore
    }
  }

  function hydratePersistedDraft(
    selectedId: Ref<string>,
    engineSelectedId: Ref<string | null>
  ): boolean {
    try {
      const raw = localStorage.getItem(LOCAL_DRAFT_CACHE_KEY)
      if (!raw) return false
      const parsed = JSON.parse(raw)
      if (parsed?.selectedId) {
        selectedId.value = parsed.selectedId
        strategyStore.setSelectedResearchStrategy(parsed.selectedId)
        return true
      }
      if (parsed?.draft) {
        isHydratingDraft.value = true
        engineSelectedId.value = parsed.engineSelectedId || null
        syncDraft(parsed.draft as ResearchStrategy)
        isHydratingDraft.value = false
        return true
      }
    } catch (error: unknown) {
      console.error('[useDraftSync->parsed] error:', error)
      // ignore corrupt cache
    }
    return false
  }

  return {
    emptyDraft,
    isLocalOnlyStrategyId,
    mergeParamsWithCode,
    syncParamAutoKeys,
    syncParamKeysFromCode,
    syncSelectOptionsText,
    syncDraft,
    persistCurrentDraft,
    hydratePersistedDraft,
    isHydratingDraft
  }
}
