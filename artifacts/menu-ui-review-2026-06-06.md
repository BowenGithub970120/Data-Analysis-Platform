# 菜单 UI 设计评审报告

**日期**: 2026-06-06
**范围**: 全站菜单系统（Sidebar / Horizontal / Mixed 三种布局模式）

---

## 架构概览

项目支持三种菜单布局，通过设置面板切换：

| 布局 | 组件 | 适用场景 |
|------|------|----------|
| **左侧菜单** | `ArtSidebarMenu` | 默认模式，经典侧边栏 |
| **双列菜单** | `ArtSidebarMenu` (Dual Mode) | 一级菜单在左侧窄列，二级在右侧宽列 |
| **水平菜单** | `ArtHorizontalMenu` | 顶部横向排列 |
| **混合菜单** | `ArtMixedMenu` | 顶部横向滚动 + 左右箭头导航 |

---

## 优点

### 1. 多主题支持完善
- Design / Dark / Light 三套视觉主题，通过 `theme.scss` 的 mixin 体系实现
- 暗黑模式下菜单项有专属样式覆盖（`.dark` 选择器）
- 量化菜单（`is-quant-menu`）有独立的渐变 hover 效果，辨识度高

### 2. 移动端适配到位
- 800px 以下侧边栏自动收起为 0 宽度，通过遮罩层（`.menu-model`）弹出
- 1024px 以下水平菜单/混合菜单自动切换为下拉选择器
- 使用 `100dvh` 处理 iOS Safari 地址栏问题

### 3. 双列菜单设计精巧
- 左侧列显示一级菜单图标，支持文字/纯图标两种模式切换
- 右侧列显示当前选中一级菜单下的子菜单
- 折叠按钮有 hover 显示动画

### 4. 性能优化
- `SidebarSubmenu` 使用 `processedItems` computed 一次性预处理，避免模板中重复递归
- `HorizontalMenu` 的 `filterMenuItems` 递归过滤隐藏项
- `MixedMenu` 使用 `useThrottleFn` 节流处理滚动事件（16ms ≈ 60fps）

### 5. 角标系统
- 支持圆点角标 (`showBadge`) 和文字角标 (`showTextBadge`)
- 通过 `useMenuBadge` composable 动态注入，支持告警数量等实时数据

### 6. 菜单数据流清晰
```
后端 API (扁平) → MenuProcessor.buildMenuTree() (树形)
                → sortByField/sortByOrder (排序)
                → filterEmptyMenus (过滤空项)
                → normalizeMenuPaths (路径规范化)
                → useMenuStore.menuList
                → 各菜单组件消费
```

---

## 问题与建议

### P1 — 高优先级

#### P1-1: `SidebarSubmenu` 分组标题国际化键硬编码
**位置**: `SidebarSubmenu.vue:121-125`
```typescript
const groupLabelMap: Record<string, string> = {
  research: 'menus.quantAnalysis.groupResearch',
  validation: 'menus.quantAnalysis.groupValidation',
  trading: 'menus.quantAnalysis.groupTrading'
}
```
**问题**: 分组标签映射硬编码在子菜单组件内，新增分组需要修改组件代码。
**建议**: 将 `groupLabelMap` 移到配置文件或路由 meta 中，例如 `item.meta.groupLabel` 直接存储国际化 key。

#### P1-2: 双列菜单 `isFirstLevel` 激活判断过于简单
**位置**: `ArtSidebarMenu/index.vue:30-33`
```html
:class="{
  'is-active': menu.meta.isFirstLevel
    ? menu.path === route.path
    : menu.path === firstLevelMenuPath
}"
```
**问题**: 一级菜单激活判断用 `menu.path === route.path`，但当一级菜单本身不可点击（仅作为目录）时，这个判断可能永远不成立。`firstLevelMenuPath` 取的是 `route.matched[0]?.path`，某些嵌套路由下可能匹配不准。
**建议**: 统一使用 `firstLevelMenuPath` 作为一级菜单的激活判断标准。

#### P1-3: 混合菜单的 `scrollbar-wrapper` margin 硬编码
**位置**: `ArtMixedMenu/index.vue:307`
```css
:deep(.scrollbar-wrapper) {
  margin: 0 50px 0 30px;
}
@media (width <= 1440px) {
  :deep(.scrollbar-wrapper) {
    margin: 0 45px;
  }
}
```
**问题**: 左右 margin 不对称（左30px，右50px），视觉上可能不居中。小屏幕下简化为 `0 45px`，仍然不对称。
**建议**: 使用对称 margin 或通过 flexbox 自动居中。

### P2 — 中优先级

#### P2-1: 水平菜单子菜单组件 Props 定义风格不一致
`HorizontalSubmenu` 使用 `defineProps` Options API 风格（`type: Object as PropType`），而 `SidebarSubmenu` 使用 `defineProps<Props>()` TypeScript 泛型风格。同一模块内两种风格混用降低可维护性。

#### P2-2: `ElMenuItem` 的 `:index` 对外部链接设为 `undefined`
**位置**: `SidebarSubmenu.vue:48`
```html
:index="isExternalLink(item) ? undefined : item.path || `menu-${index}`"
```
**问题**: Element Plus 的 `el-menu-item` 的 `index` 用于高亮匹配，设为 `undefined` 可能导致控制台警告或高亮行为异常。
**建议**: 对外部链接使用唯一的 fallback index，如 `` `external-${index}` ``。

#### P2-3: 双列菜单折叠按钮的 transform hack
**位置**: `ArtSidebarMenu/index.vue:220-225`
```typescript
const scrollbarStyle = computed(() => {
  const isCollapsed = isDualMenu.value && !menuOpen.value
  return {
    transform: isCollapsed ? 'translateY(-50px)' : 'translateY(0)',
    height: isCollapsed ? 'calc(100% + 50px)' : 'calc(100% - 60px)',
  }
})
```
**问题**: 通过 `transform` + `height` 组合隐藏 header 区域来"折叠"菜单，实现方式 hacky。折叠时 header 仍然渲染只是视觉上移出视口。
**建议**: 直接使用 `v-show` 或 `v-if` 控制 header 显示，或使用 CSS `overflow: hidden` + `max-height` 过渡。

#### P2-4: `MenuProcessor.processBackendMenu` 的超时错误被吞
**位置**: `MenuProcessor.ts:30-39`
```typescript
try {
  menuList = await this.processBackendMenu()
  // ...
} catch {
  menuList = await this.processFrontendMenu()
  menuList = this.filterOutExceptionMenu(menuList)
}
```
**问题**: `catch` 块没有记录任何日志，后端菜单获取失败（超时/网络错误）时完全静默，不利于问题排查。
**建议**: 至少加 `console.warn` 记录回退原因。

### P3 — 低优先级 / 建议

#### P3-1: `theme.scss` 中 Design/Dark 主题共用 mixin，Light 主题独立写
Light 主题（`.el-menu-light`）的样式没有使用 `theme-menu-base` mixin，导致 menu-item 的 `margin-left` 和 `border-radius` 与其他主题不一致。这是有意设计还是遗漏需要确认。

#### P3-2: 菜单折叠时 popup 菜单的 `margin-bottom` 未重置
**位置**: `theme.scss:47-58`
```scss
@mixin popup-menu-item {
  margin-bottom: $popup-menu-margin; // 5px
  &:last-of-type { margin-bottom: 0; }
}
```
popup 中的子菜单项之间 5px 间距，但 `el-sub-menu` 本身也应用了这个间距，导致父级 SubMenu 与它的 popup 子菜单视觉间距不一致。

#### P3-3: `formatMenuTitle` 在每个菜单项渲染时都调用
在 `HorizontalSubmenu` 和 `MixedMenu` 中，`formatMenuTitle` 在模板中直接调用。虽然这是轻量函数，但在大量菜单项时可以考虑预处理缓存（`MixedMenu` 已经通过 `processedMenuList` 做了预处理，是好的做法，建议 `HorizontalSubmenu` 也效仿）。

#### P3-4: 量化菜单的伪元素渐变硬编码
**位置**: `SidebarSubmenu.vue:265-268`
```css
background: v-bind(
  "isDark ? 'linear-gradient(...)' : 'linear-gradient(...)'"
)
```
渐变颜色值直接写在模板的 `v-bind` 中，无法通过 CSS 变量或主题系统统一管理。
**建议**: 提取为 CSS 变量或 theme 配置项。

#### P3-5: `ArtUserMenu` 使用 `setTimeout` 控制 Popover 关闭时序
**位置**: `ArtUserMenu.vue:116-119`
```typescript
const closeUserMenu = (): void => {
  setTimeout(() => {
    userMenuPopover.value.hide()
  }, 100)
}
```
使用 `setTimeout(100ms)` 延迟关闭 popover，依赖竞态条件。如果用户在 100ms 内快速操作可能导致 popover 状态异常。
**建议**: 使用 `nextTick` 或在确认弹窗关闭后再隐藏。

---

## 总体评价

| 维度 | 评分 | 说明 |
|------|------|------|
| 视觉设计 | ⭐⭐⭐⭐ | 三套主题 + 量化菜单渐变，美观度好 |
| 交互体验 | ⭐⭐⭐⭐ | 折叠动画、移动端适配、hover 效果完善 |
| 代码架构 | ⭐⭐⭐⭐ | 组件拆分合理，数据流清晰，composable 抽取得当 |
| 可维护性 | ⭐⭐⭐½ | 少量硬编码和风格不一致，整体可维护 |
| 性能 | ⭐⭐⭐⭐ | computed 缓存、节流处理到位 |
| 无障碍 | ⭐⭐½ | 缺少 ARIA 标签、键盘导航支持 |

**综合评分**: **8.2/10** — 是一个设计精良、功能完善的菜单系统，主要问题集中在细节打磨和代码一致性上。
