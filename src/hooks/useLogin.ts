/**
 * =============================================================================
 * 登录 Composable
 * 在 Vue 组件中使用的登录逻辑封装
 * =============================================================================
 */

import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from '@/utils/element'
import { loginService } from '@/services/auth'
import { useUserStore } from '@/store/modules/user'
import type { LoginParams } from '@/types/auth'

const getErrorMessage = (error: unknown): string => {
  if (error instanceof Error) return error.message
  return String(error)
}

export function useLogin() {
  const router = useRouter()
  const userStore = useUserStore()

  const loading = ref(false)
  const loginForm = ref<LoginParams>({
    email: '',
    password: ''
  })

  /**
   * 执行登录
   */
  const handleLogin = async () => {
    // 验证表单
    if (!loginForm.value.email || !loginForm.value.password) {
      ElMessage.error('请输入邮箱和密码')
      return
    }

    loading.value = true

    try {
      const result = await loginService.login(loginForm.value)

      if (result.success) {
        // 登录成功后，加载用户信息、字典和按钮权限
        try {
          await Promise.all([
            userStore.fetchUserInfo(),
            userStore.fetchDictList(),
            userStore.fetchButtonPermissions()
          ])

          ElMessage.success('登录成功')

          // 跳转到首页或重定向页面
          const redirect = router.currentRoute.value.query.redirect as string
          router.push(redirect || '/')
        } catch (error: unknown) {
          console.error('加载用户数据失败:', error)
          ElMessage.warning('登录成功，但部分数据加载失败')

          // 即使加载失败也允许跳转
          const redirect = router.currentRoute.value.query.redirect as string
          router.push(redirect || '/')
        }
      } else {
        ElMessage.error(result.error || '登录失败')
      }
    } catch (error: unknown) {
      ElMessage.error(getErrorMessage(error) || '登录失败')
    } finally {
      loading.value = false
    }
  }

  /**
   * 退出登录
   */
  const handleLogout = async () => {
    try {
      await loginService.logout()
      ElMessage.success('已退出登录')
      router.push('/auth/login')
    } catch (error: unknown) {
      ElMessage.error(getErrorMessage(error) || '退出失败')
    }
  }

  return {
    loading,
    loginForm,
    handleLogin,
    handleLogout
  }
}
