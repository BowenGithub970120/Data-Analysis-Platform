/**
 * market-insight 模块统一 API 聚合入口（兼容层）。
 *
 * 历史背景：本文件曾是一个 1232 行的单体，超出前端架构门禁的单文件 1000 行上限。
 * 2026-09-24 按功能模块拆分为 9 个模块：
 *   client（统一客户端）source-schema（数据源/Schema/上传分析）
 *   history-table（历史表与透视）runtime-config（运行配置）
 *   forecast（预测载荷与版本）report（洞察报告与模型结果）
 *   models（模型发现/诊断/训练进度）factor-analysis（因子分析）
 *   brazil-export（巴西出口图表）
 *
 * 这里只做再导出，**对外 API 完全不变**——所有下游文件无需改动即可继续
 * `import { xxx } from '@/api/market/market-insight'`。
 *
 * @see ./market-insight/ — 拆分后的 9 个模块
 */

export * from './market-insight/client'
export * from './market-insight/source-schema'
export * from './market-insight/history-table'
export * from './market-insight/runtime-config'
export * from './market-insight/forecast'
export * from './market-insight/report'
export * from './market-insight/models'
export * from './market-insight/factor-analysis'
export * from './market-insight/brazil-export'
