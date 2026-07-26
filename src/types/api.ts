/**
 * 统一 API 响应类型定义
 *
 * 与后端 backend/core/responses.py 的 APIResponse / APIErrorResponse 模型对齐。
 *
 * 后端响应字段：code, message, data, trace_id, timestamp, status
 * 前端使用 code / message / data 三个核心字段，其余字段通过 extra 兼容。
 *
 * @module types/api
 */

/** 统一 API 成功响应 */
export interface ApiResponse<T = unknown> {
  /** 业务状态码，200=成功 */
  code: number
  /** 用户友好的消息 */
  message: string
  /** 响应数据 */
  data: T
  /** 请求追踪 ID（可选） */
  trace_id?: string
  /** Unix 时间戳（可选） */
  timestamp?: number
  /** HTTP 状态描述（可选） */
  status?: string
}

/** 统一 API 错误响应 */
export interface ApiErrorResponse {
  /** 业务错误码 */
  code: number
  /** 错误描述 */
  message: string
  /** 详细错误信息（可选） */
  detail?: string
  /** 请求追踪 ID（可选） */
  trace_id?: string
  /** Unix 时间戳（可选） */
  timestamp?: number
}

/** 分页列表响应 */
export interface ApiListResponse<T = unknown> extends ApiResponse<T[]> {
  /** 总条数（用于分页） */
  total: number
}
