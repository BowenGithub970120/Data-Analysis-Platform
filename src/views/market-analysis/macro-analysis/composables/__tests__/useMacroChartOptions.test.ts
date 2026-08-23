/**
 * useMacroChartOptions — CPI预测图表图例控制 + 虚线连线单元测试
 *
 * 验证：
 * 1. LINKED_GROUPS 中已删除食品CPI/非食品CPI联动规则
 * 2. foodForecasts / nonfoodForecasts 虚线从 bridgeIdx 开始
 * 3. foodActuals / nonfoodActuals 实线仍覆盖到 bridgeIdx
 * 4. 桥接点同时出现在实线和虚线中
 * 5. 食品子项联动规则未受影响
 * 6. 类型检查无新错误（由 vue-tsc 覆盖）
 */
import { describe, it, expect, vi } from 'vitest'
import { ref } from 'vue'
import { useMacroChartOptions } from '../useMacroChartOptions'
import type { ForecastPoint, SubItemForecastPoint } from '@/api/market/macro-analysis'

// ── 测试数据工厂 ────────────────────────────────────────
function makePoint(overrides: Partial<ForecastPoint> = {}): ForecastPoint {
  return {
    date: '2024-01',
    actual: null,
    fitted: null,
    forecast: null,
    lower: null,
    upper: null,
    food_ring: null,
    nonfood_ring: null,
    actual_direction: null,
    pred_direction: null,
    direction_correct: null,
    ...overrides
  }
}

function makeSubItem(
  date: string,
  sub_item: string,
  overrides: Partial<Omit<SubItemForecastPoint, 'date' | 'sub_item'>> = {}
): SubItemForecastPoint {
  return {
    date,
    sub_item,
    actual: null,
    fitted: null,
    forecast: null,
    ...overrides
  }
}

// ── 辅助：提取 series 数据 ──────────────────────────────
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function findSeries(option: any, name: string) {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  return option.series?.find((s: any) => s.name === name)
}

describe('useMacroChartOptions', () => {
  // ── 1. LINKED_GROUPS: 食品/非食品CPI联动已删除 ────────
  describe('LINKED_GROUPS (legend linking)', () => {
    it('不包含食品CPI相关联动规则', () => {
      const { subItemLegendLink } = useMacroChartOptions(
        ref<ForecastPoint[]>([]),
        ref<SubItemForecastPoint[]>([])
      )

      // subItemLegendLink 内部闭包了 LINKED_GROUPS
      // 用空 name 测试：不匹配任何联动组时直接返回
      const chart = { setOption: vi.fn() }
      const result = subItemLegendLink({ name: '食品CPI', selected: { 食品CPI: false } }, chart)
      // 应该返回 undefined（不处理）
      expect(result).toBeUndefined()
      expect(chart.setOption).not.toHaveBeenCalled()
    })

    it('不包含非食品CPI相关联动规则', () => {
      const { subItemLegendLink } = useMacroChartOptions(
        ref<ForecastPoint[]>([]),
        ref<SubItemForecastPoint[]>([])
      )

      const chart = { setOption: vi.fn() }
      const result = subItemLegendLink({ name: '非食品CPI', selected: { 非食品CPI: false } }, chart)
      expect(result).toBeUndefined()
      expect(chart.setOption).not.toHaveBeenCalled()
    })

    it('不包含食品CPI预测联动规则', () => {
      const { subItemLegendLink } = useMacroChartOptions(
        ref<ForecastPoint[]>([]),
        ref<SubItemForecastPoint[]>([])
      )

      const chart = { setOption: vi.fn() }
      const result = subItemLegendLink(
        { name: '食品CPI预测', selected: { 食品CPI预测: false } },
        chart
      )
      expect(result).toBeUndefined()
      expect(chart.setOption).not.toHaveBeenCalled()
    })

    it('不包含非食品CPI预测联动规则', () => {
      const { subItemLegendLink } = useMacroChartOptions(
        ref<ForecastPoint[]>([]),
        ref<SubItemForecastPoint[]>([])
      )

      const chart = { setOption: vi.fn() }
      const result = subItemLegendLink(
        { name: '非食品CPI预测', selected: { 非食品CPI预测: false } },
        chart
      )
      expect(result).toBeUndefined()
      expect(chart.setOption).not.toHaveBeenCalled()
    })

    it('食品子项联动规则仍然有效（以食用油为例）', () => {
      const { subItemLegendLink } = useMacroChartOptions(
        ref<ForecastPoint[]>([]),
        ref<SubItemForecastPoint[]>([])
      )

      const chart = { setOption: vi.fn() }
      subItemLegendLink({ name: '食用油', selected: { 食用油: true } }, chart)
      expect(chart.setOption).toHaveBeenCalledWith({
        legend: {
          selected: {
            食用油拟合: true,
            食用油预测: true
          }
        }
      })
    })

    it('所有6个食品子项联动规则都存在', () => {
      const { subItemLegendLink } = useMacroChartOptions(
        ref<ForecastPoint[]>([]),
        ref<SubItemForecastPoint[]>([])
      )

      const subItems = ['食用油', '畜肉', '蛋类', '鲜菜', '鲜果', '水产品']
      for (const item of subItems) {
        const chart = { setOption: vi.fn() }
        subItemLegendLink({ name: item, selected: { [item]: false } }, chart)
        expect(chart.setOption).toHaveBeenCalledWith({
          legend: {
            selected: {
              [item + '拟合']: false,
              [item + '预测']: false
            }
          }
        })
      }
    })

    it('食品子项拟合系列联动规则有效', () => {
      const { subItemLegendLink } = useMacroChartOptions(
        ref<ForecastPoint[]>([]),
        ref<SubItemForecastPoint[]>([])
      )

      const chart = { setOption: vi.fn() }
      subItemLegendLink({ name: '畜肉拟合', selected: { 畜肉拟合: true } }, chart)
      expect(chart.setOption).toHaveBeenCalledWith({
        legend: {
          selected: {
            畜肉: true,
            畜肉预测: true
          }
        }
      })
    })

    it('食品子项预测系列联动规则有效', () => {
      const { subItemLegendLink } = useMacroChartOptions(
        ref<ForecastPoint[]>([]),
        ref<SubItemForecastPoint[]>([])
      )

      const chart = { setOption: vi.fn() }
      subItemLegendLink({ name: '鲜菜预测', selected: { 鲜菜预测: false } }, chart)
      expect(chart.setOption).toHaveBeenCalledWith({
        legend: {
          selected: {
            鲜菜: false,
            鲜菜拟合: false
          }
        }
      })
    })
  })

  // ── 2. 虚线从 bridgeIdx 开始（而非 forecastStartIdx） ──
  describe('虚线连线起点：foodForecasts / nonfoodForecasts', () => {
    it('foodForecasts 虚线从 bridgeIdx 开始（含桥接点）', () => {
      // 构造：前3个为历史（含 fitted），第4个为桥接点，第5个起有 forecast
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', food_ring: 2.1 }),
        makePoint({ date: '2024-02', food_ring: 2.3 }),
        makePoint({ date: '2024-03', food_ring: 2.5 }), // bridgeIdx = 2
        makePoint({ date: '2024-04', food_ring: 2.7, forecast: 2.7, lower: 2.5, upper: 2.9 }), // forecastStartIdx = 3
        makePoint({ date: '2024-05', food_ring: 2.9, forecast: 2.9, lower: 2.7, upper: 3.1 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      const foodFcst = findSeries(chartOption.value, '食品CPI预测')
      expect(foodFcst).toBeDefined()

      // bridgeIdx = 2, 所以 i>=2 的位置应该有值
      // idx 0 (2024-01): null (i=0 < bridgeIdx=2)
      // idx 1 (2024-02): null
      // idx 2 (2024-03): 2.5 (桥接点，含在虚线中)
      // idx 3 (2024-04): 2.7
      // idx 4 (2024-05): 2.9
      expect(foodFcst.data[0]).toBeNull()
      expect(foodFcst.data[1]).toBeNull()
      expect(foodFcst.data[2]).toBe(2.5) // 桥接点出现在虚线中
      expect(foodFcst.data[3]).toBe(2.7)
      expect(foodFcst.data[4]).toBe(2.9)
    })

    it('nonfoodForecasts 虚线从 bridgeIdx 开始（含桥接点）', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', nonfood_ring: 0.5 }),
        makePoint({ date: '2024-02', nonfood_ring: 0.6 }), // bridgeIdx = 1
        makePoint({ date: '2024-03', nonfood_ring: 0.7, forecast: 0.7, lower: 0.6, upper: 0.8 }) // forecastStartIdx = 2
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      const nonfoodFcst = findSeries(chartOption.value, '非食品CPI预测')
      expect(nonfoodFcst).toBeDefined()

      // bridgeIdx = 1
      expect(nonfoodFcst.data[0]).toBeNull()
      expect(nonfoodFcst.data[1]).toBe(0.6) // 桥接点
      expect(nonfoodFcst.data[2]).toBe(0.7)
    })

    it('当 bridgeIdx < 0（无预测数据）时，虚线全为 null', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', food_ring: 2.1, nonfood_ring: 0.5 }),
        makePoint({ date: '2024-02', food_ring: 2.3, nonfood_ring: 0.6 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      const foodFcst = findSeries(chartOption.value, '食品CPI预测')
      const nonfoodFcst = findSeries(chartOption.value, '非食品CPI预测')

      expect(foodFcst.data.every((v: unknown) => v === null)).toBe(true)
      expect(nonfoodFcst.data.every((v: unknown) => v === null)).toBe(true)
    })
  })

  // ── 3. 实线仍覆盖到 bridgeIdx ─────────────────────────
  describe('实线覆盖范围：foodActuals / nonfoodActuals', () => {
    it('foodActuals 实线覆盖到 bridgeIdx（含桥接点）', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', food_ring: 2.1 }),
        makePoint({ date: '2024-02', food_ring: 2.3 }),
        makePoint({ date: '2024-03', food_ring: 2.5 }), // bridgeIdx = 2
        makePoint({ date: '2024-04', food_ring: 2.7, forecast: 2.7, lower: 2.5, upper: 2.9 }), // forecastStartIdx = 3
        makePoint({ date: '2024-05', food_ring: 2.9, forecast: 2.9, lower: 2.7, upper: 3.1 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      const foodAct = findSeries(chartOption.value, '食品CPI')
      expect(foodAct).toBeDefined()

      // i <= bridgeIdx (i<=2)
      expect(foodAct.data[0]).toBe(2.1)
      expect(foodAct.data[1]).toBe(2.3)
      expect(foodAct.data[2]).toBe(2.5) // 桥接点在实线中
      expect(foodAct.data[3]).toBeNull() // 预测期无实线
      expect(foodAct.data[4]).toBeNull()
    })

    it('nonfoodActuals 实线覆盖到 bridgeIdx（含桥接点）', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', nonfood_ring: 0.5 }),
        makePoint({ date: '2024-02', nonfood_ring: 0.6 }), // bridgeIdx = 1
        makePoint({ date: '2024-03', nonfood_ring: 0.7, forecast: 0.7, lower: 0.6, upper: 0.8 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      const nonfoodAct = findSeries(chartOption.value, '非食品CPI')
      expect(nonfoodAct).toBeDefined()

      expect(nonfoodAct.data[0]).toBe(0.5)
      expect(nonfoodAct.data[1]).toBe(0.6) // 桥接点在实线中
      expect(nonfoodAct.data[2]).toBeNull() // 预测期无实线
    })
  })

  // ── 4. 桥接点无缝衔接 ─────────────────────────────────
  describe('桥接点无缝衔接', () => {
    it('桥接点的 food_ring 同时出现在实线和虚线中', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', food_ring: 2.1 }),
        makePoint({ date: '2024-02', food_ring: 2.3 }),
        makePoint({ date: '2024-03', food_ring: 2.5 }), // bridgeIdx = 2
        makePoint({ date: '2024-04', food_ring: 2.7, forecast: 2.7, lower: 2.5, upper: 2.9 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      const foodAct = findSeries(chartOption.value, '食品CPI')
      const foodFcst = findSeries(chartOption.value, '食品CPI预测')

      // 桥接点 idx=2: 实线中有值
      expect(foodAct.data[2]).toBe(2.5)
      // 桥接点 idx=2: 虚线中也有值
      expect(foodFcst.data[2]).toBe(2.5)
    })

    it('桥接点的 nonfood_ring 同时出现在实线和虚线中', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', nonfood_ring: 0.5 }),
        makePoint({ date: '2024-02', nonfood_ring: 0.6 }), // bridgeIdx = 1
        makePoint({ date: '2024-03', nonfood_ring: 0.7, forecast: 0.7, lower: 0.6, upper: 0.8 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      const nonfoodAct = findSeries(chartOption.value, '非食品CPI')
      const nonfoodFcst = findSeries(chartOption.value, '非食品CPI预测')

      expect(nonfoodAct.data[1]).toBe(0.6)
      expect(nonfoodFcst.data[1]).toBe(0.6)
    })
  })

  // ── 5. 图例中四个系列独立存在（非联动） ──────────────
  describe('图例数据结构', () => {
    it('图例 data 中包含食品CPI、食品CPI预测、非食品CPI、非食品CPI预测', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', food_ring: 2.1, nonfood_ring: 0.5 }),
        makePoint({
          date: '2024-02',
          food_ring: 2.3,
          nonfood_ring: 0.6,
          forecast: 2.3,
          lower: 2.1,
          upper: 2.5
        })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const legendData = (chartOption.value as any).legend?.data as string[]
      expect(legendData).toContain('食品CPI')
      expect(legendData).toContain('食品CPI预测')
      expect(legendData).toContain('非食品CPI')
      expect(legendData).toContain('非食品CPI预测')
    })

    it('食品子项默认隐藏', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01' }),
        makePoint({ date: '2024-02', forecast: 2.0, lower: 1.8, upper: 2.2 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const selected = (chartOption.value as any).legend?.selected as Record<string, boolean>
      const subItems = ['食用油', '畜肉', '蛋类', '鲜菜', '鲜果', '水产品']
      for (const item of subItems) {
        expect(selected[item]).toBe(false)
        expect(selected[item + '拟合']).toBe(false)
        expect(selected[item + '预测']).toBe(false)
      }
    })

    it('CPI主系列默认显示', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01' }),
        makePoint({ date: '2024-02', forecast: 2.0, lower: 1.8, upper: 2.2 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const selected = (chartOption.value as any).legend?.selected as Record<string, boolean>
      // 主系列不应该在 selected 中被设为 false
      expect(selected['CPI实际值']).toBeUndefined()
      expect(selected['CPI拟合值']).toBeUndefined()
      expect(selected['CPI预测值']).toBeUndefined()
      expect(selected['食品CPI']).toBeUndefined()
      expect(selected['食品CPI预测']).toBeUndefined()
      expect(selected['非食品CPI']).toBeUndefined()
      expect(selected['非食品CPI预测']).toBeUndefined()
    })
  })

  // ── 6. 食品子项数据处理 ──────────────────────────────
  describe('食品子项数据', () => {
    it('子项实线覆盖到 bridgeIdx', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01' }),
        makePoint({ date: '2024-02' }),
        makePoint({ date: '2024-03' }), // bridgeIdx = 2
        makePoint({ date: '2024-04', forecast: 2.0, lower: 1.8, upper: 2.2 }) // forecastStartIdx = 3
      ]

      const subItems: SubItemForecastPoint[] = [
        makeSubItem('2024-01', '食用油', { actual: 3.1, fitted: 3.0 }),
        makeSubItem('2024-02', '食用油', { actual: 3.3, fitted: 3.2 }),
        makeSubItem('2024-03', '食用油', { actual: 3.5, fitted: 3.4 }), // bridgeIdx, 有 actual + fitted
        makeSubItem('2024-04', '食用油', { forecast: 3.7 }) // 预测期, 只有 forecast
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref(subItems))

      const actSeries = findSeries(chartOption.value, '食用油')
      const fitSeries = findSeries(chartOption.value, '食用油拟合')
      const fcstSeries = findSeries(chartOption.value, '食用油预测')

      // 实线：i<=bridgeIdx 有值
      expect(actSeries.data[0]).toBe(3.1)
      expect(actSeries.data[1]).toBe(3.3)
      expect(actSeries.data[2]).toBe(3.5) // 桥接点
      expect(actSeries.data[3]).toBeNull()

      // 拟合：i<=bridgeIdx 有值
      expect(fitSeries.data[0]).toBe(3.0)
      expect(fitSeries.data[1]).toBe(3.2)
      expect(fitSeries.data[2]).toBe(3.4) // 桥接点
      expect(fitSeries.data[3]).toBeNull()

      // 预测：i>=forecastStartIdx 有值
      expect(fcstSeries.data[0]).toBeNull()
      expect(fcstSeries.data[1]).toBeNull()
      expect(fcstSeries.data[2]).toBeNull() // 桥接点不在预测期（forecastStartIdx=3）
      expect(fcstSeries.data[3]).toBe(3.7)
    })

    it('多个子项独立处理', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01' }),
        makePoint({ date: '2024-02', forecast: 1.5, lower: 1.3, upper: 1.7 })
      ]

      const subItems: SubItemForecastPoint[] = [
        makeSubItem('2024-01', '畜肉', { actual: 5.0 }),
        makeSubItem('2024-01', '鲜果', { actual: 1.2 }),
        makeSubItem('2024-02', '畜肉', { forecast: 5.5 }),
        makeSubItem('2024-02', '鲜果', { forecast: 1.5 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref(subItems))

      const zhurouAct = findSeries(chartOption.value, '畜肉')
      const xianguoAct = findSeries(chartOption.value, '鲜果')

      expect(zhurouAct.data[0]).toBe(5.0)
      expect(xianguoAct.data[0]).toBe(1.2)
    })
  })

  // ── 7. CPI 预测值（主系列）不受影响 ────────────────────
  describe('CPI主预测线不变', () => {
    it('CPI预测值仍从 forecastStartIdx 开始', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', actual: 2.0, fitted: 1.9 }),
        makePoint({ date: '2024-02', actual: 2.2, fitted: 2.1 }),
        makePoint({ date: '2024-03', actual: 2.4, fitted: 2.3 }), // bridgeIdx = 2
        makePoint({ date: '2024-04', forecast: 2.6, lower: 2.4, upper: 2.8 }), // forecastStartIdx = 3
        makePoint({ date: '2024-05', forecast: 2.8, lower: 2.6, upper: 3.0 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      const fcst = findSeries(chartOption.value, 'CPI预测值')
      expect(fcst).toBeDefined()

      // CPI 预测值从 forecastStartIdx (3) 开始，不是 bridgeIdx (2)
      expect(fcst.data[0]).toBeNull()
      expect(fcst.data[1]).toBeNull()
      expect(fcst.data[2]).toBeNull() // bridgeIdx，不应有预测值
      expect(fcst.data[3]).toBe(2.6)
      expect(fcst.data[4]).toBe(2.8)
    })

    it('CPI拟合值截断到 bridgeIdx', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', fitted: 1.9 }),
        makePoint({ date: '2024-02', fitted: 2.1 }),
        makePoint({ date: '2024-03', fitted: 2.3 }), // bridgeIdx = 2
        makePoint({ date: '2024-04', fitted: 2.5, forecast: 2.5, lower: 2.3, upper: 2.7 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      const fitted = findSeries(chartOption.value, 'CPI拟合值')
      expect(fitted.data[0]).toBe(1.9)
      expect(fitted.data[1]).toBe(2.1)
      expect(fitted.data[2]).toBe(2.3) // 桥接点有拟合值
      expect(fitted.data[3]).toBeNull() // 预测期无拟合值
    })
  })

  // ── 8. 边界情况 ──────────────────────────────────────
  describe('边界情况', () => {
    it('空数据返回空 option', () => {
      const { chartOption } = useMacroChartOptions(
        ref<ForecastPoint[]>([]),
        ref<SubItemForecastPoint[]>([])
      )

      expect(chartOption.value).toEqual({})
    })

    it('只有一个预测点（bridgeIdx = 0）', () => {
      const points: ForecastPoint[] = [
        makePoint({
          date: '2024-01',
          actual: 2.0,
          fitted: 1.9,
          food_ring: 2.1,
          nonfood_ring: 0.5,
          forecast: 2.0,
          lower: 1.8,
          upper: 2.2
        })
      ]

      // forecastStartIdx = 0, bridgeIdx = -1
      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      // bridgeIdx < 0 时: foodActuals 应全为 food_ring, foodForecasts 应全为 null
      const foodAct = findSeries(chartOption.value, '食品CPI')
      const foodFcst = findSeries(chartOption.value, '食品CPI预测')

      expect(foodAct.data[0]).toBe(2.1)
      expect(foodFcst.data[0]).toBeNull()
    })

    it('两个点：第一个历史，第二个预测（bridgeIdx = 0）', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', food_ring: 2.1, nonfood_ring: 0.5 }), // bridgeIdx = 0
        makePoint({
          date: '2024-02',
          food_ring: 2.3,
          nonfood_ring: 0.6,
          forecast: 2.3,
          lower: 2.1,
          upper: 2.5
        }) // forecastStartIdx = 1
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      const foodAct = findSeries(chartOption.value, '食品CPI')
      const foodFcst = findSeries(chartOption.value, '食品CPI预测')

      // bridgeIdx = 0: i<=0 有实线, i>=0 有虚线
      // 所以 idx=0 同时有实线和虚线
      expect(foodAct.data[0]).toBe(2.1)
      expect(foodAct.data[1]).toBeNull()
      expect(foodFcst.data[0]).toBe(2.1) // 桥接点
      expect(foodFcst.data[1]).toBe(2.3)
    })

    it('food_ring / nonfood_ring 为 null 时正确处理', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', food_ring: null, nonfood_ring: null }),
        makePoint({ date: '2024-02', food_ring: 2.1, nonfood_ring: 0.5 }), // bridgeIdx = 1
        makePoint({
          date: '2024-03',
          food_ring: null,
          nonfood_ring: null,
          forecast: 2.5,
          lower: 2.3,
          upper: 2.7
        })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      const foodAct = findSeries(chartOption.value, '食品CPI')
      const foodFcst = findSeries(chartOption.value, '食品CPI预测')

      expect(foodAct.data[0]).toBeNull()
      expect(foodAct.data[1]).toBe(2.1)
      expect(foodAct.data[2]).toBeNull()

      expect(foodFcst.data[0]).toBeNull()
      expect(foodFcst.data[1]).toBe(2.1) // 桥接点
      expect(foodFcst.data[2]).toBeNull()
    })
  })

  // ── 9. 响应式：数据变化后重新计算 ────────────────────
  describe('响应式更新', () => {
    it('forecastPoints 变化后 chartOption 自动更新', () => {
      const points = ref<ForecastPoint[]>([
        makePoint({ date: '2024-01', food_ring: 2.1 }),
        makePoint({ date: '2024-02', food_ring: 2.3, forecast: 2.3, lower: 2.1, upper: 2.5 })
      ])

      const { chartOption } = useMacroChartOptions(points, ref<SubItemForecastPoint[]>([]))

      const foodAct1 = findSeries(chartOption.value, '食品CPI')
      expect(foodAct1.data[0]).toBe(2.1)

      // 更新数据
      points.value = [
        makePoint({ date: '2024-01', food_ring: 9.9 }),
        makePoint({ date: '2024-02', food_ring: 8.8, forecast: 8.8, lower: 8.6, upper: 9.0 })
      ]

      const foodAct2 = findSeries(chartOption.value, '食品CPI')
      expect(foodAct2.data[0]).toBe(9.9)
    })
  })

  // ── 10. Series 结构完整性 ─────────────────────────────
  describe('Series 结构完整性', () => {
    it('所有必需 series 都存在', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', actual: 2.0, fitted: 1.9, food_ring: 2.1, nonfood_ring: 0.5 }),
        makePoint({
          date: '2024-02',
          actual: 2.2,
          fitted: 2.1,
          food_ring: 2.3,
          nonfood_ring: 0.6,
          forecast: 2.2,
          lower: 2.0,
          upper: 2.4
        })
      ]

      const subItems: SubItemForecastPoint[] = [
        makeSubItem('2024-01', '食用油', { actual: 3.1 }),
        makeSubItem('2024-02', '食用油', { forecast: 3.3 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref(subItems))

      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const names = (chartOption.value as any).series.map((s: any) => s.name)

      // 主系列
      expect(names).toContain('CPI实际值')
      expect(names).toContain('CPI拟合值')
      expect(names).toContain('CPI预测值')
      expect(names).toContain('CPI下限')
      expect(names).toContain('CPI上限')

      // 食品/非食品
      expect(names).toContain('食品CPI')
      expect(names).toContain('食品CPI预测')
      expect(names).toContain('非食品CPI')
      expect(names).toContain('非食品CPI预测')

      // 子项
      for (const item of ['食用油', '畜肉', '蛋类', '鲜菜', '鲜果', '水产品']) {
        expect(names).toContain(item)
        expect(names).toContain(item + '拟合')
        expect(names).toContain(item + '预测')
      }
    })

    it('食品CPI预测系列使用虚线样式', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', food_ring: 2.1 }),
        makePoint({ date: '2024-02', food_ring: 2.3, forecast: 2.3, lower: 2.1, upper: 2.5 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      const foodFcst = findSeries(chartOption.value, '食品CPI预测')
      expect(foodFcst.lineStyle.type).toBe('dashed')
    })

    it('非食品CPI预测系列使用虚线样式', () => {
      const points: ForecastPoint[] = [
        makePoint({ date: '2024-01', nonfood_ring: 0.5 }),
        makePoint({ date: '2024-02', nonfood_ring: 0.6, forecast: 0.6, lower: 0.5, upper: 0.7 })
      ]

      const { chartOption } = useMacroChartOptions(ref(points), ref<SubItemForecastPoint[]>([]))

      const nonfoodFcst = findSeries(chartOption.value, '非食品CPI预测')
      expect(nonfoodFcst.lineStyle.type).toBe('dashed')
    })
  })
})
