/**
 * 字段权限状态管理模块
 *
 * @module store/modules/fieldPerm
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { useFieldPermRepository } from '@/repositories/field-perm'
import type { FieldPermMergeResult, PermType } from '@/repositories/field-perm'

export type { FieldPermMergeResult, PermType }

export const useFieldPermStore = defineStore(
  'fieldPermStore',
  () => {
    const repo = useFieldPermRepository()

    // ── State ──────────────────────────────────────────────────────────────
    const cache = ref<Record<string, FieldPermMergeResult>>({})
    const loading = ref(false)
    const error = ref<string | null>(null)

    // ── Getters ─────────────────────────────────────────────────────────────
    const getPermissions = computed(() => {
      return (resource: string): Record<string, PermType> => {
        return cache.value[resource]?.permissions || {}
      }
    })

    const getEditableFields = computed(() => {
      return (resource: string): string[] => {
        return cache.value[resource]?.editableFields || []
      }
    })

    const getReadonlyFields = computed(() => {
      return (resource: string): string[] => {
        return cache.value[resource]?.readonlyFields || []
      }
    })

    const getHiddenFields = computed(() => {
      return (resource: string): string[] => {
        return cache.value[resource]?.hiddenFields || []
      }
    })

    const isSuperuser = computed(() => {
      return (resource: string): boolean => {
        return cache.value[resource]?.isSuperuser || false
      }
    })

    // ── Actions ─────────────────────────────────────────────────────────────
    async function fetchMyPerms(resource: string) {
      loading.value = true
      error.value = null

      try {
        const res = await repo.fetchMyPerms(resource)
        if (res) {
          cache.value[resource] = res
        }
        return res
      } catch (e: unknown) {
        error.value = e instanceof Error ? e.message : '获取字段权限失败'
        return null
      } finally {
        loading.value = false
      }
    }

    function clearCache(resource?: string) {
      if (resource) {
        delete cache.value[resource]
      } else {
        cache.value = {}
      }
    }

    function setCache(resource: string, data: FieldPermMergeResult) {
      cache.value[resource] = data
    }

    return {
      // State
      cache,
      loading,
      error,
      // Getters
      getPermissions,
      getEditableFields,
      getReadonlyFields,
      getHiddenFields,
      isSuperuser,
      // Actions
      fetchMyPerms,
      clearCache,
      setCache
    }
  },
  {
    persist: false // 不持久化，权限从服务端获取
  }
)
