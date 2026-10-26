/**
 * src/utils/format — 统一百分比格式化单元测试
 *
 * 锁定 Q-P1.3 收敛后的契约：
 *   1. 入参为「分数/小数」（0.15 = 15%），函数内部 ×100；
 *   2. 不可用值（null / undefined / NaN）→ '—'（诚实显示，不伪装为 0）；
 *   3. 正数显式带 '+' 号；
 *   4. decimals 可配（默认 2）。
 *
 * 该契约同时防止 audit 中 AccountPanel 误判（其 total_return_pct 已由后端 ×100，
 * 若此处误删 ×100 会退化成 1500%，测试会立即红）。
 */
import { describe, it, expect } from 'vitest'
import { formatPercent } from '@/utils/format'

describe('formatPercent（Q-P1.3 统一口径）', () => {
  // ── 不可用值诚实显示 ──
  it('returns "—" for null / undefined / NaN', () => {
    expect(formatPercent(null)).toBe('—')
    expect(formatPercent(undefined)).toBe('—')
    expect(formatPercent(NaN)).toBe('—')
  })

  // ── 分数 → 百分比，内部 ×100 ──
  it('multiplies a fraction by 100 and appends %', () => {
    expect(formatPercent(0.15)).toBe('+15.00%')
    expect(formatPercent(0.1234)).toBe('+12.34%')
    expect(formatPercent(1)).toBe('+100.00%')
  })

  // ── 正负号 ──
  it('keeps the sign, with explicit + for non-negative', () => {
    expect(formatPercent(-0.1234)).toBe('-12.34%')
    expect(formatPercent(0)).toBe('+0.00%')
  })

  // ── 小数位可配 ──
  it('honours the decimals argument', () => {
    expect(formatPercent(0.1234, 1)).toBe('+12.3%')
    expect(formatPercent(0.1234, 0)).toBe('+12%')
  })

  // ── 契约护栏：必须是分数语义（×100）──
  it('treats input as a fraction, never an already-scaled percent', () => {
    // 后端 backtest/performance 指标均为分数；若有人误改为「不 ×100」，此断言必红
    expect(formatPercent(15)).toBe('+1500.00%')
  })
})
