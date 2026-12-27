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
 *
 * 2026-12-18 审计修复：
 * - 新增 QUANT_ACCESSIBLE_ROLES（P1-4），消除 10 处重复写全量角色列表的模式；
 *   路由统一引用常量，新增角色或策略调整只改一处。
 */

/** 量化分析模块默认访问角色：所有登录角色可见绝大多数菜单 */
export const QUANT_ACCESSIBLE_ROLES: string[] = ['R_SUPER', 'R_ADMIN', 'R_USER']

/** 实盘执行组（交易管理 / 告警与通知）允许访问的角色；涉及真钱，仅超级管理员 */
export const QUANT_TRADING_ROLES: string[] = ['R_SUPER']

/**
 * 无权访问实盘执行组页面时的统一提示文案
 * 注意：当前前端未消费此常量（权限拒绝走通用 403 页面）。
 * 预留供 beforeEach guard 或 403 页定制使用（P1-3 观察项）。
 */
export const QUANT_TRADING_DENIED_MSG = '实盘执行涉及模拟 / 实盘交易，仅超级管理员（R_SUPER）可访问'
