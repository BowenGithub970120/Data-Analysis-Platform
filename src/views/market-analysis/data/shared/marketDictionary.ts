/**
 * 市场数据字典 — 跨 Tab 筛选选项排序
 *
 * 字典的颜色/标签/值已迁移至 /data-center/dict 字典系统（后端 dict_types + dict_items 表），
 * 以及前端 DictType 枚举 + DictTagColorMap。
 *
 * 本文件仅保留 tabKey → canonicalKey 映射和排序逻辑，
 * 用于将 API 动态返回的筛选选项按字典定义的顺序排列。
 */

// ==================== 类型定义 ====================

export type MarketTabKey = 'roujiaosuo' | 'beefo' | 'mooket' | 'mooket-macro'

export interface DictOptionMeta {
  value: string
  label: string
  color?: 'success' | 'warning' | 'danger' | 'info' | 'primary' | ''
  sort: number
}

export interface DictFieldDef {
  canonicalKey: string
  label: string
  tabs: MarketTabKey[]
  tabKeyMap: Partial<Record<MarketTabKey, string>>
  options: DictOptionMeta[]
}

// ==================== 字典定义 ====================

/**
 * 9 个跨 Tab 共享字段的排序/映射定义
 * - 4 个三 Tab 共享：productCategory, supplyType, origin, factoryCode
 * - 2 个必孚+牧集共享：part, feedingMode
 * - 3 个新增 (v1.2)：currencyType, grade, priceType
 */
export const MARKET_DICTIONARY: DictFieldDef[] = [
  {
    canonicalKey: 'productCategory',
    label: '产品分类',
    tabs: ['roujiaosuo', 'beefo', 'mooket', 'mooket-macro'],
    tabKeyMap: {
      roujiaosuo: 'categories',
      beefo: 'productCategories',
      mooket: 'productCategories',
      'mooket-macro': 'productCategories'
    },
    options: [
      { value: '牛产品', label: '牛产品', sort: 1 },
      { value: '牛', label: '牛', sort: 2 },
      { value: '猪产品', label: '猪产品', sort: 3 },
      { value: '猪', label: '猪', sort: 4 },
      { value: '羊产品', label: '羊产品', sort: 5 },
      { value: '羊', label: '羊', sort: 6 },
      { value: '禽产品', label: '禽产品', sort: 7 },
      { value: '其他', label: '其他', sort: 99 }
    ]
  },
  {
    canonicalKey: 'supplyType',
    label: '供货类型',
    tabs: ['roujiaosuo', 'beefo', 'mooket'],
    tabKeyMap: { roujiaosuo: 'supplyTypes', beefo: 'supplyTypes', mooket: 'supplyTypes' },
    options: [
      { value: '现货', label: '现货', sort: 1 },
      { value: '期货', label: '期货', sort: 2 },
      { value: '远期现货', label: '远期现货', sort: 3 },
      { value: '其他', label: '其他', sort: 99 }
    ]
  },
  {
    canonicalKey: 'origin',
    label: '产地',
    tabs: ['roujiaosuo', 'beefo', 'mooket'],
    tabKeyMap: { roujiaosuo: 'locations', beefo: 'locations', mooket: 'origins' },
    options: [
      { value: '巴西', label: '巴西', sort: 1 },
      { value: '澳大利亚', label: '澳大利亚', sort: 2 },
      { value: '乌拉圭', label: '乌拉圭', sort: 3 },
      { value: '阿根廷', label: '阿根廷', sort: 4 },
      { value: '新西兰', label: '新西兰', sort: 5 },
      { value: '美国', label: '美国', sort: 6 },
      { value: '加拿大', label: '加拿大', sort: 7 },
      { value: '智利', label: '智利', sort: 8 },
      { value: '哥斯达黎加', label: '哥斯达黎加', sort: 9 },
      { value: '尼加拉瓜', label: '尼加拉瓜', sort: 10 },
      { value: '墨西哥', label: '墨西哥', sort: 11 },
      { value: '中国', label: '中国', sort: 12 }
    ]
  },
  {
    canonicalKey: 'factoryCode',
    label: '厂号',
    tabs: ['roujiaosuo', 'beefo', 'mooket'],
    tabKeyMap: { roujiaosuo: 'factoryNumbers', beefo: 'factoryNumbers', mooket: 'factoryCodes' },
    options: []
  },
  {
    canonicalKey: 'part',
    label: '部位',
    tabs: ['beefo', 'mooket'],
    tabKeyMap: { beefo: 'parts', mooket: 'productNames' },
    options: []
  },
  {
    canonicalKey: 'feedingMode',
    label: '饲养方式',
    tabs: ['beefo', 'mooket'],
    tabKeyMap: { beefo: 'feedingMethods', mooket: 'feedingModes' },
    options: [
      { value: '草饲', label: '草饲', sort: 1 },
      { value: '谷饲', label: '谷饲', sort: 2 },
      { value: '草谷混合', label: '草谷混合', sort: 3 },
      { value: '其他', label: '其他', sort: 99 }
    ]
  },
  // ── v1.2 新增 ────────────────────────────────────────────────────────────
  {
    canonicalKey: 'currencyType',
    label: '货币类型',
    tabs: ['beefo', 'mooket'],
    tabKeyMap: { beefo: 'currencyTypes', mooket: 'currencyTypes' },
    options: [
      { value: 'CNY', label: '人民币', sort: 1 },
      { value: 'USD', label: '美元', sort: 2 },
      { value: 'EUR', label: '欧元', sort: 3 },
      { value: 'BRL', label: '巴西雷亚尔', sort: 4 },
      { value: 'AUD', label: '澳元', sort: 5 },
      { value: 'NZD', label: '新西兰元', sort: 6 },
      { value: 'ARS', label: '阿根廷比索', sort: 7 },
      { value: 'UYU', label: '乌拉圭比索', sort: 8 },
      { value: 'CAD', label: '加元', sort: 9 },
      { value: 'MXN', label: '墨西哥比索', sort: 10 },
      { value: 'CLP', label: '智利比索', sort: 11 },
      { value: 'OTHER', label: '其他', sort: 99 }
    ]
  },
  {
    canonicalKey: 'grade',
    label: '等级',
    tabs: ['beefo'],
    tabKeyMap: { beefo: 'grades' },
    options: [
      { value: 'A', label: 'A级', sort: 1 },
      { value: 'B', label: 'B级', sort: 2 },
      { value: 'C', label: 'C级', sort: 3 },
      { value: 'OTHER', label: '其他', sort: 99 }
    ]
  },
  {
    canonicalKey: 'priceType',
    label: '价格类型',
    tabs: ['mooket', 'mooket-macro'],
    tabKeyMap: { mooket: 'priceTypes', 'mooket-macro': 'macroPriceTypes' },
    options: [
      { value: 'CIF', label: '到岸价', sort: 1 },
      { value: 'FOB', label: '离岸价', sort: 2 },
      { value: 'SPOT', label: '现货价', sort: 3 },
      { value: 'FUTURES', label: '期货价', sort: 4 },
      { value: 'OTHER', label: '其他', sort: 99 }
    ]
  }
]

// ==================== 查询索引 ====================

const byTabKey = new Map<string, DictFieldDef>()
for (const def of MARKET_DICTIONARY) {
  for (const [, tabKey] of Object.entries(def.tabKeyMap)) {
    if (tabKey) byTabKey.set(tabKey, def)
  }
}

// ==================== 排序工具 ====================

/**
 * 将 API 动态选项与字典排序合并
 * - 字典中有排序的排前面
 * - API 中有但字典没有的，追加到末尾
 */
function mergeOptionsWithDict(tabKey: string, apiOptions: string[]): DictOptionMeta[] {
  const def = byTabKey.get(tabKey)
  if (!def || def.options.length === 0) {
    return apiOptions.map((v, i) => ({ value: v, label: v, sort: i }))
  }

  const _dictMap = new Map(def.options.map((o) => [o.value, o]))
  const result: DictOptionMeta[] = []

  const sortedDict = def.options
    .filter((o) => apiOptions.includes(o.value))
    .sort((a, b) => a.sort - b.sort)
  result.push(...sortedDict)

  const dictValues = new Set(def.options.map((o) => o.value))
  for (const v of apiOptions) {
    if (!dictValues.has(v)) {
      result.push({ value: v, label: v, sort: 100 + result.length })
    }
  }

  return result
}

/**
 * 排序：字典中有排序定义的排前面，其余保持 API 原序
 * 返回纯字符串数组（兼容现有 filter options）
 */
export function sortOptionsWithDict(tabKey: string, apiOptions: string[]): string[] {
  return mergeOptionsWithDict(tabKey, apiOptions).map((o) => o.value)
}
