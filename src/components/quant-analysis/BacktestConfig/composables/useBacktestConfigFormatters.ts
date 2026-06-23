// ── useBacktestConfigFormatters.ts ─────────────────────────────────────────────
// 纯格式化函数层
// 依赖：无
// =============================================================================

import type { StrategyParameterField, ResearchStrategy } from '@/strategies'

export function formatTaskStatusLabel(status: string): string {
  const map: Record<string, string> = {
    queued: '排队中',
    running: '执行中',
    success: '已完成',
    failed: '失败',
    cancelled: '已取消'
  }
  return map[status] || status
}

export function formatStreamStepLabel(step: string): string {
  if (!step) return ''
  const map: Record<string, string> = {
    init: '初始化',
    'data-prepare': '数据准备',
    'strategy-compile': '策略编译',
    'backtest-run': '回测执行',
    'result-process': '结果处理',
    'batch-prepare': '批量准备',
    'batch-result': '批量结果',
    done: '完成',
    fallback: '降级执行',
    'batch-done': '批量完成',
    'partial-failed': '部分失败',
    部分完成: '部分完成',
    批量回测完成: '批量回测完成',
    回测完成: '回测完成',
    结果已返回: '结果已返回'
  }
  return map[step] || step
}

export function normalizeTaskMessage(msg: string): string {
  if (!msg) return ''
  return msg.replace(/^\[.*?\]\s*/, '')
}

export function normalizeTaskErrorMessage(msg: string): string {
  if (!msg) return '未知错误'
  return msg
}

export function validateStrategyCode(code: string): string | null {
  if (!code || !code.trim()) return '策略代码为空'
  if (code.trim().length < 10) return '策略代码过短，请补充完整实现'
  return null
}

export function resolveStep(field: StrategyParameterField): number {
  const intradayWindowParamKeys = new Set([
    'trade_start_time',
    'force_close_time',
    'morning_begin',
    'morning_end',
    'afternoon_begin',
    'afternoon_end',
    'obs_window',
    'noon_obs_window'
  ])
  if (intradayWindowParamKeys.has(field.key)) return 1
  return 0.01
}

// Composable 入口（供模板直接引用 formatters）
export function useBacktestConfigFormatters() {
  return {
    formatTaskStatusLabel,
    formatStreamStepLabel,
    normalizeTaskMessage,
    normalizeTaskErrorMessage,
    validateStrategyCode,
    resolveStep
  }
}
