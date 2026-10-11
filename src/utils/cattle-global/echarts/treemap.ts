/**
 * ECharts 矩形树图构造器
 * =========================
 * buildTreemapChart
 */

import { getCssVar } from '@/utils/ui/colors'
import type { EChartsCoreOption } from 'echarts/core'
import type { ChartMeta, TradePartnerItem } from '@/types/cattle-global'
import { buildTitle } from './common'

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function buildTreemapHierarchy(data: TradePartnerItem[]): any[] {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const rootMap = new Map<string, any[]>()
  data.forEach((d) => {
    const key = d.parent || '__root__'
    if (!rootMap.has(key)) rootMap.set(key, [])
    rootMap.get(key)!.push({ name: d.name, value: d.value })
  })
  return Array.from(rootMap.entries()).map(([parent, children]) => ({
    name: parent === '__root__' ? '全部' : parent,
    children
  }))
}

export function buildTreemapChart(
  data: TradePartnerItem[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const hasParent = data.some((d) => d.parent)
  const treeData = hasParent
    ? buildTreemapHierarchy(data)
    : data.map((d) => ({ name: d.name, value: d.value }))

  return {
    title: buildTitle(title, meta),
    tooltip: { formatter: '{b}: {c}' },
    series: [
      {
        type: 'treemap',
        data: treeData,
        label: { show: true, formatter: '{b}' },
        itemStyle: { borderColor: getCssVar('--art-gray-900') || '#fff', borderWidth: 1 }
      }
    ]
  }
}
