/**
 * use-midstream-shared.ts — 中游段 card 配置共享工具
 *
 * 从 use-midstream-cards.ts 抽取，供 use-slaughter-charts.ts /
 * use-production-charts.ts / use-inventory-charts.ts 共享使用。
 */

import { type ComputedRef } from 'vue'
import { MIDSTREAM_LABELS, MIDSTREAM_META } from '@/utils/cattle-global/midstream-labels'

/** card 配置类型 */
export interface MidstreamCard {
  k: string
  has: boolean
  t: string
  m: any
  h: string
  o: ComputedRef<any>
  e?: {
    v: 'db-missing' | 'source-uncovered' | 'cross-source' | 'insufficient-data' | 'no-plan'
    m: any
  }
}

/** 翻译 helper */
export const t = (s: string): string => MIDSTREAM_LABELS[s] || s

/** 元数据快捷引用 */
export const M = MIDSTREAM_META

/** 复用 helper — groupBy */
export function groupBy<K extends string, T, V>(
  arr: T[],
  key: (x: T) => K,
  val: (x: T) => V
): Map<K, V[]> {
  const m = new Map<K, V[]>()
  for (const x of arr) {
    const k = key(x)
    if (!m.has(k)) m.set(k, [])
    m.get(k)!.push(val(x))
  }
  return m
}

/** 复用 helper — groupStack */
export function groupStack(arr: { date: string }[], k: (x: any) => string, v: (x: any) => number) {
  const m: Record<string, Record<string, number>> = {}
  for (const r of arr as any[]) {
    m[r.date] ||= {}
    m[r.date][k(r)] = (m[r.date][k(r)] || 0) + v(r)
  }
  return Object.entries(m).map(([date, cats]) => ({ date, categories: cats }))
}
