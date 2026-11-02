import { type Ref } from 'vue'
import { ElMessage, ElMessageBox } from '@/utils/element'
import { useQuantStrategyStore } from '@/store/modules/quant-strategy'
import type { ResearchStrategy, StrategyVersionRecord, StrategyParameterField } from '@/strategies'
import { normalizeStrategyParamField } from '@/strategies'
import { strategyApi } from '@/api/quant/strategy'
import { isLocalOnlyStrategyId } from './useDraftSync'
import { createParamField, createParamFieldFromCode } from '../utils/strategyTransformers'

export interface UseVersionHistoryOptions {
  draft: ResearchStrategy
  strategyVersionHistory: Ref<StrategyVersionRecord[]>
  syncDraft: (item: ResearchStrategy | null | undefined) => void
}

export function useVersionHistory(options: UseVersionHistoryOptions) {
  const { draft, strategyVersionHistory } = options
  const strategyStore = useQuantStrategyStore()

  async function refreshRemoteVersionHistory(strategyId: string): Promise<void> {
    if (!strategyId) {
      strategyVersionHistory.value = []
      return
    }
    const current = strategyStore.researchStrategies.find((item) => item.id === strategyId)
    const localHistory = Array.isArray(current?.versionHistory) ? [...current.versionHistory] : []
    if (isLocalOnlyStrategyId(strategyId)) {
      strategyVersionHistory.value = localHistory.length
        ? localHistory
        : current
          ? [
              {
                version: current.version,
                date: current.updatedAt || new Date().toISOString().slice(0, 10),
                score: current.latestBacktestScore,
                evaluation: current.latestEvaluation,
                summary: current.passReason || current.failReason || current.summary || '',
                snapshot: { ...current }
              }
            ]
          : []
      return
    }
    try {
      const res = await strategyApi.listVersions(strategyId, 20)
      const rawList = (
        Array.isArray(res) ? res : ((res as Record<string, unknown>)?.data ?? [])
      ) as Record<string, unknown>[]
      const remoteHistory = rawList.map((item: Record<string, unknown>) => ({
        id: String(item.id || ''),
        version: item.version_name,
        date: String(item.created_at || '').slice(0, 10),
        summary: item.summary || '',
        snapshot: {
          ...draft,
          id: strategyId,
          version: item.version_name,
          code: item.code || '',
          params: Object.entries(item.params || {}).map(
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            ([key, value]: [string, any], index: number) => ({
              ...createParamFieldFromCode(key, JSON.stringify(value), index),
              key,
              defaultValue:
                typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean'
                  ? value
                  : JSON.stringify(value)
            })
          )
        }
      }))
      strategyVersionHistory.value = (
        remoteHistory.length ? remoteHistory : localHistory
      ) as StrategyVersionRecord[]
    } catch (error: unknown) {
      console.error('[useVersionHistory->remoteHistory] error:', error)
      strategyVersionHistory.value = localHistory
    }
  }

  async function handleRollback(ver: StrategyVersionRecord): Promise<void> {
    if (!ver.snapshot) {
      ElMessage.warning('该版本快照不完整，无法回滚')
      return
    }
    if (!draft.id || !ver.id) {
      ElMessage.warning('缺少策略 ID 或版本 ID，无法回滚')
      return
    }
    try {
      await ElMessageBox.confirm(
        `确定回滚到版本 ${ver.version}？当前未保存的修改将丢失。`,
        '确认回滚',
        { confirmButtonText: '确认回滚', cancelButtonText: '取消', type: 'warning' }
      )
      // 先调后端持久化回滚：更新 quant_strategies 主表 code/params + 设默认版本
      await strategyApi.rollback(draft.id, ver.id)
      // 再更新前端草稿（同步后端已回滚的内容）
      const snap = ver.snapshot
      draft.code = snap.code || ''
      draft.params = Array.isArray(snap.params)
        ? snap.params.map((p: StrategyParameterField, i: number) => ({
            ...createParamField(),
            ...normalizeStrategyParamField(p, i)
          }))
        : []
      draft.summary = snap.summary || ''
      draft.version = ver.version
      draft.status = snap.status || 'draft'
      draft.latestBacktestId = snap.latestBacktestId
      draft.latestBacktestScore = snap.latestBacktestScore
      draft.latestEvaluation = snap.latestEvaluation
      draft.passReason = snap.passReason
      draft.failReason = snap.failReason
      draft.advancedConfig = snap.advancedConfig
        ? { ...(draft.advancedConfig ?? {}), ...snap.advancedConfig }
        : { ...(draft.advancedConfig ?? {}) }
      // 刷新版本历史（后端已将回滚版本设为默认，会影响版本列表顺序）
      await refreshRemoteVersionHistory(draft.id)
      ElMessage.success(`已回滚到版本 ${ver.version}`)
    } catch (error: unknown) {
      if (error instanceof Error && error.message.includes('取消')) return
      console.error('[useVersionHistory->rollback] error:', error)
      ElMessage.error(error instanceof Error ? error.message : '回滚失败')
    }
  }

  async function handleDeleteVersion(ver: StrategyVersionRecord): Promise<void> {
    if (!draft.id) return
    try {
      await ElMessageBox.confirm(`确定删除版本 ${ver.version}？删除后不可恢复。`, '删除历史版本', {
        confirmButtonText: '确认删除',
        cancelButtonText: '取消',
        type: 'warning'
      })
      if (isLocalOnlyStrategyId(draft.id)) {
        strategyStore.deleteStrategyVersion(draft.id, ver.version)
        const current = strategyStore.researchStrategies.find((item) => item.id === draft.id)
        strategyVersionHistory.value = Array.isArray(current?.versionHistory)
          ? [...current.versionHistory]
          : []
      } else if (ver.id) {
        // 直接用 UUID 精确删除，不再按版本名字符串匹配
        await strategyApi.deleteVersion(draft.id, ver.id)
        await refreshRemoteVersionHistory(draft.id)
      } else {
        // 本地策略（ver.id 不存在），用 store 删
        strategyStore.deleteStrategyVersion(draft.id, ver.version)
        const current = strategyStore.researchStrategies.find((item) => item.id === draft.id)
        strategyVersionHistory.value = Array.isArray(current?.versionHistory)
          ? [...current.versionHistory]
          : []
      }
      ElMessage.success(`已删除版本 ${ver.version}`)
    } catch (error: unknown) {
      console.error('[useVersionHistory->delete] error:', error)
      /* cancelled */
    }
  }

  async function handleArchive(): Promise<void> {
    if (!draft.id) {
      ElMessage.warning('请先保存策略后再归档')
      return
    }
    try {
      const { value: reason } = await ElMessageBox.prompt(
        `策略「${draft.name}」将进入归档状态。归档后可随时恢复，不影响历史回测数据。`,
        '归档原因（选填）',
        {
          confirmButtonText: '确认归档',
          cancelButtonText: '取消',
          inputPlaceholder: '例如：收益不达标 / 策略已废弃 / 替换为新策略',
          type: 'info'
        }
      )
      strategyStore.archiveStrategy(draft.id, reason || '')
      draft.isArchived = true
      draft.archivedAt = new Date().toISOString()
      draft.archivedReason = reason || ''
      ElMessage.success({
        message: `策略「${draft.name}」已归档，可随时在策略库中恢复。`,
        duration: 4000
      })
    } catch (error: unknown) {
      console.error('[useVersionHistory->handleArchive] error:', error)
      /* cancelled */
    }
  }

  function handleUnarchive(): void {
    if (!draft.id) return
    strategyStore.unarchiveStrategy(draft.id)
    draft.isArchived = false
    draft.archivedAt = undefined
    draft.archivedReason = undefined
    ElMessage.success({ message: `策略「${draft.name}」已恢复为活跃状态。`, duration: 3000 })
  }

  return {
    refreshRemoteVersionHistory,
    handleRollback,
    handleDeleteVersion,
    handleArchive,
    handleUnarchive
  }
}
