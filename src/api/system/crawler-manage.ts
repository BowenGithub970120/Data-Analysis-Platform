/**
 * 爬虫管理 API — Barrel re-export
 * 
 * 原 1670 行文件已按功能域拆分为 4 个子模块：
 * - crawler-core.ts          — 核心类型 + 通用爬虫操作
 * - mooket-auth.ts           — 牧集认证
 * - cattle-global-scripts.ts — Cattle Global 脚本管理
 * - cattle-global-ddd.ts     — Cattle Global DDD API
 * 
 * 外部 import 路径不变：import { ... } from '@/api/system/crawler-manage'
 */

export * from './crawler-core'
export * from './mooket-auth'
export * from './cattle-global-scripts'
export * from './cattle-global-ddd'
