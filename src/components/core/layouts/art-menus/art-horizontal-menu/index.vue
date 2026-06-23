<!-- 水平菜单 -->
<template>
  <div class="flex-1 overflow-hidden" :class="{ 'is-mobile': isMobileScreen }">
    <ElMenu
      v-if="!isMobileScreen"
      :router="true"
      :ellipsis="true"
      mode="horizontal"
      :default-active="routerPath"
      :text-color="isDark ? 'var(--art-gray-800)' : 'var(--art-gray-700)'"
      :popper-offset="-6"
      background-color="transparent"
      :show-timeout="50"
      :hide-timeout="50"
      popper-class="horizontal-menu-popper"
      class="w-full border-none"
    >
      <HorizontalSubmenu
        v-for="item in filteredMenuItems"
        :key="item.path"
        :item="item"
        :is-mobile="false"
        :level="0"
      />
    </ElMenu>

    <!-- 移动端：显示下拉选择器 -->
    <div v-else class="horizontal-menu-mobile">
      <ElDropdown trigger="click" @command="handleMenuSelect">
        <div class="horizontal-menu-mobile__trigger">
          <span>{{ currentMenuLabel || '菜单' }}</span>
          <i class="ri-arrow-down-s-line"></i>
        </div>
        <template #dropdown>
          <ElDropdownMenu>
            <ElDropdownItem
              v-for="item in filteredMenuItems"
              :key="item.path"
              :command="item"
              :class="{ 'is-active': item.path === routerPath }"
            >
              <ArtSvgIcon :icon="item.meta.icon" class="mr-2" />
              {{ item.meta.title }}
            </ElDropdownItem>
          </ElDropdownMenu>
        </template>
      </ElDropdown>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { AppRouteRecord } from '@/types/router'
  import HorizontalSubmenu from './widget/HorizontalSubmenu.vue'
  import { useSettingStore } from '@/store/modules/setting'
  import { useWindowSize } from '@vueuse/core'
  import { handleMenuJump } from '@/utils/navigation'

  defineOptions({ name: 'ArtHorizontalMenu' })

  const settingStore = useSettingStore()
  const { isDark } = storeToRefs(settingStore)
  const router = useRouter()

  const MOBILE_BREAKPOINT = 1024

  interface Props {
    /** 菜单列表数据 */
    list: AppRouteRecord[]
  }

  const route = useRoute()

  const props = withDefaults(defineProps<Props>(), {
    list: () => []
  })

  const { width } = useWindowSize()

  /** 移动端屏幕判断 */
  const isMobileScreen = computed(() => width.value < MOBILE_BREAKPOINT)

  /** 当前激活菜单的标签 */
  const currentMenuLabel = computed(() => {
    const activeItem = props.list.find((item) => item.path === routerPath.value)
    return activeItem?.meta?.title || ''
  })

  /**
   * 过滤后的菜单项列表
   * 只显示未隐藏的菜单项
   */
  const filteredMenuItems = computed(() => {
    return filterMenuItems(props.list)
  })

  /**
   * 当前激活的路由路径
   * 用于菜单高亮显示
   */
  const routerPath = computed(() => String(route.meta.activePath || route.path))

  /**
   * 递归过滤菜单项，移除隐藏的菜单
   * 如果一个父菜单的所有子菜单都被隐藏，则父菜单也会被隐藏
   * @param items 菜单项数组
   * @returns 过滤后的菜单项数组
   */
  const filterMenuItems = (items: AppRouteRecord[]): AppRouteRecord[] => {
    return items
      .filter((item) => {
        // 如果当前项被隐藏，直接过滤掉
        if (item.meta.isHide) {
          return false
        }

        // 如果有子菜单，递归过滤子菜单
        if (item.children && item.children.length > 0) {
          const filteredChildren = filterMenuItems(item.children)
          // 如果所有子菜单都被过滤掉了，则隐藏父菜单
          return filteredChildren.length > 0
        }

        // 叶子节点且未被隐藏，保留
        return true
      })
      .map((item) => ({
        ...item,
        children: item.children ? filterMenuItems(item.children) : undefined
      }))
  }

  /**
   * 处理移动端菜单选择
   */
  const handleMenuSelect = (item: AppRouteRecord) => {
    if (item.path) {
      router.push(item.path)
    }
  }
</script>

<style scoped>
  /* Remove el-menu bottom border */
  :deep(.el-menu) {
    border-bottom: none !important;
  }

  /* Remove default styles for first-level menu items */
  :deep(.el-menu-item[tabindex='0']) {
    background-color: transparent !important;
    border: none !important;
  }

  /* Remove bottom border from submenu titles */
  :deep(.el-menu--horizontal .el-sub-menu__title) {
    padding: 0 30px 0 10px !important;
    border: 0 !important;
  }

  /* 移动端菜单样式 */
  .horizontal-menu-mobile {
    padding: 0 12px;

    &__trigger {
      display: flex;
      align-items: center;
      gap: 4px;
      padding: 8px 16px;
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid rgba(255, 255, 255, 0.15);
      border-radius: 8px;
      color: var(--art-gray-700);
      cursor: pointer;
      font-size: 14px;
      transition: all 0.2s;

      &:hover {
        background: rgba(255, 255, 255, 0.1);
      }

      i {
        font-size: 18px;
      }
    }
  }

  :global(html.dark) {
    .horizontal-menu-mobile__trigger {
      background: rgba(255, 255, 255, 0.05);
      border-color: rgba(255, 255, 255, 0.1);
      color: var(--art-gray-200);

      &:hover {
        background: rgba(255, 255, 255, 0.1);
      }
    }
  }
</style>
