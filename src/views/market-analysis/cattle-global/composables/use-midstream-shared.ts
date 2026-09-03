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
  /** 标题旁角标（如"源停更"），可选；ChartTableCard badge prop 展示 */
  badge?: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  m: any
  h: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  o: ComputedRef<any>
  e?: {
    v: 'db-missing' | 'source-uncovered' | 'cross-source' | 'insufficient-data' | 'no-plan'
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export function groupStack(arr: { date: string }[], k: (x: any) => string, v: (x: any) => number) {
  const m: Record<string, Record<string, number>> = {}
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
  for (const r of arr as any[]) {
    m[r.date] ||= {}
    m[r.date][k(r)] = (m[r.date][k(r)] || 0) + v(r)
  }
  return Object.entries(m).map(([date, cats]) => ({ date, categories: cats }))
}
