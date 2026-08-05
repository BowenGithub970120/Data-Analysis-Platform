/**
 * 数据周期 → x 轴 dataZoom 窗口机制测试
 *
 * 验证：
 *  1. computePeriodZoomPercent 正常映射 / 部分交集 / 完全覆盖 / 无交集回退
 *  2. 日期格式兼容：YYYY / YYYY-MM / YYYY-QN / YYYY-MM-DD
 *  3. 空数组 / 空 range 等边界
 *  4. createDataZoom 向后兼容（不传 range 时输出与旧版一致）
 *  5. createDataZoom 传 range 时使用周期窗口
 *  6. usePeriodZoom composable 读取 store 的 displayDateStart/End
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { computePeriodZoomPercent, createDataZoom } from '@/utils/cattle-global/echarts/common'

/** 生成连续年份数组（YYYY 格式） */
function years(start: number, end: number): string[] {
  const out: string[] = []
  for (let y = start; y <= end; y++) out.push(String(y))
  return out
}

// ═══════════════════════════════════════════════════════════════════════════════
// 1. computePeriodZoomPercent — 正常映射
// ═══════════════════════════════════════════════════════════════════════════════

describe('computePeriodZoomPercent — 正常映射', () => {
  it('2000-2020 数据，周期 2010-2015 → start=50, end=75', () => {
    const dates = years(2000, 2020) // 21 个点
    const result = computePeriodZoomPercent(dates, {
      start: '2010-01-01',
      end: '2015-12-31'
    })
    // startIdx=10, endIdx=15, len-1=20 → 50 / 75
    expect(result).toEqual({ start: 50, end: 75 })
  })

  it('2000-2020 数据，周期覆盖首尾 → start=0, end=100', () => {
    const dates = years(2000, 2020)
    const result = computePeriodZoomPercent(dates, {
      start: '2000-01-01',
      end: '2020-12-31'
    })
    expect(result).toEqual({ start: 0, end: 100 })
  })

  it('部分交集：数据 2010-2020，周期 2012-2018 → 20..80', () => {
    const dates = years(2010, 2020) // 11 个点
    const result = computePeriodZoomPercent(dates, {
      start: '2012-01-01',
      end: '2018-06-01'
    })
    // startIdx=2（2012）, endIdx=8（2018）, len-1=10 → 20 / 80
    expect(result).toEqual({ start: 20, end: 80 })
  })

  it('周期从数据中间开始（start 落在两年之间）→ 取第一个 >= start 的索引', () => {
    const dates = years(2000, 2010) // 11 个点
    const result = computePeriodZoomPercent(dates, {
      start: '2005-06-01', // 落在 2005 与 2006 之间 → startIdx=6（2006）
      end: '2010-12-31'
    })
    // startIdx=6, endIdx=10, len-1=10 → 60 / 100
    expect(result).toEqual({ start: 60, end: 100 })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 2. computePeriodZoomPercent — 无交集回退
// ═══════════════════════════════════════════════════════════════════════════════

describe('computePeriodZoomPercent — 无交集回退', () => {
  it('周期完全在数据之前 → null', () => {
    const dates = years(2010, 2020)
    const result = computePeriodZoomPercent(dates, {
      start: '1990-01-01',
      end: '2000-12-31'
    })
    expect(result).toBeNull()
  })

  it('周期完全在数据之后 → null', () => {
    const dates = years(2010, 2020)
    const result = computePeriodZoomPercent(dates, {
      start: '2021-01-01',
      end: '2030-12-31'
    })
    expect(result).toBeNull()
  })

  it('周期落在两个数据点之间的空隙 → null', () => {
    const dates = years(2010, 2020)
    // 数据为每年 01-01；周期 2013-06 ~ 2013-12 之间无数据点
    const result = computePeriodZoomPercent(dates, {
      start: '2013-06-01',
      end: '2013-12-31'
    })
    expect(result).toBeNull()
  })

  it('range 为 null → null', () => {
    const dates = years(2010, 2020)
    expect(computePeriodZoomPercent(dates, null)).toBeNull()
  })

  it('range 为 undefined → null', () => {
    const dates = years(2010, 2020)
    expect(computePeriodZoomPercent(dates)).toBeNull()
  })

  it('range 缺 start 或 end → null', () => {
    const dates = years(2010, 2020)
    expect(computePeriodZoomPercent(dates, { start: '', end: '2020-12-31' })).toBeNull()
    expect(computePeriodZoomPercent(dates, { start: '2010-01-01', end: '' })).toBeNull()
  })

  it('range start 晚于 end → null', () => {
    const dates = years(2010, 2020)
    expect(computePeriodZoomPercent(dates, { start: '2020-01-01', end: '2010-12-31' })).toBeNull()
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 3. computePeriodZoomPercent — 边界输入
// ═══════════════════════════════════════════════════════════════════════════════

describe('computePeriodZoomPercent — 边界输入', () => {
  it('空数组 → null', () => {
    expect(computePeriodZoomPercent([], { start: '2010-01-01', end: '2020-12-31' })).toBeNull()
  })

  it('单点数据且落在周期内 → {0, 100}', () => {
    const result = computePeriodZoomPercent(['2015'], {
      start: '2015-01-01',
      end: '2015-12-31'
    })
    expect(result).toEqual({ start: 0, end: 100 })
  })

  it('单点数据且不在周期内 → null', () => {
    const result = computePeriodZoomPercent(['2015'], {
      start: '2020-01-01',
      end: '2020-12-31'
    })
    expect(result).toBeNull()
  })

  it('全部无法解析的日期 → null', () => {
    const result = computePeriodZoomPercent(['abc', 'def'], {
      start: '2010-01-01',
      end: '2020-12-31'
    })
    expect(result).toBeNull()
  })

  it('包含无法解析项时忽略该项，其余正常映射', () => {
    const dates = ['2000', 'bad-date', '2010', '2020']
    const result = computePeriodZoomPercent(dates, {
      start: '2010-01-01',
      end: '2020-12-31'
    })
    // 有效项：2000(idx0) / 2010(idx2) / 2020(idx3)
    // startIdx=2, endIdx=3, len-1=3 → 67 / 100
    expect(result).toEqual({ start: 67, end: 100 })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 4. computePeriodZoomPercent — 日期格式兼容
// ═══════════════════════════════════════════════════════════════════════════════

describe('computePeriodZoomPercent — 日期格式兼容', () => {
  it('YYYY 格式数据 + YYYY-MM-DD 周期', () => {
    const dates = years(2000, 2010)
    const result = computePeriodZoomPercent(dates, {
      start: '2005-01-01',
      end: '2007-12-31'
    })
    // startIdx=5, endIdx=7, len-1=10 → 50 / 70
    expect(result).toEqual({ start: 50, end: 70 })
  })

  it('YYYY-MM 格式数据 + YYYY-MM 周期', () => {
    const dates = ['2010-01', '2010-02', '2010-03', '2010-04', '2010-05', '2010-06']
    const result = computePeriodZoomPercent(dates, {
      start: '2010-02',
      end: '2010-05'
    })
    // startIdx=1, endIdx=4, len-1=5 → 20 / 80
    expect(result).toEqual({ start: 20, end: 80 })
  })

  it('YYYY-QN 格式数据（禁 new Date("2020-Q1")，parseDateValue 兼容）', () => {
    const dates = ['2018-Q1', '2018-Q2', '2018-Q3', '2018-Q4', '2019-Q1', '2019-Q2', '2019-Q3']
    const result = computePeriodZoomPercent(dates, {
      start: '2018-Q3',
      end: '2019-Q2'
    })
    // 季度末月：Q1→03, Q2→06, Q3→09, Q4→12
    // startIdx=2（2018-Q3）, endIdx=5（2019-Q2）, len-1=6 → 33 / 83
    expect(result).toEqual({ start: 33, end: 83 })
  })

  it('YYYY-MM-DD 数据 + YYYY-MM-DD 周期', () => {
    const dates = [
      '2015-01-01',
      '2015-02-01',
      '2015-03-01',
      '2015-04-01',
      '2015-05-01',
      '2015-06-01'
    ]
    const result = computePeriodZoomPercent(dates, {
      start: '2015-02-01',
      end: '2015-05-01'
    })
    // startIdx=1, endIdx=4, len-1=5 → 20 / 80
    expect(result).toEqual({ start: 20, end: 80 })
  })

  it('YYYY-MM-DD 周期与 YYYY-QN 数据混用（parseDateValue 统一解析）', () => {
    const dates = ['2019-Q1', '2019-Q2', '2019-Q3', '2019-Q4', '2020-Q1']
    const result = computePeriodZoomPercent(dates, {
      start: '2019-07-01', // 2019-Q3 末月 2019-09 之后 → startIdx=2
      end: '2020-03-31' // 2020-Q1 末月 2020-03 → endIdx=4
    })
    // startIdx=2, endIdx=4, len-1=4 → 50 / 100
    expect(result).toEqual({ start: 50, end: 100 })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 5. createDataZoom — 向后兼容 + 周期窗口
// ═══════════════════════════════════════════════════════════════════════════════

describe('createDataZoom — 向后兼容', () => {
  it('不传 range 时输出与旧版一致（最近 10 年窗口）', () => {
    const dates = years(2000, 2025) // 26 个点，2025-01-01 为最大
    const result = createDataZoom(dates)
    // 旧逻辑：maxDate=2025-01-01, tenYearsAgo≈2015-01-01T12:00Z
    // startIdx=16（2016）, startPercent=round(16/25*100)=64
    expect(result).toEqual([
      { type: 'slider', start: 64, end: 100, bottom: 30, height: 16 },
      { type: 'inside', start: 64, end: 100 }
    ])
  })

  it('不传 range 且空数组时输出全窗（旧版行为）', () => {
    expect(createDataZoom([])).toEqual([
      { type: 'slider', start: 0, end: 100, bottom: 30, height: 16 },
      { type: 'inside', start: 0, end: 100 }
    ])
  })

  it('不传 range 且全部无法解析时输出全窗（旧版行为）', () => {
    expect(createDataZoom(['abc', 'def'])).toEqual([
      { type: 'slider', start: 0, end: 100, bottom: 30, height: 16 },
      { type: 'inside', start: 0, end: 100 }
    ])
  })

  it('传 range 且有交集时使用周期窗口', () => {
    const dates = years(2000, 2020)
    const result = createDataZoom(dates, { start: '2010-01-01', end: '2015-12-31' })
    expect(result).toEqual([
      { type: 'slider', start: 50, end: 75, bottom: 30, height: 16 },
      { type: 'inside', start: 50, end: 75 }
    ])
  })

  it('传 range 但无交集时回退最近 10 年（行为与旧版一致）', () => {
    const dates = years(2000, 2025)
    const result = createDataZoom(dates, { start: '1990-01-01', end: '1999-12-31' })
    // 无交集 → 回退：与不传 range 完全一致
    expect(result).toEqual(createDataZoom(dates))
  })

  it('传 range 为 null 时行为与不传一致', () => {
    const dates = years(2000, 2025)
    expect(createDataZoom(dates, null)).toEqual(createDataZoom(dates))
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 6. usePeriodZoom composable — store 集成
// ═══════════════════════════════════════════════════════════════════════════════

describe('usePeriodZoom — store 集成', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('store 无日期时返回 null', async () => {
    const { usePeriodZoom } =
      await import('@/views/market-analysis/cattle-global/composables/use-period-zoom')
    const { periodRange } = usePeriodZoom()
    expect(periodRange.value).toBeNull()
  })

  it('store 有日期时返回 {start, end}', async () => {
    const { useCattleGlobalStore } = await import('@/store/modules/cattle-global')
    const store = useCattleGlobalStore()
    store.displayDateStart = '2024-01-01'
    store.displayDateEnd = '2024-12-31'

    const { usePeriodZoom } =
      await import('@/views/market-analysis/cattle-global/composables/use-period-zoom')
    const { periodRange } = usePeriodZoom()
    expect(periodRange.value).toEqual({ start: '2024-01-01', end: '2024-12-31' })
  })

  it('store 日期变化时 periodRange 响应式更新', async () => {
    const { useCattleGlobalStore } = await import('@/store/modules/cattle-global')
    const store = useCattleGlobalStore()
    store.displayDateStart = '2024-01-01'
    store.displayDateEnd = '2024-06-30'

    const { usePeriodZoom } =
      await import('@/views/market-analysis/cattle-global/composables/use-period-zoom')
    const { periodRange } = usePeriodZoom()
    expect(periodRange.value).toEqual({ start: '2024-01-01', end: '2024-06-30' })

    store.displayDateStart = '2023-01-01'
    store.displayDateEnd = '2023-12-31'
    expect(periodRange.value).toEqual({ start: '2023-01-01', end: '2023-12-31' })
  })

  it('任一日期为空时返回 null', async () => {
    const { useCattleGlobalStore } = await import('@/store/modules/cattle-global')
    const store = useCattleGlobalStore()
    store.displayDateStart = '2024-01-01'
    store.displayDateEnd = null

    const { usePeriodZoom } =
      await import('@/views/market-analysis/cattle-global/composables/use-period-zoom')
    const { periodRange } = usePeriodZoom()
    expect(periodRange.value).toBeNull()
  })
})
