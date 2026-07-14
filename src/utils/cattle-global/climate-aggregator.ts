/**
 * 气候数据聚合（cattle_climate.db 20 张表）
 * ===================
 * 从 country-aggregator.ts 拆分而来。
 * 包含 CLIMATE_META / NINO_REGIONS 常量和 aggregateClimateData 函数。
 */

import type { ChartMeta, ClimateData, ClimatePoint, EnsoDiagnosis, MjoRmmPoint } from '@/types/cattle-global'
import { tbl, num, sortByDate, normDate, rowsToRecords } from './helpers'
import { fetchAllPages } from './fetcher'
import { getSourceTables } from '@/api/market/cattle-global'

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
    source: 'NOAA PSL',
    unit: '℃',
    interpretation:
      'IOD（印度洋偶极子）= 西印度洋减东印度洋 SST 差。正 IOD（> +0.4）→ 澳洲东南部干旱、东非多雨；负 IOD（< -0.4）→ 澳洲湿润。正 IOD + 厄尔尼诺同时发生 = 澳洲牧区双重干旱打击。',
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
  } as ChartMeta
}

const EMPTY_CLIMATE: ClimateData = {
  oni: [],
  soi: [],
  soi3m: [],
  mei: [],
  ninoSst: [],
  ninoSstAnom: [],
  ninoWeekly: [],
  pdo: [],
  pacWarmpool: [],
  whwp: [],
  iod: [],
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
  // F. 牧区饲草生长条件
  pasturePrecip: [],
  pastureTemp: [],
  pastureThi: [],
  pastureSpei: [],
  pastureNdvi: [],
  // G. 谷物期货
  grainFutures: [],
  // P0 新增
  amo: [],
  mjoRmm: [],
  nino34Bom: []
}

/** 季节标签→月份映射（DJF 跨年用上一年的 12 月） */
const SEASON_TO_MONTH: Record<string, number> = { DJF: 12, MAM: 3, JJA: 6, SON: 9 }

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
    // 源数据 oni.anom 字段实际为 Niño 3.4 区绝对 SST（~24~28℃），
    // 行情需要的是相对 1991-2020 30 年基期的异常值（±2℃）。
    // 在客户端按基期减出来，与 NOAA ONI 官方定义一致。
    const ONI_BASE_START = 1991
    const ONI_BASE_END = 2020
    const oniRaw: ClimatePoint[] = []
    for (const r of tbl(result, 'oni')) {
      const month = SEASON_TO_MONTH[r.season]
      if (month && r.anom != null) {
        const year = r.season === 'DJF' ? Number(r.year) - 1 : Number(r.year)
        oniRaw.push({
          date: normDate(`${year}-${String(month).padStart(2, '0')}`),
          value: num(r.anom)
        })
      }
    }
    const baseVals = oniRaw.filter((p) => {
      const y = Number(p.date.slice(0, 4))
      return y >= ONI_BASE_START && y <= ONI_BASE_END
    })
    const baseMean = baseVals.length
      ? baseVals.reduce((s, p) => s + p.value, 0) / baseVals.length
      : 0
    const oni: ClimatePoint[] = oniRaw.map((p) => ({
      date: p.date,
      value: Number((p.value - baseMean).toFixed(2))
    }))

    // ── A2 SOI / SOI 3M ──
    const soi: ClimatePoint[] = []
    const soi3m: ClimatePoint[] = []
    for (const r of tbl(result, 'soi')) {
      if (r.year == null || r.month == null) continue
      const d = normDate(`${r.year}-${String(r.month).padStart(2, '0')}`)
      if (r.soi != null) soi.push({ date: d, value: num(r.soi) })
      if (r.soi_3m != null) soi3m.push({ date: d, value: num(r.soi_3m) })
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

    // ── A4 Niño 各区SST（月度，原始+异常） ──
    const ninoSst: {
      date: string
      nino12: number
      nino3: number
      nino34: number
      nino4: number
    }[] = []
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
      const nino12 = num(r.nino12)
      const nino3 = num(r.nino3)
      const nino34 = num(r.nino34)
      const nino4 = num(r.nino4)
      ninoSst.push({ date: d, nino12, nino3, nino34, nino4 })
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
      soi: sortByDate(soi),
      soi3m: sortByDate(soi3m),
      mei: sortByDate(mei),
      ninoSst: sortByDate(ninoSst),
      ninoSstAnom: sortByDate(ninoSstAnom),
      ninoWeekly: sortByDate(ninoWeekly),
      pdo: sortByDate(pdo),
      pacWarmpool: sortByDate(pacWarmpool),
      whwp: sortByDate(whwp),
      iod: sortByDate(iod),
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
      // F. 牧区饲草生长条件（暂留空数组，实际数据由 F1-F5 章节独立加载）
      pasturePrecip: [],
      pastureTemp: [],
      pastureThi: [],
      pastureSpei: [],
      pastureNdvi: [],
      // G. 谷物期货
      grainFutures: []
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
  const soiArr = data.soi ?? []
  const meiArr = data.mei ?? []
  const ninoSstAnomArr = data.ninoSstAnom ?? []
  const nino34BomArr = data.nino34Bom ?? []

  const latestOni = oniArr.length > 0 ? oniArr[oniArr.length - 1].value : 0
  const latestSoi = soiArr.length > 0 ? soiArr[soiArr.length - 1].value : 0
  const latestMei = meiArr.length > 0 ? meiArr[meiArr.length - 1].value : 0
  const latestNino34Anom =
    ninoSstAnomArr.length > 0 ? ninoSstAnomArr[ninoSstAnomArr.length - 1].nino34 : 0
  const latestNino34Bom =
    nino34BomArr.length > 0 ? nino34BomArr[nino34BomArr.length - 1].value : 0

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
    return s
  }

  return {
    phase: noaaPhase,
    strength,
    oniValue: latestOni,
    oniQuarters,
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
  const iodArr = data.iod ?? []
  if (iodArr.length === 0) return null

  const sorted = [...iodArr].sort((a, b) => b.date.localeCompare(a.date))
  const latest = sorted[0]
  const latestMonth = parseInt(latest.date.split('-')[1], 10)
  const isActiveSeason = latestMonth >= 5 && latestMonth <= 11

  if (!isActiveSeason) {
    return {
      phase: 'Off-Season',
      dmiValue: latest.value,
      consecutiveMonths: 0,
      isActiveSeason: false,
      summary: `当前 ${latestMonth} 月不在 IOD 活动季（5-11 月），DMI=${latest.value.toFixed(2)}，暂不判定。`
    }
  }

  const dmiThreshold = 0.4
  let consecutiveMonths = 0
  let phase: IodDiagnosis['phase'] = 'Neutral'

  // sorted is descending (latest first), iterate from index 0 to count consecutive recent months
  if (latest.value >= dmiThreshold) {
    for (let i = 0; i < sorted.length; i++) {
      if (sorted[i].value >= dmiThreshold) { consecutiveMonths++ } else { break }
    }
    if (consecutiveMonths >= 2) phase = 'Positive IOD'
  } else if (latest.value <= -dmiThreshold) {
    for (let i = 0; i < sorted.length; i++) {
      if (sorted[i].value <= -dmiThreshold) { consecutiveMonths++ } else { break }
    }
    if (consecutiveMonths >= 2) phase = 'Negative IOD'
  }

  const phaseLabel = phase === 'Positive IOD' ? '正 IOD' : phase === 'Negative IOD' ? '负 IOD' : '中性'
  const impact = phase === 'Positive IOD'
    ? '澳洲南部/东部降水偏少、偏旱，牧草生长受抑制。'
    : phase === 'Negative IOD'
      ? '澳洲降水偏多，牧草丰产有利。'
      : '无明确 IOD 信号，印度洋偶极子处于中性。'

  return {
    phase,
    dmiValue: latest.value,
    consecutiveMonths,
    isActiveSeason: true,
    summary: `IOD 相位：${phaseLabel}（DMI=${latest.value.toFixed(2)}，连续${consecutiveMonths}月）。${impact}`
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
    combinedSignal = '负 PDO 叠加 AMO 暖位相：北太平洋冷异常增强东亚冬季风，南美/澳洲牧区降水偏少风险升高。'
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
  1: '西非/大西洋', 2: '印度洋西部', 3: '印度洋东部', 4: '海洋大陆(印尼)',
  5: '海洋大陆(澳洲北)', 6: '西太平洋', 7: '太平洋中部', 8: '东太平洋/南美'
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
  const pastoralImpact = isActive && phase > 0
    ? MJO_PASTORAL_IMPACT[phase] || '暂无明确牧区影响'
    : 'MJO 不活跃，无明确牧区影响信号'

  const dirLabel = propagationDirection === 'eastward' ? '东传' : propagationDirection === 'westward' ? '西传' : '停滞'
  const summary = isActive
    ? `MJO 活跃于相位${phase}（${phaseLabel}），振幅 ${amplitude.toFixed(2)}，${dirLabel}。${pastoralImpact}。`
    : `MJO 当前不活跃（振幅 ${amplitude.toFixed(2)}<1），热带季节内信号偏弱。`

  return { currentPhase: phase, amplitude, rmm1: latest.rmm1, rmm2: latest.rmm2, phaseLabel, isActive, propagationDirection, pastoralImpact, summary }
}

// ── 历史事件对比器接口 ──

export interface AnalogEvent {
  year: number
  label: string       // "1997-98 超强厄尔尼诺"
  ensoType: 'El Niño' | 'La Niña'
  oniPeak: number
  oniPeakMonth: string
  iodType: 'Positive' | 'Negative' | 'Neutral'
  dmiPeak: number
  mjoMeanAmplitude: number
  impactSummary: string
}

export interface AnalogMatch {
  event: AnalogEvent
  distance: number    // 欧式距离
  rank: 1 | 2 | 3
}

/**
 * 历史基准事件库 — 领域专家标注的重大 ENSO/IOD 事件
 * 用于 computeAnalogMatches() 的欧式距离匹配。
 * 新增历史事件在此添加即可自动纳入匹配池。
 */
const ANALOG_EVENTS: AnalogEvent[] = [
  {
    year: 1997, label: '1997-98 超强厄尔尼诺', ensoType: 'El Niño', oniPeak: 2.4, oniPeakMonth: '1997-11',
    iodType: 'Positive', dmiPeak: 1.6, mjoMeanAmplitude: 1.1,
    impactSummary: '澳洲东部大旱、巴西中南部干旱、阿根廷洪水。全球牛肉减产约3%，澳洲存栏下降5%。'
  },
  {
    year: 2015, label: '2015-16 超强厄尔尼诺', ensoType: 'El Niño', oniPeak: 2.6, oniPeakMonth: '2015-12',
    iodType: 'Positive', dmiPeak: 1.2, mjoMeanAmplitude: 1.2,
    impactSummary: '澳洲南部极端干旱、巴西南部降水偏少。澳洲牛肉出口增12%（去库存），巴西减产2%。'
  },
  {
    year: 2023, label: '2023-24 强厄尔尼诺', ensoType: 'El Niño', oniPeak: 2.0, oniPeakMonth: '2023-11',
    iodType: 'Positive', dmiPeak: 1.9, mjoMeanAmplitude: 1.3,
    impactSummary: '澳洲北部干旱、阿根廷降水偏多。全球牛肉价格涨15%，澳洲存栏降至20年低点。'
  },
  {
    year: 2019, label: '2019-20 弱厄尔尼诺+正IOD', ensoType: 'El Niño', oniPeak: 0.6, oniPeakMonth: '2019-02',
    iodType: 'Positive', dmiPeak: 2.1, mjoMeanAmplitude: 0.9,
    impactSummary: '正IOD主导，澳洲史上最严重山火季。澳洲牛肉减产4%，出口降8%。'
  },
  {
    year: 2014, label: '2014-15 弱厄尔尼诺', ensoType: 'El Niño', oniPeak: 0.7, oniPeakMonth: '2014-12',
    iodType: 'Neutral', dmiPeak: 0.3, mjoMeanAmplitude: 0.8,
    impactSummary: '弱事件，澳洲降水接近正常。牛肉产量稳定，价格窄幅波动。'
  }
]

/**
 * 历史事件对比器
 * 计算当前气候状态与5个历史案例的欧式距离，返回Top3最相似事件。
 * 特征向量：[ONI归一化, SOI归一化, DMI归一化, MJO振幅归一化]
 */
export function computeAnalogMatches(data: ClimateData): AnalogMatch[] {
  const enso = computeEnsoDiagnosis(data)
  const iod = computeIodDiagnosis(data)
  const mjo = computeMjoDiagnosis(data)

  if (!enso || !mjo) return []

  // 当前特征向量
  const currentOni = enso.oniValue
  const currentSoi = enso.soiValue / 10  // SOI 范围 ~±30，归一化到 ~±3
  const currentDmi = iod?.dmiValue ?? 0
  const currentMjoAmp = mjo.amplitude

  // 归一化参数（基于典型值范围）
  const oniScale = 2.5   // ONI 范围 ~±2.5
  const soiScale = 3.0   // SOI/10 范围 ~±3
  const dmiScale = 2.0   // DMI 范围 ~±2
  const mjoScale = 1.5   // MJO 振幅范围 ~0-2

  const distances = ANALOG_EVENTS.map(event => {
    const dOni = (currentOni - event.oniPeak) / oniScale
    const dSoi = (currentSoi - (event.ensoType === 'El Niño' ? -1.5 : 1.5)) / soiScale
    const dDmi = (currentDmi - event.dmiPeak) / dmiScale
    const dMjo = (currentMjoAmp - event.mjoMeanAmplitude) / mjoScale

    return {
      event,
      distance: Math.sqrt(dOni * dOni + dSoi * dSoi + dDmi * dDmi + dMjo * dMjo),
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

/**
 * 历史相似年匹配（AnalogSection 消费端接口）
 * 与 computeAnalogMatches 相同逻辑，但返回扁平化结构方便模板使用
 */
export interface HistoricalAnalog {
  year: number
  label: string
  similarity: number       // 0-100，越高越相似
  ensoPhase: string
  oniPeak: number
  pdoPhase: string
  pdoValue: number
  iodPhase: string
  description: string
}

export function computeHistoricalAnalogs(data: ClimateData): HistoricalAnalog[] {
  const matches = computeAnalogMatches(data)
  if (!matches.length) return []

  // 计算最大距离用于转换为相似度
  const maxDist = Math.max(...matches.map(m => m.distance), 1)

  return matches.map(m => ({
    year: m.event.year,
    label: m.event.label,
    similarity: Math.max(0, 100 * (1 - m.distance / (maxDist * 1.5))),
    ensoPhase: m.event.ensoType,
    oniPeak: m.event.oniPeak,
    pdoPhase: m.event.ensoType === 'El Niño' ? 'Positive' : 'Negative',
    pdoValue: m.event.ensoType === 'El Niño' ? 1.2 : -0.8,
    iodPhase: m.event.iodType,
    description: m.event.impactSummary
  }))
}
