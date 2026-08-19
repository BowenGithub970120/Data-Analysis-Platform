# 路由懒加载与代码分割策略

> **适用版本**: v3.0.1  
> **最后更新**: 2026-07-29  
> **相关文件**: `vite.config.ts`、`src/router/modules/*.ts`、`src/router/core/component-loader.ts`、`src/router/routes/staticRoutes.ts`

---

## 1. 概述

本规范定义前端代码分割的完整策略，包括路由懒加载粒度、chunk 命名规范、Vite/Rollup 分包配置、资源预加载策略和 chunk 加载失败的降级方案。

代码分割的目标是在首屏加载速度与后续页面切换体验之间取得平衡：

- 首屏仅加载必要代码（entry chunk + vue-vendor + element-plus + 首页模块）
- 非首屏模块按路由懒加载
- 大型第三方库独立分包，利用浏览器缓存

---

## 2. 懒加载粒度标准

### 2.1 分层策略

```
Entry Chunk (main.ts + App.vue + router/index.ts)
├── vue-vendor       (vue + pinia + vue-router)
├── element-plus     (element-plus + icons)
├── dayjs            (dayjs)
│
├── [一级路由模块]  每个顶级菜单至少一个独立 chunk
│   ├── dashboard    (仪表盘)
│   ├── business-analysis (经营分析)
│   ├── market-analysis   (行情分析)
│   ├── quant-analysis    (量化分析)
│   ├── system            (系统管理)
│   ├── monitor           (监控管理)
│   ├── data-center       (数据中心)
│   └── article           (文章管理)
│
└── [大型第三方库]  独立分包，按需加载
    ├── echarts       (图表库)
    ├── monaco        (代码编辑器)
    ├── editor        (富文本编辑器 @wangeditor)
    ├── xlsx          (Excel 处理)
    └── jspdf         (PDF 生成)
```

### 2.2 一级路由：独立 chunk

每个顶级菜单模块必须使用独立 chunk。在 `src/router/modules/*.ts` 中通过 `component` 字符串路径定义（由 `ComponentLoader` 动态加载）：

```typescript
// src/router/modules/dashboard.ts
export const dashboardRoutes: AppRouteRecord = {
  name: 'Dashboard',
  path: '/dashboard',
  component: '/index/index', // → ComponentLoader → import('../../views/index/index.vue')
  children: [
    {
      path: 'console',
      name: 'Console',
      component: '/dashboard/console', // → ComponentLoader → import('../../views/dashboard/console/index.vue')
      meta: { title: 'menus.dashboard.console' }
    }
  ]
}
```

`ComponentLoader` 使用 `import.meta.glob('../../views/**/*.vue')` 注册所有视图组件，Vite 在构建时为每个 `import()` 生成独立 chunk。

### 2.3 二级路由：推荐独立 chunk

子页面使用 `ComponentLoader` 的 `load()` 方法，每个路径对应一个 `import()` 调用，Vite 自动为每个子页面生成独立 chunk。

```typescript
// 子页面自动获得独立 chunk，无需额外配置
{
  path: 'strategy',
  name: 'Strategy',
  component: '/quant-analysis/strategy/index',  // → 独立 chunk
}
```

### 2.4 共享组件：公共 chunk

跨模块复用的组件由 Rollup 自动提取到公共 chunk。Vite 的 `output.chunkFileNames` 配置确保公共 chunk 有清晰的命名：

```typescript
// vite.config.ts
chunkFileNames: 'assets/[name]-[hash].js',
entryFileNames: 'assets/[name]-[hash].js'
```

---

## 3. Chunk 命名规范

### 3.1 Vite 魔法注释

Vite 兼容 webpack 的 `/* webpackChunkName: "name" */` 魔法注释，用于自定义 chunk 名称：

```typescript
// ✅ 推荐：使用魔法注释自定义 chunk 名称
const DashboardConsole = () => import(
  /* webpackChunkName: "dashboard-console" */
  '@views/dashboard/console/index.vue'
)

// ✅ 也可用于静态路由中的懒加载组件
{
  path: '/auth/login',
  component: () => import(
    /* webpackChunkName: "auth-login" */
    '@views/auth/login/index.vue'
  )
}
```

### 3.2 命名规则

| chunk 类型 | 命名格式             | 示例                                           |
| ---------- | -------------------- | ---------------------------------------------- |
| 业务模块   | `{domain}-{page}`    | `quant-strategy`、`market-data`、`system-role` |
| 第三方库   | 库名（小写）         | `echarts`、`monaco`、`element-plus`            |
| 公共工具   | `common-{feature}`   | `common-utils`、`common-charts`                |
| Vendor     | `{framework}-vendor` | `vue-vendor`                                   |

### 3.3 实际效果

构建后的 chunk 文件名：

```
assets/vue-vendor-a1b2c3d4.js
assets/element-plus-e5f6g7h8.js
assets/dashboard-i9j0k1l2.js
assets/quant-strategy-m3n4o5p6.js
assets/echarts-q7r8s9t0.js
```

`[hash]` 部分由 Vite 基于内容自动生成，确保缓存失效的正确性。

---

## 4. manualChunks 配置策略

### 4.1 当前配置

基于 `vite.config.ts` 的实际配置：

```typescript
// vite.config.ts → build.rollupOptions.output.manualChunks
manualChunks(id) {
  if (id.includes('node_modules')) {
    // 大型第三方库 — 独立分包
    if (id.includes('echarts')) return 'echarts'
    if (id.includes('element-plus') || id.includes('@element-plus')) return 'element-plus'
    if (id.includes('monaco-editor') || id.includes('monaco-sql')) return 'monaco'
    if (id.includes('@wangeditor')) return 'editor'
    if (id.includes('xlsx') || id.includes('exceljs')) return 'xlsx'
    if (id.includes('jspdf')) return 'jspdf'

    // 框架核心 — 合并到 vue-vendor
    if (id.includes('vue') || id.includes('pinia') || id.includes('vue-router'))
      return 'vue-vendor'

    // 工具库
    if (id.includes('dayjs')) return 'dayjs'
  }
  // 业务代码由 Rollup 自动 code-split
}
```

### 4.2 分包原则

| 原则           | 说明                                                         |
| -------------- | ------------------------------------------------------------ |
| **大库独立**   | echarts（~1MB）、monaco-editor（~5MB）等大库必须独立分包     |
| **框架合并**   | vue + pinia + vue-router 合并为 `vue-vendor`，首屏一起加载   |
| **UI 库合并**  | element-plus + @element-plus/icons-vue 合并为 `element-plus` |
| **业务自动分** | 业务代码不手动分包，由 Rollup 基于 `import()` 自动分割       |
| **去重优先**   | 多 chunk 共享的模块由 Rollup 自动提取到公共 chunk            |

### 4.3 新增第三方库的决策流程

```
1. 评估库体积
   ├─ < 50KB gzip → 无需独立分包
   ├─ 50–200KB gzip → 考虑按使用场景分包
   └─ > 200KB gzip → 必须独立分包

2. 评估使用范围
   ├─ 全站使用 → 可合并到 vue-vendor
   ├─ 特定模块 → 独立分包
   └─ 极少数页面 → 独立分包 + 按需 prefetch

3. 在 manualChunks 中添加规则
4. 验证打包体积（npm run build → dist/stats.html）
```

### 4.4 分包反模式

```typescript
// ❌ 禁止：过细分包，增加 HTTP 请求数
if (id.includes('lodash')) return 'lodash'
if (id.includes('axios')) return 'axios'
if (id.includes('dayjs')) return 'dayjs'
if (id.includes('nprogress')) return 'nprogress'

// ❌ 禁止：将不相关的库合并
if (id.includes('lodash') || id.includes('moment') || id.includes('axios')) return 'random-bundle'

// ❌ 禁止：将业务代码手动分包（破坏 Rollup 自动分析）
if (id.includes('src/views/dashboard')) return 'dashboard'
```

---

## 5. Prefetch / Preload 策略

### 5.1 modulePreload 配置

```typescript
// vite.config.ts — 首屏不预加载重依赖
modulePreload: {
  polyfill: false,
  resolveDependencies: (_filename, deps) => {
    return deps.filter(
      (d: string) => !d.includes('monaco') && !d.includes('echarts')
    )
  }
}
```

**效果**：首屏入口 chunk 不会预加载 `monaco` 和 `echarts` 依赖，只有用户访问到量化分析或图表页面时才按需加载。

### 5.2 菜单 Hover 预加载

通过监听侧边栏菜单的 hover 事件，动态插入 `<link rel="prefetch">` 预加载子页面 chunk：

```typescript
// 推荐实现模式
function prefetchRouteChunk(routePath: string) {
  const link = document.createElement('link')
  link.rel = 'prefetch'
  link.as = 'script'
  link.href = `/assets/${routePath}-[hash].js` // 需配合 manifest 获取实际 hash
  document.head.appendChild(link)
}

// 在菜单 hover 时触发
function onMenuHover(menu: AppRouteRecord) {
  if (menu.children) {
    menu.children.forEach((child) => {
      if (child.component) {
        prefetchRouteChunk(child.component as string)
      }
    })
  }
}
```

### 5.3 关键路径预加载

对高频访问的页面，在 `index.html` 或入口文件中使用 `<link rel="prefetch">` 预加载：

```html
<!-- 首页 → 最常用模块预加载 -->
<link rel="prefetch" href="/assets/dashboard-[hash].js" as="script" />
<link rel="prefetch" href="/assets/quant-strategy-[hash].js" as="script" />
```

### 5.4 预加载优先级

| 优先级 | 策略 | 触发时机 | 适用场景 |
| --- | --- | --- | --- |
| **P0** | `<link rel="modulepreload">` | 页面加载时 | 入口 chunk 的直接依赖 |
| **P1** | `<link rel="prefetch">` | 首页空闲时（`requestIdleCallback`） | 高频访问模块 |
| **P2** | `<link rel="prefetch">` | 菜单 hover | 用户可能访问的子页面 |
| **P3** | 无预加载 | 用户点击时加载 | 低频访问模块 |

---

## 6. Chunk 加载失败降级

### 6.1 问题场景

用户长时间停留在页面后，部署了新版本，旧 chunk 的 hash 已失效：

```
GET /assets/quant-strategy-a1b2c3d4.js → 404 (旧版本已不存在)
→ ChunkLoadError: Loading chunk quant-strategy-a1b2c3d4 failed
```

### 6.2 router.onError 全局捕获

```typescript
// src/router/index.ts — 在 initRouter() 中注册
router.onError((error) => {
  const chunkFailedPattern = /Loading (CSS chunk|chunk) [\w-]+ failed/i

  if (chunkFailedPattern.test(error.message)) {
    // 方案 A：提示用户刷新
    ElMessageBox.confirm('检测到系统已更新，请刷新页面以加载最新版本。', '版本更新', {
      confirmButtonText: '立即刷新',
      cancelButtonText: '稍后',
      type: 'warning'
    }).then(() => {
      window.location.reload()
    })

    // 方案 B：自动重试（指数退避，最多 3 次）
    // 见 6.3 节
  }
})
```

### 6.3 自动重试机制

对于非用户交互触发的 chunk 加载失败（如后台预加载），可采用自动重试：

```typescript
// 指数退避重试工具
async function retryChunkLoad(chunkUrl: string, maxRetries = 3, baseDelay = 1000): Promise<void> {
  for (let attempt = 0; attempt < maxRetries; attempt++) {
    try {
      await import(/* @vite-ignore */ chunkUrl)
      return // 加载成功
    } catch (error) {
      if (attempt === maxRetries - 1) throw error
      const delay = baseDelay * Math.pow(2, attempt) // 1s, 2s, 4s
      await new Promise((resolve) => setTimeout(resolve, delay))
    }
  }
}
```

**重试参数**：

- 最大重试次数：3 次
- 退避策略：指数退避，初始 1 秒
- 最终失败：显示刷新提示对话框

### 6.4 降级流程

```
ChunkLoadError 触发
  │
  ├─ 第 1 次 → 等待 1s → 重试
  │     └─ 成功 → 正常加载
  │
  ├─ 第 2 次 → 等待 2s → 重试
  │     └─ 成功 → 正常加载
  │
  ├─ 第 3 次 → 等待 4s → 重试
  │     └─ 成功 → 正常加载
  │
  └─ 全部失败 → 弹窗提示用户刷新页面
        ├─ 用户点击"立即刷新" → window.location.reload()
        └─ 用户点击"稍后" → 关闭弹窗，停留在当前页面
```

---

## 7. 构建优化补充

### 7.1 依赖预构建

```typescript
// vite.config.ts
optimizeDeps: {
  entries: ['index.html', 'src/main.ts'],
  include: [
    'vue', 'vue-router', 'pinia',
    'element-plus/es', '@element-plus/icons-vue',
    'echarts/core', 'echarts/charts', 'echarts/components', 'echarts/renderers',
    'dayjs', 'nprogress', '@vueuse/core'
  ],
  exclude: ['monaco-editor', 'monaco-sql-languages']
}
```

**预构建作用**：将 CommonJS/UMD 模块转换为 ESM，减少浏览器请求数。

### 7.2 生产压缩

```typescript
// vite.config.ts
minify: 'terser',
terserOptions: {
  compress: {
    drop_console: false,
    pure_funcs: ['console.log', 'console.debug', 'console.info'],
    drop_debugger: true
  }
}
```

- `console.log/debug/info` 在生产环境移除
- `console.error/warn` 保留（用于错误上报和调试）

### 7.3 Gzip + Brotli 压缩

```typescript
// vite.config.ts — 双压缩
viteCompression({ algorithm: 'gzip', threshold: 10240 }) // >10KB 文件
viteCompression({ algorithm: 'brotliCompress', threshold: 10240 })
```

### 7.4 Bundle 可视化分析

```bash
npm run build
# 产物：dist/stats.html — 使用 rollup-plugin-visualizer 生成
# 打开 stats.html 查看各 chunk 体积占比
```

### 7.5 chunkSizeWarningLimit

```typescript
// vite.config.ts
chunkSizeWarningLimit: 500 // 500KB
```

超过 500KB 的 chunk 会在构建时发出警告，应评估是否需要进一步拆分。

---

## 8. ComponentLoader 与代码分割

### 8.1 动态加载机制

`ComponentLoader` 是路由懒加载的核心实现：

```typescript
// src/router/core/component-loader.ts
export class ComponentLoader {
  private modules: Record<string, () => Promise<any>>

  constructor() {
    // 注册所有 views 下的 .vue 文件为动态导入
    this.modules = import.meta.glob('../../views/**/*.vue')
  }

  load(componentPath: string): () => Promise<any> {
    const normalizedPath = this.normalizePath(componentPath)
    const fullPath = `../../views${normalizedPath}.vue`
    const fullPathWithIndex = `../../views${normalizedPath}/index.vue`

    const module = this.modules[fullPath] || this.modules[fullPathWithIndex]
    // ...错误处理
    return module
  }
}
```

`import.meta.glob` 在构建时将每个匹配的 `.vue` 文件转换为独立的 `import()` 调用，Vite 自动为每个文件生成独立 chunk。

### 8.2 路径安全

`ComponentLoader` 内置路径安全校验：

- 禁止空路径
- 禁止路径遍历（`../`）
- 禁止绝对路径
- 规范化路径分隔符和重复斜杠

---

## 9. 与相关规范的联动

- **前端架构约定**（`docs/guides/frontend-conventions.md`）：第 7 章前端构建优化
- **架构设计规范**（`docs/standards/architecture-design-standards.md`）：第 8.2 节前端性能规范
- **路由守卫规范**（`docs/guides/route-guards.md`）：动态路由注册依赖 ComponentLoader

---

## 10. 常见问题

### Q: 为什么不用 `manualChunks` 手动拆分业务代码？

A: Rollup 基于 `import()` 动态导入的自动 code-split 比手动拆分更智能，能正确分析模块依赖关系、提取公共代码。手动拆分业务代码容易导致：

- 公共模块重复打包到多个 chunk
- chunk 数量膨胀，增加 HTTP 请求数
- 新增页面时忘记更新分包规则

### Q: 如何判断一个第三方库是否需要独立分包？

A: 满足以下任一条件应独立分包：

1. gzip 后 > 200KB
2. 仅在少数页面使用（如 monaco 仅量化分析页面使用）
3. 有独立的更新周期（如编辑器库频繁更新）

### Q: ChunkLoadError 在生产环境常见吗？

A: 常见于以下场景：

- 用户长时间不刷新页面，期间有新版本部署
- CDN 缓存策略导致旧 chunk 被清除
- 网络波动导致部分 chunk 下载失败

建议在 `router.onError` 中统一处理并提示用户刷新。
