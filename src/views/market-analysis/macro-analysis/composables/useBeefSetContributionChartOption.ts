/**
 * BeefSetContributionChart —— 件套价值构成图 option 构建逻辑（纯派生 + computed）
 *
 * 与 useBeefSetArbitrageChartOption.ts / usePartSpreadArbitrageChartOptions.ts 同范式：
 * 纯函数外提（可单测），composable 只做响应式包装，无副作用。
 *
 * 口径（用户最终拍板，2025 语义改造）：
 *  - 主视图 = 日环比归因（gain，视图枚举沿用旧名但含义已变）：
 *      目标不是看时点水平份额，也不是看「相对区间起点的累计变化」，而是
 *      「今天件套价涨跌，是哪个部位贡献的」。记每期折价校准贡献
 *      c'_{i,t} = partContribs[i] × k_t（k 随期变化，必须乘，与绝对金额档水平口径一致，
 *      保证各部位校准贡献和 ≡ setPrice）。
 *      定义有效行 = k 有效且 partContribs 非 null；对每个有效行 t，其环比基准 prev =
 *      序列中「前一个有效行」（跨过中间无效/空行取最近的有效行；无前一个有效行 → 环比不可算）。
 *      系列值（日环比增量）Δ_{i,t} = c'_{i,t} − c'_{i,prev}；t 或 prev 不存在 → null。
 *      柱为 type:'bar' + 同一 stack：正贡献向上堆、负贡献（拖累）向下堆；
 *      单根柱顶/底面合计 ΣΔ_i = setPrice_t − setPrice_prev（件套当日涨跌，±0.01 闭合）。
 *  - 辅视图 = 绝对金额：aligned = partContribs[part] × k（k 为 null 的日子置 null/断点）
 *  - 件套成品价折线只在绝对金额模式叠加（仅作总额比较，数据源只有总价无分项）
 *  - series 按 activeConfig.parts 权重降序自底向上排列（不用 Object.keys(partContribs)）
 *  - 配色取 beef/chartColors.ts 的 CHART_COLORS，按 series 同序取色
 */
import { computed, type ComputedRef, type Ref } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import type { DailyContributionRow } from './useBeefSetArbitrage'
import { CHART_COLORS } from './beef/chartColors'

/** 视图模式：gain = 日环比归因(元/公斤/日)；amount = 绝对金额(元/公斤) */
export type ContributionViewMode = 'gain' | 'amount'

/** 参与绘制的部位元信息（weight 0-100，来自当前件套配置） */
export interface ContributionPartMeta {
  part: string
  weight: number
}

/** 纯函数构建器的入参（全部普通值，保证无响应式副作用） */
export interface ContributionChartOptionInput {
  rows: DailyContributionRow[]
  viewMode: ContributionViewMode
  partsMeta: ContributionPartMeta[]
}

/** 件套成品价折线在绝对金额模式下的 series 名 */
export const SET_PRICE_SERIES_NAME = '件套成品价'

/** 折线颜色（与套利图的「件套成品价格」一致，避免与 CHART_COLORS 冲突） */
const SET_PRICE_COLOR = '#3b82f6'

/**
 * 部位贡献折价对齐后的绝对金额（元/公斤）：partContribs[part] × k。
 *
 * 当日 k 为 null（件套价或合成总价不可算）时返回 null —— 堆叠图上该日该部位表现为断点空开，
 * 语义与「整日丢弃」对齐（partContribs 为 null 的行整体不可画）。
 *
 * @param row  单日构成行
 * @param part 部位名
 * @returns 绝对金额；k 缺失 / 该部位缺失 / 值不可用 时返回 null
 */
export function toAlignedAmountValue(row: DailyContributionRow, part: string): number | null {
  const k = row.k
  if (k === null || !Number.isFinite(k)) return null
  const contribs = row.partContribs
  if (!contribs) return null

  const val = contribs[part]
  if (val === undefined || !Number.isFinite(val)) return null

  return val * k
}

/**
 * 行是否为「有效行」：k 有效且 partContribs 非 null。
 *
 * 日环比语义下，有效行才能作为某日的环比基准 / 当日参与归因；
 * 由 dailySeries 的构造可知，此类行必然整日可算（件套价 + 合成总价 + 全部部位贡献齐备），
 * 因此读出的 setPrice 与逐部位 c' 稳定可差。
 */
export function isUsableContributionRow(row: DailyContributionRow): boolean {
  return row.partContribs !== null && row.k !== null && Number.isFinite(row.k)
}

/**
 * 索引 i 之前最近的一个有效行索引（跨越中间无效/空行取最近的有效行）；
 * i 前不存在有效行返回 -1（调用方按「环比不可算」处理）。
 *
 * @param rows 全量构成行（日期升序，来自 dailySeries）
 * @param i    目标行索引（可为有效行亦可为无效行，均取 i 之前最近的有效行）
 * @returns 前一个有效行索引；无 → -1
 */
export function findPrevValidIndex(rows: DailyContributionRow[], i: number): number {
  for (let j = i - 1; j >= 0; j--) {
    if (isUsableContributionRow(rows[j])) return j
  }
  return -1
}

/**
 * 部位在单日内的环比增量（元/公斤）：Δ_{i,t} = c'_{i,t} − c'_{i,prev}。
 *
 * c' = partContribs[part] × k；任一前提缺失（k null / partContribs null / 部位缺失 /
 * 值非有限）返回 null —— 与 toAlignedAmountValue 一致，保证金额口径唯一。
 *
 * @param row     当期行 t
 * @param part    部位名
 * @param prevRow 环比基准行（t 前最近的有效行，必须是 isUsableContributionRow）
 * @returns 相对前一有效交易日的贡献变化；任一前提缺失返回 null
 */
export function toDailyDeltaValue(
  row: DailyContributionRow,
  part: string,
  prevRow: DailyContributionRow
): number | null {
  const current = toAlignedAmountValue(row, part)
  const prev = toAlignedAmountValue(prevRow, part)
  if (current === null || prev === null) return null
  return current - prev
}

/** 日环比归因中单个部位的贡献变化 */
export interface DailySummaryPart {
  part: string
  /** Δc'_i = c'_{i,cur} − c'_{i,prev}（元/公斤），可正可负 */
  delta: number
  /** 贡献占比 pct = Δc'_i / ΣΔc'_i × 100；ΣΔ≈0 或非有限时为 null（无法定义占比） */
  pct: number | null
}

/** 日环比归因 summary（供组件浮动面板渲染） */
export interface DailySummary {
  valid: boolean
  /** 环比基准日（前一有效交易日） */
  prevDate: string | null
  /** 最新有效交易日 */
  curDate: string | null
  /** 前一有效交易日件套成品价（t_{-1}.setPrice） */
  prevSetPrice: number | null
  /** 最新有效交易日件套成品价（t_0.setPrice） */
  curSetPrice: number | null
  /** ΔV = setPrice_cur − setPrice_prev（元/公斤）；任一价缺失为 null */
  setDelta: number | null
  /** 逐部位环比增量，按 |delta| 降序 */
  parts: DailySummaryPart[]
}

/**
 * 派生「日环比归因」summary：取最新两个有效行做环比差分。
 *
 * cur = 最后一个有效行，prev = 其前一个有效行；Δc'_i 与 pct_i 严格按
 * pct_i = Δc'_i / ΣΔc'_i × 100 计算（Σ 取各部位 Δ 之和，数学上应等于 ΔV，允许 ±0.01）。
 *
 * @param rows 全量构成行（日期升序，来自 dailySeries）
 * @returns valid=false 当有效行不足两个或部位为空；否则逐部位归因列表
 */
export function deriveDailySummary(rows: DailyContributionRow[]): DailySummary {
  const empty: DailySummary = {
    valid: false,
    prevDate: null,
    curDate: null,
    prevSetPrice: null,
    curSetPrice: null,
    setDelta: null,
    parts: []
  }

  // cur = 最后一个有效行
  let curIndex = -1
  for (let i = rows.length - 1; i >= 0; i--) {
    if (isUsableContributionRow(rows[i])) {
      curIndex = i
      break
    }
  }
  if (curIndex === -1) return empty

  // prev = cur 前最近的有效行；不足两个有效行 → 环比不可算
  const prevIndex = findPrevValidIndex(rows, curIndex)
  if (prevIndex === -1) return empty

  const curRow = rows[curIndex]
  const prevRow = rows[prevIndex]
  const keySource =
    curRow.partContribs && Object.keys(curRow.partContribs).length > 0
      ? curRow.partContribs
      : prevRow.partContribs
  if (!keySource) return empty

  const deltas: DailySummaryPart[] = []
  Object.keys(keySource).forEach((part) => {
    const delta = toDailyDeltaValue(curRow, part, prevRow)
    if (delta !== null) deltas.push({ part, delta, pct: null })
  })

  const totalDelta = deltas.reduce((sum, item) => sum + item.delta, 0)
  const parts = deltas
    .map((item) => ({
      part: item.part,
      delta: item.delta,
      pct:
        Math.abs(totalDelta) < 1e-9 || !Number.isFinite(totalDelta)
          ? null
          : (item.delta / totalDelta) * 100
    }))
    .sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta))

  const prevSetPrice =
    prevRow.setPrice !== null && Number.isFinite(prevRow.setPrice) ? prevRow.setPrice : null
  const curSetPrice =
    curRow.setPrice !== null && Number.isFinite(curRow.setPrice) ? curRow.setPrice : null

  return {
    valid: true,
    prevDate: prevRow.date,
    curDate: curRow.date,
    prevSetPrice,
    curSetPrice,
    setDelta: prevSetPrice !== null && curSetPrice !== null ? curSetPrice - prevSetPrice : null,
    parts
  }
}

/** 按权重降序稳定排序部位（series 自底向上的绘制顺序） */
export function sortPartsByWeightDesc(partsMeta: ContributionPartMeta[]): ContributionPartMeta[] {
  return [...partsMeta].sort((a, b) => b.weight - a.weight)
}

/** ECharts 轴触发 tooltip formatter 中单个 series 行的最小形状 */
export interface TooltipSeriesRow {
  seriesName: string
  /** ECharts 注入的彩色 marker HTML（可选，防御性） */
  marker?: string
  /** 当日取值；null / 缺失 / 非有限数时该行不参与展示 */
  value?: unknown
}

/** 排序后可安全展示的行：value 恒为有限数值（number） */
export interface DisplayTooltipSeriesRow {
  seriesName: string
  marker?: string
  value: number
}

/** 数值判定：仅有限 number 可通过（不隐式转换字符串/对象，与 formatter 原判一致） */
function toFiniteValue(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

/**
 * tooltip 展示行按「当日贡献值」数值降序重排，件套成品价行恒排最后。
 *
 * 语义（用户拍板）：
 *  - 部位行按 value 数值降序（大者在前）。日环比允许负值 → 正贡献大者在前、
 *    负贡献（拖累）靠后；全为负时 = 跌幅最小者在前（字面「从大到小」）。
 *  - SET_PRICE_SERIES_NAME 行是总额参考线，固定排在末尾、不参与数值排序。
 *  - value 为 null / undefined / 非有限数（NaN/Infinity/非 number）的行直接剔除，
 *    不干扰排序 —— 与 formatter 原「渲染时跳过」语义一致。
 *
 * 纯函数、无副作用：同输入产出同序结果。
 *
 * @param params 轴触发 formatter 收到的行（仅需 seriesName + value，可携带 marker）
 * @returns 展示序行（部位按贡献降序在前 + 件套成品价固定末尾），value 已保证有限
 */
export function sortTooltipSeriesForDisplay(params: TooltipSeriesRow[]): DisplayTooltipSeriesRow[] {
  const partRows: DisplayTooltipSeriesRow[] = []
  const setPriceRows: DisplayTooltipSeriesRow[] = []

  params.forEach((param) => {
    const value = toFiniteValue(param.value)
    if (value === null) return
    const displayRow: DisplayTooltipSeriesRow = {
      seriesName: param.seriesName,
      marker: param.marker,
      value
    }
    if (param.seriesName === SET_PRICE_SERIES_NAME) {
      setPriceRows.push(displayRow)
    } else {
      partRows.push(displayRow)
    }
  })

  partRows.sort((a, b) => b.value - a.value)
  return partRows.concat(setPriceRows)
}

/**
 * 纯函数：把「价值构成数据」渲染成一份完整的 ECharts option。
 *
 * 无任何响应式依赖、无副作用 —— 同输入两次调用产出深度相等的结果，便于单测。
 * 数据为空 / 无有效部位 / gain 模式有效行不足两个时返回空对象 {}（调用方按空态处理）。
 */
export function buildContributionChartOption(
  inputs: ContributionChartOptionInput
): EChartsCoreOption {
  const { rows, viewMode, partsMeta } = inputs
  const orderedParts = sortPartsByWeightDesc(partsMeta)

  if (!rows.length || !orderedParts.length) return {} as EChartsCoreOption

  const isGain = viewMode === 'gain'
  const stackId = isGain ? 'contribution-gain' : 'contribution-amount'

  // gain 档依赖「前一个有效行」做日环比差分：至少要两个有效行才存在首根可画的环比柱
  if (isGain) {
    let lastValidIndex = -1
    for (let i = rows.length - 1; i >= 0; i--) {
      if (isUsableContributionRow(rows[i])) {
        lastValidIndex = i
        break
      }
    }
    if (lastValidIndex === -1 || findPrevValidIndex(rows, lastValidIndex) === -1) {
      return {} as EChartsCoreOption
    }
  }

  // 每行相对其前一个有效行的基准索引（gain 专用；amount 不参与）
  const prevValidIndices = isGain ? rows.map((_, i) => findPrevValidIndex(rows, i)) : null

  const dates = rows.map((r) => r.date)

  const partSeries = orderedParts.map((meta, index) => {
    const color = CHART_COLORS[index % CHART_COLORS.length]
    const data = rows.map((row, i) => {
      if (!isGain) return toAlignedAmountValue(row, meta.part)
      const prevIndex = prevValidIndices ? prevValidIndices[i] : -1
      if (prevIndex === -1) return null
      return toDailyDeltaValue(row, meta.part, rows[prevIndex])
    })
    if (isGain) {
      // 日环比：柱状（面积不适合正负交替）；同一 stack —— ECharts bar+stack 对负值
      // 按 stack 从 0 向下叠（正贡献向上、负贡献/拖累向下），属常规用法。
      return {
        name: meta.part,
        type: 'bar',
        stack: stackId,
        data,
        itemStyle: { color },
        barMaxWidth: 26
      }
    }
    return {
      name: meta.part,
      type: 'line',
      stack: stackId,
      symbol: 'none',
      smooth: true,
      connectNulls: false, // 缺失日断点空开，不做跨日连线
      data,
      lineStyle: { width: 1.2, color },
      itemStyle: { color },
      areaStyle: { color, opacity: 0.72 }
    }
  })

  const legendData = orderedParts.map((meta) => meta.part)

  // 件套成品价折线只在绝对金额模式叠加，仅作总额比较；gain 档柱合计即当日涨跌，叠加反而重复
  const series = isGain
    ? partSeries
    : [
        ...partSeries,
        {
          name: SET_PRICE_SERIES_NAME,
          type: 'line',
          symbol: 'none',
          smooth: true,
          connectNulls: true,
          data: rows.map((row) => row.setPrice),
          lineStyle: { width: 2, color: SET_PRICE_COLOR },
          itemStyle: { color: SET_PRICE_COLOR }
        }
      ]

  if (!isGain) legendData.push(SET_PRICE_SERIES_NAME)

  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: unknown) => {
        const pArr = params as Array<{
          axisValue: string
          dataIndex: number
          marker: string
          seriesName: string
          value: number | null | undefined
        }>
        if (!pArr || !pArr.length) return ''
        const dataIndex = pArr[0].dataIndex
        const row = rows[dataIndex]
        let html = `<div style="margin-bottom:4px;font-weight:bold;">${pArr[0].axisValue}</div>`
        // 部位行按「当日贡献值」数值降序（贡献大者在上），件套成品价行恒排最后
        const displayRows = sortTooltipSeriesForDisplay(pArr)
        displayRows.forEach((p) => {
          const nv = p.value
          const label = `${p.marker ?? ''} ${p.seriesName}:`
          if (p.seriesName === SET_PRICE_SERIES_NAME) {
            html += `<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;">
              <span>${label}</span>
              <span><b>${nv.toFixed(2)}</b> 元/公斤</span>
            </div>`
            return
          }
          if (isGain) {
            // 日环比增量，可带 ± 号
            const signed = nv >= 0 ? '+' : ''
            html += `<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;">
              <span>${label}</span>
              <span><b>${signed}${nv.toFixed(2)}</b> 元/公斤</span>
            </div>`
          } else {
            html += `<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;">
              <span>${label}</span>
              <span><b>${nv.toFixed(2)}</b> 元/公斤</span>
            </div>`
          }
        })
        if (isGain && row) {
          // 标注环比基准日，帮助理解「相对前一有效交易日」的语义
          const prevIndex = prevValidIndices ? prevValidIndices[dataIndex] : -1
          if (prevIndex !== -1) {
            html += `<div style="margin-top:4px;color:#909399;font-size:12px;">环比基准日: ${rows[prevIndex].date}</div>`
          }
        }
        // 绝对金额模式额外显示当日折价系数 k
        if (!isGain && row) {
          const kText = row.k !== null && row.k !== undefined ? Number(row.k).toFixed(4) : '-'
          html += `<div style="margin-top:4px;color:#909399;font-size:12px;">折价系数 k: ${kText}</div>`
        }
        return html
      }
    },
    legend: {
      type: 'scroll',
      data: legendData,
      top: 8,
      left: 'center',
      itemGap: 10,
      textStyle: { fontSize: 12 }
    },
    grid: {
      top: 40,
      left: '3%',
      right: '4%',
      bottom: '15%',
      containLabel: true
    },
    dataZoom: [
      { type: 'slider', start: 0, end: 100, bottom: 10, height: 20 },
      { type: 'inside', start: 0, end: 100 }
    ],
    xAxis: {
      type: 'category',
      // 柱状需留出柱宽（bar 居中）；线/面积图取 boundaryGap:false 铺满边界
      boundaryGap: isGain ? true : false,
      data: dates,
      axisLine: { lineStyle: { color: '#dcdfe6' } },
      axisLabel: {
        formatter: (val: string) => (val.length > 7 ? val.substring(5) : val),
        fontSize: 10
      }
    },
    yAxis: isGain
      ? {
          type: 'value',
          name: '日环比(元/公斤)',
          scale: true,
          // bar+stack 的柱子一律从 0 起画（正贡献向上、负贡献向下），轴范围必须强制含 0：
          // scale:true 下全负区间（连续下跌）会把上界取成数据最大值（仍是负数），
          // 0 落在可视范围外 → 柱子被裁/错位。函数形式由 ECharts 传入自适应后的
          // {min,max}，仅做 min(0,·) / max(0,·) 夹取，保持纯派生、无副作用。
          min: (value: { min: number; max: number }) => Math.min(0, value.min),
          max: (value: { min: number; max: number }) => Math.max(0, value.max),
          splitLine: { lineStyle: { type: 'dashed', color: '#ebeef5' } },
          // y 轴标签统一保留 1 位小数，避免浮点精度误差（如 1.4000000000000002）直接上屏
          axisLabel: { formatter: (v: number | string) => Number(v).toFixed(1) }
        }
      : {
          type: 'value',
          name: '金额(元/公斤)',
          scale: true,
          splitLine: { lineStyle: { type: 'dashed', color: '#ebeef5' } },
          // y 轴标签统一保留 1 位小数，避免浮点精度误差（如 1.4000000000000002）直接上屏
          axisLabel: { formatter: (v: number | string) => Number(v).toFixed(1) }
        },
    series
  } as EChartsCoreOption
}

/** composable 入参：全部为响应式引用，composable 只做纯派生包装 */
export interface UseContributionChartOptionArgs {
  contributionData: ComputedRef<DailyContributionRow[]>
  viewMode: Ref<ContributionViewMode> | ComputedRef<ContributionViewMode>
  partsMeta: ComputedRef<ContributionPartMeta[]>
}

/**
 * 件套价值构成图 option composable。
 *
 * 纯派生、无副作用、不做数据联动；chartOption 随任一入参变化而重建。
 */
export function useBeefSetContributionChartOption(args: UseContributionChartOptionArgs) {
  const chartOption = computed<EChartsCoreOption>(() =>
    buildContributionChartOption({
      rows: args.contributionData.value,
      viewMode: args.viewMode.value,
      partsMeta: args.partsMeta.value
    })
  )

  return { chartOption }
}
