/**
 * 通用常量定义模块
 *
 * 提供项目中常用的常量值，避免魔术字符串散落各处。
 *
 * @module types/common/constants
 */

/** API 成功状态码 */
export const SUCCESS_CODE = 'success' as const

/** API 成功状态码类型 */
export type SuccessCode = typeof SUCCESS_CODE
