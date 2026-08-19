# ART 量化分析系统 — 前端架构约定

> **版本**: 2.1.0 **日期**: 2026-05-18 **适用范围**: 前端 Vue 3 + TypeScript 代码库

---

## 1. Pinia Store 模式

### 1.1 storeToRefs 安全封装（关键修复）

Pinia 3 中 `storeToRefs` 在 state 包含 `null`/`undefined` 值时可能崩溃。项目在 `src/store/index.ts` 中提供了安全封装版本：

```typescript
// ❌ 禁止：直接从 pinia 导入 storeToRefs
import { storeToRefs } from 'pinia'

// ✅ 正确：从 @/store 导入安全版本
import { storeToRefs } from '@/store'
```

**原因**：AutoImport 配置已排除 Pinia 的 `storeToRefs`，替换为 `@/store` 的安全版本：

```typescript
// vite.config.ts → AutoImport 配置
{
  pinia: ['defineStore', 'createPinia', 'acceptHMRUpdate', 'getActivePinia', 'setActivePinia'],
  '@/store': ['storeToRefs']  // 安全版 storeToRefs
}
```

**安全封装实现**：

```typescript
// src/store/index.ts
export function storeToRefs<T extends object>(store: T): Partial<Record<keyof T, Ref>> {
  const refs = piniaStoreToRefs(store as any) as Record<string, Ref | undefined>
  const result: Partial<Record<keyof T, Ref>> = {}
  for (const key of Object.keys(refs)) {
    const val = refs[key]
    // 跳过 null/undefined，防止 Pinia 3 内部处理报错
    if (val !== null && val !== undefined) {
      ;(result as Record<string, Ref>)[key] = val as Ref
    }
  }
  return result
}
```

### 1.2 Composition API 风格

所有 Store 使用 **Composition API**（`setup` 函数风格），禁止 Options API：

```typescript
// ✅ 正确：Composition API
export const useMyStore = defineStore('myStore', () => {
  const data = ref<Item[]>([])
  const loading = ref(false)

  async function fetchData() {
    loading.value = true
    try {
      data.value = await api.getData()
    } finally {
      loading.value = false
    }
  }

  return { data, loading, fetchData }
})

// ❌ 禁止：Options API
export const useMyStore = defineStore('myStore', {
  state: () => ({ data: [] }),
  actions: { fetchData() {} },
  getters: {}
})
```

### 1.3 Store Facade 模式（复杂模块）

当 Store 逻辑复杂（> 500 行）时，采用 **Facade 模式** 拆分：

```
quant-analysis.ts    →  Facade Store（聚合 5 个子 store）
├── quant-datasource.ts  →  数据源 / 资产类型 / xtquant
├── quant-strategy.ts    →  策略 CRUD / 生命周期 / 版本
├── quant-backtest.ts    →  回测历史 / 任务 / 导出
├── quant-factor.ts      →  因子库 / 收藏 / 置顶
└── quant-shared.ts      →  共享参数 / 评估数据
```

**Facade Store 对外保持完全兼容的 API**，内部委托给子 Store。

### 1.4 持久化配置

使用 `pinia-plugin-persistedstate` v4 + `StorageKeyManager` 版本化存储键：

```typescript
// 存储键格式：sys-v{version}-{storeId}
// 自动迁移旧版本数据
store.use(
  createPersistedState({
    key: (storeId: string) => storageKeyManager.getStorageKey(storeId),
    storage: localStorage,
    serializer: { serialize: JSON.stringify, deserialize: JSON.parse }
  })
)
```

### 1.5 Thin Wrapper 模式

部分 Store 使用 **thin wrapper** 模式，实际逻辑在 `composables/` 中：

```
store/modules/setting.ts     →  thin wrapper
composables/useSettingLogic.ts  →  实际逻辑

store/modules/user.ts        →  thin wrapper
composables/useUserLogic.ts    →  实际逻辑

store/modules/worktab.ts     →  thin wrapper
composables/useWorktabLogic.ts  →  实际逻辑
```

---

## 2. 组件设计模式

### 2.1 KeepAlive + onActivated

量化分析等复杂页面使用 `KeepAlive` 缓存，需在 `onActivated` 中处理数据刷新：

```vue
<script setup lang="ts">
  import { onActivated, onMounted } from 'vue'

  onMounted(() => {
    // 首次加载
    loadData()
  })

  onActivated(() => {
    // 从缓存恢复时刷新（如策略列表可能已变更）
    refreshIfStale()
  })
</script>
```

### 2.2 组件目录结构

```
src/components/
├── business/          # 业务组件（评论、设置面板）
├── common/            # 通用组件
├── core/              # 核心组件库
│   ├── banners/       # 横幅
│   ├── base/          # 基础组件
│   ├── cards/         # 卡片
│   ├── charts/        # 图表
│   ├── data/          # 数据展示
│   ├── dict/          # 字典组件
│   ├── feedback/      # 反馈组件
│   ├── forms/         # 表单组件
│   ├── layouts/       # 布局组件
│   ├── media/         # 媒体组件
│   ├── others/        # 其他组件
│   ├── tables/        # 表格组件
│   ├── text-effect/   # 文字效果
│   ├── theme/         # 主题组件
│   ├── views/         # 视图组件
│   └── widget/        # 小部件
├── market-insight/    # 市场洞察专用组件
└── quant-analysis/    # 量化分析专用组件
    ├── BacktestConfig/
    ├── BacktestHistory.vue
    ├── ComparisonPanel.vue
    ├── EvalMetricsPanel.vue
    ├── FactorCorrelation.vue
    ├── FactorLibrary.vue
    ├── strategy/
    └── tearsheet/
```

---

## 3. API 层架构

### 3.1 五层统一管理

前端 API 层采用 `createApi` 工厂模式，统一管理所有 HTTP 请求：

```typescript
import { createApi } from '@/utils/http/api-base'

const { get, post, req } = createApi('/api/my-module')

// GET 请求
get<ResponseType>('/path', { param1: 'value' })

// POST 请求
post<ResponseType>('/path', { key: 'value' })

// 自定义方法请求（PUT/DELETE 等）
req<ResponseType>('/path', { method: 'DELETE' })
```

**createApi 只暴露 `post`/`get`/`req` 三个方法**，禁止直接使用 `authFetch` 除非有特殊需求（如 SSE 流、文件上传）。

### 3.2 authFetch 认证封装

所有 API 请求通过 `authFetch` 自动携带 Supabase JWT Token：

```typescript
// src/utils/http/auth-fetch.ts
export async function authFetch(url: string, options?: AuthFetchOptions): Promise<Response>
```

**能力**：

1. 自动从 Supabase session 获取 Token
2. session 为空时尝试 refreshSession 兜底
3. 401 时刷新 Token 并重试 1 次
4. GET 请求支持可选重试

### 3.3 SSE 流式端点

量化回测等长耗时操作使用 SSE（Server-Sent Events）流式响应：

```typescript
import { createSSEStream } from '@/utils/sse-stream'

const controller = await createSSEStream<EventType, ResultType>(
  '/api/backtrader/run-stream',
  requestBody,
  {
    onMessage: (event) => {
      /* 处理流消息 */
    },
    onResult: (result) => {
      /* 处理最终结果 */
    },
    onError: (error) => {
      /* 处理错误 */
    },
    onDone: () => {
      /* 流结束 */
    }
  }
)

// 取消流
await controller.cancel()
```

### 3.4 API 目录组织

```
src/api/
├── auth/          # 认证相关（auth.ts, security.ts）
├── beef/          # 牛肉信息（article-sqlite.ts, beef-cattle.ts, beefo-data.ts）
├── business/      # 业务分析（break-even-analysis.ts, profit-analysis.ts, inventory.ts）
├── market/        # 市场数据（baseData.ts, market-data.ts, market-insight.ts, market-sktime.ts）
├── quant/         # 量化分析（backtrader.ts, strategy.ts, factor.ts, paper-trade.ts 等）
├── system/        # 系统管理（common.ts, gateway.ts, monitor.ts 等）
├── other/        # 其他（ai-chat.ts, alerts.ts, realtime.ts 等）
├── crm.ts        # CRM
├── datacenter.ts # 数据中心
├── iam.ts        # IAM
└── inventory.ts  # 库存
```

---

## 4. SCSS 设计系统使用规范

### 4.1 设计系统架构

```
src/assets/styles/
├── core/
│   ├── variables.scss       # CSS 变量定义
│   ├── mixin.scss           # 常用 mixin
│   ├── el-light.scss        # Element Plus 浅色主题覆盖
│   ├── el-dark.scss         # Element Plus 暗色主题覆盖
│   ├── el-ui.scss           # Element Plus UI 定制
│   ├── app.scss             # 应用基础样式
│   ├── dark.scss            # 暗色模式
│   ├── reset.scss           # CSS 重置
│   ├── kline.scss           # K线图样式
│   ├── md.scss              # Markdown 样式
│   ├── table-responsive.scss # 响应式表格
│   ├── tailwind.css         # Tailwind 入口
│   ├── theme-animation.scss # 主题动画
│   ├── theme-change.scss    # 主题切换
│   └── router-transition.scss # 路由转场动画
├── custom/
│   └── one-dark-pro.scss    # 自定义暗色主题
└── index.scss                # 样式入口
```

### 4.2 全局注入

`vite.config.ts` 配置了全局 SCSS 注入，所有 `.vue` 文件可直接使用：

```typescript
// vite.config.ts
css: {
  preprocessorOptions: {
    scss: {
      additionalData: `
        @use "@styles/core/el-light.scss" as *;
        @use "@styles/core/mixin.scss" as *;
        @use "@views/quant-analysis/quant-common.scss" as *;
      `
    }
  }
}
```

**注意**：以上三个 SCSS 文件在所有组件中全局可用，无需手动 `@use`。

### 4.3 quant-common.scss — 量化模块样式系统

量化分析模块使用专用 CSS 变量系统：

```scss
// 使用示例
.my-component {
  color: var(--quant-text-main);
  background: var(--quant-surface-1);
  border: 1px solid var(--quant-border-soft);
  font-family: var(--quant-font-mono);
}
```

**核心变量**：

| 变量                                          | 用途                 |
| --------------------------------------------- | -------------------- |
| `--quant-accent`                              | 主色调（蓝）         |
| `--quant-success`                             | 成功色（绿）         |
| `--quant-danger`                              | 危险色（红）         |
| `--quant-surface-1/2/3/4`                     | 表面色（透明度递增） |
| `--quant-border-soft/strong`                  | 边框色（透明度递增） |
| `--quant-text-main/strong/muted/subtle/faint` | 文字色（层级递减）   |
| `--quant-font-mono`                           | 等宽字体             |
| `--quant-font-display`                        | 展示字体             |
| `--quant-section-gap`                         | 区块间距             |

### 4.4 glass-card 毛玻璃卡片

量化模块常用毛玻璃效果卡片：

```scss
// 在 quant-common.scss 中定义
.glass-card {
  background: var(--quant-surface-1);
  border: 1px solid var(--quant-border-soft);
  border-radius: 12px;
  backdrop-filter: blur(8px);
}
```

### 4.6 CSS 变量命名规范（强制）

**所有 CSS 自定义属性（CSS 变量）必须使用统一前缀，禁止使用组件缩写前缀。**

#### 4.6.1 前缀规范

| 前缀        | 范围                         | 状态             |
| ----------- | ---------------------------- | ---------------- |
| `--qa-*`    | 量化分析模块全局变量         | **强制**         |
| `--quant-*` | 量化语义变量（色/字体/间距） | **强制**         |
| `--art-*`   | 全局设计系统变量             | **强制**         |
| `--el-*`    | Element Plus 变量            | 已有，可继续使用 |
| `--pt-*`    | paper-trade 私有变量         | **已废弃**       |
| `--mon-*`   | monitor 私有变量             | **已废弃**       |
| `--bh-*`    | backtest-hub 私有变量        | **已废弃**       |
| `--fa-*`    | factor 私有变量              | **已废弃**       |

#### 4.6.2 `--qa-*` 变量集

以下变量集为量化分析模块的标准集，**所有子模块内联样式必须使用这些变量**：

```scss
// 面板基础变量
--qa-bg          // 页面背景色
--qa-panel       // 面板/卡片背景
--qa-border      // 边框色
--qa-text        // 主文本色
--qa-text-sub    // 次级文本色
--qa-shadow      // 阴影值

// 语义色（引用 --quant-* 而非重复定义）
--qa-accent      // 强调色（引用 --quant-accent）
--qa-success     // 成功色（引用 --quant-success）
--qa-danger      // 危险色（引用 --quant-danger）
```

#### 4.6.3 涨跌色规范

A股市场惯例：**红涨绿跌**，涨跌色必须通过 CSS 变量引用：

```scss
// ✅ 正确：在 quant-common.scss 或组件局部定义
.up {
  color: var(--el-color-danger, #f56c6c);
} // 红涨
.down {
  color: var(--el-color-success, #67c23a);
} // 绿跌

// ❌ 禁止：硬编码颜色或反向定义
.up {
  color: green;
} // 错误
.down {
  color: red;
} // 错误
```

#### 4.6.4 内联样式变量声明模式

```vue
<!-- ✅ 正确：在根元素声明 --qa-* 变量 -->
<div class="qa-card" style="
  --qa-bg: rgba(255, 255, 255, 0.84);
  --qa-panel: rgba(255, 255, 255, 0.84);
  --qa-border: rgba(148, 163, 184, 0.22);
  --qa-text: #0f172a;
  --qa-text-sub: #64748b;
  --qa-shadow: 0 18px 48px rgba(15, 23, 42, 0.08);
">
  <div class="qa-card__header" style="background: var(--qa-bg); color: var(--qa-text);">
    ...
  </div>
</div>

<!-- 暗黑模式覆盖在 html.dark 块中声明 -->
<style scoped>
html.dark .qa-card {
  --qa-bg: rgba(15, 23, 42, 0.82);
  --qa-panel: rgba(15, 23, 42, 0.82);
  --qa-border: rgba(71, 85, 105, 0.42);
  --qa-text: #e2e8f0;
  --qa-text-sub: #94a3b8;
  --qa-shadow: 0 24px 60px rgba(2, 6, 23, 0.42);
}
</style>
```

#### 4.6.5 迁移要求

- [ ] `paper-trade/index.vue`：将 `--pt-*` 替换为 `--qa-*`
- [ ] `monitor/index.vue`：将 `--mon-*` 替换为 `--qa-*`
- [ ] `backtest-hub/index.vue`：将 `--bh-shell-*` 替换为 `--qa-*`，`--theme-color` 替换为 `--quant-accent`
- [ ] `quant-common.scss`：将 `--default-border` / `--default-box-color` 替换为 `--quant-border-soft` / `--quant-surface-1`
- [ ] 新增组件时，**必须**使用 `--qa-*` 前缀，禁止使用 `--pt-` / `--mon-` / `--bh-` / `--fa-`

---

## 5. TypeScript 严格模式

### 5.1 当前配置

```json
// tsconfig.json
{
  "compilerOptions": {
    "strict": false,
    "noImplicitAny": true, // Phase 1 已完成 (2026-07-26 确认)
    "strictNullChecks": true // Phase 1 已完成 (2026-07-26 确认)
  }
}
```

**TypeScript Strict Phase 1 已完成**：`noImplicitAny` + `strictNullChecks` 已启用 (2026-07-26 确认)。

> **已知问题**：当前 `vue-tsc` 存在 **349 个类型错误**，主要集中在组件 props 类型推断和第三方库类型兼容性。这些错误不影响运行时行为，但需要在 Phase 2 中逐步修复以达到 `strict: true` 目标。

### 5.2 路径别名

```typescript
// tsconfig.json paths
"@/*"       →  "src/*"
"@views/*"  →  "src/views/*"
"@imgs/*"   →  "src/assets/images/*"
"@icons/*"  →  "src/assets/icons/*"
"@utils/*"  →  "src/utils/*"
"@stores/*" →  "src/store/*"
"@styles/*" →  "src/assets/styles/*"
```

### 5.3 类型定义组织

```
src/types/
├── api/                # API 响应类型
├── auth.ts             # 认证类型
├── common/             # 通用类型
├── component/          # 组件类型
├── config/             # 配置类型
├── database.generated.ts  # Supabase 生成类型
├── design-system.ts    # 设计系统类型
├── import/             # 自动生成类型（auto-imports.d.ts, components.d.ts）
├── quant-analysis.ts   # 量化分析类型
├── quant-trade.ts      # 量化交易类型
├── router/             # 路由类型
├── store/              # Store 类型
├── supabase.ts         # Supabase 类型
└── index.ts            # 类型入口
```

---

## 5.4 组件文件大小限制（铁律）

> ⚠️ **此规则为项目级强制规则，AI 编程代理与人类开发者必须同等遵守。**

### 硬性上限

| 文件类型                | 上限         | 说明                                     |
| ----------------------- | ------------ | ---------------------------------------- |
| `.vue` 组件             | **≤ 500 行** | 含 `<template>` + `<script>` + `<style>` |
| `.ts` / `.tsx` 业务模块 | **≤ 500 行** | Store / Utils / Composables / 业务逻辑   |
| `.ts` API 层            | **≤ 800 行** | `src/api/` 下接口定义文件，按模块拆分    |

### 绝对红线

- **禁止任何 `.vue`、`.ts`、`.tsx` 文件超过 1000 行。** 这是不可逾越的硬边界。
- 超过 1000 行的文件必须在当前迭代中拆分为子组件/子模块。
- 超过 500 行的文件视为"需拆分候选"，应在后续迭代中规划拆分。

### 豁免规则（仅限以下三类，且须在文件顶部注释中声明原因）

只有以下三类文件允许超过 500 行，但**仍不得超过 1000 行**：

| 豁免类型 | 示例 | 声明格式 |
| --- | --- | --- |
| **代码生成产物** | `database.generated.ts`、`auto-imports.d.ts` | `// @generated — 此文件由工具自动生成，禁止手动拆分` |
| **常量/配置枚举** | `factor-catalog.ts`、`button-permissions.ts` | `// @config-file — 声明式配置数据，拆分会导致碎片化` |
| **纯数学/算法实现** | `multiVariableSolver.ts` | `// @algorithm — 单一算法闭环，拆分破坏内聚性` |

**注意**：以上豁免不包含任何 `.vue` 组件。所有 Vue 组件必须 ≤ 1000 行，超过 500 行即需拆分。

### 拆分原则

当组件/模块超过 500 行时，按以下优先级拆分：

1. **模板拆分** — 大段 `<template>` 拆为独立子组件（`components/` 目录）
2. **逻辑提取** — 复杂业务逻辑提取到 `composables/`（如 `useXxxFilter.ts`、`useXxxChart.ts`）
3. **配置外移** — 静态配置（表格列定义、表单规则、常量）移到独立 `constants.ts` 文件
4. **类型分离** — 组件专属类型定义移到 `types.ts`

### 校验方式

```bash
# 检查是否有文件超过 1000 行
find src -type f \( -name "*.vue" -o -name "*.ts" -o -name "*.tsx" \) \
  -exec wc -l {} \; | awk '$1 > 1000 {print $0}' | sort -rn

# 检查是否有文件超过 500 行
find src -type f \( -name "*.vue" -o -name "*.ts" -o -name "*.tsx" \) \
  -exec wc -l {} \; | awk '$1 > 500 {print $0}' | sort -rn
```

### 当前存量 >1000 行文件（需在迭代中拆分）

| 文件 | 行数 | 类型 | 处理策略 |
| --- | --- | --- | --- |
| `src/views/quant-analysis/monitor/index.vue` | 1061 | Vue组件 | Tab子组件拆分 |
| `src/views/quant-analysis/workflow/index.vue` | 1055 | Vue组件 | 工作流面板子组件拆分 |
| `src/api/market/market-insight.ts` | 1055 | API层 | 按接口域拆分子模块 |
| `src/types/database.generated.ts` | 1036 | 代码生成 | 豁免（Supabase 自动生成） |
| `src/views/business-analysis/profit-analysis/utils/solver/multiVariableSolverV2.ts` | 1003 | 算法实现 | 豁免（单一算法闭环） |

### 执行机制

- **CI 阻断**：后续将添加 CI 检查，超过 1000 行的文件将阻断合并
- **Code Review 必检项**：PR 审查时必须检查是否有新增或存量超限文件未处理
- **AI 编程代理指令**：所有 AI 代理在生成代码时必须遵守此限制，新建文件不得超过 500 行

---

## 6. unplugin-vue-components 自动注册

### 6.1 Element Plus 按需注册

通过 `unplugin-vue-components` + `ElementPlusResolver`，Element Plus 组件无需手动导入：

```vue
<!-- ✅ 直接使用，无需 import -->
<template>
  <el-button type="primary">提交</el-button>
  <el-table :data="list" />
</template>
```

### 6.2 自动导入配置

```typescript
// vite.config.ts
Components({
  dts: 'src/types/import/components.d.ts',
  resolvers: [ElementPlusResolver()]
})
```

### 6.3 AutoImport 自动导入

Vue 3 核心 API 和常用 Element Plus 组件自动导入：

```typescript
// 无需手动 import
const count = ref(0) // ref 自动导入
const route = useRoute() // vue-router 自动导入
const store = useMyStore() // Pinia defineStore 自动导入
storeToRefs(store) // @/store 安全版 storeToRefs 自动导入
ElMessage.success('ok') // Element Plus 自动导入
```

---

## 7. 前端构建优化

### 7.1 代码分割

`vite.config.ts` 配置了手动分包策略：

```typescript
manualChunks: {
  'vue-vendor': ['vue', 'vue-router', 'pinia'],
  'element-plus': ['element-plus', '@element-plus/icons-vue'],
  echarts: ['echarts'],
  editor: ['@wangeditor/editor', '@wangeditor/editor-for-vue'],
  monaco: ['monaco-editor'],
  'monaco-sql': ['monaco-sql-languages'],
  xlsx: ['xlsx'],
  jspdf: ['jspdf']
}
```

### 7.2 依赖预构建

```typescript
optimizeDeps: {
  entries: ['index.html', 'src/main.ts'],
  include: ['vue', 'vue-router', 'pinia', 'element-plus/es', ...],
  exclude: ['monaco-editor', 'monaco-sql-languages']
}
```

### 7.3 生产优化

- Terser 压缩（移除 console/debugger）
- Gzip 压缩（>10KB 文件）
- HMR 预热（main.ts, App.vue, router, store）
