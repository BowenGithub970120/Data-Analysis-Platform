<template>
  <ElConfigProvider size="default" :locale="locales[language]" :z-index="3000">
    <!-- 跳过导航链接 — 键盘无障碍 -->
    <a href="#main-content" class="skip-nav">跳到主要内容</a>
    <RouterView></RouterView>
  </ElConfigProvider>
</template>

<script setup lang="ts">
  import { ipHelper } from './utils/ip-helper'
  import { storeToRefs } from '@/store'
  import { toRef } from 'vue'
  import { useUserStore } from './store/modules/user'
  import { onlineUserTracker } from './services/auth'
  import { getSession } from '@/services/auth/auth-service'
  import zh from 'element-plus/es/locale/lang/zh-cn'
  import en from 'element-plus/es/locale/lang/en'
  import { systemUpgrade } from './utils/sys'
  import { toggleTransition } from './utils/ui/animation'
  import { checkStorageCompatibility } from './utils/storage'
  import { initializeTheme } from './hooks/core/useTheme'
  import { useMenuBadge } from './composables/useMenuBadge'
  import type { Session } from '@supabase/supabase-js'

  const getSupabaseSessionId = (session: Session): string => {
    const sid = (session as Session & { session_id?: string }).session_id
    return sid || session.access_token
  }

  const userStore = useUserStore()
  const language = toRef(userStore, 'language')

  const locales = {
    zh: zh,
    en: en
  }

  onBeforeMount(() => {
    toggleTransition(true)
    initializeTheme()
  })

  onMounted(async () => {
    checkStorageCompatibility()
    toggleTransition(false)
    systemUpgrade()

    const {
      data: { session }
    } = await getSession()
    if (session && userStore.isLogin) {
      // 并行加载字典+权限，不阻塞主流程
      // 单独 try-catch 保证单个失败不影响另一个
      Promise.allSettled([
        userStore.fetchDictList().catch((e) => console.warn('加载字典数据失败:', e)),
        userStore.fetchButtonPermissions().catch((e) => console.warn('加载按钮权限失败:', e))
      ])

      const user = session.user

      // 获取客户端 IP 地址
      let clientIP = ''
      try {
        clientIP = await ipHelper.getClientIP()
      } catch (e) {
        console.warn('获取客户端IP失败:', e)
      }

      onlineUserTracker.trackUserLogin({
        userId: user.id,
        userEmail: user.email ?? '',
        userName: (user.user_metadata?.name as string) || (user.email ?? ''),
        ipAddress: clientIP,
        userAgent: navigator.userAgent,
        sessionId: getSupabaseSessionId(session)
      })
      onlineUserTracker.startHeartbeat(getSupabaseSessionId(session))

      // 启动菜单角标自动刷新
      const { startBadgeRefresh } = useMenuBadge()
      startBadgeRefresh()
    }
  })

  // 页面卸载时停止心跳
  onBeforeUnmount(() => {
    onlineUserTracker.stopHeartbeat()
  })
</script>
