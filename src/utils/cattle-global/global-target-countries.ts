/**
 * 7 国目标清单(USDA PS&D 涵盖范围)
 *
 * 与后端 usda_psd.TARGET_COUNTRIES 保持一致(代码→中文名)。
 * 供前端 global-aggregator 和 GlobalDashboard 共享。
 */
export const TARGET_COUNTRIES_PSD: Record<string, string> = {
  US: '美国',
  BR: '巴西',
  AR: '阿根廷',
  UY: '乌拉圭',
  AU: '澳大利亚',
  NZ: '新西兰',
  CN: '中国'
}

/** 国家图标 emoji(与 chain-sections 各 section 视觉一致) */
export const COUNTRY_FLAG_EMOJI: Record<string, string> = {
  US: '🇺🇸',
  BR: '🇧🇷',
  AR: '🇦🇷',
  UY: '🇺🇾',
  AU: '🇦🇺',
  NZ: '🇳🇿',
  CN: '🇨🇳'
}
