/**
 * 量化分析模块「实盘执行」访问权限常量 —— 零依赖层
 * ---------------------------------------------------------------------------
 * 纪律：本文件只允许放置纯常量，禁止 import store / router / vue / API。
 *
 * 背景（2026-11-04 修复存量红）：此前常量定义在 quant-common.ts，而该文件
 * 静态 import useUserStore；router/modules/quant-analysis.ts 又 import 该常量。
 * 于是形成 router → quant-common → store → ... → router 的循环，在 vitest
 * 挂载 dashboard 视图时，QUANT_TRADING_ROLES 尚处于 TDZ，spread 报
 * "QUANT_TRADING_ROLES is not iterable"。
 *
 * 单一真值：路由 meta.roles 与所有跳转入口共用此常量，避免门禁名单漂移。
 */

/** 实盘执行组（交易管理 / 告警与通知）允许访问的角色；涉及真钱，仅管理员 */
export const QUANT_TRADING_ROLES: string[] = ['R_ADMIN']

/** 无权访问实盘执行组页面时的统一提示文案 */
export const QUANT_TRADING_DENIED_MSG = '实盘执行涉及模拟 / 实盘交易，仅管理员（R_ADMIN）可访问'
