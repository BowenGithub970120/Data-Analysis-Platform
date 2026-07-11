/**
 * 10 国目标清单(USDA FAS PS&D 涵盖范围,2026-07-11 升级)
 *
 * 移除 CN:中国走单独的 4 段公式表(ChinaBeefSection)
 * 新增 EU/IN/MX/RU:牛肉/活牛主产国
 *
 * 与后端 services.balance_sheet.models.ISO_TO_COUNTRY 保持一致。
 * 供前端 global-aggregator 和 GlobalDashboard 共享。
 */
export const TARGET_COUNTRIES_PSD: Record<string, string> = {
  US: '美国',
  BR: '巴西',
  AR: '阿根廷',
  UY: '乌拉圭',
  AU: '澳大利亚',
  NZ: '新西兰',
  EU: '欧盟',
  IN: '印度',
  MX: '墨西哥',
  RU: '俄罗斯'
}

/** 国家图标 emoji(与 chain-sections 各 section 视觉一致) */
export const COUNTRY_FLAG_EMOJI: Record<string, string> = {
  US: '🇺🇸',
  BR: '🇧🇷',
  AR: '🇦🇷',
  UY: '🇺🇾',
  AU: '🇦🇺',
  NZ: '🇳🇿',
  EU: '🇪🇺',
  IN: '🇮🇳',
  MX: '🇲🇽',
  RU: '🇷🇺',
  CN: '🇨🇳'
}
