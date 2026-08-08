import { ref, computed, nextTick, type Ref } from 'vue'
import { ElMessage, ElMessageBox } from '@/utils/element'
import { useRouter } from 'vue-router'
import { useQuantStrategyStore } from '@/store/modules/quant-strategy'
import { useQuantSharedStore } from '@/store/modules/quant-shared'
import { useSettingStore } from '@/store/modules/setting'
import { quantEventBus } from '@/store/modules/quant-event-bus'
import {
  type ResearchStrategy,
  type StrategyParameterField,
  type StrategyVersionRecord,
  normalizeStrategyParamFields,
  normalizeStrategyParamField
} from '@/strategies'
import type { SharedBacktestParams } from '@/types/quant-analysis'
import {
  createParamField,
  createParamFieldFromCode,
  toApiAssetClass,
  toResearchStrategy,
  extractStrategyClassName,
  humanizeStrategyName,
  humanizeParamLabel,
  inferAssetTypeFromCode,
  getCodeParamTuples,
  getCodeParamReferenceKeys,
  getCodeParamKeys
} from '../utils/strategyTransformers'
import { strategyApi, type QuantStrategy } from '@/api/quant/strategy'
import { backtraderApi, type LibraryStrategy } from '@/api/quant/backtrader'
import type { EngineStrategyMeta } from '@/constants/engine-strategies'
import { safeRandomId } from '@/utils'
import { isLocalOnlyStrategyId, emptyDraft } from './useDraftSync'

/** 将策略参数字段列表转为 key→默认值的 Record，供事件总线 parameters 字段使用 */
function paramFieldsToRecord(fields: StrategyParameterField[]): Record<string, unknown> {
  const record: Record<string, unknown> = {}
  for (const field of fields) {
    if (field.key) record[field.key] = field.defaultValue
  }
  return record
}

export interface UseStrategyCrudOptions {
  draft: ResearchStrategy
  draftTags: Ref<string[]>
  draftBacktestParams: Ref<Record<string, unknown>>
  selectedId: Ref<string>
  engineSelectedId: Ref<string | null>
  strategyVersionHistory: Ref<StrategyVersionRecord[]>
  loadEngineLibrary: () => Promise<void>
  refreshRemoteVersionHistory: (id: string) => Promise<void>
  syncDraft: (item: ResearchStrategy | null | undefined) => void
  updateEditor: (code: string) => void
}

export function useStrategyCrud(options: UseStrategyCrudOptions) {
  const {
    draft,
    draftTags,
    draftBacktestParams,
    selectedId,
    engineSelectedId,
    strategyVersionHistory,
    loadEngineLibrary,
    refreshRemoteVersionHistory,
    syncDraft,
    updateEditor
  } = options

  const strategyStore = useQuantStrategyStore()
  const sharedStore = useQuantSharedStore()
  const settingStore = useSettingStore()
  const router = useRouter()
  const researchStrategies = computed(() => strategyStore.researchStrategies)
  const selectedResearchStrategy = computed(() => strategyStore.selectedResearchStrategy)

  // emptyDraft 已迁移到 useDraftSync，此处直接使用 import 的版本

  const hasChanges = computed(() => {
    const current = researchStrategies.value.find((s) => s.id === selectedId.value)
    if (!current) return !!(draft.name || draft.code || draft.params.length)
    return (
      JSON.stringify(current) !==
      JSON.stringify({
        ...current,
        name: draft.name,
        category: draft.category,
        assetType: draft.assetType,
        version: draft.version,
        summary: draft.summary,
        params: draft.params,
        code: draft.code,
        tags: draftTags.value,
        advancedConfig: draft.advancedConfig ?? { useMultiTimeframe: false, referencePeriod: '1d' }
      })
    )
  })

  function selectStrategy(item: ResearchStrategy): void {
    selectedId.value = item.id
    strategyStore.setSelectedResearchStrategy(item.id)
    // openLibraryDrawer would be handled by parent
    nextTick(() => {
      // loadStrategyIntoEditor equivalent
      syncDraft(item)
    })
  }

  function createStrategy(): void {
    selectedId.value = ''
    strategyStore.setSelectedResearchStrategy('')
    strategyVersionHistory.value = []
    syncDraft(emptyDraft())
  }

  function resetDraft(): void {
    if (hasChanges.value) {
      const current = researchStrategies.value.find((item) => item.id === selectedId.value)
      if (current) syncDraft(current)
      ElMessage.success('已重置为当前策略内容')
    }
  }

  async function generateDraftFromCode(): Promise<void> {
    const code = draft.code.trim()
    if (!code) {
      ElMessage.warning('请先输入策略代码，再从代码生成草稿')
      return
    }
    const className = extractStrategyClassName(code)
    if (!className) {
      ElMessage.warning('未识别到策略类，请确认代码中包含 class Xxx(bt.Strategy):')
      return
    }
    const tupleParams = getCodeParamTuples(code)
    const referencedKeys = getCodeParamReferenceKeys(code)
    const allParamKeys = Array.from(
      new Set([...tupleParams.map((item) => item.key), ...referencedKeys])
    )
    if (!allParamKeys.length) {
      ElMessage.warning('未识别到策略参数，请至少定义 params 或使用 self.p.xxx')
      return
    }
    const tupleParamMap = new Map(tupleParams.map((item) => [item.key, item.rawValue]))
    draft.params = normalizeStrategyParamFields(
      allParamKeys.map(
        (key, index) =>
          ({
            ...createParamFieldFromCode(key, tupleParamMap.get(key), index),
            __uiId: `param-${crypto.randomUUID()}-${index}`
          }) as StrategyParameterField
      )
    )
    if (!draft.name.trim()) draft.name = humanizeStrategyName(className) || className
    if (!draft.summary.trim()) {
      draft.summary = `基于 ${className} 自动生成的策略草稿，请补充策略思路、信号规则与适用场景。`
    }
    const inferredAssetType = inferAssetTypeFromCode(code)
    if (inferredAssetType) draft.assetType = inferredAssetType
    // syncParamOptionsText should be called by parent (StrategyParamsBuilder uses useStrategyParams)
    ElMessage.success(`已从 ${className} 生成策略草稿，请检查名称、说明和参数后保存`)
  }

  async function createStrategyVersion(): Promise<void> {
    if (!draft.id) {
      ElMessage.warning('请先保存当前策略，再创建新版本')
      return
    }
    const currentVersion = draft.version || 'v1.0.0'
    const versionMatch = currentVersion.match(/^(?:v)?(\d+)\.(\d+)\.(\d+)$/i)
    const nextVersion = versionMatch
      ? `v${versionMatch[1]}.${versionMatch[2]}.${Number(versionMatch[3]) + 1}`
      : `${currentVersion}-next`
    const snapshot: StrategyVersionRecord = {
      version: currentVersion,
      date: new Date().toISOString().slice(0, 10),
      score: draft.latestBacktestScore,
      evaluation: draft.latestEvaluation,
      summary: draft.passReason || draft.failReason || draft.summary || '',
      snapshot: {
        ...draft,
        tags: [...draftTags.value],
        params: draft.params.map((param) => ({
          ...param,
          options: Array.isArray(param.options) ? [...param.options] : undefined
        }))
      }
    }
    if (isLocalOnlyStrategyId(draft.id)) {
      const mergedHistory = [
        snapshot,
        ...strategyVersionHistory.value.filter((item) => item.version !== snapshot.version)
      ]
      strategyVersionHistory.value = mergedHistory
      strategyStore.saveResearchStrategy({
        ...draft,
        tags: [...draftTags.value],
        versionHistory: mergedHistory
      })
      draft.version = nextVersion
      draft.status = 'draft'
      draft.latestBacktestId = undefined
      draft.latestBacktestScore = undefined
      draft.latestEvaluation = undefined
      draft.passReason = undefined
      draft.failReason = undefined
      ElMessage.success(`已创建新版本草稿：${nextVersion}`)
      return
    }
    try {
      await strategyApi.saveVersion(draft.id, {
        version_name: currentVersion,
        code: draft.code,
        params: Object.fromEntries(draft.params.map((param) => [param.key, param.defaultValue])),
        summary: draft.passReason || draft.failReason || draft.summary || '',
        set_as_default: true
      })
      await refreshRemoteVersionHistory(draft.id)
      draft.version = nextVersion
      draft.status = 'draft'
      draft.latestBacktestId = undefined
      draft.latestBacktestScore = undefined
      draft.latestEvaluation = undefined
      draft.passReason = undefined
      draft.failReason = undefined
      ElMessage.success(`已创建新版本草稿：${nextVersion}`)
    } catch (error: unknown) {
      ElMessage.error((error as { message?: string })?.message || '创建策略版本失败')
    }
  }

  async function saveStrategy(showSuccess = true): Promise<void> {
    if (!draft.name.trim()) {
      ElMessage.warning('请先填写策略名称')
      return
    }
    const cleanParams = normalizeStrategyParamFields(
      draft.params.map((param) => ({
        ...param,
        label: param.label.trim(),
        placeholder: param.placeholder?.trim() || '',
        description: param.description?.trim() || '',
        options:
          param.type === 'select'
            ? (param.options || []).filter(
                (o: Record<string, unknown>) => String(o.label).trim() && String(o.value).trim()
              )
            : undefined
      }))
    ).filter((param) => param.key)
    if (cleanParams.length !== draft.params.length) {
      ElMessage.warning('存在未填写键名的参数，请完善后再保存')
      return
    }
    const codeParamKeys = getCodeParamKeys(draft.code)
    const missingInCode = cleanParams
      .map((param) => param.key)
      .filter((key) => !codeParamKeys.includes(key))
    if (missingInCode.length) {
      ElMessage.warning(
        `以下参数键名未在策略代码中声明或引用：${missingInCode.join('、')}。建议在代码中声明这些参数以确保回测正常运行。`
      )
    }
    const readyForBacktest = Boolean(
      draft.summary.trim() &&
      draft.code.trim() &&
      cleanParams.length > 0 &&
      cleanParams.every((param) => param.key?.trim() && param.label?.trim())
    )
    const payload = {
      name: draft.name.trim(),
      description: draft.summary.trim(),
      code: draft.code,
      params: Object.fromEntries(cleanParams.map((param) => [param.key, param.defaultValue])),
      asset_class: toApiAssetClass(draft.assetType),
      tags: draftTags.value,
      template_id: draft.templateSource
    }
    try {
      let strategyId = draft.id
      if (strategyId) {
        await strategyApi.update(strategyId, {
          ...payload,
          params: Object.fromEntries(
            cleanParams.map((param) => [
              param.key,
              { ...param, options: Array.isArray(param.options) ? [...param.options] : undefined }
            ])
          ),
          status: readyForBacktest ? 'ready' : 'draft',
          latest_evaluation:
            draft.latestEvaluation === 'warning' ? 'pending' : draft.latestEvaluation,
          score: draft.latestBacktestScore
        })
      } else {
        const created = await strategyApi.create({
          ...payload,
          params: Object.fromEntries(
            cleanParams.map((param) => [
              param.key,
              { ...param, options: Array.isArray(param.options) ? [...param.options] : undefined }
            ])
          )
        })
        const remoteRecord = ((created as unknown as Record<string, unknown>)?.data ?? created) as {
          id?: string
        }
        strategyId = (remoteRecord as { id: string }).id
        if (!strategyId) throw new Error('策略创建失败：未返回策略 ID')
      }
      const remoteStrategy = await strategyApi.get(strategyId)
      const normalizedRemote = ((remoteStrategy as unknown as Record<string, unknown>)?.data ??
        remoteStrategy) as QuantStrategy
      const storePayload: ResearchStrategy = {
        ...toResearchStrategy(normalizedRemote),
        originLibraryId: draft.originLibraryId,
        source: draft.source || 'research',
        sourceLabel: draft.sourceLabel || (draft.source === 'library' ? '引擎策略' : '我的策略'),
        category: draft.category,
        version: draft.version.trim() || 'v1.0.0',
        params: cleanParams,
        tags: [...draftTags.value],
        code: draft.code,
        summary: draft.summary.trim(),
        advancedConfig: {
          useMultiTimeframe: !!draft.advancedConfig?.useMultiTimeframe,
          referencePeriod: draft.advancedConfig?.useMultiTimeframe
            ? draft.advancedConfig?.referencePeriod || '1d'
            : undefined
        }
      }
      strategyStore.saveResearchStrategy(storePayload)
      draft.id = strategyId
      selectedId.value = strategyId
      strategyStore.setSelectedResearchStrategy(strategyId)
      await refreshRemoteVersionHistory(strategyId)
      if (showSuccess) ElMessage.success('策略已保存到本地策略库，并可在策略回测中直接引用')
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '策略保存失败')
    }
  }

  async function removeStrategy(id: string): Promise<void> {
    try {
      await strategyApi.remove(id)
    } catch (error) {
      console.error('[useStrategyCrud->removeStrategy] error:', error)
    }
    strategyStore.deleteResearchStrategy(id)
    strategyVersionHistory.value = draft.id === id ? [] : strategyVersionHistory.value
    ElMessage.success('策略已删除')
    if (!strategyStore.selectedResearchStrategyId) createStrategy()
  }

  function duplicateStrategy(item: ResearchStrategy): void {
    const newItem: ResearchStrategy = {
      ...item,
      id: safeRandomId('strategy'),
      name: `${item.name} (副本)`,
      version: 'v1.0.0',
      status: 'draft',
      latestBacktestId: undefined,
      latestBacktestScore: undefined,
      latestEvaluation: undefined,
      passReason: undefined,
      failReason: undefined,
      params: item.params.map((param) => ({
        ...param,
        options: param.options ? [...param.options] : undefined
      })),
      advancedConfig: item.advancedConfig
        ? { ...item.advancedConfig }
        : { useMultiTimeframe: false, referencePeriod: '1d' },
      updatedAt: new Date().toISOString().slice(0, 10)
    }
    strategyStore.saveResearchStrategy(newItem)
    ElMessage.success('策略已复制')
  }

  async function batchDelete(selectedStrategies: Ref<string[]>): Promise<void> {
    const count = selectedStrategies.value.length
    if (!count) return
    try {
      await ElMessageBox.confirm(
        `确认删除选中的 ${count} 个策略？此操作不可撤销，已关联的回测记录中的策略名称仍会保留。`,
        '批量删除确认',
        {
          confirmButtonText: '确认删除',
          cancelButtonText: '取消',
          type: 'warning',
          confirmButtonClass: 'el-button--danger'
        }
      )
    } catch (error: unknown) {
      console.error('[useStrategyCrud->count] error:', error)
      return
    }
    for (const id of selectedStrategies.value) strategyStore.deleteResearchStrategy(id)
    selectedStrategies.value = []
    ElMessage.success(`已删除 ${count} 个策略`)
  }

  async function goToResearchBacktest(): Promise<void> {
    const id = selectedResearchStrategy.value?.id
    if (id) strategyStore.setSelectedResearchStrategy(id)
    // 广播事件，通知回测页面加载策略（P0-2 新增）
    if (id) {
      quantEventBus.emit('strategySentToBacktest', {
        strategyId: id,
        strategyName: selectedResearchStrategy.value?.name || '',
        code: selectedResearchStrategy.value?.code,
        parameters: paramFieldsToRecord(selectedResearchStrategy.value?.params ?? [])
      })
    }
    await router.push('/quant-analysis/backtest')
  }

  async function goToBacktest(): Promise<void> {
    if (!draft.id) {
      ElMessage.warning('请先保存策略后再进入回测')
      return
    }
    strategyStore.setSelectedResearchStrategy(draft.id)
    const btParams = {
      startDate: draftBacktestParams.value.startDate as string,
      endDate: draftBacktestParams.value.endDate as string,
      initialCapital: draftBacktestParams.value.initialCapital as number,
      commission: draftBacktestParams.value.commission as number,
      period: draftBacktestParams.value.period as string,
      commissionTemplate: draftBacktestParams.value
        .commissionTemplate as SharedBacktestParams['commissionTemplate']
    }
    sharedStore.updateSharedBacktestParams(btParams)
    // 广播事件，通知回测页面加载策略和参数（P0-2 新增）
    quantEventBus.emit('strategySentToBacktest', {
      strategyId: draft.id,
      strategyName: draft.name || '',
      code: draft.code,
      parameters: paramFieldsToRecord(draft.params),
      backtestParams: btParams
    })
    await router.push('/quant-analysis/backtest')
  }

  async function loadPersistedStrategies(): Promise<void> {
    const HAS_VISITED_BEFORE_KEY = 'quant_strategy_visited_v1'
    const hasVisitedBefore = localStorage.getItem(HAS_VISITED_BEFORE_KEY) === '1'
    try {
      const res = await strategyApi.list({ limit: 200 })
      const rawList: QuantStrategy[] = Array.isArray(
        (res as unknown as Record<string, unknown>)?.data
      )
        ? ((res as unknown as Record<string, unknown>).data as unknown as QuantStrategy[])
        : []
      const normalized = rawList.map((item: QuantStrategy) => toResearchStrategy(item))
      for (const s of normalized) strategyStore.saveResearchStrategy(s)
      await loadEngineLibrary()

      // 确定要选中的策略：首次访问选第一个，回访用户从 localStorage 恢复
      let targetId = selectedId.value || strategyStore.selectedResearchStrategyId
      if (!hasVisitedBefore) {
        localStorage.setItem(HAS_VISITED_BEFORE_KEY, '1')
        targetId = targetId || ''
      }
      if (!targetId && normalized.length) {
        targetId = normalized[0].id
      }

      // 确保选中策略并同步 draft（无论首次还是回访）
      if (targetId) {
        const matched = normalized.find((s) => s.id === targetId)
        if (matched) {
          selectedId.value = matched.id
          strategyStore.setSelectedResearchStrategy(matched.id)
          syncDraft(matched)
          await refreshRemoteVersionHistory(matched.id)
        }
      }
    } catch (error: unknown) {
      console.warn('加载本地策略库失败', error)
    }
  }

  return {
    hasChanges,
    emptyDraft,
    selectStrategy,
    createStrategy,
    resetDraft,
    generateDraftFromCode,
    createStrategyVersion,
    saveStrategy,
    removeStrategy,
    duplicateStrategy,
    batchDelete,
    goToResearchBacktest,
    goToBacktest,
    loadPersistedStrategies
  }
}
