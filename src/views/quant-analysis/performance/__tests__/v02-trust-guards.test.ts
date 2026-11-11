/**
 * V0.2 可信护栏行为锁
 * - AC-10：8 个 0 行页面必须声明数据源可信态
 * - D4 / Q-P0.8：不可用值显示 '—'，不伪装成 0
 * - D-A4-02：mock 与未知来源不得兜底显示成 akshare
 * - 运行时覆盖：无结果时不得把「配置基线」当作当前数据可信
 */
import { describe, expect, it } from 'vitest'
import { formatPercent, formatRatio } from '@/utils/format'
import { QUANT_PAGES, quantPageHeaderProps } from '@/views/quant-analysis/page-config'
import {
  normalizeDataSourceLabel,
  resolveDataSourceState
} from '@/views/quant-analysis/backtest-hub/composables/dataSourceLabel'

const TRUST_PAGES = [
  'factor',
  'regime',
  'backtest',
  'workflow',
  'experiment',
  'performance',
  'trading',
  'monitor'
] as const

const VALID_STATES = ['real', 'mock', 'fixture', 'unmeasured']

describe('V0.2 · 数据源显式标注覆盖 8 个 0 行页面', () => {
  it.each(TRUST_PAGES)('%s 声明了合法的可信态', (key) => {
    expect(VALID_STATES).toContain(QUANT_PAGES[key].dataSource)
  })

  it('quantPageHeaderProps 把 dataSource 透传给 PageHeader', () => {
    expect(quantPageHeaderProps('backtest').dataSource).toBe('real')
    // V0.3：1248 行夹具清理后基线改为 unmeasured
    expect(quantPageHeaderProps('performance').dataSource).toBe('unmeasured')
    expect(quantPageHeaderProps('factor').dataSource).toBe('unmeasured')
  })

  it('非 0 行页面不做误导性标注', () => {
    expect(quantPageHeaderProps('strategy').dataSource).toBeUndefined()
  })
})

describe('V0.2 · 失败显式态 None ≠ 0', () => {
  it('formatRatio 对 null / undefined / NaN 返回 —', () => {
    expect(formatRatio(null)).toBe('—')
    expect(formatRatio(undefined)).toBe('—')
    expect(formatRatio(Number.NaN)).toBe('—')
  })

  it('formatRatio 不乘 100，保留两位小数', () => {
    expect(formatRatio(1.2345)).toBe('1.23')
    expect(formatRatio(-2)).toBe('-2.00')
  })

  it('formatPercent 保持既有口径（小数 ×100 / 空值 —）', () => {
    expect(formatPercent(0.1234)).toBe('+12.34%')
    expect(formatPercent(null)).toBe('—')
  })
})

describe('V0.2 · mock 与未知来源不得伪装成 akshare', () => {
  it('mock 显式显示模拟数据', () => {
    expect(normalizeDataSourceLabel('mock')).toContain('模拟数据')
    expect(normalizeDataSourceLabel('MOCK')).toContain('模拟数据')
  })

  it('未知 / 缺失来源不再兜底为 akshare', () => {
    expect(normalizeDataSourceLabel('some_new_source')).not.toContain('akshare')
    expect(normalizeDataSourceLabel(null)).toBe('来源未标注')
  })

  it('已知真实来源保持原标签', () => {
    expect(normalizeDataSourceLabel('csv')).toBe('CSV')
    expect(normalizeDataSourceLabel('xtquant')).toBe('xtquant')
    expect(normalizeDataSourceLabel('akshare')).toBe('akshare')
  })
})

describe('V0.2 · 页头可信态按运行时结果覆盖', () => {
  it('无结果 → 未测量；有 mock 结果 → 模拟数据；有真实来源 → 真实数据', () => {
    expect(resolveDataSourceState('csv', false)).toBe('unmeasured')
    expect(resolveDataSourceState('mock', true)).toBe('mock')
    expect(resolveDataSourceState('fixture', true)).toBe('fixture')
    expect(resolveDataSourceState('csv', true)).toBe('real')
    expect(resolveDataSourceState('', true)).toBe('unmeasured')
  })
})
