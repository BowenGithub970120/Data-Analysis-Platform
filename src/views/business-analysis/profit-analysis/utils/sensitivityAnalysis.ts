/**
 * 敏感性分析工具（重构版）
 *
 * 提供成本敏感性分析和资金利润率时间序列分析功能
 *
 * 改进点：
 * 1. 明确成本口径，过滤增值税等可抵扣税项
 * 2. 年化利率转换为持有期成本
 * 3. 拆分仓储物理成本和资金成本
 * 4. 使用中心差分法提高数值稳定性
 * 5. 同时输出弹性和绝对影响
 * 6. 支持可配置的变化幅度
 * 7. 添加进度回调和缓存机制
 */

import { performCalculations } from './calculations'
import type { PaymentInfo, ProfitFormData } from './types'

interface CalculationResultLike {
  fundProfitRate?: string
  netProfit?: string
  profitRate?: string
  totalCost?: string
  salesRevenueExVAT?: string
  revenueBase?: string
  agentIncome?: string
  holdingPeriodDays?: string
  purchaseCost?: string
  fundRevenue?: string
  _details?: {
    fundOccupation?: {
      total?: string
    }
  }
  [key: string]: unknown
}

// 数值稳定性阈值
const EPSILON = 1e-6

/**
 * 敏感性分析配置
 */
export interface SensitivityConfig {
  delta: number // 变化幅度（默认0.1即10%）
  useCentralDifference: boolean // 是否使用中心差分（默认true）
  deltaType: 'percentage' | 'absolute' // 变化类型：百分比或绝对值
  sampleInterval: number // 时间序列采样间隔（天）
  onProgress?: (current: number, total: number) => void // 进度回调
}

/**
 * 默认配置
 */
export const DEFAULT_SENSITIVITY_CONFIG: SensitivityConfig = {
  delta: 0.1,
  useCentralDifference: true,
  deltaType: 'percentage',
  sampleInterval: 7
}

/**
 * 时间点数据
 */
export interface TimePointData {
  date: string // 日期字符串 YYYY-MM-DD
  fundProfitRate: number // 资金利润率（%）
  netProfit: number // 净利润（元）
  totalCost: number // 总成本（元）
  salesRevenueExVAT: number // 不含税销售收入（元）
  fundOccupation: number // 净资金占用（元）
  holdingDays: number // 持有天数
  grossProfitRate: number // 毛利率（%）
  netProfitRate: number // 净利率（%）
  fundRevenueRate: number // 资金收益率 = 资金收益 / 营业收入（%）
}

/**
 * 敏感性分析结果（扩展版）
 */
export interface SensitivityResult {
  costName: string // 成本名称
  costType: 'physical' | 'financial' | 'tax' | 'fee' // 成本类型
  baseValue: number // 基准值
  unit: string // 单位（元、%等）

  // 对资金利润率的敏感性
  fundProfitRate: {
    elasticity: number // 弹性系数
    absoluteImpact: number // 绝对影响（百分点）
    absoluteImpactPerUnit: number // 单位绝对影响
  }

  // 对净利润的敏感性
  netProfit: {
    elasticity: number // 弹性系数
    absoluteImpact: number // 绝对影响（元）
    absoluteImpactPerUnit: number // 单位绝对影响（元/元）
  }

  // 对利润率的敏感性（净利润率）
  profitRate: {
    elasticity: number // 弹性系数
    absoluteImpact: number // 绝对影响（百分点）
    absoluteImpactPerUnit: number // 单位绝对影响
  }

  // 对总成本的敏感性（验证性指标）
  totalCost: {
    elasticity: number // 弹性系数（应该接近1）
    absoluteImpact: number // 绝对影响（元）
    absoluteImpactPerUnit: number // 单位绝对影响（元/元）
  }

  // 业务解读
  interpretation: string // 业务解读文本
}

/**
 * 时间点敏感性数据（扩展版）
 */
export interface TimePointSensitivity {
  date: string
  holdingDays: number
  fundProfitRate: number
  netProfit: number
  profitRate: number
  sensitivities: {
    [costName: string]: {
      fundProfitRate: {
        elasticity: number
        absoluteImpact: number
      }
      netProfit: {
        elasticity: number
        absoluteImpact: number
      }
      profitRate: {
        elasticity: number
        absoluteImpact: number
      }
    }
  }
}

/**
 * 成本项定义
 */
interface CostItem {
  name: string
  resultPath: string // 从计算结果中获取成本金额的路径
  inputPath: string // 修改输入参数的路径
  type: 'physical' | 'financial' | 'tax' | 'fee'
  unit: string
  inputUnit: string // 输入参数的单位
  excludeFromSensitivity?: boolean // 是否排除在敏感性分析外（如增值税）
}

/**
 * 定义需要分析的成本项
 *
 * 新逻辑：
 * 1. 从计算结果中获取成本金额（resultPath）
 * 2. 通过修改输入参数（inputPath）来改变成本
 * 3. 观察对资金利润率的影响
 * 4. 所有成本项都统一分析计算出来的成本金额
 */
const COST_ITEMS: CostItem[] = [
  {
    name: '采购成本',
    resultPath: 'purchaseCost',
    inputPath: 'purchase.unitPrice',
    type: 'physical',
    unit: '元',
    inputUnit: '元/吨'
  },
  {
    name: '其他税费成本',
    resultPath: 'otherTaxCost',
    inputPath: 'customs.clearanceFee',
    type: 'tax',
    unit: '元',
    inputUnit: '元'
  },
  {
    name: '印花税成本',
    resultPath: 'stampTaxCost',
    inputPath: 'tax.stampTaxRateOverride', // 通过独立的印花税倍率字段扰动，避免与采购成本混用同一输入
    type: 'tax',
    unit: '元',
    inputUnit: '倍率'
  },
  {
    name: '仓储成本',
    resultPath: 'warehouseCost',
    inputPath: 'warehouse.unitPrice',
    type: 'physical',
    unit: '元',
    inputUnit: '元/吨/天'
  },
  {
    name: '资金成本',
    resultPath: 'fundCost',
    inputPath: 'settlement.fundAssessmentRate',
    type: 'financial',
    unit: '元',
    inputUnit: '%'
  },
  {
    name: '银行费用',
    resultPath: 'bankFeesCost',
    inputPath: '_allEffectiveBankFees',
    type: 'fee',
    unit: '元',
    inputUnit: '元'
  }
]

/**
 * 计算缓存
 */
const calculationCache = new Map<string, CalculationResultLike>()

/**
 * 清除计算缓存
 */
export function clearCalculationCache(): void {
  calculationCache.clear()
}

/**
 * 生成缓存键
 * 使用本地日期格式，避免时区问题
 */
function getCacheKey(formData: ProfitFormData, date: Date, modifier?: string): string {
  // 使用本地日期格式化，避免时区问题
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  const dateStr = `${year}-${month}-${day}`
  const dataHash = JSON.stringify(formData).substring(0, 100) // 简化哈希
  return `${dateStr}_${dataHash}_${modifier || 'base'}`
}

/**
 * 计算资金利润率随时间演变
 *
 * 核心逻辑：
 * - 业务数据固定（所有付款、收款、成本都已确定）
 * - 改变"计算日期"（today），模拟在不同日期查看利润率
 * - 与主表格的日期选择器逻辑完全一致
 * - 随着计算日期推移，持有天数增加，资金成本累积，利润率变化
 *
 * @param formData - 表单数据（固定不变）
 * @param config - 配置
 * @returns 时间序列数据
 */
export async function calculateFundProfitRateTimeSeries(
  formData: ProfitFormData,
  config: Partial<SensitivityConfig> = {}
): Promise<TimePointData[]> {
  const result: TimePointData[] = []
  const cfg = { ...DEFAULT_SENSITIVITY_CONFIG, ...config }

  // 找到最早的付款日期（业务开始日期）
  const paymentDates: Date[] = []
  if (formData.payments) {
    formData.payments.forEach((p) => {
      if (p.time) paymentDates.push(new Date(p.time))
    })
  }

  if (paymentDates.length === 0) {
    console.warn('没有付款记录，无法计算时间序列')
    return result
  }

  const startDate = new Date(Math.min(...paymentDates.map((d) => d.getTime())))

  // 结束日期：结算日期
  let endDate: Date
  if (formData.settlement?.date) {
    endDate = new Date(formData.settlement.date)
  } else {
    endDate = new Date()
  }

  // 计算总天数
  const totalDays = Math.ceil((endDate.getTime() - startDate.getTime()) / (1000 * 60 * 60 * 24)) + 1
  let processedDays = 0

  // 每天都采样，与成本分析图表保持一致
  const currentDate = new Date(startDate)

  while (currentDate <= endDate) {
    try {
      const cacheKey = getCacheKey(formData, currentDate)
      const _cached = calculationCache.get(cacheKey)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      let calculated: Record<string, any>

      if (!_cached) {
        // 关键：传入 currentDate 作为计算日期（today）
        // 这与主表格的日期选择器逻辑完全一致
        // 图表上每个点 = 主表格选择该日期后的计算结果
        const _result = await performCalculations(formData, new Date(currentDate))
        calculationCache.set(cacheKey, _result as unknown as CalculationResultLike)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        calculated = _result as unknown as Record<string, any>
      } else {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        calculated = _cached as unknown as Record<string, any>
      }

      // 格式化日期，避免时区问题
      const year = currentDate.getFullYear()
      const month = String(currentDate.getMonth() + 1).padStart(2, '0')
      const day = String(currentDate.getDate()).padStart(2, '0')
      const dateStr = `${year}-${month}-${day}`

      const isAgent = formData.sales?.businessMode === 'agent'
      const salesRev = parseFloat((calculated.salesRevenueExVAT || '0').replace(/,/g, '')) || 0
      const agentInc = parseFloat((calculated.agentIncome || '0').replace(/,/g, '')) || 0
      const revenueBaseRaw = parseFloat((calculated.revenueBase || '0').replace(/,/g, '')) || 0
      const revenueBase = revenueBaseRaw > 0 ? revenueBaseRaw : isAgent ? agentInc : salesRev
      const netProfitVal = parseFloat((calculated.netProfit || '0').replace(/,/g, '')) || 0
      const purchaseCostVal = parseFloat((calculated.purchaseCost || '0').replace(/,/g, '')) || 0
      const grossProfitRate =
        revenueBase > 0 ? ((revenueBase - purchaseCostVal) / revenueBase) * 100 : 0
      const netProfitRate = revenueBase > 0 ? (netProfitVal / revenueBase) * 100 : 0
      // 资金收益率 = 资金收益（收款资金占用收益）/ 营业收入
      const fundRevenueVal = parseFloat((calculated.fundRevenue || '0').replace(/,/g, '')) || 0
      const fundRevenueRate = revenueBase > 0 ? (fundRevenueVal / revenueBase) * 100 : 0

      result.push({
        date: dateStr,
        fundProfitRate: parseFloat((calculated.fundProfitRate || '0').replace(/,/g, '')) || 0,
        netProfit: netProfitVal,
        totalCost: parseFloat((calculated.totalCost || '0').replace(/,/g, '')) || 0,
        salesRevenueExVAT: revenueBase,
        fundOccupation:
          parseFloat((calculated._details?.fundOccupation?.total || '0').replace(/,/g, '')) || 0,
        holdingDays: parseInt(calculated.holdingPeriodDays) || 0,
        grossProfitRate,
        netProfitRate,
        fundRevenueRate
      })

      processedDays++
      if (cfg.onProgress) {
        cfg.onProgress(processedDays, totalDays)
      }
    } catch (error) {
      console.error(`计算日期 ${currentDate.toISOString()} 失败:`, error)
    }

    currentDate.setDate(currentDate.getDate() + 1)
  }

  return result
}

/**
 * 修改表单数据中的输入参数
 *
 * 支持特殊路径：
 * - `_allPaymentsOtherFees`：同比例调整所有付款记录的 otherFees，确保银行费用敏感性分析覆盖全部付款
 * - `_allEffectiveBankFees`：优先同比调整各付款的 otherFees；若某笔付款当前银行费用为0，则按支付状态补到手续费或电报费，使分析覆盖实际生效的银行费用
 */
function modifyInputInFormData(
  formData: ProfitFormData,
  inputPath: string,
  delta: number,
  deltaType: 'percentage' | 'absolute'
): { modifiedFormData: ProfitFormData; originalValue: number; deltaValue: number } {
  const modifiedFormData = JSON.parse(JSON.stringify(formData))

  // 特殊处理：同步调整所有付款的 otherFees
  if (inputPath === '_allEffectiveBankFees') {
    const payments: PaymentInfo[] = modifiedFormData.payments || []
    if (payments.length === 0) {
      return { modifiedFormData, originalValue: 0, deltaValue: 0 }
    }

    const effectiveFees = payments.map((p: PaymentInfo) => {
      const otherFees = p.otherFees || 0
      return {
        total:
          otherFees + (p.handlingFeePaid === false ? 0 : 1) + (p.telegramFeePaid === false ? 0 : 1)
      }
    })

    const originalValue = effectiveFees.reduce((sum, item) => sum + item.total, 0)
    let deltaValue: number

    if (deltaType === 'percentage') {
      deltaValue = originalValue * delta
    } else {
      deltaValue = delta
    }

    payments.forEach((p: PaymentInfo, index: number) => {
      const currentTotal = effectiveFees[index].total
      const paymentDelta =
        originalValue > 0
          ? (currentTotal / originalValue) * deltaValue
          : deltaValue / payments.length

      if ((p.otherFees || 0) > 0 || (p.handlingFeePaid === false && p.telegramFeePaid === false)) {
        p.otherFees = (p.otherFees || 0) + paymentDelta
        return
      }

      if (p.handlingFeePaid !== false) {
        p.otherFees = (p.otherFees || 0) + paymentDelta
        return
      }

      if (p.telegramFeePaid !== false) {
        p.otherFees = (p.otherFees || 0) + paymentDelta
        return
      }

      p.otherFees = (p.otherFees || 0) + paymentDelta
    })

    return { modifiedFormData, originalValue, deltaValue }
  }

  const pathParts = inputPath.split('.')
  let target: Record<string, unknown> = modifiedFormData as unknown as Record<string, unknown>

  for (let i = 0; i < pathParts.length - 1; i++) {
    if (!target[pathParts[i]]) {
      target[pathParts[i]] = {}
    }
    target = target[pathParts[i]] as Record<string, unknown>
  }

  const lastKey = pathParts[pathParts.length - 1]
  const originalValue = (target[lastKey] as number) || 0

  let deltaValue: number
  if (deltaType === 'percentage') {
    deltaValue = originalValue * delta
    target[lastKey] = originalValue + deltaValue
  } else {
    deltaValue = delta
    target[lastKey] = originalValue + deltaValue
  }

  return { modifiedFormData, originalValue, deltaValue }
}

/**
 * 从计算结果中获取成本金额
 */
function getCostFromResult(result: CalculationResultLike, resultPath: string): number {
  const pathParts = resultPath.split('.')
  let value: unknown = result

  for (const part of pathParts) {
    value = (value as Record<string, unknown> | undefined)?.[part]
  }

  if (typeof value === 'string') {
    // 移除千分位逗号
    return parseFloat(value.replace(/,/g, '')) || 0
  }

  return typeof value === 'number' ? value : parseFloat(String(value ?? 0)) || 0
}

/**
 * 计算单个成本项对多个指标的敏感性（扩展版）
 *
 * 分析成本变化对以下指标的影响：
 * 1. 资金利润率
 * 2. 净利润
 * 3. 利润率
 * 4. 总成本（验证性指标）
 *
 * @param formData - 表单数据
 * @param costItem - 成本项
 * @param calculationDate - 计算日期
 * @param config - 配置
 * @returns 敏感性结果
 */
async function calculateCostSensitivity(
  formData: ProfitFormData,
  costItem: CostItem,
  calculationDate: Date,
  config: SensitivityConfig
): Promise<Omit<SensitivityResult, 'interpretation'>> {
  const { delta, useCentralDifference, deltaType } = config

  // 获取基准计算结果
  const cacheKey = getCacheKey(formData, calculationDate)
  let baseResult = calculationCache.get(cacheKey)
  if (!baseResult) {
    baseResult = await performCalculations(formData, calculationDate)
    calculationCache.set(cacheKey, baseResult)
  }

  // 基准值
  const fundProfitRate0 = parseFloat(baseResult.fundProfitRate ?? '0') || 0
  const netProfit0 = parseFloat((baseResult.netProfit || '0').replace(/,/g, '')) || 0
  const profitRate0 = parseFloat(baseResult.profitRate ?? '0') || 0
  const totalCost0 = parseFloat((baseResult.totalCost || '0').replace(/,/g, '')) || 0
  const C0 = getCostFromResult(baseResult, costItem.resultPath) // 基准成本金额

  let fundProfitRate_plus: number, fundProfitRate_minus: number
  let netProfit_plus: number, netProfit_minus: number
  let profitRate_plus: number, profitRate_minus: number
  let totalCost_plus: number, totalCost_minus: number
  let C_plus: number, C_minus: number

  if (useCentralDifference) {
    // 中心差分法
    const { modifiedFormData: formPlus } = modifyInputInFormData(
      formData,
      costItem.inputPath,
      delta,
      deltaType
    )
    const { modifiedFormData: formMinus } = modifyInputInFormData(
      formData,
      costItem.inputPath,
      -delta,
      deltaType
    )

    const resultPlus = await performCalculations(formPlus, calculationDate)
    const resultMinus = await performCalculations(formMinus, calculationDate)

    fundProfitRate_plus = parseFloat(resultPlus.fundProfitRate) || 0
    fundProfitRate_minus = parseFloat(resultMinus.fundProfitRate) || 0
    netProfit_plus = parseFloat((resultPlus.netProfit || '0').replace(/,/g, '')) || 0
    netProfit_minus = parseFloat((resultMinus.netProfit || '0').replace(/,/g, '')) || 0
    profitRate_plus = parseFloat(resultPlus.profitRate) || 0
    profitRate_minus = parseFloat(resultMinus.profitRate) || 0
    totalCost_plus = parseFloat((resultPlus.totalCost || '0').replace(/,/g, '')) || 0
    totalCost_minus = parseFloat((resultMinus.totalCost || '0').replace(/,/g, '')) || 0
    C_plus = getCostFromResult(resultPlus, costItem.resultPath)
    C_minus = getCostFromResult(resultMinus, costItem.resultPath)
  } else {
    // 单边差分法
    const { modifiedFormData } = modifyInputInFormData(
      formData,
      costItem.inputPath,
      delta,
      deltaType
    )

    const resultPlus = await performCalculations(modifiedFormData, calculationDate)
    fundProfitRate_plus = parseFloat(resultPlus.fundProfitRate) || 0
    fundProfitRate_minus = fundProfitRate0
    netProfit_plus = parseFloat((resultPlus.netProfit || '0').replace(/,/g, '')) || 0
    netProfit_minus = netProfit0
    profitRate_plus = parseFloat(resultPlus.profitRate) || 0
    profitRate_minus = profitRate0
    totalCost_plus = parseFloat((resultPlus.totalCost || '0').replace(/,/g, '')) || 0
    totalCost_minus = totalCost0
    C_plus = getCostFromResult(resultPlus, costItem.resultPath)
    C_minus = C0
  }

  const deltaC = useCentralDifference ? C_plus - C_minus : C_plus - C0
  const divisor = useCentralDifference ? 2 : 1

  // 计算对资金利润率的敏感性
  const deltaFundProfitRate = fundProfitRate_plus - fundProfitRate_minus
  const fundProfitRateSensitivity = {
    elasticity: 0,
    absoluteImpact: deltaFundProfitRate / divisor,
    absoluteImpactPerUnit: Math.abs(deltaC) > EPSILON ? deltaFundProfitRate / deltaC : 0
  }
  if (Math.abs(fundProfitRate0) > EPSILON && Math.abs(C0) > EPSILON && Math.abs(deltaC) > EPSILON) {
    fundProfitRateSensitivity.elasticity =
      deltaFundProfitRate / (divisor * fundProfitRate0) / (deltaC / C0)
  }

  // 计算对净利润的敏感性
  const deltaNetProfit = netProfit_plus - netProfit_minus
  const netProfitSensitivity = {
    elasticity: 0,
    absoluteImpact: deltaNetProfit / divisor,
    absoluteImpactPerUnit: Math.abs(deltaC) > EPSILON ? deltaNetProfit / deltaC : 0
  }
  if (Math.abs(netProfit0) > EPSILON && Math.abs(C0) > EPSILON && Math.abs(deltaC) > EPSILON) {
    netProfitSensitivity.elasticity = deltaNetProfit / (divisor * netProfit0) / (deltaC / C0)
  }

  // 计算对利润率的敏感性（净利润率）
  const deltaProfitRate = profitRate_plus - profitRate_minus
  const profitRateSensitivity = {
    elasticity: 0,
    absoluteImpact: deltaProfitRate / divisor,
    absoluteImpactPerUnit: Math.abs(deltaC) > EPSILON ? deltaProfitRate / deltaC : 0
  }
  if (Math.abs(profitRate0) > EPSILON && Math.abs(C0) > EPSILON && Math.abs(deltaC) > EPSILON) {
    profitRateSensitivity.elasticity = deltaProfitRate / (divisor * profitRate0) / (deltaC / C0)
  }

  // 计算对总成本的敏感性（验证性指标）
  const deltaTotalCost = totalCost_plus - totalCost_minus
  const totalCostSensitivity = {
    elasticity: 0,
    absoluteImpact: deltaTotalCost / divisor,
    absoluteImpactPerUnit: Math.abs(deltaC) > EPSILON ? deltaTotalCost / deltaC : 0
  }
  if (Math.abs(totalCost0) > EPSILON && Math.abs(C0) > EPSILON && Math.abs(deltaC) > EPSILON) {
    totalCostSensitivity.elasticity = deltaTotalCost / (divisor * totalCost0) / (deltaC / C0)
  }

  return {
    costName: costItem.name,
    costType: costItem.type,
    baseValue: C0,
    unit: costItem.unit,
    fundProfitRate: fundProfitRateSensitivity,
    netProfit: netProfitSensitivity,
    profitRate: profitRateSensitivity,
    totalCost: totalCostSensitivity
  }
}

/**
 * 生成业务解读文本（扩展版）
 */
function generateInterpretation(result: Omit<SensitivityResult, 'interpretation'>): string {
  const { fundProfitRate, netProfit, profitRate, unit, baseValue } = result

  let text = ''

  // 敏感性等级（基于资金利润率的弹性）
  const absElasticity = Math.abs(fundProfitRate.elasticity)
  if (absElasticity > 1) {
    text += '【高度敏感】'
  } else if (absElasticity > 0.5) {
    text += '【中度敏感】'
  } else {
    text += '【低度敏感】'
  }

  text += `当前成本：${(baseValue / 10000).toFixed(2)}万元。`

  // 对资金利润率的影响
  if (unit === '元') {
    const impactPer10000 = fundProfitRate.absoluteImpactPerUnit * 10000
    text += `该成本每增加1万元，资金利润率将${impactPer10000 > 0 ? '上升' : '下降'}约${Math.abs(impactPer10000).toFixed(4)}个百分点；`
  }

  // 对净利润的影响
  if (unit === '元') {
    const netProfitImpactPer10000 = netProfit.absoluteImpactPerUnit * 10000
    text += `净利润将${netProfitImpactPer10000 > 0 ? '增加' : '减少'}约${Math.abs(netProfitImpactPer10000 / 10000).toFixed(2)}万元；`
  }

  // 对净利润率的影响
  if (unit === '元') {
    const profitRateImpactPer10000 = profitRate.absoluteImpactPerUnit * 10000
    text += `净利润率将${profitRateImpactPer10000 > 0 ? '上升' : '下降'}约${Math.abs(profitRateImpactPer10000).toFixed(4)}个百分点。`
  }

  return text
}

/**
 * 计算所有成本的敏感性分析（简化版）
 *
 * 只需要一个时间点的敏感性分析
 */
export async function calculateCostSensitivityAnalysis(
  formData: ProfitFormData,
  calculationDate?: Date,
  config: Partial<SensitivityConfig> = {}
): Promise<SensitivityResult[]> {
  const cfg = { ...DEFAULT_SENSITIVITY_CONFIG, ...config }
  const date = calculationDate || new Date()

  const results: SensitivityResult[] = []

  for (let i = 0; i < COST_ITEMS.length; i++) {
    const item = COST_ITEMS[i]

    // 跳过排除项（如增值税）
    if (item.excludeFromSensitivity) {
      continue
    }

    try {
      const result = await calculateCostSensitivity(formData, item, date, cfg)
      const interpretation = generateInterpretation(result)

      results.push({
        ...result,
        interpretation
      })

      if (cfg.onProgress) {
        cfg.onProgress(i + 1, COST_ITEMS.length)
      }
    } catch (error) {
      console.error(`计算 ${item.name} 敏感性失败:`, error)
    }
  }

  // 按弹性绝对值排序（基于资金利润率）
  results.sort(
    (a, b) => Math.abs(b.fundProfitRate.elasticity) - Math.abs(a.fundProfitRate.elasticity)
  )

  return results
}

/**
 * 计算敏感性随时间的变化
 *
 * 对每个时间点，计算各成本项对多个指标的敏感性
 */
export async function calculateSensitivityTimeSeries(
  formData: ProfitFormData,
  config: Partial<SensitivityConfig> = {}
): Promise<TimePointSensitivity[]> {
  const result: TimePointSensitivity[] = []
  const cfg = { ...DEFAULT_SENSITIVITY_CONFIG, ...config }

  // 找到最早的付款日期
  const paymentDates: Date[] = []
  if (formData.payments) {
    formData.payments.forEach((p) => {
      if (p.time) paymentDates.push(new Date(p.time))
    })
  }

  if (paymentDates.length === 0) {
    console.warn('没有付款记录，无法计算敏感性时间序列')
    return result
  }

  const startDate = new Date(Math.min(...paymentDates.map((d) => d.getTime())))

  // 结束日期：结算日期
  let endDate: Date
  if (formData.settlement?.date) {
    endDate = new Date(formData.settlement.date)
  } else {
    endDate = new Date()
  }

  // 计算总采样点数
  const totalDays = Math.ceil((endDate.getTime() - startDate.getTime()) / (1000 * 60 * 60 * 24)) + 1
  const totalSamples = Math.ceil(totalDays / cfg.sampleInterval)
  let processedSamples = 0

  // 按天遍历，每隔sampleInterval天采样
  const currentDate = new Date(startDate)
  let dayCount = 0

  while (currentDate <= endDate) {
    if (dayCount % cfg.sampleInterval === 0) {
      try {
        // 获取该时间点的基准数据
        const cacheKey = getCacheKey(formData, currentDate)
        let baseResult = calculationCache.get(cacheKey)
        if (!baseResult) {
          baseResult = await performCalculations(formData, new Date(currentDate))
          calculationCache.set(cacheKey, baseResult)
        }

        const fundProfitRate = parseFloat(baseResult.fundProfitRate ?? '0') || 0
        const netProfit = parseFloat((baseResult.netProfit || '0').replace(/,/g, '')) || 0
        const profitRate = parseFloat(baseResult.profitRate ?? '0') || 0
        const holdingDays = parseInt(baseResult.holdingPeriodDays ?? '0') || 0

        // 计算该时间点的敏感性
        const sensitivities = await calculateCostSensitivityAnalysis(
          formData,
          new Date(currentDate),
          { ...cfg, onProgress: undefined } // 禁用内部进度回调
        )

        const sensitivityMap: {
          [key: string]: {
            fundProfitRate: { elasticity: number; absoluteImpact: number }
            netProfit: { elasticity: number; absoluteImpact: number }
            profitRate: { elasticity: number; absoluteImpact: number }
          }
        } = {}

        sensitivities.forEach((s) => {
          sensitivityMap[s.costName] = {
            fundProfitRate: {
              elasticity: s.fundProfitRate.elasticity,
              absoluteImpact: s.fundProfitRate.absoluteImpact
            },
            netProfit: {
              elasticity: s.netProfit.elasticity,
              absoluteImpact: s.netProfit.absoluteImpact
            },
            profitRate: {
              elasticity: s.profitRate.elasticity,
              absoluteImpact: s.profitRate.absoluteImpact
            }
          }
        })

        // 格式化日期，避免时区问题
        const year = currentDate.getFullYear()
        const month = String(currentDate.getMonth() + 1).padStart(2, '0')
        const day = String(currentDate.getDate()).padStart(2, '0')
        const dateStr = `${year}-${month}-${day}`

        result.push({
          date: dateStr,
          holdingDays,
          fundProfitRate,
          netProfit,
          profitRate,
          sensitivities: sensitivityMap
        })

        processedSamples++
        if (cfg.onProgress) {
          cfg.onProgress(processedSamples, totalSamples)
        }
      } catch (error) {
        console.error(`计算日期 ${currentDate.toISOString()} 敏感性失败:`, error)
      }
    }

    currentDate.setDate(currentDate.getDate() + 1)
    dayCount++
  }

  return result
}
