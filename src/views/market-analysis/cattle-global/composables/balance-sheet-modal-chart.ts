/**
 * balance-sheet-modal-chart.ts
 * ============================
 * 平衡表 Sparkline Modal 共享图表助手。
 *
 * 供 useBalanceSheetModal / useChinaBeefModal 复用：
 *   - buildBalanceSheetModalOption：年度面积图 + dataZoom（inside+slider）
 *     dataZoom 只作用于已加载数据的显示范围（轴控缩放），不触发重新请求；
 *     与页面原有「时间周期筛选器」（filteredYears 数据过滤）共存。
 *   - downloadBalanceSheetModalPNG / downloadBalanceSheetModalCSV：四件套的
 *     导出 PNG / 导出 CSV 能力（与 macro-analysis ChartTableCard 弹窗一致）。
 */
import { getCssVar } from '@/utils/ui/colors'
import dayjs from 'dayjs'
import type { EChartsCoreOption } from 'echarts/core'
import type { PricePoint } from '@/types/cattle-global'
import { buildAreaChart } from '@/utils/cattle-global/echarts-builder'
import { ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'
import { type echarts } from '@/plugins/echarts'

/**
 * 构建平衡表 Modal 大图 option：
 * 年度面积图 + dataZoom（inside + slider，slider 固定于图表底部）。
 */
export function buildBalanceSheetModalOption(
  data: PricePoint[],
  title: string,
  unit: string
): EChartsCoreOption {
  const option = buildAreaChart(data, title, undefined, {
    frequency: '年度',
    source: 'USDA FAS PS&D',
    unit
  }) as EChartsCoreOption

  // echarts option 为动态键值结构（图表配置边界）：以 unknown 记录视图做增量赋值
  const mutable = option as unknown as Record<string, unknown>

  // 底部为 slider 预留空间，并为年度序列追加轴控缩放
  mutable.grid = { ...ZOOM_GRID }
  mutable.dataZoom = createDataZoom(data.map((d) => d.date))

  return option
}

/** 导出 Modal 当前图表为 PNG */
export function downloadBalanceSheetModalPNG(
  chartInstance: echarts.ECharts | null,
  title: string
): void {
  if (!chartInstance) return
  try {
    const url = chartInstance.getDataURL({
      type: 'png',
      pixelRatio: 2,
      backgroundColor: getCssVar('--default-box-color') || '#fff'
    })
    const a = document.createElement('a')
    a.download = `${title || '图表'}_${dayjs().format('YYYYMMDD_HHmmss')}.png`
    a.href = url
    a.click()
  } catch {
    /* ignore */
  }
}

/** 导出 Modal 数据为 CSV（列：日期 + 数值） */
export function downloadBalanceSheetModalCSV(data: PricePoint[], title: string): void {
  if (!data.length) return
  try {
    const header = '日期,数值'
    const body = data.map((d) => `"${d.date}","${d.value ?? ''}"`).join('\n')
    const blob = new Blob(['\uFEFF' + header + '\n' + body], {
      type: 'text/csv;charset=utf-8'
    })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.download = `${title || '图表数据'}_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
    a.href = url
    a.click()
    URL.revokeObjectURL(url)
  } catch {
    /* ignore */
  }
}
