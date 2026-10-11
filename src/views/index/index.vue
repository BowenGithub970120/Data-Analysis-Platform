<!-- 布局容器 -->
<template>
  <div class="app-layout" :class="{ 'sidebar-open': isSidebarOpen }">
    <aside id="app-sidebar" aria-label="主导航侧边栏">
      <ArtSidebarMenu />
    </aside>

    <main id="app-main" role="main">
      <div id="app-header">
        <ArtHeaderBar />
      </div>
      <div id="app-content">
        <ArtPageContent />
      </div>
    </main>

    <div id="app-global">
      <ArtGlobalComponent />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, watch, onMounted, onBeforeUnmount } from 'vue'
  import { useRoute } from 'vue-router'
  import { useSettingStore } from '@/store/modules/setting'
  import { useBreakpoints } from '@/composables/useBreakpoints'

  defineOptions({ name: 'AppLayout' })

  const route = useRoute()
  const settingStore = useSettingStore()
  const isSidebarOpen = computed(() => settingStore.menuOpen)
  const { below } = useBreakpoints()

  // 移动端路由切换后关闭侧边栏
  watch(
    () => route.path,
    () => {
      if (below('mobile_sidebar')) {
        settingStore.setMenuOpen(false)
      }
    }
  )

  // ESC 键关闭移动端侧边栏
  const handleKeydown = (e: KeyboardEvent) => {
    if (e.key === 'Escape' && below('mobile_sidebar') && settingStore.menuOpen) {
      settingStore.setMenuOpen(false)
    }
  }

  onMounted(() => {
    document.addEventListener('keydown', handleKeydown)
  })

  onBeforeUnmount(() => {
    document.removeEventListener('keydown', handleKeydown)
  })
</script>

<style lang="scss" scoped>
  @use './style';
</style>
