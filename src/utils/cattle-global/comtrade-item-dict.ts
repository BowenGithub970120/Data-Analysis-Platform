/**
 * COMTRADE item 字典（统一维护）
 * ===================
 * UN Comtrade `comtrade_trade` 表中 `hs_code` / `hs_name` / `cmd_code` / `cmd_desc`
 * 字段的中文展示名映射。
 *
 * 维护原则：
 *   - 多个国家面板共用同一份字典，避免「巴西/阿根廷/Uruguay 等面板各写一份」
 *   - 未命中 key 时回退原字符串（不报错，便于新 HS code / cmd 上线）
 *   - 新增 key 时统一在此处追加；不允许在 country-aggregator / 组件内
 *     再写第二份 `translateComtradeItem`
 *
 * 当前调用方：
 *   - `ArgentinaDashboard.vue` —— 上游/出口/进口图例
 *
 * 后续可加：
 *   - BrazilDashboard（如果其 Comtrade 图也需要中文）
 */

export interface ComtradeItemDict {
  /** 中文展示名（直接用作 ECharts series.name 与图例） */
  displayName: string
}

/** HS 2位编码 → 中文 */
const HS2_DICT: Record<string, ComtradeItemDict> = {
  '0201': { displayName: '鲜冷牛肉(0201)' },
  '0202': { displayName: '冻牛肉(0202)' },
  '0203': { displayName: '鲜冷冻猪肉(0203)' },
  '0204': { displayName: '鲜冷冻羊肉(0204)' },
  '0205': { displayName: '鲜冷冻马驴骡肉(0205)' },
  '0206': { displayName: '食用牛猪羊杂碎(0206)' },
  // 2026-09-18 起 Comtrade 抓取改用牛专属 6 位码（原 4 位 0206/4101 已弃用），以下为对应中文展示名：
  '020610': { displayName: '鲜冷藏牛杂碎(020610)' },
  '020621': { displayName: '冻牛舌(020621)' },
  '020622': { displayName: '冻牛肝(020622)' },
  '020629': { displayName: '其他冻牛杂碎(020629)' },
  '410120': { displayName: '生牛皮(牛)(410120)' },
  '0207': { displayName: '鲜冷冻禽肉(0207)' },
  '0208': { displayName: '其他鲜冷冻肉及杂碎(0208)' },
  '0209': { displayName: '未炼脂肪(0209)' },
  '0210': { displayName: '干熏盐腌肉及杂碎(0210)' },
  '1602': { displayName: '其他制作或保藏的肉(1602)' }
}

/** COMTRADE 品类全名 → 中文 */
const COMTRADE_NAME_DICT: Record<string, ComtradeItemDict> = {
  'Meat of bovine animals, fresh or chilled': { displayName: '鲜冷牛肉' },
  'Meat of bovine animals, frozen': { displayName: '冻牛肉' },
  'Meat of swine, fresh, chilled or frozen': { displayName: '鲜冷冻猪肉' },
  'Meat of sheep or goats, fresh, chilled or frozen': { displayName: '鲜冷冻羊肉' },
  'Edible offal of bovine animals, swine, sheep, goats, horses, asses, mules or hinnies, fresh, chilled or frozen':
    {
      displayName: '食用杂碎(鲜冷冻)'
    },
  'Meat and edible offal of poultry, fresh, chilled or frozen': {
    displayName: '禽肉及杂碎(鲜冷冻)'
  },
  'Meat and edible meat offal, salted, in brine, dried or smoked; edible flours and meals of meat or meat offal':
    {
      displayName: '干熏盐腌肉及食用肉粉'
    },
  'Other prepared or preserved meat, meat offal or blood': { displayName: '其他制作或保藏的肉' },
  'Bovine meat': { displayName: '牛肉' },
  'Pig meat': { displayName: '猪肉' },
  'Sheep and goat meat': { displayName: '羊肉' },
  'Poultry meat': { displayName: '禽肉' },
  'Horse meat': { displayName: '马肉' }
}

/** 合并字典：HS 编码优先匹配（4位字符串），其次全名，最后回退原值 */
const MERGED_DICT: Record<string, ComtradeItemDict> = {
  ...COMTRADE_NAME_DICT,
  ...HS2_DICT
}

/**
 * 解析 COMTRADE item 的中文展示名；未命中则回退原字符串。
 * @param item 原始字段（HS code / hs_name / cmd_desc 都可）
 * @returns 中文展示名
 */
export function resolveComtradeItemName(item: string): string {
  return MERGED_DICT[item]?.displayName ?? item
}
