import { describe, expect, it } from 'vitest'
import {
  CONSOLE_SOURCE_LABELS,
  displayCattleGlobalSource,
  displayConsoleSourceLabel
} from '../console-source-labels'

describe('console-source-labels', () => {
  it('后端 51 个数据源都有中文展示名', () => {
    const sources = [
      // 核心国家（13）
      'argentina',
      'brazil',
      'usa',
      'australia',
      'canada',
      'europe',
      'new_zealand',
      'uruguay',
      'mexico',
      'paraguay',
      'japan_estat',
      'korea',
      'uk',
      // 核心细分（9）
      'mla',
      'cold_storage',
      'nass_cattle_inventory',
      'mars',
      'cftc_cot',
      'nass_pasture_crop',
      'agridata',
      'ams_lmr',
      'nass_pasture_condition',
      // 气候（9）
      'climate',
      'grain_futures',
      'grace',
      'us_drought',
      'pasture_weather',
      'pasture_pdsi',
      'pasture_spei',
      'pasture_soil_moisture',
      'pasture_weather_125',
      // 贸易与报告（9）
      'comtrade',
      'fao',
      'wasde',
      'fas_gats',
      'fas_psd',
      'wb_pink_sheet',
      'imf_weo',
      'ers_feed_grains',
      'ers_livestock_outlook',
      // 海运（11）
      'bdi',
      'bdti',
      'cdfi',
      'cicfi',
      'fbx',
      'fdi',
      'scfi',
      'spot',
      'tci',
      'tsi',
      'wci'
    ]
    expect(sources).toHaveLength(51)
    for (const source of sources) {
      const label = CONSOLE_SOURCE_LABELS[source]
      expect(label, `数据源 ${source} 应有中文名`).toBeTruthy()
      expect(label, `数据源 ${source} 展示名应含中文`).toMatch(/[\u4e00-\u9fa5]/)
    }
  })

  it('日志源与状态表技术键映射为中文，且保留 cg:/miniapp: 前缀剥离', () => {
    expect(displayConsoleSourceLabel('article')).toBe('资讯爬虫')
    expect(displayConsoleSourceLabel('roujiaosuo')).toBe('肉交所')
    expect(displayConsoleSourceLabel('cg:bdi')).toBe('⚓ 干散货 BDI')
    expect(displayConsoleSourceLabel('cg:unknown_source')).toBe('unknown_source')
    expect(displayConsoleSourceLabel('miniapp:quote')).toBe('quote')
  })

  it('未登记数据源回退到中文国家与类型，不伪造数值', () => {
    expect(displayCattleGlobalSource('new_source', 'United States', 'api')).toBe(
      '🇺🇸 美国 · API 接口'
    )
    expect(displayCattleGlobalSource('new_source', null, null)).toBe('🌐 new_source')
    expect(displayCattleGlobalSource('bdi', '', 'shipping-freight')).toBe('⚓ 干散货 BDI')
  })
})
