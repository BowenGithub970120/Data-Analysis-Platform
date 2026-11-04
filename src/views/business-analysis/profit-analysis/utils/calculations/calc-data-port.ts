/**
 * 利润计算链的基础数据源端口（Worker 安全）
 *
 * 纯计算层不得静态 import @/api、@/utils/http、@/router 等前端模块：
 * Web Worker 由 Vite 用独立的 Rollup 子构建打包，子构建没有 Vue 插件；
 * 一旦依赖图经 api-base → router → component-loader 的 views glob 扫描拉进
 * 全站 .vue 组件，构建就会因「Expression expected」失败。
 *
 * 主线程与 Worker 各自在组合根注入实现（依赖倒置），计算逻辑本身保持不变。
 */
import type { BankFeeInfo } from '../types'

export interface TaxRateInfo {
  tariff_rate: number
  vat_rate: number
}

export interface CalcDataPort {
  getTaxRates(country: string, category: string): Promise<TaxRateInfo>
  getVatRateByCategory(category: string): Promise<number>
  getBankFeeInfoBatch(bankNames: string[]): Promise<Record<string, BankFeeInfo>>
}

let port: CalcDataPort | null = null

export function setCalcDataPort(next: CalcDataPort): void {
  port = next
}

export function getCalcDataPort(): CalcDataPort {
  if (!port) {
    throw new Error('利润计算数据源未初始化：请在应用入口调用 installBrowserCalcDataPort()')
  }
  return port
}
