/**
 * Agridata EU 相关 TypeScript 类型定义
 * =====================================
 * 对应后端 Agridata API（api.tech.ec.europa.eu/agrifood）的牛肉价格、
 * 谷物价格等数据，用于前端 EU Tab 三段图表展示（S1 饲料段 / S2 养殖段 / S3 屠宰段）。
 *
 * 数据源：后端 SQLite cattle_europe.db
 *   - agridata_beef_prices   — 牛肉价格（活牛 + 胴体）
 *   - agridata_cereals_prices — 谷物价格（小麦/玉米/大麦等）
 */

import type { PriceSeries } from '@/types/cattle-global'

// ── 牛肉价格数据点 ──

/** Agridata 牛肉价格单条记录 */
export interface AgridataBeefPrice {
  id: number
  /** 成员国代码，如 "EU", "DE", "FR" */
  member_state_code: string
  /** 成员国名称，如 "European Union", "Germany" */
  member_state_name: string
  /** 产品类别：'liveAnimals' 活牛 / 'carcasses' 胴体 / 'Young bulls' 等细分 */
  product_category: string
  /** 产品名称，如 "Adult male indicative price", "Young cattle" */
  product_name: string
  /** 价格起始日期 (YYYY-MM-DD) */
  begin_date: string
  /** 价格结束日期 (YYYY-MM-DD)，可能为 null */
  end_date: string | null
  /** 价格（€/100Kg） */
  price: number
  /** 货币单位 */
  price_currency: string
  /** 价格单位 */
  price_unit: string
  /** 入库时间 */
  created_at: string
}

// ── 谷物价格数据点 ──

/** Agridata 谷物价格单条记录 */
export interface AgridataCerealPrice {
  id: number
  /** 成员国代码 */
  member_state_code: string
  /** 成员国名称 */
  member_state_name: string
  /** 谷物名称，如 "Wheat", "Maize", "Barley", "Feed wheat" */
  product_name: string
  /** 价格起始日期 (YYYY-MM-DD) */
  begin_date: string
  /** 价格结束日期 (YYYY-MM-DD) */
  end_date: string | null
  /** 价格（€/tonne） */
  price: number
  /** 货币单位 */
  price_currency: string
  /** 价格单位 */
  price_unit: string
  /** 市场名称 */
  market_name: string | null
  /** 阶段名称 */
  stage_name: string | null
  /** 周编号 */
  week_number: number | null
  /** 入库时间 */
  created_at: string
}

// ── 猪肉价格数据点（P1 预留） ──

/** Agridata 猪肉价格单条记录（P1 预留） */
export interface AgridataPigmeatPrice {
  id: number
  member_state_code: string
  member_state_name: string
  product_category: string
  product_name: string
  begin_date: string
  end_date: string | null
  price: number
  price_currency: string
  price_unit: string
  created_at: string
}

// ── 羊肉价格数据点（P1 预留） ──

/** Agridata 羊肉价格单条记录（P1 预留） */
export interface AgridataSheepPrice {
  id: number
  member_state_code: string
  member_state_name: string
  product_category: string
  product_name: string
  begin_date: string
  end_date: string | null
  price: number
  price_currency: string
  price_unit: string
  created_at: string
}

// ── 堆积图系列数据 ──

/**
 * Agridata 堆积图系列（按成员国分组）。
 *
 * 每个系列对应一个成员国的价格时序数据，
 * 由 extractors-agridata.ts 中的 extractor 函数从原始数据生成。
 */
export interface AgridataStackedSeries {
  /** 系列名称（member_state_code，如 "EU", "DE", "FR"） */
  name: string
  /** 数据点数组，每项为 [date, price] 元组 */
  data: [string, number][]
}

// ── 乳制品按产品分组 ──

/**
 * 乳制品按产品分组的系列数据。
 *
 * 每个产品（如 BUTTER, SMP, WMP）对应一组按成员国分线的 PriceSeries。
 * 用于前端产品选择器 + 多线趋势图展示。
 */
export interface DairyProductGroup {
  /** 产品原始名称（如 "BUTTER", "Raw milk"） */
  productName: string
  /** 产品中文标签（如 "黄油", "原料奶"） */
  productLabel: string
  /** 各成员国的价格时序系列 */
  series: PriceSeries[]
}

// ── API 响应格式 ──

/**
 * Agridata 相关 API 的通用响应格式。
 * 后端 DDD 通用端点返回 { success, data, total }。
 */
export interface AgridataApiResponse<T> {
  success: boolean
  data: T[]
  total: number
}

// ── D2: 奶制品价格数据点 ──

/** Agridata 奶制品价格单条记录 */
export interface AgridataDairyPrice {
  id?: number
  /** 价格日期 (YYYY-MM-DD)，对应后端 begin_date */
  report_date: string
  /** 产品名称，如 "Butter", "Skimmed milk powder", "Cheddar" */
  product_name: string
  /** 价格（€/100Kg），对应后端 price */
  price_eur_per_100kg?: number
  /** 后端原始价格字段 */
  price?: number
  /** 成员国代码 */
  country?: string
  /** 成员国代码（后端原始字段） */
  member_state_code?: string
  /** 成员国名称 */
  member_state_name?: string
  /** 单位 */
  unit?: string
  /** 价格单位（后端原始字段） */
  price_unit?: string
  /** 后端 begin_date */
  begin_date?: string
  /** 后端 end_date */
  end_date?: string | null
}

/** Agridata 原料奶价格单条记录 */
export interface AgridataRawMilkPrice {
  id?: number
  /** 价格日期 (YYYY-MM-DD)，对应后端 begin_date */
  report_date: string
  /** 成员国代码/名称 */
  country: string
  /** 价格（€/100Kg），对应后端 price */
  price_eur_per_100kg?: number
  /** 后端原始价格字段 */
  price?: number
  /** 是否为有机奶 */
  organic?: boolean
  /** 脂肪含量 (%) */
  fat_content?: number
  /** 蛋白质含量 (%) */
  protein_content?: number
  /** 成员国代码（后端原始字段） */
  member_state_code?: string
  /** 成员国名称 */
  member_state_name?: string
  /** 产品名称 */
  product_name?: string
  /** 价格单位（后端原始字段） */
  price_unit?: string
  /** 后端 begin_date */
  begin_date?: string
  /** 后端 end_date */
  end_date?: string | null
}
