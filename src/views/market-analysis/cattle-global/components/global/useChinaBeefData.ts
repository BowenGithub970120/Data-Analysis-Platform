/**
 * useChinaBeefData
 * =================
 * Composable: 中国牛肉供需平衡表数据处理逻辑。
 *
 * 从 ChinaBeefSection 中提取纯数据处理逻辑：
 *   - 年份范围配置 (CHINA_BEEF_YEARS)
 *   - 年份列表计算 (years)
 *   - 当前 Tab 行数据 (activeRows)
 *   - Tab 行数统计 (tabsWithCount)
 *   - Sparkline 数据提取 (getSparklineData)
 *   - 数值格式化 (formatValue)
 *   - 预测年份判断 (isForecastYear)
 */

import { computed, type Ref } from 'vue'
import type { ChinaTableRow, ChinaBeefTableData } from '@/types/cattle-global'

/** 中国牛肉供需平衡表年份范围配置（前端唯一真相来源） */
export const CHINA_BEEF_YEARS: readonly string[] = [
  '2010',
  '2011',
  '2012',
  '2013',
  '2014',
  '2015',
  '2016',
  '2017',
  '2018',
  '2019',
  '2020',
  '2021',
  '2022',
  '2023',
  '2024',
  '2025',
  '2026',
  '2027',
  '2028',
  '2029'
]

export type TabKey =
  | 'theoreticalCycle'
  | 'excessCulling'
  | 'endingInventory'
  | 'supplyDemand'
  | 'costBenefit'

export const TAB_CONFIG: { key: TabKey; label: string }[] = [
  { key: 'theoreticalCycle', label: '理论产能循环' },
  { key: 'excessCulling', label: '多余淘汰测算' },
  { key: 'endingInventory', label: '期末存栏' },
  { key: 'supplyDemand', label: '牛肉供需测算' },
  { key: 'costBenefit', label: '国内散养肉牛成本收益' }
]

/** 判断给定年份是否为预测年份（当前年及之后都需要显示 E 后缀） */
export function isForecastYear(year: string): boolean {
  const numericYear = parseInt(year, 10)
  const currentYear = new Date().getFullYear()
  return !isNaN(numericYear) && numericYear >= currentYear
}

/**
 * 格式化数值：
 *   - null/undefined → "—"
 *   - 百分比 → "xx.xx%"
 *   - 数值 → 千分位分隔 + 保留两位小数
 */
export function formatValue(value: number | undefined, isPercent: boolean): string {
  if (value == null) return '—'
  if (isPercent) return `${(value * 100).toFixed(2)}%`
  const isNeg = value < 0
  const abs = Math.abs(value)
  const fixed = abs.toFixed(2)
  const cleaned = fixed.includes('.') ? fixed.replace(/\.?0+$/, '') : fixed
  const [intPart, decPart] = cleaned.split('.')
  const withSep = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ',')
  const result = decPart ? `${withSep}.${decPart}` : withSep
  return isNeg ? `-${result}` : result
}

/** 获取行的迷你图数据（年份顺序取值，过滤 null/undefined） */
export function getSparklineData(row: ChinaTableRow, years: Ref<string[]> | string[]): number[] {
  const data = row?.data ?? {}
  const yList = Array.isArray(years) ? years : years.value
  return yList.map((y) => {
    const v = data[y]
    return typeof v === 'number' ? v : 0
  })
}

export interface UseChinaBeefDataOptions {
  chinaTable: Ref<ChinaBeefTableData | undefined | null>
  activeTab: Ref<TabKey>
  filteredYears: Ref<string[] | undefined>
}

export function useChinaBeefData(options: UseChinaBeefDataOptions) {
  const { chinaTable, activeTab, filteredYears } = options

  /** 年份列表：以 CHINA_BEEF_YEARS 为基准排序，过滤后端不存在的年份及外部筛选 */
  const years = computed<string[]>(() => {
    const apiYears: string[] = chinaTable.value?.years ?? []
    if (apiYears.length === 0) return []

    const baseYears = CHINA_BEEF_YEARS.filter((y) => apiYears.includes(y))

    if (filteredYears.value && filteredYears.value.length > 0) {
      return baseYears.filter((y) => filteredYears.value!.includes(y))
    }

    return baseYears
  })

  /** 当前 Tab 的行数据 */
  const activeRows = computed<ChinaTableRow[]>(() => {
    if (!chinaTable.value) return []
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const raw = (chinaTable.value as any)?.[activeTab.value]
    return Array.isArray(raw) ? (raw as ChinaTableRow[]) : []
  })

  /** 带行数统计的 Tab 列表 */
  const tabsWithCount = computed(() =>
    TAB_CONFIG.map((t) => {
      let rowCount = 0
      if (t.key !== 'costBenefit' && chinaTable.value) {
        const raw = chinaTable.value[t.key]
        rowCount = Array.isArray(raw) ? raw.length : 0
      }
      return { ...t, rowCount }
    })
  )

  return {
    years,
    activeRows,
    tabsWithCount
  }
}
