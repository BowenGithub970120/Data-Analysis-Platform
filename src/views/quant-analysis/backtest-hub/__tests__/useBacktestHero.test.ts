import { describe, expect, it } from 'vitest'
import { computed, ref } from 'vue'
import type { BacktestResult } from '@/types/quant-analysis'
import { useBacktestGate } from '../composables/useBacktestGate'
import { useBacktestHero, type UseBacktestHeroDeps } from '../composables/useBacktestHero'

function makeResult(overrides: Partial<BacktestResult> = {}): BacktestResult {
  return {
    id: 'bt_1',
    strategyName: '测试策略',
    strategyType: 'ma_cross',
    stockCode: '600000',
    startDate: '2024-01-01',
    endDate: '2024-12-31',
    totalReturn: 0.25,
    annualReturn: 0.25,
    maxDrawdown: -0.1,
    sharpeRatio: 1.5,
    winRate: 0.55,
    profitLossRatio: 1.8,
    returns: [0.01, 0.02],
    equityCurve: [100, 101, 103],
    timestamps: ['2024-01-02', '2024-01-03', '2024-01-04'],
    trades: [],
    createdAt: '2025-01-01T00:00:00Z',
    ...overrides
  } as BacktestResult
}

function setup(options: {
  result?: BacktestResult | null
  hasEvalData?: boolean
  hasAnyResult?: boolean
  isCancelled?: boolean
  isBatch?: boolean
  batchResultList?: BacktestResult[]
  failureReason?: string
  failureHint?: string
}) {
  const latestBacktestResult = ref<BacktestResult | null>(options.result ?? null)
  const batchResultList = ref<BacktestResult[]>(options.batchResultList ?? [])
  const { gate, kpis } = useBacktestGate(latestBacktestResult)
  const deps: UseBacktestHeroDeps = {
    hasAnyResult: computed(
      () =>
        options.hasAnyResult ??
        (!!latestBacktestResult.value || !!options.hasEvalData || batchResultList.value.length > 0)
    ),
    hasEvalData: computed(() => options.hasEvalData ?? true),
    isCancelled: computed(() => !!options.isCancelled),
    isBatch: computed(() => options.isBatch ?? batchResultList.value.length > 1),
    latestFailureReason: computed(() => options.failureReason ?? ''),
    latestFailureHint: computed(() => options.failureHint ?? ''),
    latestTaskStatusText: computed(() => '任务已取消'),
    batchResultList,
    batchHeadline: computed(() => ({
      count: batchResultList.value.length,
      avgReturn: batchResultList.value.length
        ? batchResultList.value.reduce((s, r) => s + r.totalReturn, 0) /
          batchResultList.value.length
        : 0,
      positiveRate: batchResultList.value.length
        ? (batchResultList.value.filter((r) => r.totalReturn > 0).length /
            batchResultList.value.length) *
          100
        : 0,
      bestSymbol: batchResultList.value[0]?.stockCode || '-',
      worstSymbol: batchResultList.value[batchResultList.value.length - 1]?.stockCode || '-'
    })),
    gate
  }
  return { ...useBacktestHero(deps), gate, kpis, batchResultList, latestBacktestResult }
}

describe('useBacktestHero 决策首屏', () => {
  it('无结果态：WAIT 且不启用推进按钮', () => {
    const { heroVerdict, disabledReason, basisChips } = setup({ result: null, hasAnyResult: false })
    expect(heroVerdict.value.code).toBe('WAIT')
    expect(heroVerdict.value.headline).toBe('等待回测结果')
    expect(heroVerdict.value.details[0]?.text).toBe('运行回测后结论与下一步将在此生成')
    expect(disabledReason.value).toBe('请先运行一次回测')
    expect(basisChips.value).toEqual([])
  })

  it('取消态：中性 WAIT，不报 FAIL', () => {
    const { heroVerdict, disabledReason } = setup({ result: null, isCancelled: true })
    expect(heroVerdict.value.code).toBe('WAIT')
    expect(heroVerdict.value.cls).toBe('wait')
    expect(heroVerdict.value.headline).toBe('最近一次回测已取消')
    expect(disabledReason.value).toBe('最近一次回测已取消，请重新执行')
  })

  it('失败态：FAIL + 失败原因与提示', () => {
    const { heroVerdict, disabledReason } = setup({
      result: null,
      failureReason: '行情数据为空',
      failureHint: '请检查日期范围'
    })
    expect(heroVerdict.value.code).toBe('FAIL')
    expect(heroVerdict.value.headline).toBe('回测执行失败')
    expect(heroVerdict.value.details.map((d) => d.text)).toEqual([
      '失败原因：行情数据为空',
      '请检查日期范围'
    ])
    expect(disabledReason.value).toBe('最近一次回测失败：行情数据为空')
  })

  it('单结果 PASS：3/3 达标、依据 chips、无禁用原因', () => {
    const { heroVerdict, basisChips, disabledReason } = setup({ result: makeResult() })
    expect(heroVerdict.value.code).toBe('PASS')
    expect(heroVerdict.value.headline).toBe('已通过实盘准入（3/3 项达标）')
    expect(basisChips.value).toHaveLength(3)
    expect(basisChips.value.every((c) => c.cls === 'is-ok')).toBe(true)
    expect(disabledReason.value).toBe('')
  })

  it('单结果 WARN/FAIL：按未达标项数输出结论与禁用原因', () => {
    const warn = setup({ result: makeResult({ sharpeRatio: 0.8 }) })
    expect(warn.heroVerdict.value.code).toBe('WARN')
    expect(warn.heroVerdict.value.headline).toBe('1 项准入未达标')
    expect(warn.disabledReason.value).toContain('夏普比率 0.80 未达红线 > 1.0')

    const fail = setup({ result: makeResult({ sharpeRatio: 0.8, winRate: 0.3 }) })
    expect(fail.heroVerdict.value.code).toBe('FAIL')
    expect(fail.heroVerdict.value.headline).toBe('未通过实盘准入（2/3 项未达标）')
    expect(fail.disabledReason.value).toContain('交易胜率 +30.0% 未达红线 > 40%')
  })

  it('缺少收益序列时优先提示 hasEvalData 原因', () => {
    const { disabledReason } = setup({
      result: makeResult({ returns: [], equityCurve: [] }),
      hasEvalData: false
    })
    expect(disabledReason.value).toBe('缺少净值/收益序列，无法评估绩效与推进下一步')
  })

  it('批量态：只从 batchHeadline 派生，不显示 gate.code，且禁用推进', () => {
    const list = [
      makeResult({ stockCode: '600000', totalReturn: 0.2 }),
      makeResult({ stockCode: '000001', totalReturn: -0.05, sharpeRatio: 0.5 })
    ]
    // 模拟「已有单结果 PASS + 新增批量结果」：批量结论不得被单结果 gate 污染
    const { heroVerdict, basisChips, disabledReason, gate } = setup({
      result: makeResult(),
      batchResultList: list
    })
    expect(heroVerdict.value.showCode).toBe(false)
    expect(heroVerdict.value.headline).toBe('批量回测完成：2 个标的')
    expect(heroVerdict.value.details[0]?.text).toContain('最优 600000 / 最弱 000001')
    expect(basisChips.value[0]?.text).toBe('1/2 个标的满足实盘准入')
    expect(basisChips.value[1]?.text).toBe('统计口径与单结果准入一致')
    expect(disabledReason.value).toBe('批量结果含 2 个标的，请先『查看』聚焦单个标的')
    // gate 来自单结果，但批量态不得依赖它
    expect(gate.value.code).toBe('PASS')
  })

  it('最大回撤 KPI 使用中性色，避免绿色数字与红色未达标同卡冲突', () => {
    const { kpis } = setup({ result: makeResult({ maxDrawdown: -0.25 }) })
    const drawdown = kpis.value.find((k) => k.key === 'maxDrawdown')
    expect(drawdown?.tone).toBe('')
    expect(drawdown?.admission).toBe(false)
  })
})
