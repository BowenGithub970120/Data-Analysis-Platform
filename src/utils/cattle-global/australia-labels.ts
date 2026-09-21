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

/** MLA 拍卖场 ID → 中文名称（覆盖全量 100+ 拍卖场，按州分组） */
export const MLA_SALEYARD_LABELS: Record<string, string> = {
  // ── 新南威尔士州 (NSW) ──
  ARM: '阿米代尔',
  BAT: '巴瑟斯特（2008 年关闭）',
  BOM: '邦巴拉',
  CAS: '卡西诺',
  COO: '库纳布尔',
  COR: '科罗瓦',
  COT: '库塔曼德拉',
  COW: '考拉',
  CTL: '中央台地（卡科）',
  DEL: '德利盖特',
  DEN: '德尼利奎',
  DUB: '达博',
  FIN: '芬利',
  FOR: '福布斯',
  GLE: '格伦因尼斯',
  GND: '贡达盖',
  GOU: '古尔本',
  GRI: '格里菲斯',
  GUN: '冈尼达',
  GUY: '盖拉',
  HAY: '海伊',
  INV: '因弗雷尔',
  LIS: '里斯莫尔',
  MOS: '莫斯韦尔',
  MUD: '马吉',
  NME: '纳罗迈恩',
  SCO: '斯科恩',
  SIN: '辛格尔顿',
  TAM: '塔姆沃思',
  TEN: '廷特菲尔德',
  WAG: '沃加沃加',
  WAL: '沃尔查',
  YAS: '亚斯',
  // ── 北领地 (NT) ──
  ASP: '艾丽斯斯普林斯',
  // ── 昆士兰州 (QLD) ──
  BLA: '布莱克奥尔',
  CHT: '查特斯堡',
  CHU: '锡尔弗代尔',
  CLE: '克莱蒙',
  DAL: '多尔比',
  EME: '埃默拉尔德',
  GME: '格雷斯米尔',
  LON: '朗里奇',
  MAR: '马里巴',
  MON: '蒙托',
  MOR: '莫顿',
  MUR: '默根',
  OAK: '奥基',
  ROF: '罗马（优质）',
  ROM: '罗马（育肥）',
  STA: '斯坦索普',
  TOF: '图文巴',
  TOO: '图文巴',
  TOW: '汤斯维尔',
  WAD: '旺多安',
  WAR: '沃里克',
  // ── 南澳大利亚州 (SA) ──
  ADP: '阿德莱德',
  GEP: '盖普斯克罗斯（2002 年关闭）',
  MCO: '康帕斯山',
  MIL: '米利森特',
  MOU: '芒特甘比尔',
  MPL: '普莱森特山',
  NAR: '纳拉库特',
  // ── 塔斯马尼亚州 (TAS) ──
  BOT: '博斯韦尔',
  EVA: '埃文代尔',
  KIL: '基拉法迪',
  NTS: '塔斯马尼亚北部',
  OAT: '奥特兰兹',
  POW: '鲍兰纳',
  TAV: '塔玛谷',
  TUN: '滕布里奇',
  // ── 维多利亚州 (VIC) ──
  BAL: '巴拉瑞特',
  BAN: '巴纳沃萨',
  BAR: '贝恩斯代尔',
  BEA: '贝南布拉',
  BEN: '本迪戈',
  CAM: '坎珀当',
  COL: '科拉克',
  DAN: '丹德农（1999 年关闭）',
  ECH: '埃丘卡',
  ENO: '恩赛-奥米奥',
  ENS: '恩赛',
  GEL: '杰兰塔皮',
  HAM: '汉密尔顿',
  HEF: '海菲尔德',
  HIN: '欣诺蒙吉',
  HOR: '霍舍姆',
  KOR: '科伦布拉',
  LEO: '利昂加萨',
  MTL: '莫特莱克',
  OME: '奥米奥',
  ONB: '奥米奥-贝南布拉',
  OUY: '奥延',
  PAK: '帕克纳姆',
  SAL: '赛尔',
  SHE: '谢珀顿',
  SWA: '天鹅山',
  WAN: '旺加拉塔',
  WBL: '瓦南布尔',
  WGL: '沃拉古尔',
  WOD: '沃东加',
  // ── 西澳大利亚州 (WA) ──
  ALB: '奥尔巴尼（2000 年关闭）',
  BOY: '博亚纳普',
  KAT: '卡坦宁',
  MAG: '玛格丽特河',
  MID: '米德兰',
  MTB: '巴克山',
  MUC: '马基亚',
  // ── 历史兼容 ──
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

/** MLA 屠宰类型（report_type）→ 中文（库里实际存英文 'Slaughter' / 'Production'，兼容中文） */
export const MLA_SLAUGHTER_TYPE_LABELS: Record<string, string> = {
  Slaughter: '屠宰量',
  Production: '产量',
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

/** MLA 美国国内市场指标（report8 indicator_name）→ 中文 */
export const MLA_US_DOMESTIC_LABELS: Record<string, string> = {
  'Fed Steer, 5-Day Average': '育肥阉牛（5 日均价）',
  'CME Feeder Cattle Index': 'CME 育肥牛指数',
  'Cutter Cow Carcass Cutout': '切割母牛胴体拆解价',
  'Cutter Cow, Carcass Price, 90% Lean': '切割母牛胴体价（90% 瘦肉率）',
  'Breaker Cows, Carcass Price, 75% lean': '破碎母牛胴体价（75% 瘦肉率）',
  'Bonner Cows, 85% lean': '邦纳母牛（85% 瘦肉率）'
}

/** MLA 美国进口流向指标（report9 indicator_name）→ 中文 */
export const MLA_US_IMPORT_LABELS: Record<string, string> = {
  '95CL Bull Meat, West Coast': '95CL 公牛肉（西海岸）',
  '95CL Bull Meat, East Coast': '95CL 公牛肉（东海岸）',
  '90CL Boneless Beef, NZ/Australia': '90CL 去骨牛肉（新西兰/澳大利亚）',
  '90CL Boneless Beef, NZ': '90CL 去骨牛肉（新西兰）',
  '85CL Cow Fores': '85CL 母牛前腿肉',
  '85CL Trim': '85CL 碎肉',
  'Cap Off Insides': '去盖内侧肉',
  '90CL Shank': '90CL 牛腱',
  'Steer Knuckles': '阉牛膝圆',
  '80CL Trim': '80CL 碎肉',
  'Steer Flats': '阉牛扁平肉',
  '75CL Trim': '75CL 碎肉',
  '65CL Trim': '65CL 碎肉',
  '85CL Chuck': '85CL 牛肩肉'
}

/** MLA 全球牛价对比指标（report7 indicator_desc）→ 中文 */
export const MLA_GLOBAL_CATTLE_INDICATOR_LABELS: Record<string, string> = {
  'National Heavy Steer Indicator': '全国重型阉牛指标',
  'National Feeder Steer Indicator': '全国育肥阉牛指标',
  'Fed Steer, 5-Day Average': '育肥阉牛（5 日均价）',
  'CME Feeder Cattle Index': 'CME 育肥牛指数'
}

/** ABS 出口价格指数（aus_export_price_idx index_desc）→ 中文 */
export const ABS_PRICE_IDX_LABELS: Record<string, string> = {
  'Live animals, animal products (01)': '活动物及动物产品 (01)',
  'Meat and meat preparations': '肉及肉制品',
  'Meat and edible meat offal': '肉类及可食用杂碎',
  'Live animals': '活动物'
}

/** ABS 州全名 → 中文（aus_slaughter_v2 / aus_meat_prod_v2 的 state 字段） */
export const ABS_STATE_FULL_LABELS: Record<string, string> = {
  'New South Wales': '新南威尔士州',
  Victoria: '维多利亚州',
  Queensland: '昆士兰州',
  'South Australia': '南澳大利亚州',
  'Western Australia': '西澳大利亚州',
  Tasmania: '塔斯马尼亚州',
  'Northern Territory': '北领地',
  'Australian Capital Territory': '澳大利亚首都领地',
  Australia: '澳大利亚'
}

/** UN Comtrade 伙伴国英文名 → 中文（partner_name_cn 缺失时的兜底翻译） */
export const COMTRADE_PARTNER_EN_LABELS: Record<string, string> = {
  Canada: '加拿大',
  Uruguay: '乌拉圭',
  Paraguay: '巴拉圭',
  'New Zealand': '新西兰',
  Tonga: '汤加',
  Senegal: '塞内加尔',
  Seychelles: '塞舌尔',
  'Saint Lucia': '圣卢西亚',
  Mauritius: '毛里求斯',
  Laos: '老挝',
  Lebanon: '黎巴嫩',
  Jordan: '约旦',
  Jamaica: '牙买加',
  Oman: '阿曼',
  'Timor-Leste': '东帝汶',
  Dominica: '多米尼克',
  Bahrain: '巴林',
  Angola: '安哥拉',
  Maldives: '马尔代夫',
  Kuwait: '科威特',
  'Sri Lanka': '斯里兰卡',
  Brunei: '文莱',
  Kiribati: '基里巴斯',
  Qatar: '卡塔尔',
  'Papua New Guinea': '巴布亚新几内亚',
  Vanuatu: '瓦努阿图',
  'New Caledonia': '新喀里多尼亚',
  'Solomon Islands': '所罗门群岛',
  Georgia: '格鲁吉亚',
  Denmark: '丹麦',
  Bhutan: '不丹',
  Tanzania: '坦桑尼亚',
  'Trinidad and Tobago': '特立尼达和多巴哥',
  Togo: '多哥',
  'American Samoa': '美属萨摩亚',
  Nepal: '尼泊尔',
  Cyprus: '塞浦路斯',
  Mongolia: '蒙古',
  Cameroon: '喀麦隆',
  Yemen: '也门',
  Zambia: '赞比亚',
  Armenia: '亚美尼亚',
  Guatemala: '危地马拉',
  Barbados: '巴巴多斯',
  Malta: '马耳他',
  Guyana: '圭亚那',
  Zimbabwe: '津巴布韦',
  Botswana: '博茨瓦纳',
  Ecuador: '厄瓜多尔',
  Iraq: '伊拉克',
  Iran: '伊朗',
  Nigeria: '尼日利亚',
  Colombia: '哥伦比亚',
  Turkiye: '土耳其',
  Romania: '罗马尼亚',
  Morocco: '摩洛哥',
  Ireland: '爱尔兰',
  "Cote d'Ivoire": '科特迪瓦',
  'Dominican Republic': '多米尼加共和国',
  Belgium: '比利时',
  Bahamas: '巴哈马',
  Pakistan: '巴基斯坦',
  Bangladesh: '孟加拉国',
  Kenya: '肯尼亚',
  Algeria: '阿尔及利亚',
  Peru: '秘鲁',
  Myanmar: '缅甸',
  Cambodia: '柬埔寨',
  Thailand: '泰国',
  Fiji: '斐济',
  Samoa: '萨摩亚'
}
