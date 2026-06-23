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

export const useQuantStrategyStore = defineStore(
  'quantStrategy',
  () => {
    // 订阅远端 Tab 的策略选择事件
    const _onRemoteStrategySelected = (strategyId: string) => {
      selectedResearchStrategyId.value = strategyId
    }
    quantEventBus.on('remoteStrategySelected', _onRemoteStrategySelected)

    // ── 清理 ──────────────────────────────────────────────────────────────────
    const _cleanup = () => {
      quantEventBus.off('remoteStrategySelected', _onRemoteStrategySelected)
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
