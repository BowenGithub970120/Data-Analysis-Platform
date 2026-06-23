export interface SpiderInfo {
  key: string
  name: string
  icon?: string
}

/** Unified spider registry - array of spider metadata */
export const SPIDER_REGISTRY: SpiderInfo[] = [
  { key: 'usda_fas', name: 'USDA外国农业服务局' },
  { key: 'globo_rural', name: 'Globo Rural（巴西）' },
  { key: 'mla_au', name: 'MLA澳大利亚肉类与畜牧业' },
  { key: 'nahs_cattle', name: '全国畜牧总站' },
  { key: 'mofcom_meat', name: '商务部大宗农产品进口' },
  { key: 'moa_data', name: '农业农村部数据中心' },
  { key: 'wechat_mp', name: '微信公众号' },
  { key: 'yuhu_baiying', name: '玉湖百应' },
  { key: 'la_nacion', name: 'La Nación（阿根廷）' },
  { key: 'infobae', name: 'Infobae（阿根廷）' },
  { key: 'bls', name: 'BLS（美国劳工统计局）' },
  { key: 'rss_beef', name: 'RSS订阅源' },
  { key: 'drovers', name: 'Drovers（美国）' },
  { key: 'inac', name: 'INAC（乌拉圭）' },
  { key: 'fegasacruz', name: 'Fegasacruz（玻利维亚）' },
  { key: 'scot_consultoria', name: 'Scot Consultoria（巴西）' },
  { key: 'pfsc_analysis_report', name: '全国农产品批发市场价格信息系统' }
]

/** Full spider name map (includes RSS sub-sources and additional sources) */
export const SPIDER_NAME_MAP: Record<string, string> = {
  usda_fas: 'USDA外国农业服务局',
  globo_rural: 'Globo Rural（巴西）',
  mla_au: 'MLA澳大利亚肉类与畜牧业',
  nahs_cattle: '全国畜牧总站',
  mofcom_meat: '商务部大宗农产品进口（肉类）',
  moa_data: '农业农村部数据中心',
  wechat_mp: '微信公众号',
  yuhu_baiying: '玉湖百应',
  la_nacion: 'La Nación（阿根廷）',
  infobae: 'Infobae（阿根廷）',
  bls: 'BLS（美国劳工统计局）',
  rss_beef: 'RSS订阅源',
  drovers: 'Drovers（美国）',
  inac: 'INAC（乌拉圭）',
  fegasacruz: 'Fegasacruz（玻利维亚）',
  scot_consultoria: 'Scot Consultoria（巴西）',
  // 监听数据源
  cifer_query: '海关总署CIFER查询',
  meat_import_list: '输华肉类产品名单'
}

/** Lookup spider name by key */
export function getSpiderName(key: string): string {
  return SPIDER_NAME_MAP[key] ?? key
}

/** Chart colors for source distribution bars */
export const SPIDER_COLORS: string[] = [
  'bg-primary',
  'bg-primary-green',
  'bg-warning',
  'bg-info',
  'bg-danger',
  'bg-success'
]
