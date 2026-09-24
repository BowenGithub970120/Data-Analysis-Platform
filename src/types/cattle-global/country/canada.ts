/**
 * 加拿大专属图表数据类型（农场产品价格 / 按国别存栏）
 *
 * 从 types/cattle-global/country.ts（1074 行单体）按国别/主题拆分而来。
 * 原文件退化为 barrel（export *），对外类型 API 完全不变。
 */

import type { PricePoint } from '../common'

export interface FarmPriceSeries {
  name: string
  data: PricePoint[]
  unit: string
}

/** 牛只按州/省存栏（USA 50 州 / Canada 13 省）—— 已存在 inventoryByCountry，这里显式复用 */
export type InventoryByCountryItem = { date: string; geo: string; head: number }

/** 奶业年度（USA）—— 多指标按年 */
