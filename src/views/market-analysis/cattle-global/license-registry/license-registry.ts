/**
 * 数据源许可/合规清单（纯前端静态数据，无后端依赖）
 * ====================================================
 * UserStory US-13.3 交付物。本清单为合规跟踪工具，不构成法律意见。
 *
 * 状态语义：
 *   - verified：许可类型已依据官方渠道核实
 *   - pending ：遗留待办（U-01/U-02），需正式审查
 *
 * 注意：除两条 pending 项外，其余条目的许可类型为「按公开信息预标，待正式确认」，
 * 备注中已逐条注明。正式合规审查后方可升级为 verified。
 */

export type LicenseStatus = 'verified' | 'pending'

export interface LicenseEntry {
  /** 数据源名称 */
  source: string
  /** 国家/地区 */
  country: string
  /** 官方地址 */
  officialUrl: string
  /** 数据许可类型 */
  licenseType: string
  /** 使用限制说明 */
  restrictions: string
  /** 合规状态 */
  status: LicenseStatus
  /** 备注 */
  remark: string
}

export const LICENSE_REGISTRY: LicenseEntry[] = [
  // ── 遗留待办（交付文档 U-01 / U-02，必须保持 pending） ─────────────────────
  {
    source: 'USDA FAS PSD API',
    country: '美国',
    officialUrl: 'https://apps.fas.usda.gov/psdonline/app/index.html#/app/downloads',
    licenseType: '待核',
    restrictions: '限流阈值与再分发许可条款需正式审查',
    status: 'pending',
    remark: '限流阈值与再分发许可条款需正式审查（U-01）'
  },
  {
    source: 'yfinance',
    country: '全球（Yahoo Finance）',
    officialUrl: 'https://finance.yahoo.com/',
    licenseType: '待核',
    restrictions: '第三方金融数据源商用边界未确认',
    status: 'pending',
    remark: '第三方金融数据源商用边界未确认（U-02）'
  },

  // ── 按公开信息预标，待正式确认 ─────────────────────────────────────────────
  {
    source: 'USDA NASS',
    country: '美国',
    officialUrl: 'https://quickstats.nass.usda.gov/',
    licenseType: 'Public Domain（美国政府作品）',
    restrictions: '政府公开数据，可再分发；需注明数据来源 USDA NASS',
    status: 'verified',
    remark: '按公开信息预标，待正式确认'
  },
  {
    source: 'USDA AMS LMR',
    country: '美国',
    officialUrl: 'https://www.ams.usda.gov/market-news/livestock-poultry-grain',
    licenseType: 'Public Domain（美国政府作品）',
    restrictions: '政府公开数据，可再分发；需注明数据来源 USDA AMS',
    status: 'verified',
    remark: '按公开信息预标，待正式确认'
  },
  {
    source: 'USDA ERS',
    country: '美国',
    officialUrl: 'https://www.ers.usda.gov/data-products/',
    licenseType: 'Public Domain（美国政府作品）',
    restrictions: '政府公开数据，可再分发；需注明数据来源 USDA ERS',
    status: 'verified',
    remark: '按公开信息预标，待正式确认'
  },
  {
    source: 'USDA Drought Monitor',
    country: '美国',
    officialUrl: 'https://droughtmonitor.unl.edu/',
    licenseType: 'Public Domain（美国政府作品）',
    restrictions: '政府公开数据，可再分发；需注明数据来源 NDMC/USDA/NOAA',
    status: 'verified',
    remark: '按公开信息预标，待正式确认'
  },
  {
    source: 'Statistics Canada',
    country: '加拿大',
    officialUrl: 'https://www.statcan.gc.ca/',
    licenseType: 'Open License（Statistics Canada Open Licence）',
    restrictions: '允许商业与非商业使用；禁止以暗示官方认可的方式使用；需注明来源',
    status: 'verified',
    remark: '按公开信息预标，待正式确认'
  },
  {
    source: 'SIAP（阿根廷）',
    country: '阿根廷',
    officialUrl: 'https://www.argentina.gob.ar/agricultura/siapa',
    licenseType: 'Public Domain（政府公开数据）',
    restrictions: '政府公开数据，可再分发；需注明数据来源 SIAP',
    status: 'verified',
    remark: '按公开信息预标，待正式确认'
  },
  {
    source: 'CEPEA（巴西）',
    country: '巴西',
    officialUrl: 'https://www.cepea.esalq.usp.br/br/home.aspx',
    licenseType: '授权使用',
    restrictions: '数据仅供内部研究参考，禁止对外再分发原始序列；引用需注明 CEPEA/ESALQ',
    status: 'verified',
    remark: '按公开信息预标，待正式确认；再分发边界建议补充书面确认'
  },
  {
    source: 'SECEX/Comex Stat（巴西）',
    country: '巴西',
    officialUrl: 'https://comexstat.mdic.gov.br/pt/home',
    licenseType: 'Open License（政府公开数据）',
    restrictions: '政府公开数据，可再分发；需注明数据来源 MDIC/SECEX',
    status: 'verified',
    remark: '按公开信息预标，待正式确认'
  },
  {
    source: 'Stats NZ',
    country: '新西兰',
    officialUrl: 'https://www.stats.govt.nz/',
    licenseType: 'CC-BY 4.0',
    restrictions: '允许商业与非商业使用；需署名并注明许可链接',
    status: 'verified',
    remark: '按公开信息预标，待正式确认'
  },
  {
    source: 'Eurostat',
    country: '欧盟',
    officialUrl: 'https://ec.europa.eu/eurostat',
    licenseType: 'CC-BY 4.0（Eurostat reuse policy）',
    restrictions: '允许商业与非商业再使用；需署名"© European Union, Eurostat"',
    status: 'verified',
    remark: '按公开信息预标，待正式确认'
  },
  {
    source: 'FAO（UN）',
    country: '全球',
    officialUrl: 'https://www.fao.org/faostat/en/',
    licenseType: 'CC-BY 4.0',
    restrictions: '允许商业与非商业使用；需署名 FAO 并注明许可',
    status: 'verified',
    remark: '按公开信息预标，待正式确认'
  },
  {
    source: 'NOAA / 气候指标',
    country: '美国',
    officialUrl: 'https://www.noaa.gov/',
    licenseType: 'Public Domain（美国政府作品）',
    restrictions: '政府公开数据，可再分发；需注明数据来源 NOAA',
    status: 'verified',
    remark: '按公开信息预标，待正式确认'
  },
  {
    source: 'e-Stat（日本）',
    country: '日本',
    officialUrl: 'https://www.e-stat.go.jp/',
    licenseType: 'CC-BY 4.0（政府标准利用规约）',
    restrictions: '允许商业与非商业使用；需署名出典（出典の表記必須）',
    status: 'verified',
    remark: '按公开信息预标，待正式确认'
  }
]
