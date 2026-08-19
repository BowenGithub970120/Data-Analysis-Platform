# 菜单开发快速入门指南

> **适用版本**：v3.0.1+ **最后更新**：2026-07-26 **目标读者**：新加入项目的开发者（前端）

---

## 概述

本文档帮助你在 **5 分钟内** 完成一个全新菜单模块的端到端开发——从路由定义到页面可见。阅读完本文后，你将对菜单系统有整体认知，并能独立开发简单菜单。完整规范请参阅《[菜单开发标准规范](../engineering-assurance/system-design-menu-development-standard-2026-07-26.md)》。

---

## 5 分钟最小路径

假设你要新增一个「订单管理」模块，包含一个列表页和一个详情页。以下是完整步骤：

### 第 1 步：创建路由模块

```typescript
// src/router/modules/order.ts
import { type AppRouteRecord } from '@/types/router'

export const orderRoutes: AppRouteRecord = {
  path: '/order',
  name: 'Order',
  component: '/index/index', // 固定：所有顶级菜单用布局容器
  meta: {
    title: 'menus.order.title',
    icon: 'ri:shopping-cart-line',
    order: 3, // 占用空缺号段 3
    roles: ['R_SUPER', 'R_ADMIN']
  },
  children: [
    {
      path: 'list',
      name: 'OrderList',
      component: '/order/list/index',
      meta: {
        title: 'menus.order.list',
        icon: 'ri:file-list-3-line',
        order: 1,
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        authMark: 'order:list'
      }
    },
    {
      path: 'detail/:id',
      name: 'OrderDetail',
      component: '/order/detail/index',
      meta: {
        title: 'menus.order.detail',
        icon: 'ri:file-text-line',
        isHide: true, // 详情页不显示在菜单中
        keepAlive: false,
        roles: ['R_SUPER', 'R_ADMIN'],
        authMark: 'order:detail'
      }
    }
  ]
}
```

### 第 2 步：创建视图组件

```
src/views/order/
├── list/
│   └── index.vue          ← 列表页
└── detail/
    └── index.vue           ← 详情页
```

**列表页最小模板**：

```vue
<!-- src/views/order/list/index.vue -->
<template>
  <div class="glass-card" style="padding: 16px">
    <h1>订单列表</h1>
  </div>
</template>

<script setup lang="ts">
  // 后续在此接入 API
</script>
```

**详情页最小模板**：

```vue
<!-- src/views/order/detail/index.vue -->
<template>
  <div class="glass-card" style="padding: 16px">
    <h1>订单详情 — {{ $route.params.id }}</h1>
  </div>
</template>

<script setup lang="ts">
  // 后续在此接入 API
</script>
```

### 第 3 步：注册 i18n

在 `zh.json` 的 `menus` 对象中添加：

```jsonc
"order": {
  "title": "订单管理",
  "list": "订单列表",
  "detail": "订单详情"
}
```

在 `en.json` 的 `menus` 对象中添加：

```jsonc
"order": {
  "title": "Order Management",
  "list": "Order List",
  "detail": "Order Detail"
}
```

### 第 4 步：注册路由模块

```typescript
// src/router/modules/index.ts

import { orderRoutes } from './order' // ← 新增 import

export const routeModules: AppRouteRecord[] = [
  dashboardRoutes,
  businessAnalysisRoutes,
  orderRoutes, // ← 新增注册（order 3，放在空缺位）
  marketAnalysisRoutes,
  quantAnalysisRoutes,
  systemRoutes,
  monitorRoutes,
  dataCenterRoutes,
  articleRoutes
]
```

### 第 5 步：验证

```bash
pnpm dev
```

打开浏览器，确认：

1. **侧边栏出现「订单管理」菜单**（在经营分析下方，市场分析上方）
2. **展开菜单，看到「订单列表」子菜单**
3. **点击「订单列表」，页面正常渲染**（显示 `<h1>订单列表</h1>`）
4. **「订单详情」不在菜单中出现**（因为设置了 `isHide: true`）
5. **直接访问 `/order/detail/123`**，页面正常渲染

---

## 菜单数据流

理解数据如何从路由定义流向侧边栏，有助于快速排错：

```
路由定义 (src/router/modules/*.ts)
    │
    │  1. routeModules 数组收集所有路由模块
    ▼
MenuProcessor (菜单处理层)
    │
    │  2. sortByOrder() — 按 meta.order 升序排列
    │  3. filterByRoles() — 按当前用户角色过滤
    │  4. filterHidden()  — 过滤 isHide: true 的菜单项
    │  5. buildMenuTree() — 构建父子菜单树结构
    ▼
菜单 Store (Pinia Store)
    │
    │  6. 存储处理后的菜单数据
    │  7. 响应式更新触发组件重新渲染
    ▼
侧边栏组件 (Sidebar/Menu)
    │
    │  8. 递归渲染菜单树
    │  9. 通过 i18n 翻译 meta.title
    │  10. 渲染 Remix Icon
    ▼
用户可见的侧边栏菜单
```

**关键节点说明**：

| 节点                            | 如果出问题...                    |
| ------------------------------- | -------------------------------- |
| 路由定义 → `routeModules`       | 菜单不出现（忘记注册）           |
| `MenuProcessor.sortByOrder()`   | 菜单位置异常（order 缺失或重复） |
| `MenuProcessor.filterByRoles()` | 菜单不可见（roles 不匹配）       |
| `MenuProcessor.filterHidden()`  | 不该出现的菜单出现了             |
| i18n 翻译                       | 显示原始 key 字符串              |
| 侧边栏渲染                      | 图标不显示 / 样式异常            |

---

## 常见第一个坑

### 坑 1：忘记在 `index.ts` 注册路由模块

**现象**：路由文件写好了，但菜单不出现。

**原因**：只创建了 `src/router/modules/order.ts`，但未在 `src/router/modules/index.ts` 的 `routeModules` 数组中注册。

**解决**：在 `index.ts` 中添加 `import` 并将模块加入 `routeModules` 数组。

---

### 坑 2：组件路径不匹配 views 目录

**现象**：点击菜单后页面白屏，控制台报 `Failed to resolve component`。

**原因**：路由中 `component` 字符串路径与 `src/views/` 下的实际目录结构不一致。

**常见错误**：

```typescript
// ❌ 大小写错误
component: '/Order/List/index'

// ❌ 缺少 /index 后缀（如果目录下是 index.vue）
component: '/order/list'

// ✅ 正确：全小写，路径匹配 src/views/order/list/index.vue
component: '/order/list/index'
```

---

### 坑 3：忘记设置 keepAlive

**现象**：列表页每次切换标签页都重新加载，滚动位置丢失。

**原因**：路由 meta 中未显式设置 `keepAlive`。

**解决**：

```typescript
meta: {
  keepAlive: true,    // 列表页必须显式设置
  // ...
}
```

> **规则**：列表页 `keepAlive: true`，详情页/编辑页 `keepAlive: false`。所有路由都必须显式设置，不可省略。

---

### 坑 4：i18n key 未定义

**现象**：菜单显示 `menus.order.list` 这样的原始 key 字符串，而非翻译后的中文。

**原因**：在路由中使用了 i18n key，但未在 `zh.json` 和 `en.json` 中定义对应翻译。

**解决**：确保 `zh.json` 和 `en.json` 的 `menus` 对象中都包含了对应的翻译条目。**两个文件必须同时更新**，否则切换语言时会显示原始 key。

---

### 坑 5：order 未设置

**现象**：菜单出现在侧边栏最末尾，排序混乱。

**原因**：路由 meta 中未设置 `order` 属性。`MenuProcessor.sortByOrder()` 将所有无 `order` 的路由排到末尾，且无 `order` 的路由之间顺序不确定。

**解决**：所有路由（顶级和子路由）都必须显式设置 `order`。

---

## 下一步

掌握基础后，请阅读完整规范文档以了解：

- 📖 **[菜单开发标准规范](../engineering-assurance/system-design-menu-development-standard-2026-07-26.md)** — 完整 meta 属性清单、order 编号策略、权限集成规则、API 前缀规则、检查清单、反模式大全
- 🔧 **[菜单故障排查 Runbook](./menu-troubleshooting.md)** — 遇到白屏/404/权限拒绝时如何排错
- 📝 **[菜单变更记录规范](./menu-changelog.md)** — 每次菜单变更的记录格式
- ♻️ **[菜单废弃/下线流程规范](./menu-deprecation.md)** — 如何安全地废弃旧菜单
