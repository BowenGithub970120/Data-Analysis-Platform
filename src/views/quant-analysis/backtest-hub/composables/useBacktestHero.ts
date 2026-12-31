/**
 * useBacktestHero — 决策首屏（结论 → 准入依据 → 下一步禁用原因）单一派生源。
 *
 * 批量态只从 batchHeadline / batchResultList 派生结论，
 * 绝不读取单结果 gate.pass / kpis，也不据此启用推进按钮。
 */
import { computed, type ComputedRef, type Ref } from 'vue'
import type { BacktestResult } from '@/types/quant-analysis'
import { formatPercent } from '@/utils/format'
import { ADMISSION_THRESHOLDS, type GateState } from './useBacktestGate'

export type HeroStatus = 'wait' | 'cancelled' | 'failed' | 'batch' | 'pass' | 'warn' | 'fail'

export interface HeroDetail {
  text: string
  isError?: boolean
}

export interface HeroVerdict {
  status: HeroStatus
  code: string
  cls: string
  headline: string
  details: HeroDetail[]
  showCode: boolean
}

export interface BasisChip {
  text: string
  cls: string
}

export interface HeroBatchHeadline {
  count: number
  avgReturn: number
  positiveRate: number
  bestSymbol: string
  worstSymbol: string
}

export interface UseBacktestHeroDeps {
  hasAnyResult: Readonly<Ref<boolean>>
  hasEvalData: Readonly<Ref<boolean>>
  isCancelled: Readonly<Ref<boolean>>
  isBatch: Readonly<Ref<boolean>>
  latestFailureReason: Readonly<Ref<string>>
  latestFailureHint: Readonly<Ref<string>>
  latestTaskStatusText: Readonly<Ref<string>>
  batchResultList: Readonly<Ref<BacktestResult[]>>
  batchHeadline: Readonly<Ref<HeroBatchHeadline>>
  gate: Readonly<Ref<GateState>>
}

export function useBacktestHero(deps: UseBacktestHeroDeps): {
  heroVerdict: ComputedRef<HeroVerdict>
  basisChips: ComputedRef<BasisChip[]>
  disabledReason: ComputedRef<string>
} {
  const {
    hasAnyResult,
    hasEvalData,
    isCancelled,
    isBatch,
    latestFailureReason,
    latestFailureHint,
    latestTaskStatusText,
    batchResultList,
    batchHeadline,
    gate
  } = deps

  const heroVerdict = computed<HeroVerdict>(() => {
    // 取消/失败任务通常无结果对象，必须先于通用「无结果」判定
    if (isCancelled.value) {
      return {
        status: 'cancelled',
        code: 'WAIT',
        cls: 'wait',
        headline: '最近一次回测已取消',
        details: [{ text: latestTaskStatusText.value }],
        showCode: true
      }
    }
    if (latestFailureReason.value) {
      return {
        status: 'failed',
        code: 'FAIL',
        cls: 'fail',
        headline: '回测执行失败',
        details: [
          { text: `失败原因：${latestFailureReason.value}`, isError: true },
          ...(latestFailureHint.value ? [{ text: latestFailureHint.value }] : [])
        ],
        showCode: true
      }
    }
    if (!hasAnyResult.value) {
      return {
        status: 'wait',
        code: 'WAIT',
        cls: 'wait',
        headline: '等待回测结果',
        details: [{ text: '运行回测后结论与下一步将在此生成' }],
        showCode: true
      }
    }
    if (isBatch.value) {
      const h = batchHeadline.value
      const extent =
        h.bestSymbol !== '-' && h.worstSymbol !== '-'
          ? `，最优 ${h.bestSymbol} / 最弱 ${h.worstSymbol}`
          : ''
      return {
        status: 'batch',
        code: 'BATCH',
        cls: 'batch',
        headline: `批量回测完成：${h.count} 个标的`,
        details: [
          {
            text: `平均收益 ${formatPercent(h.avgReturn)}，正收益占比 ${h.positiveRate.toFixed(1)}%${extent}`
          }
        ],
        showCode: false
      }
    }
    const currentGate = gate.value
    const total = currentGate.checks.length || 3
    const passed = total - currentGate.failCount
    if (currentGate.code === 'PASS') {
      return {
        status: 'pass',
        code: 'PASS',
        cls: 'pass',
        headline: `已通过实盘准入（${passed}/${total} 项达标）`,
        details: [],
        showCode: true
      }
    }
    if (currentGate.code === 'WARN') {
      return {
        status: 'warn',
        code: 'WARN',
        cls: 'warn',
        headline: `${currentGate.failCount} 项准入未达标`,
        details: [],
        showCode: true
      }
    }
    return {
      status: 'fail',
      code: 'FAIL',
      cls: 'fail',
      headline: `未通过实盘准入（${currentGate.failCount}/${total} 项未达标）`,
      details: [],
      showCode: true
    }
  })

  const batchPassCount = computed(
    () =>
      batchResultList.value.filter(
        (r) =>
          r.sharpeRatio > ADMISSION_THRESHOLDS.sharpe &&
          Math.abs(r.maxDrawdown) < ADMISSION_THRESHOLDS.maxDrawdown &&
          r.winRate > ADMISSION_THRESHOLDS.winRate
      ).length
  )

  const basisChips = computed<BasisChip[]>(() => {
    const status = heroVerdict.value.status
    if (status === 'pass' || status === 'warn' || status === 'fail') {
      return gate.value.checks.map((check) => ({
        text: `${check.label} ${check.value} ${check.threshold} ${check.ok ? '✓ 达标' : '✕ 未达标'}`,
        cls: check.ok ? 'is-ok' : 'is-bad'
      }))
    }
    if (status === 'batch') {
      return [
        {
          text: `${batchPassCount.value}/${batchResultList.value.length} 个标的满足实盘准入`,
          cls: ''
        },
        { text: '统计口径与单结果准入一致', cls: '' }
      ]
    }
    return []
  })

  const disabledReason = computed(() => {
    if (isCancelled.value) return '最近一次回测已取消，请重新执行'
    if (latestFailureReason.value) return `最近一次回测失败：${latestFailureReason.value}`
    if (!hasAnyResult.value) return '请先运行一次回测'
    if (isBatch.value)
      return `批量结果含 ${batchResultList.value.length} 个标的，请先『查看』聚焦单个标的`
    if (!hasEvalData.value) return '缺少净值/收益序列，无法评估绩效与推进下一步'
    const failedChecks = gate.value.checks.filter((c) => !c.ok)
    if (failedChecks.length) {
      return failedChecks.map((c) => `${c.label} ${c.value} 未达红线 ${c.threshold}`).join('；')
    }
    return ''
  })

  return { heroVerdict, basisChips, disabledReason }
}
