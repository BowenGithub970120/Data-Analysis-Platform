<!-- 布局内容 -->
<template>
  <div class="layout-content" :class="{ 'overflow-auto': isFullPage }" :style="containerStyle">
    <div id="app-content-header">
      <!-- 节日滚动 -->
      <ArtFestivalTextScroll v-if="!isFullPage" />

      <!-- 路由信息调试 -->
      <div
        v-if="isOpenRouteInfo === 'true'"
        class="px-2 py-1.5 mb-3 text-sm text-g-500 bg-g-200 border-full-d rounded-md"
      >
        router meta：{{ route.meta }}
      </div>
    </div>

    <RouterView v-if="isRefresh" v-slot="{ Component, route: slotRoute }" :style="contentStyle">
      <!-- 缓存路由动画 -->
      <Transition :name="showTransitionMask ? '' : actualTransition" mode="out-in">
        <KeepAlive :max="8" :exclude="keepAliveExclude">
          <ArtResponsivePage
            v-if="Component && slotRoute.meta.keepAlive && !isFullPage"
            :wrapper-class="slotRoute.meta.pageWrapperClass as string"
          >
            <component :is="Component" :key="slotRoute.path" class="art-page-view" />
          </ArtResponsivePage>
          <component
            :is="Component"
            v-else-if="Component && slotRoute.meta.keepAlive"
            :key="slotRoute.path"
            class="art-page-view"
          />
        </KeepAlive>
      </Transition>

      <!-- 非缓存路由动画 -->
      <Transition :name="showTransitionMask ? '' : actualTransition" mode="out-in">
        <ArtResponsivePage
          v-if="Component && !slotRoute.meta.keepAlive && !isFullPage"
          :wrapper-class="slotRoute.meta.pageWrapperClass as string"
        >
          <component :is="Component" :key="slotRoute.path" class="art-page-view" />
        </ArtResponsivePage>
        <component
          :is="Component"
          v-else-if="Component && !slotRoute.meta.keepAlive"
          :key="slotRoute.path"
          class="art-page-view"
        />
      </Transition>
    </RouterView>

    <!-- 全屏页面切换过渡遮罩（用于提升页面切换视觉体验） -->
    <Teleport to="body">
      <div
        v-show="showTransitionMask"
        class="fixed top-0 left-0 z-[2000] w-screen h-screen pointer-events-none bg-box"
      />
    </Teleport>

    <!-- 主内容锚点 — 跳过导航链接的目标 -->
    <div id="main-content" tabindex="-1"></div>
  </div>
</template>
<script setup lang="ts">
  import { toRef } from 'vue'
  import type { CSSProperties } from 'vue'
  import { useRoute } from 'vue-router'
  import ArtResponsivePage from './ArtResponsivePage.vue'
  import { useAutoLayoutHeight } from '@/composables'
  import { useSettingStore } from '@/store/modules/setting'
  import { useWorktabStore } from '@/store/modules/worktab'

  defineOptions({ name: 'ArtPageContent' })

  const route = useRoute()
  const { containerMinHeight } = useAutoLayoutHeight()
  const settingStore = useSettingStore()
  const pageTransition = toRef(settingStore, 'pageTransition')
  const containerWidth = toRef(settingStore, 'containerWidth')
  const refresh = toRef(settingStore, 'refresh')
  const worktabStore = useWorktabStore()
  const keepAliveExclude = toRef(worktabStore, 'keepAliveExclude')

  const isRefresh = shallowRef(true)
  const isOpenRouteInfo = import.meta.env.VITE_OPEN_ROUTE_INFO
  const showTransitionMask = ref(false)

  // 标记是否是首次加载（浏览器刷新）
  const isFirstLoad = ref(true)

  // 检查当前路由是否需要使用无基础布局模式
  const isFullPage = computed(() => route.matched.some((r) => r.meta?.isFullPage))
  const prevIsFullPage = ref(isFullPage.value)

  // 切换动画名称：首次加载、从全屏返回时不使用动画
  const actualTransition = computed(() => {
    if (isFirstLoad.value) return ''
    if (prevIsFullPage.value && !isFullPage.value) return ''
    return pageTransition.value
  })

  // 监听全屏状态变化，显示过渡遮罩
  watch(isFullPage, (val, oldVal) => {
    if (val !== oldVal) {
      showTransitionMask.value = true
      // 缩短遮罩显示时间，加快切换速度
      setTimeout(() => {
        showTransitionMask.value = false
      }, 30)
    }

    nextTick(() => {
      prevIsFullPage.value = val
    })
  })

  const containerStyle = computed(
    (): CSSProperties =>
      isFullPage.value
        ? {
            position: 'fixed',
            top: 0,
            left: 0,
            width: '100%',
            height: '100vh',
            zIndex: 2500,
            background: 'var(--default-bg-color)'
          }
        : {
            // 路由声明全宽意图（is-full-width）时，突破布局容器 BOXED 宽度限制，强制铺满
            maxWidth:
              route.meta.pageWrapperClass === 'is-full-width' ? '100%' : containerWidth.value,
            minHeight: containerMinHeight.value
          }
  )

  const contentStyle = computed(
    (): CSSProperties => ({
      minHeight: containerMinHeight.value
    })
  )

  const reload = () => {
    isRefresh.value = false
    nextTick(() => {
      isRefresh.value = true
    })
  }

  watch(refresh, reload, { flush: 'post' })

  // 组件挂载后标记首次加载完成
  onMounted(() => {
    // 延迟一帧，确保首次渲染完成
    nextTick(() => {
      isFirstLoad.value = false
    })
  })
</script>
