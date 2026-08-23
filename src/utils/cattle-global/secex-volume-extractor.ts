/**
 * GAP1 — 巴西 SECEX 出口量（按 HS 编码）抽取器
 * ===================
 * 从内存中的 secex_trade 全量表（183,665 行）读取，
 * 按 period × hs6（及 ncm=HS8）聚合 weight_kg/1000（吨），
 * 按 flow_zh 拆分出口/进口，返回可直供堆叠面积图的 PriceSeries[]。
 *
 * 设计口径：
 *   - 月度：period 列（YYYY-MM）。
 *   - 量：weight_kg / 1000（吨），NULL 当 0（num 兜底）。
 *   - 流向：flow_zh '出口'→export / '进口'→import（flow_es 兜底）。
 *   - HS6→中文名 用 SECEX_HS6_LABELS；HS8(ncm) 取 ncm.slice(0,6) 命中同一映射，
 *     未命中回退原始 ncm。
 *   - dateStart/dateEnd 仅对 period 在内存中过滤（secex_trade 永远全量进入 allTables）。
 */

import type { PriceSeries } from '@/types/cattle-global'
import { tbl, num, sortByDate, normDate } from './helpers'

/** SECEX HS6 编码 → 中文名称映射（与 brazil-aggregator SECEX_HS6_LABELS 一致） */
const SECEX_HS6_LABELS: Record<string, string> = {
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

export interface SecexVolumeResult {
  /** 按 HS6 分组的出口量(吨) + 进口量(吨) 堆叠序列 */
  hs6: PriceSeries[]
  /** 按 HS8(NCM) 分组的出口量(吨) + 进口量(吨) 堆叠序列 */
  hs8: PriceSeries[]
}

/** 单一 HS 级别聚合桶：flow → hsCode → month → 累计吨位 */
type LevelAgg = {
  export: Record<string, Map<string, number>>
  import: Record<string, Map<string, number>>
}

/**
 * 从 secex_trade 表抽取巴西牛肉出口/进口量（吨，按 HS 编码）。
 *
 * @param tables - fetchCountryTables('brazil') 返回的本国全表集合（键为原始表名 secex_trade）
 * @param dateStart - 可选日期起点（YYYY-MM / YYYY-MM-DD），按月过滤 period
 * @param dateEnd - 可选日期终点（YYYY-MM / YYYY-MM-DD），按月过滤 period
 */
export function extractSecexVolumeByHs(
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  tables: Record<string, any[]>,
  dateStart?: string | null,
  dateEnd?: string | null
): SecexVolumeResult {
  const t = tbl(tables, 'secex_trade')
  if (!t.length) return { hs6: [], hs8: [] }

  const startKey = dateStart ? String(dateStart).slice(0, 7) : ''
  const endKey = dateEnd ? String(dateEnd).slice(0, 7) : ''

  const agg: Record<'hs6' | 'hs8', LevelAgg> = {
    hs6: { export: {}, import: {} },
    hs8: { export: {}, import: {} }
  }

  for (const r of t) {
    const period = String(r.period || '').slice(0, 7)
    if (!period) continue
    if (startKey && period < startKey) continue
    if (endKey && period > endKey) continue

    const flow: 'export' | 'import' =
      r.flow_zh === '进口' || r.flow_es === 'import'
        ? 'import'
        : r.flow_zh === '出口' || r.flow_es === 'export'
          ? 'export'
          : 'export'

    const volume = num(r.weight_kg) / 1000 // kg → 吨（NULL 当 0）
    if (volume === 0 && num(r.weight_kg) === 0) {
      // weight_kg 为 NULL → volume=0，仍计入（不影响聚合），但跳过无意义的纯 0 行可省内存
      // 仍累加以保留出口额口径一致；这里仅聚合量，0 行不影响结果
    }

    const hs6 = String(r.hs6 || '未知')
    const hs8 = String(r.ncm || '未知')

    agg.hs6[flow][hs6] ||= new Map<string, number>()
    agg.hs6[flow][hs6].set(period, (agg.hs6[flow][hs6].get(period) || 0) + volume)

    agg.hs8[flow][hs8] ||= new Map<string, number>()
    agg.hs8[flow][hs8].set(period, (agg.hs8[flow][hs8].get(period) || 0) + volume)
  }

  const buildSeries = (level: 'hs6' | 'hs8'): PriceSeries[] => {
    const out: PriceSeries[] = []
    for (const flow of ['export', 'import'] as const) {
      for (const [code, monthMap] of Object.entries(agg[level][flow])) {
        const label =
          level === 'hs6'
            ? SECEX_HS6_LABELS[code] || code
            : SECEX_HS6_LABELS[code.slice(0, 6)] || code
        const data = Array.from(monthMap.entries()).map(([date, value]) => ({
          date: normDate(date),
          value
        }))
        if (data.length) {
          out.push({
            name: `${label}-${flow === 'export' ? '出口' : '进口'}`,
            data: sortByDate(data),
            unit: '吨',
            frequency: '月度',
            source: 'SECEX'
          })
        }
      }
    }
    return out
  }

  return { hs6: buildSeries('hs6'), hs8: buildSeries('hs8') }
}
