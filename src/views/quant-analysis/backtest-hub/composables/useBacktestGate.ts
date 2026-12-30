import { computed, type ComputedRef, type Ref } from 'vue'
import type { BacktestResult } from '@/types/quant-analysis'
import { formatPercent, formatRatio } from '@/utils/format'

/** 实盘准入单一阈值定义（与 OverviewTab 原有准入条件一致） */
export const ADMISSION_THRESHOLDS = {
  sharpe: 1.0,
  maxDrawdown: 0.2,
  winRate: 0.4
} as const

export interface GateCheck {
  key: 'sharpe' | 'maxDrawdown' | 'winRate'
  label: string
  threshold: string
  value: string
  ok: boolean
}

export interface GateState {
  code: 'PASS' | 'WARN' | 'FAIL' | 'WAIT'
  cls: 'pass' | 'warn' | 'fail'
  pass: boolean
  failCount: number
  checks: GateCheck[]
}

export interface ResultKpi {
  key: string
  label: string
  value: string
  tone: 'up' | 'down' | ''
  hint: string
  admission: boolean | null
}

/**
 * 单一准入判定 + 决策首屏 KPI 派生。
 * Hero 状态徽标、4 张 KPI 卡、下一步按钮的禁用态全部读这一份结果。
 */
export function useBacktestGate(result: Ref<BacktestResult | null>): {
  gate: ComputedRef<GateState>
  kpis: ComputedRef<ResultKpi[]>
} {
  const gate = computed<GateState>(() => {
    const r = result.value
    if (!r) {
      return { code: 'WAIT', cls: 'warn', pass: false, failCount: 3, checks: [] }
    }
    const checks: GateCheck[] = [
      {
        key: 'sharpe',
        label: '夏普比率',
        threshold: `> ${ADMISSION_THRESHOLDS.sharpe.toFixed(1)}`,
        value: formatRatio(r.sharpeRatio),
        ok: r.sharpeRatio > ADMISSION_THRESHOLDS.sharpe
      },
      {
        key: 'maxDrawdown',
        label: '最大回撤',
        threshold: `< ${(ADMISSION_THRESHOLDS.maxDrawdown * 100).toFixed(0)}%`,
        value: `${(Math.abs(r.maxDrawdown) * 100).toFixed(2)}%`,
        ok: Math.abs(r.maxDrawdown) < ADMISSION_THRESHOLDS.maxDrawdown
      },
      {
        key: 'winRate',
        label: '交易胜率',
        threshold: `> ${(ADMISSION_THRESHOLDS.winRate * 100).toFixed(0)}%`,
        value: formatPercent(r.winRate, 1),
        ok: r.winRate > ADMISSION_THRESHOLDS.winRate
      }
    ]
    const failCount = checks.filter((c) => !c.ok).length
    return {
      code: failCount === 0 ? 'PASS' : failCount === 1 ? 'WARN' : 'FAIL',
      cls: failCount === 0 ? 'pass' : failCount === 1 ? 'warn' : 'fail',
      pass: failCount === 0,
      failCount,
      checks
    }
  })

  const kpis = computed<ResultKpi[]>(() => {
    const r = result.value
    if (!r) return []
    const checks = gate.value.checks
    return [
      {
        key: 'totalReturn',
        label: '总收益率',
        value: formatPercent(r.totalReturn),
        tone: r.totalReturn >= 0 ? 'up' : 'down',
        hint: `年化 ${formatPercent(r.annualReturn)}`,
        admission: null
      },
      {
        key: 'maxDrawdown',
        label: '最大回撤',
        value: `${(Math.abs(r.maxDrawdown) * 100).toFixed(2)}%`,
        tone: 'down',
        hint: `红线 ${(ADMISSION_THRESHOLDS.maxDrawdown * 100).toFixed(0)}%`,
        admission: checks[1]?.ok ?? null
      },
      {
        key: 'sharpeRatio',
        label: '夏普比率',
        value: formatRatio(r.sharpeRatio),
        tone: '',
        hint: `红线 ${ADMISSION_THRESHOLDS.sharpe.toFixed(1)}`,
        admission: checks[0]?.ok ?? null
      },
      {
        key: 'winRate',
        label: '交易胜率',
        value: formatPercent(r.winRate, 1),
        tone: '',
        hint: `盈亏比 ${formatRatio(r.profitLossRatio)} · 红线 ${(ADMISSION_THRESHOLDS.winRate * 100).toFixed(0)}%`,
        admission: checks[2]?.ok ?? null
      }
    ]
  })

  return { gate, kpis }
}
