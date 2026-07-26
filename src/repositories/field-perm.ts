/**
 * FieldPerm Repository — 字段权限领域数据访问层
 * 封装 @/api/iam/fieldPerm 调用，解耦 Store 与 API 直连
 */
import { fieldPermApi } from '@/api/iam/field-perm'
import type { FieldPermMergeResult, PermType } from '@/api/iam/field-perm'

export type { FieldPermMergeResult, PermType }

export class FieldPermRepository {
  /** 获取当前用户的字段权限 */
  async fetchMyPerms(resource: string) {
    return await fieldPermApi.fetchMyPerms(resource)
  }
}

let _instance: FieldPermRepository | null = null
export const useFieldPermRepository = () => {
  if (!_instance) _instance = new FieldPermRepository()
  return _instance
}
