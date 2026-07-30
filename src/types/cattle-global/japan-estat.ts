/**
 * Japan e-Stat API 数据类型定义
 * ===================
 * 对应后端 adapter: japan_estat.py
 * 数据来源: e-Stat API v3.0 (MAFF 畜产统计)
 */

// ── e-Stat 屠宰统计 ──

/** 牛屠宰统计（japan_estat_slaughter 表） */
export interface JapanEstatSlaughterItem {
  id?: number
  date: string
  /** 地域（全国 / 都道府県） */
  area: string
  /** 类别（肉用牛 / 乳用牛 / 計 等） */
  category: string
  /** 屠宰头数 */
  head_count: number
  /** 胴体重量 (kg) */
  carcass_weight_kg: number
  inserted_at?: string
}

// ── e-Stat 生产统计 ──

/** 牛肉生产统计（japan_estat_production 表） */
export interface JapanEstatProductionItem {
  id?: number
  date: string
  area: string
  category: string
  /** 产量 (kg) */
  production_kg: number
  /** 屠宰头数 */
  head_count?: number
  inserted_at?: string
}

// ── e-Stat 价格统计 ──

/** 牛肉价格统计（japan_estat_price 表） */
export interface JapanEstatPriceItem {
  id?: number
  date: string
  area: string
  category: string
  /** 每公斤价格 (JPY) */
  price_jpy_per_kg: number
  /** 每头价格 (JPY) */
  price_jpy_per_head?: number
  inserted_at?: string
}

// ── e-Stat 存栏统计 ──

/** 牛存栏统计（japan_estat_inventory 表） */
export interface JapanEstatInventoryItem {
  id?: number
  date: string
  area: string
  category: string
  /** 存栏头数 */
  head_count: number
  inserted_at?: string
}

// ── e-Stat 贸易统计 ──

/** 牛肉贸易统计（japan_estat_trade 表） */
export interface JapanEstatTradeItem {
  id?: number
  date: string
  /** 流向：import / export */
  flow: string
  /** 贸易伙伴 */
  partner: string
  /** 产品描述 */
  product: string
  /** 数量 (kg) */
  quantity_kg: number
  /** 价值 (JPY) */
  value_jpy: number
  inserted_at?: string
}

// ── e-Stat 聚合数据（按时间聚合的多维度数据）──

/** Japan e-Stat 多指标时间序列点 */
export interface JapanEstatTimeSeriesPoint {
  date: string
  area: string
  /** 按 category 分组的值 */
  categories: Record<string, number>
}

/** Japan e-Stat 多指标价格序列 */
export interface JapanEstatPriceSeries {
  /** 指标名称（如：和牛枝肉価格 / 乳用牛枝肉価格） */
  name: string
  /** 价格数据点 */
  data: Array<{ date: string; value: number }>
  /** 单位 */
  unit: string
  /** 频率 */
  frequency: string
  /** 来源 */
  source: string
}

/** Japan e-Stat 屠宰堆叠数据 */
export interface JapanEstatSlaughterStack {
  date: string
  /** 按品类堆叠：肉用牛 / 乳用牛 / 計 */
  wagyu: number
  dairy: number
  total: number
}
