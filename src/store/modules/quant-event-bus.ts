/** QuantEventBus — Quant 子 Store 间解耦的事件总线 */
import mitt from 'mitt'
import type { EvalData, BacktestResult } from '@/types/quant-analysis'
import type { StrategyLifecycleStatus } from '@/strategies'

// ── 事件类型定义 ───────────────────────────────────────────────────────────

export type QuantEvents = {
  /** Shared 请求从回测记录获取评估数据 */
  evalDataRequested: { backtestId: string }
  /** Backtest 响应评估数据请求 */
  evalDataSettled: EvalData
  /** Backtest 本地新增回测记录（用于跨 Tab 广播） */
  backtestRecordAdded: Omit<BacktestResult, 'id' | 'createdAt'>
  /** Shared 收到远端 Tab 的回测记录（从 BroadcastChannel） */
  remoteBacktestRecordAdded: Omit<BacktestResult, 'id' | 'createdAt'>
  /** Shared 收到远端 Tab 的策略选择（从 BroadcastChannel） */
  remoteStrategySelected: string
  /** 策略页面发起"一键回测"，携带策略ID和参数（P0-2） */
  strategySentToBacktest: {
    strategyId: string
    strategyName: string
    code?: string
    parameters?: Record<string, unknown>
    backtestParams?: {
      startDate?: string
      endDate?: string
      initialCapital?: number
      period?: string
    }
  }
  /** 因子页面发起"生成策略草稿"，携带因子信息（P0-3） */
  factorToStrategy: {
    factorName: string
    factorExpression: string
    factorParams?: Record<string, unknown>
  }
  /** 工作流页面发起"发送到实验管道"，携带工作流结构（P1-3） */
  workflowToExperiment: {
    workflowId: string
    workflowName: string
    strategyId: string
    strategyName?: string
    parameterSpace: Record<string, unknown>
    nodes: unknown[]
    edges: unknown[]
  }
  /** Backtest 回测完成后通知策略更新生命周期（替代直接 import useQuantStrategyStore） */
  backtestLifecycleUpdated: {
    strategyId: string
    status?: StrategyLifecycleStatus
    latestBacktestId?: string
    latestBacktestScore?: number
    latestEvaluation?: 'pass' | 'fail' | 'warning'
    passReason?: string
    failReason?: string
  }
  /** Factor 新增因子后通知策略挂载因子研究链接（替代直接 import useQuantStrategyStore） */
  factorLinkedToStrategy: {
    factorId: string
    factorName: string
    strategyId: string
    researchNote?: string
    createdAt: string
  }
}

// ── 单例导出 ───────────────────────────────────────────────────────────────

export const quantEventBus = mitt<QuantEvents>()

/**
 * 清理事件总线上的所有监听器。
 *
 * 用于 Store $dispose 或应用卸载时彻底释放 mitt 内部 handler map，
 * 防止 SPA 热更新（HMR）或动态 Store 注册场景下残留旧监听导致重复回调。
 *
 * 调用时机：
 *   - Pinia Store 的 $dispose 钩子中（如 quant-shared / quant-backtest / quant-strategy）
 *   - 全局 app.unmount 前（可选）
 */
export const disposeQuantEventBus = () => {
  quantEventBus.all.clear()
}
