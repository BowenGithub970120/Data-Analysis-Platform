/**
 * 多变量反算求解器 V3 - 增强版（第一阶段+第二阶段优化）
 *
 * 三阶段优化方案：
 * 第一阶段：基础设施加固（特征标准化 + 自适应L2正则化）
 * 第二阶段：执行策略优化（随机CD + 改进Gauss-Southwell + 自适应缩减因子）
 * 第三阶段：多最优解检测（增强版）
 *
 * 改进点：
 * 1. 自适应L2正则化：根据条件数自动调整lambda
 * 2. 改进Gauss-Southwell：前5轮全用，之后每2轮用一次
 * 3. 自适应缩减因子：根据梯度大小动态调整eta
 * 4. 增强多最优解检测：20个初始点 + 聚类去重
 *
 * 各阶段实现已拆分到 ./v2/* 子模块，本文件只保留主流程编排：
 * - v2/solver-variable-space     ：搜索范围与变量回填（建模/预处理）
 * - v2/solver-objective          ：目标函数与梯度
 * - v2/solver-coordinate-descent ：坐标下降迭代与收敛判定
 * - v2/solver-multiple-optima    ：多最优解检测与聚类去重
 * - v2/solver-result             ：诊断与失败结果装配
 *
 * @module solver/multiVariableSolverV2
 */

import { calculateProfit } from '../model/profitModel'
import {
  checkConstraints,
  isConstraintsSatisfied,
  getConstraintFailures
} from '../constraint/constraintChecker'
import type { ProfitFormData } from '../types'
import type {
  ReverseCalculationConfig,
  ReverseCalculationResult,
  ReverseCalculationVariable,
  OptimalSolutionCandidate
} from '../types/reverseTypes'
import {
  getDefaultRange,
  computeNormalizationStats,
  applyVariablesToForm
} from './v2/solver-variable-space'
import { coordinateDescentOptimized } from './v2/solver-coordinate-descent'
import { detectMultipleOptima } from './v2/solver-multiple-optima'
import { diagnoseZeroResult, createFailureResult } from './v2/solver-result'
import type { VariableRange } from './v2/solver-types'

/**
 * 多变量反算主函数（V3增强版）
 */
export async function solveMultiVariableV2(
  formData: Partial<ProfitFormData>,
  config: ReverseCalculationConfig
): Promise<ReverseCalculationResult> {
  const startTime = performance.now()
  const phaseTimings: NonNullable<ReverseCalculationResult['phaseTimings']> = {}

  try {
    // 1. 验证配置
    if (!config.agentMultiVariable || !config.agentMultiVariable.variables.length) {
      return createFailureResult('NO_SOLUTION', '请至少选择一个要反算的变量')
    }

    const multiConfig = config.agentMultiVariable
    const variables = multiConfig.variables.filter((v) => v !== 'salesPrice')

    if (variables.length === 0) {
      return createFailureResult('NO_SOLUTION', '请至少选择一个其他收费项进行反算')
    }

    // 2. 确定目标值
    let targetValue: number
    let mode: 'netProfit' | 'profitRate' | 'fundProfitRate'

    if (config.mode === 'netProfit' && config.targetNetProfit !== undefined) {
      mode = 'netProfit'
      targetValue = config.targetNetProfit
    } else if (config.mode === 'profitRate' && config.targetProfitRate !== undefined) {
      mode = 'profitRate'
      targetValue = config.targetProfitRate
    } else if (config.mode === 'fundProfitRate' && config.targetFundProfitRate !== undefined) {
      mode = 'fundProfitRate'
      targetValue = config.targetFundProfitRate
    } else {
      return createFailureResult('NO_SOLUTION', '请输入目标值')
    }

    // 3. 获取变量范围
    const ranges = new Map<ReverseCalculationVariable, VariableRange>()
    for (const variable of variables) {
      const customRange = multiConfig.ranges?.[variable as keyof typeof multiConfig.ranges]
      const defaultRange = getDefaultRange(variable, formData)
      ranges.set(variable, customRange || defaultRange)
    }

    // 第一阶段：计算标准化统计信息
    const normStats = computeNormalizationStats(variables, ranges)

    // 第二阶段：执行优化（改进版）
    const optimizationStart = performance.now()
    const solverResult = await coordinateDescentOptimized(
      formData,
      variables,
      ranges,
      mode,
      targetValue,
      normStats,
      config.solverConfig?.maxIterations ?? 20,
      config.solverConfig?.tolerance ?? 1e-6
    )
    phaseTimings.mainOptimization = performance.now() - optimizationStart

    // 第三阶段：检测多个最优解（增强版）
    const multipleOptimaStart = performance.now()
    const multipleOptima = await detectMultipleOptima(
      formData,
      variables,
      ranges,
      mode,
      targetValue,
      normStats,
      solverResult.conditionNumber,
      solverResult.adaptiveLambda
    )
    phaseTimings.multipleOptima = performance.now() - multipleOptimaStart

    // 5. 验证主要结果
    const verificationStart = performance.now()
    const updatedForm = applyVariablesToForm(formData, solverResult.values)
    const verification = await calculateProfit(updatedForm)
    phaseTimings.verification = performance.now() - verificationStart
    const targetNetProfitWithoutServiceFee =
      mode === 'netProfit' ? targetValue - (verification.clientServiceFeeRevenue ?? 0) : undefined

    // 6. 检查约束条件
    const constraintStart = performance.now()
    const constraintChecks = checkConstraints(updatedForm, verification, config)
    const constraintsSatisfied = isConstraintsSatisfied(constraintChecks)
    phaseTimings.constraints = performance.now() - constraintStart

    const elapsedTime = performance.now() - startTime
    phaseTimings.total = elapsedTime

    // 7. 构建结果消息
    const variableNames = variables
      .map((v) => {
        switch (v) {
          case 'clientServiceFeeRate':
            return '客户服务费率'
          case 'clientWarehouseUnitPrice':
            return '客户仓储单价'
          case 'clientInOutFee':
            return '客户出入库费'
          case 'clientOtherFees':
            return '客户其他费用'
          default:
            return v
        }
      })
      .join('、')

    let message = ''
    if (solverResult.status === 'SUCCESS') {
      message = `✓ 多变量反算成功！已优化 ${variableNames}（迭代 ${solverResult.iterations} 轮，条件数: ${solverResult.conditionNumber.toFixed(2)}）`
    } else {
      message = `⚠️ 多变量反算完成（达到最大迭代次数），已优化 ${variableNames}（条件数: ${solverResult.conditionNumber.toFixed(2)}）`
    }

    if (mode === 'netProfit') {
      message += `\n\n服务费收益按固定值参与利润计算，本次其他收费项反算目标为 ${(targetNetProfitWithoutServiceFee ?? 0).toFixed(2)} 元`
    }

    // 检查是否结果为0
    const diagnostics = diagnoseZeroResult(formData, verification)
    if (verification.netProfit === 0 && diagnostics.length > 0) {
      message += `\n\n📋 诊断信息：\n${diagnostics.join('\n')}`
    }

    if (multipleOptima.length > 1) {
      message += `\n\n🎯 检测到 ${multipleOptima.length} 个最优方案（按优先级排序）：`
      multipleOptima.forEach((opt, idx) => {
        const priority = idx === 0 ? '⭐ 推荐' : `📌 方案${idx + 1}`
        message += `\n${priority} - 误差: ${opt.error.toFixed(6)}, 优先级: ${(opt.dominance * 100).toFixed(1)}%`
      })
    }

    if (!constraintsSatisfied) {
      const failures = getConstraintFailures(constraintChecks)
      message += `\n\n⚠️ 不满足约束条件：${failures.join('；')}`
    }

    // 8. 为每个多最优解计算验证结果
    const multipleOptimaWithVerification = await Promise.all(
      multipleOptima.map(async (opt, idx) => {
        const optForm = applyVariablesToForm(formData, opt.values)
        const optVerification = await calculateProfit(optForm)

        return {
          index: idx + 1,
          priority: idx === 0 ? '⭐ 推荐方案' : `📌 方案${idx + 1}`,
          values: opt.values,
          error: opt.error,
          dominance: opt.dominance,
          verification: {
            netProfit: optVerification.netProfit,
            profitRate: optVerification.profitRate,
            fundProfitRate: optVerification.fundProfitRate,
            profitPerTon: optVerification.profitPerTon,
            salesRevenueExVAT: optVerification.salesRevenueExVAT,
            totalCost: optVerification.totalCost,
            clientServiceFeeRevenue: optVerification.clientServiceFeeRevenue,
            exchangeRateBenefit: optVerification.exchangeRateBenefit,
            otherFeesRevenue: optVerification.otherFeesRevenue,
            warehouseFeesRevenue: optVerification.warehouseFeesRevenue,
            totalRevenue:
              (optVerification.clientServiceFeeRevenue ?? 0) +
              (optVerification.exchangeRateBenefit ?? 0) +
              (optVerification.otherFeesRevenue ?? 0) +
              (optVerification.warehouseFeesRevenue ?? 0)
          }
        }
      })
    )

    const typedMultipleOptima: OptimalSolutionCandidate[] = multipleOptimaWithVerification.map(
      (opt) => ({
        values: opt.values,
        error: opt.error,
        dominance: opt.dominance,
        verification: opt.verification
      })
    )

    // 9. 返回结果（包含多最优解信息）
    return {
      status: solverResult.status,
      success: constraintsSatisfied,
      message,
      calculatedClientServiceFeeRate: solverResult.values.clientServiceFeeRate,
      calculatedClientWarehouseUnitPrice: solverResult.values.clientWarehouseUnitPrice,
      calculatedClientInOutFee: solverResult.values.clientInOutFee,
      calculatedClientOtherFees: solverResult.values.clientOtherFees,
      verification: {
        netProfit: verification.netProfit,
        profitRate: verification.profitRate,
        fundProfitRate: verification.fundProfitRate,
        profitPerTon: verification.profitPerTon,
        salesRevenueExVAT: verification.salesRevenueExVAT,
        totalCost: verification.totalCost,
        clientServiceFeeRevenue: verification.clientServiceFeeRevenue,
        exchangeRateBenefit: verification.exchangeRateBenefit,
        otherFeesRevenue: verification.otherFeesRevenue,
        warehouseFeesRevenue: verification.warehouseFeesRevenue,
        totalRevenue:
          (verification.clientServiceFeeRevenue ?? 0) +
          (verification.exchangeRateBenefit ?? 0) +
          (verification.otherFeesRevenue ?? 0) +
          (verification.warehouseFeesRevenue ?? 0)
      },
      constraintChecks,
      phaseTimings,
      solverInfo: {
        iterations: solverResult.iterations,
        convergenceError: solverResult.error,
        pricePrecision: 0,
        elapsedTime,
        initialRange: [0, 0],
        finalRange: [0, 0]
      },
      // 新增：多最优解信息 + 求解器诊断信息
      multipleOptima: typedMultipleOptima,
      convergenceHistory: solverResult.convergenceHistory,
      // 诊断信息
      solverDiagnostics: {
        conditionNumber: solverResult.conditionNumber,
        adaptiveLambda: solverResult.adaptiveLambda,
        numOptimalSolutions: multipleOptima.length
      }
    }
  } catch (error) {
    const diagnostics = diagnoseZeroResult(formData, null)
    return createFailureResult(
      'NUMERIC_UNSTABLE',
      `❌ 多变量反算失败：${error instanceof Error ? error.message : '未知错误'}`,
      diagnostics
    )
  }
}
