/**
 * console-source-labels — 爬虫控制台数据源中文展示名映射（零依赖纯层）
 *
 * 纪律：
 * - 后端 `source` / `nativeKey` / `targetDb` 是运行时技术键，绝不改动；
 *   本模块只负责「展示层」把技术键映射为中文，保证 API 请求、日志筛选、
 *   data-console-source-key 定位与状态表口径全部不变。
 * - 覆盖后端 `/api/cattle-global/sources`（40 源）与 `/shipping/sources`（11 源）
 *   以及状态表 / 日志下拉的注册表键；未登记的源回退到中文国家名或原键，
 *   不伪造中文名、不填假值。
 */

/** 国家 / 地区中文名（后端 country 字段） */
export const CONSOLE_COUNTRY_LABELS: Record<string, string> = {
  Argentina: '阿根廷',
  Brazil: '巴西',
  'United States': '美国',
  USA: '美国',
  Australia: '澳大利亚',
  Canada: '加拿大',
  Europe: '欧洲',
  'New Zealand': '新西兰',
  Uruguay: '乌拉圭',
  UK: '英国',
  'United Kingdom': '英国',
  Japan: '日本',
  Mexico: '墨西哥',
  Paraguay: '巴拉圭',
  Korea: '韩国',
  'South Korea': '韩国',
  'South Africa': '南非',
  Global: '全球'
}

/** 国家 / 地区国旗（与 demo 展示一致） */
export const CONSOLE_COUNTRY_EMOJI: Record<string, string> = {
  Argentina: '🇦🇷',
  Brazil: '🇧🇷',
  'United States': '🇺🇸',
  USA: '🇺🇸',
  Australia: '🇦🇺',
  Canada: '🇨🇦',
  Europe: '🇪🇺',
  'New Zealand': '🇳🇿',
  Uruguay: '🇺🇾',
  UK: '🇬🇧',
  'United Kingdom': '🇬🇧',
  Japan: '🇯🇵',
  Mexico: '🇲🇽',
  Paraguay: '🇵🇾',
  Korea: '🇰🇷',
  'South Korea': '🇰🇷',
  'South Africa': '🇿🇦',
  Global: '🌐'
}

/** 采集类型中文名（后端 source_type / sourceType 字段） */
export const CONSOLE_SOURCE_TYPE_LABELS: Record<string, string> = {
  csv_download: 'CSV 下载',
  api: 'API 接口',
  pdf_download: 'PDF 下载',
  xlsx_download: 'Excel 下载',
  'shipping-freight': '海运运价'
}

/** 数据源中文名注册表：键 = 后端 source / 前端 nativeKey，值 = 面向用户的中文展示名 */
export const CONSOLE_SOURCE_LABELS: Record<string, string> = {
  // ── 状态表 / 日志下拉 / 聚合槽位键 ──
  article: '资讯爬虫',
  roujiaosuo: '肉交所',
  beeftochina: '必孚',
  mooket: '牧集',
  wechat_price: '公众号价格',
  niuxiaohao: '牛小号',
  wechat_miniapp: '小程序',
  customs_cifer: '海关 CIFER',
  customs_meat: '输华肉类名单',
  cg_ddd: 'Cattle Global（聚合）',
  cg_aggregate: 'Cattle Global（聚合）',
  miniapp_aggregate: '小程序',
  other_aggregate: '其他数据源',

  // ── 核心国家源（13） ──
  argentina: '🇦🇷 阿根廷',
  brazil: '🇧🇷 巴西',
  usa: '🇺🇸 美国',
  australia: '🇦🇺 澳大利亚',
  canada: '🇨🇦 加拿大',
  europe: '🇪🇺 欧洲',
  new_zealand: '🇳🇿 新西兰',
  uruguay: '🇺🇾 乌拉圭',
  mexico: '🇲🇽 墨西哥',
  paraguay: '🇵🇾 巴拉圭',
  japan_estat: '🇯🇵 日本',
  korea: '🇰🇷 韩国',
  uk: '🇬🇧 英国',

  // ── 核心细分源（9） ──
  mla: '🇦🇺 澳大利亚 MLA 数据',
  cold_storage: '🇺🇸 美国冷库库存',
  nass_cattle_inventory: '🐂 NASS 牛群存栏',
  mars: '🛰️ MARS 农业监测',
  cftc_cot: '📈 CFTC 持仓报告',
  nass_pasture_crop: '🌱 NASS 牧草与作物',
  agridata: '🇪🇺 欧盟 AgriData',
  ams_lmr: '🇺🇸 AMS 牲畜市场报告',
  nass_pasture_condition: '🌱 NASS 牧草状况',

  // ── 气候与环境源（9，聚合为「气候数据更新」卡片） ──
  climate: '🌡️ 气候与环境数据',
  grain_futures: '📈 谷物期货',
  grace: '💧 GRACE 地下水数据',
  us_drought: '🏜️ 美国干旱监测',
  pasture_weather: '🌱 牧场气象',
  pasture_pdsi: '🌧️ 牧场 PDSI 干旱指数',
  pasture_spei: '🌧️ 牧场 SPEI 干旱指数',
  pasture_soil_moisture: '🌱 牧场土壤湿度',
  pasture_weather_125: '🌱 牧场气象（1.25°）',

  // ── 贸易与报告源（9，含 ers_* / wasde / fas_*） ──
  comtrade: '🌐 UN Comtrade 贸易',
  fao: '🌾 FAO 粮农数据',
  wasde: '📄 WASDE 供需报告',
  fas_gats: '🚢 FAS GATS 贸易数据',
  fas_psd: '📊 USDA PSD 平衡表',
  wb_pink_sheet: '🏦 世界银行粉皮书',
  imf_weo: '🏦 IMF 世界经济展望',
  ers_feed_grains: '🌾 ERS 饲料谷物',
  ers_livestock_outlook: '🐂 ERS 牲畜展望',

  // ── 海运运价源（11） ──
  bdi: '⚓ 干散货 BDI',
  bdti: '⚓ 干散货 BDTI',
  cdfi: '🚢 中国进口干散货 CDFI',
  cicfi: '🚢 中国进口集装箱 CICFI',
  fbx: '🚢 FBX 集装箱运价',
  fdi: '⚓ 远东干散货 FDI',
  scfi: '🚢 上海出口集装箱 SCFI',
  spot: '🚢 即期运价',
  tci: '🚢 天津出口集装箱 TCI',
  tsi: '🚢 新加坡出口集装箱 TSI',
  wci: '🚢 德路里世界集装箱 WCI'
}

/**
 * 将控制台技术键（nativeKey / source / 状态表 key）转为中文展示名。
 * - `cg:<source>` / `miniapp:<id>` 自动剥离前缀后查表
 * - 未登记键原样返回，保持诚实
 */
export function displayConsoleSourceLabel(key: string): string {
  if (CONSOLE_SOURCE_LABELS[key]) return CONSOLE_SOURCE_LABELS[key]
  if (key.startsWith('cg:')) {
    const name = key.slice(3)
    return CONSOLE_SOURCE_LABELS[name] ?? name
  }
  if (key.startsWith('miniapp:')) {
    const id = key.slice(8)
    return CONSOLE_SOURCE_LABELS[id] ?? id
  }
  return key
}

/**
 * 将 Cattle Global 数据源状态转为中文卡片标题。
 * - 已登记的 51 个后端 source 一律走中文注册表
 * - 未登记源：用中文国家名 + 中文采集类型组合，缺失时回退原值，不伪造 0 或空名
 */
export function displayCattleGlobalSource(
  source: string,
  country?: string | null,
  sourceType?: string | null
): string {
  const known = CONSOLE_SOURCE_LABELS[source]
  if (known) return known

  const emoji = (country && CONSOLE_COUNTRY_EMOJI[country]) || '🌐'
  const countryLabel = country ? (CONSOLE_COUNTRY_LABELS[country] ?? country) : ''
  const typeLabel = sourceType ? (CONSOLE_SOURCE_TYPE_LABELS[sourceType] ?? sourceType) : ''
  const parts = [countryLabel, typeLabel].filter(Boolean)
  const label = parts.length > 0 ? parts.join(' · ') : source
  return `${emoji} ${label}`
}
