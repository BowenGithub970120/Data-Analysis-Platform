# 样式规范：Tailwind + SCSS 使用边界

> 制定时间：2026-05-24  
> 状态：**生效**

---

## 核心原则

> **Tailwind 做布局，SCSS 做主题**

---

## Tailwind 使用场景（优先选择）

Tailwind utility class 适用于快速、原子化的样式标注：

| 场景 | 示例 | 规则 |
| --- | --- | --- |
| **布局 & 间距** | `flex`, `grid`, `gap-4`, `p-6`, `mx-auto` | ✅ 首选 Tailwind |
| **尺寸** | `w-full`, `h-8`, `max-w-lg`, `min-h-screen` | ✅ 首选 Tailwind |
| **颜色工具类** | `text-gray-500`, `bg-white` | ✅ 用 Tailwind（引用 CSS 变量令牌） |
| **边框 & 圆角** | `border`, `rounded-lg`, `border-gray-200` | ✅ 首选 Tailwind |
| **排版** | `text-sm`, `font-medium`, `leading-6` | ✅ 首选 Tailwind |
| **响应式** | `sm:flex-col`, `md:grid-cols-2` | ✅ Tailwind 响应式前缀 |
| **状态变体** | `hover:bg-primary`, `disabled:opacity-50` | ✅ Tailwind 伪类变体 |
| **显示/隐藏** | `hidden`, `block`, `invisible` | ✅ 首选 Tailwind |

### ✅ 正确示例

```html
<!-- 布局由 Tailwind 负责 -->
<div class="flex items-center gap-4 p-4 rounded-lg border">
  <span class="text-sm font-medium text-gray-600">标签</span>
</div>
```

---

## SCSS 使用场景（专属领域）

SCSS 适用于复杂逻辑、动态主题、组件封装：

| 场景                  | 示例                                           | 规则             |
| --------------------- | ---------------------------------------------- | ---------------- |
| **复杂动画**          | `@keyframes`, 多步骤过渡                       | ✅ 必须 SCSS     |
| **主题变量**          | `--art-primary`, `$art-gray-*`                 | ✅ SCSS 变量定义 |
| **Element Plus 覆盖** | `--el-color-primary`, `.el-button` 深度覆盖    | ✅ SCSS          |
| **Mixin / Function**  | `@mixin flex-center`, `@function lighten-safe` | ✅ SCSS          |
| **条件样式块**        | 根据主题变量动态切换多属性                     | ✅ SCSS          |
| **`:deep()` 覆盖**    | 子组件样式穿透                                 | ✅ SCSS scoped   |
| **暗黑模式**          | `.dark .component { ... }`                     | ✅ SCSS          |
| **复杂选择器**        | `&:hover > .child + .sibling`                  | ✅ SCSS 嵌套     |

### ✅ 正确示例

```scss
// SCSS 负责主题动画
.theme-transition {
  transition:
    background-color 0.3s ease,
    color 0.2s ease;

  .dark & {
    background-color: var(--art-dark-bg);
  }

  @keyframes fadeIn {
    from {
      opacity: 0;
      transform: translateY(-4px);
    }
    to {
      opacity: 1;
      transform: translateY(0);
    }
  }
}
```

---

## 禁止的混用模式

### ❌ 不要用 SCSS 写 Tailwind 能做的布局

```scss
/* ❌ 错误：SCSS 写简单布局 */
.card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px;
}
```

```html
<!-- ✅ 正确：Tailwind 写布局 -->
<div class="flex items-center gap-4 p-4"></div>
```

### ❌ 不要用 Tailwind 重写主题色

```html
<!-- ❌ 错误：硬编码色值 -->
<div class="bg-[#3b82f6]"></div>

<!-- ✅ 正确：使用令牌变量 -->
<div class="bg-primary"></div>
<!-- 或 SCSS -->
<div class="art-primary-bg"></div>
```

### ❌ 不要在 `.vue` `<style scoped>` 中 `@apply` 大量 Tailwind

```scss
/* ❌ 避免：在 scoped style 中 @apply 简单工具类 */
.btn {
  @apply flex items-center px-4 py-2; /* 直接在模板用 class 更好 */
}
```

---

## 实际决策流程

```
需要写样式？
  ├── 是否是布局/间距/排版/颜色/尺寸？
  │     └── YES → 直接用 Tailwind class
  │
  ├── 是否是动画/主题切换/多步骤过渡？
  │     └── YES → 用 SCSS
  │
  ├── 是否需要覆盖 Element Plus 样式？
  │     └── YES → 用 SCSS（:deep() 或全局）
  │
  └── 是否需要条件/循环/mixin 等逻辑？
        └── YES → 用 SCSS
```

---

## tailwind.css 与 variables.scss 的关系

```
tailwind.css :root          ← 唯一真相来源（CSS 变量硬编码值）
    ↓
variables.scss $art-*       ← SCSS 变量桥接 CSS 变量（var(--art-*)）
    ↓
Tailwind @theme             ← 引用 CSS 变量（--color-primary: var(--art-primary)）
    ↓
el-light.scss / el-dark.scss ← Element Plus 令牌覆盖
```

**修改颜色时只改一个地方：`tailwind.css :root`**

---

## 快速参考

| 要做的事          | 用什么                               |
| ----------------- | ------------------------------------ |
| 组件间距、对齐    | Tailwind                             |
| 响应式断点        | Tailwind                             |
| 主题色/品牌色     | CSS 变量 + Tailwind token            |
| 进入/离开动画     | SCSS @keyframes                      |
| 暗黑模式          | SCSS `.dark` 选择器                  |
| Element Plus 定制 | SCSS `:deep()` 或 `el-light.scss`    |
| 复杂悬浮/激活状态 | Tailwind 变体（`hover:`, `active:`） |
