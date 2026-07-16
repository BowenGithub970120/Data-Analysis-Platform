/**
 * Australia Dashboard — 翻译字典
 *
 * 提供 MLA 活牛价格指标、拍卖场、出口目的国、肉种类别、交易类型的中文翻译映射。
 */

/** MLA 活牛价格指标 → 中文 */
export const MLA_INDICATOR_LABELS: Record<string, string> = {
  EYCI: '东部幼牛指标 (EYCI)',
  WYCI: '西部幼牛指标 (WYCI)',
  NRSI: '全国育肥牛指标 (NRSI)',
  'Feeder Steer': '育肥阉牛',
  'Heavy Steer': '重型阉牛',
  'Medium Cow': '中型母牛',
  'Trade Steer': '贸易阉牛',
  'Vealer Steer': '犊牛阉牛',
  'Restocker Yearling Steer': '补栏一岁阉牛',
  'Feeder Heifer': '育肥小母牛',
  'Trade Heifer': '贸易小母牛',
  'Heavy Heifer': '重型小母牛',
  'Restocker Yearling Heifer': '补栏一岁小母牛',
  'Medium Steer': '中型阉牛',
  'Light Steer': '轻型阉牛',
  Bull: '公牛',
  'Feeder Cow': '育肥母牛',
  'Restocker Cow': '补栏母牛',
  'Heavy Bull': '重型公牛'
}

/** MLA 拍卖场 ID → 中文名称 */
export const MLA_SALEYARD_LABELS: Record<string, string> = {
  FOR: '福布斯',
  ADP: '阿德莱德',
  SHE: '谢珀顿',
  DUB: '达博',
  WAG: '沃加沃加',
  TAM: '塔姆沃思',
  CAS: '卡西诺',
  GUN: '冈尼达',
  CTL: '中央台地',
  NLR: '北部河流'
}

/** MLA 州名缩写 → 中文 */
export const MLA_STATE_LABELS: Record<string, string> = {
  NSW: '新南威尔士州',
  VIC: '维多利亚州',
  QLD: '昆士兰州',
  SA: '南澳大利亚州',
  WA: '西澳大利亚州',
  TAS: '塔斯马尼亚州',
  NT: '北领地',
  ACT: '澳大利亚首都领地'
}

/** MLA 出口目的国 → 中文 */
export const MLA_COUNTRY_LABELS: Record<string, string> = {
  China: '中国',
  Japan: '日本',
  Korea: '韩国',
  USA: '美国',
  Indonesia: '印度尼西亚',
  Vietnam: '越南',
  Malaysia: '马来西亚',
  Philippines: '菲律宾',
  'Saudi Arabia': '沙特阿拉伯',
  UAE: '阿联酋',
  Taiwan: '中国台湾',
  'Hong Kong': '中国香港',
  Singapore: '新加坡',
  Thailand: '泰国',
  Canada: '加拿大',
  UK: '英国',
  Netherlands: '荷兰',
  France: '法国',
  Germany: '德国',
  Italy: '意大利'
}

/** MLA 肉种类别 → 中文 */
export const MLA_MEAT_TYPE_LABELS: Record<string, string> = {
  'Beef And Veal': '牛肉及犊牛肉',
  Beef: '牛肉',
  Veal: '犊牛肉',
  Offal: '内脏',
  'Live Cattle': '活牛',
  Lamb: '羔羊肉',
  Mutton: '羊肉',
  Sheepmeat: '绵羊肉',
  Goat: '山羊肉'
}

/** MLA 交易类型 → 中文 */
export const MLA_TRANX_TYPE_LABELS: Record<string, string> = {
  prime: '优质',
  store: '育肥',
  export: '出口'
}
