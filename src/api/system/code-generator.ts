/**
 * 代码生成器 API
 */
import { authFetch } from '@/utils/http/auth-fetch'

const BASE_URL = ''

// ==================== 类型定义 ====================

/** 生成类型 */
export interface GenType {
  value: string
  label: string
  description?: string
}

/** 表信息 */
export interface TableInfo {
  table_name: string
  table_comment?: string
}

/** 字段信息 */
export interface ColumnInfo {
  column_name: string
  column_comment?: string
  column_type: string
  data_type: string
  is_nullable: boolean
  column_key?: string
  column_default?: string
  character_maximum_length?: number
  numeric_precision?: number
  numeric_scale?: number
  extra?: string
  /** 生成配置时使用 */
  field_name?: string
  form_type?: string
  query_type?: string
  required?: boolean
  pk?: boolean
}

/** 生成配置 */
export interface GenConfig {
  id?: string
  table_name: string
  table_comment?: string
  class_name: string
  module_name?: string
  business_name?: string
  function_name?: string
  author?: string
  template_type: 'fastapi' | 'vue'
  columns?: ColumnInfo[]
  created_at?: string
  updated_at?: string
}

/** 代码预览结果 */
export interface CodePreview {
  files: Record<string, string>
}

/** 生成结果 */
export interface BuildResult {
  success: boolean
  output_path?: string
  message?: string
}

// ==================== 内部辅助函数 ====================

interface ApiResponse<T = unknown> {
  code: number
  data?: T | null
  msg?: string
  message?: string
}

async function get<T = unknown>(path: string, params?: Record<string, unknown>): Promise<T> {
  const url = params
    ? `${BASE_URL}${path}?${new URLSearchParams(
        Object.entries(params).map(([k, v]) => [k, String(v)])
      )}`
    : `${BASE_URL}${path}`
  const res = await authFetch(url, { withAuth: false })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json() as Promise<T>
}

async function post<T = unknown>(path: string, body?: unknown): Promise<T> {
  const res = await authFetch(`${BASE_URL}${path}`, {
    method: 'POST',
    withAuth: false,
    headers: { 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json() as Promise<T>
}

// ==================== API 方法 ====================

/** 获取下拉选项 */
export async function getSelects() {
  return get<
    ApiResponse<{
      genTypes: GenType[]
      formTypes: { value: string; label: string }[]
      templates: Record<string, string[]>
    }>
  >('/api/v1/code-gen/selects')
}

/** 获取表列表 */
export async function getTableSelect(keyword?: string) {
  return get<ApiResponse<TableInfo[]>>('/api/v1/code-gen/table-select', { keyword })
}

/** 获取字段列表 */
export async function getColumnList(tableName: string) {
  return get<ApiResponse<ColumnInfo[]>>('/api/v1/code-gen/column-list', { tableName })
}

/** 获取配置列表 */
export async function getConfigList(keyword?: string, page = 1, pageSize = 20) {
  return get<ApiResponse<{ data: GenConfig[]; total: number }>>('/api/v1/code-gen/list', {
    keyword,
    page,
    pageSize
  })
}

/** 获取配置详情 */
export async function getConfigView(id: string) {
  return get<ApiResponse<GenConfig>>('/api/v1/code-gen/view', { id })
}

/** 保存配置 */
export async function saveConfig(data: Partial<GenConfig>) {
  return post<ApiResponse<GenConfig>>('/api/v1/code-gen/edit', {
    tableName: data.table_name,
    tableComment: data.table_comment,
    className: data.class_name,
    moduleName: data.module_name,
    businessName: data.business_name,
    functionName: data.function_name,
    author: data.author,
    templateType: data.template_type,
    columns: data.columns
  })
}

/** 删除配置 */
export async function deleteConfig(id: string) {
  return post<ApiResponse<{ success: boolean }>>('/api/v1/code-gen/delete', { id })
}

/** 预览代码 */
export async function previewCode(tableName: string, templateType: 'fastapi' | 'vue') {
  return post<ApiResponse<CodePreview>>('/api/v1/code-gen/preview', {
    tableName,
    templateType
  })
}

/** 生成代码 */
export async function buildCode(tableName: string, templateType: 'fastapi' | 'vue') {
  return post<ApiResponse<BuildResult>>('/api/v1/code-gen/build', {
    tableName,
    templateType
  })
}

/** 创建表 */
export async function createTable(data: {
  tableName: string
  tableComment?: string
  columns: ColumnInfo[]
}) {
  return post<ApiResponse<{ success: boolean }>>('/api/v1/code-gen/create-table', {
    tableName: data.tableName,
    tableComment: data.tableComment,
    columns: data.columns
  })
}

/** 同步字段 */
export async function syncFields(tableName: string) {
  return post<ApiResponse<{ columns: ColumnInfo[] }>>('/api/v1/code-gen/sync-fields', {
    tableName
  })
}

/** 执行 DDL */
export async function executeDDL(ddl: string) {
  return post<ApiResponse<{ success: boolean }>>('/api/v1/code-gen/execute-ddl', { ddl })
}

// 默认导出
export default {
  getSelects,
  getTableSelect,
  getColumnList,
  getConfigList,
  getConfigView,
  saveConfig,
  deleteConfig,
  previewCode,
  buildCode,
  createTable,
  syncFields,
  executeDDL
}
