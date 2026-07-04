# 前端性能优化与架构评审报告

> 评审时间: 2026-07-04 | 版本: v3.0.1 | 技术栈: Vue 3.5 + Vite 7 + Element Plus 2.11 + Pinia 3

---

## 一、构建产物总览

| 指标             | 数值                          | 评价                   |
| ---------------- | ----------------------------- | ---------------------- |
| JS 总量 (未压缩) | 19.9 MB                       | 偏大                   |
| JS 总量 (gzip)   | 4.9 MB                        | 可接受                 |
| JS 总量 (brotli) | ~4.0 MB                       | 良好                   |
| CSS 总量         | 2.1 MB                        | 偏大                   |
| dist 总体积      | 52 MB                         | 含 .gz/.br/icons/stats |
| 源码文件         | 1,009 个 (.vue 394 + .ts 615) | 大型项目               |
| 源码总行数       | 241,043 行                    | 大型项目               |

### Top 12 JS Chunk 体积分布

| Chunk               | 原始大小     | Gzip       | Brotli     | 备注                   |
| ------------------- | ------------ | ---------- | ---------- | ---------------------- |
| ts.worker           | 4,560 KB     | 1,014 KB   | 727 KB     | Monaco TS 语言 worker  |
| monaco              | 3,017 KB     | 741 KB     | 562 KB     | Monaco 编辑器核心      |
| pgsql.worker        | 1,958 KB     | 335 KB     | 218 KB     | Monaco PG 语言 worker  |
| **app (index)**     | **1,415 KB** | **436 KB** | **343 KB** | **主应用 chunk，过大** |
| echarts             | 1,089 KB     | 354 KB     | 286 KB     | 图表库                 |
| css.worker          | 855 KB       | 183 KB     | 136 KB     | Monaco CSS worker      |
| editor (wangeditor) | 792 KB       | 266 KB     | 174 KB     | 富文本编辑器           |
| element-plus        | 735 KB       | 227 KB     | 185 KB     | UI 组件库              |
| html.worker         | 551 KB       | 139 KB     | 111 KB     | Monaco HTML worker     |
| vue-vendor          | 474 KB       | -          | -          | Vue + Pinia + Router   |
| xlsx                | 408 KB       | -          | -          | Excel 导出             |
| jspdf               | 378 KB       | -          | -          | PDF 导出               |

### CSS 体积分布

| CSS Chunk        | 大小    | 备注               |
| ---------------- | ------- | ------------------ |
| element-plus     | 452 KB  | UI 组件库全量样式  |
| index (全局)     | 265 KB  | 应用全局样式       |
| index (页面级)   | 98 KB   | 页面样式           |
| monaco           | 76 KB   | 编辑器样式         |
| 其他 200+ 小文件 | ~1.2 MB | 各组件 scoped 样式 |

---

## 二、已做的优化 (做得好的地方)

### 构建配置 ✅

1. **Vendor 分包**: `manualChunks` 正确拆分 echarts/element-plus/monaco/xlsx/jspdf/vue-vendor
2. **modulePreload 过滤**: monaco/echarts 不预加载，避免首屏负担
3. **Terser 压缩**: `drop_console` + `drop_debugger` 生产环境移除
4. **双压缩**: gzip + brotli 同时生成
5. **sourcemap: false**: 生产环境不输出 sourcemap
6. **optimizeDeps 精确**: entries 限定为 `index.html` + `src/main.ts`，排除 monaco

### 代码层面 ✅

7. **路由全懒加载**: `import.meta.glob` + 动态 `component: () => import(...)`
8. **ECharts 按需导入**: 从 `echarts/core` 导入，只注册用到的图表/组件
9. **xlsx/jspdf/html2canvas 动态导入**: 仅在需要时 `await import()`
10. **图标优化**: Remix Icons 从 1MB 优化到 51KB; Solar 图标 (6.3MB) 移至 public/ 按需加载
11. **shallowRef**: 22 处使用，避免大对象的深度响应式追踪
12. **defineAsyncComponent**: 47 处使用异步组件
13. **KeepAlive**: 13 处使用
14. **无 deep: true watcher**: 0 个深度 watcher
15. **SCSS @use 模块化**: 避免 `@import` 全局污染

### 架构层面 ✅

16. **三层 composable 分层**: `hooks/` (通用) → `composables/` (业务) → `views/*/composables/` (页面)
17. **路由守卫优化**: 快速路径跳过 session 网络校验，仅本地状态异常时才调 getSession
18. **HMR watch 排除**: 排除 backend/database/logs 等非前端目录
19. **Server warmup**: 预热 main.ts/App.vue/router/store

---

## 三、发现的问题 (按优先级)

### P0 — 关键性能问题

#### 1. 主应用 chunk 过大 (1,415 KB / 436 KB gzip)

**现状**: `index-BkE_WdaB.js` 包含所有非懒加载的应用代码，是每个用户首屏必须下载的 chunk。

**根因分析**:

- `main.ts` → `initStore` → `initRouter` → `setupGlobDirectives` 链路中的静态导入
- `router/guards/beforeEach.ts` 有 22 个静态导入，包括 `RouteRegistry`、`MenuProcessor`、`IframeRouteManager`、`RoutePermissionValidator`、`TreeUtils` 等重模块
- `App.vue` 静态导入 `useUserStore`、`onlineUserTracker`、`getSession`、`useMenuBadge` 等
- `services/auth/index.ts` barrel export 拉入 `LoginService`、`RegisterService`、`LoginLogger`、`IPWhitelistService`、`UserInfoService`、`OnlineUserTracker` 全部 6 个服务

**建议**:

- 将 `beforeEach.ts` 中的重模块改为懒加载 (动态 import 在 `handleDynamicRoutes` 内部)
- `App.vue` 中的 `onlineUserTracker` 和 `useMenuBadge` 改为 `onMounted` 内动态 import
- `services/auth/index.ts` barrel export 拆分，`App.vue` 直接导入 `onlineUserTracker` 所在文件

**预期收益**: 主 chunk 从 1,415 KB 降至 ~800-900 KB

#### 2. `import * as echarts from 'echarts'` 破坏 tree-shaking (2 处)

**现状**:

- `src/views/quant-analysis/market-regime/composables/useRegimeRadar.ts:12`
- `src/views/quant-analysis/monitor/composables/useMonitorRealtime.ts:2`

这两处直接 `import * as echarts from 'echarts'`（完整包），而非从 `@/plugins/echarts`（按需注册后的实例）导入。这会导致 Rollup 无法 tree-shake，把整个 echarts 包拉入对应 chunk。

**建议**: 改为 `import { echarts } from '@/plugins/echarts'`

**预期收益**: 对应页面 chunk 减少 ~500 KB

#### 3. `optimizeDeps.include` 包含不需要预构建的依赖

**现状**:

- `xgplayer`: 仅 1 个文件使用 (art-video-player)，不需要首屏预构建
- `xlsx`: 全部为动态 `import()`，不需要预构建
- `file-saver`: 仅 5 个文件使用，且多在动态 import 场景
- `vue-img-cutter`: 仅 2 个文件使用

**建议**: 从 `optimizeDeps.include` 移除 `xgplayer`、`xlsx`、`file-saver`、`vue-img-cutter`

**预期收益**: 开发模式首次启动更快，生产构建无影响

---

### P1 — 架构问题

#### 4. 79 个组件超过 500 行 (最大 1,600 行)

**Top 10 巨石组件**:

| 行数  | 文件                                                                        |
| ----- | --------------------------------------------------------------------------- |
| 1,600 | `views/quant-analysis/live-trading/index.vue`                               |
| 1,462 | `views/system/llm-settings/index.vue`                                       |
| 1,443 | `components/core/layouts/art-chat-window/index.vue`                         |
| 1,159 | `views/quant-analysis/workflow/index.vue`                                   |
| 1,143 | `views/quant-analysis/monitor/index.vue`                                    |
| 1,072 | `components/quant-analysis/tearsheet/QuantTearSheetPanel.vue`               |
| 1,068 | `views/market-analysis/macro-analysis/components/BeefImportKlineChart.vue`  |
| 1,064 | `views/market-analysis/macro-analysis/components/BeefSetArbitrageChart.vue` |
| 1,046 | `views/system/menu/index.vue`                                               |
| 1,024 | `components/quant-analysis/RiskMetricsPanel.vue`                            |

**建议**: 已有《巨石组件拆分评审》文档，按既定路线图执行 (3 阶段 / 22 人天)

#### 5. Barrel export (barrel file) 拖慢开发模式

**现状**:

- `src/utils/index.ts`: `export * from './storage'` 等 13 个通配 re-export，8 个文件消费
- `src/hooks/index.ts`: 20+ 个具名 re-export，69 个文件消费
- `src/services/auth/index.ts`: 6 个服务类 re-export

**影响**: 开发模式下每次修改 barrel 依赖的任何模块，Vite 需要重新解析整个 barrel 及其传递依赖。69 个文件通过 `@/hooks` barrel 导入，意味着任何 hook 文件变更都触发大面积 HMR 重新计算。

**建议**:

- 生产构建影响较小 (Rollup tree-shake 有效)
- 开发体验: 考虑在 barrel 中使用 `export { x } from './path'` 具名导出替代 `export *`，或直接在消费文件中导入具体路径

#### 6. Element Plus CSS 全量引入 (452 KB)

**现状**: `vite.config.ts` 中 `ElementPlus({ useSource: true })` + `unplugin-vue-components` 的 `ElementPlusResolver()` 会导致 Element Plus 的全量 CSS 被打包。虽然 JS 层面按需导入，但 CSS 仍然是全量的。

**建议**:

- 方案 A: 配置 `ElementPlusResolver({ importStyle: 'sass' })` 实现样式按需
- 方案 B: 保持现状，452 KB gzip 后约 60 KB，可接受

#### 7. 三套图标系统共存

**现状**:

- `@element-plus/icons-vue`: Element Plus 组件内部使用
- `remixicon`: 全局 CSS 字体图标 (首屏加载 25 KB)
- `@iconify/vue` + `@iconify-json/ri` + `@iconify-json/solar`: SVG 图标系统
- `lucide-vue-next`: 另一套 SVG 图标 (4 个文件使用)

**影响**: 4 套图标系统增加了包体积和维护复杂度。lucide-vue-next 仅 4 个文件使用，可移除。

**建议**: 移除 `lucide-vue-next`，统一用 Remix Icons + Iconify

---

### P2 — 次要问题

#### 8. `touchstart` 监听器 passive: false

**文件**: `src/main.ts:15-18`

```ts
document.addEventListener('touchstart', function () {}, { passive: false })
```

空函数 + `passive: false` 会阻止移动端滚动优化。改为 `passive: true` 或直接删除。

#### 9. `@ts-nocheck` 在路由守卫

**文件**: `src/router/guards/beforeEach.ts:1` 全局禁用类型检查，22 个导入中可能隐藏类型错误。

#### 10. `crypto-js` 静态导入

**文件**: `src/components/core/layouts/art-screen-lock/index.vue:114` 屏幕锁定功能极少使用，`crypto-js` 应改为动态 import。

#### 11. `@types/dompurify` 在 dependencies 中

**文件**: `package.json:84` 类型声明包应在 devDependencies 中。

#### 12. CSS 碎片化

**现状**: dist 中有 200+ 个 CSS 文件，其中 150+ 个小于 5 KB。 **影响**: 虽然按需加载是正确的，但大量微小 CSS 文件增加 HTTP 请求开销 (HTTP/2 下影响较小)。 **建议**: 可接受现状，Vite 已自动处理 CSS code splitting。

#### 13. `pinia-plugin-persistedstate` 全局持久化

**现状**: 所有 store 默认持久化到 localStorage。部分 store (如 `quant-event-bus`) 不应持久化。 **建议**: 在不需要持久化的 store 中显式设置 `persist: false`。

---

## 四、优化方案优先级矩阵

| 优先级   | 问题                      | 预期收益     | 工作量  | 风险 |
| -------- | ------------------------- | ------------ | ------- | ---- |
| **P0-1** | echarts 全量导入修复      | -500 KB/页面 | 0.5h    | 低   |
| **P0-2** | 主 chunk 瘦身             | -500 KB/首屏 | 4h      | 中   |
| **P0-3** | optimizeDeps 清理         | 开发启动快   | 0.5h    | 无   |
| **P1-1** | 巨石组件拆分              | 可维护性     | 22 人天 | 中   |
| **P1-2** | Barrel export 优化        | 开发体验     | 2h      | 低   |
| **P1-3** | 移除 lucide-vue-next      | -50 KB       | 1h      | 低   |
| **P2-1** | touchstart passive        | 移动端性能   | 5min    | 无   |
| **P2-2** | crypto-js 动态 import     | -150 KB/首屏 | 15min   | 低   |
| **P2-3** | @types/dompurify 移到 dev | 规范         | 1min    | 无   |

---

## 五、架构评分

| 维度       | 评分 | 说明                                                               |
| ---------- | ---- | ------------------------------------------------------------------ |
| 构建配置   | A    | Vite 配置专业，vendor 分包/压缩/preload 控制完善                   |
| 路由懒加载 | A    | 全部动态导入，import.meta.glob 自动发现                            |
| 状态管理   | B+   | 36 个 store 清晰分层，但持久化策略粗放                             |
| 组件架构   | B    | 79 个 >500 行组件，已识别但未拆分完成                              |
| 样式架构   | A-   | SCSS @use 模块化 + Tailwind 分工明确                               |
| API 层     | B+   | 分域清晰，但 barrel export 较多                                    |
| 类型安全   | B    | tsconfig strict:true，但 beforeEach.ts 有 @ts-nocheck              |
| 性能优化   | B+   | shallowRef/defineAsyncComponent/KeepAlive 有用，但缺 v-memo/v-once |
| 依赖管理   | B    | 存在冗余依赖 (lucide + 3 套图标)，@types 在 dependencies           |
| 可测试性   | B+   | 1095 个 vitest 用例，覆盖率 10.25% 偏低                            |

**综合评分: B+** — 构建配置和基础架构扎实，但主 chunk 体积和巨石组件是主要短板。
