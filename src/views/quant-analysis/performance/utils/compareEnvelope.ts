/**
 * V0.3 / D5 — /compare 响应信封归一化
 *
 * 后端返回 { data: [...], total, missing }。历史链路（createApi）会把 data 抽走，
 * 导致同级的 missing 丢失；现在 UI 走 createRawApi 拿完整信封，这里做兼容归一：
 * - 完整信封（raw）→ 原样取 data/missing
 * - 纯数组（旧 compareBacktests / 测试夹具）→ 当作 data，missing 为空
 * - { list } 变体（A5 历史信封）→ 当作 data
 * - null / 非数组 → 全部为空，不抛错
 */
import type { BacktestComparisonItem } from '@/api/quant/performance'

export interface CompareEnvelope {
  data: BacktestComparisonItem[]
  missing: string[]
  total: number
}

type RawEnvelope =
  | {
      data?: unknown
      list?: unknown
      total?: unknown
      missing?: unknown
    }
  | null
  | undefined

export function normalizeCompareEnvelope(raw: RawEnvelope | unknown[]): CompareEnvelope {
  if (Array.isArray(raw)) {
    return { data: raw as BacktestComparisonItem[], missing: [], total: raw.length }
  }
  const obj = (raw && typeof raw === 'object' ? raw : {}) as RawEnvelope & Record<string, unknown>
  const list = Array.isArray(obj?.data)
    ? (obj.data as BacktestComparisonItem[])
    : Array.isArray(obj?.list)
      ? (obj.list as BacktestComparisonItem[])
      : []
  const missing = Array.isArray(obj?.missing)
    ? (obj.missing as unknown[]).filter((x): x is string => typeof x === 'string')
    : []
  const total =
    typeof obj?.total === 'number' && Number.isFinite(obj.total) ? obj.total : list.length
  return { data: list, missing, total }
}
