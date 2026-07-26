/**
 * useEngineLibrary — 引擎策略库加载 & 操作
 *
 * 职责：
 *  - 加载后端引擎策略列表
 *  - 将引擎策略导入研究工作区（goBacktestWithEngine）
 *  - 构建引擎策略 ResearchStrategy 草稿（buildEngineDraft）
 *  - 复制 / 移除 / 预览 / 载入编辑器（来自引擎库的操作）
 */

import { ref } from 'vue'
import { ElMessage } from '@/utils/element'
import { backtraderApi, type LibraryStrategy } from '@/api/quant/backtrader'
import { strategyApi } from '@/api/quant/strategy'
import { type EngineStrategyMeta } from '@/constants/engine-strategies'
import {
  normalizeStrategyParamField,
  normalizeStrategyParamFields,
  type StrategyVersionRecord
} from '@/strategies'
import type { ResearchStrategy, StrategyParameterField } from '@/strategies'
import { humanizeParamLabel, createParamField } from '../utils/strategyTransformers'
import { getStrategyCategoryLabel as _getDisplayCategory } from '@/constants/strategy-categories'
import { emptyDraft } from './useDraftSync'

export interface UseEngineLibraryOptions {
  strategies: Readonly<Ref<ResearchStrategy[]>>
  store: {
    saveResearchStrategy: (s: ResearchStrategy) => void
    setSelectedResearchStrategy: (id: string) => void
  }
  selectedId: Ref<string>
  engineSelectedId: Ref<string | null>
  libraryDrawerVisible: Ref<boolean>
  loadStrategyIntoEditor: (item: ResearchStrategy) => void
  codePreviewVisible: Ref<boolean>
  codePreviewTitle: Ref<string>
  codePreviewContent: Ref<string>
  codePreviewLoading: Ref<string | null>
  crudRemoveStrategy: (id: string) => Promise<void>
}

import { type Ref } from 'vue'

// ── Display helpers ──────────────────────────────────────────────────────────

/** Display helpers 通用物品类型 */
type DisplayableItem = {
  category?: string
  sourceLabel?: string
  source?: string
  assetType?: string
  updatedAt?: string
  version?: string
  params?: unknown[]
}

export const getDisplayCategory = (item: DisplayableItem) => _getDisplayCategory(item?.category)
export const getDisplaySourceLabel = (item: DisplayableItem) =>
  item.sourceLabel || (item.source === 'library' ? '引擎策略' : '我的策略')
export const getDisplayAssetType = (item: DisplayableItem) => item.assetType || '股票'
export const getDisplayUpdatedAt = (item: DisplayableItem) =>
  item.updatedAt || new Date().toISOString().slice(0, 10)
export const getDisplayVersion = (item: DisplayableItem) => item.version || 'v1.0.0'
export const getDisplayParamCount = (item: DisplayableItem) =>
  Array.isArray(item?.params) ? item.params.length : 0

// ── Composable ───────────────────────────────────────────────────────────────

export function useEngineLibrary(opts: UseEngineLibraryOptions) {
  const {
    strategies,
    store,
    selectedId,
    engineSelectedId,
    libraryDrawerVisible,
    loadStrategyIntoEditor,
    codePreviewVisible,
    codePreviewTitle,
    codePreviewContent,
    codePreviewLoading,
    crudRemoveStrategy
  } = opts

  const engineLibraryList = ref<EngineStrategyMeta[]>([])

  // ── 加载引擎策略库 ─────────────────────────────────────────────────────────

  const loadEngineLibrary = async () => {
    try {
      const list = await backtraderApi.getLibraryStrategies()
      const engineItems = Array.isArray(list)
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

      // 补充统一策略注册表（含引擎策略 + 本地策略）
      const existingIds = new Set(engineItems.map((e) => e.id))
      try {
        const registry = await strategyApi.getStrategyRegistry()
        if (Array.isArray(registry)) {
          for (const item of registry) {
            if (!existingIds.has(item.id)) {
              engineItems.push({
                id: item.id,
                name: item.name,
                description: item.description || '',
                category: item.category || '趋势',
                params: [],
                requires_special_data: false,
                hasCode: Boolean(item.implemented)
              })
            }
          }
        }
      } catch {
        // 注册表端点不可用时不阻塞引擎策略加载
      }

      engineLibraryList.value = engineItems
    } catch (error) {
      engineLibraryList.value = []
      console.error('[useEngineLibrary] loadEngineLibrary error:', error)
    }
  }

  // ── 构建引擎策略草稿 ───────────────────────────────────────────────────────

  const buildEngineDraft = (item: EngineStrategyMeta, code = ''): ResearchStrategy => {
    const normalizedParams = normalizeStrategyParamFields(
      Array.isArray(item.params)
        ? item.params.map((param, index) => {
            const base = createParamField()
            return normalizeStrategyParamField(
              {
                ...base,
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
              } as StrategyParameterField,
              index
            )
          })
        : []
    ) as StrategyParameterField[]

    const existing = strategies.value.find(
      (strategy) => strategy.originLibraryId === item.id || strategy.id === item.id
    )
    const baseVersion = getDisplayVersion(item)
    const versionHistory: StrategyVersionRecord[] =
      Array.isArray(existing?.versionHistory) && existing.versionHistory.length
        ? [...existing.versionHistory]
        : [
            {
              version: existing?.version || baseVersion,
              date: existing?.updatedAt || getDisplayUpdatedAt(item),
              score: existing?.latestBacktestScore,
              evaluation: existing?.latestEvaluation,
              summary: existing?.passReason || existing?.failReason || item.description || '',
              snapshot: existing
                ? ({ ...existing } as Partial<ResearchStrategy>)
                : ({
                    ...emptyDraft(),
                    id: item.id,
                    originStrategyId: item.id,
                    originLibraryId: item.id,
                    source: 'library',
                    sourceLabel: '引擎策略',
                    name: item.name
                  } as Partial<ResearchStrategy>)
            }
          ]

    return {
      ...(existing || emptyDraft()),
      id: existing?.id || item.id,
      originStrategyId: existing?.originStrategyId || item.id,
      originLibraryId: item.id,
      source: existing?.source || 'library',
      sourceLabel: existing?.sourceLabel || '引擎策略',
      name: item.name,
      summary: item.description || '',
      category: item.category || '趋势',
      assetType: existing?.assetType || '股票',
      version: existing?.version || baseVersion,
      params: existing?.params?.length ? existing.params : normalizedParams,
      code: code || existing?.code || '',
      updatedAt: existing?.updatedAt || getDisplayUpdatedAt(item),
      tags: existing?.tags || [],
      status: existing?.status || 'draft',
      versionHistory,
      factorResearchLinks: existing?.factorResearchLinks || []
    }
  }

  // ── 操作函数 ───────────────────────────────────────────────────────────────

  const goBacktestWithEngine = async (item: EngineStrategyMeta) => {
    engineSelectedId.value = item.id
    const existing = strategies.value.find(
      (s) => s.originLibraryId === item.id || s.id === item.id || s.name === item.name
    )
    if (existing) {
      store.setSelectedResearchStrategy(existing.id)
      selectedId.value = existing.id
      libraryDrawerVisible.value = false
      loadStrategyIntoEditor(existing)
      ElMessage.success(`已载入策略「${item.name}」到当前研究页`)
      return
    }
    try {
      const res = await backtraderApi.getLibraryStrategyCode(item.id)
      const raw = res as unknown as Record<string, unknown>
      const data = (raw.data ?? raw) as Record<string, unknown>
      const code = (data.code as string | undefined) || ''
      if (!code) {
        ElMessage.warning('该策略暂无可用代码，请确认后端已启动')
        return
      }
      const draftStrategy = buildEngineDraft(item, code as string)
      store.saveResearchStrategy(draftStrategy)
      store.setSelectedResearchStrategy(draftStrategy.id)
      selectedId.value = draftStrategy.id
      libraryDrawerVisible.value = false
      loadStrategyIntoEditor(draftStrategy)
      ElMessage.success(`策略「${item.name}」已进入统一研究链路，可直接版本化与回测`)
    } catch (e: unknown) {
      ElMessage.error((e as { message?: string })?.message || '加载策略代码失败')
    }
  }

  const duplicateEngineStrategy = async (item: EngineStrategyMeta) => {
    try {
      const res = await backtraderApi.getLibraryStrategyCode(item.id)
      const raw = res as unknown as Record<string, unknown>
      const data = (raw.data ?? raw) as Record<string, unknown>
      const code = (data.code as string | undefined) || ''
      if (!code) {
        ElMessage.warning('该策略暂无可用代码，请确认后端已启动')
        return
      }
      const sourceDraft = buildEngineDraft(item, code)
      const newItem: ResearchStrategy = {
        ...sourceDraft,
        id: `strategy-${crypto.randomUUID()}`,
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
      store.saveResearchStrategy(newItem)
      ElMessage.success(`已复制引擎策略「${item.name}」到我的策略`)
    } catch (e: unknown) {
      ElMessage.error((e as { message?: string })?.message || '复制引擎策略失败')
    }
  }

  const removeEngineStrategy = async (id: string) => {
    const existing = strategies.value.find((item) => item.originLibraryId === id || item.id === id)
    if (existing?.id) {
      await crudRemoveStrategy(existing.id)
      return
    }
    engineLibraryList.value = engineLibraryList.value.filter((item) => item.id !== id)
    if (engineSelectedId.value === id) {
      engineSelectedId.value = null
    }
    ElMessage.success('引擎策略已移除')
  }

  const loadEngineStrategyIntoEditor = async (item: EngineStrategyMeta) => {
    codePreviewLoading.value = item.id
    engineSelectedId.value = item.id
    try {
      const res = await backtraderApi.getLibraryStrategyCode(item.id)
      const raw = res as unknown as Record<string, unknown>
      const data = (raw.data ?? raw) as Record<string, unknown>
      const code = typeof data.code === 'string' ? data.code : ''
      loadStrategyIntoEditor(buildEngineDraft(item, code))
      libraryDrawerVisible.value = false
    } catch (e: unknown) {
      ElMessage.error((e as { message?: string })?.message || '获取策略代码失败')
    } finally {
      codePreviewLoading.value = null
    }
  }

  const previewEngineCode = async (item: EngineStrategyMeta) => {
    codePreviewLoading.value = item.id
    engineSelectedId.value = item.id
    try {
      const res = await backtraderApi.getLibraryStrategyCode(item.id)
      const raw = res as unknown as Record<string, unknown>
      const data = (raw.data ?? raw) as Record<string, unknown>
      const code = typeof data.code === 'string' ? data.code : ''
      codePreviewTitle.value = item.name
      codePreviewContent.value = code || '暂无代码'
      codePreviewVisible.value = true
      loadStrategyIntoEditor(buildEngineDraft(item, code))
    } catch (e: unknown) {
      ElMessage.error((e as { message?: string })?.message || '获取策略代码失败')
    } finally {
      codePreviewLoading.value = null
    }
  }

  return {
    engineLibraryList,
    loadEngineLibrary,
    buildEngineDraft,
    goBacktestWithEngine,
    duplicateEngineStrategy,
    removeEngineStrategy,
    loadEngineStrategyIntoEditor,
    previewEngineCode,
    // display helpers (re-export for template use)
    getDisplayCategory,
    getDisplaySourceLabel,
    getDisplayAssetType,
    getDisplayUpdatedAt,
    getDisplayVersion,
    getDisplayParamCount
  }
}
