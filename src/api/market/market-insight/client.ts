/**
 * market-insight 模块统一 API 客户端。
 *
 * 拆分自原 `market-insight.ts`（1232 行，超出前端架构门禁 1000 行上限）。
 * 各业务域模块共用这一个 `createApi` 实例，避免重复构造。
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

/** market-insight 模块统一 API 客户端 */
export const _api = createApi(API_PREFIX.MARKET_INSIGHT)
