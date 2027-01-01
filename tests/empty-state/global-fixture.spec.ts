/**
 * 6 国 fixture 完整性
 * 验证 EMPTY_STATE_VARIANTS 4 类 variant 都存在且文案非空
 */
import { describe, it, expect } from 'vitest'
import {
  EMPTY_STATE_VARIANTS,
  type EmptyStateVariant
} from '@views/market-analysis/cattle-global/components/empty/empty-state-variants'

describe('Empty state variant fixture', () => {
  const variants: EmptyStateVariant[] = [
    'db-missing',
    'source-uncovered',
    'insufficient-data',
    'cross-source'
  ]
  for (const v of variants) {
    it(`variant ${v} has non-empty title & description`, () => {
      expect(EMPTY_STATE_VARIANTS[v]).toBeDefined()
      expect(EMPTY_STATE_VARIANTS[v].title.length).toBeGreaterThan(0)
      expect(EMPTY_STATE_VARIANTS[v].description.length).toBeGreaterThan(0)
    })
  }

  it('PRD §6.3 mapping: db-missing maps to 指标待补 / 数据采集未完成 (前缀匹配)', () => {
    expect(EMPTY_STATE_VARIANTS['db-missing'].title).toBe('指标待补')
    expect(EMPTY_STATE_VARIANTS['db-missing'].description).toMatch(/数据采集未完成/)
  })
})
