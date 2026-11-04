/**
 * 利润计算数据源端口回归测试
 *
 * 背景：Worker 的 Rollup 子构建没有 Vue 插件，纯计算层一旦静态引入 @/api 层，
 * 就会经 router 的 views glob 把全站 .vue 拉进依赖图，导致生产构建失败。
 * 本用例守住两条底线：
 * 1. 浏览器端口（走 API 适配层）与 Worker 快照端口产出完全相同的计算结果；
 * 2. 未注入端口时不静默走零值，而是抛出明确错误。
 */
import { describe, it, expect, vi } from 'vitest'
import { createDefaultForm } from '../profitFormDefaults'
import { performCalculations } from '../calculations/performCalculations'
import { getCalcDataPort } from '../calculations/calc-data-port'
import { installBrowserCalcDataPort } from '../calculations/calc-data-port.browser'
import { installSnapshotCalcDataPort } from '@/utils/workers/reverse-calc-data'

const fixtures = vi.hoisted(() => ({
  taxRates: { tariff_rate: 0.12, vat_rate: 0.09 },
  vatRate: 0.13,
  bankFee: { 费率: 0.001, 最低: 0, 最高: 0, 电报费: 0, 优惠点差: 0 }
}))

vi.mock('@/api/market/base-data', () => ({
  getCountries: async () => [],
  getCategories: async () => [],
  getProducts: async () => [],
  getPaymentBanks: async () => [],
  getCountryPaymentDays: async () => 0,
  getTaxRates: async () => fixtures.taxRates,
  getVatRateByCategory: async () => fixtures.vatRate,
  getBankFeeInfo: async () => fixtures.bankFee
}))

const calcDate = new Date('2026-06-01T00:00:00Z')

describe('利润计算数据源端口', () => {
  it('未注入端口时抛出明确错误，不静默使用零值', async () => {
    await expect(performCalculations(createDefaultForm(), calcDate)).rejects.toThrow(
      '利润计算数据源未初始化'
    )
  })

  it('浏览器端口与 Worker 快照端口的计算结果完全一致', async () => {
    const form = createDefaultForm()

    installBrowserCalcDataPort()
    const browserResult = await performCalculations(form, calcDate)

    installSnapshotCalcDataPort({
      taxRates: fixtures.taxRates,
      vatRateByCategory: { 牛产品: fixtures.vatRate },
      bankFeeInfo: {}
    })
    const port = getCalcDataPort()
    expect(await port.getTaxRates('巴西', '牛肉')).toEqual(fixtures.taxRates)
    expect(await port.getVatRateByCategory('牛产品')).toBe(fixtures.vatRate)
    expect(await port.getVatRateByCategory('未配置品类')).toBe(0)

    const workerResult = await performCalculations(form, calcDate)
    expect(workerResult).toEqual(browserResult)
  })
})
