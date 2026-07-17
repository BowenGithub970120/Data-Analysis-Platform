/**
 * 气候数据聚合（cattle_climate.db 20 张表）
 * ===================
 * 从 country-aggregator.ts 拆分而来。
 * 包含 CLIMATE_META / NINO_REGIONS 常量和 aggregateClimateData 函数。
 */

import type {
  ChartMeta,
  ClimateData,
  ClimateEffect,
  ClimateJudgment,
  ClimatePoint,
  EnsoDiagnosis,
  MjoRmmPoint,
  SuperpositionDiagnosis,
  SuperpositionKey,
  TeleconnectionDiagnosis
} from '@/types/cattle-global'
import { tbl, num, sortByDate, normDate, rowsToRecords } from './helpers'
import { fetchAllPages } from './fetcher'
import { getSourceTables } from '@/api/market/cattle-global'
import {
  extractGrainFutures,
  extractQbo,
  extractPastureDrought,
  extractPastureNdvi,
  extractPastureSpei,
  extractPastureWeatherDaily,
  extractPastureWeatherMonthly,
  extractNassPastureCondition,
  extractUsPdsiState,
  extractNassCropProgress
} from './climate-extra-aggregator'

/** 气候图表元数据 */
export const CLIMATE_META = {
  oni: {
    frequency: '季节',
    source: 'NOAA CPC',
    unit: '℃',
    interpretation:
      'ONI（海洋尼诺指数）= Niño 3.4 区 SST 异常的 3 个月滑动平均。ONI > +0.5 持续 5 个月 = 厄尔尼诺事件；ONI < -0.5 持续 5 个月 = 拉尼娜事件。厄尔尼诺 → 巴西南部/阿根廷/澳洲东部偏旱，牛肉产量承压；拉尼娜 → 澳洲/阿根廷偏湿，牧草丰产。',
    interpretLatest: (v: number | null) =>
      v == null
        ? ''
        : v > 0.5
          ? '当前 ONI = ' +
            v.toFixed(2) +
            '，处于厄尔尼诺状态（>+0.5）。巴西南部/阿根廷/澳洲东部偏旱，牛肉产量承压。'
          : v < -0.5
            ? '当前 ONI = ' +
              v.toFixed(2) +
              '，处于拉尼娜状态（<-0.5）。澳洲/阿根廷偏湿，牧草丰产。'
            : '当前 ONI = ' + v.toFixed(2) + '，处于中性状态（-0.5~+0.5）。ENSO 无明显信号。'
  } as ChartMeta,
  roni: {
    frequency: '季节',
    source: 'NOAA CPC',
    unit: '℃',
    interpretation:
      'RONI（相对海洋尼诺指数）= Niño 3.4 区 SST 距平 − 热带平均(20°N~20°S) SST 距平，方差调整后与原始 Niño 3.4 一致。RONI 去除了全球变暖趋势对 ENSO 判断的干扰，2026年5月起替代 ONI 成为 NOAA 官方 ENSO 指数。RONI > +0.5 = 厄尔尼诺；RONI < -0.5 = 拉尼娜。',
    interpretLatest: (v: number | null) =>
      v == null
        ? ''
        : v > 0.5
          ? '当前 RONI = ' +
            v.toFixed(2) +
            '，处于厄尔尼诺状态（>+0.5）。RONI 已去除全球变暖趋势，信号更纯粹。'
          : v < -0.5
            ? '当前 RONI = ' +
              v.toFixed(2) +
              '，处于拉尼娜状态（<-0.5）。RONI 已去除全球变暖趋势，信号更纯粹。'
            : '当前 RONI = ' + v.toFixed(2) + '，处于中性状态（-0.5~+0.5）。'
  } as ChartMeta,
  soi: {
    frequency: '月度',
    source: 'NOAA CPC',
    unit: '指数',
    interpretation:
      'SOI（南方涛动指数）= 塔希提与达尔文气压差。SOI < -8 = 厄尔尼诺信号；SOI > +8 = 拉尼娜信号。与 ONI 互为验证，两者一致时 ENSO 判断置信度高。',
    interpretLatest: (v: number | null) =>
      v == null
        ? ''
        : v < -8
          ? '当前 SOI = ' + v.toFixed(1) + '，厄尔尼诺信号（<-8）。'
          : v > 8
            ? '当前 SOI = ' + v.toFixed(1) + '，拉尼娜信号（>+8）。'
            : '当前 SOI = ' + v.toFixed(1) + '，中性区间。'
  } as ChartMeta,
  mei: {
    frequency: '双月',
    source: 'NOAA CPC',
    unit: '指数',
    interpretation:
      'MEI（多变量ENSO指数）综合海温、气压、风、云量 5 个变量，比 ONI 更全面。> +0.5 厄尔尼诺，< -0.5 拉尼娜。与 ONI/SOI 三者交叉验证，减少单指标误判。',
    interpretLatest: (v: number | null) =>
      v == null
        ? ''
        : v > 0.5
          ? '当前 MEI = ' + v.toFixed(2) + '，厄尔尼诺信号（>+0.5）。'
          : v < -0.5
            ? '当前 MEI = ' + v.toFixed(2) + '，拉尼娜信号（<-0.5）。'
            : '当前 MEI = ' + v.toFixed(2) + '，中性。'
  } as ChartMeta,
  ninoSst: {
    frequency: '月度',
    source: 'NOAA CPC',
    unit: '℃',
    interpretation:
      'Niño 1+2/3/3.4/4 四个区域的月度 SST 异常值。Niño 1+2 最敏感、波动最大；Niño 3.4 是官方 ENSO 判定基准；Niño 4 变化最慢，代表深层海洋信号。四区同步升温 = 强 ENSO 事件。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前 Niño 3.4 SST 异常 = ' + v.toFixed(2) + '℃。'
  } as ChartMeta,
  ninoWeekly: {
    frequency: '周度',
    source: 'NOAA CPC',
    unit: '℃',
    interpretation:
      'Niño 各区周度 SST，高频监测 ENSO 演变。默认显示 Niño 3.4 区（ENSO 官方基准）。周度数据比月度提前 2-4 周捕捉趋势转向，适合跟踪实时 ENSO 状态。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '最新 Niño 3.4 周度 SST 异常 = ' + v.toFixed(2) + '℃。'
  } as ChartMeta,
  pdo: {
    frequency: '月度',
    source: 'NOAA PSL',
    unit: '指数',
    interpretation:
      'PDO（太平洋年代际振荡）= 北太平洋 SST 异常的 20-30 年周期。正相位（暖）放大厄尔尼诺效应，负相位（冷）放大拉尼娜效应。当前处于负相位则拉尼娜对牧区的影响被放大。',
    interpretLatest: (v: number | null) =>
      v == null
        ? ''
        : v > 0
          ? '当前 PDO = ' + v.toFixed(2) + '，正相位（暖），放大厄尔尼诺效应。'
          : '当前 PDO = ' + v.toFixed(2) + '，负相位（冷），放大拉尼娜效应。'
  } as ChartMeta,
  pacWarmpool: {
    frequency: '月度',
    source: 'NOAA PSL',
    unit: '指数',
    interpretation:
      '太平洋暖池指数 = 西太平洋暖水区面积/强度。暖池扩张 → 厄尔尼诺倾向增强，澳洲/印尼偏旱；暖池收缩 → 拉尼娜倾向。是 ENSO 的前瞻指标。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前太平洋暖池指数 = ' + v.toFixed(2) + '。'
  } as ChartMeta,
  whwp: {
    frequency: '月度',
    source: 'NOAA PSL',
    unit: '异常',
    interpretation:
      '西半球暖池面积异常 = 大西洋+东太平洋暖水区。面积扩大 → 大西洋飓风季活跃，美国东南部降水偏多；墨西哥湾牧区需关注洪水风险。',
    interpretLatest: (v: number | null) => (v == null ? '' : '当前 WHWP = ' + v.toFixed(2) + '。')
  } as ChartMeta,
  iod: {
    frequency: '月度',
    source: 'NOAA CPC (ERSSTv5)',
    unit: '℃',
    interpretation:
      'DMI 月度指数（NOAA CPC ERSSTv5）= 印度洋偶极子月度均值。用于验证 IOD 周度指数的中长期趋势，不作为主分析依据。正 IOD（> +0.4）→ 澳洲东南部干旱；负 IOD（< -0.4）→ 澳洲湿润。',
    interpretLatest: (v: number | null) =>
      v == null
        ? ''
        : v > 0.4
          ? '当前月度 DMI = ' + v.toFixed(2) + '，正相位（>+0.4），验证周度 IOD 趋势。'
          : v < -0.4
            ? '当前月度 DMI = ' + v.toFixed(2) + '，负相位（<-0.4），验证周度 IOD 趋势。'
            : '当前月度 DMI = ' + v.toFixed(2) + '，中性。'
  } as ChartMeta,
  iodWeekly: {
    frequency: '周度',
    source: 'BOM (澳大利亚气象局)',
    unit: '℃',
    interpretation:
      'IOD 周度指数（BOM，主分析数据源）= 基于每周更新的海温观测计算印度洋偶极子指数。比月度 DMI 更及时（快 2-3 周），适合监测 IOD 事件的起始、发展和衰减全过程。正 IOD → 澳洲干旱；负 IOD → 澳洲湿润。',
    interpretLatest: (v: number | null) =>
      v == null
        ? ''
        : v > 0.4
          ? '当前 IOD = ' + v.toFixed(2) + '，正相位（>+0.4），澳洲东南部偏旱。'
          : v < -0.4
            ? '当前 IOD = ' + v.toFixed(2) + '，负相位（<-0.4），澳洲湿润。'
            : '当前 IOD = ' + v.toFixed(2) + '，中性。'
  } as ChartMeta,
  aoAao: {
    frequency: '月度',
    source: 'NOAA CPC',
    unit: '指数',
    interpretation:
      'AO（北极涛动）/AAO（南极涛动）= 极地与中纬度气压差的环形模态。正相位 → 极地冷空气被锁住，中纬度偏暖；负相位 → 冷空气南下，美国/欧洲/阿根廷可能出现寒潮，影响越冬牧草。',
    interpretLatest: (v: number | null) =>
      v == null
        ? ''
        : v > 0
          ? '当前 AO = ' + v.toFixed(2) + '，正相位，冷空气被锁在极地，中纬度偏暖。'
          : '当前 AO = ' + v.toFixed(2) + '，负相位，冷空气可能南下影响牧区。'
  } as ChartMeta,
  nao: {
    frequency: '月度',
    source: 'NOAA PSL',
    unit: '指数',
    interpretation:
      'NAO（北大西洋涛动）= 冰岛低压与亚速尔高压的跷跷板。正 NAO → 美国东部/北欧暖湿，欧洲牧草生长季延长；负 NAO → 美国东部冷冬、欧洲干冷，饲料成本上升。',
    interpretLatest: (v: number | null) =>
      v == null
        ? ''
        : v > 0
          ? '当前 NAO = ' + v.toFixed(2) + '，正相位，美国东部/北欧暖湿。'
          : '当前 NAO = ' + v.toFixed(2) + '，负相位，美国东部/欧洲偏冷，饲料成本承压。'
  } as ChartMeta,
  eaWr: {
    frequency: '月度',
    source: 'NOAA PSL',
    unit: '指数',
    interpretation:
      'EA/WR（东大西洋-西俄罗斯模式）影响欧亚大陆夏季降水分布。正相位 → 西欧偏湿、俄罗斯偏旱；负相位反之。影响欧洲饲料谷物产区（法国/德国/黑海）的产量预期。',
    interpretLatest: (v: number | null) => (v == null ? '' : '当前 EA/WR = ' + v.toFixed(2) + '。')
  } as ChartMeta,
  teleconn: {
    frequency: '月度',
    source: 'NOAA PSL',
    unit: '指数',
    interpretation:
      '全球遥相关综合指标，展示 ENSO 信号向全球各区域的传导强度。用于判断当前 ENSO 事件对具体牧区的影响是否被其他气候模式抵消或增强。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前遥相关指数 = ' + v.toFixed(2) + '。'
  } as ChartMeta,
  atlSst: {
    frequency: '月度',
    source: 'NOAA CPC',
    unit: '℃',
    interpretation:
      '大西洋 SST 异常（热带北大西洋 + 热带南大西洋）。热带北大西洋偏暖 → 巴西东北部干旱、亚马逊南部降水减少，影响巴西牛肉主产区的牧草生长。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前大西洋 SST 异常 = ' + v.toFixed(2) + '℃。'
  } as ChartMeta,
  tnaTsa: {
    frequency: '月度',
    source: 'NOAA PSL',
    unit: '℃',
    interpretation:
      'TNA（热带北大西洋）/TSA（热带南大西洋）SST 指数。TNA 偏暖 → 影响北大西洋飓风季 + 西非季风；TSA 偏暖 → 影响巴西南部降水。两者均与巴西牧区相关。',
    interpretLatest: (v: number | null) => (v == null ? '' : '当前 TNA = ' + v.toFixed(2) + '℃。')
  } as ChartMeta,
  tni: {
    frequency: '月度',
    source: 'NOAA PSL',
    unit: '指数',
    interpretation:
      'TNI（跨尼诺指数）= Niño 1+2 减 Niño 4 的 SST 差，衡量 ENSO 的东西梯度。正值 = 东太平洋型厄尔尼诺（传统型），负值 = 中太平洋型（Modoki）。不同类型对全球牧区的影响路径不同。',
    interpretLatest: (v: number | null) => (v == null ? '' : '当前 TNI = ' + v.toFixed(2) + '。')
  } as ChartMeta,
  gistempMonthly: {
    frequency: '月度',
    source: 'NASA GISS',
    unit: '℃',
    interpretation:
      'NASA GISS 全球地表温度异常（月度热力图）。色块越红 = 该月越暖。近 10 年几乎全红 → 全球变暖趋势明确，长期推高牧区热应激风险和饲料成本。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '最新全球温度异常 = ' + v.toFixed(2) + '℃（相对 1951-1980 均值）。'
  } as ChartMeta,
  gistempAnnual: {
    frequency: '年度',
    source: 'NASA GISS',
    unit: '℃',
    interpretation:
      'NASA GISS 全球年均温度异常趋势。逐年上升趋势 = 全球变暖加速，牧区极端高温事件频率增加。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '最新年均温度异常 = ' + v.toFixed(2) + '℃。'
  } as ChartMeta,
  mjoVp200: {
    frequency: '月度聚合',
    source: 'NOAA CPC',
    unit: '速度势',
    interpretation:
      'MJO（热带季节内振荡）200hPa 速度势。MJO 是 30-60 天周期的热带对流脉冲，影响季风爆发和降水分布。MJO 活跃相位 → 澳洲北部/印尼降水偏多，有利牧草。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前 MJO 200hPa 速度势 = ' + v.toFixed(2) + '。'
  } as ChartMeta,
  olr: {
    frequency: '月度',
    source: 'NOAA CPC',
    unit: 'W/m²',
    interpretation:
      'OLR（向外长波辐射）异常。OLR 偏低 = 云量多/对流强/降水多；OLR 偏高 = 晴空/干旱。是监测热带牧区（巴西/澳洲）降水的辅助指标。',
    interpretLatest: (v: number | null) =>
      v == null
        ? ''
        : v < 0
          ? '当前 OLR = ' + v.toFixed(2) + '，偏低 → 云量多/降水多。'
          : '当前 OLR = ' + v.toFixed(2) + '，偏高 → 晴空/偏旱。'
  } as ChartMeta,
  amo: {
    frequency: '月度',
    source: 'NOAA NCEI ERSSTv5',
    unit: '℃',
    interpretation:
      'AMO（大西洋多年代际振荡）= 北大西洋 SST 异常的 60-80 年周期。正相位（>0）→ 美国东部/巴西东北部偏暖偏旱，负相位反之。是十年尺度气候背景的核心指标，影响美国东南部和巴西东北部牧区的长期降水趋势。',
    interpretLatest: (v: number | null) =>
      v == null
        ? ''
        : v > 0
          ? '当前 AMO = ' + v.toFixed(2) + '，正相位，美国东部/巴西东北部偏暖偏旱。'
          : '当前 AMO = ' + v.toFixed(2) + '，负相位，大西洋偏冷周期。'
  } as ChartMeta,
  nino34Bom: {
    frequency: '月度',
    source: 'NOAA PSL',
    unit: '℃',
    interpretation:
      'Niño-3.4 SST 异常 = NOAA PSL 发布的 Niño 3.4 区海表温度异常（月度）。与 ONI（3个月滑动平均）互补，反映原始月度 ENSO 信号。正值 → 厄尔尼诺倾向，负值 → 拉尼娜倾向。',
    interpretLatest: (v: number | null) =>
      v == null
        ? ''
        : v > 0.5
          ? '当前 Niño-3.4 = ' + v.toFixed(2) + '℃，厄尔尼诺阈值（>+0.5）。'
          : v < -0.5
            ? '当前 Niño-3.4 = ' + v.toFixed(2) + '℃，拉尼娜阈值（<-0.5）。'
            : '当前 Niño-3.4 = ' + v.toFixed(2) + '℃，中性。'
  } as ChartMeta,
  mjoRmm: {
    frequency: '日度',
    source: 'NOAA PSL OMI',
    unit: '指数',
    interpretation:
      'MJO（热带季节内振荡）OMI 指数（OLR MJO Index）。BOM RMM 已于 2024-02 停更，改用 NOAA PSL OMI。OMI(PC2)≈RMM(PC1), -OMI(PC1)≈RMM(PC2)。振幅 >1 为活跃 MJO。相位 4-6 → 澳洲北部/印尼降水偏多；相位 8-1 → 南美降水偏多。是 30-60 天尺度的牧区降水短期预测核心工具。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前 MJO 振幅 = ' + v.toFixed(2) + '。'
  } as ChartMeta,
  // ── F. 扩展数据 Meta ──
  grainFutures: {
    frequency: '日度',
    source: 'CBOT (CME Group)',
    unit: '美分/蒲式耳',
    interpretation:
      '谷物期货连续合约 K 线（玉米 ZC / 小麦 ZW / 大豆 ZS）。谷物价格直接影响饲料成本，进而传导至牛肉生产成本。玉米-大豆比价反映饲料配方替代空间。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '最新收盘价 = ' + v.toFixed(2) + ' 美分/蒲式耳。'
  } as ChartMeta,
  qbo: {
    frequency: '月度',
    source: 'NOAA PSL',
    unit: 'm/s',
    interpretation:
      'QBO（准两年振荡）= 赤道平流层纬向风的约 28 个月周期。东风相位（负值）→ 北大西洋飓风活跃，影响美国东南部牧区；西风相位（正值）→ 飓风抑制。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前 QBO 30hPa = ' + v.toFixed(2) + ' m/s。'
  } as ChartMeta,
  pastureDrought: {
    frequency: '月度',
    source: 'ERA5 / 牧区干旱指数模型',
    unit: '指数',
    interpretation:
      '牧区干旱指数 = 综合降水异常 + 温度异常 + 土壤水分亏缺。指数越高 = 干旱越严重。正值区 → 牧草产量承压，牛只增重减缓。按牧区（region）分组展示。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前牧区干旱指数 = ' + v.toFixed(2) + '。'
  } as ChartMeta,
  pastureNdvi: {
    frequency: '月度',
    source: 'MODIS / ERA5',
    unit: '指数',
    interpretation:
      '牧区 NDVI 植被指数 = 卫星遥感归一化植被指数。高值（>0.6）= 植被茂盛/牧草丰产；低值（<0.3）= 植被稀疏/干旱。辅助判断牧区牧草生长状况。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前牧区土壤湿度 = ' + v.toFixed(2) + '。'
  } as ChartMeta,
  pastureSpei: {
    frequency: '月度',
    source: 'ERA5 / SPEI 模型',
    unit: '指数',
    interpretation:
      'SPEI（标准化降水蒸散指数）= 综合考虑降水和潜在蒸散的水分平衡指数。SPEI < -1 = 干旱；SPEI > +1 = 湿润。1/3/6/12 月尺度分别对应短期/中期/长期干旱监测。',
    interpretLatest: (v: number | null) => (v == null ? '' : '当前 SPEI = ' + v.toFixed(2) + '。')
  } as ChartMeta,
  pastureWeatherDaily: {
    frequency: '日度',
    source: 'ERA5 / GFS',
    unit: '℃ / mm / %',
    interpretation:
      '牧区日度天气观测 = 平均温度 + 降水量 + 平均湿度。用于短期牧区天气监测和极端事件预警。高温+低湿 → 热应激风险；连续降水 → 洪涝/泥泞风险。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前日平均温度 = ' + v.toFixed(1) + '℃。'
  } as ChartMeta,
  pastureWeatherMonthly: {
    frequency: '月度',
    source: 'ERA5 / GFS 聚合',
    unit: '℃ / mm / 天',
    interpretation:
      '牧区月度天气聚合 = 月均温度 + 月降水总量 + THI>72 天数。THI（温湿指数）> 72 的天数反映当月热应激强度，直接影响牛只采食量和增重。THI>72 天数 > 15 天 → 显著减产风险。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前月均温度 = ' + v.toFixed(1) + '℃。'
  } as ChartMeta
}

const EMPTY_CLIMATE: ClimateData = {
  oni: [],
  roni: [],
  soi: [],
  mei: [],
  ninoSstAnom: [],
  ninoWeekly: [],
  pdo: [],
  pacWarmpool: [],
  whwp: [],
  iod: [],
  iodWeekly: [],
  aoAao: [],
  nao: [],
  eaWr: [],
  teleconn: [],
  atlSst: [],
  tnaTsa: [],
  tni: [],
  gistempMonthly: [],
  gistempAnnual: [],
  mjoVp200: [],
  olr: [],
  // P0 新增
  amo: [],
  mjoRmm: [],
  nino34Bom: [],
  // F. 扩展数据
  grainFutures: [],
  qbo: [],
  pastureDrought: [],
  pastureNdvi: [],
  pastureSpei: [],
  pastureWeatherDaily: [],
  pastureWeatherMonthly: [],
  nassPastureCondition: [],
  pdsiState: [],
  nassCropProgress: []
}

/** 季节标签→月份映射（DJF 跨年用上一年的 12 月） */
const SEASON_TO_MONTH: Record<string, number> = {
  DJF: 12,
  JFM: 1,
  FMA: 2,
  MAM: 3,
  AMJ: 4,
  MJJ: 5,
  JJA: 6,
  JAS: 7,
  ASO: 8,
  SON: 9,
  OND: 10,
  NDJ: 11
}

/** Niño各区经度列表（用于 nino_weekly select） */
export const NINO_REGIONS = [
  { key: 'nino12', label: 'Niño 1+2 区' },
  { key: 'nino3', label: 'Niño 3 区' },
  { key: 'nino34', label: 'Niño 3.4 区（ENSO官方基准）' },
  { key: 'nino4', label: 'Niño 4 区' }
] as const

/** MJO 200hPa 速度势 10 个经度（E1 热力图 y 轴） */
const MJO_LONGITUDES = [
  { key: 'idx20e', label: '20°E' },
  { key: 'idx70e', label: '70°E' },
  { key: 'idx80e', label: '80°E' },
  { key: 'idx100e', label: '100°E' },
  { key: 'idx120e', label: '120°E' },
  { key: 'idx140e', label: '140°E' },
  { key: 'idx160e', label: '160°E' },
  { key: 'idx120w', label: '120°W' },
  { key: 'idx40w', label: '40°W' },
  { key: 'idx10w', label: '10°W' }
] as const

/**
 * 加载气候数据（cattle_climate.db 全部 20 张表）
 */
export async function aggregateClimateData(
  /**
   * 第一层过滤：日期范围（来自 cattle-global 顶部"数据周期"）
   * 不传则拉全量 1948~2026 数据。
   */
  dateRange?: { start: string; end: string }
): Promise<ClimateData> {
  try {
    const tables = await getSourceTables('climate')
    const result: Record<string, any[]> = {}

    for (const table of tables) {
      if (table.startsWith('_meta') || table === 'fetch_state' || table === 'sqlite_sequence')
        continue
      try {
        // 统一 pageSize=10000 单页拿全（气候表最大 3538 行，避免白名单遗漏导致截断）
        // 带 dateRange 时后端 SQL 已过滤，1 页即可
        const pageSize = 10000
        const { columns, rows } = await fetchAllPages(
          'climate',
          table,
          4,
          undefined,
          pageSize,
          dateRange
        )
        result[table] = rowsToRecords(columns, rows)
      } catch {
        result[table] = []
      }
    }

    // ── A1 ONI（季节→日期，DJF 跨年）──
    // NOAA ONI 源数据 ANOM 列是 NOAA 官方计算的 Niño 3.4 区 SST 距平值（±2℃），
    // 已经是相对 1991-2020 基期的异常值，无需客户端再做基期减法。
    const oni: ClimatePoint[] = []
    for (const r of tbl(result, 'oni')) {
      const month = SEASON_TO_MONTH[r.season]
      if (month && r.anom != null) {
        const year = r.season === 'DJF' ? Number(r.year) - 1 : Number(r.year)
        oni.push({
          date: normDate(`${year}-${String(month).padStart(2, '0')}`),
          value: num(r.anom)
        })
      }
    }

    // ── A1b RONI（季节→日期，DJF 跨年）──
    // RONI 的 anom 字段已经是距平值（已去除热带平均并方差调整），
    // 不需要再减去基期。直接映射为 ClimatePoint。
    const roni: ClimatePoint[] = []
    for (const r of tbl(result, 'roni')) {
      const month = SEASON_TO_MONTH[r.season]
      if (month && r.anom != null) {
        const year = r.season === 'DJF' ? Number(r.year) - 1 : Number(r.year)
        roni.push({
          date: normDate(`${year}-${String(month).padStart(2, '0')}`),
          value: num(r.anom)
        })
      }
    }

    // ── A2 SOI ──
    const soi: ClimatePoint[] = []
    for (const r of tbl(result, 'soi')) {
      if (r.year == null || r.month == null) continue
      const d = normDate(`${r.year}-${String(r.month).padStart(2, '0')}`)
      if (r.soi != null) soi.push({ date: d, value: num(r.soi) })
    }

    // ── A3 MEI ──
    const mei: ClimatePoint[] = []
    for (const r of tbl(result, 'mei')) {
      if (r.year == null || r.month == null) continue
      mei.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }

    // ── A4 Niño 各区SST（月度，异常值） ──
    const ninoSstAnom: {
      date: string
      nino12: number
      nino3: number
      nino34: number
      nino4: number
    }[] = []
    for (const r of tbl(result, 'nino_sst')) {
      if (r.year == null || r.month == null) continue
      const d = normDate(`${r.year}-${String(r.month).padStart(2, '0')}`)
      ninoSstAnom.push({
        date: d,
        nino12: num(r.nino12_anom),
        nino3: num(r.nino3_anom),
        nino34: num(r.nino34_anom),
        nino4: num(r.nino4_anom)
      })
    }

    // ── A5 Niño 各区SST（周度，原始+异常合一）──
    const ninoWeekly: {
      date: string
      nino12: number
      nino3: number
      nino34: number
      nino4: number
    }[] = []
    for (const r of tbl(result, 'nino_weekly')) {
      if (r.year == null || r.month == null || r.day == null) continue
      const d = normDate(
        `${r.year}-${String(r.month).padStart(2, '0')}-${String(r.day).padStart(2, '0')}`
      )
      ninoWeekly.push({
        date: d,
        nino12: num(r.nino12_anom ?? r.nino12),
        nino3: num(r.nino3_anom ?? r.nino3),
        nino34: num(r.nino34_anom ?? r.nino34),
        nino4: num(r.nino4_anom ?? r.nino4)
      })
    }

    // ── B1 PDO / B2 暖池 / B3 WHWP ──
    const pdo: ClimatePoint[] = []
    const pacWarmpool: ClimatePoint[] = []
    const whwp: ClimatePoint[] = []
    for (const r of tbl(result, 'pdo')) {
      if (r.year == null || r.month == null) continue
      pdo.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }
    for (const r of tbl(result, 'pac_warmpool')) {
      if (r.year == null || r.month == null) continue
      pacWarmpool.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }
    for (const r of tbl(result, 'whwp')) {
      if (r.year == null || r.month == null) continue
      whwp.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }

    // ── C1 IOD ──
    const iod: ClimatePoint[] = []
    for (const r of tbl(result, 'iod')) {
      if (r.year == null || r.month == null) continue
      iod.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }

    // ── C1b IOD 周度 (BOM) ──
    const iodWeekly: ClimatePoint[] = []
    for (const r of tbl(result, 'iod_weekly')) {
      if (r.year == null || r.month == null || r.day == null) continue
      iodWeekly.push({
        date: normDate(
          `${r.year}-${String(r.month).padStart(2, '0')}-${String(r.day).padStart(2, '0')}`
        ),
        value: num(r.value)
      })
    }

    // ── C2 AO/AAO ──
    const aoAao: { date: string; ao: number; aao: number }[] = []
    for (const r of tbl(result, 'ao_aao')) {
      if (r.year == null || r.month == null) continue
      aoAao.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        ao: num(r.ao),
        aao: num(r.aao)
      })
    }

    // ── C3 NAO / C4 EA/WR / C8 TNI ──
    const nao: ClimatePoint[] = []
    const eaWr: ClimatePoint[] = []
    const tni: ClimatePoint[] = []
    for (const r of tbl(result, 'nao')) {
      if (r.year == null || r.month == null) continue
      nao.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }
    for (const r of tbl(result, 'ea_wr')) {
      if (r.year == null || r.month == null) continue
      eaWr.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }
    for (const r of tbl(result, 'tni')) {
      if (r.year == null || r.month == null) continue
      tni.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }

    // ── C5 遥相关 PNA/WP/EPNP ──
    const teleconn: { date: string; pna: number; wp: number; epnp: number }[] = []
    for (const r of tbl(result, 'teleconn')) {
      if (r.year == null || r.month == null) continue
      teleconn.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        pna: num(r.pna),
        wp: num(r.wp),
        epnp: num(r.epnp)
      })
    }

    // ── C6 大西洋SST ──
    const atlSst: {
      date: string
      natl: number
      natlAnom: number
      satl: number
      satlAnom: number
      trop: number
      tropAnom: number
    }[] = []
    for (const r of tbl(result, 'atl_sst')) {
      if (r.year == null || r.month == null) continue
      atlSst.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        natl: num(r.natl),
        natlAnom: num(r.natl_anom),
        satl: num(r.satl),
        satlAnom: num(r.satl_anom),
        trop: num(r.trop),
        tropAnom: num(r.trop_anom)
      })
    }

    // ── C7 TNA/TSA ──
    const tnaTsa: { date: string; tna: number; tsa: number }[] = []
    for (const r of tbl(result, 'tna_tsa')) {
      if (r.year == null || r.month == null) continue
      tnaTsa.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        tna: num(r.tna),
        tsa: num(r.tsa)
      })
    }

    // ── D1/D2 NASA GISTEMP ──
    const gistempMonthly: ClimatePoint[] = []
    const gistempAnnual: { date: string; jones: number; dn: number }[] = []
    for (const r of tbl(result, 'nasa_gistemp')) {
      if (r.year == null) continue
      const ym = [
        'jan',
        'feb',
        'mar',
        'apr',
        'may',
        'jun',
        'jul',
        'aug',
        'sep',
        'oct',
        'nov',
        'dec'
      ]
      // 月度热力图：每年12个月
      for (let m = 0; m < 12; m++) {
        const v = num(r[ym[m]])
        if (v != null) {
          gistempMonthly.push({
            date: `${r.year}-${String(m + 1).padStart(2, '0')}`,
            value: v
          })
        }
      }
      // 年均（Jones + DN 双线）
      // 未结束年份 annual_jd/annual_dn 为 null，跳过不显示
      if (r.annual_jd == null && r.annual_dn == null) continue
      const jones = num(r.annual_jd)
      const dn = num(r.annual_dn)
      gistempAnnual.push({ date: normDate(String(r.year)), jones, dn })
    }

    // ── E1 MJO 200hPa 速度势（按月聚合，避免日度数据过大）──
    const mjoVp200: { date: string; axis: string; value: number }[] = []
    for (const r of tbl(result, 'mjo_vp200')) {
      if (r.year == null || r.month == null) continue
      const d = normDate(`${r.year}-${String(r.month).padStart(2, '0')}`)
      for (const { key, label } of MJO_LONGITUDES) {
        const v = num(r[key])
        if (v != null) mjoVp200.push({ date: d, axis: label, value: v })
      }
    }

    // ── E2 OLR ──
    const olr: ClimatePoint[] = []
    for (const r of tbl(result, 'olr')) {
      if (r.year == null || r.month == null) continue
      olr.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }

    // ── P0 新增: AMO ──
    const amo: ClimatePoint[] = []
    for (const r of tbl(result, 'amo')) {
      if (r.year == null || r.month == null) continue
      amo.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }

    // ── P0 新增: BOM Niño-3.4 ──
    const nino34Bom: ClimatePoint[] = []
    for (const r of tbl(result, 'nino34_bom')) {
      if (r.year == null || r.month == null) continue
      const dateStr =
        r.day != null
          ? `${r.year}-${String(r.month).padStart(2, '0')}-${String(r.day).padStart(2, '0')}`
          : `${r.year}-${String(r.month).padStart(2, '0')}`
      nino34Bom.push({ date: normDate(dateStr), value: num(r.value) })
    }

    // ── P0 新增: MJO OMI (NOAA PSL, 替代已停更的 BOM RMM) ──
    const mjoRmm: MjoRmmPoint[] = []
    for (const r of tbl(result, 'omi_daily')) {
      if (r.year == null || r.month == null || r.day == null) continue
      // OMI 约定: OMI(PC2)≈RMM(PC1), -OMI(PC1)≈RMM(PC2)
      const rmm1 = num(r.omi2)
      const rmm2 = -num(r.omi1)
      // 从 RMM1/RMM2 计算相位 (1-8)
      const phase = calcMjoPhase(rmm1, rmm2)
      mjoRmm.push({
        date: normDate(
          `${r.year}-${String(r.month).padStart(2, '0')}-${String(r.day).padStart(2, '0')}`
        ),
        rmm1,
        rmm2,
        phase,
        amplitude: num(r.amplitude)
      })
    }

    return {
      oni: sortByDate(oni),
      roni: sortByDate(roni),
      soi: sortByDate(soi),
      mei: sortByDate(mei),
      ninoSstAnom: sortByDate(ninoSstAnom),
      ninoWeekly: sortByDate(ninoWeekly),
      pdo: sortByDate(pdo),
      pacWarmpool: sortByDate(pacWarmpool),
      whwp: sortByDate(whwp),
      iod: sortByDate(iod),
      iodWeekly: sortByDate(iodWeekly),
      aoAao: sortByDate(aoAao),
      nao: sortByDate(nao),
      eaWr: sortByDate(eaWr),
      teleconn: sortByDate(teleconn),
      atlSst: sortByDate(atlSst),
      tnaTsa: sortByDate(tnaTsa),
      tni: sortByDate(tni),
      gistempMonthly: sortByDate(gistempMonthly),
      gistempAnnual: sortByDate(gistempAnnual),
      mjoVp200: sortByDate(mjoVp200),
      olr: sortByDate(olr),
      // P0 新增
      amo: sortByDate(amo),
      nino34Bom: sortByDate(nino34Bom),
      mjoRmm: sortByDate(mjoRmm),
      // F. 扩展数据
      grainFutures: extractGrainFutures(tbl(result, 'grain_futures')),
      qbo: extractQbo(tbl(result, 'qbo')),
      pastureDrought: extractPastureDrought(tbl(result, 'pasture_drought_index')),
      pastureNdvi: extractPastureNdvi(tbl(result, 'pasture_ndvi')),
      pastureSpei: extractPastureSpei(tbl(result, 'pasture_spei')),
      pastureWeatherDaily: extractPastureWeatherDaily(tbl(result, 'pasture_weather_daily')),
      pastureWeatherMonthly: extractPastureWeatherMonthly(tbl(result, 'pasture_weather_monthly')),
      nassPastureCondition: extractNassPastureCondition(tbl(result, 'nass_pasture_condition')),
      pdsiState: extractUsPdsiState(tbl(result, 'us_pdsi_state')),
      nassCropProgress: extractNassCropProgress(tbl(result, 'nass_crop_progress'))
    }
  } catch {
    return { ...EMPTY_CLIMATE }
  }
}

/**
 * 从 RMM1/RMM2 计算 MJO 相位 (1-8)。
 * 使用 atan2 将 (RMM1, RMM2) 映射到 8 个象限，每象限 45°。
 * 振幅 < 1 时返回 0 表示弱 MJO。
 */
function calcMjoPhase(rmm1: number, rmm2: number): number {
  const amp = Math.sqrt(rmm1 * rmm1 + rmm2 * rmm2)
  if (amp < 1) return 0
  let angle = Math.atan2(rmm2, rmm1) * (180 / Math.PI)
  if (angle < 0) angle += 360
  return Math.floor(angle / 45) + 1
}

/**
 * ENSO 状态诊断：ONI/SOI/MEI 三项交叉验证 + BOM 标准判定。
 *
 * NOAA 标准：
 *   - ONI ≥ +0.5℃ 持续 ≥ 5 季度 → El Niño
 *   - ONI ≤ -0.5℃ 持续 ≥ 5 季度 → La Niña
 *   - 否则 Neutral
 *   - 强度：|ONI| 0.5~1.0→Weak, 1.0~1.5→Moderate, 1.5~2.0→Strong, ≥2.0→Very Strong, ≥2.5→Super
 *
 * BOM 标准：Relative Niño-3.4 ≥ +0.8℃ → El Niño; ≤ -0.8℃ → La Niña
 *
 * 一致性验证：NOAA 和 BOM 一致 → consistent；一方 Neutral 一方有相位 → divergent；都是 Neutral → neutral
 */
export function computeEnsoDiagnosis(data: ClimateData): EnsoDiagnosis {
  // ── 取最新值 ──
  const oniArr = data.oni ?? []
  const roniArr = data.roni ?? []
  const soiArr = data.soi ?? []
  const meiArr = data.mei ?? []
  const ninoSstAnomArr = data.ninoSstAnom ?? []
  const nino34BomArr = data.nino34Bom ?? []

  const latestOni = oniArr.length > 0 ? oniArr[oniArr.length - 1].value : 0
  const latestRoni = roniArr.length > 0 ? roniArr[roniArr.length - 1].value : 0
  const latestSoi = soiArr.length > 0 ? soiArr[soiArr.length - 1].value : 0
  const latestMei = meiArr.length > 0 ? meiArr[meiArr.length - 1].value : 0
  const latestNino34Anom =
    ninoSstAnomArr.length > 0 ? ninoSstAnomArr[ninoSstAnomArr.length - 1].nino34 : 0
  const latestNino34Bom = nino34BomArr.length > 0 ? nino34BomArr[nino34BomArr.length - 1].value : 0

  // ── NOAA 标准：连续季度 ONI 判定 ──
  const oniThreshold = 0.5
  let noaaPhase: 'El Niño' | 'La Niña' | 'Neutral' = 'Neutral'
  let oniQuarters = 0

  if (oniArr.length > 0) {
    const lastOni = latestOni
    if (lastOni >= oniThreshold) {
      // 检查连续 El Niño 季度数
      for (let i = oniArr.length - 1; i >= 0; i--) {
        if (oniArr[i].value >= oniThreshold) {
          oniQuarters++
        } else {
          break
        }
      }
      if (oniQuarters >= 5) {
        noaaPhase = 'El Niño'
      }
    } else if (lastOni <= -oniThreshold) {
      for (let i = oniArr.length - 1; i >= 0; i--) {
        if (oniArr[i].value <= -oniThreshold) {
          oniQuarters++
        } else {
          break
        }
      }
      if (oniQuarters >= 5) {
        noaaPhase = 'La Niña'
      }
    }
  }

  // ── RONI 连续季度计数（与 ONI 相同阈值，用于交叉验证）──
  let roniQuarters = 0
  if (roniArr.length > 0) {
    if (latestRoni >= oniThreshold) {
      for (let i = roniArr.length - 1; i >= 0; i--) {
        if (roniArr[i].value >= oniThreshold) {
          roniQuarters++
        } else {
          break
        }
      }
    } else if (latestRoni <= -oniThreshold) {
      for (let i = roniArr.length - 1; i >= 0; i--) {
        if (roniArr[i].value <= -oniThreshold) {
          roniQuarters++
        } else {
          break
        }
      }
    }
  }

  // ── NOAA 强度判定 ──
  let strength: EnsoDiagnosis['strength'] = ''
  if (noaaPhase !== 'Neutral') {
    const absOni = Math.abs(latestOni)
    if (absOni >= 2.5) {
      strength = 'Super'
    } else if (absOni >= 2.0) {
      strength = 'Very Strong'
    } else if (absOni >= 1.5) {
      strength = 'Strong'
    } else if (absOni >= 1.0) {
      strength = 'Moderate'
    } else {
      strength = 'Weak'
    }
  }

  // ── BOM 标准判定 ──
  const bomThreshold = 0.8
  let bomPhase: 'El Niño' | 'La Niña' | 'Neutral' = 'Neutral'
  if (latestNino34Bom >= bomThreshold) {
    bomPhase = 'El Niño'
  } else if (latestNino34Bom <= -bomThreshold) {
    bomPhase = 'La Niña'
  }

  // ── 一致性验证 ──
  let verification: EnsoDiagnosis['verification']
  if (noaaPhase === 'Neutral' && bomPhase === 'Neutral') {
    verification = 'neutral'
  } else if (noaaPhase === bomPhase) {
    verification = 'consistent'
  } else if (noaaPhase === 'Neutral' || bomPhase === 'Neutral') {
    verification = 'divergent'
  } else {
    verification = 'divergent'
  }

  // ── 辅助验证：SOI + MEI 方向 ──
  const soiSupport = latestSoi < -7 ? 'El Niño' : latestSoi > 7 ? 'La Niña' : null
  const meiSupport = latestMei > 0.5 ? 'El Niño' : latestMei < -0.5 ? 'La Niña' : null

  // ── 中文诊断摘要 ──
  function buildSummary(): string {
    if (noaaPhase === 'Neutral') {
      let s = '当前 ENSO 处于中性状态'
      if (soiSupport) {
        s += `，但 SOI=${latestSoi.toFixed(1)} 偏${
          soiSupport === 'El Niño' ? '厄尔尼诺' : '拉尼娜'
        }方向`
      }
      if (meiSupport) {
        s += `，MEI=${latestMei.toFixed(2)} 偏${
          meiSupport === 'El Niño' ? '厄尔尼诺' : '拉尼娜'
        }方向`
      }
      if (bomPhase !== 'Neutral') {
        s += `，BOM 标准显示 ${bomPhase === 'El Niño' ? '厄尔尼诺' : '拉尼娜'}`
      }
      if (roniArr.length > 0) {
        s += `，RONI=${latestRoni.toFixed(2)}（已去趋势）`
      }
      s += '，需持续监测。'
      return s
    }

    const phaseLabel = noaaPhase === 'El Niño' ? '厄尔尼诺' : '拉尼娜'
    let s = `当前处于${strength ? strength + '强度' : ''}${phaseLabel}状态`
    s += `（ONI=${latestOni.toFixed(2)}℃，连续${oniQuarters}季度）`

    const supports: string[] = []
    if (soiSupport === noaaPhase) supports.push('SOI')
    if (meiSupport === noaaPhase) supports.push('MEI')
    if (supports.length > 0) {
      s += `，${supports.join('、')} 同向确认`
    } else if (soiSupport && soiSupport !== noaaPhase) {
      s += `，SOI 反向需关注`
    }

    if (bomPhase === noaaPhase) {
      s += '，BOM 标准一致'
    } else if (bomPhase !== 'Neutral') {
      s += `，BOM 标准显示${bomPhase === 'El Niño' ? '厄尔尼诺' : '拉尼娜'}，存在分歧`
    }

    if (noaaPhase === 'El Niño') {
      s += '。巴西南部/阿根廷/澳洲东部偏旱，牛肉产量承压。'
    } else {
      s += '。澳洲/阿根廷偏湿，牧草丰产。'
    }
    // RONI 交叉验证提示
    if (roniArr.length > 0) {
      const roniDir =
        latestRoni >= oniThreshold ? '厄尔尼诺' : latestRoni <= -oniThreshold ? '拉尼娜' : '中性'
      s += ` RONI=${latestRoni.toFixed(2)}（${roniDir}，连续${roniQuarters}季）。`
    }
    return s
  }

  return {
    phase: noaaPhase,
    strength,
    oniValue: latestOni,
    oniQuarters,
    roniValue: latestRoni,
    roniQuarters,
    soiValue: latestSoi,
    meiValue: latestMei,
    nino34Anom: latestNino34Anom,
    nino34Bom: latestNino34Bom,
    bomPhase,
    verification,
    summary: buildSummary()
  }
}

// ── IOD 诊断接口 ──

export interface IodDiagnosis {
  phase: 'Positive IOD' | 'Negative IOD' | 'Neutral' | 'Off-Season'
  dmiValue: number
  consecutiveMonths: number
  isActiveSeason: boolean
  summary: string
}

/**
 * IOD 相位判定
 * - DMI ≥ +0.4℃ 持续 ≥ 2 月 → 正 IOD
 * - DMI ≤ −0.4℃ 持续 ≥ 2 月 → 负 IOD
 * - 仅 5-11 月判定（12-4 月 Off-Season）
 */
export function computeIodDiagnosis(data: ClimateData): IodDiagnosis | null {
  // 优先用 BOM 周度 IOD（高频、更及时），月度 DMI 作为 fallback
  const weeklyArr = data.iodWeekly ?? []
  const monthlyArr = data.iod ?? []

  // 判断用哪个数据源：周度有数据且最新在 7 天内则用周度
  const now = new Date()
  const sevenDaysAgo = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10)
  const useWeekly = weeklyArr.length > 0 && weeklyArr[weeklyArr.length - 1].date >= sevenDaysAgo

  const arr = useWeekly ? weeklyArr : monthlyArr
  const sourceLabel = useWeekly ? 'BOM 周度' : 'CPC 月度'
  if (arr.length === 0) return null

  const sorted = [...arr].sort((a, b) => b.date.localeCompare(a.date))
  const latest = sorted[0]
  const latestMonth = parseInt(latest.date.split('-')[1], 10)
  const isActiveSeason = latestMonth >= 5 && latestMonth <= 11

  if (!isActiveSeason) {
    return {
      phase: 'Off-Season',
      dmiValue: latest.value,
      consecutiveMonths: 0,
      isActiveSeason: false,
      summary: `当前 ${latestMonth} 月不在 IOD 活动季（5-11 月），${sourceLabel} IOD=${latest.value.toFixed(2)}，暂不判定。`
    }
  }

  const dmiThreshold = 0.4
  let consecutiveMonths = 0
  let phase: IodDiagnosis['phase'] = 'Neutral'

  // sorted is descending (latest first), iterate from index 0 to count consecutive recent months
  if (latest.value >= dmiThreshold) {
    for (let i = 0; i < sorted.length; i++) {
      if (sorted[i].value >= dmiThreshold) {
        consecutiveMonths++
      } else {
        break
      }
    }
    if (consecutiveMonths >= 2) phase = 'Positive IOD'
  } else if (latest.value <= -dmiThreshold) {
    for (let i = 0; i < sorted.length; i++) {
      if (sorted[i].value <= -dmiThreshold) {
        consecutiveMonths++
      } else {
        break
      }
    }
    if (consecutiveMonths >= 2) phase = 'Negative IOD'
  }

  const phaseLabel =
    phase === 'Positive IOD' ? '正 IOD' : phase === 'Negative IOD' ? '负 IOD' : '中性'
  const impact =
    phase === 'Positive IOD'
      ? '澳洲南部/东部降水偏少、偏旱，牧草生长受抑制。'
      : phase === 'Negative IOD'
        ? '澳洲降水偏多，牧草丰产有利。'
        : '无明确 IOD 信号，印度洋偶极子处于中性。'

  return {
    phase,
    dmiValue: latest.value,
    consecutiveMonths,
    isActiveSeason: true,
    summary: `IOD 相位：${phaseLabel}（${sourceLabel} IOD=${latest.value.toFixed(2)}，连续${consecutiveMonths}月）。${impact}`
  }
}

// ── PDO/AMO 诊断接口 ──

export interface PdoAmoDiagnosis {
  pdoPhase: 'Positive' | 'Negative'
  pdoValue: number
  amoPhase: 'Warm' | 'Cold'
  amoValue: number
  combinedSignal: string
}

/**
 * PDO/AMO 背景标签
 */
export function computePdoAmoDiagnosis(data: ClimateData): PdoAmoDiagnosis | null {
  const pdoArr = data.pdo ?? []
  const amoArr = data.amo ?? []

  if (pdoArr.length === 0 && amoArr.length === 0) return null

  const pdoValue = pdoArr.length > 0 ? pdoArr[pdoArr.length - 1].value : 0
  const amoValue = amoArr.length > 0 ? amoArr[amoArr.length - 1].value : 0

  const pdoPhase: 'Positive' | 'Negative' = pdoValue >= 0 ? 'Positive' : 'Negative'
  const amoPhase: 'Warm' | 'Cold' = amoValue >= 0 ? 'Warm' : 'Cold'

  let combinedSignal: string
  if (pdoPhase === 'Negative' && amoPhase === 'Warm') {
    combinedSignal =
      '负 PDO 叠加 AMO 暖位相：北太平洋冷异常增强东亚冬季风，南美/澳洲牧区降水偏少风险升高。'
  } else if (pdoPhase === 'Negative' && amoPhase === 'Cold') {
    combinedSignal = '负 PDO + AMO 冷位相：全球变暖信号偏弱，中纬度牧区偏冷偏干。'
  } else if (pdoPhase === 'Positive' && amoPhase === 'Warm') {
    combinedSignal = '正 PDO + AMO 暖位相：全球偏暖信号增强，北美西部/巴西南部偏旱。'
  } else {
    combinedSignal = '正 PDO + AMO 冷位相：北太平洋暖异常，北美西海岸偏暖湿。'
  }

  return { pdoPhase, pdoValue, amoPhase, amoValue, combinedSignal }
}

// ── MJO 诊断接口 ──

export interface MjoDiagnosis {
  currentPhase: number
  amplitude: number
  rmm1: number
  rmm2: number
  phaseLabel: string
  isActive: boolean
  propagationDirection: 'eastward' | 'westward' | 'stationary'
  pastoralImpact: string
  summary: string
}

const MJO_PHASE_LABELS: Record<number, string> = {
  1: '西非/大西洋',
  2: '印度洋西部',
  3: '印度洋东部',
  4: '海洋大陆(印尼)',
  5: '海洋大陆(澳洲北)',
  6: '西太平洋',
  7: '太平洋中部',
  8: '东太平洋/南美'
}

const MJO_PASTORAL_IMPACT: Record<number, string> = {
  4: '澳洲北部降水偏多，印尼牧草生长有利',
  5: '澳洲北部降水偏多，牧区利好',
  6: '西太平洋降水偏多',
  7: '中太平洋降水偏少',
  8: '南美降水偏多，阿根廷/巴西牧区利好',
  1: '南美降水偏多，阿根廷/巴西牧区利好',
  2: '印度洋西部降水偏多',
  3: '印度洋东部降水偏多'
}

export function computeMjoDiagnosis(data: ClimateData): MjoDiagnosis | null {
  const points = data.mjoRmm ?? []
  if (points.length === 0) return null

  const sorted = [...points].sort((a, b) => b.date.localeCompare(a.date))
  const latest = sorted[0]
  const phase = latest.phase || 0
  const amplitude = latest.amplitude || 0
  const isActive = amplitude >= 1.0

  const recent5 = sorted.slice(0, 5)
  const prev5 = sorted.slice(5, 10)
  let propagationDirection: 'eastward' | 'westward' | 'stationary' = 'stationary'
  if (recent5.length >= 3 && prev5.length >= 3) {
    const avgRecent = recent5.reduce((s, p) => s + (p.phase || 0), 0) / recent5.length
    const avgPrev = prev5.reduce((s, p) => s + (p.phase || 0), 0) / prev5.length
    const diff = avgRecent - avgPrev
    if (diff > 0.3 && diff < 4) propagationDirection = 'eastward'
    else if (diff < -0.3 && diff > -4) propagationDirection = 'westward'
  }

  const phaseLabel = MJO_PHASE_LABELS[phase] || '弱MJO'
  const pastoralImpact =
    isActive && phase > 0
      ? MJO_PASTORAL_IMPACT[phase] || '暂无明确牧区影响'
      : 'MJO 不活跃，无明确牧区影响信号'

  const dirLabel =
    propagationDirection === 'eastward'
      ? '东传'
      : propagationDirection === 'westward'
        ? '西传'
        : '停滞'
  const summary = isActive
    ? `MJO 活跃于相位${phase}（${phaseLabel}），振幅 ${amplitude.toFixed(2)}，${dirLabel}。${pastoralImpact}。`
    : `MJO 当前不活跃（振幅 ${amplitude.toFixed(2)}<1），热带季节内信号偏弱。`

  return {
    currentPhase: phase,
    amplitude,
    rmm1: latest.rmm1,
    rmm2: latest.rmm2,
    phaseLabel,
    isActive,
    propagationDirection,
    pastoralImpact,
    summary
  }
}

// ── 历史事件对比器接口 ──

/** 历史气候事件元数据（领域知识，无法从数据推断） */
export interface AnalogEventMeta {
  year: number
  label: string // "1997-98 超强厄尔尼诺"
  ensoType: 'El Niño' | 'La Niña'
  /** 事件窗口：[开始年, 结束年] */
  window: [number, number]
  /** 影响描述（领域知识） */
  impactSummary: string
}

/** 从时间序列中计算的事件数值特征 */
export interface AnalogEventFeatures {
  oniPeak: number
  oniPeakMonth: string
  soiPeak: number
  dmiPeak: number
  pdoPeak: number
  mjoMeanAmplitude: number
}

/** 完整的历史事件（元数据 + 计算特征） */
export interface AnalogEvent extends AnalogEventMeta, AnalogEventFeatures {}

export interface AnalogMatch {
  event: AnalogEvent
  distance: number // 欧式距离
  rank: 1 | 2 | 3
}

/**
 * 历史基准事件元数据库 — 领域专家标注的重大 ENSO/IOD 事件
 * 只保留领域知识（label, impactSummary, ensoType），数值特征从 ClimateData 实时提取。
 * 新增历史事件在此添加即可自动纳入匹配池。
 */
const ANALOG_EVENT_META: AnalogEventMeta[] = [
  {
    year: 1997,
    label: '1997-98 超强厄尔尼诺',
    ensoType: 'El Niño',
    window: [1997, 1998],
    impactSummary: '澳洲东部大旱、巴西中南部干旱、阿根廷洪水。全球牛肉减产约3%，澳洲存栏下降5%。'
  },
  {
    year: 2015,
    label: '2015-16 超强厄尔尼诺',
    ensoType: 'El Niño',
    window: [2015, 2016],
    impactSummary: '澳洲南部极端干旱、巴西南部降水偏少。澳洲牛肉出口增12%（去库存），巴西减产2%。'
  },
  {
    year: 2023,
    label: '2023-24 强厄尔尼诺',
    ensoType: 'El Niño',
    window: [2023, 2024],
    impactSummary: '澳洲北部干旱、阿根廷降水偏多。全球牛肉价格涨15%，澳洲存栏降至20年低点。'
  },
  {
    year: 2019,
    label: '2019-20 弱厄尔尼诺+正IOD',
    ensoType: 'El Niño',
    window: [2019, 2020],
    impactSummary: '正IOD主导，澳洲史上最严重山火季。澳洲牛肉减产4%，出口降8%。'
  },
  {
    year: 2014,
    label: '2014-15 弱厄尔尼诺',
    ensoType: 'El Niño',
    window: [2014, 2015],
    impactSummary: '弱事件，澳洲降水接近正常。牛肉产量稳定，价格窄幅波动。'
  },
  {
    year: 2010,
    label: '2010-11 强拉尼娜',
    ensoType: 'La Niña',
    window: [2010, 2011],
    impactSummary: '澳洲/阿根廷降水偏多，牧草丰产。澳洲牛肉产量增5%，出口增8%。巴西北部偏湿。'
  },
  {
    year: 2020,
    label: '2020-22 三重拉尼娜',
    ensoType: 'La Niña',
    window: [2020, 2022],
    impactSummary:
      '罕见三重拉尼娜，澳洲牧草持续丰产。全球牛肉供应宽松，价格承压。阿根廷干旱（2022-23转折）。'
  }
]

/**
 * 从 ClimateData 时间序列中为历史事件提取数值特征
 */
function extractEventFeatures(meta: AnalogEventMeta, data: ClimateData): AnalogEventFeatures {
  const [startY, endY] = meta.window

  // ONI 峰值：在窗口内找 |value| 最大者
  const oniInWindow = data.oni.filter((p) => {
    const y = parseInt(p.date.slice(0, 4))
    return y >= startY && y <= endY
  })
  const oniPeakPt =
    oniInWindow.length > 0
      ? oniInWindow.reduce((max, p) => (Math.abs(p.value) > Math.abs(max.value) ? p : max))
      : null

  // SOI 峰值：窗口内找 |value| 最大者
  const soiInWindow = data.soi.filter((p) => {
    const y = parseInt(p.date.slice(0, 4))
    return y >= startY && y <= endY
  })
  const soiPeakPt =
    soiInWindow.length > 0
      ? soiInWindow.reduce((max, p) => (Math.abs(p.value) > Math.abs(max.value) ? p : max))
      : null

  // DMI 峰值：优先 iodWeekly，fallback iod，窗口内找 |value| 最大者
  const iodSrc = data.iodWeekly.length > 0 ? data.iodWeekly : data.iod
  const iodInWindow = iodSrc.filter((p) => {
    const y = parseInt(p.date.slice(0, 4))
    return y >= startY && y <= endY
  })
  const dmiPeakPt =
    iodInWindow.length > 0
      ? iodInWindow.reduce((max, p) => (Math.abs(p.value) > Math.abs(max.value) ? p : max))
      : null

  // PDO 峰值：窗口内均值（PDO 变化慢，用均值比极值更合理）
  const pdoInWindow = data.pdo.filter((p) => {
    const y = parseInt(p.date.slice(0, 4))
    return y >= startY && y <= endY
  })
  const pdoPeak =
    pdoInWindow.length > 0
      ? pdoInWindow.reduce((sum, p) => sum + p.value, 0) / pdoInWindow.length
      : 0

  // MJO 平均振幅：窗口内 mjoRmm 振幅均值
  const mjoInWindow = data.mjoRmm.filter((p) => {
    const y = parseInt(p.date.slice(0, 4))
    return y >= startY && y <= endY
  })
  const mjoMeanAmplitude =
    mjoInWindow.length > 0
      ? mjoInWindow.reduce((sum, p) => sum + p.amplitude, 0) / mjoInWindow.length
      : 0

  return {
    oniPeak: oniPeakPt ? oniPeakPt.value : 0,
    oniPeakMonth: oniPeakPt ? oniPeakPt.date : '',
    soiPeak: soiPeakPt ? soiPeakPt.value : 0,
    dmiPeak: dmiPeakPt ? dmiPeakPt.value : 0,
    pdoPeak,
    mjoMeanAmplitude
  }
}

/**
 * 从元数据构建完整 AnalogEvent 列表（元数据 + 实时提取的数值特征）
 */
function buildAnalogEvents(data: ClimateData): AnalogEvent[] {
  return ANALOG_EVENT_META.map((meta) => ({
    ...meta,
    ...extractEventFeatures(meta, data)
  }))
}

/**
 * 历史事件对比器
 * 计算当前气候状态与7个历史案例的欧式距离，返回Top3最相似事件。
 * 特征向量：[ONI归一化, SOI归一化, DMI归一化, PDO归一化, MJO振幅归一化]
 */
export function computeAnalogMatches(data: ClimateData): AnalogMatch[] {
  const enso = computeEnsoDiagnosis(data)
  const iod = computeIodDiagnosis(data)
  const mjo = computeMjoDiagnosis(data)
  const pdo = computePdoAmoDiagnosis(data)

  if (!enso || !mjo) return []

  // 从 ClimateData 实时提取历史事件特征
  const analogEvents = buildAnalogEvents(data)

  // 当前特征向量
  const currentOni = enso.oniValue
  const currentSoi = enso.soiValue / 10 // SOI 范围 ~±30，归一化到 ~±3
  const currentDmi = iod?.dmiValue ?? 0
  const currentPdo = pdo ? pdo.pdoValue / 10 : 0 // PDO 范围 ~±20，归一化到 ~±2
  const currentMjoAmp = mjo.amplitude

  // 归一化参数（基于典型值范围）
  const oniScale = 2.5 // ONI 范围 ~±2.5
  const soiScale = 3.0 // SOI/10 范围 ~±3
  const dmiScale = 2.0 // DMI 范围 ~±2
  const pdoScale = 2.0 // PDO/10 范围 ~±2
  const mjoScale = 1.5 // MJO 振幅范围 ~0-2

  const distances = analogEvents.map((event) => {
    const dOni = (currentOni - event.oniPeak) / oniScale
    const dSoi = (currentSoi - event.soiPeak / 10) / soiScale
    const dDmi = (currentDmi - event.dmiPeak) / dmiScale
    const dPdo = (currentPdo - event.pdoPeak / 10) / pdoScale
    const dMjo = (currentMjoAmp - event.mjoMeanAmplitude) / mjoScale

    return {
      event,
      distance: Math.sqrt(dOni * dOni + dSoi * dSoi + dDmi * dDmi + dPdo * dPdo + dMjo * dMjo),
      rank: 0 as AnalogMatch['rank']
    }
  })

  distances.sort((a, b) => a.distance - b.distance)

  return distances.slice(0, 3).map((d, i) => ({
    event: d.event,
    distance: d.distance,
    rank: (i + 1) as AnalogMatch['rank']
  }))
}

// ═══════════════════════════════════════════════════════════════════════════════
// v2.0 气候 Tab 重组：叠加态诊断 + 综合判断 + 遥相关诊断
// ═══════════════════════════════════════════════════════════════════════════════

/**
 * ENSO × IOD 叠加态效应映射表（9 种组合，纯气候描述）
 *
 * 每个组合包含 5 个区域的气候效应：
 *   - tropical_pacific:     热带中东太平洋
 *   - indian_ocean:          印度洋
 *   - maritime_continent:    海洋大陆（印尼-澳洲北部）
 *   - east_asia:             东亚
 *   - north_america:         北美
 */
export const SUPERPOSITION_MAP: Record<SuperpositionKey, Record<string, ClimateEffect>> = {
  'El Niño_Positive': {
    tropical_pacific: {
      level: 'strong_enhance',
      description: '热带中东太平洋异常偏暖，Walker环流显著减弱'
    },
    indian_ocean: { level: 'enhance', description: '印度洋对流增强，印尼-澳洲区域下沉异常' },
    maritime_continent: { level: 'strong_suppress', description: '海洋大陆降水显著偏少' },
    east_asia: { level: 'suppress', description: '东亚冬季风偏弱，气温偏高' },
    north_america: { level: 'enhance', description: '北美南部降水偏多，太平洋风暴路径偏南' }
  },
  'El Niño_Neutral': {
    tropical_pacific: { level: 'enhance', description: '热带中东太平洋偏暖，IOD中性不叠加' },
    indian_ocean: { level: 'neutral', description: '印度洋无明显偶极子信号' },
    maritime_continent: { level: 'suppress', description: '海洋大陆降水偏少' },
    east_asia: { level: 'neutral', description: '东亚无明显异常信号' },
    north_america: { level: 'enhance', description: '北美南部降水偏多' }
  },
  'El Niño_Negative': {
    tropical_pacific: {
      level: 'enhance',
      description: '热带中东太平洋偏暖，但负IOD部分抵消Walker环流异常'
    },
    indian_ocean: { level: 'suppress', description: '印度洋对流减弱，部分抵消El Niño效应' },
    maritime_continent: {
      level: 'neutral',
      description: 'El Niño与负IOD效应部分抵消，降水接近正常'
    },
    east_asia: { level: 'neutral', description: '东亚信号不明确' },
    north_america: { level: 'enhance', description: '北美南部降水偏多' }
  },
  'La Niña_Positive': {
    tropical_pacific: {
      level: 'suppress',
      description: '热带中东太平洋偏冷，但正IOD部分抵消Walker环流增强'
    },
    indian_ocean: { level: 'enhance', description: '印度洋对流增强，部分抵消La Niña效应' },
    maritime_continent: {
      level: 'neutral',
      description: 'La Niña与正IOD效应部分抵消，降水接近正常'
    },
    east_asia: { level: 'neutral', description: '东亚信号不明确' },
    north_america: { level: 'suppress', description: '北美南部降水偏少' }
  },
  'La Niña_Neutral': {
    tropical_pacific: { level: 'suppress', description: '热带中东太平洋偏冷，Walker环流增强' },
    indian_ocean: { level: 'neutral', description: '印度洋无明显偶极子信号' },
    maritime_continent: { level: 'enhance', description: '海洋大陆降水偏多' },
    east_asia: { level: 'suppress', description: '东亚冬季风偏强，气温偏低' },
    north_america: { level: 'suppress', description: '北美南部降水偏少' }
  },
  'La Niña_Negative': {
    tropical_pacific: {
      level: 'strong_suppress',
      description: '热带中东太平洋显著偏冷，负IOD叠加增强Walker环流'
    },
    indian_ocean: { level: 'suppress', description: '印度洋对流减弱，增强La Niña效应' },
    maritime_continent: {
      level: 'strong_enhance',
      description: '海洋大陆降水显著偏多，洪水风险升高'
    },
    east_asia: { level: 'strong_suppress', description: '东亚冬季风显著偏强，冷冬风险升高' },
    north_america: { level: 'suppress', description: '北美南部降水偏少，干旱风险升高' }
  },
  Neutral_Positive: {
    tropical_pacific: { level: 'neutral', description: 'ENSO中性，正IOD主导印度洋异常' },
    indian_ocean: { level: 'enhance', description: '印度洋对流增强' },
    maritime_continent: { level: 'suppress', description: '海洋大陆降水偏少' },
    east_asia: { level: 'neutral', description: '东亚无明显异常信号' },
    north_america: { level: 'neutral', description: '北美无明显异常信号' }
  },
  Neutral_Neutral: {
    tropical_pacific: { level: 'neutral', description: '热带太平洋和印度洋均无明显异常信号' },
    indian_ocean: { level: 'neutral', description: '印度洋状态正常' },
    maritime_continent: { level: 'neutral', description: '海洋大陆降水正常' },
    east_asia: { level: 'neutral', description: '东亚状态正常' },
    north_america: { level: 'neutral', description: '北美状态正常' }
  },
  Neutral_Negative: {
    tropical_pacific: { level: 'neutral', description: 'ENSO中性，负IOD主导印度洋异常' },
    indian_ocean: { level: 'suppress', description: '印度洋对流减弱' },
    maritime_continent: { level: 'enhance', description: '海洋大陆降水偏多' },
    east_asia: { level: 'neutral', description: '东亚无明显异常信号' },
    north_america: { level: 'neutral', description: '北美无明显异常信号' }
  }
}

/**
 * ENSO × IOD 叠加态诊断
 *
 * 将 computeEnsoDiagnosis 和 computeIodDiagnosis 的结果组合，
 * 查 SUPERPOSITION_MAP 获取 5 个区域的气候叠加效应。
 * IOD Off-Season 时 fallback 为 Neutral。
 *
 * @param ensoDiag - ENSO 诊断结果（来自 computeEnsoDiagnosis）
 * @param iodDiag  - IOD 诊断结果（来自 computeIodDiagnosis）
 * @returns SuperpositionDiagnosis 叠加态诊断结果
 */
export function computeSuperpositionDiagnosis(
  ensoDiag: EnsoDiagnosis | null,
  iodDiag: IodDiagnosis | null
): SuperpositionDiagnosis | null {
  if (!ensoDiag) return null

  // ENSO 相位映射：'El Niño' | 'La Niña' | 'Neutral'
  const ensoPhase = ensoDiag.phase

  // IOD 相位映射：Off-Season → fallback 为 Neutral
  let iodPhase: 'Positive' | 'Neutral' | 'Negative' = 'Neutral'
  if (iodDiag) {
    if (iodDiag.phase === 'Positive IOD') {
      iodPhase = 'Positive'
    } else if (iodDiag.phase === 'Negative IOD') {
      iodPhase = 'Negative'
    } else if (iodDiag.phase === 'Off-Season') {
      // IOD Off-Season 时 fallback 为 Neutral
      iodPhase = 'Neutral'
    }
    // 'Neutral' 保持默认
  }

  const key: SuperpositionKey = `${ensoPhase}_${iodPhase}`
  const climateEffects = SUPERPOSITION_MAP[key] ?? SUPERPOSITION_MAP['Neutral_Neutral']

  // 构建中文摘要
  const ensoLabel =
    ensoPhase === 'El Niño' ? '厄尔尼诺' : ensoPhase === 'La Niña' ? '拉尼娜' : 'ENSO中性'
  const iodLabel = iodDiag
    ? iodDiag.phase === 'Positive IOD'
      ? '正IOD'
      : iodDiag.phase === 'Negative IOD'
        ? '负IOD'
        : iodDiag.phase === 'Off-Season'
          ? 'IOD非活动季（按中性处理）'
          : 'IOD中性'
    : 'IOD数据缺失'

  const summary =
    `当前叠加态：${ensoLabel} × ${iodLabel}。` +
    Object.entries(climateEffects)
      .map(([region, effect]) => {
        const regionLabels: Record<string, string> = {
          tropical_pacific: '热带太平洋',
          indian_ocean: '印度洋',
          maritime_continent: '海洋大陆',
          east_asia: '东亚',
          north_america: '北美'
        }
        return `${regionLabels[region] ?? region}：${effect.description}`
      })
      .join('；')

  return {
    key,
    ensoPhase,
    iodPhase,
    oniValue: ensoDiag.oniValue,
    dmiValue: iodDiag?.dmiValue ?? 0,
    climateEffects,
    summary
  }
}

/**
 * 综合气候判断（ENSO + IOD + PDO 三信号交叉验证）
 *
 * 置信度规则：
 *   - 3/3 信号方向一致 → high
 *   - 2/3 信号方向一致 → medium
 *   - 其他（≤1/3 或无信号） → low
 *
 * @param ensoDiag - ENSO 诊断结果
 * @param iodDiag  - IOD 诊断结果
 * @param pdoDiag  - PDO/AMO 诊断结果
 * @returns ClimateJudgment 综合气候判断
 */
export function computeClimateJudgment(
  ensoDiag: EnsoDiagnosis | null,
  iodDiag: IodDiagnosis | null,
  pdoDiag: PdoAmoDiagnosis | null
): ClimateJudgment {
  const keyDrivers: string[] = []
  const signals: Array<{ name: string; direction: 'warm' | 'cold' | 'neutral' }> = []

  // 收集各信号方向
  if (ensoDiag) {
    const dir =
      ensoDiag.phase === 'El Niño' ? 'warm' : ensoDiag.phase === 'La Niña' ? 'cold' : 'neutral'
    signals.push({ name: 'ENSO', direction: dir })
    if (ensoDiag.phase !== 'Neutral') {
      keyDrivers.push(
        `${ensoDiag.phase === 'El Niño' ? '厄尔尼诺' : '拉尼娜'}（ONI=${ensoDiag.oniValue.toFixed(2)}）`
      )
    }
  }

  if (iodDiag) {
    const dir =
      iodDiag.phase === 'Positive IOD'
        ? 'warm'
        : iodDiag.phase === 'Negative IOD'
          ? 'cold'
          : 'neutral'
    signals.push({ name: 'IOD', direction: dir })
    if (iodDiag.phase === 'Positive IOD' || iodDiag.phase === 'Negative IOD') {
      keyDrivers.push(
        `${iodDiag.phase === 'Positive IOD' ? '正IOD' : '负IOD'}（DMI=${iodDiag.dmiValue.toFixed(2)}）`
      )
    }
  }

  if (pdoDiag) {
    const dir = pdoDiag.pdoPhase === 'Positive' ? 'warm' : 'cold'
    signals.push({ name: 'PDO', direction: dir })
    keyDrivers.push(
      `PDO ${pdoDiag.pdoPhase === 'Positive' ? '正' : '负'}相位（${pdoDiag.pdoValue.toFixed(2)}）`
    )
  }

  // 计算信号一致性
  const activeSignals = signals.filter((s) => s.direction !== 'neutral')
  let consistentCount = 0
  if (activeSignals.length >= 2) {
    // 统计多数方向
    const warmCount = activeSignals.filter((s) => s.direction === 'warm').length
    const coldCount = activeSignals.filter((s) => s.direction === 'cold').length
    consistentCount = Math.max(warmCount, coldCount)
  } else if (activeSignals.length === 1) {
    consistentCount = 1
  }

  let confidence: 'high' | 'medium' | 'low'
  if (consistentCount >= 3) {
    confidence = 'high'
  } else if (consistentCount >= 2) {
    confidence = 'medium'
  } else {
    confidence = 'low'
  }

  // 生成主文本
  let mainText: string
  if (keyDrivers.length === 0) {
    mainText = '当前各气候信号均处于中性状态，无明显异常驱动因素。全球牧区气候风险处于背景水平。'
  } else {
    const driverList = keyDrivers.join('、')
    const confLabel =
      confidence === 'high' ? '高度一致' : confidence === 'medium' ? '部分一致' : '信号分散'
    mainText = `主要气候驱动因子：${driverList}。多信号${confLabel}，置信度${confidence === 'high' ? '高' : confidence === 'medium' ? '中等' : '偏低'}。`
  }

  return { mainText, confidence, keyDrivers }
}

/**
 * 遥相关综合诊断
 *
 * 读取 AO/AAO、NAO、EA/WR、遥相关（PNA）最新值，
 * 判定各信号相位（>0 = Positive，<0 = Negative），
 * 多数投票生成综合 summary。
 *
 * @param data - 气候数据（需包含 aoAao / nao / eaWr / teleconn）
 * @returns TeleconnectionDiagnosis 遥相关诊断结果
 */
export function computeTeleconnectionDiagnosis(data: ClimateData): TeleconnectionDiagnosis | null {
  const aoAaoArr = data.aoAao ?? []
  const naoArr = data.nao ?? []
  const eaWrArr = data.eaWr ?? []
  const teleconnArr = data.teleconn ?? []

  // 如果没有遥相关数据，返回 null
  if (
    aoAaoArr.length === 0 &&
    naoArr.length === 0 &&
    eaWrArr.length === 0 &&
    teleconnArr.length === 0
  ) {
    return null
  }

  // 取各信号最新值
  const latestAo = aoAaoArr.length > 0 ? aoAaoArr[aoAaoArr.length - 1].ao : 0
  const latestNao = naoArr.length > 0 ? naoArr[naoArr.length - 1].value : 0
  const latestEaWr = eaWrArr.length > 0 ? eaWrArr[eaWrArr.length - 1].value : 0
  const latestPna = teleconnArr.length > 0 ? teleconnArr[teleconnArr.length - 1].pna : 0

  const signals: TeleconnectionDiagnosis['signals'] = [
    {
      name: 'AO',
      phase: latestAo > 0 ? 'Positive' : latestAo < 0 ? 'Negative' : 'Neutral',
      value: latestAo,
      threshold: 0,
      climateEffect:
        latestAo > 0
          ? '极地冷空气被锁住，中纬度偏暖，美国/欧洲牧区冬季偏暖'
          : latestAo < 0
            ? '冷空气南下风险，美国/欧洲/阿根廷可能出现寒潮，影响越冬牧草'
            : '无明显AO信号'
    },
    {
      name: 'NAO',
      phase: latestNao > 0 ? 'Positive' : latestNao < 0 ? 'Negative' : 'Neutral',
      value: latestNao,
      threshold: 0,
      climateEffect:
        latestNao > 0
          ? '美国东部/北欧暖湿，欧洲牧草生长季延长'
          : latestNao < 0
            ? '美国东部冷冬、欧洲干冷，饲料成本上升'
            : '无明显NAO信号'
    },
    {
      name: 'EAWR',
      phase: latestEaWr > 0 ? 'Positive' : latestEaWr < 0 ? 'Negative' : 'Neutral',
      value: latestEaWr,
      threshold: 0,
      climateEffect:
        latestEaWr > 0
          ? '西欧偏湿、俄罗斯偏旱，影响欧洲饲料谷物产区'
          : latestEaWr < 0
            ? '西欧偏旱、俄罗斯偏湿，黑海谷物产区利好'
            : '无明显EA/WR信号'
    },
    {
      name: 'PNA',
      phase: latestPna > 0 ? 'Positive' : latestPna < 0 ? 'Negative' : 'Neutral',
      value: latestPna,
      threshold: 0,
      climateEffect:
        latestPna > 0
          ? '北美西部高压脊，美国东南部偏冷，影响美国东南牧区'
          : latestPna < 0
            ? '北美西部低压槽，美国西北部偏湿冷'
            : '无明显PNA信号'
    }
  ]

  // 多数投票生成 summary
  const activePhases = signals.filter((s) => s.phase !== 'Neutral')
  const positiveCount = activePhases.filter((s) => s.phase === 'Positive').length
  const negativeCount = activePhases.filter((s) => s.phase === 'Negative').length

  let summary: string
  if (activePhases.length === 0) {
    summary =
      '当前四大遥相关信号（AO/NAO/EAWR/PNA）均处于中性状态，无明显中高纬度大气环流异常。全球牧区气候风险处于背景水平。'
  } else {
    const dominant =
      positiveCount > negativeCount
        ? '正相位主导'
        : negativeCount > positiveCount
          ? '负相位主导'
          : '正负相位均衡'
    const activeList = activePhases
      .map((s) => `${s.name}(${s.phase === 'Positive' ? '+' : '-'})`)
      .join('、')
    summary = `当前遥相关信号：${activeList} 活跃，${dominant}。`

    if (positiveCount >= 3) {
      summary += '多个正相位信号叠加，中纬度偏暖，美国/欧洲牧区冬季气温偏高，饲料成本压力减轻。'
    } else if (negativeCount >= 3) {
      summary += '多个负相位信号叠加，冷空气南下风险升高，需关注美国东部和欧洲牧区的寒潮风险。'
    } else {
      summary += '信号方向不一致，区域气候模式复杂，建议逐区域评估风险。'
    }
  }

  return { signals, summary }
}
