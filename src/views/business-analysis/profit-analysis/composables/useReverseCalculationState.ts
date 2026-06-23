import { ref, computed, watch } from 'vue'
import type { ProfitFormData } from '../utils/types'
import type {
  ReverseCalculationMode,
  ReverseCalculationVariable
} from '../utils/types/reverseTypes'

export function useReverseCalculationState(formData: () => Partial<ProfitFormData>) {
  // --- 基础状态 ---
  const reverseMode = ref<ReverseCalculationMode>('netProfit')
  const targetNetProfit = ref<number | null>(null)
  const targetProfitRate = ref<number | null>(null)
  const targetFundProfitRate = ref<number | null>(null)
  const activeCollapse = ref<string[]>([])

  // --- 代理模式变量选择 ---
  const selectedVariables = ref<ReverseCalculationVariable[]>([
    'clientServiceFeeRate',
    'clientWarehouseUnitPrice',
    'clientInOutFee'
  ])

  // --- 约束条件 ---
  const constraints = ref({
    salesPrice: { min: null as number | null, max: null as number | null },
    clientServiceFeeRate: {
      min: formData()?.sales?.clientServiceFeeRate ?? 0,
      max: 30
    },
    clientWarehouseUnitPrice: { min: null as number | null, max: null as number | null },
    clientInOutFee: { min: null as number | null, max: null as number | null },
    clientOtherFees: { min: null as number | null, max: null as number | null },
    totalRevenue: { enabled: true }
  })

  // --- 计算属性 ---
  const isAgentMode = computed(() => formData()?.sales?.businessMode === 'agent')

  const isMultiVariable = computed(() => isAgentMode.value && selectedVariables.value.length > 1)

  const canCalculate = computed(() => {
    let hasTarget = false
    if (reverseMode.value === 'netProfit')
      hasTarget = targetNetProfit.value !== null && targetNetProfit.value > 0
    if (reverseMode.value === 'profitRate')
      hasTarget = targetProfitRate.value !== null && targetProfitRate.value > 0
    if (reverseMode.value === 'fundProfitRate')
      hasTarget = targetFundProfitRate.value !== null && targetFundProfitRate.value > 0

    if (isAgentMode.value) return hasTarget && selectedVariables.value.length > 0
    return hasTarget
  })

  // --- 监听业务模式变化 ---
  watch(
    () => formData()?.sales?.businessMode,
    (newMode) => {
      if (newMode === 'agent' && selectedVariables.value.length === 0) {
        selectedVariables.value = [
          'clientServiceFeeRate',
          'clientWarehouseUnitPrice',
          'clientInOutFee'
        ]
      }
    },
    { immediate: true }
  )

  return {
    reverseMode,
    targetNetProfit,
    targetProfitRate,
    targetFundProfitRate,
    activeCollapse,
    selectedVariables,
    constraints,
    isAgentMode,
    isMultiVariable,
    canCalculate
  }
}
