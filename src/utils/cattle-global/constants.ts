/**
 * 美国养牛州共享常量
 *
 * USDA NASS 2024 Beef Cow Top 13 + CO（关键育肥州） + WY（大牧区州）
 * 用于 PastureNassSection / PasturePdsiSection 等牧区相关组件。
 */
export const US_CATTLE_STATE_NAMES: Record<string, string> = {
  TX: '德克萨斯',
  OK: '俄克拉荷马',
  MO: '密苏里',
  NE: '内布拉斯加',
  SD: '南达科他',
  KS: '堪萨斯',
  MT: '蒙大拿',
  KY: '肯塔基',
  FL: '佛罗里达',
  ND: '北达科他',
  AR: '阿肯色',
  TN: '田纳西',
  IA: '爱荷华',
  CO: '科罗拉多',
  WY: '怀俄明'
}

/**
 * 全球8大牧区英文名 → 中文名映射
 *
 * 数据库存储的是英文下划线格式（如 argentina_pampas），
 * 前端展示时通过此映射表转换为中文。
 */
export const REGION_NAME_MAP: Record<string, string> = {
  brazil_cerrado: '巴西中西部',
  argentina_pampas: '阿根廷潘帕斯',
  australia_qld: '澳大利亚东部',
  australia_nsw: '澳大利亚南部',
  us_central: '北美大平原',
  uruguay: '乌拉圭',
  paraguay: '巴拉圭',
  europe_france: '欧洲西部'
}
