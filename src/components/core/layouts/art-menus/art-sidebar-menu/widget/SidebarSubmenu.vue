<template>
  <template v-for="(item, index) in processedItems" :key="getUniqueKey(item, index)">
    <!-- 分组标题：当 group 值发生变化时渲染 -->
    <div
      v-if="shouldShowGroupHeader(item, index)"
      class="menu-group-header"
      :class="{
        'menu-group-header--collapsed': !menuOpen,
        'quant-menu-group-label': isQuantGroup(item)
      }"
    >
      <span class="menu-group-header__line" />
      <span class="menu-group-header__text">{{ getGroupLabel(item.meta.group!) }}</span>
      <span class="menu-group-header__line" />
    </div>

    <ElSubMenu
      v-if="item._hasVisibleChildren"
      :index="item.path || item.meta.title"
      :level="level"
      :class="{ 'is-quant-menu': isQuantMenu(item) }"
    >
      <template #title>
        <div v-if="item.meta?.icon" class="menu-icon flex-cc">
          <ArtSvgIcon
            :icon="item.meta.icon"
            :size="18"
            :color="theme?.iconColor"
            :style="{ color: theme.iconColor }"
          />
        </div>
        <span class="menu-name">
          {{ item._formattedTitle }}
        </span>
        <div v-if="item.meta.showBadge" class="art-badge art-badge-sidebar" />
        <div v-if="item.meta.showTextBadge" class="art-text-badge">
          {{ item.meta.showTextBadge }}
        </div>
      </template>

      <SidebarSubmenu
        :list="item._children"
        :is-mobile="isMobile"
        :level="level + 1"
        :theme="theme"
        @close="closeMenu"
      />
    </ElSubMenu>

    <ElMenuItem
      v-else
      :index="
        isExternalLink(item)
          ? `ext-${item.meta.link || item.path || index}`
          : item.path || `/menu-${index}`
      "
      :level-item="level + 1"
      :class="{ 'is-quant-menu': isQuantMenu(item) }"
      @click="goPage(item)"
    >
      <div v-if="item.meta?.icon" class="menu-icon flex-cc">
        <ArtSvgIcon
          :icon="item.meta.icon"
          :size="18"
          :color="theme?.iconColor"
          :style="{ color: theme.iconColor }"
        />
      </div>

      <template #title>
        <div class="menu-item-text">
          <span class="menu-name">{{ item._formattedTitle }}</span>
          <span v-if="item._formattedDesc" class="menu-desc">{{ item._formattedDesc }}</span>
        </div>
        <div v-if="item.meta.showBadge" class="art-badge art-badge-sidebar" />
        <div v-if="item.meta.showTextBadge" class="art-text-badge">
          {{ item.meta.showTextBadge }}
        </div>
      </template>
    </ElMenuItem>
  </template>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { AppRouteRecord } from '@/types/router'
  import { formatMenuTitle } from '@/utils/router'
  import { handleMenuJump } from '@/utils/navigation'
  import { storeToRefs } from '@/store'
  import { useSettingStore } from '@/store/modules/setting'
  import { useI18n } from 'vue-i18n'
  import i18n from '@/locales'

  interface MenuTheme {
    iconColor?: string
  }

  interface Props {
    /** 菜单标题 */
    title?: string
    /** 菜单列表 */
    list?: AppRouteRecord[]
    /** 主题配置 */
    theme?: MenuTheme
    /** 是否为移动端模式 */
    isMobile?: boolean
    /** 菜单层级 */
    level?: number
  }

  interface Emits {
    /** 关闭菜单事件 */
    (e: 'close'): void
  }

  const props = withDefaults(defineProps<Props>(), {
    title: '',
    list: () => [],
    theme: () => ({}),
    isMobile: false,
    level: 0
  })

  const emit = defineEmits<Emits>()

  const settingStore = useSettingStore()
  const { t } = useI18n()

  const { menuOpen } = storeToRefs(settingStore)

  // ── 分组标题逻辑 ──────────────────────────
  // 动态分组标签：自动生成 i18n key，格式为 "menus.groups.{group}"
  // 若翻译存在则使用翻译，否则降级为 group 原始值
  const shouldShowGroupHeader = (item: ProcessedMenuItem, index: number): boolean => {
    if (!item.meta?.group) return false
    if (index === 0) return true
    const prevItem = processedItems.value[index - 1]
    return prevItem?.meta?.group !== item.meta.group
  }

  const getGroupLabel = (group: string): string => {
    // 优先尝试完整的 i18n key: menus.groups.{group}
    const key = `menus.groups.${group}`
    if (i18n.global.te(key)) {
      return t(key)
    }
    // 回退：尝试旧版量化专用 key 格式（向后兼容）
    const legacyKey = `menus.quantAnalysis.group${group.charAt(0).toUpperCase() + group.slice(1)}`
    if (i18n.global.te(legacyKey)) {
      return t(legacyKey)
    }
    // 最终回退：直接显示 group 原始值
    return group
  }

  // ── 原有逻辑 ──────────────────────────────

  const isQuantMenu = (item: AppRouteRecord): boolean => {
    // P2-7：优先使用顶层路由的显式 meta 标记（quant-analysis 已声明 isQuantMenu: true）。
    // 对未声明标记的子路由，回退到路径前缀匹配（稳定可靠）。
    // 不再依赖 title.includes('量化') —— 国际化时英文环境会失效。
    if (item.meta?.isQuantMenu) return true
    const ownPath = String(item.path || '')
    return ownPath.startsWith('/quant-analysis')
  }

  /**
   * 判断分组标题是否属于量化分析菜单
   * P2-7：优先使用 meta.isQuantGroup 标记，回退到 group 值 + 圈号匹配。
   */
  const isQuantGroup = (item: ProcessedMenuItem): boolean => {
    if (item.meta?.isQuantGroup) return true
    const group = item.meta?.group
    if (!group) return false
    if (['research', 'validation', 'trading'].includes(group)) {
      const label = getGroupLabel(group)
      return /[①②③]/.test(label)
    }
    return false
  }

  // ── 性能优化：一次性处理菜单数据，避免模板中重复递归 ─────────────────────────

  interface ProcessedMenuItem extends AppRouteRecord {
    _hasVisibleChildren: boolean
    _children?: ProcessedMenuItem[]
    /** 预格式化的菜单标题，避免模板中重复调用 formatMenuTitle */
    _formattedTitle?: string
    /** 预格式化的菜单副标题（meta.desc），用于澄清分组内语义 */
    _formattedDesc?: string
  }

  /**
   * 递归处理菜单列表：过滤隐藏项 + 预计算可见子菜单标记
   * 只在 props.list 变化时执行一次，避免模板渲染时重复递归
   */
  const processedItems = computed<ProcessedMenuItem[]>(() => {
    if (!props.list || props.list.length === 0) return []
    return processRoutes(props.list)
  })

  /**
   * 菜单副标题：支持 i18n key（quant-analysis 的 11 个页面已收敛到 quantPages.*）。
   * 其它模块继续传纯文本，行为不变；key 不存在时不显示，避免把 key 暴露给用户。
   */
  function formatMenuDesc(desc: string): string {
    if (/^(menus|quantPages)\./.test(desc)) {
      return i18n.global.te(desc) ? String(t(desc)) : ''
    }
    return desc
  }

  function processRoutes(items: AppRouteRecord[]): ProcessedMenuItem[] {
    if (!items || items.length === 0) return []

    const result: ProcessedMenuItem[] = []
    for (const item of items) {
      if (item.meta?.isHide) continue

      const processedChildren = item.children ? processRoutes(item.children) : []
      const processed: ProcessedMenuItem = {
        ...item,
        _hasVisibleChildren: processedChildren.length > 0,
        _children: processedChildren.length > 0 ? processedChildren : undefined,
        _formattedTitle: item.meta?.title ? formatMenuTitle(item.meta.title) : '',
        _formattedDesc: item.meta?.desc ? formatMenuDesc(String(item.meta.desc)) : ''
      }
      result.push(processed)
    }
    return result
  }

  /**
   * 跳转到指定页面
   * @param item 菜单项数据
   */
  const goPage = (item: AppRouteRecord): void => {
    closeMenu()
    handleMenuJump(item)
  }

  /**
   * 关闭菜单
   * 触发父组件的关闭事件
   */
  const closeMenu = (): void => {
    emit('close')
  }

  /**
   * 判断是否为外部链接
   * @param item 菜单项数据
   * @returns 是否为外部链接
   */
  const isExternalLink = (item: AppRouteRecord): boolean => {
    return !!(item.meta.link && !item.meta.isIframe)
  }

  /**
   * 生成唯一的 key
   * 使用 path、title 和 index 组合确保唯一性
   * @param item 菜单项数据
   * @param index 索引
   * @returns 唯一的 key
   */
  const getUniqueKey = (item: AppRouteRecord, index: number): string => {
    return `${item.path || item.meta.title || 'menu'}-${props.level}-${index}`
  }
</script>

<style scoped lang="scss">
  // ── 分组标题样式 ──────────────────────────
  .menu-group-header {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 16px 20px 6px;
    font-size: 11px;
    font-weight: 600;
    color: var(--el-text-color-secondary);
    text-transform: uppercase;
    letter-spacing: 0.08em;
    user-select: none;

    &__line {
      flex: 1;
      height: 1px;
      background: var(--el-border-color-lighter);
    }

    &__text {
      flex-shrink: 0;
      white-space: nowrap;
    }

    // 折叠态：只显示一条横线
    &--collapsed {
      padding: 12px 14px 4px;

      .menu-group-header__text {
        display: none;
      }
    }
  }

  // ── 量化菜单分组标题（流程引导）──────
  // 步骤编号 ①②③ 使用主色，增强流程感
  .quant-menu-group-label {
    .menu-group-header__text {
      font-weight: 700;
      color: var(--art-primary);
    }

    // 分隔线也染上主色，增强视觉引导
    .menu-group-header__line {
      background: oklch(70% 0.23 260deg / 25%);
    }
  }

  // ── 量化菜单样式 ──────────────────────────
  :deep(.is-quant-menu > .el-sub-menu__title),
  :deep(.is-quant-menu.el-menu-item) {
    position: relative;
  }

  :deep(.is-quant-menu > .el-sub-menu__title::after),
  :deep(.is-quant-menu.el-menu-item::after) {
    position: absolute;
    inset: 7px 8px;
    pointer-events: none;
    content: '';
    background: var(
      --quant-menu-gradient,
      linear-gradient(135deg, rgb(37 99 235 / 10%), rgb(16 185 129 / 8%))
    );
    border-radius: var(--radius-lg);
    opacity: 0;
    transition: opacity 0.2s ease;
  }

  :deep(.is-quant-menu:hover > .el-sub-menu__title::after),
  :deep(.is-quant-menu.el-menu-item:hover::after),
  :deep(.is-quant-menu.is-active::after),
  :deep(.is-quant-menu.is-active > .el-sub-menu__title::after) {
    opacity: 1;
  }

  :deep(.is-quant-menu .menu-name) {
    position: relative;
    z-index: 1;
    font-weight: 700;
    letter-spacing: 0.01em;
  }

  :deep(.is-quant-menu .menu-icon) {
    position: relative;
    z-index: 1;
  }

  // ── 菜单副标题（meta.desc）──────
  .menu-item-text {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
  }

  .menu-desc {
    font-size: 11px;
    font-weight: 400;
    line-height: 1.25;
    color: var(--el-text-color-secondary);
    word-break: break-all;
    white-space: normal;
  }

  // 侧边菜单角标样式
  :deep(.art-badge-sidebar) {
    right: 20px;
  }

  // 侧边菜单文字角标样式
  :deep(.art-text-badge) {
    right: 12px;
  }
</style>
