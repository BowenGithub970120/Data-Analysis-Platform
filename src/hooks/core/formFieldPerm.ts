/**
 * formFieldPerm - 表单字段权限增强工具
 *
 * 提供字段权限增强的表单工具函数，使普通表单能够感知字段权限
 *
 * @example
 * ```vue
 * <script setup>
 * import { reactive } from 'vue'
 * import { useFormFieldPerm } from '@/hooks/core/formFieldPerm'
 *
 * const formItems = reactive([
 *   { key: 'username', label: '用户名', type: 'input' },
 *   { key: 'email', label: '邮箱', type: 'input' },
 *   { key: 'phone', label: '电话', type: 'input' }
 * ])
 *
 * const { visibleItems, readonlyItems, applyFieldPerm } = useFormFieldPerm('admin_user', formItems)
 *
 * // 或者手动检查权限
 * const canEdit = (key) => !readonlyItems.value.includes(key)
 * </script>
 * ```
 *
 * @module useFormFieldPerm
 */
import { computed, ref, watch } from 'vue'
import { useFieldPerm } from './useFieldPerm'

export interface FormItem {
  key: string
  label?: string
  type?: string
  hidden?: boolean
  readonly?: boolean
  disabled?: boolean
  [key: string]: unknown
}

export interface UseFormFieldPermOptions {
  /** 是否自动过滤隐藏字段（默认 true） */
  autoFilterHidden?: boolean
  /** 是否自动标记只读字段（默认 true） */
  autoMarkReadonly?: boolean
  /** 初始表单配置（可选） */
  initialItems?: FormItem[]
}

/**
 * 创建表单字段权限管理器
 */
export function useFormFieldPerm(resource: string, options: UseFormFieldPermOptions = {}) {
  const { autoFilterHidden = true, autoMarkReadonly = true, initialItems } = options

  // 使用 useFieldPerm 获取权限数据
  const fieldPerm = useFieldPerm({ resource, autoLoad: true })

  // 表单配置（响应式）
  const formItems = ref<FormItem[]>(initialItems || [])

  // 设置表单配置
  const setFormItems = (items: FormItem[]) => {
    formItems.value = items
  }

  // 只读字段列表
  const readonlyFields = computed(() => {
    return fieldPerm.readonlyFields.value
  })

  // 隐藏字段列表
  const hiddenFields = computed(() => {
    return fieldPerm.hiddenFields.value
  })

  // 可编辑字段列表
  const editableFields = computed(() => {
    return fieldPerm.editableFields.value
  })

  // 检查字段是否只读
  const isFieldReadonly = (key: string): boolean => {
    if (!autoMarkReadonly) return false
    return fieldPerm.isFieldReadonly(key)
  }

  // 检查字段是否隐藏
  const isFieldHidden = (key: string): boolean => {
    if (!autoFilterHidden) return false
    return !fieldPerm.isFieldVisible(key)
  }

  // 检查字段是否可编辑
  const isFieldEditable = (key: string): boolean => {
    return fieldPerm.isFieldEditable(key)
  }

  // 获取字段权限类型
  const getFieldPermType = (key: string) => {
    return fieldPerm.getPermType(key)
  }

  /**
   * 应用字段权限到表单配置
   * 返回一个新数组，包含权限增强后的字段配置
   */
  const applyFieldPermToItems = <T extends FormItem>(items: T[]): T[] => {
    return items.map((item) => {
      // 隐藏不可见字段
      if (isFieldHidden(item.key)) {
        return { ...item, hidden: true } as T
      }

      // 标记只读字段
      if (isFieldReadonly(item.key)) {
        return { ...item, readonly: true, disabled: true } as T
      }

      return item
    })
  }

  /**
   * 获取可见字段
   * 过滤掉隐藏的字段
   */
  const getVisibleItems = <T extends FormItem>(items: T[]): T[] => {
    if (!autoFilterHidden) return items
    return items.filter((item) => !isFieldHidden(item.key))
  }

  /**
   * 获取只读字段
   * 返回只读字段的 key 列表
   */
  const getReadonlyItemKeys = (): string[] => {
    if (!autoMarkReadonly) return []
    return readonlyFields.value
  }

  /**
   * 获取权限增强的字段配置
   * 自动过滤隐藏字段，自动标记只读字段
   */
  const visibleItems = computed(() => {
    return applyFieldPermToItems(formItems.value)
  })

  /**
   * 获取权限状态摘要
   */
  const permissionSummary = computed(() => {
    const all = formItems.value.length
    const hidden = hiddenFields.value.filter((f) =>
      formItems.value.some((item) => item.key === f)
    ).length
    const readonly = readonlyFields.value.filter((f) =>
      formItems.value.some((item) => item.key === f)
    ).length
    const editable = all - hidden - readonly

    return {
      total: all,
      visible: all - hidden,
      hidden,
      readonly,
      editable
    }
  })

  return {
    // 状态
    currentResource: fieldPerm.currentResource,
    isSuperuser: fieldPerm.isSuperuser,
    loading: fieldPerm.loading,
    error: fieldPerm.error,

    // 字段列表
    readonlyFields,
    hiddenFields,
    editableFields,
    formItems,

    // 权限检查
    isFieldReadonly,
    isFieldHidden,
    isFieldEditable,
    getFieldPermType,

    // 操作
    setFormItems,
    applyFieldPermToItems,
    getVisibleItems,
    getReadonlyItemKeys,

    // 权限增强后的字段
    visibleItems,

    // 权限摘要
    permissionSummary,

    // 重新加载权限
    reloadPermissions: fieldPerm.reloadPermissions
  }
}

/**
 * 创建静态表单字段权限检查器
 * 适用于不需要响应式更新的场景
 */
export function createStaticFieldPermChecker(resource: string) {
  const fieldPerm = useFieldPerm({ resource, autoLoad: false })

  // 立即加载权限
  fieldPerm.loadPermissions(resource)

  return {
    isFieldReadonly: fieldPerm.isFieldReadonly,
    isFieldVisible: fieldPerm.isFieldVisible,
    isFieldEditable: fieldPerm.isFieldEditable,
    getPermType: fieldPerm.getPermType,
    readonlyFields: fieldPerm.readonlyFields,
    hiddenFields: fieldPerm.hiddenFields,
    editableFields: fieldPerm.editableFields
  }
}
