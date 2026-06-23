export interface BreakEvenGoodsInfo {
  unitPrice: number
  quantity: number
}

export interface BreakEvenBaseParams {
  supplierAdvanceRatio: number
  advancePaymentDays: number
  finalPaymentDays: number
  taxRate: number
  taxDays: number
  storageDays: number
  jointMarginRatio: number
  jointVentureRate: number
  customsStorageProfit: number
  dividendRatio: number
  entrustedRate: number
  entrustedMarginRatio: number
}

export interface BreakEvenCostParams {
  storageUnitCost: number
  dailyInterestRate: number
  customsFee: number
  otherFees: number
}

export interface BreakEvenFormData {
  goodsInfo: BreakEvenGoodsInfo
  baseParams: BreakEvenBaseParams
  costParams: BreakEvenCostParams
}

export interface IntermediateResults {
  totalValue: number
  supplierAdvance: number
  finalPayment: number
  taxAmount: number
  storageCost: number
}

export interface FundCostResults {
  advanceFundCost: number
  finalFundCost: number
  taxFundCost: number
  totalFundCost: number
}

export interface MarginResults {
  jointMargin: number
  marginIncome: number
}

export interface ProfitAnalysisResults {
  breakEvenRate: number
  operatingIncome: number
  companyProfit: number
  partnerProfit: number
  netProfit: number
}

export interface EntrustedResults {
  entrustedIncome: number
  entrustedMargin: number
  entrustedMarginIncome: number
}

export interface CalculationResults {
  intermediate: IntermediateResults
  fundCost: FundCostResults
  margin: MarginResults
  totalCost: number
  profitAnalysis: ProfitAnalysisResults
  entrusted: EntrustedResults
}
