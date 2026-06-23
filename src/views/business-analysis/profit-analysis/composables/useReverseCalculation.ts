import { ref } from 'vue'
import { ElMessage } from '@/utils/element'
import { reverseCalculationWorkerClient } from '@/utils/workers/reverse-calculation-client'
import { createDefaultConstraints } from '../utils/constraint/constraintChecker'
import type { ProfitFormData } from '../utils/types'
import type {
  ReverseCalculationConfig,
  ReverseCalculationMode,
  ReverseCalculationResult,
  ReverseCalculationVariable
} from '../utils/types/reverseTypes'

export function useReverseCalculation(opts: {
  formData: () => Partial<ProfitFormData>
  reverseMode: () => ReverseCalculationMode
  targetNetProfit: () => number | null
  targetProfitRate: () => number | null
  targetFundProfitRate: () => number | null
  isAgentMode: () => boolean
  isMultiVariable: () => boolean
  selectedVariables: () => ReverseCalculationVariable[]
  constraints: () => Record<string, unknown>
}) {
  const calculating = ref(false)
  const result = ref<ReverseCalculationResult | null>(null)

  const handleCalculate = async () => {
    calculating.value = true
    result.value = null

    try {
      const isAgent = opts.isAgentMode()
      const config: ReverseCalculationConfig = {
        mode: opts.reverseMode(),
        constraints: createDefaultConstraints()
      }

      // 设置目标值
      const mode = opts.reverseMode()
      if (mode === 'netProfit' && opts.targetNetProfit() != null)
        config.targetNetProfit = opts.targetNetProfit()!
      else if (mode === 'profitRate' && opts.targetProfitRate() != null)
        config.targetProfitRate = opts.targetProfitRate()!
      else if (mode === 'fundProfitRate' && opts.targetFundProfitRate() != null)
        config.targetFundProfitRate = opts.targetFundProfitRate()!

      const formData = opts.formData()
      const constraintsRaw = opts.constraints() as Record<
        string,
        { min?: number | null; max?: number | null; enabled?: boolean }
      >

      // 代理模式：构造去除已选 serviceFeeRate 的表单数据
      const formDataForCalculation = isAgent
        ? (() => {
            const useSelectedServiceFeeRate = opts
              .selectedVariables()
              .includes('clientServiceFeeRate')
            if (!useSelectedServiceFeeRate) return formData
            const baseSales = formData.sales
            if (!baseSales) return formData
            return {
              ...formData,
              sales: {
                ...baseSales,
                clientServiceFeeRate: constraintsRaw.clientServiceFeeRate?.min ?? 0
              }
            }
          })()
        : formData

      if (isAgent) {
        const effectiveVariables = opts
          .selectedVariables()
          .filter((v) => v !== 'clientServiceFeeRate')

        if (effectiveVariables.length === 0) {
          ElMessage.warning('请至少选择一个其他收费项进行反算')
          return
        }

        if (effectiveVariables.length > 1) {
          config.agentMultiVariable = { variables: effectiveVariables, ranges: {} }
          for (const variable of effectiveVariables) {
            const c = constraintsRaw[variable as string]
            if (c && (c.min !== null || c.max !== null)) {
              ;(config.agentMultiVariable.ranges! as Record<string, { min: number; max: number }>)[
                variable as Exclude<ReverseCalculationVariable, 'salesPrice'>
              ] = { min: c.min ?? 0, max: c.max ?? 0 }
            }
          }
        } else {
          config.variable = effectiveVariables[0]
          const c = constraintsRaw[effectiveVariables[0] as string]
          if (c && (c.min !== null || c.max !== null)) {
            config.solverConfig = { priceMin: c.min ?? undefined, priceMax: c.max ?? undefined }
          }
        }

        if (constraintsRaw.totalRevenue?.enabled) {
          config.constraints.totalRevenue = {
            enabled: true,
            min: 0,
            type: 'hard',
            name: '总收益约束'
          }
        }
      } else {
        config.variable = 'salesPrice'
        const sp = constraintsRaw.salesPrice
        if (sp && (sp.min !== null || sp.max !== null)) {
          config.solverConfig = { priceMin: sp.min ?? undefined, priceMax: sp.max ?? undefined }
        }
      }

      const calculationResult = await reverseCalculationWorkerClient.execute(
        isAgent ? formDataForCalculation : formData,
        config
      )
      result.value = calculationResult

      if (calculationResult.success) {
        ElMessage.success({
          message: opts.isMultiVariable() ? '多变量反算成功！' : '反算成功！',
          duration: 3000
        })
      } else {
        ElMessage.error({ message: calculationResult.message, duration: 5000 })
      }
    } catch (error: unknown) {
      console.error('反算错误:', error)
      const errorMessage = error instanceof Error ? error.message : '计算过程中发生错误'
      ElMessage.error(errorMessage)
      result.value = {
        success: false,
        status: 'NUMERIC_UNSTABLE',
        message: errorMessage,
        verification: {
          netProfit: 0,
          profitRate: 0,
          fundProfitRate: 0,
          profitPerTon: 0,
          salesRevenueExVAT: 0,
          totalCost: 0
        },
        constraintChecks: []
      }
    } finally {
      calculating.value = false
    }
  }

  const handleApply = (
    emit: (event: 'apply', args: Array<{ type: string; value: number }>) => void
  ) => {
    const r = result.value
    if (!r || !r.success) return

    const isAgent = opts.isAgentMode()
    const applyData: Array<{ type: string; value: number }> = []

    if (isAgent) {
      if (r.calculatedClientServiceFeeRate !== undefined)
        applyData.push({ type: 'clientServiceFeeRate', value: r.calculatedClientServiceFeeRate })
      if (r.calculatedClientWarehouseUnitPrice !== undefined)
        applyData.push({
          type: 'clientWarehouseUnitPrice',
          value: r.calculatedClientWarehouseUnitPrice
        })
      if (r.calculatedClientInOutFee !== undefined)
        applyData.push({ type: 'clientInOutFee', value: r.calculatedClientInOutFee })
      if (r.calculatedClientOtherFees !== undefined)
        applyData.push({ type: 'clientOtherFees', value: r.calculatedClientOtherFees })

      if (applyData.length > 0) {
        emit('apply', applyData)
        ElMessage.success('反算结果已准备好，请点击"应用到表单"按钮进行回填')
      }
    } else {
      emit('apply', [{ type: 'salesPrice', value: r.calculatedSalesPrice ?? 0 }])
      ElMessage.success('反算结果已准备好，请点击"应用到表单"按钮进行回填')
    }
  }

  const handleReset = () => {
    result.value = null
  }

  return { calculating, result, handleCalculate, handleApply, handleReset }
}
