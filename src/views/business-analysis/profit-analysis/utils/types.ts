/**
 * 利润分析模块类型定义
 */

// ==================== 基础类型 ====================

/**
 * 日期值类型
 */
export type DateValue = Date | string | null | undefined

/**
 * 日期输入类型（支持时间戳）
 */
export type DateInput = Date | string | number | null | undefined

/**
 * 数字值类型
 */
export type NumberValue = number | null | undefined

// ==================== 表单数据类型 ====================

/**
 * 货物信息
 */
export interface GoodsInfo {
  factoryNumber: string | null // ✅ 修复：厂号可能为空
  category: string | null // ✅ 修复：品类可能为空
  warehouseDate: Date | null
  arrivalDate: Date | null
}

/**
 * 供应商信息
 */
export interface SupplierInfo {
  country: string | null // ✅ 修复：国别可能为空
}

/**
 * 海关信息
 */
export interface CustomsInfo {
  clearanceFee: number | null
  lateFee: number | null
}

/**
 * 采购信息
 */
export interface PurchaseInfo {
  contractWeight: number | null
  unitPrice: number | null
}

/**
 * 付款信息
 */
export interface PaymentInfo {
  time: Date | null
  ratio: number | null
  exchangeRate: number | null
  bank: string | null // ✅ 修复：银行名称可能为空
  otherFees: number | null
  useDiscountSpread: boolean
  handlingFeePaid?: boolean
  telegramFeePaid?: boolean
}

/**
 * 税款信息
 */
export interface TaxInfo {
  paymentDate: Date | null
  stampPurchasePaid: boolean
  stampSalesPaid: boolean
  otherFees?: number | null
  constructionTaxPaymentDate?: Date | null // 新增：城建税实际支付日期
}

/**
 * 仓储信息
 */
export interface WarehouseInfo {
  unitPrice: number | null
  inOutFee: number | null
  paymentDate: Date | null
}

/**
 * 结算信息
 */
export interface SettlementInfo {
  date: Date | null
  fundAssessmentRate: number | null
  serviceFeeRate?: number | null
}

/**
 * 收款信息
 */
export interface ReceiptInfo {
  depositRatio: number | null
  depositExchangeRate: number | null
  depositDate: Date | null
  depositBank: string | null // ✅ 修复：银行名称可能为空
}

/**
 * 销售信息
 */
export interface SalesInfo {
  businessMode: 'self' | 'agent'
  unitPrice: number | null
  category: string | null // 销售取数品类 = 综合价格 product_category（大类：牛产品/猪产品/羊产品…）
  origin: string | null // 产地（销售单价自动取数：品类 + 厂号 + 产地 筛选综合价格数据）
  factoryCode: string // 厂号（销售单价自动取数：综合价格 factory_code 下拉，独立于基础信息手输厂号）
  productName: string | null // 产品名称（销售单价自动取数：综合价格 product_name，第4级级联筛选）
  customerName: string | null // ✅ 修复：客户名称可能为空
  clientServiceFeeRate: number | null // 客户服务费率（%）- 代理模式
  serviceFeeIncludes?: string[]
  clientWarehouseUnitPrice: number | null // 客户仓储单价（元/吨/天）- 代理模式
  clientInOutFee: number | null // 客户出入库费（元/吨）- 代理模式
  clientOtherFees: number | null // 客户其他费用（元）- 代理模式
  receipts: ReceiptInfo[]
}

/**
 * 其他信息
 */
export interface OtherInfo {
  remarks: string | null // ✅ 修复：备注可能为空
}

/**
 * 完整表单数据
 */
export interface ProfitFormData {
  goods: GoodsInfo
  supplier: SupplierInfo
  customs: CustomsInfo
  purchase: PurchaseInfo
  payments: PaymentInfo[]
  tax: TaxInfo
  warehouse: WarehouseInfo
  settlement: SettlementInfo
  sales: SalesInfo
  other: OtherInfo
}

// ==================== 匹配数据类型 ====================

/**
 * 税率信息
 */
export interface TaxRateInfo {
  tariff_rate: number
  vat_rate: number
}

/**
 * 银行费率信息
 */
export interface BankFeeInfo {
  费率: number
  最低: number
  最高: number
  电报费: number
  优惠点差: number
}

/**
 * 匹配数据
 */
export interface MatchedData {
  tariffRate: number | null
  vatRate: number | null
  salesVatRate: number | null
  bankFees: Array<{
    rate: number
    min_fee: number
    max_fee: number
    telegram_fee: number
    discount_spread: number
  }>
}

// ==================== 计算结果类型 ====================

/**
 * 付款明细
 */
export interface PaymentDetail {
  index: number
  amountForeign: string
  amountRMB: string
  fundCost: string
  handlingFee: string
  telegraphFee: string
  feesTotal: string
}

/**
 * 收款明细
 */
export interface ReceiptDetail {
  index: number
  depositRatio: string
  depositExchangeRate: string
  depositAmount: string
  fundRevenue: string
}

/**
 * 仓储明细
 */
export interface WarehouseDetail {
  storageFee: string
  inOutFee: string
  fundCost: string
}

/**
 * 税费明细
 */
export interface TaxDetail {
  customsDuty: string
  importVAT: string
  stampPurchase: string
  stampSales: string
  constructionTax: string
  fundCost: string
}

/**
 * 资金占用明细
 */
export interface FundOccupationDetail {
  purchase: string
  customsDuty: string
  importVAT: string
  customsFees: string
  constructionTax: string
  stampTax: string
  warehouse: string
  bankFees: string
  total: string
}

/**
 * 计算详情
 */
export interface CalculationDetails {
  contractAmountForeign: string
  ageDays: string
  storageDays: string
  salesRevenueIncVAT: string
  salesRevenueExVAT: string
  salesVAT: string
  payableVAT: string
  warehouse: WarehouseDetail
  payments: PaymentDetail[]
  receipts: ReceiptDetail[]
  tax: TaxDetail
  fundOccupation: FundOccupationDetail
}

/**
 * 计算结果
 */
export interface CalculationResult {
  // 基础信息
  createTime: string
  calculationDate: string
  goodsFactoryNumber: string
  goodsCategory: string
  businessMode: string
  purchaseWeight: string
  holdingPeriodDays: string

  // 成本明细
  purchaseCost: string
  otherTaxCost: string
  stampTaxCost: string
  warehouseCost: string
  fundCost: string
  bankFeesCost: string

  // 收入与利润
  totalCost: string
  salesRevenueExVAT: string
  minSalesPrice: string
  fundRevenue: string
  netProfit: string
  profitRate: string
  fundProfitRate: string

  // 详细计算结果
  _details: CalculationDetails

  // 保存原始表单数据
  _formData: ProfitFormData

  /** 计算日期显示字符串（YYYY/M/D 格式，用于 UI 展示） */
  calculationDateDisplay?: string
}

// ==================== 业务数据类型 ====================

/**
 * 业务记录
 */
export interface BusinessRecord extends CalculationResult {
  id: number | string
  userId: string
  userEmail: string
  userName: string
  updateTime: string
}

/**
 * 草稿数据
 */
export interface DraftData {
  userId: string
  userEmail: string
  draftData: {
    form: ProfitFormData
    timestamp: string
  }
  currentStep: number
  updateTime: string
}
