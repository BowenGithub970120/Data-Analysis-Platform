/**
 * 产业链分类器
 * ==================
 * 将每张数据表按名称+字段名启发式分类到 上游/中游/下游
 *
 * 上游：饲料/原料/气候（影响养殖业成本和产量）
 * 中游：养殖/存栏/屠宰（生产环节）
 * 下游：加工/价格/进出口（流通和交易）
 *
 * 用法：
 *   const { chain, subcategory, label } = classifyTable('brazil', 'cepea_precos', [])
 *   // => { chain: 'downstream', subcategory: 'price', label: '价格' }
 */

export type ChainType = 'upstream' | 'midstream' | 'downstream'
export type ChainSubcategory =
  | 'climate' // 上游 - 气候
  | 'feed' // 上游 - 饲料/原料
  | 'byproduct' // 上游 - 副业/替代蛋白
  | 'inventory' // 中游 - 存栏
  | 'slaughter' // 中游 - 屠宰
  | 'production' // 中游 - 产量
  | 'industry' // 中游 - 行业指标
  | 'price' // 下游 - 现货/期货
  | 'export' // 下游 - 出口/贸易
  | 'wholesale' // 下游 - 批发
  | 'retail' // 下游 - 零售/消费
  | 'global' // 下游 - 全球贸易
  | 'other'

export interface ChainInfo {
  chain: ChainType
  subcategory: ChainSubcategory
  label: string
  /** 优先级（数字越小越靠前） */
  order: number
}

// ── 气候表（白名单）────────────────────────────────────
const CLIMATE_TABLES = new Set([
  'nasa_gistemp',
  'oni',
  'soi',
  'ao_aao',
  'atl_sst',
  'ea_wr',
  'iod',
  'mei',
  'mjo_vp200',
  'nao',
  'nino_sst',
  'nino_weekly',
  'olr',
  'pac_warmpool',
  'pdo',
  'qbo',
  'teleconn',
  'tna_tsa',
  'tni',
  'whwp'
])

// ── 分类规则 ────────────────────────────────────────────
const RULES: Array<{
  chain: ChainType
  subcategory: ChainSubcategory
  label: string
  order: number
  match: (source: string, table: string, cols: string[]) => boolean
}> = [
  // ── 上游：气候 ──
  {
    chain: 'upstream',
    subcategory: 'climate',
    label: '气候指数',
    order: 1,
    match: (_s, t) => CLIMATE_TABLES.has(t)
  },

  // ── 上游：饲料/原料 ──
  {
    chain: 'upstream',
    subcategory: 'feed',
    label: '饲料原料',
    order: 2,
    match: (_s, t) => /crop_acreage|seed_crush|grain|corn|soy|meal|feed/i.test(t)
  },

  // ── 上游：副业（猪/羊/温室）──
  {
    chain: 'upstream',
    subcategory: 'byproduct',
    label: '副业',
    order: 3,
    match: (_s, t) => /hog|sheep/i.test(t)
  },

  // ── 中游：存栏 ──
  {
    chain: 'midstream',
    subcategory: 'inventory',
    label: '存栏',
    order: 4,
    match: (_s, t) =>
      /inventory|stocks|herd|livestock|cattle_supply|calf_crop|cattle_cows|cattle_heifers|cattle_inshipments|cattle_marketings|cattle_operations|cattle_steers|cattle_feeding|feeder_supply|heifers_herd|cattle_all_inventory|cattle_inventory|nz_livestock/.test(
        t
      )
  },

  // ── 中游：屠宰 ──
  {
    chain: 'midstream',
    subcategory: 'slaughter',
    label: '屠宰',
    order: 5,
    match: (_s, t) =>
      /faena|slaughter|abate|abqu|abpe|nz_weekly_slaughter|usda_livestock_slaughter|usda_slaughter_/.test(
        t
      )
  },

  // ── 中游：产量（肉/奶/加工）──
  {
    chain: 'midstream',
    subcategory: 'production',
    label: '产量',
    order: 6,
    match: (_s, t) =>
      /meat_prod|milk_prod|meat_stats|meat_supply|usda_meat_supply|nass_cattle|euro_meat_prod|usda_weekly_meat_production|ipcva_production|usda_dairy/.test(
        t
      )
  },

  // ── 中游：行业指标 ──
  {
    chain: 'midstream',
    subcategory: 'industry',
    label: '行业指标',
    order: 7,
    match: (_s, t) =>
      /indicators|industry_indicators|monthly_summary|magyp_monthly_summary|senasa_crns|senasa_carne_rubro|senasa_lacteos|senasa_carne_pais|inac_monthly_slaughter|inac_monthly_weights|inac_annual_slaughter|inac_weekly_dressing|euro_milk|euro_meat_prod/.test(
        t
      )
  },

  // ── 下游：价格 ──
  {
    chain: 'downstream',
    subcategory: 'price',
    label: '价格',
    order: 8,
    match: (_s, t) =>
      /price|precio|gancho|pie|bgi_futures|cepea|ipcva_precios|ipcva_consumer|ipcva_avg_weights|b3_bgi|fao_prices|usda_wholesale_prices|usda_livestock_prices|statcan_livestock_value_per_head|statcan_farm_product_prices|aus_export_price_idx|inac_precios|magyp_mercosur_price|magyp_international_price|ipea_deral|ipea_ifs/.test(
        t
      )
  },

  // ── 下游：出口/贸易 ──
  {
    chain: 'downstream',
    subcategory: 'export',
    label: '进出口',
    order: 9,
    match: (_s, t) => /export|destino|mercado|comtrade|exportador|producto/.test(t)
  },

  // ── 下游：全球贸易 ──
  {
    chain: 'downstream',
    subcategory: 'global',
    label: '全球贸易',
    order: 10,
    match: (_s, t) => /comtrade|fao_prices/.test(t)
  }
]

/**
 * 分类单张表
 */
export function classifyTable(source: string, table: string, columns: string[] = []): ChainInfo {
  const cols = columns.map((c) => c.toLowerCase())
  for (const rule of RULES) {
    if (rule.match(source, table, cols)) {
      return {
        chain: rule.chain,
        subcategory: rule.subcategory,
        label: rule.label,
        order: rule.order
      }
    }
  }

  // 默认：按 source 推断
  if (source === 'climate') {
    return { chain: 'upstream', subcategory: 'climate', label: '气候', order: 1 }
  }
  if (source === 'fao' || source === 'comtrade') {
    return { chain: 'downstream', subcategory: 'global', label: '全球', order: 10 }
  }

  return { chain: 'midstream', subcategory: 'other', label: '其他', order: 99 }
}

/**
 * 批量分类
 */
export function classifyTables(
  items: Array<{ source: string; table: string; columns?: string[] }>
): Array<{
  source: string
  table: string
  info: ChainInfo
}> {
  return items.map((it) => ({
    source: it.source,
    table: it.table,
    info: classifyTable(it.source, it.table, it.columns || [])
  }))
}

/**
 * 排序：上游 → 中游 → 下游
 */
export function sortByChain<T extends { info: ChainInfo }>(items: T[]): T[] {
  return [...items].sort((a, b) => a.info.order - b.info.order)
}

/**
 * 产业链标签映射（UI 用）
 */
export const CHAIN_LABELS: Record<ChainType, string> = {
  upstream: '🔼 上游（饲料/原料/气候）',
  midstream: '⛓ 中游（养殖/存栏/屠宰）',
  downstream: '⛓ 下游（加工/价格/进出口）'
}

export const CHAIN_SHORT_LABELS: Record<ChainType, string> = {
  upstream: '上游',
  midstream: '中游',
  downstream: '下游'
}

export const SUBCATEGORY_LABELS: Record<ChainSubcategory, string> = {
  climate: '气候',
  feed: '饲料',
  byproduct: '副业',
  inventory: '存栏',
  slaughter: '屠宰',
  production: '产量',
  industry: '行业',
  price: '价格',
  export: '进出口',
  wholesale: '批发',
  retail: '零售',
  global: '全球',
  other: '其他'
}

/**
 * 产业链顺序（用于分组显示）
 */
export const CHAIN_ORDER: ChainType[] = ['upstream', 'midstream', 'downstream']
