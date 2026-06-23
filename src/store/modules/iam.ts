/**
 * IAM (Identity and Access Management) store
 * 管理身份认证、用户、角色、权限状态
 */
import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import { useIamRepository } from '@/repositories/iam'
import type {
  User,
  Role,
  Permission,
  LoginParams,
  RegisterParams,
  CreateUserParams,
  UpdateUserParams,
  AssignRoleParams
} from '@/repositories/iam'

// ─── 类型定义 ─────────────────────────────────────────────────────────────────

export type {
  User,
  Role,
  Permission,
  LoginParams,
  RegisterParams,
  CreateUserParams,
  UpdateUserParams,
  AssignRoleParams
}

// ─── Store 定义 ───────────────────────────────────────────────────────────────

export const useIamStore = defineStore(
  'iam',
  () => {
    const repo = useIamRepository()

    // ─── 状态 ───────────────────────────────────────────────────────────────────
    const currentUser = ref<User | null>(null)
    const users = ref<User[]>([])
    const roles = ref<Role[]>([])
    const permissions = ref<Permission[]>([])
    const isAuthenticated = ref(false)
    const loading = ref(false)
    const token = ref<string>('')

    // ─── Actions ────────────────────────────────────────────────────────────────

    /** 登录 */
    async function login(params: LoginParams) {
      loading.value = true
      try {
        const res = await repo.login(params)
        token.value = res.token
        currentUser.value = res.user
        isAuthenticated.value = true
        return res
      } catch (e) {
        console.error('[iam] login error:', e)
        throw e
      } finally {
        loading.value = false
      }
    }

    /** 登出 */
    async function logout() {
      loading.value = true
      try {
        await repo.logout()
      } catch (e) {
        console.error('[iam] logout error:', e)
      } finally {
        currentUser.value = null
        isAuthenticated.value = false
        token.value = ''
        loading.value = false
      }
    }

    /** 注册 */
    async function register(params: RegisterParams) {
      loading.value = true
      try {
        const res = await repo.register(params)
        return res
      } catch (e) {
        console.error('[iam] register error:', e)
        throw e
      } finally {
        loading.value = false
      }
    }

    /** 获取当前用户 */
    async function fetchCurrentUser() {
      if (!token.value) return
      loading.value = true
      try {
        const res = await repo.fetchCurrentUser()
        currentUser.value = res
        isAuthenticated.value = true
        return res
      } catch (e) {
        console.error('[iam] fetchCurrentUser error:', e)
        // Token 可能已过期，清除状态
        token.value = ''
        isAuthenticated.value = false
        throw e
      } finally {
        loading.value = false
      }
    }

    /** 获取用户列表 */
    async function fetchUsers(params?: { page?: number; pageSize?: number; keyword?: string }) {
      loading.value = true
      try {
        const res = await repo.fetchUsers(params)
        users.value = res.data || []
        return res
      } catch (e) {
        console.error('[iam] fetchUsers error:', e)
        throw e
      } finally {
        loading.value = false
      }
    }

    /** 获取单个用户详情 */
    async function fetchUserById(userId: string) {
      loading.value = true
      try {
        const res = await repo.fetchUserById(userId)
        return res
      } catch (e) {
        console.error('[iam] fetchUserById error:', e)
        throw e
      } finally {
        loading.value = false
      }
    }

    /** 创建用户 */
    async function createUser(params: CreateUserParams) {
      loading.value = true
      try {
        const res = await repo.createUser(params)
        return res
      } catch (e) {
        console.error('[iam] createUser error:', e)
        throw e
      } finally {
        loading.value = false
      }
    }

    /** 更新用户 */
    async function updateUser(userId: string, params: UpdateUserParams) {
      loading.value = true
      try {
        const res = await repo.updateUser(userId, params)
        // 如果更新的是当前用户，同步更新 currentUser
        if (currentUser.value && currentUser.value.id === userId) {
          Object.assign(currentUser.value, res)
        }
        return res
      } catch (e) {
        console.error('[iam] updateUser error:', e)
        throw e
      } finally {
        loading.value = false
      }
    }

    /** 删除用户 */
    async function deleteUser(userId: string) {
      loading.value = true
      try {
        const res = await repo.deleteUser(userId)
        // 从列表中移除
        users.value = users.value.filter((u) => u.id !== userId)
        return res
      } catch (e) {
        console.error('[iam] deleteUser error:', e)
        throw e
      } finally {
        loading.value = false
      }
    }

    /** 获取角色列表 */
    async function fetchRoles() {
      loading.value = true
      try {
        const res = await repo.fetchRoles()
        roles.value = res
        return res
      } catch (e) {
        console.error('[iam] fetchRoles error:', e)
        throw e
      } finally {
        loading.value = false
      }
    }

    /** 获取权限列表 */
    async function fetchPermissions() {
      loading.value = true
      try {
        const res = await repo.fetchPermissions()
        permissions.value = res
        return res
      } catch (e) {
        console.error('[iam] fetchPermissions error:', e)
        throw e
      } finally {
        loading.value = false
      }
    }

    /** 分配角色 */
    async function assignRole(params: AssignRoleParams) {
      loading.value = true
      try {
        const res = await repo.assignRole(params.userId, params.roleId)
        return res
      } catch (e) {
        console.error('[iam] assignRole error:', e)
        throw e
      } finally {
        loading.value = false
      }
    }

    /** 撤销角色 */
    async function revokeRole(userId: string, roleId: string) {
      loading.value = true
      try {
        const res = await repo.revokeRole(userId, roleId)
        return res
      } catch (e) {
        console.error('[iam] revokeRole error:', e)
        throw e
      } finally {
        loading.value = false
      }
    }

    /** 检查权限 */
    function checkPermission(permissionCode: string): boolean {
      if (!currentUser.value) return false
      return currentUser.value.permissions.includes(permissionCode)
    }

    /** 重置状态 */
    function reset() {
      currentUser.value = null
      users.value = []
      roles.value = []
      permissions.value = []
      isAuthenticated.value = false
      loading.value = false
      token.value = ''
    }

    // ─── 返回所有状态和 actions ─────────────────────────────────────────────────
    return {
      // state
      currentUser,
      users,
      roles,
      permissions,
      isAuthenticated,
      loading,
      token,
      // actions
      login,
      logout,
      register,
      fetchCurrentUser,
      fetchUsers,
      fetchUserById,
      createUser,
      updateUser,
      deleteUser,
      fetchRoles,
      fetchPermissions,
      assignRole,
      revokeRole,
      checkPermission,
      reset
    }
  },
  {
    persist: {
      pick: ['token']
    }
  }
)
