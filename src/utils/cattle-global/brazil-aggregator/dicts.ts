/**
 * 巴西聚合用到的静态字典（州名中译 / CEPEA 指标中译 / SECEX HS6 品名）。
 *
 * 从 brazil-aggregator.ts（1527 行单体）拆分而来；这些常量原本是文件私有，
 * 因跨多个流水线模块使用而在此集中导出（不对外暴露，见 ../brazil-aggregator.ts barrel）。
 */

/** 巴西州名缩写 → 中文翻译 */
export const BRAZIL_STATE_NAMES_ZH: Record<string, string> = {
  AC: '阿克里',
  AL: '阿拉戈斯',
  AP: '阿马帕',
  AM: '亚马逊',
  BA: '巴伊亚',
  CE: '塞阿拉',
  DF: '联邦区',
  ES: '圣埃斯皮里图',
  GO: '戈亚斯',
  MA: '马拉尼昂',
  MT: '马托格罗索',
  MS: '南马托格罗索',
  MG: '米纳斯吉拉斯',
  PA: '帕拉',
  PB: '帕拉伊巴',
  PR: '巴拉那',
  PE: '伯南布哥',
  PI: '皮奥伊',
  RJ: '里约热内卢',
  RN: '北里奥格兰德',
  RS: '南里奥格兰德',
  RO: '朗多尼亚',
  RR: '罗赖马',
  SC: '圣卡塔琳娜',
  SP: '圣保罗',
  SE: '塞尔希培',
  TO: '托坎廷斯',

  // 葡萄牙语全名映射（数据库中 ibge_slaughter_state.uf 字段的实际值）
  Acre: '阿克里',
  Alagoas: '阿拉戈斯',
  Amapá: '阿马帕',
  Amazonas: '亚马逊',
  Bahia: '巴伊亚',
  Ceará: '塞阿拉',
  'Distrito Federal': '联邦区',
  'Espírito Santo': '圣埃斯皮里图',
  Goiás: '戈亚斯',
  Maranhão: '马拉尼昂',
  'Mato Grosso': '马托格罗索',
  'Mato Grosso do Sul': '南马托格罗索',
  'Minas Gerais': '米纳斯吉拉斯',
  Pará: '帕拉',
  Paraíba: '帕拉伊巴',
  Paraná: '巴拉那',
  Pernambuco: '伯南布哥',
  Piauí: '皮奥伊',
  'Rio de Janeiro': '里约热内卢',
  'Rio Grande do Norte': '北里奥格兰德',
  'Rio Grande do Sul': '南里奥格兰德',
  Rondônia: '朗多尼亚',
  Roraima: '罗赖马',
  'Santa Catarina': '圣卡塔琳娜',
  'São Paulo': '圣保罗',
  Sergipe: '塞尔希培',
  Tocantins: '托坎廷斯'
}

/** CEPEA 指标名称 → 中文翻译 */
export const CEPEA_INDICATOR_ZH: Record<string, string> = {
  'Boi Gordo CEPEA/ESALQ': '育肥牛价格（CEPEA/ESALQ）',
  'Boi Gordo SP A Prazo': '育肥牛远期价（圣保罗州）',
  'Bezerro MS Preço': '犊牛价格（南马托格罗索州）',
  'Bezerro MS Peso': '犊牛体重（南马托格罗索州）',
  'Bezerro SP': '犊牛价格（圣保罗州）'
}

/** SECEX HS6 编码 → 中文名称映射 */
export const SECEX_HS6_LABELS: Record<string, string> = {
  '010221': '活牛(种用)',
  '010229': '活牛(非种用)',
  '010231': '活水牛(种用)',
  '010239': '活水牛(其他)',
  '010290': '活牛(其他品种)',
  '020110': '鲜冷牛肉(胴体)',
  '020120': '鲜冷牛肉(带骨)',
  '020130': '鲜冷牛肉(去骨)',
  '020210': '冻牛肉(胴体)',
  '020220': '冻牛肉(带骨)',
  '020230': '冻牛肉(去骨)',
  '020610': '鲜冷牛杂碎',
  '020621': '冻牛舌',
  '020622': '冻牛肝',
  '020629': '冻牛杂碎(其他)',
  '160250': '牛肉罐头/制品'
}

/** 取 IPEA 月度表数据（refdate, value）→ PricePoint[]，按日期升序 */
