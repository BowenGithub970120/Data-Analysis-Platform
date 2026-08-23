/**
 * 利润数学模型（核心）
 *
 * 这是整个反算系统的核心，所有计算必须通过这个模型
 *
 * 设计原则：
 * 1. 所有计算统一入口
 * 2. 正算和反算使用相同的公式
 * 3. 任何公式修改只需改这里
 *
 * @module model/profitModel
 */

import { performCalculations } from '../calculations/performCalculations'
import type { ProfitFormData } from '../types'

/**
 * 线性模型系数
 *
 * 净利润(P) = α·P + β
 */
export interface LinearCoefficients {
  /** 一次项系数 */
  alpha: number
  /** 常数项 */
  beta: number
}

/**
 * 利润模型结果
 */
export interface ProfitModelResult {
  /** 净利润（元） */
  netProfit: number
  /** 净利率（%） */
  profitRate: number
  /** 资金利润率（年化%） */
  fundProfitRate: number
  /** 销售收入（不含税，元） */
  salesRevenueExVAT: number
  /** 总成本（元） */
  totalCost: number
  /** 平均资金占用（元） */
  avgFundOccupation: number
  /** 加权平均占用天数（天） */
  weightedAvgHoldingDays: number
  /** 重量（吨） */
  weight: number
  /** 单吨利润（元/吨） */
  profitPerTon: number
  /** 客户服务费收益（元） - 代理模式 */
  clientServiceFeeRevenue?: number
  /** 汇率优惠收益（元） - 代理模式 */
  exchangeRateBenefit?: number
  /** 其他费用收益（元） - 代理模式 */
  otherFeesRevenue?: number
  /** 仓储费用收益（元） - 代理模式 */
  warehouseFeesRevenue?: number
}

/**
 * 计算利润（统一入口）
 *
 * 这是整个系统唯一的利润计算函数
 * 所有正算、反算、敏感性分析都必须调用这个函数
 *
 * @param formData - 表单数据
 * @param salesPrice - 销售单价（含税，元/吨），如果不传则使用 formData 中的值
 * @returns 利润计算结果
 */
export async function calculateProfit(
  formData: Partial<ProfitFormData>,
  salesPrice?: number
): Promise<ProfitModelResult> {
  try {
    // 如果传入了销售单价，临时替换表单中的值
    const form =
      salesPrice !== undefined
        ? {
            ...formData,
            sales: {
              ...formData.sales,
              unitPrice: salesPrice
            }
          }
        : formData

    // 调用现有的利润计算函数
    const result = await performCalculations(form as ProfitFormData)

    // 辅助函数：安全地解析数值
    const parseNumber = (value: unknown): number => {
      if (value === null || value === undefined) return 0
      if (typeof value === 'number') {
        return isFinite(value) && !isNaN(value) ? value : 0
      }
      if (typeof value === 'string') {
        const parsed = parseFloat(value.replace(/,/g, ''))
        return isFinite(parsed) && !isNaN(parsed) ? parsed : 0
      }
      return 0
    }

    // 优先使用 _raw 中的原始数值，如果不存在则解析格式化后的字符串
    const netProfit = result._raw?.netProfit ?? parseNumber(result.netProfit)
    const profitRate = result._raw?.profitRate ?? parseNumber(result.profitRate)
    const fundProfitRate = result._raw?.fundProfitRate ?? parseNumber(result.fundProfitRate)
    // 使用 revenueBase：代理模式为 agentIncome，自营模式为 salesRevenueExVAT
    // 这确保代理模式下利润率分母与策略类计算保持一致
    const salesRevenueExVAT =
      result._raw?.revenueBase ??
      result._raw?.salesRevenueExVAT ??
      parseNumber(result.revenueBase || result.salesRevenueExVAT)
    const totalCost = result._raw?.totalCost ?? parseNumber(result.totalCost)
    const weight = result._raw?.weight ?? parseNumber(result.purchaseWeight)
    const avgFundOccupation = result._raw?.avgFundOccupation ?? 0
    const weightedAvgHoldingDays =
      result._raw?.weightedAvgHoldingDays ?? parseNumber(result.weightedAvgHoldingDays)

    // 代理模式收益字段（_raw 中已有原始数值，无需解析格式化字符串）
    const clientServiceFeeRevenue =
      result._raw?.clientServiceFeeRevenue ?? parseNumber(result.clientServiceFeeRevenue)
    const exchangeRateBenefit =
      result._raw?.exchangeRateBenefit ?? parseNumber(result.exchangeRateBenefit)
    const otherFeesRevenue = result._raw?.otherFeesRevenue ?? parseNumber(result.otherFeesRevenue)
    const warehouseFeesRevenue =
      result._raw?.warehouseFeesRevenue ?? parseNumber(result.warehouseFeesRevenue)

    return {
      netProfit,
      profitRate,
      fundProfitRate,
      salesRevenueExVAT,
      totalCost,
      avgFundOccupation,
      weightedAvgHoldingDays,
      weight,
      profitPerTon: weight > 0 ? netProfit / weight : 0,
      clientServiceFeeRevenue,
      exchangeRateBenefit,
      otherFeesRevenue,
      warehouseFeesRevenue
    }
  } catch (error) {
    // 将错误向上抛出，让调用方（反算求解器、敏感性分析等）决定如何处理
    // 不在此处吞噬错误，避免求解器在无效数据上静默迭代
    console.error('calculateProfit 错误:', error)
    throw error
  }
}

/**
 * 计算净利润（快速版本）
 *
 * 只计算净利润，不计算其他指标
 * 用于反算时的快速迭代
 *
 * @param formData - 表单数据
 * @param salesPrice - 销售单价（含税，元/吨）
 * @returns 净利润（元）
 */
export async function calculateNetProfit(
  formData: Partial<ProfitFormData>,
  salesPrice: number
): Promise<number> {
  const result = await calculateProfit(formData, salesPrice)
  return result.netProfit
}

/**
 * 计算净利率（快速版本）
 *
 * @param formData - 表单数据
 * @param salesPrice - 销售单价（含税，元/吨）
 * @returns 净利率（%）
 */
export async function calculateProfitRate(
  formData: Partial<ProfitFormData>,
  salesPrice: number
): Promise<number> {
  const result = await calculateProfit(formData, salesPrice)
  return result.profitRate
}

/**
 * 计算资金利润率（快速版本）
 *
 * @param formData - 表单数据
 * @param salesPrice - 销售单价（含税，元/吨）
 * @returns 资金利润率（年化%）
 */
export async function calculateFundProfitRate(
  formData: Partial<ProfitFormData>,
  salesPrice: number
): Promise<number> {
  const result = await calculateProfit(formData, salesPrice)
  return result.fundProfitRate
}

/**
 * 计算线性模型系数
 *
 * 通过两个点拟合线性函数：NetProfit(P) = α·P + β
 *
 * 原理：
 * - 选择两个不同的价格 P₁ 和 P₂
 * - 计算对应的净利润 N₁ 和 N₂
 * - 求解线性方程组得到 α 和 β
 *
 * @param formData - 表单数据
 * @returns 线性系数 {alpha, beta}
 */
export async function calculateLinearCoefficients(
  formData: Partial<ProfitFormData>
): Promise<LinearCoefficients> {
  // 选择两个测试价格点
  // P₁ = 当前价格（如果有）或 1000
  const currentPrice = formData.sales?.unitPrice || 1000
  const P1 = currentPrice
  const P2 = currentPrice + 100 // P₂ = P₁ + 100

  // 计算两个点的净利润
  const N1 = await calculateNetProfit(formData, P1)
  const N2 = await calculateNetProfit(formData, P2)

  // 求解线性系数
  // N = α·P + β
  // N₁ = α·P₁ + β
  // N₂ = α·P₂ + β
  //
  // α = (N₂ - N₁) / (P₂ - P₁)
  // β = N₁ - α·P₁

  const alpha = (N2 - N1) / (P2 - P1)
  const beta = N1 - alpha * P1

  return { alpha, beta }
}

/**
 * 使用线性模型快速计算净利润
 *
 * 当需要大量计算时（如敏感性分析），使用线性模型可以大幅提升性能
 *
 * 注意：这是近似计算，适用于价格变化不大的情况
 * 如果价格变化很大，建议使用 calculateNetProfit 精确计算
 *
 * @param coefficients - 线性系数
 * @param salesPrice - 销售单价（含税，元/吨）
 * @returns 净利润（元）
 */
export function calculateNetProfitLinear(
  coefficients: LinearCoefficients,
  salesPrice: number
): number {
  return coefficients.alpha * salesPrice + coefficients.beta
}

/**
 * 验证线性模型的准确性
 *
 * 用于调试和验证线性模型是否适用
 *
 * @param formData - 表单数据
 * @param coefficients - 线性系数
 * @param testPrice - 测试价格
 * @returns 误差百分比
 */
export async function validateLinearModel(
  formData: Partial<ProfitFormData>,
  coefficients: LinearCoefficients,
  testPrice: number
): Promise<number> {
  const exactProfit = await calculateNetProfit(formData, testPrice)
  const linearProfit = calculateNetProfitLinear(coefficients, testPrice)

  if (exactProfit === 0) return 0

  return Math.abs((linearProfit - exactProfit) / exactProfit) * 100
}

/**
 * 获取价格搜索区间
 *
 * 用于二分法求解时确定搜索范围
 *
 * @param formData - 表单数据
 * @param customMin - 自定义最小值
 * @param customMax - 自定义最大值
 * @returns [最小价格, 最大价格]
 */
export async function getPriceSearchRange(
  formData: Partial<ProfitFormData>,
  customMin?: number,
  customMax?: number
): Promise<[number, number]> {
  // 如果提供了自定义范围，直接使用
  if (customMin !== undefined && customMax !== undefined) {
    return [customMin, customMax]
  }

  // 计算成本价（作为最小值的参考）
  try {
    const result = await calculateProfit(formData, 1000) // 用任意价格计算一次，获取成本
    const costPerTon = result.weight > 0 ? result.totalCost / result.weight : 0

    // 最小价格：成本价的 50%（允许亏损）
    const priceMin = customMin !== undefined ? customMin : Math.max(0, costPerTon * 0.5)

    // 最大价格：成本价的 5 倍（足够大的范围）
    const priceMax = customMax !== undefined ? customMax : Math.max(20000, costPerTon * 5)

    return [priceMin, priceMax]
  } catch (_error) {
    // 如果计算失败，返回默认范围
    return [customMin || 0, customMax || 50000]
  }
}

/**
 * 计算保本价格（最低销售单价）
 *
 * 保本价格是使得净利润 = 0 的销售单价
 *
 * @param formData - 表单数据
 * @returns 保本价格（含税，元/吨）
 */
export async function calculateBreakEvenPrice(formData: Partial<ProfitFormData>): Promise<number> {
  // 使用线性模型求解
  const coefficients = await calculateLinearCoefficients(formData)

  // NetProfit(P) = α·P + β = 0
  // P = -β / α

  if (coefficients.alpha === 0) {
    // 如果 α = 0，说明利润与价格无关（异常情况）
    return 0
  }

  return -coefficients.beta / coefficients.alpha
}

/**
 * 计算目标价格对应的各项指标
 *
 * 用于反算结果的验证
 *
 * @param formData - 表单数据
 * @param targetPrice - 目标价格（含税，元/吨）
 * @returns 完整的利润指标
 */
export async function calculateMetricsAtPrice(
  formData: Partial<ProfitFormData>,
  targetPrice: number
): Promise<ProfitModelResult> {
  return await calculateProfit(formData, targetPrice)
}
