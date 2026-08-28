/**
 * climate-base.ts — 气候数据聚合基础模块
 * =========================================
 * 从 climate-aggregator.ts 拆分而来。
 * 包含通用工具函数、类型定义、共享常量、以及 aggregateClimateData 主函数。
 */

import type { ChartMeta, ClimateData, ClimatePoint, MjoRmmPoint } from '@/types/cattle-global'
import { tbl, num, sortByDate, normDate, rowsToRecords } from '../helpers'
import { fetchAllPages } from '../fetcher'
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
  extractPastureWeather125
} from '../climate-extra-aggregator'

/** 气候图表元数据 */
export const CLIMATE_META = {
  oni: {
    frequency: '季节',
    updateFrequency: '每季度（次月10号左右）',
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
    updateFrequency: '每季度（次月10号左右）',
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
    updateFrequency: '每月5-10号（上月数据）',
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
  soiLp: {
    frequency: '月度',
    updateFrequency: '每月5-10号（上月数据）',
    source: 'Long Paddock (QLD Gov)',
    unit: '指数',
    interpretation:
      'SOI（南方涛动指数，Long Paddock 1887-1989 基准，BOM 口径）= 塔希提与达尔文标准气压差，量级 ±30。SOI < -8 = 厄尔尼诺信号；SOI > +8 = 拉尼娜信号。与 ONI 互为验证，两者一致时 ENSO 判断置信度高。',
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
    updateFrequency: '每2月（次月15号左右）',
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
    updateFrequency: '每月5-10号（上月数据）',
    source: 'NOAA CPC',
    unit: '℃',
    interpretation:
      'Niño 1+2/3/3.4/4 四个区域的月度 SST 异常值。Niño 1+2 最敏感、波动最大；Niño 3.4 是官方 ENSO 判定基准；Niño 4 变化最慢，代表深层海洋信号。四区同步升温 = 强 ENSO 事件。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前 Niño 3.4 SST 异常 = ' + v.toFixed(2) + '℃。'
  } as ChartMeta,
  ninoWeekly: {
    frequency: '周度',
    updateFrequency: '每周三（上周数据）',
    source: 'NOAA CPC',
    unit: '℃',
    interpretation:
      'Niño 各区周度 SST，高频监测 ENSO 演变。默认显示 Niño 3.4 区（ENSO 官方基准）。周度数据比月度提前 2-4 周捕捉趋势转向，适合跟踪实时 ENSO 状态。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '最新 Niño 3.4 周度 SST 异常 = ' + v.toFixed(2) + '℃。'
  } as ChartMeta,
  pdo: {
    frequency: '月度',
    updateFrequency: '每月10-15号（2月前数据）',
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
    updateFrequency: '每月10-15号（2月前数据）',
    source: 'NOAA PSL',
    unit: '指数',
    interpretation:
      '太平洋暖池指数 = 西太平洋暖水区面积/强度。暖池扩张 → 厄尔尼诺倾向增强，澳洲/印尼偏旱；暖池收缩 → 拉尼娜倾向。是 ENSO 的前瞻指标。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前太平洋暖池指数 = ' + v.toFixed(2) + '。'
  } as ChartMeta,
  whwp: {
    frequency: '月度',
    updateFrequency: '每月10-15号（2月前数据）',
    source: 'NOAA PSL',
    unit: '异常',
    interpretation:
      '西半球暖池面积异常 = 大西洋+东太平洋暖水区。面积扩大 → 大西洋飓风季活跃，美国东南部降水偏多；墨西哥湾牧区需关注洪水风险。',
    interpretLatest: (v: number | null) => (v == null ? '' : '当前 WHWP = ' + v.toFixed(2) + '。')
  } as ChartMeta,
  iod: {
    frequency: '月度',
    updateFrequency: '每月5-10号（上月数据）',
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
    updateFrequency: '每周一下午（上周数据）',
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
    updateFrequency: '每月5-10号（上月数据）',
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
    updateFrequency: '每月5-10号（上月数据）',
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
    updateFrequency: '每月5-10号（上月数据）',
    source: 'NOAA PSL',
    unit: '指数',
    interpretation:
      'EA/WR（东大西洋-西俄罗斯模式）影响欧亚大陆夏季降水分布。正相位 → 西欧偏湿、俄罗斯偏旱；负相位反之。影响欧洲饲料谷物产区（法国/德国/黑海）的产量预期。',
    interpretLatest: (v: number | null) => (v == null ? '' : '当前 EA/WR = ' + v.toFixed(2) + '。')
  } as ChartMeta,
  teleconn: {
    frequency: '月度',
    updateFrequency: '每月5-10号（上月数据）',
    source: 'NOAA PSL',
    unit: '指数',
    interpretation:
      '全球遥相关综合指标，展示 ENSO 信号向全球各区域的传导强度。用于判断当前 ENSO 事件对具体牧区的影响是否被其他气候模式抵消或增强。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前遥相关指数 = ' + v.toFixed(2) + '。'
  } as ChartMeta,
  atlSst: {
    frequency: '月度',
    updateFrequency: '每月5-10号（上月数据）',
    source: 'NOAA CPC',
    unit: '℃',
    interpretation:
      '大西洋 SST 异常（热带北大西洋 + 热带南大西洋）。热带北大西洋偏暖 → 巴西东北部干旱、亚马逊南部降水减少，影响巴西牛肉主产区的牧草生长。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前大西洋 SST 异常 = ' + v.toFixed(2) + '℃。'
  } as ChartMeta,
  tnaTsa: {
    frequency: '月度',
    updateFrequency: '每月5-10号（上月数据）',
    source: 'NOAA PSL',
    unit: '℃',
    interpretation:
      'TNA（热带北大西洋）/TSA（热带南大西洋）SST 指数。TNA 偏暖 → 影响北大西洋飓风季 + 西非季风；TSA 偏暖 → 影响巴西南部降水。两者均与巴西牧区相关。',
    interpretLatest: (v: number | null) => (v == null ? '' : '当前 TNA = ' + v.toFixed(2) + '℃。')
  } as ChartMeta,
  tni: {
    frequency: '月度',
    updateFrequency: '每月5-10号（上月数据）',
    source: 'NOAA PSL',
    unit: '指数',
    interpretation:
      'TNI（跨尼诺指数）= Niño 1+2 减 Niño 4 的 SST 差，衡量 ENSO 的东西梯度。正值 = 东太平洋型厄尔尼诺（传统型），负值 = 中太平洋型（Modoki）。不同类型对全球牧区的影响路径不同。',
    interpretLatest: (v: number | null) => (v == null ? '' : '当前 TNI = ' + v.toFixed(2) + '。')
  } as ChartMeta,
  gistempMonthly: {
    frequency: '月度',
    updateFrequency: '每月15-20号（2月前数据）',
    source: 'NASA GISS',
    unit: '℃',
    interpretation:
      'NASA GISS 全球地表温度异常（月度热力图）。色块越红 = 该月越暖。近 10 年几乎全红 → 全球变暖趋势明确，长期推高牧区热应激风险和饲料成本。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '最新全球温度异常 = ' + v.toFixed(2) + '℃（相对 1951-1980 均值）。'
  } as ChartMeta,
  gistempAnnual: {
    frequency: '年度',
    updateFrequency: '每年1月15-20号（上年数据）',
    source: 'NASA GISS',
    unit: '℃',
    interpretation:
      'NASA GISS 全球年均温度异常趋势。逐年上升趋势 = 全球变暖加速，牧区极端高温事件频率增加。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '最新年均温度异常 = ' + v.toFixed(2) + '℃。'
  } as ChartMeta,
  mjoVp200: {
    frequency: '月度聚合',
    updateFrequency: '每月5-10号（上月数据）',
    source: 'NOAA CPC',
    unit: '速度势',
    interpretation:
      'MJO（热带季节内振荡）200hPa 速度势。MJO 是 30-60 天周期的热带对流脉冲，影响季风爆发和降水分布。MJO 活跃相位 → 澳洲北部/印尼降水偏多，有利牧草。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前 MJO 200hPa 速度势 = ' + v.toFixed(2) + '。'
  } as ChartMeta,
  olr: {
    frequency: '月度',
    updateFrequency: '每月5-10号（上月数据）',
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
    updateFrequency: '每月10-15号（2月前数据）',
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
    updateFrequency: '每月5-10号（上月数据）',
    source: 'NOAA CPC (ERSSTv5)',
    unit: '℃',
    interpretation:
      'Niño-3.4 SST 距平 = NOAA CPC ERSSTv5 发布的 Niño 3.4 区海表温度距平（月度，1991-2020 基线，与 ONI 同源）。BOM 官方源 404，此序列为同基线替代，可直接套用 BOM 判定标准（El Niño ≥ +0.8℃ / La Niña ≤ -0.8℃）。正值 → 厄尔尼诺倾向，负值 → 拉尼娜倾向。',
    interpretLatest: (v: number | null) =>
      v == null
        ? ''
        : v > 0.8
          ? '当前 Niño-3.4 = ' + v.toFixed(2) + '℃，已达 BOM 厄尔尼诺阈值（≥+0.8）。'
          : v > 0.5
            ? '当前 Niño-3.4 = ' +
              v.toFixed(2) +
              '℃，超过 ONI 阈值（>+0.5），BOM 阈值（+0.8）未达。'
            : v < -0.8
              ? '当前 Niño-3.4 = ' + v.toFixed(2) + '℃，已达 BOM 拉尼娜阈值（≤-0.8）。'
              : v < -0.5
                ? '当前 Niño-3.4 = ' +
                  v.toFixed(2) +
                  '℃，超过 ONI 拉尼娜阈值（<-0.5），BOM 阈值（-0.8）未达。'
                : '当前 Niño-3.4 = ' + v.toFixed(2) + '℃，中性。'
  } as ChartMeta,
  mjoRmm: {
    frequency: '日度',
    updateFrequency: '每日更新（~40天延迟）',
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
    updateFrequency: '交易日实时',
    source: 'CBOT (CME Group)',
    unit: '美分/蒲式耳',
    interpretation:
      '谷物期货连续合约 K 线（玉米 ZC / 小麦 ZW / 大豆 ZS）。谷物价格直接影响饲料成本，进而传导至牛肉生产成本。玉米-大豆比价反映饲料配方替代空间。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '最新收盘价 = ' + v.toFixed(2) + ' 美分/蒲式耳。'
  } as ChartMeta,
  qbo: {
    frequency: '月度',
    updateFrequency: '每月15-20号（上月数据）',
    source: 'NOAA PSL',
    unit: 'm/s',
    interpretation:
      'QBO（准两年振荡）= 赤道平流层纬向风的约 28 个月周期。东风相位（负值）→ 北大西洋飓风活跃，影响美国东南部牧区；西风相位（正值）→ 飓风抑制。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前 QBO 30hPa = ' + v.toFixed(2) + ' m/s。'
  } as ChartMeta,
  pastureDrought: {
    frequency: '月度',
    updateFrequency: '每月3-7号（上月数据）',
    source: 'ERA5 / 牧区干旱指数模型',
    unit: '指数',
    interpretation:
      '牧区干旱指数 = 综合降水异常 + 温度异常 + 土壤水分亏缺。指数越高 = 干旱越严重。正值区 → 牧草产量承压，牛只增重减缓。按牧区（region）分组展示。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前牧区干旱指数 = ' + v.toFixed(2) + '。'
  } as ChartMeta,
  pastureNdvi: {
    frequency: '月度',
    updateFrequency: '每月10-15号（滞后6-8个月）',
    source: 'NASA POWER (GWETPROF / EVLAND / T2M)',
    unit: '指数',
    interpretation:
      '牧区 NDVI 植被指数 = 卫星遥感归一化植被指数。高值（>0.6）= 植被茂盛/牧草丰产；低值（<0.3）= 植被稀疏/干旱。辅助判断牧区牧草生长状况。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前牧区土壤湿度 = ' + v.toFixed(2) + '。'
  } as ChartMeta,
  pastureSpei: {
    frequency: '月度',
    updateFrequency: '每月10-15号（2月前数据）',
    source: 'ERA5 / SPEI 模型',
    unit: '指数',
    interpretation:
      'SPEI（标准化降水蒸散指数）= 综合考虑降水和潜在蒸散的水分平衡指数。SPEI < -1 = 干旱；SPEI > +1 = 湿润。1/3/6/12 月尺度分别对应短期/中期/长期干旱监测。',
    interpretLatest: (v: number | null) => (v == null ? '' : '当前 SPEI = ' + v.toFixed(2) + '。')
  } as ChartMeta,
  pastureWeatherDaily: {
    frequency: '日度',
    updateFrequency: '每日更新（滞后1天）',
    source: 'ERA5 / GFS',
    unit: '℃ / mm / %',
    interpretation:
      '牧区日度天气观测 = 平均温度 + 降水量 + 平均湿度。用于短期牧区天气监测和极端事件预警。高温+低湿 → 热应激风险；连续降水 → 洪涝/泥泞风险。',
    interpretLatest: (v: number | null) =>
      v == null ? '' : '当前日平均温度 = ' + v.toFixed(1) + '℃。'
  } as ChartMeta,
  pastureWeatherMonthly: {
    frequency: '月度',
    updateFrequency: '每月3-5号（上月数据）',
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
  soiDaily: [],
  soiLpMonthly: [],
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
  pastureWeather125: [],
  nassPastureCondition: [],
  pdsiState: []
}

/** 季节标签→月份映射（DJF 跨年用上一年的 12 月） */
export const SEASON_TO_MONTH: Record<string, number> = {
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
export const MJO_LONGITUDES = [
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
 * 从 RMM1/RMM2 计算 MJO 相位 (1-8)。
 * 使用 atan2 将 (RMM1, RMM2) 映射到 8 个象限，每象限 45°。
 * 振幅 < 1 时返回 0 表示弱 MJO。
 */
export function calcMjoPhase(rmm1: number, rmm2: number): number {
  const amp = Math.sqrt(rmm1 * rmm1 + rmm2 * rmm2)
  if (amp < 1) return 0
  let angle = Math.atan2(rmm2, rmm1) * (180 / Math.PI)
  if (angle < 0) angle += 360
  return Math.floor(angle / 45) + 1
}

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
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const result: Record<string, any[]> = {}

    for (const table of tables) {
      if (table.startsWith('_meta') || table === 'fetch_state' || table === 'sqlite_sequence')
        continue
      try {
        // 统一 pageSize=50000（后端上限），nass_pasture_condition ~86k 行需 2 页，其他表 1 页即可
        const pageSize = 50000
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

    // ── F9 跨源拉取：nass_pasture_condition 在 cattle_usa.db 而非 cattle_climate.db ──
    // 修复：从 usa source 拉取 nass_pasture_condition 表，补入 result 供 extractNassPastureCondition 使用
    try {
      const { columns, rows } = await fetchAllPages(
        'usa',
        'nass_pasture_condition',
        4,
        undefined,
        50000,
        dateRange
      )
      result['nass_pasture_condition'] = rowsToRecords(columns, rows)
    } catch {
      result['nass_pasture_condition'] = []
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

    // ── A2b SOI（日频）──
    const soiDaily: ClimatePoint[] = []
    for (const r of tbl(result, 'soi_daily')) {
      if (r.year == null || r.month == null || r.day == null) continue
      const d = normDate(
        `${r.year}-${String(r.month).padStart(2, '0')}-${String(r.day).padStart(2, '0')}`
      )
      if (r.soi != null) soiDaily.push({ date: d, value: num(r.soi) })
    }

    // ── A2c SOI（月度, Long Paddock）──
    const soiLpMonthly: ClimatePoint[] = []
    for (const r of tbl(result, 'soi_lp_monthly')) {
      if (r.year == null || r.month == null) continue
      const d = normDate(`${r.year}-${String(r.month).padStart(2, '0')}-01`)
      if (r.soi != null) soiLpMonthly.push({ date: d, value: num(r.soi) })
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

    // ── MJO RMM (合并序列: OMI 权威历史 ≤2026-06-24 + ROMI 近实时扩展 >2026-06-24) ──
    // 后端 fetch_climate 每次采集后自动重建 mjo_rmm 表 (OMI 优先, ROMI 补足缺口)
    const mjoRmm: MjoRmmPoint[] = []
    for (const r of tbl(result, 'mjo_rmm')) {
      if (r.year == null || r.month == null || r.day == null) continue
      // OMI/ROMI 同 EOF 投影: OMI(PC2)≈RMM(PC1), -OMI(PC1)≈RMM(PC2)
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
      soiDaily: sortByDate(soiDaily),
      soiLpMonthly: sortByDate(soiLpMonthly),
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
      pastureNdvi: extractPastureNdvi(tbl(result, 'pasture_soil_moisture')),
      pastureSpei: extractPastureSpei(tbl(result, 'pasture_spei')),
      pastureWeatherDaily: extractPastureWeatherDaily(tbl(result, 'pasture_weather_daily')),
      pastureWeatherMonthly: extractPastureWeatherMonthly(tbl(result, 'pasture_weather_monthly')),
      pastureWeather125: extractPastureWeather125(tbl(result, 'pasture_weather_125')),
      nassPastureCondition: extractNassPastureCondition(tbl(result, 'nass_pasture_condition')),
      pdsiState: extractUsPdsiState(tbl(result, 'us_pdsi_state'))
    }
  } catch {
    return { ...EMPTY_CLIMATE }
  }
}
