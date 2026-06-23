/**
 * 字段权限 API module
 * 对接后端 /api/v1/iam/field-perms/* 路由
 */
import { createApi } from '@/utils/http/api-base'

const { req } = createApi('/api/v1/iam/field-perms')

// ─── 类型定义 ───────────────────────────────────────────────────────────────

export type PermType = 0 | 1 | 2 // 0=hidden, 1=readonly, 2=editable

export interface FieldPerm {
  id: string
  resource: string
  fieldName: string
  fieldLabel: string
  roleId: string
  permType: PermType
  createdAt: string
  updatedAt: string
}

export interface FieldPermBatchItem {
  fieldName: string
  fieldLabel?: string
  permType: PermType
}

export interface FieldPermMergeResult {
  resource: string
  permissions: Record<string, PermType>
  editableFields?: string[]
  readonlyFields?: string[]
  hiddenFields?: string[]
  isSuperuser?: boolean
}

export interface FieldPermCreatePayload {
  resource: string
  field_name: string
  field_label?: string
  role_id: string
  perm_type: PermType
}

export interface FieldPermUpdatePayload {
  perm_type?: PermType
  field_label?: string
}

// ─── API 客户端 ─────────────────────────────────────────────────────────────

export const fieldPermApi = {
  // ── 获取我的字段权限 ─────────────────────────────────────────────────────

  /**
   * 获取当前用户的字段权限
   * @param resource 资源标识
   */
  fetchMyPerms(resource: string) {
    return req<FieldPermMergeResult>(`/mine?resource=${encodeURIComponent(resource)}`)
  },

  // ── 管理接口（管理员）────────────────────────────────────────────────────

  /**
   * 获取字段权限列表
   */
  fetchList(params?: { resource?: string; role_id?: string }) {
    const qs = new URLSearchParams(
      Object.entries(params || {})
        .filter(([, v]) => v !== undefined && v !== null && v !== '')
        .map(([k, v]) => [k, String(v)])
    ).toString()
    return req<FieldPerm[]>(qs ? `/list?${qs}` : '/list')
  },

  /**
   * 获取单个字段权限
   */
  fetchById(id: string) {
    return req<FieldPerm>(`/${id}`)
  },

  /**
   * 创建字段权限
   */
  create(payload: FieldPermCreatePayload) {
    return req<{ id: string }>('/create', { method: 'POST', body: payload })
  },

  /**
   * 更新字段权限
   */
  update(id: string, payload: FieldPermUpdatePayload) {
    return req<{ success: boolean }>(`/edit?perm_id=${id}`, { method: 'POST', body: payload })
  },

  /**
   * 删除字段权限
   */
  delete(id: string) {
    return req<{ success: boolean }>(`/delete?perm_id=${id}`, { method: 'POST' })
  },

  /**
   * 批量保存字段权限
   */
  batchSave(payload: { resource: string; role_id: string; perms: FieldPermBatchItem[] }) {
    return req<{ success: boolean }>('/batch-save', { method: 'POST', body: payload })
  }
}

// Named exports
export const {
  fetchMyPerms,
  fetchList: fetchFieldPermList,
  fetchById: fetchFieldPermById,
  create: createFieldPerm,
  update: updateFieldPerm,
  delete: deleteFieldPerm,
  batchSave: batchSaveFieldPerms
} = fieldPermApi

export default fieldPermApi
