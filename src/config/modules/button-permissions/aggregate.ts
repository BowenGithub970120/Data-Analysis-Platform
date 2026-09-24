/**
 * BUTTON_PERMISSION_CONFIG 静态配置聚合表。
 *
 * 原文件里这是一段 594 行的单体字面量。拆分时按业务板块切成 5 个常量文件，
 * 这里按**原顺序**展开合并：
 *   article → system/data/monitor → market-analysis → business/customer → quant
 *
 * 展开顺序即数组顺序，因此合并后的模块序列与原文件逐键一致。
 */

import type { UnifiedButtonPermissionModule } from './shared'
import { ARTICLE_BUTTON_PERMISSION_MODULES } from './config-content'
import { SYSTEM_BUTTON_PERMISSION_MODULES } from './config-system'
import { MARKET_ANALYSIS_BUTTON_PERMISSION_MODULES } from './config-market'
import { BUSINESS_ANALYSIS_BUTTON_PERMISSION_MODULES } from './config-business'
import { QUANT_ANALYSIS_BUTTON_PERMISSION_MODULES } from './config-quant'

export const BUTTON_PERMISSION_CONFIG: UnifiedButtonPermissionModule[] = [
  ...ARTICLE_BUTTON_PERMISSION_MODULES,
  ...SYSTEM_BUTTON_PERMISSION_MODULES,
  ...MARKET_ANALYSIS_BUTTON_PERMISSION_MODULES,
  ...BUSINESS_ANALYSIS_BUTTON_PERMISSION_MODULES,
  ...QUANT_ANALYSIS_BUTTON_PERMISSION_MODULES
]
