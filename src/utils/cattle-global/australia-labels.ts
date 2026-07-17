/**
 * Australia Dashboard — 翻译字典
 *
 * 提供 MLA 活牛价格指标、拍卖场、出口目的国、肉种类别、交易类型的中文翻译映射。
 */

/** MLA 活牛价格指标 → 中文 */
export const MLA_INDICATOR_LABELS: Record<string, string> = {
  // 核心牛指标
  'Eastern Young Cattle Indicator': '东部幼牛指标 (EYCI)',
  'Western Young Cattle Indicator': '西部幼牛指标 (WYCI)',
  'Online Young Cattle Indicator': '线上幼牛指标 (OYCI)',
  'National Young Cattle Indicator': '全国幼牛指标 (NYCI)',
  'National Feeder Steer Indicator': '全国育肥阉牛指标',
  'National Heavy Steer Indicator': '全国重型阉牛指标',
  'National Processor Cow Indicator': '全国加工母牛指标',
  'National Feeder Heifer Indicator': '全国育肥小母牛指标',
  'National Heavy Dairy Cow Indicator': '全国重型乳用母牛指标',
  'National Restocker Yearling Steer Indicator': '全国补栏一岁阉牛指标',
  'National Restocker Yearling Heifer Indicator': '全国补栏一岁小母牛指标',
  // 非牛指标（不显示但保留翻译）
  'National Trade Lamb Indicator': '全国贸易羔羊指标',
  'National Restocker Lamb Indicator': '全国补栏羔羊指标',
  'National Mutton Indicator': '全国羊肉指标',
  'National Light Lamb Indicator': '全国轻型羔羊指标',
  'National Heavy Lamb Indicator': '全国重型羔羊指标',
  'National Merino Lamb Indicator': '全国美利奴羔羊指标',
  'Online Lamb Indicator': '线上羔羊指标',
  'Online Sheep Indicator': '线上绵羊指标',
  // 短名兼容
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
  'South Korea': '韩国',
  USA: '美国',
  'Usa West Coast': '美国（西海岸）',
  'Usa East Coast': '美国（东海岸）',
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
  'Canada West Coast': '加拿大（西海岸）',
  'Canada East Coast': '加拿大（东海岸）',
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

/** 拍卖场类别（category_desc）→ 中文 */
export const MLA_YARDING_CATEGORY_LABELS: Record<string, string> = {
  Cattle: '牛',
  Sheep: '绵羊',
  Lamb: '羔羊'
}

/** MLA 牛种类别（category）→ 中文 */
export const MLA_CATEGORY_LABELS: Record<string, string> = {
  // 牛类
  Cattle: '牛',
  Calves: '犊牛',
  'Cattle (Excl. Calves)': '牛（不含犊牛）',
  'Cattle (excl. calves)': '牛（不含犊牛）',
  'Bulls, Bullocks And Steers': '公牛/阉牛',
  'Bulls, bullocks and steers': '公牛/阉牛',
  'Cows And Heifers': '母牛/小母牛',
  'Cows and heifers': '母牛/小母牛',
  Bull: '公牛',
  Cow: '母牛',
  Steer: '阉牛',
  Heifer: '小母牛',
  Vealer: '犊牛',
  'Yearling Steer': '一岁阉牛',
  'Yearling Heifer': '一岁小母牛',
  // 非牛类（不显示但保留翻译）
  Sheep: '绵羊',
  Pigs: '猪',
  Lambs: '羔羊',
  Chickens: '鸡',
  'Total Red Meat': '红肉总计'
}

/** MLA 屠宰类型（report_type）→ 中文 */
export const MLA_SLAUGHTER_TYPE_LABELS: Record<string, string> = {
  屠宰: '屠宰量',
  产量: '产量'
}

/** 全球牛价 ISO 国家码 → 中文 */
export const ISO_COUNTRY_LABELS: Record<string, string> = {
  AU: '澳大利亚',
  US: '美国',
  CA: '加拿大',
  NZ: '新西兰',
  BR: '巴西',
  AR: '阿根廷',
  UY: '乌拉圭',
  EU: '欧盟',
  CN: '中国',
  JP: '日本',
  KR: '韩国',
  IN: '印度',
  ID: '印度尼西亚',
  VN: '越南',
  MY: '马来西亚',
  PH: '菲律宾',
  TH: '泰国',
  SG: '新加坡',
  SA: '沙特阿拉伯',
  AE: '阿联酋',
  GB: '英国',
  NL: '荷兰',
  FR: '法国',
  DE: '德国',
  IT: '意大利',
  MX: '墨西哥',
  CL: '智利',
  PY: '巴拉圭',
  ZA: '南非',
  RU: '俄罗斯',
  TW: '中国台湾',
  HK: '中国香港'
}

/** NLRS 物种（species_id）→ 中文 */
export const MLA_SPECIES_LABELS: Record<string, string> = {
  Bovine: '牛',
  Cattle: '牛',
  Calves: '犊牛',
  BOV: '牛',
  Ovine: '羊',
  Sheep: '绵羊',
  Lambs: '羔羊',
  OVI: '羊',
  Caprine: '山羊',
  Goat: '山羊',
  CAP: '山羊'
}
