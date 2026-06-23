import type { StrategyParameterField } from '@/strategies'

// ---------- Task status labels ----------

export const taskStatusLabelMap: Record<string, string> = {
  queued: '排队中',
  running: '执行中',
  success: '已完成',
  failed: '失败',
  cancelled: '已取消'
}

export function formatTaskStatusLabel(status?: string | null): string {
  const key = String(status || '')
    .trim()
    .toLowerCase()
  return taskStatusLabelMap[key] || (status ? String(status) : '未知状态')
}

// ---------- Stream step labels ----------

export const streamStepLabelMap: Record<string, string> = {
  done: '完成',
  running: '执行中',
  queued: '排队中',
  failed: '失败',
  cancelled: '已取消',
  fallback: '回退执行',
  'batch-prepare': '批量准备',
  'batch-result': '结果整理',
  'batch-done': '批量完成',
  'partial-failed': '部分失败'
}

export function formatStreamStepLabel(step?: string | null): string {
  const key = String(step || '')
    .trim()
    .toLowerCase()
  return streamStepLabelMap[key] || (step ? String(step) : '执行中')
}

// ---------- Message normalizers ----------

export function normalizeTaskMessage(message?: string | null): string {
  const raw = String(message || '').trim()
  if (!raw) return ''
  if (raw === '回测流式任务已结束') return '结果整理中'
  if (raw === '回测完成') return '结果整理中'
  return raw
}

export function normalizeTaskErrorMessage(message?: string | null): string {
  const raw = String(message || '').trim()
  if (!raw) return ''
  if (raw === '回测流式任务已结束') return ''
  return raw
}

// ---------- Numeric helpers (used by normalizeNumericSummary) ----------

export function toNumber(value: unknown): number {
  if (typeof value === 'number') return value
  if (typeof value === 'string') {
    const cleaned = value.replace(/[%¥,]/g, '').trim()
    const parsed = Number(cleaned)
    return Number.isFinite(parsed) ? parsed : 0
  }
  return 0
}

export function toRatio(value: unknown): number {
  if (typeof value === 'number') return value
  if (typeof value === 'string') {
    const cleaned = value.replace(/[%¥,]/g, '').trim()
    const parsed = Number(cleaned)
    return Number.isFinite(parsed) ? parsed / 100 : 0
  }
  return 0
}

// ---------- Strategy code validation ----------

/** Basic structural validation for Backtrader strategy code */
export function validateStrategyCode(code: string): string | null {
  if (!code?.trim()) return '策略代码为空，请先编写策略代码'
  if (
    !/class\s+\w+.*\(.*bt\.Strategy.*\)/.test(code) &&
    !/class\s+\w+.*\(.*Strategy.*\)/.test(code)
  ) {
    return '未找到策略类定义，代码需包含 "class MyStrategy(bt.Strategy):" 形式的类声明'
  }
  if (!/def\s+next\s*\(/.test(code)) {
    return '未找到 next() 方法，策略至少需要定义 "def next(self):" 作为核心执行函数'
  }
  if (!/\.buy\s*\(|\.sell\s*\(|\.close\s*\(/.test(code)) {
    return '未找到交易信号，建议在 next() 中使用 self.buy() / self.sell() / self.close() 执行买卖'
  }
  return null
}

// ---------- Form field step resolution ----------

export function resolveStep(field: StrategyParameterField): number {
  return field.type === 'integer' ? 1 : 0.1
}
