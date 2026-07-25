// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
/**
 * 海关总署 4 段子图 computed（全品类总量 / 分贸易方式 / 大类 / 分省份）
 */
import { computed, type Ref } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import { CHART_COLORS } from './chartColors'
import {
  createBaseOption,
  getEmptyChartOption,
  extractAllSeries,
  getUnifiedDates,
  alignToDates,
  type SheetData
} from './chartOptions'
import { CUSTOMS_HS8_PRODUCTS, PROVINCE_PRODUCT_OPTIONS } from './chartDataFetch'

/** metric → (单位, y 轴标签, 是否除以 10000 转万美元) */
function getMetricDecorations(metric: string): {
  yAxisName: string
  convertToWanUsd: boolean
  convertToTons?: boolean
} {
  if (metric === '进口数量')
    return { yAxisName: '吨', convertToWanUsd: false, convertToTons: true }
  if (metric === '进口金额') return { yAxisName: '万美元', convertToWanUsd: true }
  if (metric === '进口均价') return { yAxisName: '美元/吨', convertToWanUsd: false }
  return { yAxisName: '', convertToWanUsd: false }
}

export function useCustomsCharts(
  chartDataSheets: Ref<Record<string, SheetData>>,
  customsTotalMetric: Ref<string>,
  customsTradeModeProduct: Ref<string>,
  customsProvinceProduct: Ref<string>,
  customsProvinceMetric: Ref<string>
) {
  // ① 全品类总量（8位）：1 个 chart，series = 5 个 8 位产品
  const customsTotalOption = computed<EChartsCoreOption>(() => {
    const sheet = chartDataSheets.value['customs-total']
    const metric = customsTotalMetric.value
    const deco = getMetricDecorations(metric)
    if (!sheet) return getEmptyChartOption(`全品类总量（8位HS）— ${metric}`)
    const all = extractAllSeries(sheet.pivotRows)
    if (!all.length) return getEmptyChartOption(`全品类总量（8位HS）— ${metric}`)
    const dates = getUnifiedDates(all)
    return createBaseOption(
      `全品类总量（8位HS）— ${metric}`,
      dates,
      all.map((s, i) => ({
        name: s.name,
        data: alignToDates(s, dates).map((v) =>
          v == null
            ? null
            : deco.convertToWanUsd
              ? Math.round((v / 10000) * 100) / 100
              : deco.convertToTons
                ? Math.round((v / 1000) * 100) / 100
                : v
        ),
        color: CHART_COLORS[i % CHART_COLORS.length]
      })),
      {
        subtitle: `数据源：海关总署 | 8位HS编码 | ${metric} | 更新频率：月度`,
        yAxisName: deco.yAxisName
      }
    )
  })

  // ② 分贸易方式（8位）：1 个 chart，series = 5 个 trade_mode（堆叠）
  const customsTradeModeOption = computed<EChartsCoreOption>(() => {
    const sheet = chartDataSheets.value['customs-trade-mode']
    const productShort =
      customsTradeModeProduct.value === '合计'
        ? '合计'
        : customsTradeModeProduct.value.split('（')[0]
    if (!sheet) return getEmptyChartOption(`分贸易方式进口数量 — ${productShort}`)
    const all = extractAllSeries(sheet.pivotRows)
    if (!all.length) return getEmptyChartOption(`分贸易方式进口数量 — ${productShort}`)
    const dates = getUnifiedDates(all)
    return createBaseOption(
      `分贸易方式进口数量 — ${productShort}`,
      dates,
      all.map((s, i) => ({
        name: s.name,
        data: alignToDates(s, dates).map((v) =>
          v == null ? null : Math.round((v / 1000) * 100) / 100
        ),
        color: CHART_COLORS[i % CHART_COLORS.length],
        stack: 'total',
        areaStyle: true
      })),
      {
        subtitle: `数据源：海关总署 | 8位HS编码 | 进口数量 | 按贸易方式堆叠 | 更新频率：月度`,
        yAxisName: '吨'
      }
    )
  })

  // ③ 牛及细分牛肉大类（4/6位）：1 个 chart，series = 4 个 4/6 位大类
  const customsCategoryOption = computed<EChartsCoreOption>(() => {
    const sheet = chartDataSheets.value['customs-category']
    if (!sheet) return getEmptyChartOption('牛及细分牛肉大类月度进口金额（4/6位HS）')
    const all = extractAllSeries(sheet.pivotRows)
    if (!all.length) return getEmptyChartOption('牛及细分牛肉大类月度进口金额（4/6位HS）')
    const dates = getUnifiedDates(all)
    return createBaseOption(
      '牛及细分牛肉大类月度进口金额（4/6位HS）',
      dates,
      all.map((s, i) => ({
        name: s.name,
        data: alignToDates(s, dates).map((v) =>
          v == null ? null : Math.round((v / 10000) * 100) / 100
        ),
        color: CHART_COLORS[i % CHART_COLORS.length]
      })),
      {
        subtitle: '数据源：海关总署 | 4/6位HS大类 | 进口金额（万美元） | 更新频率：月度',
        yAxisName: '万美元'
      }
    )
  })

  // ④ 分省份（8位）：1 个 chart，series = 17 省份
  const customsProvinceOption = computed<EChartsCoreOption>(() => {
    const sheet = chartDataSheets.value['customs-province']
    const isTotal = customsProvinceProduct.value === '合计'
    const productOption = isTotal
      ? null
      : PROVINCE_PRODUCT_OPTIONS.find((o) => o.value === customsProvinceProduct.value) ||
        PROVINCE_PRODUCT_OPTIONS[0]
    const productLabel = isTotal ? '合计' : productOption!.label
    const metric = customsProvinceMetric.value
    const deco = getMetricDecorations(metric)
    if (!sheet) return getEmptyChartOption(`分省份${metric} — ${productLabel}`)
    const all = extractAllSeries(sheet.pivotRows)
    if (!all.length) return getEmptyChartOption(`分省份${metric} — ${productLabel}`)
    const dates = getUnifiedDates(all)
    return createBaseOption(
      `分省份${metric} — ${productLabel}`,
      dates,
      all.map((s, i) => ({
        name: s.name,
        data: alignToDates(s, dates).map((v) =>
          v == null
            ? null
            : deco.convertToWanUsd
              ? Math.round((v / 10000) * 100) / 100
              : deco.convertToTons
                ? Math.round((v / 1000) * 100) / 100
                : v
        ),
        color: CHART_COLORS[i % CHART_COLORS.length]
      })),
      {
        subtitle: `数据源：海关总署 | 8位HS编码 | ${metric} | 按省份展示 | 更新频率：月度`,
        yAxisName: deco.yAxisName
      }
    )
  })

  return { customsTotalOption, customsTradeModeOption, customsCategoryOption, customsProvinceOption }
}
