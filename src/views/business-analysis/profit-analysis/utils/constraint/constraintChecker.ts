/**
 * 约束检查器
 *
 * 负责验证反算结果是否满足约束条件
 *
 * @module constraint/constraintChecker
 */

import type { ProfitFormData } from '../types'
import type {
  ConstraintConfig,
  ConstraintCheckResult,
  ConstraintStatus,
  ReverseCalculationConfig
} from '../types/reverseTypes'
import type { ProfitModelResult } from '../model/profitModel'

/**
 * 检查单个约束
 *
 * @param name - 约束名称
 * @param value - 实际值
 * @param config - 约束配置
 * @returns 检查结果
 */
function checkSingleConstraint(
  name: string,
  value: number,
  config: ConstraintConfig
): ConstraintCheckResult {
  if (!config.enabled) {
    return {
      name,
      value,
      status: 'pass',
      message: '未启用',
      type: config.type
    }
  }

  // 检查最小值
  if (config.min !== undefined && value < config.min) {
    return {
      name,
      value,
      limit: config.min,
      status: config.type === 'hard' ? 'fail' : 'warning',
      message: `${name}为 ${value.toFixed(2)}，低于${config.type === 'hard' ? '最小值' : '建议最小值'} ${config.min.toFixed(2)}`,
      type: config.type
    }
  }

  // 检查最大值
  if (config.max !== undefined && value > config.max) {
    return {
      name,
      value,
      limit: config.max,
      status: config.type === 'hard' ? 'fail' : 'warning',
      message: `${name}为 ${value.toFixed(2)}，超过${config.type === 'hard' ? '最大值' : '建议最大值'} ${config.max.toFixed(2)}`,
      type: config.type
    }
  }

  // 通过检查
  return {
    name,
    value,
    status: 'pass',
    message: `${name}为 ${value.toFixed(2)}，符合要求`,
    type: config.type
  }
}

/**
 * 检查所有约束条件
 *
 * @param formData - 表单数据（包含反算后的价格）
 * @param result - 利润计算结果
 * @param config - 反算配置
 * @returns 约束检查结果列表
 */
export function checkConstraints(
  formData: Partial<ProfitFormData>,
  result: ProfitModelResult,
  config: ReverseCalculationConfig
): ConstraintCheckResult[] {
  const checks: ConstraintCheckResult[] = []
  const constraints = config.constraints

  // 1. 检查销售单价
  if (constraints.salesPrice?.enabled) {
    const salesPrice = formData.sales?.unitPrice || 0
    checks.push(checkSingleConstraint('销售单价（含税）', salesPrice, constraints.salesPrice))
  }

  // 2. 检查单吨仓储费
  if (constraints.warehouseUnitPrice?.enabled) {
    const warehouseUnitPrice =
      formData.sales?.clientWarehouseUnitPrice || formData.warehouse?.unitPrice || 0
    checks.push(
      checkSingleConstraint('单吨仓储费', warehouseUnitPrice, constraints.warehouseUnitPrice)
    )
  }

  // 3. 检查单吨出入库费
  if (constraints.inOutFee?.enabled) {
    const inOutFee = formData.sales?.clientInOutFee || formData.warehouse?.inOutFee || 0
    checks.push(checkSingleConstraint('单吨出入库费', inOutFee, constraints.inOutFee))
  }

  // 4. 检查单吨其他费用
  if (constraints.otherFeesPerTon?.enabled) {
    const otherFees = formData.sales?.clientOtherFees || 0
    const weight = result.weight || 1
    const otherFeesPerTon = otherFees / weight
    checks.push(checkSingleConstraint('单吨其他费用', otherFeesPerTon, constraints.otherFeesPerTon))
  }

  // 5. 检查汇率优惠幅度
  if (constraints.exchangeRateSpread?.enabled && formData.payments) {
    // 计算最大汇率优惠幅度
    let maxSpread = 0
    formData.payments.forEach((payment) => {
      if (payment.exchangeRate && payment.useDiscountSpread !== true) {
        // 假设优惠汇率比普通汇率低 0.1（这里需要根据实际情况调整）
        const spread = 0.1 // 简化处理，实际应该从 payment 中获取
        maxSpread = Math.max(maxSpread, spread)
      }
    })
    checks.push(checkSingleConstraint('汇率优惠幅度', maxSpread, constraints.exchangeRateSpread))
  }

  // 6. 检查客户服务费率
  if (constraints.clientServiceFeeRate?.enabled) {
    const clientServiceFeeRate = formData.sales?.clientServiceFeeRate || 0
    checks.push(
      checkSingleConstraint(
        '客户服务费率（%）',
        clientServiceFeeRate,
        constraints.clientServiceFeeRate
      )
    )
  }

  // 7. 检查单吨利润
  if (constraints.profitPerTon?.enabled) {
    checks.push(checkSingleConstraint('单吨利润', result.profitPerTon, constraints.profitPerTon))
  }

  return checks
}

/**
 * 判断约束检查是否通过
 *
 * 只要有一个硬约束失败，就返回 false
 *
 * @param checks - 约束检查结果列表
 * @returns 是否通过
 */
export function isConstraintsSatisfied(checks: ConstraintCheckResult[]): boolean {
  return !checks.some((check) => check.type === 'hard' && check.status === 'fail')
}

/**
 * 获取约束失败的原因
 *
 * @param checks - 约束检查结果列表
 * @returns 失败原因列表
 */
export function getConstraintFailures(checks: ConstraintCheckResult[]): string[] {
  return checks.filter((check) => check.status === 'fail').map((check) => check.message)
}

/**
 * 获取约束警告
 *
 * @param checks - 约束检查结果列表
 * @returns 警告列表
 */
export function getConstraintWarnings(checks: ConstraintCheckResult[]): string[] {
  return checks.filter((check) => check.status === 'warning').map((check) => check.message)
}

/**
 * 创建默认约束配置
 *
 * @returns 默认约束配置
 */
export function createDefaultConstraints(): ReverseCalculationConfig['constraints'] {
  return {
    salesPrice: {
      enabled: false,
      min: 0,
      max: 50000,
      type: 'hard',
      name: '销售单价',
      description: '销售单价必须在合理范围内'
    },
    warehouseUnitPrice: {
      enabled: false,
      max: 200,
      type: 'soft',
      name: '单吨仓储费',
      description: '建议单吨仓储费不超过 200 元/吨/天'
    },
    inOutFee: {
      enabled: false,
      max: 150,
      type: 'soft',
      name: '单吨出入库费',
      description: '建议单吨出入库费不超过 150 元/吨'
    },
    otherFeesPerTon: {
      enabled: false,
      max: 500,
      type: 'soft',
      name: '单吨其他费用',
      description: '建议单吨其他费用不超过 500 元/吨'
    },
    exchangeRateSpread: {
      enabled: false,
      max: 0.2,
      type: 'soft',
      name: '汇率优惠幅度',
      description: '建议汇率优惠幅度不超过 0.2 元'
    },
    clientServiceFeeRate: {
      enabled: false,
      min: 5,
      max: 15,
      type: 'soft',
      name: '客户服务费率',
      description: '建议客户服务费率在 5%-15% 之间'
    },
    profitPerTon: {
      enabled: false,
      min: 0,
      type: 'soft',
      name: '单吨利润',
      description: '建议单吨利润不低于 0 元/吨（保本）'
    }
  }
}
