/**
 * FAO item 字典（统一维护）
 * ===================
 * FAO 牛肉/奶品价格表 `fao_prices.item` 字段的中文展示名映射。
 *
 * 维护原则：
 *   - 多个国家面板共用同一份字典，避免「巴西/阿根廷/Uruguay 等面板各写一份」
 *   - 未命中 key 时回退原字符串（不报错，便于新数据上线）
 *   - 新增 item 时统一在此处追加；不允许在 country-aggregator / 组件内
 *     再写第二份 `itemDisplayName` / `translateFaoItem`
 *
 * 巴西 `aggregateBrazilData` 与阿根廷 `ArgentinaDashboard.vue` 都引用此模块。
 */

export interface FaoItemDict {
  /** 中文展示名（直接用作 ECharts series.name 与图例） */
  displayName: string
}

/** 内置条目：覆盖 `fao_prices.item` 中已知的牛肉/奶品品类 */
export const FAO_ITEM_DICT: Record<string, FaoItemDict> = {
  'Meat of cattle with the bone, fresh or chilled': { displayName: '牛肉 (主项)' },
  'Meat of cattle with the bone, fresh or chilled (biological)': {
    displayName: '牛肉 (biological)'
  },
  'Meat of cattle, boneless (beef & veal)': { displayName: '去骨牛肉' },
  'Meat, Total': { displayName: '肉类总计' },
  'Raw milk of cattle': { displayName: '生鲜牛奶' },
  'Meat of pig with the bone, fresh or chilled': { displayName: '带骨猪肉(鲜冷)' },
  'Meat of pig with the bone, fresh or chilled (biological)': {
    displayName: '带骨猪肉(鲜冷,有机)'
  },
  'Meat of chickens, fresh or chilled': { displayName: '鸡肉(鲜冷)' },
  'Meat of chickens, fresh or chilled (biological)': { displayName: '鸡肉(鲜冷,有机)' },
  'Meat of sheep, fresh or chilled': { displayName: '羊肉(鲜冷)' },
  'Meat of sheep, fresh or chilled (biological)': { displayName: '羊肉(鲜冷,有机)' },
  'Meat of goat, fresh or chilled (biological)': { displayName: '山羊肉(鲜冷,有机)' },
  'Meat of rabbits and hares, fresh or chilled': { displayName: '兔肉(鲜冷)' },
  'Meat of rabbits and hares, fresh or chilled (biological)': { displayName: '兔肉(鲜冷,有机)' },
  'Horse meat, fresh or chilled': { displayName: '马肉(鲜冷)' },
  'Horse meat, fresh or chilled (biological)': { displayName: '马肉(鲜冷,有机)' }
}

/**
 * 解析 FAO item 的中文展示名；未命中则回退原字符串。
 * @param item 原始 item 字段（英文）
 * @returns 中文展示名；若字典未命中则返回原 item
 */
export function resolveFaoItemName(item: string): string {
  return FAO_ITEM_DICT[item]?.displayName ?? item
}
