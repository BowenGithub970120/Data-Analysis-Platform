import type { DataSource } from '@/types/quant-analysis'

/**
 * 归一化数据源值（前端 → API 透传）
 *
 * - 'auto'   → 不传 prefer_source（后端走全链自动降级）
 * - 'xtquant'/'akshare'/'tushare' → 直接透传
 * - 'csv'    → 前端处理，不传后端（返回 undefined）
 * - 兜底     → 'akshare'
 */
export const normalizeQuantDataSource = (source?: string | null): DataSource | undefined => {
  if (source === 'auto') return 'auto'
  if (source === 'xtquant' || source === 'akshare' || source === 'tushare') return source
  if (source === 'csv') return undefined // CSV 是前端概念，不传后端
  if (!source) return 'auto' // 未指定时默认 auto
  return 'akshare' // 兜底
}

/**
 * 为 API 请求 payload 添加数据源字段
 *
 * @example
 * // auto 模式：不传 prefer_source，后端走全链
 * withApiDataSource({ symbol: '000001.SZ' })
 * // → { symbol: '000001.SZ' }  (auto 时不附加 data_source)
 *
 * @example
 * // 指定数据源
 * withApiDataSource({ symbol: '000001.SZ' }, { currentSource: 'xtquant' })
 * // → { symbol: '000001.SZ', data_source: 'xtquant' }
 */
export interface ApiDataSourceOptions {
  /** 指定 payload 中的字段名，默认 'data_source' */
  field?: 'source' | 'data_source' | 'prefer_source'
  /** 是否强制归一化（即使为空也设置默认值） */
  force?: boolean
  /** 当前选中的数据源（由 composable 传入） */
  currentSource?: DataSource
}

export function withApiDataSource<T extends Record<string, unknown>>(
  payload: T,
  options: ApiDataSourceOptions = {}
): T {
  const { field = 'data_source', force = false, currentSource } = options

  // 如果 payload 中已有该字段且不需要强制归一化，保持原值
  if (field in payload && !force) {
    return payload
  }

  const normalized = normalizeQuantDataSource(currentSource)

  // auto 或 csv：不附加 data_source，让后端走全链
  if (!normalized || normalized === 'auto') {
    if (force) {
      // force 模式下必须附加
      return { ...payload, [field]: 'auto' }
    }
    return payload
  }

  return {
    ...payload,
    [field]: normalized
  }
}
