/**
 * useInsightNarrative
 * 管理层叙述 + 执行摘要 + 空状态检测
 *
 * 从 useInsightComputed 拆分（原 542 行），职责：面向管理层的文字叙述
 */
import { computed, type ComputedRef } from 'vue'
import { useMarketInsightStore } from '@/store/modules/market-insight'
import { useInsightFormatters } from './useInsightFormatters'

interface NarrativeExternals {
  forecastDelta: ComputedRef<number>
  accuracyNarrative: ComputedRef<string>
  selectedModelBusinessLabel: ComputedRef<string>
  modelTrustSignal: ComputedRef<string>
}

export function useInsightNarrative(externals: NarrativeExternals) {
  const store = useMarketInsightStore()
  const { formatTon, formatPercent } = useInsightFormatters()
  const { forecastDelta, accuracyNarrative, selectedModelBusinessLabel, modelTrustSignal } =
    externals

  const forecastDirectionLabel = computed(() => (forecastDelta.value >= 0 ? '上行' : '下行'))

  // ── 文本叙述 ──────────────────────────────────────────────────
  const summaryTextSections = computed(() => {
    const raw = String(store.summary?.summary_text || '').trim()
    if (!raw) return [] as string[]
    return raw
      .split(/(?=【)/)
      .map((item) => item.trim())
      .filter(Boolean)
  })
  const executiveSummary = computed(() => {
    const month = store.summary?.target_month || '目标月份'
    const total = formatTon(store.summary?.total_forecast)
    const confidence = store.summary?.confidence_level || '待评估'
    const direction = forecastDirectionLabel.value === '上行' ? '较上一期上行' : '较上一期下行'
    return `${month} 预计进口 ${total}，${direction}，当前判断为${confidence}。`
  })
  const executiveBulletPoints = computed(() => [
    `主模型为${store.summary?.selected_model || '—'}，${selectedModelBusinessLabel.value}`,
    `历史平均误差率 ${formatPercent(store.summary?.selected_model_metrics.mape)}，${accuracyNarrative.value}`,
    `当前稳定性判断：${modelTrustSignal.value}`
  ])
  const managementStatement = computed(() => {
    const month = store.summary?.target_month || '目标月份'
    return `${month} 预测总进口量为 ${formatTon(store.summary?.total_forecast)}，预测置信度为 ${store.summary?.confidence_level || '待评估'}，建议将其作为下阶段采购与跟单节奏的主参考。`
  })
  const managementActions = computed(() => [
    `${forecastDirectionLabel.value === '上行' ? '准备承接增量需求' : '控制节奏避免高估需求'}`,
    `${accuracyNarrative.value}，汇报时建议附带"模型误差区间"口径。`
  ])
  const emptyStateMessage = computed(() => {
    if (store.loading) return ''
    if (!store.summary) return '暂无可展示的行情洞察结果，请先确认已导入进口数据。'
    if (!store.totalSeriesRows.length && !store.forecastTimelineRows.length)
      return '暂无趋势数据，请调整目标月份或重新同步数据源。'
    return ''
  })

  return {
    summaryTextSections,
    executiveSummary,
    executiveBulletPoints,
    managementStatement,
    managementActions,
    emptyStateMessage
  }
}
