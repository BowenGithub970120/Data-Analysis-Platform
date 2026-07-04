/**
 * 策略子 Store — 管理研究策略列表、选中策略、策略 CRUD、生命周期、归档、版本
 *
 * 本文件为 thin wrapper，实际逻辑在：
 * - src/utils/quant/strategyNormalization.ts（纯函数）
 * - src/logic/useQuantStrategyLogic.ts（状态+逻辑）
 *
 * @module store/modules/quant-strategy
 */
import { defineStore } from 'pinia'
import {
  researchStrategies,
  selectedResearchStrategyId,
  selectedResearchStrategy,
  updateStrategyLifecycle,
  linkFactorToStrategy,
  archiveStrategy,
  unarchiveStrategy,
  setSelectedResearchStrategy,
  saveResearchStrategy,
  deleteResearchStrategy,
  deleteStrategyVersion,
  syncLibraryStrategies,
  sanitizeResearchStrategies,
  normalizeResearchStrategy,
  normalizeLibraryStrategyToResearchStrategy
} from '@/logic/useQuantStrategyLogic'
import { quantEventBus } from './quant-event-bus'
import type { StrategyLifecycleStatus } from '@/strategies'

export const useQuantStrategyStore = defineStore(
  'quantStrategy',
  () => {
    // 订阅远端 Tab 的策略选择事件
    const _onRemoteStrategySelected = (strategyId: string) => {
      selectedResearchStrategyId.value = strategyId
    }
    quantEventBus.on('remoteStrategySelected', _onRemoteStrategySelected)

    // 订阅回测完成后的生命周期更新（替代 backtest 直接 import）
    const _onBacktestLifecycleUpdated = (payload: {
      strategyId: string
      status?: StrategyLifecycleStatus
      latestBacktestId?: string
      latestBacktestScore?: number
      latestEvaluation?: 'pass' | 'fail' | 'warning'
      passReason?: string
      failReason?: string
    }) => {
      updateStrategyLifecycle(payload.strategyId, {
        status: payload.status,
        latestBacktestId: payload.latestBacktestId,
        latestBacktestScore: payload.latestBacktestScore,
        latestEvaluation: payload.latestEvaluation,
        passReason: payload.passReason,
        failReason: payload.failReason
      })
    }
    quantEventBus.on('backtestLifecycleUpdated', _onBacktestLifecycleUpdated)

    // 订阅因子挂载到策略（替代 factor 直接 import）
    const _onFactorLinkedToStrategy = (payload: {
      factorId: string
      factorName: string
      strategyId: string
      researchNote?: string
      createdAt: string
    }) => {
      linkFactorToStrategy(payload)
    }
    quantEventBus.on('factorLinkedToStrategy', _onFactorLinkedToStrategy)

    // ── 清理 ──────────────────────────────────────────────────────────────────
    const _cleanup = () => {
      quantEventBus.off('remoteStrategySelected', _onRemoteStrategySelected)
      quantEventBus.off('backtestLifecycleUpdated', _onBacktestLifecycleUpdated)
      quantEventBus.off('factorLinkedToStrategy', _onFactorLinkedToStrategy)
    }

    return {
      researchStrategies,
      selectedResearchStrategyId,
      selectedResearchStrategy,
      updateStrategyLifecycle,
      archiveStrategy,
      unarchiveStrategy,
      setSelectedResearchStrategy,
      saveResearchStrategy,
      deleteResearchStrategy,
      deleteStrategyVersion,
      syncLibraryStrategies,
      sanitizeResearchStrategies,
      normalizeResearchStrategy,
      normalizeLibraryStrategyToResearchStrategy,
      _cleanup
    }
  },
  {
    persist: {
      pick: ['researchStrategies', 'selectedResearchStrategyId']
    }
  }
)
