/**
 * 按钮权限统一配置聚合入口（兼容层）。
 *
 * 历史背景：本文件曾是一个 1386 行的单体，超出前端架构门禁的单文件 1000 行上限。
 * 2026-09-24 按职责拆分为 11 个模块：
 *   shared（类型/标签映射）infer（角色与 label/icon 推断）auth-mark（元数据与路由推导）
 *   config-content / config-system / config-market / config-business / config-quant
 *   （按业务板块切分的静态配置常量）aggregate（按原顺序聚合回 BUTTON_PERMISSION_CONFIG）
 *   discovery（自动发现与合并）query（对外查询接口）
 *
 * 这里只做再导出，**对外 API 完全不变**——所有下游文件无需改动即可继续
 * `import { xxx } from '@/config/modules/button-permissions'`。
 *
 * @see ./button-permissions/ — 拆分后的 11 个模块
 */

export * from './button-permissions/shared'
export * from './button-permissions/infer'
export * from './button-permissions/auth-mark'
export * from './button-permissions/aggregate'
export * from './button-permissions/discovery'
export * from './button-permissions/query'
