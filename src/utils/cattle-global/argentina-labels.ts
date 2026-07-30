/**
 * Argentina Dashboard — 翻译字典
 *
 * 从 ArgentinaDashboard.vue 外提的列名中英文翻译映射。
 */

/** 屠宰分类翻译 */
export const SLAUGHTER_LABELS: Record<string, string> = {
  Vaquillonas: '青年母牛',
  Vacas: '母牛',
  MEJ: '肉用幼牛',
  Novillitos: '小阉公牛',
  Novillos: '阉公牛',
  Toros: '公牛',
  Terneros: '犊牛(公)',
  Terneras: '犊牛(母)',
  Sin_Clasificar: '未分类'
}

/** IPCVA 屠钩价格翻译 */
export const GANCHO_LABELS: Record<string, string> = {
  novillo: '阉公牛',
  novillo_1: '阉公牛(1)',
  vaca: '母牛',
  vaquillona: '青年母牛',
  exportacion_manufactura_480kg: '出口加工(480kg)',
  consumo_420_440kg: '消费(420-440kg)',
  consumo_420_440: '消费(420-440kg)',
  abasto_170_230: '供应(170-230kg)',
  buey_a_japón_300_420: '日本阉牛(300-420kg)',
  san_pablo: '圣保罗',
  rs_porto_alegre: '阿雷格里港',
  ms_campo_grande: '大坎普',
  wagyu_a5_tokyo: '和牛A5(东京)',
  especial: '特选',
  especial_a_buena: '特选-优',
  manufactura: '加工品',
  vaca_a_ee_uu: '母牛(出口美国)',
  vaca_sp: '母牛(圣保罗)',
  vaca_rs: '母牛(阿雷格里港)',
  vaca_ms: '母牛(大坎普)',
  especiales: '特选品',
  manufactura_alta: '高级加工品',
  expor_480: '出口(480kg)',
  // ── 扩展 21 列补全 ──
  novillo_pesado: '重型阉公牛',
  novillo_liviano: '轻型阉公牛',
  novillo_regular: '标准阉公牛',
  vaquillona_pesada: '重型青年母牛',
  vaquillona_liviana: '轻型青年母牛',
  vaca_pesada: '重型母牛',
  vaca_liviana: '轻型母牛',
  vaca_regular: '标准母牛',
  vaca_manufactura: '母牛(加工)',
  vaca_conserva: '母牛(罐装)',
  toro: '公牛',
  toro_pesado: '重型公牛',
  toro_liviano: '轻型公牛',
  ternero: '犊牛',
  ternero_pesado: '重型犊牛',
  ternero_liviano: '轻型犊牛',
  novillito: '小阉公牛',
  novillito_pesado: '重型小阉公牛',
  novillito_liviano: '轻型小阉公牛',
  mej: '肉用幼牛',
  exportacion_cuota_481: '出口配额(481)',
  exportacion_manufactura: '出口加工',
  consumo_380_400: '消费(380-400kg)',
  consumo_400_420: '消费(400-420kg)',
  consumo_440_460: '消费(440-460kg)',
  consumo_460_480: '消费(460-480kg)',
  consumo_mas_480: '消费(480kg+)'
}

/** IPCVA 活体价格翻译 */
export const PIE_LABELS: Record<string, string> = {
  '390_430': '390-430kg',
  '431_460': '431-460kg',
  '461_490': '461-490kg',
  '491_520': '491-520kg',
  '520_plus': '520kg以上',
  novillo_de_exportación: '出口阉公牛',
  novillo_sp: '阉公牛(圣保罗)',
  novillo_rs: '阉公牛(阿雷格里港)',
  novillo_ms: '阉公牛(大坎普)',
  novillo_mg: '阉公牛(米纳斯吉拉斯)',
  can_novillo: '加拿大阉公牛',
  vaquillona: '青年母牛',
  us_novillo_choice: '美国阉公牛(Choice)',
  vaquillona_choice: '青年母牛(Choice)',
  py_novillo_gordo: '巴拉圭肥阉公牛',
  especiales: '特选品',
  uy_campo_480: '乌拉圭(480kg)',
  especiales_1: '特选品(1)',
  vaca_sp: '母牛(圣保罗)',
  vaca_rs: '母牛(阿雷格里港)',
  vaca_ms: '母牛(大坎普)',
  vaca_mg: '母牛(米纳斯吉拉斯)',
  vaca: '母牛',
  vaca_gorda: '肥母牛',
  especiales_2: '特选品(2)',
  gordas: '肥牛',
  vaquillonas_310: '青年母牛(310kg)',
  // ── 扩展 27 列补全 ──
  '300_350': '300-350kg',
  '351_390': '351-390kg',
  '350_390': '350-390kg',
  menos_300: '300kg以下',
  menos_350: '350kg以下',
  mas_520: '520kg以上',
  ternero: '犊牛',
  ternero_150_170: '犊牛(150-170kg)',
  ternero_170_190: '犊牛(170-190kg)',
  ternero_190_210: '犊牛(190-210kg)',
  ternero_210_230: '犊牛(210-230kg)',
  ternero_mas_230: '犊牛(230kg+)',
  novillo_exportacion: '出口阉公牛',
  novillo_consumo: '消费阉公牛',
  novillo_pesado: '重型阉公牛',
  novillo_liviano: '轻型阉公牛',
  vaquillona_pesada: '重型青年母牛',
  vaquillona_liviana: '轻型青年母牛',
  vaca_pesada: '重型母牛',
  vaca_liviana: '轻型母牛',
  vaca_manufactura: '母牛(加工)',
  vaca_conserva: '母牛(罐装)',
  toro: '公牛',
  toro_pesado: '重型公牛',
  toro_liviano: '轻型公牛',
  mej: '肉用幼牛',
  buenos_aires: '布宜诺斯艾利斯',
  cordoba: '科尔多瓦',
  santa_fe: '圣达菲',
  entre_rios: '恩特雷里奥斯',
  la_pampa: '拉潘帕',
  uruguay: '乌拉圭',
  paraguay: '巴拉圭',
  brasil: '巴西',
  chile: '智利',
  eeuu: '美国'
}

/** IPCVA 零售部位翻译 */
export const CONSUMER_LABELS: Record<string, string> = {
  asado: '烤肋排',
  paleta: '肩肉',
  carne_picada: '绞肉',
  nalga: '臀肉',
  cuadril: '腰肉',
  bife_angosto: '窄牛排',
  hamburguesas: '汉堡肉',
  pollo_entero: '整鸡',
  bife_ancho: '宽牛排',
  bola_de_lomo: '腰圆肉',
  carnaza_com_n: '普通碎肉',
  cuadrada: '方肉',
  falda: '腹肉',
  hamburguesas_caseras: '自制汉堡肉',
  hamburguesas_cong_4u: '冷冻汉堡(4个装)',
  lomo: '里脊',
  osobuco: '牛膝',
  peceto: '后腿肉',
  pechito_de_cerdo: '猪胸肉',
  picada_com_n: '普通绞肉',
  picada_especial: '特级绞肉',
  roast_beef: '烤牛肉',
  tapa_de_nalga: '臀肉盖',
  vac_o: '母牛肉',
  colita_de_cuadril: '腰肉尾',
  matambre: '腹肉薄片',
  tapa_de_asado: '烤肋盖',
  tortuguita: '小龟肉',
  // ── 扩展 29 部位补全 ──
  carnaza_comun: '普通碎肉',
  carnaza: '碎肉',
  aguja: '上脑',
  centro_de_pierna: '腿心肉',
  garrón: '牛腱',
  lengua: '牛舌',
  higado: '牛肝',
  rinones: '牛腰子',
  mondongo: '牛肚',
  chinchulines: '牛小肠',
  mollejas: '牛胸腺',
  rabo: '牛尾',
  sesos: '牛脑',
  corazon: '牛心',
  entra_a: '牛内脏',
  bife_de_chorizo: '西冷牛排',
  bife_de_costilla: '肋眼牛排',
  bife_de_vac_o: '母牛牛排',
  filet_merluza: '鳕鱼柳',
  suprema: '鸡胸肉',
  suprema_de_pollo: '鸡胸肉(去骨)',
  milanesas_de_soja: '大豆素排',
  milanesas_de_carne: '牛肉排',
  salchichas_viena: '维也纳香肠',
  salchichas_parrilleras: '烧烤香肠',
  salchichas: '香肠',
  chorizo: '西班牙香肠',
  morcilla: '血肠',
  bondiola: '猪颈肉',
  costillita_de_cerdo: '猪小排'
}

/** MAG 6大品类翻译 */
export const MAG_CATEGORIA_LABELS: Record<string, string> = {
  NOVILLOS: '阉牛',
  NOVILLITOS: '小阉牛',
  VAQUILLONAS: '小母牛',
  VACAS: '母牛',
  TOROS: '公牛',
  MEJ: '肉用幼牛'
}

/**
 * MAG 品类前缀匹配解析器。
 *
 * 数据中品类字段是带后缀的全名（如 "NOVILLOS Esp.Joven + 430"、
 * "VAQUILLONAS Plazo 1"、"MEJ ..."），而 MAG_CATEGORIA_LABELS 只有
 * bare-code key（NOVILLOS 等）。此函数用前缀匹配将全名映射到中文。
 *
 * @param name - 原始品类全名（大小写不敏感）
 * @returns 中文标签；未匹配则返回原 name
 */
export function resolveMagCategoryLabel(name: string): string {
  const upper = name.trim().toUpperCase()
  const entries: [string, string][] = [
    ['NOVILLOS', '阉牛'],
    ['NOVILLITOS', '小阉牛'],
    ['VAQUILLONAS', '小母牛'],
    ['VACAS', '母牛'],
    ['TOROS', '公牛'],
    ['MEJ', '肉用幼牛'],
    ['TERNEROS', '犊牛(公)'],
    ['TERNERAS', '犊牛(母)']
  ]
  for (const [prefix, label] of entries) {
    if (upper.startsWith(prefix)) return label
  }
  return name
}

/** MAG 省份翻译 */
export const MAG_PROVINCIA_LABELS: Record<string, string> = {
  'BUENOS AIRES': '布宜诺斯艾利斯',
  CATAMARCA: '卡塔马卡',
  CHACO: '查科',
  CHUBUT: '丘布特',
  CORDOBA: '科尔多瓦',
  CORRIENTES: '科连特斯',
  'ENTRE RIOS': '恩特雷里奥斯',
  FORMOSA: '福尔摩沙',
  JUJUY: '胡胡伊',
  'LA PAMPA': '拉潘帕',
  'LA RIOJA': '拉里奥哈',
  MENDOZA: '门多萨',
  MISIONES: '米西奥内斯',
  NEUQUEN: '内乌肯',
  'RIO NEGRO': '里奥内格罗',
  SALTA: '萨尔塔',
  'SAN JUAN': '圣胡安',
  'SAN LUIS': '圣路易斯',
  'SANTA CRUZ': '圣克鲁斯',
  'SANTA FE': '圣达菲',
  'SANTIAGO DEL ESTERO': '圣地亚哥-德尔埃斯特罗',
  'TIERRA DEL FUEGO': '火地岛',
  TUCUMAN: '图库曼'
}

/** MAG 委托商（consignatario）名称翻译 — 阿根廷活牛拍卖委托商 */
export const CONSIGNATARIO_LABELS: Record<string, string> = {
  'A. J. MENDIZABAL Y CIA. S.A.': '门迪萨瓦尔',
  'AGUIRRE URRETA JORGE S.A.': '阿吉雷·乌雷塔',
  'ALZAGA UNZUE Y CIA. S.A.': '阿尔萨加·温苏埃',
  'ASOC. DE COOP. ARGENTINAS C.L.': '阿根廷合作社协会',
  'BALCARCE Y CIA. S.R.L.': '巴尔卡塞',
  'BRANDEMANN CONSIGNATARIA S.R.L': '布兰德曼委托',
  'BRAZZOLA Y CIA. S.R.L.': '布拉索拉',
  'CAMPOS Y GANADOS S.A.': '田野畜牧',
  'CASA MASSOLA S.A.': '马索拉商行',
  'CASA USANDIZAGA S.A.': '乌桑迪萨加商行',
  'COLOMBO Y COLOMBO S.A.': '科隆博兄弟',
  'COLOMBO Y MAGLIANO SA A.G.Y C.': '科隆博·马利亚诺',
  'CONSIGNATARIA BLANES S.R.L.': '布拉内斯委托',
  'CONSIGNATARIA MELICURA S.A.': '梅利库拉委托',
  'CONSIGNATARIA NIEVA Y CIA. S.A': '涅瓦委托',
  'CRESPO Y RODRIGUEZ S.A.': '克雷斯波·罗德里格斯',
  'DANIEL BLANCO Y CIA. S.A.': '丹尼尔·布兰科',
  'DOTRAS - GANLY S.R.L.': '多特拉斯·甘利',
  'ENRIQUE IRIARTE VILLANUEVA SA': '伊里亚特·比亚努埃瓦',
  'FERIAS AGROAZUL S.A.': '农业蓝展会',
  'GAHAN Y CIA. S.A.': '加汉',
  'GANADERA SALLIQUELO S.A.': '萨利克罗畜牧',
  'GANANOR PUJOL S.A.': '加纳诺尔·普霍尔',
  'GOENAGA BIAUS S.R.L.': '戈纳加·比奥斯',
  'GOGORZA Y CIA. S.R.L.': '戈戈尔萨',
  'GREGORIO ABERASTURI S.R.L.': '阿贝拉斯图里',
  'H. NIEVA Y ASOCIADOS S.R.L.': '涅瓦及合伙人',
  'HARRINGTON Y LAFUENTE S.A.C.A.': '哈灵顿·拉富恩特',
  'HEGUY HNOS. Y CIA. S.A.C y A.': '赫吉兄弟',
  'HOURCADE ALBELO Y Cia. S.A.': '乌尔卡德·阿尔贝洛',
  'IREY IZCURDIA Y CIA. S.A.': '艾雷·伊斯库尔迪亚',
  'JAUREGUI LORDA S.R.L.': '豪雷吉·洛尔达',
  'LANUSSE-SANTILLAN Y CIA. S.A.': '拉努塞·桑蒂良',
  'LARTIRIGOYEN & OROMI S.A.': '拉蒂里戈延·奥罗米',
  'LLORENTE - DURANDONA S.A.': '洛伦特·杜兰多纳',
  'MADELAN S.A.': '马德兰',
  'MARTIN G. LALOR S.A.': '马丁·拉洛尔',
  'MONASTERIO TATTERSALL S.A.': '修道院拍卖行',
  'PEDRO GENTA Y CIA. S.A.': '佩德罗·亨塔',
  'S.L. LEDESMA Y CIA. S.A.': '莱德斯马',
  'SAENZ VALIENTE, BULLRICH Y CIA': '萨恩斯·巴连特·布里奇',
  'SANTAMARINA E HIJOS S.A.': '圣塔马里纳父子',
  'UMC S.A.': 'UMC',
  'WALLACE HERMANOS S.A.': '华莱士兄弟'
}

/**
 * 将委托商名称翻译为中文。
 * 优先精确匹配 CONSIGNATARIO_LABELS，未匹配则返回原名。
 */
export function resolveConsignatarioLabel(name: string): string {
  return CONSIGNATARIO_LABELS[name] || name
}
