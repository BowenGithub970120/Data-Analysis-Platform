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

// ── 牛肉价格数据点 ──

/** Agridata 牛肉价格单条记录 */
export interface AgridataBeefPrice {
  id: number
  /** 成员国代码，如 "EU", "DE", "FR" */
  member_state_code: string
  /** 成员国名称，如 "European Union", "Germany" */
  member_state_name: string
  /** 产品类别：'liveAnimals' 活牛 / 'carcasses' 胴体 */
  product_category: 'liveAnimals' | 'carcasses'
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
