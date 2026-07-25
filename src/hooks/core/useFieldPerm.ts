// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
/**
 * useFieldPerm - 字段权限控制 Composable
 *
 * 根据当前用户的角色配置，控制页面表单字段的可见性与可编辑性。
 *
 * permType: 0=不可见, 1=只读, 2=可编辑（默认）
 *
 * @example
 * ```ts
 * const { isFieldVisible, isFieldReadonly, filterFields } = useFieldPerm('admin_user')
 *
 * // 检查字段是否可见
 * if (!isFieldVisible('email')) return
 *
 * // 检查字段是否只读
 * const readonly = isFieldReadonly('username')
 *
 * // 过滤表单字段配置
 * const visibleFields = filterFields(allFormFields)
 * ```
 *
 * @module useFieldPerm
 */
import { computed, ref, watch } from 'vue'
import { storeToRefs } from '@/store'
import { useFieldPermStore } from '@/store/modules/fieldPerm'
import type { PermType } from '@/api/iam/fieldPerm'

export interface UseFieldPermOptions {
  /** 资源标识（可选，默认从路由获取） */
  resource?: string
  /** 资源标识的来源：'route' | 'param' | 'manual' */
  source?: 'route' | 'param' | 'manual'
  /** 是否自动加载权限（默认 true） */
  autoLoad?: boolean
}

export function useFieldPerm(options: UseFieldPermOptions = {}) {
  const { resource, source = 'route', autoLoad = true } = options

  const fieldPermStore = useFieldPermStore()
  const { cache, loading, error } = storeToRefs(fieldPermStore)

  // 当前资源标识
  const currentResource = computed(() => {
    if (resource) return resource
    // NOTE: 从路由元信息获取 resource（待实现，当前返回空字符串）
    // const route = useRoute()
    // return (route.meta as any)?.resource || ''
    return ''
  })

  // 权限数据
  const permData = computed(() => {
    const res = currentResource.value
    if (!res) return null
    return cache.value[res] || null
  })

  // 是否超级用户
  const isSuperuser = computed(() => {
    return permData.value?.isSuperuser || false
  })

  // 获取字段权限类型
  const getPermType = (fieldName: string): PermType => {
    // 超级用户拥有所有权限
    if (isSuperuser.value) return 2

    const data = permData.value
    if (!data) return 2 // 无权限数据时默认可编辑

    // 优先从 permissions 字典获取
    if (data.permissions && fieldName in data.permissions) {
      return data.permissions[fieldName]
    }

    // 默认可编辑
    return 2
  }

  // 字段是否可见（permType > 0）
  const isFieldVisible = (fieldName: string): boolean => {
    return getPermType(fieldName) > 0
  }

  // 字段是否只读（permType === 1）
  const isFieldReadonly = (fieldName: string): boolean => {
    return getPermType(fieldName) === 1
  }

  // 字段是否可编辑（permType === 2）
  const isFieldEditable = (fieldName: string): boolean => {
    return getPermType(fieldName) === 2
  }

  // 过滤可见字段
  const filterVisibleFields = <T extends { field?: string; prop?: string; name?: string }>(
    fields: T[]
  ): T[] => {
    return fields.filter((field) => {
      const key = field.field || field.prop || field.name
      if (!key) return true // 无标识字段默认显示
      return isFieldVisible(key as string)
    })
  }

  // 为字段添加只读标记
  const markReadonlyFields = <T extends Record<string, unknown>>(
    fields: T[],
    fieldKey: keyof T = 'field' as keyof T
  ): (T & { readonly?: boolean })[] => {
    return fields.map((field) => {
      const key = field[fieldKey] as string | undefined
      if (!key) return field

      const readonly = isFieldReadonly(key)
      return readonly ? { ...field, readonly: true } : field
    }) as (T & { readonly?: boolean })[]
  }

  // 获取只读字段列表
  const readonlyFields = computed((): string[] => {
    const data = permData.value
    if (!data) return []
    return data.readonlyFields || []
  })

  // 获取隐藏字段列表
  const hiddenFields = computed((): string[] => {
    const data = permData.value
    if (!data) return []
    return data.hiddenFields || []
  })

  // 获取可编辑字段列表
  const editableFields = computed((): string[] => {
    const data = permData.value
    if (!data) return []
    return data.editableFields || []
  })

  // 加载权限
  const loadPermissions = async (resourceToLoad?: string): Promise<void> => {
    const res = resourceToLoad || currentResource.value
    if (!res) {
      console.warn('[useFieldPerm] No resource specified for loading permissions')
      return
    }

    await fieldPermStore.fetchMyPerms(res)
  }

  // 重新加载权限
  const reloadPermissions = async (): Promise<void> => {
    const res = currentResource.value
    if (res) {
      fieldPermStore.clearCache(res)
      await loadPermissions(res)
    }
  }

  // 清除权限缓存
  const clearPermissions = (resourceToClear?: string): void => {
    const res = resourceToClear || currentResource.value
    if (res) {
      fieldPermStore.clearCache(res)
    }
  }

  // 自动加载权限
  if (autoLoad && currentResource.value) {
    // 使用 watch 确保在路由变化时重新加载
    watch(
      currentResource,
      async (newResource) => {
        if (newResource && !cache.value[newResource]) {
          await loadPermissions(newResource)
        }
      },
      { immediate: true }
    )
  }

  return {
    // 状态
    currentResource,
    isSuperuser,
    loading,
    error,
    permData,

    // 权限检查
    getPermType,
    isFieldVisible,
    isFieldReadonly,
    isFieldEditable,

    // 字段列表
    readonlyFields,
    hiddenFields,
    editableFields,

    // 工具函数
    filterVisibleFields,
    markReadonlyFields,

    // 操作
    loadPermissions,
    reloadPermissions,
    clearPermissions
  }
}

/**
 * 创建带缓存的 useFieldPerm 实例
 * 适用于在多个组件中共享同一资源的权限数据
 */
export function useFieldPermCached(resource: string) {
  const instance = useFieldPerm({ resource, autoLoad: false })

  // 确保权限已加载
  if (!instance.permData.value) {
    instance.loadPermissions(resource)
  }

  return instance
}
