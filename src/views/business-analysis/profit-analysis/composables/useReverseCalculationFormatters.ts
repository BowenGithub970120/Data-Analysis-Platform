import { computed } from 'vue'
import type { ReverseCalculationVariable, SolverStatus } from '../utils/types/reverseTypes'

export function useReverseCalculationFormatters(opts: {
  isAgentMode: () => boolean
  selectedVariables: () => ReverseCalculationVariable[]
  result: () => {
    calculatedSalesPrice?: number
    calculatedClientServiceFeeRate?: number
    calculatedClientWarehouseUnitPrice?: number
    calculatedClientInOutFee?: number
    calculatedClientOtherFees?: number
  } | null
}) {
  const formatNumber = (value: number | undefined | null) => {
    if (value === undefined || value === null || !isFinite(value) || isNaN(value)) return '-'
    return value.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  }

  const getStatusType = (status: SolverStatus) => {
    switch (status) {
      case 'SUCCESS':
        return 'success'
      case 'MAX_ITERATION_REACHED':
        return 'warning'
      case 'NO_SOLUTION':
        return 'danger'
      case 'NUMERIC_UNSTABLE':
        return 'danger'
      default:
        return 'info'
    }
  }

  const getStatusText = (status: SolverStatus) => {
    switch (status) {
      case 'SUCCESS':
        return '成功'
      case 'MAX_ITERATION_REACHED':
        return '达到最大迭代次数'
      case 'NO_SOLUTION':
        return '无解'
      case 'NUMERIC_UNSTABLE':
        return '数值异常'
      default:
        return '未知'
    }
  }

  const getCheckIcon = (status: string) => {
    switch (status) {
      case 'pass':
        return 'ri-checkbox-circle-line check-pass'
      case 'warning':
        return 'ri-error-warning-line check-warning'
      case 'fail':
        return 'ri-close-circle-line check-fail'
      default:
        return 'ri-information-line'
    }
  }

  const getSingleVariableLabel = computed(() => {
    if (!opts.isAgentMode()) return '建议销售单价（含税）'
    const variable = opts.selectedVariables()[0]
    switch (variable) {
      case 'clientServiceFeeRate':
        return '客户服务费率（固定值）'
      case 'clientWarehouseUnitPrice':
        return '建议客户仓储单价'
      case 'clientInOutFee':
        return '建议客户出入库费'
      case 'clientOtherFees':
        return '建议客户其他费用'
      default:
        return '建议值'
    }
  })

  const getSingleVariableValue = computed(() => {
    const r = opts.result()
    if (!r) return 0
    if (!opts.isAgentMode()) return r.calculatedSalesPrice ?? 0
    const variable = opts.selectedVariables()[0]
    switch (variable) {
      case 'clientServiceFeeRate':
        return r.calculatedClientServiceFeeRate ?? r.calculatedSalesPrice ?? 0
      case 'clientWarehouseUnitPrice':
        return r.calculatedClientWarehouseUnitPrice ?? 0
      case 'clientInOutFee':
        return r.calculatedClientInOutFee ?? 0
      case 'clientOtherFees':
        return r.calculatedClientOtherFees ?? 0
      default:
        return 0
    }
  })

  const getSingleVariableUnit = computed(() => {
    if (!opts.isAgentMode()) return '元/吨'
    const variable = opts.selectedVariables()[0]
    switch (variable) {
      case 'clientServiceFeeRate':
        return '%'
      case 'clientWarehouseUnitPrice':
        return '元/吨/天'
      case 'clientInOutFee':
        return '元/吨'
      case 'clientOtherFees':
        return '元'
      default:
        return ''
    }
  })

  const getValueClass = (
    actualValue: number | undefined,
    targetValue: number | null,
    isTarget: boolean
  ) => {
    if (!isTarget || targetValue === null || actualValue === undefined) return ''
    const diff = Math.abs(actualValue - targetValue)
    const tolerance = targetValue * 0.01
    return diff <= tolerance ? 'value-match' : 'value-mismatch'
  }

  return {
    formatNumber,
    getStatusType,
    getStatusText,
    getCheckIcon,
    getSingleVariableLabel,
    getSingleVariableValue,
    getSingleVariableUnit,
    getValueClass
  }
}
