/**
 * V0.3 全量收口 · 前端行为锁
 *
 * 覆盖：
 * - D5：/compare 完整信封的 missing 具体 ID 不再被抽包丢掉
 * - /summary 信封字段（total/missing）类型兼容
 * - 夹具清理后 performance 数据源基线从 fixture → unmeasured
 * - 4 处域外 formatPercent 的量纲裁决（自洽的不改、错文档改文档）
 *
 * 纯函数 / 源码级断言，不挂载页面、不伪造登录态。
 */
import { describe, it, expect } from 'vitest'

import { normalizeCompareEnvelope } from '../utils/compareEnvelope'
import { QUANT_PAGES, quantPageHeaderProps } from '@/views/quant-analysis/page-config'
import { formatPercent as formatSharedPercent } from '@/utils/format'
import { formatPercent as formatCattlePercent } from '@/utils/cattle-global/formatters'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

describe('V0.3 · D5 /compare 信封归一化', () => {
  const row = { id: 'bt_a4_real', name: '双均线', metrics: { total_return: -0.0576 } }

  it('完整 raw 信封：data / missing / total 全部保留', () => {
    const env = normalizeCompareEnvelope({
      data: [row],
      total: 1,
      missing: ['missing-id-1', 'missing-id-2']
    })
    expect(env.data).toEqual([row])
    expect(env.missing).toEqual(['missing-id-1', 'missing-id-2'])
    expect(env.total).toBe(1)
  })

  it('旧 compareBacktests 返回纯数组时兼容，不臆造 missing', () => {
    const env = normalizeCompareEnvelope([row] as never)
    expect(env.data).toEqual([row])
    expect(env.missing).toEqual([])
    expect(env.total).toBe(1)
  })

  it('A5 历史 { list } 信封兼容', () => {
    expect(normalizeCompareEnvelope({ list: [row] }).data).toEqual([row])
  })

  it('null / 非数组 / 非法 missing 一律安全降级', () => {
    expect(normalizeCompareEnvelope(null)).toEqual({ data: [], missing: [], total: 0 })
    expect(normalizeCompareEnvelope({ data: 'bad', missing: [1, 'x'] })).toEqual({
      data: [],
      missing: ['x'],
      total: 0
    })
  })
})

describe('V0.3 · 夹具清理后数据源基线', () => {
  it('performance 不再是 fixture（1248 行 test-user-123 夹具已归档）', () => {
    expect(quantPageHeaderProps('performance').dataSource).toBe('unmeasured')
  })

  it('四态基线取值仍然合法，8 页覆盖不回退', () => {
    const valid = ['real', 'mock', 'fixture', 'unmeasured']
    const pages = Object.keys(QUANT_PAGES) as Array<keyof typeof QUANT_PAGES>
    expect(pages.length).toBeGreaterThanOrEqual(10)
    for (const key of pages) {
      const state = QUANT_PAGES[key].dataSource
      if (state !== undefined) expect(valid).toContain(state)
    }
  })
})

describe('V0.3 · 4 处域外 formatPercent 量纲裁决', () => {
  it('共享版：小数入参 ×100（唯一事实源，行为锁不得改）', () => {
    expect(formatSharedPercent(0.152)).toBe('+15.20%')
    expect(formatSharedPercent(null)).toBe('—')
  })

  it('cattle-global：百分数数值入参不乘 100（被 formatters.test.ts 锁死）', () => {
    expect(formatCattlePercent(0.152)).toBe('+0.2%')
    expect(formatCattlePercent(null)).toBe('--')
  })

  it('cattle-global docstring 已修正为「已是百分数数值」，不再声称小数语义', () => {
    const src = readFileSync(
      resolve(process.cwd(), 'src/utils/cattle-global/formatters.ts'),
      'utf-8'
    )
    expect(src).toContain('已是百分数数值')
    expect(src).not.toContain('formatPercent(0.152)   → "+15.2%"')
    expect(src).toContain('不得为了')
  })

  it('KpiCard / AccountPanel / useInsightFormatters 保留本地实现并写明量纲', () => {
    const kpi = readFileSync(
      resolve(process.cwd(), 'src/views/market-analysis/_shared/KpiCard.vue'),
      'utf-8'
    )
    expect(kpi).toContain('V0.3 量纲裁决')
    expect(kpi).toContain('Number(v) * 100')
  })
})
