// {{ table_comment }} TypeScript 类型定义

/** {{ table_comment }}实体 */
export interface {{ class_name }} {
  id?: string
  name: string
  description: string
  createdAt?: string
  updatedAt?: string
}

/** {{ table_comment }}列表响应 */
export interface {{ class_name }}ListResponse {
  data: {{ class_name }}[]
  total: number
  page: number
  pageSize: number
  success: boolean
}

/** {{ table_comment }}详情响应 */
export interface {{ class_name }}DetailResponse {
  data: {{ class_name }}
  success: boolean
}

/** 保存请求 */
export interface {{ class_name }}SaveRequest {
  id?: string
  name: string
  description?: string
}

/** 列表查询参数 */
export interface {{ class_name }}QueryParams {
  keyword?: string
  page?: number
  pageSize?: number
}
