import { type Ref } from 'vue'
import { ElMessage } from '@/utils/element'
import { strategyApi, type QuantStrategy } from '@/api/quant/strategy'
import type { ResearchStrategy } from '@/strategies'
import { createParamFieldFromCode } from '../utils/strategyTransformers'

/**
 * 因子 → 策略载荷（quant-event-bus 的 factorToStrategy 事件体）
 */
export interface FactorHandoffPayload {
  factorName: string
  factorExpression: string
  factorParams?: Record<string, unknown>
}

/**
 * useFactorHandoff — 把「因子研究」产出的载荷落到策略草稿上。
 *
 * 背景（2026-11-02 修复）：因子页在 `router.push` **之前** emit
 * `factorToStrategy`，而策略页的监听器是在 `onMounted` 才注册的 ——
 * 事件必然丢失，提示「已加载因子」永远不出现，草稿也不会被填充。
 *
 * 现在有两条可靠通道：
 * 1. **query 通道（主）**：因子页跳转时带 `?fromFactor=<strategyId>`，
 *    策略页 `onMounted` 据此把服务端已创建的策略草稿拉进编辑器。
 * 2. **事件通道（辅）**：若事件真的送达（例如因子页与策略页同属一个
 *    keepAlive 布局、监听器已注册），则把因子表达式与参数就地写入草稿。
 *
 * 两条通道互不冲突：query 通道以服务端真源为准，事件通道只在草稿
 * 尚未绑定具体策略时补写代码与参数。
 */
export interface UseFactorHandoffOptions {
  /** 当前草稿（就地修改） */
  draft: Ref<ResearchStrategy>
  /** 草稿标签 */
  draftTags: Ref<string[]>
  /** 把已存在的策略载入编辑器（query 通道用） */
  loadStrategyIntoEditor: (item: ResearchStrategy) => Promise<void>
  /** 是否已通过 query 通道载入过策略（避免事件通道重复覆盖） */
  hasLoadedFromQuery: Ref<boolean>
}

export function useFactorHandoff(options: UseFactorHandoffOptions) {
  const { draft, draftTags, loadStrategyIntoEditor, hasLoadedFromQuery } = options

  /**
   * query 通道：按 strategyId 拉取服务端草稿并载入编辑器。
   * @returns 是否成功载入
   */
  async function loadStrategyById(strategyId: string): Promise<boolean> {
    const id = strategyId.trim()
    if (!id) return false
    try {
      const remote = await strategyApi.get(id)
      const data = ((remote as unknown as Record<string, unknown>)?.data ?? remote) as QuantStrategy
      if (!data?.id) {
        ElMessage.warning(`未找到策略 ${id}，请稍后重试`)
        return false
      }
      // 走与「从策略库选择」同一条载入路径，保证 store / draft / 编辑器三者一致
      const { toResearchStrategy } =
        await import('@/views/quant-analysis/strategy/utils/strategyTransformers')
      await loadStrategyIntoEditor(toResearchStrategy(data))
      return true
    } catch (error: unknown) {
      console.error('[useFactorHandoff->loadStrategyById] error:', error)
      ElMessage.error(error instanceof Error ? error.message : '加载因子策略失败')
      return false
    }
  }

  /**
   * 事件通道：把因子表达式与参数就地写入当前草稿。
   *
   * 仅在「草稿尚未绑定具体策略」时写入，避免覆盖用户正在编辑的策略。
   */
  function applyFactorPayload(payload: FactorHandoffPayload): boolean {
    if (!payload) return false
    if (hasLoadedFromQuery.value) return false
    // 已有策略被选中 → 不覆盖，事件只作为提示
    if (draft.value.id && draft.value.id.trim()) {
      ElMessage.success(`已加载因子: ${payload.factorName}（当前策略保持不变）`)
      return false
    }

    if (payload.factorExpression?.trim()) {
      draft.value.code = payload.factorExpression
    }
    if (payload.factorName?.trim() && !draft.value.name.trim()) {
      draft.value.name = `因子策略: ${payload.factorName}`
    }
    const paramEntries = Object.entries(payload.factorParams || {})
    if (paramEntries.length) {
      draft.value.params = paramEntries.map(([key, value], index) =>
        createParamFieldFromCode(key, JSON.stringify(value), index)
      )
    }
    if (!draftTags.value.length) {
      draftTags.value = ['from-factor']
    }
    ElMessage.success(`已加载因子: ${payload.factorName}`)
    return true
  }

  return { loadStrategyById, applyFactorPayload }
}
