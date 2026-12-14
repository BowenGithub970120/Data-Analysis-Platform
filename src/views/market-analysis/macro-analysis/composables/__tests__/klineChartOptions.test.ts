/**
 * klineChartOptions — buildKlineOption 轴映射回归测试
 *
 * 背景：上一轮因插入主图右轴（比值）导致副图 yAxisIndex 错位（图表重叠 Bug）。
 * 本测试将"grid / xAxis / yAxis / series 索引分配"固化为回归防线：
 *
 * 轴映射规则（勿随意改动）：
 * - 主图 grid=0，主图 xAxis index=0，主图左轴 yAxis index=0；
 * - 主图右轴（比值）yAxis index=1，3 条比值 series 的 yAxisIndex 固定为 1；
 * - 第 i 个副图 grid=i+1，xAxis index=i+1，yAxis index=i+2（即 series.yAxisIndex = gi+1）。
 *
 * 覆盖用例：
 * 1. subCount=0：grids=1、xAxes=1、yAxes=2、全部 series 轴引用 ∈ {0,1}；
 * 2. subCount=1（仅 rsi）：grids=2、xAxes=2、yAxes=3、RSI series (x=1, y=2)；
 * 3. subCount=4（rsi+macd+kdj+atr）：grids=5、xAxes=5、yAxes=6、每个副图 series (x=gi, y=gi+1)；
 * 4. 主图右轴 3 条比值 series yAxisIndex=1；
 * 5. items=[] → 返回 null。
 */
import { describe, it, expect } from 'vitest'
import { buildKlineOption } from '../klineChartOptions'
import type { KlineItem } from '../useBeefImportKline'
import type { IndicatorConfig } from '../useKlineIndicators'

// ── 测试数据工厂 ────────────────────────────────────────
function makeItem(overrides: Partial<KlineItem> = {}): KlineItem {
  return {
    date: '2026-01-01',
    high: 100,
    low: 90,
    median: 95,
    average: 94,
    sourceCount: 3,
    ...overrides
  }
}

/** 生成 n 条递增的 K 线数据（保证指标计算有足够样本） */
function makeItems(n: number): KlineItem[] {
  return Array.from({ length: n }, (_, i) =>
    makeItem({
      date: `2026-01-${String(i + 1).padStart(2, '0')}`,
      high: 100 + i,
      low: 90 + i,
      median: 95 + i,
      average: 94 + i
    })
  )
}

/** 全部副图指标关闭的默认 config */
function makeConfig(overrides: Partial<IndicatorConfig> = {}): IndicatorConfig {
  return {
    ma: { enabled: false, shortPeriod: 5, longPeriod: 20 },
    ema: { enabled: false, period: 12 },
    rsi: { enabled: false, period: 14 },
    boll: { enabled: false, period: 20, stdDev: 2 },
    atr: { enabled: false, period: 14 },
    macd: { enabled: false, fast: 12, slow: 26, signal: 9 },
    kdj: { enabled: false, n: 9, m1: 3, m2: 3 },
    ...overrides
  }
}

/** option 字段访问辅助（buildKlineOption 返回 Record<string, unknown>） */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyOption = any

/** series 轴引用归一化：未显式声明轴索引时 ECharts 默认 0 */
function axisRefs(s: Record<string, unknown>): { x: number; y: number } {
  return {
    x: (s.xAxisIndex as number | undefined) ?? 0,
    y: (s.yAxisIndex as number | undefined) ?? 0
  }
}

describe('buildKlineOption', () => {
  // ── 1. subCount=0（无副图） ──────────────────────────
  describe('subCount=0（全部副图指标关闭）', () => {
    const opt = buildKlineOption(makeItems(30), makeConfig()) as AnyOption

    it('grids=1、xAxes=1、yAxes=2（主图左轴 + 右轴）', () => {
      expect(opt).not.toBeNull()
      expect(opt.grid).toHaveLength(1)
      expect(opt.xAxis).toHaveLength(1)
      expect(opt.yAxis).toHaveLength(2)
    })

    it('主图左右轴都挂在 grid 0', () => {
      expect(opt.xAxis[0].gridIndex).toBe(0)
      expect(opt.yAxis[0].gridIndex).toBe(0)
      expect(opt.yAxis[1].gridIndex).toBe(0)
      expect(opt.yAxis[1].position).toBe('right')
    })

    it('全部 series 轴引用 ∈ {0,1} 且与 grid 一致', () => {
      const refs = opt.series.map((s: Record<string, unknown>) => axisRefs(s))
      for (const r of refs) {
        expect(r.x).toBeLessThanOrEqual(1)
        expect(r.y).toBeLessThanOrEqual(1)
        // x/y 轴都对应 grid 0
        expect(opt.xAxis[r.x].gridIndex).toBe(0)
        expect(opt.yAxis[r.y].gridIndex).toBe(0)
      }
      // 至少有主图基础 series（最低价/价格区间/中位数/平均数 + 3 条比值线）
      expect(opt.series.length).toBeGreaterThanOrEqual(7)
    })
  })

  // ── 2. subCount=1（仅 RSI） ──────────────────────────
  describe('subCount=1（仅 rsi）', () => {
    const opt = buildKlineOption(
      makeItems(30),
      makeConfig({ rsi: { enabled: true, period: 14 } })
    ) as AnyOption

    it('grids=2、xAxes=2、yAxes=3', () => {
      expect(opt).not.toBeNull()
      expect(opt.grid).toHaveLength(2)
      expect(opt.xAxis).toHaveLength(2)
      expect(opt.yAxis).toHaveLength(3)
    })

    it('RSI series 映射到 (x=1, y=2)，且与 grid 1 一致', () => {
      const rsiSeries = opt.series.find(
        (s: Record<string, unknown>) => typeof s.name === 'string' && s.name.startsWith('RSI')
      )
      expect(rsiSeries).toBeDefined()
      const { x, y } = axisRefs(rsiSeries)
      expect(x).toBe(1)
      expect(y).toBe(2)
      expect(opt.xAxis[x].gridIndex).toBe(1)
      expect(opt.yAxis[y].gridIndex).toBe(1)
      expect(opt.yAxis[y].name).toBe('RSI')
    })

    it('副图 xAxis 与 yAxis 均挂在 grid 1', () => {
      expect(opt.xAxis[1].gridIndex).toBe(1)
      expect(opt.yAxis[2].gridIndex).toBe(1)
    })
  })

  // ── 3. subCount=4（rsi+macd+kdj+atr） ────────────────
  describe('subCount=4（rsi+macd+kdj+atr）', () => {
    const opt = buildKlineOption(
      makeItems(30),
      makeConfig({
        rsi: { enabled: true, period: 14 },
        macd: { enabled: true, fast: 12, slow: 26, signal: 9 },
        kdj: { enabled: true, n: 9, m1: 3, m2: 3 },
        atr: { enabled: true, period: 14 }
      })
    ) as AnyOption

    it('grids=5、xAxes=5、yAxes=6', () => {
      expect(opt).not.toBeNull()
      expect(opt.grid).toHaveLength(5)
      expect(opt.xAxis).toHaveLength(5)
      expect(opt.yAxis).toHaveLength(6)
    })

    it('每个副图 series 映射为 (x=gi, y=gi+1)，且 y 轴落在对应 grid', () => {
      // 副图 series 的 (x, y) 组合应恰好为 {(1,2),(2,3),(3,4),(4,5)}
      const subRefs = opt.series
        .filter((s: Record<string, unknown>) => (s.xAxisIndex as number | undefined) !== undefined)
        .filter((s: Record<string, unknown>) => (s.xAxisIndex as number) >= 1)
        .map((s: Record<string, unknown>) => axisRefs(s))
      const pairs = new Set(subRefs.map((r: { x: number; y: number }) => `${r.x},${r.y}`))
      expect(pairs).toEqual(new Set(['1,2', '2,3', '3,4', '4,5']))

      // 每个副图 y 轴（index 2..5）必须挂在对应的 grid（1..4）
      for (let gi = 1; gi <= 4; gi++) {
        expect(opt.xAxis[gi].gridIndex).toBe(gi)
        expect(opt.yAxis[gi + 1].gridIndex).toBe(gi)
      }
    })

    it('RSI series 仍为 (x=1, y=2)', () => {
      const rsiSeries = opt.series.find(
        (s: Record<string, unknown>) => typeof s.name === 'string' && s.name.startsWith('RSI')
      )
      expect(rsiSeries).toBeDefined()
      const { x, y } = axisRefs(rsiSeries)
      expect(x).toBe(1)
      expect(y).toBe(2)
    })

    it('ATR series 为 (x=4, y=5)', () => {
      const atrSeries = opt.series.find(
        (s: Record<string, unknown>) => typeof s.name === 'string' && s.name.startsWith('ATR')
      )
      expect(atrSeries).toBeDefined()
      const { x, y } = axisRefs(atrSeries)
      expect(x).toBe(4)
      expect(y).toBe(5)
    })
  })

  // ── 4. 主图右轴 3 条比值 series ──────────────────────
  describe('主图右轴（比值）', () => {
    const opt = buildKlineOption(makeItems(30), makeConfig()) as AnyOption

    it('3 条比值 series 的 yAxisIndex 均为 1', () => {
      const names = ['高低价比', '高价/中位数', '中位数/低价']
      for (const n of names) {
        const s = opt.series.find((it: Record<string, unknown>) => it.name === n)
        expect(s).toBeDefined()
        expect(s.yAxisIndex).toBe(1)
        expect(opt.yAxis[1].gridIndex).toBe(0)
      }
    })

    it('右轴 yAxis[1] 为 position: right 的比值轴', () => {
      expect(opt.yAxis[1].name).toBe('比值')
      expect(opt.yAxis[1].position).toBe('right')
    })
  })

  // ── 5. 空数据 ────────────────────────────────────────
  describe('空数据', () => {
    it('items=[] 返回 null', () => {
      expect(buildKlineOption([], makeConfig())).toBeNull()
    })
  })

  // ── 6. 组合场景：主图叠加 MA 不影响副图轴映射 ─────────
  describe('主图叠加指标不影响轴映射', () => {
    const opt = buildKlineOption(
      makeItems(30),
      makeConfig({
        ma: { enabled: true, shortPeriod: 5, longPeriod: 20 },
        ema: { enabled: true, period: 12 },
        boll: { enabled: true, period: 20, stdDev: 2 },
        rsi: { enabled: true, period: 14 }
      })
    ) as AnyOption

    it('主图叠加 series 仍挂在 (x=0, y=0)', () => {
      const mainOverlay = opt.series.filter(
        (s: Record<string, unknown>) =>
          (s.xAxisIndex as number | undefined) === 0 && s.name !== '最低价' && s.name !== '价格区间'
      )
      // MA短/MA长/EMA12/BOLL三线 + 比值线(3条) 等均不进入副图
      for (const s of mainOverlay) {
        const { x, y } = axisRefs(s)
        expect(x).toBe(0)
        expect(y).toBeLessThanOrEqual(1)
      }
    })

    it('grids 数量仍只由副图指标决定（rsi → 2）', () => {
      expect(opt.grid).toHaveLength(2)
      expect(opt.xAxis).toHaveLength(2)
      expect(opt.yAxis).toHaveLength(3)
    })
  })

  // ── 7. 放大弹窗版式 ──────────────────────────────────
  describe('放大弹窗版式', () => {
    it('默认保持 10px 字号与 3%/4% 留白', () => {
      const opt = buildKlineOption(makeItems(30), makeConfig()) as AnyOption
      expect(opt.xAxis[0].axisLabel.fontSize).toBe(10)
      expect(opt.yAxis[0].axisLabel.fontSize).toBe(10)
      expect(opt.legend.textStyle.fontSize).toBe(10)
      expect(opt.grid[0].left).toBe('3%')
      expect(opt.grid[0].right).toBe('4%')
    })

    it('传入放大版式后字号变大、绘图区与滑块左右对称居中', () => {
      const opt = buildKlineOption(makeItems(30), makeConfig(), {
        fontSize: 14,
        gridSide: '6%'
      }) as AnyOption
      expect(opt.xAxis[0].axisLabel.fontSize).toBe(14)
      expect(opt.yAxis[0].axisLabel.fontSize).toBe(14)
      expect(opt.yAxis[0].nameTextStyle.fontSize).toBe(14)
      expect(opt.legend.textStyle.fontSize).toBe(14)
      expect(opt.legend.left).toBe('center')
      expect(opt.grid[0].left).toBe('6%')
      expect(opt.grid[0].right).toBe('6%')
      expect(opt.dataZoom[0].left).toBe('6%')
      expect(opt.dataZoom[0].right).toBe('6%')
      expect(opt.dataZoom[0].textStyle.fontSize).toBe(14)
    })
  })
})
