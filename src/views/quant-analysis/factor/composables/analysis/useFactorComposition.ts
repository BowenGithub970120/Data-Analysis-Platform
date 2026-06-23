// ── useFactorComposition.ts ─────────────────────────────────────────────────
// 因子加权合成 composable（状态 + 操作）
// 纯前端计算：权重归一化 + 加权求和，IC 预览调用单因子接口
// =============================================================================

import { ref, reactive, computed } from 'vue'
import { ElMessage } from '@/utils/element'
import { factorApi } from '@/api/quant/factor'
import { useGlobalParams } from '../core/useGlobalParams'
import { useFactorState } from '../core/useFactorState'
import { factorList as sharedFactorList } from './useSingleFactor'
import { useQuantFactorStore } from '@/store/modules/quant-factor'

// ── 类型 ──────────────────────────────────────────────────────────────────

export interface WeightedFactor {
  factorName: string
  label: string
  weight: number // 0-100，用户输入百分比
  category: string
}

export interface CompositionScheme {
  name: string
  factors: WeightedFactor[]
  createdAt: string
}

// ── State ──────────────────────────────────────────────────────────────────

export const weightedFactors = ref<WeightedFactor[]>([])
export const schemeName = ref('我的因子组合')
export const compositionLoading = ref(false)

/** 合成因子 IC 预览结果 */
export const compositionPreview = reactive({
  icMean: null as number | null,
  icir: null as number | null,
  icWinRate: null as number | null,
  compositeName: ''
})

/** 保存的方案列表 */
export const savedSchemes = ref<CompositionScheme[]>([])

// ── Computed ──────────────────────────────────────────────────────────────

/** 归一化后的权重（总和 = 100%） */
export const normalizedWeights = computed(() => {
  const total = weightedFactors.value.reduce((sum, f) => sum + f.weight, 0)
  if (total === 0) return weightedFactors.value.map((f) => ({ ...f, normalizedWeight: 0 }))
  return weightedFactors.value.map((f) => ({
    ...f,
    normalizedWeight: f.weight / total
  }))
})

/** 因子库可用因子（排除已添加的） */
export const availableFactors = computed(() => {
  const usedNames = new Set(weightedFactors.value.map((f) => f.factorName))
  return sharedFactorList.value.filter((f) => !usedNames.has(f.value))
})

// ── Actions ───────────────────────────────────────────────────────────────

/** 添加因子到加权列表 */
export function addFactor(factorName: string) {
  const f = sharedFactorList.value.find((item) => item.value === factorName)
  if (!f) return
  if (weightedFactors.value.some((wf) => wf.factorName === factorName)) {
    ElMessage.warning('该因子已添加')
    return
  }
  weightedFactors.value.push({
    factorName: f.value,
    label: f.label,
    weight: 20, // 默认 20%
    category: f.category ?? ''
  })
}

/** 移除因子 */
export function removeFactor(factorName: string) {
  const idx = weightedFactors.value.findIndex((f) => f.factorName === factorName)
  if (idx !== -1) weightedFactors.value.splice(idx, 1)
}

/** 更新因子权重 */
export function updateWeight(factorName: string, weight: number) {
  const f = weightedFactors.value.find((wf) => wf.factorName === factorName)
  if (f) f.weight = Math.max(0, Math.min(100, weight))
}

/** 自动归一化（等权） */
export function equalizeWeights() {
  if (weightedFactors.value.length === 0) return
  const equal = Math.round(100 / weightedFactors.value.length)
  weightedFactors.value.forEach((f) => (f.weight = equal))
  // 修正余数给第一个
  const remainder = 100 - equal * weightedFactors.value.length
  if (remainder > 0) weightedFactors.value[0].weight += remainder
}

/** 按 ICIR 加权（#8 修复：从因子库读取 ICIR 实现加权） */
export function icirWeighted() {
  const factorStore = useQuantFactorStore()
  if (weightedFactors.value.length === 0) return

  // 从因子库收集各因子的 ICIR
  const icirMap = new Map<string, number>()
  for (const wf of weightedFactors.value) {
    const libFactor = factorStore.factorLibrary.find((f) => f.name === wf.factorName)
    const icir = libFactor?.icIR ?? 0
    icirMap.set(wf.factorName, Math.abs(icir)) // 取绝对值，负 ICIR 也有区分度
  }

  // 如果所有因子都没有 ICIR 数据，回退等权
  const totalAbsIcir = Array.from(icirMap.values()).reduce((s, v) => s + v, 0)
  if (totalAbsIcir === 0) {
    ElMessage.info('因子库中暂无 ICIR 数据，已回退为等权')
    equalizeWeights()
    return
  }

  // 按绝对 ICIR 比例分配权重
  for (const wf of weightedFactors.value) {
    const absIcir = icirMap.get(wf.factorName) ?? 0
    wf.weight = Math.round((absIcir / totalAbsIcir) * 100)
  }

  // 修正余数给 ICIR 最大的因子
  const total = weightedFactors.value.reduce((s, f) => s + f.weight, 0)
  const remainder = 100 - total
  if (remainder !== 0) {
    const maxIcirFactor = weightedFactors.value.reduce((best, f) =>
      (icirMap.get(f.factorName) ?? 0) > (icirMap.get(best.factorName) ?? 0) ? f : best
    )
    maxIcirFactor.weight += remainder
  }

  ElMessage.success('已按 ICIR 加权分配权重')
}

/** 运行合成预览（快速 IC 校验） */
export async function runCompositionPreview() {
  if (weightedFactors.value.length < 2) {
    ElMessage.warning('至少需要 2 个因子')
    return
  }

  const { state: globalParams, modeParams } = useGlobalParams()
  compositionLoading.value = true

  try {
    // 并发调用所有因子，取各因子 IC 数据计算加权合成 IC
    const results = await Promise.allSettled(
      weightedFactors.value.map((f) =>
        factorApi.analyzeSingle({
          symbol: globalParams.symbol,
          factor_name: f.factorName,
          period: globalParams.period,
          count: globalParams.count,
          forward_days: Number(modeParams.single.forwardDays) || 5
        })
      )
    )

    // 按权重计算加权 IC
    let weightedICMean = 0
    let weightedICIR = 0
    let weightedICWinRate = 0
    let totalWeight = 0

    for (let i = 0; i < results.length; i++) {
      const r = results[i]
      if (r.status !== 'fulfilled') continue
      const res = r.value
      const summaryMap = res?.tear_sheet?.ic_analysis?.ic_summary
      if (!summaryMap) continue
      const firstKey = Object.keys(summaryMap)[0]
      const summary = firstKey ? summaryMap[firstKey] : null
      if (!summary) continue

      const w = normalizedWeights.value[i]?.normalizedWeight ?? 0
      weightedICMean += (summary.mean ?? 0) * w
      weightedICIR += (summary.ir ?? 0) * w
      weightedICWinRate += (summary.positive_rate ?? 0) * w
      totalWeight += w
    }

    if (totalWeight > 0) {
      compositionPreview.icMean = weightedICMean / totalWeight
      compositionPreview.icir = weightedICIR / totalWeight
      compositionPreview.icWinRate = weightedICWinRate / totalWeight
    }

    // 合成因子名称
    compositionPreview.compositeName = weightedFactors.value
      .map((f) => f.label)
      .slice(0, 3)
      .join('+')
    if (weightedFactors.value.length > 3) compositionPreview.compositeName += '...'

    ElMessage.success(
      `合成因子 IC 预览已更新（${results.filter((r) => r.status === 'fulfilled').length} 个因子）`
    )
  } catch (err: unknown) {
    ElMessage.error(err instanceof Error ? err.message : '合成预览失败')
  } finally {
    compositionLoading.value = false
  }
}

/** 保存方案 */
export function saveScheme() {
  if (weightedFactors.value.length < 2) {
    ElMessage.warning('至少需要 2 个因子')
    return
  }

  const scheme: CompositionScheme = {
    name: schemeName.value,
    factors: [...weightedFactors.value],
    createdAt: new Date().toISOString()
  }

  const idx = savedSchemes.value.findIndex((s) => s.name === scheme.name)
  if (idx !== -1) {
    savedSchemes.value[idx] = scheme
  } else {
    savedSchemes.value.push(scheme)
  }

  ElMessage.success(`方案「${scheme.name}」已保存`)
}

/** 加载方案 */
export function loadScheme(scheme: CompositionScheme) {
  schemeName.value = scheme.name
  weightedFactors.value = [...scheme.factors]
  ElMessage.success(`已加载方案「${scheme.name}」`)
}

/** 导出到回测 */
export function exportToBacktest() {
  if (weightedFactors.value.length < 2) {
    ElMessage.warning('至少需要 2 个因子')
    return
  }

  const { state: globalParams } = useGlobalParams()
  const factorStore = useQuantFactorStore()

  // 保存合成因子到因子库
  const totalWeight = weightedFactors.value.reduce((s, f) => s + f.weight, 0)
  const name = `composite_${schemeName.value}_${Date.now()}`

  factorStore.addFactor({
    name,
    assetType:
      globalParams.symbol?.endsWith('.SH') || globalParams.symbol?.endsWith('.SZ')
        ? ('stock' as const)
        : ('futures' as const),
    icMean: compositionPreview.icMean ?? 0,
    icIR: compositionPreview.icir ?? 0,
    icStd: 0,
    winRate: compositionPreview.icWinRate ?? 0,
    icSeries: [],
    timestamps: [],
    paramsSnapshot: {
      type: 'composition',
      factors: weightedFactors.value.map((f) => ({
        name: f.factorName,
        weight: f.weight / totalWeight
      }))
    }
  })

  // 跳转回测
  import('vue-router')
    .then(({ useRouter }) => {
      const router = useRouter()
      router.push({
        path: '/quant-analysis/backtest',
        query: {
          factorNames: weightedFactors.value.map((f) => f.factorName).join(','),
          weights: weightedFactors.value.map((f) => (f.weight / totalWeight).toFixed(3)).join(','),
          symbol: globalParams.symbol,
          period: globalParams.period
        }
      })
      ElMessage.success('合成因子已保存，正在跳转到回测页面...')
    })
    .catch(() => {
      ElMessage.error('跳转回测页面失败')
    })
}

/** 清空 */
export function clearComposition() {
  weightedFactors.value = []
  compositionPreview.icMean = null
  compositionPreview.icir = null
  compositionPreview.icWinRate = null
  compositionPreview.compositeName = ''
}

// ── Composable 入口 ────────────────────────────────────────────────────────

export function useFactorComposition() {
  return {
    weightedFactors,
    schemeName,
    compositionLoading,
    compositionPreview,
    savedSchemes,
    normalizedWeights,
    availableFactors,
    addFactor,
    removeFactor,
    updateWeight,
    equalizeWeights,
    icirWeighted,
    runCompositionPreview,
    saveScheme,
    loadScheme,
    exportToBacktest,
    clearComposition
  }
}
