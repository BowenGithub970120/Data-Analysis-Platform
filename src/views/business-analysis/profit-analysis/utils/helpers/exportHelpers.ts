/**
 * 利润分析导出工具函数
 *
 * @module exportHelpers
 */
import type { CalculationResult, BusinessRecord } from '../types'

type AnalysisRow = BusinessRecord & CalculationResult

/** 列可见性获取函数类型 */
type GetColumnVisible = (prop: string) => boolean

/**
 * 将 AnalysisRow 列表转换为可直接传入 xlsx 的导出数据格式
 *
 * @param dataToExport - 待导出的行数据
 * @param getColumnVisible - 判断列是否可见的函数
 * @param isAdmin - 是否为管理员（控制创建人列）
 * @returns 格式化后的导出行数组
 */
export function buildExportData(
  dataToExport: AnalysisRow[],
  getColumnVisible: GetColumnVisible,
  isAdmin: boolean
): Record<string, string | number>[] {
  return dataToExport.map((item: AnalysisRow, index: number) => {
    const row: Record<string, string | number> = { 序号: index + 1 }
    const businessRow = item as Partial<BusinessRecord>
    if (isAdmin && getColumnVisible('userName')) row['创建人'] = businessRow.userName || ''
    if (getColumnVisible('createTime')) row['创建时间'] = item.createTime || ''
    if (getColumnVisible('goodsFactoryNumber')) row['厂号'] = item.goodsFactoryNumber || ''
    if (getColumnVisible('goodsCategory')) row['品类'] = item.goodsCategory || ''
    if (getColumnVisible('businessMode'))
      row['业务模式'] = item.businessMode === 'self' ? '自营' : '代理'
    if (getColumnVisible('purchaseWeight')) row['重量(吨)'] = item.purchaseWeight || ''
    if (getColumnVisible('purchaseCost')) row['采购成本'] = item.purchaseCost || ''
    if (getColumnVisible('otherTaxCost')) row['其他税费成本'] = item.otherTaxCost || ''
    if (getColumnVisible('stampTaxCost')) row['印花税成本'] = item.stampTaxCost || ''
    if (getColumnVisible('warehouseCost')) row['仓储成本'] = item.warehouseCost || ''
    if (getColumnVisible('fundCost')) row['资金成本'] = item.fundCost || ''
    if (getColumnVisible('bankFeesCost')) row['银行费用'] = item.bankFeesCost || ''
    if (getColumnVisible('totalCost')) row['总成本'] = item.totalCost || ''
    if (getColumnVisible('salesRevenueExVAT')) row['销售收入'] = item.salesRevenueExVAT || ''
    if (getColumnVisible('minSalesPrice')) row['最低销售单价'] = item.minSalesPrice || ''
    if (getColumnVisible('fundRevenue')) row['资金收益'] = item.fundRevenue || ''
    if (getColumnVisible('netProfit')) row['净利润'] = item.netProfit || ''
    if (getColumnVisible('profitRate')) row['净利润率(%)'] = item.profitRate || ''
    if (getColumnVisible('fundProfitRate')) row['资金利润率(%)'] = item.fundProfitRate || ''
    return row
  })
}
