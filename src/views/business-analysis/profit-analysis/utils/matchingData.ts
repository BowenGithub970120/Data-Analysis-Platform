// 匹配数据加载和处理工具 - 从基础数据库获取
import {
  getCountries,
  getCategories,
  getProducts,
  getPaymentBanks,
  getCountryPaymentDays as apiGetCountryPaymentDays,
  getTaxRates as apiGetTaxRates,
  getBankFeeInfo as apiGetBankFeeInfo,
  getVatRateByCategory as apiGetVatRateByCategory,
  getCustomers as apiGetCustomers,
  getCustomerPenaltyRate as apiGetCustomerPenaltyRate
} from '@/api/market/base-data'
import type { BankFeeInfo } from './types'

// 加载国别列表
export const loadCountries = async (): Promise<string[]> => {
  try {
    const data = await getCountries()
    return data.map((r) => r.name).filter(Boolean)
  } catch (error) {
    console.error(error, '加载国别列表失败', false)
    return []
  }
}

// 加载品类列表（用于基础信息）
export const loadCategories = async (): Promise<string[]> => {
  try {
    const data = await getCategories()
    return data.map((r) => r.name).filter(Boolean)
  } catch (error) {
    console.error(error, '加载品类列表失败', false)
    return []
  }
}

// 加载产品列表（用于销售信息）
export const loadProducts = async (): Promise<string[]> => {
  try {
    const data = await getProducts()
    return data.map((r) => r.name).filter(Boolean)
  } catch (error) {
    console.error(error, '加载产品列表失败', false)
    return []
  }
}

// 加载银行列表
export const loadBankFees = async (): Promise<string[]> => {
  try {
    const data = await getPaymentBanks()
    return data.map((r) => r.name).filter(Boolean)
  } catch (error) {
    console.error(error, '加载银行列表失败', false)
    return []
  }
}

// 根据国别和品类获取税率
export const getTaxRates = async (country: string, category: string) => {
  try {
    const data = await apiGetTaxRates(country, category)
    return data
  } catch (error) {
    console.error(error, '获取税率失败', false)
    return { tariff_rate: 0, vat_rate: 0 }
  }
}

// 根据品类获取增值税率
export const getVatRateByCategory = async (category: string) => {
  try {
    const rate = await apiGetVatRateByCategory(category)
    return rate
  } catch (error) {
    console.error(error, '获取增值税率失败', false)
    return 0
  }
}

// 根据银行名称获取费率信息
export const getBankFeeInfo = async (bankName: string) => {
  try {
    const data = await apiGetBankFeeInfo(bankName)
    return data
  } catch (error) {
    console.error(error, '获取银行费率失败', false)
    return { 费率: 0, 最低: 0, 最高: 0, 电报费: 0, 优惠点差: 0 }
  }
}

// 批量获取银行费率信息（优化性能）
export const getBankFeeInfoBatch = async (bankNames: string[]) => {
  try {
    // 使用 Promise.all 并行查询所有银行
    const results = await Promise.all(
      bankNames.map(async (bankName) => {
        const data = await apiGetBankFeeInfo(bankName)
        return { bankName, data }
      })
    )

    // 转换为 Map 结构，方便查询
    const bankInfoMap: Record<string, BankFeeInfo> = {}
    results.forEach(({ bankName, data }) => {
      bankInfoMap[bankName] = data
    })

    return bankInfoMap
  } catch (error) {
    console.error(error, '批量获取银行费率失败', false)
    return {}
  }
}

// 根据国家获取默认付款天数
export const getCountryPaymentDays = async (country: string) => {
  try {
    const paymentDays = await apiGetCountryPaymentDays(country)
    return paymentDays
  } catch (error) {
    console.error(error, '获取国别付款天数失败', false)
    return 0
  }
}

// 加载客户列表
export const loadCustomers = async (): Promise<string[]> => {
  try {
    const data = await apiGetCustomers()
    return data.map((r) => r.name).filter(Boolean)
  } catch (error) {
    console.error(error, '加载客户列表失败', false)
    return []
  }
}

// 根据客户名称获取违约费率
export const getCustomerPenaltyRate = async (customerName: string) => {
  try {
    const rate = await apiGetCustomerPenaltyRate(customerName)
    return rate
  } catch (error) {
    console.error(error, '获取客户违约费率失败', false)
    return 0
  }
}
