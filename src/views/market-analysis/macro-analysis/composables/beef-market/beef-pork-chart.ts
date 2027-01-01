/**
 * useBeefMarketAnalysis 拆分模块 — 牛肉 vs 猪肉 批发价格对比图（含进口牛肉版）
 *
 * 两张对比图共用同一套配置构造函数 buildComparisonChart，保证：
 * 左轴（元/公斤）：主价格序列、猪肉批发价格 折线
 * 右轴①：主价格 ÷ 猪肉 比值 折线（不强制从 0 起）
 * 右轴②（offset 独立轴）：主价格-猪肉价差 折线（不锚定左轴、不强制从 0 起，使用自身数值范围）
 * 图例置于图表底部（上方仅标题/副标题）；支持 dataZoom（内置滚轮缩放 + 底部滑块）
 * 颜色、线宽、tooltip、legend、grid、dataZoom、放大弹窗（LazyChart 直接用 option.title.text）完全一致
 */
import type { EChartsCoreOption } from 'echarts'
import { CHART_COLORS } from './chart-groups'
import { cssVar } from './chart-base'
import { alignSeries } from './series-utils'
import type { MacroTimeSeries } from './types'
import { primaryColor, withAlpha } from '@/utils/ui/runtime-theme'

interface ComparisonChartConfig {
  dates: string[]
  title: string
  subtext: string
  /** 主价格序列名（图例/tooltip/表格列名） */
  mainName: string
  /** 左轴①轴名 */
  mainAxisName: string
  mainValues: (number | null)[]
  porkValues: (number | null)[]
  diffName: string
  ratioName: string
}

/** 两张对比图共用的 ECharts option 构造（唯一设计真相源） */
function buildComparisonChart(cfg: ComparisonChartConfig): EChartsCoreOption {
  const { dates, mainValues, porkValues } = cfg

  // 价差（元/公斤）= 主价格 − 猪肉
  const diff = dates.map((_, i) => {
    const a = mainValues[i]
    const b = porkValues[i]
    if (a == null || b == null || isNaN(Number(a)) || isNaN(Number(b))) return null
    return Number((Number(a) - Number(b)).toFixed(2))
  })
  // 比值 = 主价格 ÷ 猪肉
  const ratio = dates.map((_, i) => {
    const a = mainValues[i]
    const b = porkValues[i]
    if (a == null || b == null || isNaN(Number(a)) || isNaN(Number(b)) || Number(b) === 0)
      return null
    return Number((Number(a) / Number(b)).toFixed(3))
  })

  const series = [
    {
      name: cfg.mainName,
      type: 'line',
      yAxisIndex: 0,
      data: mainValues,
      smooth: true,
      connectNulls: true,
      lineStyle: { color: CHART_COLORS[0], width: 1.8 },
      itemStyle: { color: CHART_COLORS[0] },
      symbol: 'none'
    },
    {
      name: '猪肉批发价格',
      type: 'line',
      yAxisIndex: 1,
      data: porkValues,
      smooth: true,
      connectNulls: true,
      lineStyle: { color: CHART_COLORS[1], width: 1.8 },
      itemStyle: { color: CHART_COLORS[1] },
      symbol: 'none'
    },
    {
      name: cfg.diffName,
      type: 'line',
      yAxisIndex: 3,
      data: diff,
      smooth: true,
      connectNulls: true,
      symbol: 'none',
      lineStyle: { color: 'rgba(250,140,22,0.9)', width: 1.6 },
      itemStyle: { color: 'rgba(250,140,22,0.9)' }
    },
    {
      name: cfg.ratioName,
      type: 'line',
      yAxisIndex: 2,
      data: ratio,
      smooth: true,
      connectNulls: true,
      lineStyle: { color: CHART_COLORS[4], width: 1.8, type: 'dashed' },
      itemStyle: { color: CHART_COLORS[4] },
      symbol: 'none'
    }
  ]

  return {
    title: {
      text: cfg.title,
      subtext: cfg.subtext,
      left: 'center',
      top: 4,
      textStyle: {
        fontSize: 14,
        fontWeight: 600,
        color: cssVar('--el-text-color-primary', '#303133')
      },
      subtextStyle: { fontSize: 11, color: cssVar('--el-text-color-secondary', '#909399') }
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any[]) => {
        if (!Array.isArray(params) || !params.length) return ''
        const date = params[0].axisValue ?? ''
        const lines = [`<strong>${date}</strong>`]
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          const isRatio = p.seriesName === cfg.ratioName
          const decimals = isRatio ? 3 : 2
          const unit = isRatio ? '' : ' 元/公斤'
          lines.push(
            `${p.marker} ${p.seriesName}: <strong>${Number(p.value).toFixed(decimals)}</strong>${unit}`
          )
        }
        return lines.join('<br/>')
      }
    },
    legend: {
      data: [cfg.mainName, '猪肉批发价格', cfg.diffName, cfg.ratioName],
      bottom: 6,
      type: 'scroll'
    },
    grid: { left: '5%', right: '3%', bottom: 58, top: 76, containLabel: true },
    dataZoom: [
      { type: 'inside', start: 0, end: 100 },
      {
        type: 'slider',
        start: 0,
        end: 100,
        bottom: 30,
        height: 18,
        borderColor: cssVar('--el-border-color-lighter', '#ebeef5'),
        fillerColor: withAlpha(primaryColor(), 0.12),
        handleStyle: { color: cssVar('--el-color-primary', '#409eff') }
      }
    ],
    xAxis: {
      type: 'category',
      data: dates,
      boundaryGap: true,
      axisLabel: { formatter: (v: string) => (v ? v.substring(0, 7) : v) }
    },
    yAxis: [
      {
        // 左轴①：主价格序列
        type: 'value',
        name: cfg.mainAxisName,
        position: 'left',
        scale: true,
        axisLabel: { formatter: (v: number) => v?.toFixed(0) ?? v }
      },
      {
        // 左轴②：猪肉批发价格（offset向右偏移）
        type: 'value',
        name: '猪肉 元/公斤',
        position: 'left',
        offset: 55,
        scale: true,
        splitLine: { show: false },
        axisLabel: { formatter: (v: number) => v?.toFixed(0) ?? v }
      },
      {
        // 右轴①：比值
        type: 'value',
        name: '比值',
        position: 'right',
        scale: true,
        splitLine: { show: false },
        axisLabel: { formatter: (v: number) => v?.toFixed(1) ?? v }
      },
      {
        // 右轴②：价差（offset）
        type: 'value',
        name: '价差(元/公斤)',
        scale: true,
        position: 'right',
        offset: 50,
        splitLine: { show: false },
        axisLabel: { formatter: (v: number) => v?.toFixed(0) ?? v }
      }
    ],
    series
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  } as any
}

/** 牛肉批发价格 vs 猪肉批发价格对比（原图） */
export function buildBeefPorkComparison(
  dates: string[],
  allData: Record<string, MacroTimeSeries>
): EChartsCoreOption {
  return buildComparisonChart({
    dates,
    title: '牛肉 vs 猪肉 批发价格对比',
    subtext: '左轴：牛肉批发价 / 猪肉批发价 (元/公斤)；右轴：比值 / 价差',
    mainName: '牛肉批发价格',
    mainAxisName: '牛肉 元/公斤',
    mainValues: alignSeries(dates, allData['牛肉批发价格']),
    porkValues: alignSeries(dates, allData['猪肉批发价格']),
    diffName: '牛肉-猪肉价差',
    ratioName: '牛肉/猪肉比值'
  })
}

/**
 * 进口牛肉 vs 猪肉 批发价格对比
 * 主价格序列取「牛肉批发价格走势」图中的「进口牛肉八件套中位数」（必孚数据/巴西/牛前八件套/中间价，元/公斤），
 * 通过 alignSeries 对齐到统一时间轴，取数口径与该图完全一致；猪肉仍取宏观数据「猪肉批发价格」。
 */
export function buildImportedBeefPorkComparison(
  dates: string[],
  allData: Record<string, MacroTimeSeries>,
  importedBeef8pc: { dates: string[]; values: (number | null)[] }
): EChartsCoreOption {
  const imported = alignSeries(dates, {
    factorName: '进口牛肉八件套中位数',
    dates: importedBeef8pc.dates,
    values: importedBeef8pc.values,
    unit: '元/公斤',
    source: '必孚数据'
  } as MacroTimeSeries)

  return buildComparisonChart({
    dates,
    title: '进口牛肉 vs 猪肉 批发价格对比',
    subtext: '左轴：进口牛肉八件套中位数 / 猪肉批发价 (元/公斤)；右轴：比值 / 价差',
    mainName: '进口牛肉八件套中位数',
    mainAxisName: '八件套 元/公斤',
    mainValues: imported,
    porkValues: alignSeries(dates, allData['猪肉批发价格']),
    diffName: '进口牛肉-猪肉价差',
    ratioName: '进口牛肉/猪肉比值'
  })
}
