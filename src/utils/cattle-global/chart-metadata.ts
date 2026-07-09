/**
 * 图表元数据
 * ==============
 * 为每张 cattle-global 图表定义元数据：数据源、产业链位置、期望时间粒度、显示标题
 *
 * 这层抽象让 UI 层只关心渲染，无需重复判定每张表该放哪个 chain
 */

import type { ChainType, ChainSubcategory, ChainInfo } from './chain-classifier'
import { classifyTable } from './chain-classifier'

export type GranularityType = string

export interface ChartMetadata {
  /** 唯一 ID: "{source}-{table}-{valueField or 'all'}" */
  id: string
  /** 数据源 DB 标识 */
  source: string
  /** 业务表名 */
  table: string
  /** 中文标题 */
  title: string
  /** 主数值字段（多 series 时为 'all'） */
  valueField: string
  /** 时间字段 */
  timeField: string
  /** 期望的显示时间粒度 */
  granularity: GranularityType
  /** 产业链信息（自动从 classifyTable 推导） */
  chain: ChainInfo
  /** 单位标签 */
  unit?: string
  /** 频率描述 */
  frequency?: string
}

/**
 * 138 张表的元数据清单
 * 每张表对应一个或多个 chart（按 valueField 拆）
 */
export const CHART_METADATA: ChartMetadata[] = [
  // ───────── 巴西 Brazil ─────────
  {
    id: 'brazil-cepea_precos-brl_arroba',
    source: 'brazil',
    table: 'cepea_precos',
    title: 'CEPEA 活牛价格（BRL/arroba）',
    valueField: 'brl_arroba',
    timeField: 'data',
    granularity: 'daily',
    unit: 'BRL/arroba',
    frequency: '日度',
    chain: classifyTable('brazil', 'cepea_precos')
  },
  {
    id: 'brazil-cepea_precos-usd_arroba',
    source: 'brazil',
    table: 'cepea_precos',
    title: 'CEPEA 活牛价格（USD/arroba）',
    valueField: 'usd_arroba',
    timeField: 'data',
    granularity: 'daily',
    unit: 'USD/arroba',
    frequency: '日度',
    chain: classifyTable('brazil', 'cepea_precos')
  },
  {
    id: 'brazil-b3_bgi_futures-close',
    source: 'brazil',
    table: 'b3_bgi_futures',
    title: 'B3 活牛期货收盘价',
    valueField: 'close',
    timeField: 'refdate',
    granularity: 'daily',
    unit: 'BRL/arroba',
    frequency: '日度',
    chain: classifyTable('brazil', 'b3_bgi_futures')
  },
  {
    id: 'brazil-b3_bgi_futures-volume',
    source: 'brazil',
    table: 'b3_bgi_futures',
    title: 'B3 活牛期货成交量',
    valueField: 'volume',
    timeField: 'refdate',
    granularity: 'daily',
    unit: '手',
    frequency: '日度',
    chain: classifyTable('brazil', 'b3_bgi_futures')
  },

  // 巴西 ipea 屠宰（4 类，4 个 chart）
  ...['abqubo12', 'abqubv12', 'abquva12', 'abquno12'].map((suffix) => ({
    id: `brazil-ipea_abate12_${suffix}-value`,
    source: 'brazil',
    table: `ipea_abate12_${suffix}`,
    title: {
      abqubo12: 'IPEA 阉牛屠宰量（Bois）',
      abqubv12: 'IPEA 公牛屠宰量（Novilhos）',
      abquva12: 'IPEA 母牛屠宰量（Vacas）',
      abquno12: 'IPEA 母犊屠宰量（Novilhas）'
    }[suffix]!,
    valueField: 'value',
    timeField: 'refdate',
    granularity: 'daily',
    unit: '千头',
    frequency: '日度',
    chain: classifyTable('brazil', `ipea_abate12_${suffix}`)
  })),
  // 巴西 ipea 屠宰重量（4 类）
  ...['abpebo12', 'abpebv12', 'abpeva12', 'abpeno12'].map((suffix) => ({
    id: `brazil-ipea_abate12_${suffix}-value`,
    source: 'brazil',
    table: `ipea_abate12_${suffix}`,
    title: {
      abpebo12: 'IPEA 阉牛屠宰量（吨）',
      abpebv12: 'IPEA 公牛屠宰量（吨）',
      abpeva12: 'IPEA 母牛屠宰量（吨）',
      abpeno12: 'IPEA 母犊屠宰量（吨）'
    }[suffix]!,
    valueField: 'value',
    timeField: 'refdate',
    granularity: 'daily',
    unit: '千吨',
    frequency: '日度',
    chain: classifyTable('brazil', `ipea_abate12_${suffix}`)
  })),
  {
    id: 'brazil-ipea_deral12_prbgo12-value',
    source: 'brazil',
    table: 'ipea_deral12_prbgo12',
    title: 'IPEA 牛肉/活牛价比（PR 州）',
    valueField: 'value',
    timeField: 'refdate',
    granularity: 'daily',
    unit: '指数',
    frequency: '日度',
    chain: classifyTable('brazil', 'ipea_deral12_prbgo12')
  },
  {
    id: 'brazil-ipea_ifs12_beefb12-value',
    source: 'brazil',
    table: 'ipea_ifs12_beefb12',
    title: 'IPEA 牛肉批发价指数',
    valueField: 'value',
    timeField: 'refdate',
    granularity: 'daily',
    unit: '指数',
    frequency: '日度',
    chain: classifyTable('brazil', 'ipea_ifs12_beefb12')
  },
  {
    id: 'brazil-ibge_slaughter_monthly-Animais_abatidos',
    source: 'brazil',
    table: 'ibge_slaughter_monthly',
    title: 'IBGE 全国屠宰量（头）',
    valueField: 'value',
    timeField: 'period',
    granularity: 'monthly',
    unit: '头',
    frequency: '季度',
    chain: classifyTable('brazil', 'ibge_slaughter_monthly')
  },
  {
    id: 'brazil-ibge_slaughter_state-valor',
    source: 'brazil',
    table: 'ibge_slaughter_state',
    title: 'IBGE 各州屠宰量（头）',
    valueField: 'valor',
    timeField: 'trimestre',
    granularity: 'monthly',
    unit: '头',
    frequency: '季度',
    chain: classifyTable('brazil', 'ibge_slaughter_state')
  },

  // ───────── 阿根廷 Argentina ─────────
  {
    id: 'argentina-magyp_cattle_price',
    source: 'argentina',
    table: 'magyp_cattle_price',
    title: 'MAGyP 牛价（Novillos）',
    valueField: 'NOVILLOS / Precio (KgVivo en Pesos)',
    timeField: 'period',
    granularity: 'monthly',
    unit: 'ARS/kg',
    frequency: '月度',
    chain: classifyTable('argentina', 'magyp_cattle_price')
  },
  {
    id: 'argentina-magyp_cattle_slaughter',
    source: 'argentina',
    table: 'magyp_cattle_slaughter',
    title: 'MAGyP 全国屠宰量（头）',
    valueField: 'TRANSFORMACIÓN / Faena Total País (Cabezas)',
    timeField: 'period',
    granularity: 'monthly',
    unit: '头',
    frequency: '月度',
    chain: classifyTable('argentina', 'magyp_cattle_slaughter')
  },
  {
    id: 'argentina-magyp_industry_indicators',
    source: 'argentina',
    table: 'magyp_industry_indicators',
    title: 'MAGyP 行业综合指标',
    valueField: 'all',
    timeField: 'period',
    granularity: 'monthly',
    unit: '综合',
    frequency: '月度',
    chain: classifyTable('argentina', 'magyp_industry_indicators')
  },
  {
    id: 'argentina-senasa_carne_pais',
    source: 'argentina',
    table: 'senasa_carne_pais',
    title: 'SENASA 牛肉出口目的地（按目的国）',
    valueField: 'total_ton',
    timeField: 'rubro',
    granularity: 'annual',
    unit: '吨',
    frequency: '年度',
    chain: classifyTable('argentina', 'senasa_carne_pais')
  },
  {
    id: 'argentina-ipcva_precios_gancho',
    source: 'argentina',
    table: 'ipcva_precios_gancho',
    title: 'IPCVA 屠钩价格（按品类）',
    valueField: 'all',
    timeField: 'date',
    granularity: 'daily',
    unit: 'ARS/kg',
    frequency: '日度',
    chain: classifyTable('argentina', 'ipcva_precios_gancho')
  },
  {
    id: 'argentina-ipcva_precios_pie',
    source: 'argentina',
    table: 'ipcva_precios_pie',
    title: 'IPCVA 活体价格（按重量）',
    valueField: 'all',
    timeField: 'date',
    granularity: 'daily',
    unit: 'ARS/kg',
    frequency: '日度',
    chain: classifyTable('argentina', 'ipcva_precios_pie')
  },
  {
    id: 'argentina-ipcva_consumer_prices',
    source: 'argentina',
    table: 'ipcva_consumer_prices',
    title: 'IPCVA 消费者价格（按品类）',
    valueField: 'all',
    timeField: 'period',
    granularity: 'monthly',
    unit: 'ARS/kg',
    frequency: '月度',
    chain: classifyTable('argentina', 'ipcva_consumer_prices')
  },
  {
    id: 'argentina-ipcva_avg_weights',
    source: 'argentina',
    table: 'ipcva_avg_weights',
    title: 'IPCVA 平均胴体重',
    valueField: 'all',
    timeField: 'period',
    granularity: 'monthly',
    unit: 'kg/头',
    frequency: '月度',
    chain: classifyTable('argentina', 'ipcva_avg_weights')
  },
  {
    id: 'argentina-ipcva_production',
    source: 'argentina',
    table: 'ipcva_production',
    title: 'IPCVA 牛肉产量',
    valueField: 'all',
    timeField: 'period',
    granularity: 'monthly',
    unit: '吨',
    frequency: '月度',
    chain: classifyTable('argentina', 'ipcva_production')
  },
  {
    id: 'argentina-magyp_mercosur_price',
    source: 'argentina',
    table: 'magyp_mercosur_price',
    title: 'MAGyP 南共市价格',
    valueField: 'all',
    timeField: 'period',
    granularity: 'monthly',
    unit: 'USD/kg',
    frequency: '月度',
    chain: classifyTable('argentina', 'magyp_mercosur_price')
  },
  {
    id: 'argentina-magyp_international_price',
    source: 'argentina',
    table: 'magyp_international_price',
    title: 'MAGyP 国际价格',
    valueField: 'all',
    timeField: 'period',
    granularity: 'monthly',
    unit: 'USD/kg',
    frequency: '月度',
    chain: classifyTable('argentina', 'magyp_international_price')
  },
  {
    id: 'argentina-senasa_lacteos_pais',
    source: 'argentina',
    table: 'senasa_lacteos_pais',
    title: 'SENASA 乳制品出口（按目的国）',
    valueField: 'all',
    timeField: 'rubro',
    granularity: 'annual',
    unit: '吨',
    frequency: '年度',
    chain: classifyTable('argentina', 'senasa_lacteos_pais')
  },
  {
    id: 'argentina-senasa_carne_rubro_mes',
    source: 'argentina',
    table: 'senasa_carne_rubro_mes',
    title: 'SENASA 牛肉出口（按品类月度）',
    valueField: 'all',
    timeField: 'rubro',
    granularity: 'monthly',
    unit: '吨',
    frequency: '月度',
    chain: classifyTable('argentina', 'senasa_carne_rubro_mes')
  },
  {
    id: 'argentina-senasa_crns_operaci_n_por_especie',
    source: 'argentina',
    table: 'senasa_crns_operaci_n_por_especie',
    title: 'SENASA CRNS 运营（按物种）',
    valueField: 'all',
    timeField: 'period',
    granularity: 'monthly',
    unit: '吨',
    frequency: '月度',
    chain: classifyTable('argentina', 'senasa_crns_operaci_n_por_especie')
  },

  // ───────── 乌拉圭 Uruguay ─────────
  {
    id: 'uruguay-inac_precios',
    source: 'uruguay',
    table: 'inac_precios',
    title: 'INAC 牛价（按品类）',
    valueField: 'value',
    timeField: 'year',
    granularity: 'annual',
    unit: 'USD/kg',
    frequency: '年度',
    chain: classifyTable('uruguay', 'inac_precios')
  },
  {
    id: 'uruguay-inac_faena_bovinos_mensual',
    source: 'uruguay',
    table: 'inac_faena_bovinos_mensual',
    title: 'INAC 全国屠宰量（按品类）',
    valueField: 'all',
    timeField: 'year',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('uruguay', 'inac_faena_bovinos_mensual')
  },
  {
    id: 'uruguay-inac_exportacion_destino',
    source: 'uruguay',
    table: 'inac_exportacion_destino',
    title: 'INAC 出口（按目的国）',
    valueField: 'value',
    timeField: 'year',
    granularity: 'annual',
    unit: 'USD',
    frequency: '年度',
    chain: classifyTable('uruguay', 'inac_exportacion_destino')
  },
  {
    id: 'uruguay-inac_exportacion_evolucion',
    source: 'uruguay',
    table: 'inac_exportacion_evolucion',
    title: 'INAC 出口演变',
    valueField: 'all',
    timeField: 'ano',
    granularity: 'annual',
    unit: 'USD千',
    frequency: '年度',
    chain: classifyTable('uruguay', 'inac_exportacion_evolucion')
  },
  {
    id: 'uruguay-inac_exportacion_mercados',
    source: 'uruguay',
    table: 'inac_exportacion_mercados',
    title: 'INAC 出口市场（按品类）',
    valueField: 'all',
    timeField: 'year',
    granularity: 'annual',
    unit: '吨',
    frequency: '年度',
    chain: classifyTable('uruguay', 'inac_exportacion_mercados')
  },
  {
    id: 'uruguay-inac_weekly_slaughter_bovinos',
    source: 'uruguay',
    table: 'inac_weekly_slaughter_bovinos',
    title: 'INAC 周度牛屠宰',
    valueField: 'all',
    timeField: 'year',
    granularity: 'weekly',
    unit: '头',
    frequency: '周度',
    chain: classifyTable('uruguay', 'inac_weekly_slaughter_bovinos')
  },
  {
    id: 'uruguay-inac_weekly_dressing_dcp3_bdd',
    source: 'uruguay',
    table: 'inac_weekly_dressing_dcp3_bdd',
    title: 'INAC 周度 Dressing（出肉率）',
    valueField: 'all',
    timeField: 'year',
    granularity: 'weekly',
    unit: '%',
    frequency: '周度',
    chain: classifyTable('uruguay', 'inac_weekly_dressing_dcp3_bdd')
  },
  {
    id: 'uruguay-inac_faena_edad',
    source: 'uruguay',
    table: 'inac_faena_edad',
    title: 'INAC 屠宰（按年龄）',
    valueField: 'all',
    timeField: 'year',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('uruguay', 'inac_faena_edad')
  },
  {
    id: 'uruguay-inac_faena_especie',
    source: 'uruguay',
    table: 'inac_faena_especie',
    title: 'INAC 屠宰（按物种）',
    valueField: 'all',
    timeField: 'year',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('uruguay', 'inac_faena_especie')
  },
  {
    id: 'uruguay-inac_faena_peso_categoria',
    source: 'uruguay',
    table: 'inac_faena_peso_categoria',
    title: 'INAC 屠宰（按重量分类）',
    valueField: 'all',
    timeField: 'year',
    granularity: 'annual',
    unit: '吨',
    frequency: '年度',
    chain: classifyTable('uruguay', 'inac_faena_peso_categoria')
  },
  {
    id: 'uruguay-inac_monthly_slaughter_serie_faena',
    source: 'uruguay',
    table: 'inac_monthly_slaughter_serie_faena',
    title: 'INAC 月度屠宰系列',
    valueField: 'all',
    timeField: 'year',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('uruguay', 'inac_monthly_slaughter_serie_faena')
  },
  {
    id: 'uruguay-inac_monthly_weights_bovinos',
    source: 'uruguay',
    table: 'inac_monthly_weights_bovinos',
    title: 'INAC 月度牛重',
    valueField: 'all',
    timeField: 'year',
    granularity: 'annual',
    unit: 'kg',
    frequency: '年度',
    chain: classifyTable('uruguay', 'inac_monthly_weights_bovinos')
  },
  {
    id: 'uruguay-inac_exportacion_exportador',
    source: 'uruguay',
    table: 'inac_exportacion_exportador',
    title: 'INAC 出口商',
    valueField: 'value',
    timeField: 'year',
    granularity: 'annual',
    unit: 'USD',
    frequency: '年度',
    chain: classifyTable('uruguay', 'inac_exportacion_exportador')
  },
  {
    id: 'uruguay-inac_exportacion_producto',
    source: 'uruguay',
    table: 'inac_exportacion_producto',
    title: 'INAC 出口产品',
    valueField: 'value',
    timeField: 'year',
    granularity: 'annual',
    unit: '吨',
    frequency: '年度',
    chain: classifyTable('uruguay', 'inac_exportacion_producto')
  },

  // ───────── 美国 USA ─────────
  {
    id: 'usa-usda_livestock_prices',
    source: 'usa',
    table: 'usda_livestock_prices',
    title: 'USDA 牛价（按 attribute）',
    valueField: 'amount',
    timeField: 'year_id',
    granularity: 'annual',
    unit: 'USD/cwt',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_livestock_prices')
  },
  {
    id: 'usa-usda_meat_supply',
    source: 'usa',
    table: 'usda_meat_supply',
    title: 'USDA 牛肉供给（按 attribute）',
    valueField: 'amount',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '百万磅',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_meat_supply')
  },
  {
    id: 'usa-nass_cattle_data',
    source: 'usa',
    table: 'nass_cattle_data',
    title: 'USDA NASS 牛数据',
    valueField: 'Value',
    timeField: 'year',
    granularity: 'annual',
    unit: '综合',
    frequency: '年度',
    chain: classifyTable('usa', 'nass_cattle_data')
  },
  {
    id: 'usa-usda_cattle_feeding',
    source: 'usa',
    table: 'usda_cattle_feeding',
    title: 'USDA 牛只育肥（季度）',
    valueField: 'all',
    timeField: 'timeperiod_desc',
    granularity: 'monthly',
    unit: '头',
    frequency: '季度',
    chain: classifyTable('usa', 'usda_cattle_feeding')
  },
  {
    id: 'usa-usda_cattle_inventory',
    source: 'usa',
    table: 'usda_cattle_inventory',
    title: 'USDA 牛存栏（原始 KV 表）',
    valueField: 'value',
    timeField: 'table_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_cattle_inventory')
  },
  {
    id: 'usa-usda_cattle_all_inventory',
    source: 'usa',
    table: 'usda_cattle_all_inventory',
    title: 'USDA 牛存栏总量（KV 表）',
    valueField: 'value',
    timeField: 'table_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_cattle_all_inventory')
  },
  {
    id: 'usa-usda_cattle_calf_crop',
    source: 'usa',
    table: 'usda_cattle_calf_crop',
    title: 'USDA 犊牛产量',
    valueField: 'value',
    timeField: 'table_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_cattle_calf_crop')
  },
  {
    id: 'usa-usda_cattle_cows',
    source: 'usa',
    table: 'usda_cattle_cows',
    title: 'USDA 母牛',
    valueField: 'value',
    timeField: 'table_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_cattle_cows')
  },
  {
    id: 'usa-usda_cattle_heifers',
    source: 'usa',
    table: 'usda_cattle_heifers',
    title: 'USDA 青年母牛',
    valueField: 'value',
    timeField: 'table_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_cattle_heifers')
  },
  {
    id: 'usa-usda_cattle_inshipments',
    source: 'usa',
    table: 'usda_cattle_inshipments',
    title: 'USDA 调入',
    valueField: 'value',
    timeField: 'table_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_cattle_inshipments')
  },
  {
    id: 'usa-usda_cattle_marketings',
    source: 'usa',
    table: 'usda_cattle_marketings',
    title: 'USDA 上市量',
    valueField: 'value',
    timeField: 'table_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_cattle_marketings')
  },
  {
    id: 'usa-usda_cattle_operations',
    source: 'usa',
    table: 'usda_cattle_operations',
    title: 'USDA 牛场数',
    valueField: 'value',
    timeField: 'table_id',
    granularity: 'annual',
    unit: '个',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_cattle_operations')
  },
  {
    id: 'usa-usda_cattle_steers',
    source: 'usa',
    table: 'usda_cattle_steers',
    title: 'USDA 阉牛',
    valueField: 'value',
    timeField: 'table_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_cattle_steers')
  },
  {
    id: 'usa-usda_dairy_annual',
    source: 'usa',
    table: 'usda_dairy_annual',
    title: 'USDA 奶业年度',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '综合',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_dairy_annual')
  },
  {
    id: 'usa-usda_dairy_cows_state',
    source: 'usa',
    table: 'usda_dairy_cows_state',
    title: 'USDA 奶牛按州',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_dairy_cows_state')
  },
  {
    id: 'usa-usda_dairy_milk_prod',
    source: 'usa',
    table: 'usda_dairy_milk_prod',
    title: 'USDA 牛奶产量',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '磅',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_dairy_milk_prod')
  },
  {
    id: 'usa-usda_dairy_milk_supply',
    source: 'usa',
    table: 'usda_dairy_milk_supply',
    title: 'USDA 牛奶供给',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '磅',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_dairy_milk_supply')
  },
  {
    id: 'usa-usda_dairy_product_supply',
    source: 'usa',
    table: 'usda_dairy_product_supply',
    title: 'USDA 奶制品供给',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '综合',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_dairy_product_supply')
  },
  {
    id: 'usa-usda_dairy_situation',
    source: 'usa',
    table: 'usda_dairy_situation',
    title: 'USDA 奶业形势',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '综合',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_dairy_situation')
  },
  {
    id: 'usa-usda_feeder_supply',
    source: 'usa',
    table: 'usda_feeder_supply',
    title: 'USDA 育肥供给',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_feeder_supply')
  },
  {
    id: 'usa-usda_heifers_herd',
    source: 'usa',
    table: 'usda_heifers_herd',
    title: 'USDA 青年母牛群',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_heifers_herd')
  },
  {
    id: 'usa-usda_livestock_slaughter',
    source: 'usa',
    table: 'usda_livestock_slaughter',
    title: 'USDA 牲畜屠宰（KV 表）',
    valueField: 'value',
    timeField: 'table_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_livestock_slaughter')
  },
  {
    id: 'usa-usda_meat_stats',
    source: 'usa',
    table: 'usda_meat_stats',
    title: 'USDA 肉统计',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '综合',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_meat_stats')
  },
  {
    id: 'usa-usda_slaughter_avg_dressed_weight',
    source: 'usa',
    table: 'usda_slaughter_avg_dressed_weight',
    title: 'USDA 平均胴体重',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '磅',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_slaughter_avg_dressed_weight')
  },
  {
    id: 'usa-usda_slaughter_avg_live_weight',
    source: 'usa',
    table: 'usda_slaughter_avg_live_weight',
    title: 'USDA 平均活体重',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '磅',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_slaughter_avg_live_weight')
  },
  {
    id: 'usa-usda_slaughter_calves_commercial',
    source: 'usa',
    table: 'usda_slaughter_calves_commercial',
    title: 'USDA 犊牛商业屠宰',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_slaughter_calves_commercial')
  },
  {
    id: 'usa-usda_slaughter_cattle_commercial',
    source: 'usa',
    table: 'usda_slaughter_cattle_commercial',
    title: 'USDA 牛商业屠宰',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_slaughter_cattle_commercial')
  },
  {
    id: 'usa-usda_slaughter_cattle_fi',
    source: 'usa',
    table: 'usda_slaughter_cattle_fi',
    title: 'USDA 牛 FI 屠宰',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_slaughter_cattle_fi')
  },
  {
    id: 'usa-usda_slaughter_hogs_fi',
    source: 'usa',
    table: 'usda_slaughter_hogs_fi',
    title: 'USDA 猪 FI 屠宰',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_slaughter_hogs_fi')
  },
  {
    id: 'usa-usda_slaughter_pct_change',
    source: 'usa',
    table: 'usda_slaughter_pct_change',
    title: 'USDA 屠宰同比',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '%',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_slaughter_pct_change')
  },
  {
    id: 'usa-usda_slaughter_red_meat_comm',
    source: 'usa',
    table: 'usda_slaughter_red_meat_comm',
    title: 'USDA 红肉商业',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '磅',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_slaughter_red_meat_comm')
  },
  {
    id: 'usa-usda_slaughter_red_meat_prod',
    source: 'usa',
    table: 'usda_slaughter_red_meat_prod',
    title: 'USDA 红肉产量',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '磅',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_slaughter_red_meat_prod')
  },
  {
    id: 'usa-usda_slaughter_red_meat_prod_state',
    source: 'usa',
    table: 'usda_slaughter_red_meat_prod_state',
    title: 'USDA 红肉按州',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '磅',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_slaughter_red_meat_prod_state')
  },
  {
    id: 'usa-usda_slaughter_sheep_fi',
    source: 'usa',
    table: 'usda_slaughter_sheep_fi',
    title: 'USDA 羊 FI 屠宰',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_slaughter_sheep_fi')
  },
  {
    id: 'usa-usda_weekly_meat_production',
    source: 'usa',
    table: 'usda_weekly_meat_production',
    title: 'USDA 周度肉产量',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: '磅',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_weekly_meat_production')
  },
  // 注：原周度表只 1 行（1 周数据），已降级为年度展示；如后续采集恢复多周数据可改回 weekly
  {
    id: 'usa-usda_wholesale_prices',
    source: 'usa',
    table: 'usda_wholesale_prices',
    title: 'USDA 批发价（按品类）',
    valueField: 'all',
    timeField: 'year_id',
    granularity: 'annual',
    unit: 'USD/磅',
    frequency: '年度',
    chain: classifyTable('usa', 'usda_wholesale_prices')
  },

  // ───────── 澳大利亚 Australia ─────────
  {
    id: 'australia-aus_export_price_idx',
    source: 'australia',
    table: 'aus_export_price_idx',
    title: 'ABS 出口价格指数（按品类）',
    valueField: 'value',
    timeField: 'period',
    granularity: 'monthly',
    unit: '指数',
    frequency: '季度',
    chain: classifyTable('australia', 'aus_export_price_idx')
  },
  {
    id: 'australia-aus_slaughter_v2',
    source: 'australia',
    table: 'aus_slaughter_v2',
    title: 'ABS 屠宰量（按州/品类）',
    valueField: 'value',
    timeField: 'period',
    granularity: 'monthly',
    unit: '千头',
    frequency: '季度',
    chain: classifyTable('australia', 'aus_slaughter_v2')
  },
  {
    id: 'australia-aus_meat_prod_v2',
    source: 'australia',
    table: 'aus_meat_prod_v2',
    title: 'ABS 肉产量（按州）',
    valueField: 'value',
    timeField: 'period',
    granularity: 'monthly',
    unit: '吨',
    frequency: '季度',
    chain: classifyTable('australia', 'aus_meat_prod_v2')
  },

  // ───────── 加拿大 Canada ─────────
  {
    id: 'canada-statcan_livestock_value_per_head',
    source: 'canada',
    table: 'statcan_livestock_value_per_head',
    title: 'StatCan 牛只价值',
    valueField: 'VALUE',
    timeField: 'REF_DATE',
    granularity: 'annual',
    unit: 'CAD/头',
    frequency: '年度',
    chain: classifyTable('canada', 'statcan_livestock_value_per_head')
  },
  {
    id: 'canada-statcan_cattle_supply_disp',
    source: 'canada',
    table: 'statcan_cattle_supply_disp',
    title: 'StatCan 牛供需（按品类）',
    valueField: 'VALUE',
    timeField: 'REF_DATE',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('canada', 'statcan_cattle_supply_disp')
  },
  {
    id: 'canada-statcan_cattle_inventory',
    source: 'canada',
    table: 'statcan_cattle_inventory',
    title: 'StatCan 牛存栏（按州）',
    valueField: 'VALUE',
    timeField: 'REF_DATE',
    granularity: 'annual',
    unit: '头',
    frequency: '年度',
    chain: classifyTable('canada', 'statcan_cattle_inventory')
  },
  {
    id: 'canada-statcan_farm_product_prices',
    source: 'canada',
    table: 'statcan_farm_product_prices',
    title: 'StatCan 农产品价格（按品类）',
    valueField: 'VALUE',
    timeField: 'REF_DATE',
    granularity: 'monthly',
    unit: 'CAD',
    frequency: '月度',
    chain: classifyTable('canada', 'statcan_farm_product_prices')
  },
  {
    id: 'canada-statcan_crop_acreage',
    source: 'canada',
    table: 'statcan_crop_acreage',
    title: 'StatCan 作物面积（按作物）',
    valueField: 'VALUE',
    timeField: 'REF_DATE',
    granularity: 'annual',
    unit: '英亩',
    frequency: '年度',
    chain: classifyTable('canada', 'statcan_crop_acreage')
  },
  {
    id: 'canada-statcan_seed_crush',
    source: 'canada',
    table: 'statcan_seed_crush',
    title: 'StatCan 种子加工',
    valueField: 'VALUE',
    timeField: 'REF_DATE',
    granularity: 'annual',
    unit: '吨',
    frequency: '年度',
    chain: classifyTable('canada', 'statcan_seed_crush')
  },

  // ───────── 新西兰 New Zealand ─────────
  {
    id: 'new_zealand-nz_livestock',
    source: 'new_zealand',
    table: 'nz_livestock',
    title: 'NZ 牲畜存栏（Total New Zealand）',
    valueField: 'value',
    timeField: 'year',
    granularity: 'annual',
    unit: '头',
    frequency: '年度（June 30 快照）',
    chain: classifyTable('new_zealand', 'nz_livestock')
  },
  {
    id: 'new_zealand-nz_weekly_slaughter',
    source: 'new_zealand',
    table: 'nz_weekly_slaughter',
    title: 'NZ 周度牛屠宰（National Total Beef）',
    valueField: 'thiscumulative',
    timeField: 'season',
    granularity: 'weekly',
    unit: '头',
    frequency: '周度',
    chain: classifyTable('new_zealand', 'nz_weekly_slaughter')
  },

  // ───────── 欧盟 Europe ─────────
  {
    id: 'europe-euro_meat_prod',
    source: 'europe',
    table: 'euro_meat_prod',
    title: 'Eurostat 牛肉产量（按国家/品类）',
    valueField: 'value',
    timeField: 'period',
    granularity: 'monthly',
    unit: '吨',
    frequency: '月度',
    chain: classifyTable('europe', 'euro_meat_prod')
  },
  {
    id: 'europe-euro_slaughter',
    source: 'europe',
    table: 'euro_slaughter',
    title: 'Eurostat 屠宰量（按国家/半年段）',
    valueField: 'value',
    timeField: 'month_period',
    granularity: 'monthly',
    unit: '千头',
    frequency: '半年段',
    chain: classifyTable('europe', 'euro_slaughter')
  },
  {
    id: 'europe-euro_milk',
    source: 'europe',
    table: 'euro_milk',
    title: 'Eurostat 牛奶产量（按国家）',
    valueField: 'value',
    timeField: 'year',
    granularity: 'annual',
    unit: '吨',
    frequency: '年度',
    chain: classifyTable('europe', 'euro_milk')
  },

  // ───────── 气候 Climate ─────────
  ...[
    'nasa_gistemp',
    'oni',
    'soi',
    'ao_aao',
    'atl_sst',
    'ea_wr',
    'iod',
    'mei',
    'mjo_vp200',
    'nao',
    'nino_sst',
    'nino_weekly',
    'olr',
    'pac_warmpool',
    'pdo',
    'qbo',
    'teleconn',
    'tna_tsa',
    'tni',
    'whwp'
  ].map((t) => ({
    id: `climate-${t}`,
    source: 'climate',
    table: t,
    title: `气候指数 ${t.toUpperCase()}`,
    valueField: 'auto',
    timeField: t === 'oni' || t === 'nino_weekly' ? 'season' : 'year',
    granularity: t === 'soi' ? 'monthly' : 'annual',
    unit: '指数',
    frequency: t === 'oni' || t === 'nino_weekly' ? '3 月滑动' : '年度',
    chain: classifyTable('climate', t)
  })),

  // ───────── 全球 ─────────
  {
    id: 'comtrade-comtrade_trade',
    source: 'comtrade',
    table: 'comtrade_trade',
    title: 'UN Comtrade 进出口（按 reporter/hs_code）',
    valueField: 'value_usd',
    timeField: 'year',
    granularity: 'annual',
    unit: 'USD',
    frequency: '年度',
    chain: classifyTable('comtrade', 'comtrade_trade')
  },
  {
    id: 'fao-fao_prices',
    source: 'fao',
    table: 'fao_prices',
    title: 'FAO Producer Price Index（按国家/品类）',
    valueField: 'value',
    timeField: 'year',
    granularity: 'annual',
    unit: 'PPI 指数',
    frequency: '年度',
    chain: classifyTable('fao', 'fao_prices')
  }
]

/**
 * 按来源筛选元数据
 */
export function getChartsBySource(source: string): ChartMetadata[] {
  return CHART_METADATA.filter((c) => c.source === source)
}

/**
 * 按产业链分组（顺序：上游 → 中游 → 下游）
 */
export function groupByChain(charts: ChartMetadata[]): Record<ChainType, ChartMetadata[]> {
  const groups: Record<ChainType, ChartMetadata[]> = {
    upstream: [],
    midstream: [],
    downstream: []
  }
  for (const c of charts) {
    groups[c.chain.chain].push(c)
  }
  return groups
}

/**
 * 统计每个来源的产业链分布
 */
export function getChainDistribution(source?: string): Record<ChainType, number> {
  const list = source ? getChartsBySource(source) : CHART_METADATA
  const dist: Record<ChainType, number> = { upstream: 0, midstream: 0, downstream: 0 }
  for (const c of list) {
    dist[c.chain.chain]++
  }
  return dist
}
