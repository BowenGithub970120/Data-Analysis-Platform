/**
 * 澳大利亚 / 新西兰专属图表数据类型
 *
 * 从 types/cattle-global/country.ts（1074 行单体）按国别/主题拆分而来。
 * 原文件退化为 barrel（export *），对外类型 API 完全不变。
 */

import type { PricePoint } from '../common'

export interface StateMeatProdItem {
  date: string
  state: string
  value: number
}

/** 出口价格指数多指标（澳大利亚）—— 1989-至今 季度 */
export interface AusPriceIdxItem {
  date: string
  index: string
  value: number
}

/** AUS 屠宰 vs 肉产双线数据 */
export interface AusSlaughterVsMeatSeries {
  slaughter: { name: string; data: PricePoint[] }
  production: { name: string; data: PricePoint[] }
}

/** 屠宰按畜种/地区（新西兰）—— 周度 × type × area */
export interface NzSlaughterItem {
  date: string
  type: string
  area: string
  thisperiod: number
}

/** 欧盟肉品产量多指标 —— year × meat_zh */
