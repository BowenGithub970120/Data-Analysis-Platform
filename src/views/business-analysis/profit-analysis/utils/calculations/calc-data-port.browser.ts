/**
 * 主线程组合根：把浏览器 API 适配层注入纯计算层。
 *
 * 仅允许由应用入口（main.ts）或无 Worker 回退路径 import；
 * Worker 依赖图绝不能包含本模块（它会静态引入 @/api 层）。
 */
import { getTaxRates, getVatRateByCategory, getBankFeeInfoBatch } from '../matchingData'
import { setCalcDataPort } from './calc-data-port'

let installed = false

/** 幂等：多次调用不会重复注册端口 */
export function installBrowserCalcDataPort(): void {
  if (installed) return
  setCalcDataPort({ getTaxRates, getVatRateByCategory, getBankFeeInfoBatch })
  installed = true
}
