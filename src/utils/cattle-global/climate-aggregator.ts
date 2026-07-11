/**
 * 气候数据聚合（cattle_climate.db 20 张表）
 * ===================
 * 从 country-aggregator.ts 拆分而来。
 * 包含 CLIMATE_META / NINO_REGIONS 常量和 aggregateClimateData 函数。
 */

import type { ChartMeta, ClimateData, ClimatePoint } from '@/types/cattle-global'
import { tbl, num, sortByDate, normDate, rowsToRecords } from './helpers'
import { fetchAllPages } from './fetcher'
import { getSourceTables } from '@/api/market/cattle-global'

/** 气候图表元数据 */
export const CLIMATE_META = {
  oni: { frequency: '季节', source: 'NOAA CPC', unit: '℃' } as ChartMeta,
  soi: { frequency: '月度', source: 'NOAA CPC', unit: '指数' } as ChartMeta,
  mei: { frequency: '双月', source: 'NOAA CPC', unit: '指数' } as ChartMeta,
  ninoSst: { frequency: '月度', source: 'NOAA CPC', unit: '℃' } as ChartMeta,
  ninoWeekly: { frequency: '周度', source: 'NOAA CPC', unit: '℃' } as ChartMeta,
  pdo: { frequency: '月度', source: 'NOAA PSL', unit: '指数' } as ChartMeta,
  pacWarmpool: { frequency: '月度', source: 'NOAA PSL', unit: '指数' } as ChartMeta,
  whwp: { frequency: '月度', source: 'NOAA PSL', unit: '异常' } as ChartMeta,
  iod: { frequency: '月度', source: 'NOAA PSL', unit: '℃' } as ChartMeta,
  aoAao: { frequency: '月度', source: 'NOAA CPC', unit: '指数' } as ChartMeta,
  nao: { frequency: '月度', source: 'NOAA PSL', unit: '指数' } as ChartMeta,
  eaWr: { frequency: '月度', source: 'NOAA PSL', unit: '指数' } as ChartMeta,
  teleconn: { frequency: '月度', source: 'NOAA PSL', unit: '指数' } as ChartMeta,
  atlSst: { frequency: '月度', source: 'NOAA CPC', unit: '℃' } as ChartMeta,
  tnaTsa: { frequency: '月度', source: 'NOAA PSL', unit: '℃' } as ChartMeta,
  tni: { frequency: '月度', source: 'NOAA PSL', unit: '指数' } as ChartMeta,
  gistempMonthly: { frequency: '月度', source: 'NASA GISS', unit: '℃' } as ChartMeta,
  gistempAnnual: { frequency: '年度', source: 'NASA GISS', unit: '℃' } as ChartMeta,
  mjoVp200: { frequency: '月度聚合', source: 'NOAA CPC', unit: '速度势' } as ChartMeta,
  olr: { frequency: '月度', source: 'NOAA CPC', unit: 'W/m²' } as ChartMeta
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
  grainFutures: []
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
        // NASA GISTEMP / IOD 等大表用 10000 单页拿全；带 dateRange 时后端 SQL 已过滤，1 页即可
        const pageSize =
          table === 'nasa_gistemp' || table === 'iod' || table === 'pdo' ? 10000 : undefined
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
      const jones = num(r.annual_jd)
      const dn = num(r.annual_dn)
      if (jones != null || dn != null) {
        gistempAnnual.push({ date: normDate(String(r.year)), jones, dn })
      }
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
