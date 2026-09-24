/**
 * 乌拉圭 INAC 专属图表数据类型（CP5 T08.1 / CP6 T09.1）
 *
 * 从 types/cattle-global/country.ts（1074 行单体）按国别/主题拆分而来。
 * 原文件退化为 barrel（export *），对外类型 API 完全不变。
 */

// ── CP5 T08.1: 6 国 tab 补全（DB 有但前端没做可视化）──

/** 屠宰按年龄 / 物种（乌拉圭）—— 堆叠柱 */
export interface SlaughterByAgeItem {
  date: string
  category: string
  head: number
}

/** 屠宰按物种（乌拉圭）—— 双线（cabezas + cabezas_py）*/
export interface SlaughterByEspecieItem {
  date: string
  category: string
  cabezas: number
  cabezas_py: number
}

/** 屠宰按重量/出肉率（乌拉圭）—— 4 段折线 */
export interface PesoCategoriaItem {
  date: string
  category: string
  kgPie: number
  kg4ta: number
  yield: number
}

/** 出口按大洲（乌拉圭）—— 矩形树图 */
export interface ExportByMercadoItem {
  name: string
  value: number
}

/** 出口按产品（乌拉圭）—— 月度时间序列堆叠（按 n1 顶层分类）*/
export interface ExportByProductoItem {
  date: string
  categories: Record<string, number>
}

/** 出口按出口商（乌拉圭）—— Top 15 月度时间序列堆叠 */
export interface ExportByExporterItem {
  date: string
  categories: Record<string, number>
}

/** 出口月度演变（乌拉圭）—— 堆叠柱（bovinos/ovinos/otros）*/
export interface ExportEvolucionItem {
  date: string
  bovinos: number
  ovinos: number
  otros: number
  total: number
}

// ── CP6 T09.1: 乌拉圭 INAC 扩展覆盖（6 个新 PBI 报告表）图表数据类型 ──

/**
 * 乌拉圭官方 IPC（ine_ipc，INE 国家统计所直采）—— 月度单序列。
 *
 * INE 官方 IPC，基期 Base Octubre 2022=100（2024-12≈114.32）。
 * 乌拉圭 CPI 唯一权威来源。
 * var12m 为官方「Acum. 12 meses」同比变动（%）。
 */
export interface UyIneIpcItem {
  date: string
  indice: number
  varMensual: number | null
  var12m: number | null
}

/** 乌拉圭马匹价格（inac_precios_equinos）—— 单线（USD/kg en pie, ParametroPeso≥380）*/
export interface UyEquinosPriceItem {
  date: string
  kgPriceUsd: number
}

/** 乌拉圭活牛价殖比周度（inac_rhe_bovinos）—— 多线（Novillo/Vacas 含历史基线）*/
export interface UyRheBovinoItem {
  date: string
  series: string
  value: number
}

/** 乌拉圭羊/牛价殖比月度（inac_rhe_ovinos）—— 多线（Cordero/Oveja gancho + Novillo/Vaca/Vaquillona 4ta）*/
export interface UyRheOvinoItem {
  date: string
  series: string
  value: number
}

/** 乌拉圭鲜皮价格（inac_precios_cuero）—— 单线（USD/kg）*/
export interface UyCueroPriceItem {
  date: string
  usdKg: number
}

/** 乌拉圭活畜出口（inac_exportacion_ganado_en_pie）—— 多线（按品类，头）*/
export interface UyGanadoEnPieItem {
  date: string
  category: string
  heads: number
  usdKg: number
}

/** 乌拉圭零售肉价（inac_precios_minorista）—— 多线（按 品类×币种）*/
export interface UyMinoristaPriceItem {
  date: string
  series: string
  precio: number
}

/** 农场产品价格（加拿大）—— 多线（按 Farm_products）*/
// ── CP6 T09.1: 6 国 tab 全量补全字段 — 独立数据源，无则 []/null ──

/** 乌拉圭屠宰按屠宰场（inac_faena_establecimiento top 15）*/
export interface SlaughterByEstablishmentItem {
  /** 时间序列堆叠（按月聚合 Top 15 屠宰场） */
  date: string
  categories: Record<string, number>
}

/** 乌拉圭屠宰按屠宰场月度（inac_faena_establecimiento_mes — 月度单场头数堆叠）*/
export interface SlaughterByEstablecimientoMesItem {
  date: string
  establishment: string
  cabezas: number
}

/** 乌拉圭屠宰按物种×重量/出肉率（inac_faena_peso_especie）*/
export interface PesoEspecieItem {
  date: string
  species: string
  kgPie: number
  kg4ta: number
  yield: number
}

/** 乌拉圭屠宰序列（inac_faena_establecimiento_mes — 月度×屠宰场头数）*/
export interface SlaughterSerieFaenaItem {
  date: string
  establishment: string
  total: number
}

/** 乌拉圭月度体重（inac_faena_peso_categoria — 月度×类别 kg_pie/kg_4ta/rendimiento）*/
export interface MonthlyWeightsBovinosItem {
  date: string
  category: string
  liveWeight: number
  hookWeight: number
  yieldPct: number
}

/** 乌拉圭周度屠宰（inac_weekly_slaughter_bovinos — 周度 5 类）*/
export interface WeeklySlaughterBovinoItem {
  date: string
  novillos: number
  vacas: number
  vaquillonas: number
  terneros: number
  toros: number
  total: number
}

/** 乌拉圭年度屠宰按部门/类别（3 表合一 1991-至今）*/
export interface AnnualSlaughterByDeptItem {
  date: string
  department: string
  category: string
  head: number
}

/** 美国奶业多指标（usda_dairy_milk_prod — 5 data_item 年度/季度）*/
