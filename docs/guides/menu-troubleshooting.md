# 菜单故障排查 Runbook

> **适用版本**：v3.0.1+ **最后更新**：2026-07-26 **目标读者**：前端开发者、QA、技术支持

---

## 概述

本文档是菜单相关故障的排查手册。当遇到菜单不显示、页面白屏、权限拒绝等问题时，按本文的决策树逐项排查。

---

## 何时使用此 Runbook

- 新增菜单后侧边栏不显示
- 点击菜单后页面白屏
- 菜单显示但点击后 404
- 用户反馈看不到某个菜单（权限问题）
- 菜单位置/排序异常

---

## 前置条件

- 本地开发环境可运行 `pnpm dev`
- 已安装 Vue DevTools 浏览器扩展
- 了解项目路由模块结构（`src/router/modules/`）

---

## 故障排查决策树

### 决策树 A：白屏排查

点击菜单后页面白屏，按以下流程逐项排查：

```
点击菜单 → 页面白屏
│
├─ 第 1 步：打开浏览器 Console 面板
│  │
│  ├─ 有红色报错？ ────→ 根据报错信息定位组件代码
│  │   ├─ "Failed to resolve component" → 组件路径不匹配（见 §A.1）
│  │   ├─ "Cannot read properties of undefined" → 组件内部逻辑错误
│  │   └─ 其他错误 → 修复对应代码
│  │
│  └─ 无报错？
│     │
│     ├─ 第 2 步：打开 Network 面板
│     │  │
│     │  ├─ chunk 加载 404？ ────→ 清除浏览器缓存 + 硬刷新（Ctrl+Shift+R）
│     │  │   原因：chunk 版本不匹配（上次构建的 chunk 已被新版本替换）
│     │  │   解决：清除 Service Worker 缓存 → Application → Clear storage
│     │  │
│     │  └─ chunk 正常加载？
│     │     │
│     │     ├─ 第 3 步：检查路由守卫
│     │     │  │
│     │     │  ├─ token 过期？ → 重新登录
│     │     │  ├─ 权限不足被拦截？ → 检查用户角色和路由 roles 配置
│     │     │  └─ 其他守卫逻辑 → 在路由守卫代码中加断点调试
│     │     │
│     │     └─ 第 4 步：检查 Vue DevTools 组件树
│     │        │
│     │        ├─ 目标组件是否挂载？ ── 否 → 检查路由 component 配置
│     │        ├─ 组件渲染了但内容为空？ → 检查组件内部数据加载逻辑
│     │        └─ 组件报错但未在 Console 显示？ → 检查 Vue errorHandler
│     │
│     └─ 以上都正常但仍白屏？
│        → @前端同事 或 @架构师，附上 Console/Network/Vue DevTools 截图
```

#### A.1 组件路径排查

```bash
# 在项目根目录执行，验证组件文件是否存在
# 假设路由 component 为 '/order/list/index'
ls src/views/order/list/index.vue
```

常见路径问题：

| 路由 component      | 期望文件                         | 常见错误                     |
| ------------------- | -------------------------------- | ---------------------------- |
| `/order/list/index` | `src/views/order/list/index.vue` | 文件不存在 / 大小写不一致    |
| `/order/List/index` | `src/views/order/List/index.vue` | 大小写敏感（Linux 构建环境） |
| `/order/list`       | `src/views/order/list.vue`       | 缺少 `/index` 后缀           |

---

### 决策树 B：404 排查

点击菜单后出现 404 页面，按以下流程排查：

```
点击菜单 → 404 页面
│
├─ 第 1 步：路由是否在 routeModules 中注册？
│  │
│  │  检查文件：src/router/modules/index.ts
│  │  grep "yourModuleRoutes" src/router/modules/index.ts
│  │
│  ├─ 未找到？ → 在 index.ts 中添加 import 和注册
│  │
│  └─ 已注册？
│     │
│     ├─ 第 2 步：component 路径是否存在？
│     │  │
│     │  │  路由中 component 字符串路径必须匹配 src/views/ 下的目录结构
│     │  │  验证：ls src/views/<component-path>.vue 或 ls src/views/<component-path>/index.vue
│     │  │
│     │  ├─ 文件不存在？ → 创建对应视图组件
│     │  └─ 文件存在？ → 继续
│     │
│     ├─ 第 3 步：动态路由是否生成？
│     │  │
│     │  │  如果项目使用后端返回的动态路由：
│     │  │  - 检查后端菜单接口返回数据是否包含该路由
│     │  │  - 检查后端菜单数据中的路径是否与前端路由 path 一致
│     │  │  - 检查后端菜单的权限配置
│     │  │
│     │  └─ 动态路由缺失？ → @后端同事，确认菜单接口数据
│     │
│     └─ 第 4 步：路由 name 是否冲突？
│        │
│        检查是否有重复的 route name（Vue Router 会静默覆盖同名路由）
│        grep -r "name: 'YourModuleList'" src/router/modules/
│        │
│        └─ 发现重复？ → 修改其中一个 name 为唯一值
```

---

### 决策树 C：权限拒绝排查

用户反馈看不到某个菜单，但其他用户可以看到：

```
用户反馈：看不到某个菜单
│
├─ 第 1 步：确认路由 roles 配置
│  │
│  │  检查路由文件中的 meta.roles：
│  │  - roles: ['R_SUPER', 'R_ADMIN'] → 仅超管和管理员可见
│  │  - roles: ['R_SUPER', 'R_ADMIN', 'R_USER'] → 所有角色可见
│  │  - 未设置 roles → 所有角色可见
│  │
│  ├─ 用户角色不在 roles 列表中？ → 确认是否需要对用户角色开放
│  │   ├─ 是 → 修改 roles 添加该角色，更新 menu-changelog
│  │   └─ 否 → 告知用户该菜单仅限特定角色
│  │
│  └─ 用户角色在列表中？
│     │
│     ├─ 第 2 步：确认 authMark 权限
│     │  │
│     │  │  检查路由中的 meta.authMark：
│     │  │  - authMark 对应后端权限表中的一个权限码
│     │  │  - 用户角色需要被分配该权限码
│     │  │
│     │  ├─ 用户角色未分配该 authMark？ → @后端同事，确认权限分配
│     │  └─ 权限已分配？ → 继续
│     │
│     ├─ 第 3 步：检查 Token 状态
│     │  │
│     │  │  打开浏览器 DevTools → Application → Storage → Local Storage / Cookies
│     │  │  检查 token 是否存在、是否过期
│     │  │
│     │  ├─ token 过期？ → 重新登录
│     │  └─ token 有效？ → 继续
│     │
│     └─ 第 4 步：检查 isHide 配置
│        │
│        路由 meta.isHide: true 会导致菜单在侧边栏中不显示（但可通过 URL 直接访问）
│        │
│        └─ isHide: true？ → 如果该菜单确实需要显示，将 isHide 改为 false
```

---

## 调试工具清单

| 工具 | 用途 | 关键操作 |
| --- | --- | --- |
| **Vue DevTools — 路由面板** | 查看当前注册的所有路由 | 切换到 Routes 标签，确认目标路由是否存在、参数是否正确 |
| **Vue DevTools — 组件树** | 检查组件是否正确挂载 | 切换到 Components 标签，查找目标组件，检查 props/data |
| **浏览器 DevTools — Console** | 查看 JS 运行时错误 | 关注红色报错，特别是组件解析和权限相关错误 |
| **浏览器 DevTools — Network** | 检查 chunk 加载和 API 调用 | 过滤 `chunk` 关键字查看 chunk 加载状态，查看菜单/权限 API 返回 |
| **浏览器 DevTools — Application** | 检查缓存和存储 | Clear storage → 清除缓存和 Service Worker |
| **浏览器 DevTools — Storage** | 检查 token 和用户信息 | Local Storage / Cookies 中查看 token、userInfo、roles |
| **`window.__MENU_STORE__`** | 调试菜单 Store 状态 | 在 Console 中输入 `window.__MENU_STORE__` 查看菜单数据（如果项目暴露了此调试入口） |
| **Vite 终端输出** | 检查构建和热更新 | 关注 `[vite]` 前缀的报错和警告 |

### 调试入口说明

如果项目暴露了 `window.__MENU_STORE__`，可在浏览器 Console 中使用：

```javascript
// 查看当前菜单树
window.__MENU_STORE__

// 查看所有已注册路由
window.__MENU_STORE__?.menuList

// 查看当前用户角色
window.__MENU_STORE__?.roles
```

> 如果项目未暴露此调试入口，可建议架构师添加（参考 [菜单开发标准规范](../engineering-assurance/system-design-menu-development-standard-2026-07-26.md)）。

---

## 升级路径

当自行排查无法解决时，按以下顺序升级：

| 情况 | 升级对象 | 需提供的信息 |
| --- | --- | --- |
| 路由/组件/前端逻辑问题 | **@前端同事** | 路由文件路径、Console 报错截图、Vue DevTools 路由面板截图 |
| 权限码/角色/Token 问题 | **@后端同事** | 用户 ID、目标 authMark、期望角色、后端权限接口返回 |
| 架构/设计问题（如不确定 order 分配、模块归属） | **@架构师** | 模块功能描述、期望的菜单位置、相关业务背景 |
| 紧急线上故障（菜单大面积不可用） | **@前端同事 + @架构师** | 发生时间、影响范围、是否有最近部署 |

### 升级前检查清单

升级前请确认已收集以下信息：

- [ ] 问题现象：白屏 / 404 / 权限拒绝 / 排序异常 / 其他
- [ ] 用户角色和权限信息
- [ ] Console 面板完整截图（含所有报错）
- [ ] Network 面板截图（过滤 XHR/Fetch）
- [ ] Vue DevTools 路由面板截图
- [ ] 最近是否有菜单相关变更？（查 `docs/changelog/menu-changelog.md`）
- [ ] 问题是否在清除缓存后仍然存在？
- [ ] 问题是否在无痕模式下仍然存在？
