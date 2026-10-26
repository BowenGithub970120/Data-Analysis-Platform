/**
 * useFactorFormatters — IC / ICIR 分级与格式化单元测试
 *
 * 锁定 Q-P1.3 IC 分级收敛后的契约（getICClass / getICIRClass）：
 *   - 入参按绝对值判定（|IC| / |ICIR|），与因子语义一致；
 *   - 阈值：|IC| > 0.03 为强（绿），否则弱（黄）；|ICIR| > 0.5 为强，否则弱；
 *   - 不可用值（null / undefined / 非数值）→ ''（不渲染误导色）。
 */
import { describe, it, expect } from 'vitest'
import {
  getICClass,
  getICIRClass
} from '@/views/quant-analysis/factor/composables/core/useFactorFormatters'

describe('getICClass', () => {
  it('marks |ic| > 0.03 as strong (green)', () => {
    expect(getICClass(0.05)).toBe('text-green-500 font-bold')
    expect(getICClass(-0.05)).toBe('text-green-500 font-bold')
  })

  it('marks |ic| <= 0.03 as weak (yellow)', () => {
    expect(getICClass(0.03)).toBe('text-yellow-500')
    expect(getICClass(0.01)).toBe('text-yellow-500')
    expect(getICClass(-0.01)).toBe('text-yellow-500')
  })

  it('accepts string input and coerces', () => {
    expect(getICClass('0.05')).toBe('text-green-500 font-bold')
    expect(getICClass('0.02')).toBe('text-yellow-500')
  })

  it('returns "" for missing / non-numeric input (no misleading color)', () => {
    expect(getICClass(null)).toBe('')
    expect(getICClass(undefined)).toBe('')
    expect(getICClass('abc')).toBe('')
  })
})

describe('getICIRClass', () => {
  it('marks |icir| > 0.5 as strong (green)', () => {
    expect(getICIRClass(0.6)).toBe('text-green-500 font-bold')
    expect(getICIRClass(-0.8)).toBe('text-green-500 font-bold')
  })

  it('marks |icir| <= 0.5 as weak (yellow)', () => {
    expect(getICIRClass(0.5)).toBe('text-yellow-500')
    expect(getICIRClass(0.2)).toBe('text-yellow-500')
  })

  it('returns "" for missing / non-numeric input', () => {
    expect(getICIRClass(null)).toBe('')
    expect(getICIRClass(undefined)).toBe('')
    expect(getICIRClass(NaN)).toBe('')
  })
})
