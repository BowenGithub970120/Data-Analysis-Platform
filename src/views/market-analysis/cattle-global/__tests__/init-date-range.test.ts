/**
 * initDateRange 逻辑单元测试
 *
 * 验证 src/views/market-analysis/cattle-global/index.vue 中
 * initDateRange() 的核心日期恢复逻辑。
 *
 * Bug 背景：localStorage 恢复的 displayDateEnd 可能为过期值（如 "2026-07-03"），
 * 修复后 initDateRange 会比较 restoredEnd 与 currentMonthEndFull，
 * 如果 restoredEnd 早于当前月末，则自动更新为当前月末。
 *
 * 由于 initDateRange 是 Vue SFC 内部函数无法直接导入，这里提取纯逻辑进行测试。
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import dayjs from 'dayjs'

// ── 提取纯逻辑函数（与 index.vue 第 126-146 行逻辑一致） ──

interface InitDateRangeParams {
  /** store 中恢复的 displayDateStart (YYYY-MM-DD) */
  restoredStart: string | null
  /** store 中恢复的 displayDateEnd (YYYY-MM-DD) */
  restoredEnd: string | null
}

interface InitDateRangeResult {
  /** 更新后的 displayDateEnd */
  displayDateEnd: string
  /** 更新后的 displayDateStart */
  displayDateStart: string
  /** 计算后的 dateRange [YYYY-MM, YYYY-MM] */
  dateRange: [string, string]
}

const DEFAULT_START = dayjs().subtract(5, 'year').startOf('month').format('YYYY-MM')
const DEFAULT_END = dayjs().endOf('month').format('YYYY-MM')

/**
 * initDateRange 纯逻辑版本
 *
 * 与 index.vue 第 126-146 行逻辑完全一致。
 */
function initDateRangePure(params: InitDateRangeParams): InitDateRangeResult {
  const { restoredStart, restoredEnd } = params

  const currentMonthEnd = dayjs().endOf('month').format('YYYY-MM-DD')
  const currentMonthEndFull = dayjs(currentMonthEnd).endOf('month').format('YYYY-MM-DD')

  let finalEnd: string
  let finalStart: string
  let dateRange: [string, string]

  if (restoredStart && restoredEnd) {
    // 如果 localStorage 恢复的 displayDateEnd 早于当前月末，自动刷新为当前月末
    if (restoredEnd < currentMonthEndFull) {
      finalEnd = currentMonthEndFull
    } else {
      finalEnd = restoredEnd
    }
    finalStart = restoredStart
    dateRange = [dayjs(finalStart).format('YYYY-MM'), dayjs(finalEnd).format('YYYY-MM')]
  } else {
    dateRange = [DEFAULT_START, DEFAULT_END]
    finalStart = dayjs(DEFAULT_START).startOf('month').format('YYYY-MM-DD')
    finalEnd = currentMonthEndFull
  }

  return { displayDateEnd: finalEnd, displayDateStart: finalStart, dateRange }
}

// ── 测试 ────────────────────────────────────────────────────────────────────────

describe('initDateRange (pure logic)', () => {
  let _realNow: typeof dayjs

  beforeEach(() => {
    // 固定"当前时间"为 2026-07-20，使 currentMonthEnd = 2026-07-31
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-07-20T12:00:00Z'))
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  // ── 场景 1: restoredEnd < currentMonthEndFull ──

  describe('restoredEnd < currentMonthEndFull（过期缓存）', () => {
    it('应自动更新 displayDateEnd 为当前月末 2026-07-31', () => {
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: '2026-07-03' // 过期值，早于当前月末 2026-07-31
      })

      expect(result.displayDateEnd).toBe('2026-07-31')
    })

    it('应保留 displayDateStart 不变', () => {
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: '2026-07-03'
      })

      expect(result.displayDateStart).toBe('2021-01-01')
    })

    it('dateRange 的 end 应使用当前月末的 YYYY-MM 格式', () => {
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: '2026-07-03'
      })

      expect(result.dateRange).toEqual(['2021-01', '2026-07'])
    })

    it('跨月过期：restoredEnd 为上月月末也应更新', () => {
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: '2026-06-30' // 上月月末，仍早于当前月末
      })

      expect(result.displayDateEnd).toBe('2026-07-31')
    })

    it('跨年过期：restoredEnd 为去年也应更新', () => {
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: '2025-12-31'
      })

      expect(result.displayDateEnd).toBe('2026-07-31')
    })
  })

  // ── 场景 2: restoredEnd >= currentMonthEndFull ──

  describe('restoredEnd >= currentMonthEndFull（新鲜缓存）', () => {
    it('restoredEnd 等于当前月末时，保留原值不更新', () => {
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: '2026-07-31' // 等于当前月末
      })

      expect(result.displayDateEnd).toBe('2026-07-31')
      expect(result.displayDateStart).toBe('2021-01-01')
    })

    it('restoredEnd 大于当前月末时，保留原值（用户手动选择了更远的日期）', () => {
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: '2026-08-31' // 大于当前月末（例如用户选了未来月份）
      })

      expect(result.displayDateEnd).toBe('2026-08-31')
    })

    it('restoredEnd 远大于当前月末时，保留原值', () => {
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: '2027-12-31'
      })

      expect(result.displayDateEnd).toBe('2027-12-31')
    })
  })

  // ── 场景 3: 无 localStorage 数据 ──

  describe('无 localStorage 数据（首次访问）', () => {
    it('restoredStart 为 null 时，使用默认日期范围', () => {
      const result = initDateRangePure({
        restoredStart: null,
        restoredEnd: '2026-07-03'
      })

      expect(result.dateRange[0]).toBe(DEFAULT_START)
      expect(result.dateRange[1]).toBe(DEFAULT_END)
      expect(result.displayDateEnd).toBe('2026-07-31')
    })

    it('restoredEnd 为 null 时，使用默认日期范围', () => {
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: null
      })

      expect(result.dateRange[0]).toBe(DEFAULT_START)
      expect(result.dateRange[1]).toBe(DEFAULT_END)
      expect(result.displayDateEnd).toBe('2026-07-31')
    })

    it('两者都为 null 时，使用默认日期范围', () => {
      const result = initDateRangePure({
        restoredStart: null,
        restoredEnd: null
      })

      expect(result.dateRange[0]).toBe(DEFAULT_START)
      expect(result.dateRange[1]).toBe(DEFAULT_END)
      expect(result.displayDateStart).toBe(
        dayjs(DEFAULT_START).startOf('month').format('YYYY-MM-DD')
      )
      expect(result.displayDateEnd).toBe('2026-07-31')
    })
  })

  // ── 场景 4: 字符串比较边界 ──

  describe('字符串比较边界', () => {
    it('YYYY-MM-DD 格式字符串比较对同月不同日正确', () => {
      // "2026-07-03" < "2026-07-31" 为 true（字符串逐字符比较）
      expect('2026-07-03' < '2026-07-31').toBe(true)
      expect('2026-07-31' < '2026-07-31').toBe(false)
      expect('2026-08-01' < '2026-07-31').toBe(false)
    })

    it('跨月字符串比较正确', () => {
      expect('2026-06-30' < '2026-07-31').toBe(true)
      expect('2026-07-01' < '2026-07-31').toBe(true)
      expect('2026-08-01' < '2026-07-31').toBe(false)
    })

    it('跨年字符串比较正确', () => {
      expect('2025-12-31' < '2026-07-31').toBe(true)
      expect('2027-01-01' < '2026-07-31').toBe(false)
    })
  })

  // ── 场景 5: 月末边界 ──

  describe('月末边界', () => {
    it('restoredEnd 为当月倒数第二天也应更新', () => {
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: '2026-07-30' // 早于 07-31
      })

      expect(result.displayDateEnd).toBe('2026-07-31')
    })

    it('restoredEnd 为当月第一天也应更新', () => {
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: '2026-07-01'
      })

      expect(result.displayDateEnd).toBe('2026-07-31')
    })
  })

  // ── 场景 6: 不同月份天数 ──

  describe('不同月份天数', () => {
    it('2 月月末（非闰年）', () => {
      vi.setSystemTime(new Date('2026-02-15T12:00:00Z'))
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: '2026-02-20' // 早于 02-28
      })

      expect(result.displayDateEnd).toBe('2026-02-28')
    })

    it('2 月月末（闰年）', () => {
      vi.setSystemTime(new Date('2028-02-15T12:00:00Z'))
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: '2028-02-25'
      })

      // dayjs 正确处理闰年，endOf('month') 返回 02-29
      expect(result.displayDateEnd).toBe('2028-02-29')
    })

    it('30 天月份月末', () => {
      vi.setSystemTime(new Date('2026-04-15T12:00:00Z'))
      const result = initDateRangePure({
        restoredStart: '2021-01-01',
        restoredEnd: '2026-04-20'
      })

      expect(result.displayDateEnd).toBe('2026-04-30')
    })
  })
})
