/**
 * use-midstream-cards.ts — Barrel re-export（原 742 行已拆分为 3 个独立 composable）
 *
 * 拆分后的文件：
 *   use-slaughter-charts.ts  — 屠宰量、周度屠宰、出肉率相关图表
 *   use-production-charts.ts — 产量、加工量、奶业、价格相关图表
 *   use-inventory-charts.ts  — 存栏、库存、供需分类相关图表
 *   use-midstream-shared.ts   — 共享类型/工具函数
 *
 * 外部 import { useMidstreamCards } from '...' 继续可用（向后兼容）。
 * cards 顺序与原文件完全一致。
 */

import { computed, type ComputedRef, type Ref } from 'vue'
import type { CountryAggregatedData, CountryId } from '@/types/cattle-global'
import { type MidstreamCard } from './use-midstream-shared'
import { useSlaughterCards } from './use-slaughter-charts'
import { useProductionCards } from './use-production-charts'
import { useInventoryCards } from './use-inventory-charts'

export type { MidstreamCard } from './use-midstream-shared'

/** 原始 card 顺序（key 列表），保持与原 742 行文件一致 */
const ORIGINAL_ORDER = [
  'b1',
  'b2',
  'b5',
  'b3', // USA 已移除（数据与全球供需平衡表重复）
  'u1',
  'u2',
  'u3a',
  'u3b',
  'u4',
  'u6',
  'u7',
  'u8',
  'u9',
  'u11',
  'u12',
  'u13',
  'u14',
  'u15',
  'u16',
  'u17',
  'u18',
  'u19',
  'u20',
  'u21',
  'a3',
  'a4',
  'a5',
  'a6',
  'a7',
  'ca1',
  'ca2',
  'ca3',
  'ca4',
  'au1',
  'au2',
  'nz1',
  'eu1',
  'eu2',
  'a8',
  'au3',
  'nz2',
  'eu3',
  'au4',
  'au5'
]

/**
 * 中游段 cards composable（向后兼容的聚合入口）
 *
 * @param countryId 国家 ID
 * @param data 聚合数据
 * @param _loading 加载状态（未使用，保留用于未来扩展）
 * @returns cards computed ref + showU2PreviousYear ref
 */
export function useMidstreamCards(
  countryId: CountryId,
  data: CountryAggregatedData,
  _loading?: boolean
): { cards: ComputedRef<MidstreamCard[]>; showU2PreviousYear: Ref<boolean> } {
  const slaughter = useSlaughterCards(countryId, data)
  const production = useProductionCards(countryId, data)
  const inventory = useInventoryCards(countryId, data)

  const cards = computed(() => {
    const all = [...slaughter.cards.value, ...production.cards.value, ...inventory.cards.value]
    const map = new Map<string, MidstreamCard>()
    for (const card of all) map.set(card.k, card)
    // 按原始顺序排列
    return ORIGINAL_ORDER.map((k) => map.get(k)).filter(Boolean) as MidstreamCard[]
  })

  return { cards, showU2PreviousYear: slaughter.showU2PreviousYear }
}
