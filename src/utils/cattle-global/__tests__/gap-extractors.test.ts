/**
 * GAP1 / GAP2 / GAP3 — cattle-global extractor 运行时回归测试
 * ============================================================
 * 直接读取真实 SQLite 数据库（data/cattle_global/*.db）的行数据，
 * 喂给三个新增/改写的 extractor 纯函数，验证其在真实数据下产出
 * 非空、合理的结果（吨 / 百万 / 头）。
 *
 * 运行（项目根目录）：
 *   pnpm vitest run src/utils/cattle-global/__tests__/gap-extractors.test.ts
 *   或退化为：npx vitest run src/utils/cattle-global/__tests__/gap-extractors.test.ts --no-coverage
 *
 * 不修改任何业务源码，仅新增本测试文件与 _db_reader.py。
 */

import { describe, it, expect, beforeAll, afterAll } from 'vitest'
import { execFileSync } from 'node:child_process'
import path from 'node:path'
import fs from 'node:fs'

import { extractSecexVolumeByHs } from '../secex-volume-extractor'
import { extractEstatProduction } from '../japan-estat-extractor'
import { extractTradeByDimension } from '../extractors-core'
import { PER_COUNTRY_TRADE_META } from '../trade-dimension-meta'

// ── 路径 / python 解释器（与任务给定的二进制路径一致） ──
const ROOT = path.resolve(__dirname, '../../../..')
const DATA_DIR = fs.existsSync(path.join(ROOT, 'data', 'cattle_global'))
  ? path.join(ROOT, 'data', 'cattle_global')
  : path.resolve(process.cwd(), 'data', 'cattle_global')

const PY = 'C:/Users/Scarcity/.workbuddy/binaries/python/versions/3.13.12/python.exe'
const READER = path.join(__dirname, '_db_reader.py')

/** 真实读取 DB 表，返回行数组（Record<string, any>[]） */
function readTable(dbFile: string, table: string, cols?: string[]): any[] {
  const db = path.join(DATA_DIR, dbFile)
  if (!fs.existsSync(db)) throw new Error(`DB not found: ${db}`)
  const out = execFileSync(PY, [READER, db, table, cols ? cols.join(',') : ''], {
    encoding: 'utf-8',
    maxBuffer: 512 * 1024 * 1024
  })
  return JSON.parse(out)
}

/** 抽取某维度 byValue 中各 series 的 value 合计，取前 n 名 */
function topNByValue(
  byValue: { name: string; data: { date: string; value: number }[] }[],
  n: number
) {
  return byValue
    .map((s) => ({ name: s.name, total: s.data.reduce((a, p) => a + (p.value || 0), 0) }))
    .sort((a, b) => b.total - a.total)
    .slice(0, n)
}

const sumValues = (data: { value?: number }[]) => data.reduce((a, p) => a + (p.value || 0), 0)

// ── 汇总报告（供主理人查看抽样数据） ──
const report: Record<string, any> = {}

// ════════════════════════════════════════════════════════════
// GAP1 — extractSecexVolumeByHs（巴西 SECEX 出口/进口量，按 HS 编码）
// ════════════════════════════════════════════════════════════
describe('GAP1 - extractSecexVolumeByHs (real data)', () => {
  let res: ReturnType<typeof extractSecexVolumeByHs>

  beforeAll(() => {
    const rows = readTable('cattle_brazil.db', 'secex_trade', [
      'hs6',
      'ncm',
      'weight_kg',
      'flow_zh',
      'flow_es',
      'period'
    ])
    res = extractSecexVolumeByHs({ secex_trade: rows })

    const all = [...res.hs6, ...res.hs8]
    report.gap1 = {
      rowsFed: rows.length,
      hs6Series: res.hs6.length,
      hs8Series: res.hs8.length,
      totalSeries: all.length,
      maxTotalTonnage: all.length ? Math.max(...all.map((s) => sumValues(s.data))) : 0,
      sampleHs6Names: res.hs6.slice(0, 3).map((s) => s.name),
      sampleHs8Names: res.hs8.slice(0, 3).map((s) => s.name)
    }
  })

  it('hs6 与 hs8 数组均非空', () => {
    expect(res.hs6.length).toBeGreaterThan(0)
    expect(res.hs8.length).toBeGreaterThan(0)
  })

  it('每条 PriceSeries 的 unit === "吨" 且 data 长度 > 0', () => {
    for (const s of [...res.hs6, ...res.hs8]) {
      expect(s.unit).toBe('吨')
      expect(Array.isArray(s.data)).toBe(true)
      expect(s.data.length).toBeGreaterThan(0)
    }
  })

  it('抽样：至少一条 series 的 value 合计 > 0（真实吨位存在）', () => {
    const sums = [...res.hs6, ...res.hs8].map((s) => sumValues(s.data))
    expect(Math.max(...sums)).toBeGreaterThan(0)
  })
})

// ════════════════════════════════════════════════════════════
// GAP2 — extractEstatProduction（日本生产，回退 japan_production）
// ════════════════════════════════════════════════════════════
describe('GAP2 - extractEstatProduction (real data, fallback to japan_production)', () => {
  let items: ReturnType<typeof extractEstatProduction>

  beforeAll(() => {
    const rows = readTable('cattle_japan.db', 'japan_production')
    // 注意：不传入 japan_estat_production，模拟其在当前 DB 中不存在 → 触发回退
    items = extractEstatProduction({ japan_production: rows })

    report.gap2 = {
      rowsFed: rows.length,
      items: items.length,
      minProduction: items.length ? Math.min(...items.map((i) => i.production)) : 0,
      minSlaughter: items.length ? Math.min(...items.map((i) => i.slaughter)) : 0,
      dateFormatOk: items.every((i) => /^\d{4}-\d{2}(-\d{2})?$/.test(i.date)),
      sample: items.slice(0, 2)
    }
  })

  it('返回非空数组（证明回退到 japan_production 生效）', () => {
    expect(items.length).toBeGreaterThan(0)
  })

  it('每个 item 的 production > 0(吨) 且 slaughter > 0(头)，date 格式 YYYY-MM(DD)', () => {
    const dateRe = /^\d{4}-\d{2}(-\d{2})?$/
    for (const it of items) {
      expect(it.production).toBeGreaterThan(0)
      expect(it.slaughter).toBeGreaterThan(0)
      expect(dateRe.test(it.date)).toBe(true)
    }
  })
})

// ════════════════════════════════════════════════════════════
// GAP3 — extractTradeByDimension（六国贸易维度聚合）
// ════════════════════════════════════════════════════════════
const GAP3_COUNTRIES: { country: string; db: string }[] = [
  { country: 'mexico', db: 'cattle_mexico.db' },
  { country: 'paraguay', db: 'cattle_paraguay.db' },
  { country: 'korea', db: 'cattle_korea.db' },
  { country: 'japan', db: 'cattle_japan.db' },
  { country: 'south_africa', db: 'cattle_south_africa.db' }
]

describe.each(GAP3_COUNTRIES)(
  'GAP3 - extractTradeByDimension [%s] (real data)',
  ({ country, db }) => {
    const meta = PER_COUNTRY_TRADE_META[country as keyof typeof PER_COUNTRY_TRADE_META]!
    let series: ReturnType<typeof extractTradeByDimension>

    beforeAll(() => {
      const rows = readTable(db, meta.table)
      series = extractTradeByDimension(country as any, { [meta.table]: rows })

      const dims = series.map((s) => s.dimension)
      const destKey = (Object.keys(meta.dimensionColumns) as string[]).find(
        (d) => d === 'destination' || d === 'origin'
      )
      const partnerSeries = destKey ? series.find((s) => s.dimension === destKey) : undefined

      report[`gap3_${country}`] = {
        table: meta.table,
        currency: meta.currency,
        rowsFed: rows.length,
        dimensions: dims,
        expectedDimensions: Object.keys(meta.dimensionColumns),
        byValueSeriesCount: series.reduce((a, s) => a + s.byValue.length, 0),
        byVolumeSeriesCount: series.reduce((a, s) => a + s.byVolume.length, 0),
        // 抽样：partner（destination/origin）维度 top3 国家及其额合计（百万）
        topPartners: partnerSeries ? topNByValue(partnerSeries.byValue, 3) : []
      }
    })

    it('返回非空维度序列', () => {
      expect(series.length).toBeGreaterThan(0)
    })

    it('dimension 集合覆盖 meta 中配置的全部维度', () => {
      const dims = series.map((s) => s.dimension)
      const expected = Object.keys(meta.dimensionColumns)
      for (const d of expected) {
        expect(dims).toContain(d)
      }
    })

    it('每个维度的 byValue 与 byVolume 均非空', () => {
      for (const s of series) {
        expect(s.byValue.length).toBeGreaterThan(0)
        expect(s.byVolume.length).toBeGreaterThan(0)
      }
    })

    it('抽样：byValue 至少一条 series 的 value 合计 > 0', () => {
      const sums = series.flatMap((s) => s.byValue.map((ps) => sumValues(ps.data)))
      expect(Math.max(...sums)).toBeGreaterThan(0)
    })
  }
)

afterAll(() => {
  // 结构化输出抽样数据，供主理人报告使用
  console.warn('\n=== GAP EXTRACTOR SAMPLE REPORT ===')
  console.warn(JSON.stringify(report, null, 2))
  console.warn('=== END GAP EXTRACTOR SAMPLE REPORT ===\n')
})
