/**
 * 盈亏平衡分析 - 类型定义
 */

// ==================== 基础参数类型 ====================

/**
 * 基础参数
 */
export interface BaseParams {
  advancePaymentDays: number // 预付款天数
  finalPaymentDays: number // 尾款天数
  taxDays: number // 税金天数
  storageDays: number // 仓储天数
  customsStorageProfit: number // 清关仓储利润
  dividendRatio: number // 分红比例
  jointVentureRate: number // 联营费率
  entrustedRate: number // 委托业务考核费率
  jointMarginRatio: number // 联营保证金比例
  entrustedMarginRatio: number // 委托保证金比例
  supplierAdvanceRatio: number // 供应商预付比例
  taxRate: number // 关税增值税比例
}

/**
 * 货物信息
 */
export interface GoodsInfo {
  unitPrice: number // 货物单价（元/吨）
  quantity: number // 货物数量（吨）
}

/**
 * 成本参数
 */
export interface CostParams {
  storageUnitCost: number // 仓储成本单价（元/吨/天）
  customsFee: number // 清关费用
  otherFees: number // 其他费用
  dailyInterestRate: number // 资金日利率
}

// ==================== 表单数据类型 ====================

/**
 * 完整表单数据
 */
export interface BreakEvenFormData {
  baseParams: BaseParams
  goodsInfo: GoodsInfo
  costParams: CostParams
}

// ==================== 计算结果类型 ====================

/**
 * 中间计算变量
 */
export interface IntermediateResults {
  totalValue: number // 总货值
  supplierAdvance: number // 供应商预付款
  finalPayment: number // 尾款金额
  taxAmount: number // 关税增值税
  storageCost: number // 仓储成本
}

/**
 * 资金成本结果
 */
export interface FundCostResults {
  advanceFundCost: number // 预付款资金成本
  finalFundCost: number // 尾款资金成本
  taxFundCost: number // 税金资金成本
  totalFundCost: number // 总资金成本
}

/**
 * 保证金结果
 */
export interface MarginResults {
  jointMargin: number // 联营保证金
  marginIncome: number // 保证金收入
}

/**
 * 盈亏分析结果
 */
export interface ProfitAnalysisResults {
  breakEvenRate: number // 最低涨幅(%)
  operatingIncome: number // 营业收入
  companyProfit: number // 公司利润
  partnerProfit: number // 合作方利润
  netProfit: number // 净利润
}

/**
 * 委托业务结果
 */
export interface EntrustedResults {
  entrustedIncome: number // 委托业务营业收入
  entrustedMargin: number // 委托业务保证金
  entrustedMarginIncome: number // 委托业务保证金收入
}

/**
 * 完整计算结果
 */
export interface CalculationResults {
  // 中间变量
  intermediate: IntermediateResults

  // 资金成本
  fundCost: FundCostResults

  // 保证金
  margin: MarginResults

  // 总成本
  totalCost: number

  // 盈亏分析
  profitAnalysis: ProfitAnalysisResults

  // 委托业务
  entrusted?: EntrustedResults
}

// ==================== 方案数据类型 ====================

/**
 * 盈亏平衡方案
 */
export interface BreakEvenScenario {
  id?: string
  name: string
  description?: string
  user_id?: string

  // 基础参数
  advance_payment_days: number
  final_payment_days: number
  tax_days: number
  storage_days: number
  customs_storage_profit: number
  dividend_ratio: number
  joint_venture_rate: number
  entrusted_rate: number
  joint_margin_ratio: number
  entrusted_margin_ratio: number
  supplier_advance_ratio: number
  tax_rate: number

  // 货物信息
  unit_price: number
  quantity: number

  // 成本参数
  storage_unit_cost: number
  customs_fee: number
  other_fees: number
  daily_interest_rate: number

  // 计算结果（可选存储）
  calculated_results?: CalculationResults

  // 元数据
  created_at?: string
  updated_at?: string
}

// ==================== 图表数据类型 ====================

/**
 * 饼图数据项
 */
export interface PieChartDataItem {
  name: string
  value: number
}

/**
 * 柱状图数据项
 */
export interface BarChartDataItem {
  name: string
  value: number
  color?: string
}

// ==================== 常量 ====================

/**
 * 默认基础参数
 */
export const DEFAULT_BASE_PARAMS: BaseParams = {
  advancePaymentDays: 270,
  finalPaymentDays: 180,
  taxDays: 160,
  storageDays: 180,
  customsStorageProfit: 0,
  dividendRatio: 0.3,
  jointVentureRate: 0.045,
  entrustedRate: 0.035,
  jointMarginRatio: 0.1,
  entrustedMarginRatio: 0.2,
  supplierAdvanceRatio: 0.6,
  taxRate: 0.2208
}

/**
 * 默认货物信息
 */
export const DEFAULT_GOODS_INFO: GoodsInfo = {
  unitPrice: 50000,
  quantity: 28
}

/**
 * 默认成本参数
 */
export const DEFAULT_COST_PARAMS: CostParams = {
  storageUnitCost: 2.1,
  customsFee: 5500,
  otherFees: 0,
  dailyInterestRate: 0.000164 // 6% / 365
}

/**
 * 默认表单数据
 */
export const DEFAULT_FORM_DATA: BreakEvenFormData = {
  baseParams: DEFAULT_BASE_PARAMS,
  goodsInfo: DEFAULT_GOODS_INFO,
  costParams: DEFAULT_COST_PARAMS
}
