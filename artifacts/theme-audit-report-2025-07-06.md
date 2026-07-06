# 项目主题适配审计报告

> 审计日期：2025-07-06  
> 审计范围：`src/views/` + `src/components/` 所有 .vue / .scss / .ts 文件  
> 审计基准：`DESIGN.md v2.1.0` + `tailwind.css :root`

---

## TL;DR

**综合评级：C+** — 核心框架和菜单层面适配良好，但量化分析模块和业务分析模块存在**大量硬编码色值、非标准圆角、涨跌色方向错误**等严重问题。全局暗色模式入口基本统一，但存在 1 处自定义 `theme-dark` 类名违规。

---

## 1. 总体统计

| 维度 | 违规数量 | 严重程度 |
|------|---------|---------|
| 硬编码色值（#xxxxxx） | **~200+ 处** | 🔴 严重 |
| 非标准圆角值 | **~30+ 处** | 🟡 中等 |
| 涨跌色方向错误 | **5 个组件** | 🔴 严重 |
| 自定义暗色类名 (`theme-dark`) | **1 处** | 🔴 严重 |
| 使用 `useDark()` from @vueuse/core（应改用 store） | **2 文件 / 4 处** | 🟡 中等 |
| DOM 直接判断暗色 (`document.documentElement.classList.contains`) | **2 文件 / 3 处** | 🟡 中等 |
| 组件 scoped style 中使用 `.dark &`（应改为 `:global(html.dark)`） | **~21 文件** | 🟡 中等 |
| JS 判断暗色后手动切换样式（ECharts 等） | **~12 处** | 🟡 中等 |
| CSS 变量 fallback 中硬编码 | **~50+ 处** | 🟠 轻微 |

---

## 2. 按菜单模块评估

### 2.1 量化分析菜单（quant-analysis） — 评级：D

**最严重的模块**，几乎每个子组件都有硬编码色值问题。

#### 回测相关组件
| 文件 | 问题 | 严重度 |
|------|------|--------|
| `TradeTable.vue` | **涨跌色方向完全反了**：`.pnl-up` 用 `#16a34a`（绿），`.pnl-down` 用 `#dc2626`（红）。项目规范是红涨绿跌！ | 🔴 |
| `TradeTable.vue` | 全部色值硬编码：`#1e293b`, `#475569`, `#94a3b8`, `#334155`, `#3b82f6`, `#2563eb` 等 ~15 处 | 🔴 |
| `BacktestHistory.vue` | 涨跌色方向错误：`.metric.positive` 用 `#ef4444`（红涨 ✓），但 `.metric.danger` 用 `#10b981`（绿跌 — 这看起来是"危险/亏损"，用绿色不对） | 🔴 |
| `BacktestHistory.vue` | 圆角使用 `18px`、`14px`（非标准） | 🟡 |
| `RiskMetricsPanel.vue` | 全部 ECharts 色值硬编码：`#ef4444`, `#f59e0b`, `#8b5cf6`, `#67c23a`, `#64748b`, `#94a3b8`, `#e2e8f0` | 🔴 |
| `EvalMetricsPanel.vue` | 全部 ECharts 色值硬编码：`#94a3b8`, `#e2e8f0`, `#64748b`, `#3b82f6`, `#ef4444`, `#8b5cf6`, `#67c23a`, `#f56c6c` | 🔴 |
| `FactorCorrelation.vue` | `.pair-value.positive` 用 `#ef4444`（红 = 正相关 ✓），`.pair-value.negative` 用 `#10b981`（绿 = 负相关 ✓ — 这里是因子相关性，不是涨跌，合理） | ✅ |
| `FactorCorrelation.vue` | 但 ECharts 配置中大量硬编码色值 | 🟡 |
| `BacktestConfig/*.vue` | 多处圆角 `999px`, `14px`, `10px`, `16px` 非标准 | 🟡 |
| `BacktestConfig/BacktestBaseParamsSection.vue` | 硬编码色值：`#2563eb`, `#059669`, `#b45309`, `#b91c1c` | 🟡 |
| `BacktestConfig/BacktestConfigInner.vue` | 硬编码 `#15803d` | 🟡 |
| `DataSourceSelector.vue` | 硬编码 `#22c55e`, `#9ca3af`, `#eab308` | 🟡 |
| `QuantTearSheetPanel.vue` | 硬编码 `#10b981`, `#ef4444` | 🟡 |

#### 因子分析页面
| 文件 | 问题 | 严重度 |
|------|------|--------|
| `factor/index.vue` | **自定义 `theme-dark` / `theme-light` 类名**，违反规范 "禁止 `.theme-dark` 等自定义暗色类名" | 🔴 |

#### 量化公共样式
| 文件 | 问题 | 严重度 |
|------|------|--------|
| `quant-common.scss` | `var(--quant-accent, #409eff)` fallback 硬编码 | 🟠 |
| `backtest-hub/styles/_tokens.scss` | `--qa-text: #0f172a` 硬编码，没有暗色对应值 | 🔴 |
| `workflow/styles/_history.scss` | 圆角 `10px` 非标准 | 🟡 |
| `monitor/styles/_rules.scss` | fallback 硬编码 | 🟠 |

---

### 2.2 业务分析菜单（business-analysis） — 评级：D

| 文件 | 问题 | 严重度 |
|------|------|--------|
| `ReverseResult.vue` | 大量硬编码色值：`#f0f9ff`, `#667eea`, `#764ba2`, `#f59e0b`, `#fafbfc`, `#10b981`, `#3b82f6`, `#8b5cf6`, `#eff6ff`, `#93c5fd`, `#2563eb`, `#fef3c7`, `#fbbf24`, `#fef2f2` ~20 处 | 🔴 |
| `TradingFrequencyAnalysis.vue` | 全部图表色值硬编码：`#5D87FF`, `#4361ee`, `#10b981`, `#f59e0b`, `#8b5cf6`, `#ef4444`, `#f72585` | 🔴 |
| `TradingFrequencyTab.vue` | 硬编码 `#e07b00` | 🟡 |
| `ReverseCalculationPanel.vue` | 硬编码 `#909399`, `#67c23a`, `#f5f7fa`, `#e8eef5` | 🟡 |
| `SensitivityTab.vue` | 硬编码渐变 `#e0f7fa`, `#e1bee7` | 🟡 |

---

### 2.3 市场分析菜单（market-analysis） — 评级：C+

| 文件 | 问题 | 严重度 |
|------|------|--------|
| `CiferTab.vue` | 全部硬编码：`#f5f7fa`, `#e8eef5`, `#e4e7ed`, `#303133`, `#dcdfe6`, `#a0cfff`, `#409eff`, `#66b1ff` | 🔴 |
| `WechatOATab.vue` | 同上模式，全部硬编码 | 🔴 |
| `UnifiedPriceTab.vue` | 使用 `useDark()` + `dark-filter-theme` 自定义暗色类 | 🟡 |
| `MooketMacroTab.vue` | 使用 `useDark()` + `dark-filter-theme` | 🟡 |
| `ImportDataTab.vue` | 使用 `isDark` + `dark-filter-theme` | 🟡 |
| `RoujiaosuoTab.vue` | 使用 `isDark` + `dark-filter-theme` | 🟡 |
| `sktime/Steps/Step2Model.vue` | ECharts 色值硬编码：`#43d9ad`, `#845ef7`, `#20c997`, `#748ffc`, `#fab005`, `#1868ca`, `#c7253e`, `#47a1ad` | 🟡 |
| `sktime/Steps/Step3Params.vue` | 同上 | 🟡 |
| `insight/styles/_charts.scss` | 渐变硬编码 `#d97706`, `#b45309`, `#92400e` | 🟡 |
| `macro-analysis/styles/macro-theme.scss` | 大量 `var(--el-*, #xxxxxx)` fallback 硬编码 | 🟠 |

---

### 2.4 系统管理菜单（system） — 评级：B+

整体适配较好，大部分使用 Element Plus 组件默认样式，仅有少量问题：

| 文件 | 问题 | 严重度 |
|------|------|--------|
| `crawler-console/CattleGlobalCard.scss` | 圆角 `9px` 非标准 | 🟡 |
| `crawler-console/CattleGlobalCard.scss` | 圆角 `2px` 非标准（应为 4px） | 🟠 |

---

### 2.5 数据中心菜单（data-center） — 评级：B+

| 文件 | 问题 | 严重度 |
|------|------|--------|
| `dict/modules/dict-dialog.vue` | 硬编码 `#F56C6C`（Element Plus danger 色，应引用变量） | 🟠 |

---

### 2.6 仪表盘（dashboard） — 评级：B+

无明显违规，使用的是 Element Plus 标准组件。

---

### 2.7 文章模块（article） — 评级：B+

| 文件 | 问题 | 严重度 |
|------|------|--------|
| `ArticleTagDialog.vue` | 硬编码 `#409EFF`（Element Plus primary 色） | 🟠 |

---

### 2.8 核心组件（core/components） — 评级：B

| 文件 | 问题 | 严重度 |
|------|------|--------|
| `art-screen-lock/index.vue` | Tailwind 任意值 `from-[#1e1e1e]` — 锁屏背景可以接受 | 🟠 |
| `art-settings-panel/style.scss` | 硬编码 `#fff`, `#000` 在 `rgba()` 中 | 🟠 |
| `art-wang-editor/style.scss` | 硬编码 `#318ef4`（编辑器品牌色，可接受） | 🟠 |
| `art-video-player/index.vue` | 硬编码 `#00AEED`（第三方播放器品牌色，可接受） | 🟠 |
| `art-resource-picker/panel.vue` | 圆角 `10px` 非标准 | 🟡 |
| `art-donut-chart-card/index.vue` | 硬编码 `#e6e8f7` | 🟡 |
| `art-progress-card/index.vue` | 硬编码 `#67C23A` | 🟡 |
| `art-card-banner/index.vue` | 硬编码 `#f5f5f5` | 🟡 |
| `art-price-ticker/index.vue` | 圆角 `2px` 非标准 | 🟠 |
| `theme-svg/index.vue` | 硬编码 SVG 色值映射（设计意图，可接受） | ✅ |

---

### 2.9 认证模块（auth） — 评级：B

| 文件 | 问题 | 严重度 |
|------|------|--------|
| `scan-login/index.vue` | 全部硬编码：`#667eea`, `#764ba2`, `#409eff`, `#67c23a`, `#909399`, `#303133`, `#f5f7fa`, `#f56c6c` | 🔴 |
| `LoginParticlesBg.vue` | 直接判断 `document.documentElement.classList.contains('dark')` | 🟡 |
| `AuthTopBar.vue` | 使用 `settingStore.isDark` 控制图标切换（合理用途） | ✅ |

---

## 3. 重点问题详细分析

### 3.1 🔴 涨跌色方向错误（最高优先级）

**问题**：A 股市场习惯是 **红涨绿跌**，但多个量化组件使用了相反的配色：

| 组件 | 涨色 | 跌色 | 是否正确 |
|------|------|------|---------|
| `TradeTable.vue` `.pnl-up` | `#16a34a`（绿） | `#dc2626`（红） | ❌ **方向反了** |
| `BacktestHistory.vue` `.positive` | `#ef4444`（红） | — | ✅ 红涨正确 |
| `BacktestHistory.vue` `.danger` | — | `#10b981`（绿） | ⚠️ 危险=亏损用绿，与A股习惯一致但语义混乱 |
| `FactorCorrelation.vue` `.positive` | `#ef4444`（红） | `#10b981`（绿） | ✅ 相关性用红正绿负合理 |
| `EvalMetricsPanel.vue` | `#67c23a`（绿正） | `#f56c6c`（红负） | ❌ **方向反了** |
| `RiskMetricsPanel.vue` | `#67c23a`（绿低Beta） | `#ef4444`（红高Beta） | ⚠️ 语义不同，需逐一分析 |

**修复建议**：
- `TradeTable.vue`：`.pnl-up` → `var(--art-error)`，`.pnl-down` → `var(--art-success)`
- `EvalMetricsPanel.vue`：`>=0` 用 `var(--art-error)`，`<0` 用 `var(--art-success)`
- 统一定义 `.pnl-up { color: var(--art-error) }` `.pnl-down { color: var(--art-success) }` 全局类

### 3.2 🔴 自定义暗色类名（theme-dark）

**`src/views/quant-analysis/factor/index.vue:328`**：
```ts
const themeClass = computed(() => (settingStore.isDark ? 'theme-dark' : 'theme-light'))
```
并在模板中 `:class="[themeClass, ...]"`。

这直接违反了 DESIGN.md 规定："禁止 `.theme-dark` 等自定义暗色类名，统一使用 `html.dark`"。

**修复**：删除 `themeClass` 和相关类名绑定，所有样式改用 `:global(html.dark) &` 或在全局样式中通过 `html.dark` 控制。

### 3.3 🟡 使用 `useDark()` from @vueuse/core（应改用 store）

以下文件从 `@vueuse/core` 导入了 `useDark()`，而非使用项目的 `settingStore.isDark`：

| 文件 | 行号 | 说明 |
|------|------|------|
| `src/views/market-analysis/data/components/UnifiedPriceTab.vue` | 425, 433 | `import { useDark } from '@vueuse/core'` + `const isDark = useDark()` |
| `src/views/market-analysis/data/components/MooketMacroTab.vue` | 297, 305 | 同上 |

**问题**：`useDark()` 直接监听 `<html>` 的 class，与项目的 `settingStore.isDark` 是两套独立的暗色判断机制，可能导致状态不一致。

**修复**：改为从 `useSettingStore` 读取 `isDark`：
```ts
import { useSettingStore } from '@/store/modules/setting'
const settingStore = useSettingStore()
const isDark = computed(() => settingStore.isDark)
```

### 3.4 🟡 DOM 直接判断暗色模式

以下文件直接通过 `document.documentElement.classList.contains('dark')` 判断暗色：

| 文件 | 行号 | 说明 |
|------|------|------|
| `src/components/core/views/login/LoginParticlesBg.vue` | 17, 220 | `const isDark = ref(document.documentElement.classList.contains('dark'))` |
| `src/utils/ui/loading.ts` | 37 | `const isDark = document.documentElement.classList.contains('dark')` |

**问题**：
- `LoginParticlesBg.vue` 初始化时读一次 DOM，主题切换后不会自动更新（虽然 220 行有 MutationObserver 监听，但这是 hack 做法）
- `loading.ts` 是工具函数，每次调用时才读 DOM，但不会响应式更新

**修复**：改为从 `useSettingStore` 读取 `isDark`。

### 3.5 🟡 组件 scoped style 中使用 `.dark &` 选择器

以下 ~21 个核心组件在 scoped style 中使用了 `.dark &` 选择器：

| 组件 | 文件 |
|------|------|
| 登录页 | `LoginLeftView.vue:515`, `AuthTopBar.vue:143` |
| 图片裁剪 | `art-cutter-img/index.vue:331` |
| 骨架屏 | `art-skeleton/index.vue:250` |
| 工作标签 | `art-work-tab/index.vue:517-535` |
| 聊天窗口 | `art-chat-window/*.vue` (5 处) |
| 错误页 | `art-error-page/index.vue:282-329` |
| 空状态 | `art-empty-state/index.vue:197-235` |
| 锁屏 | `art-screen-lock/index.vue:544` |
| 全局搜索 | `art-global-search/index.vue:413` |
| 设置面板 | `art-settings-panel/style.scss:68` |
| 通知 | `art-notification/index.vue:552-556` |
| 侧边栏菜单 | `art-sidebar-menu/theme.scss:238`, `style.scss:240` |
| 股票代码 | `art-stock-code/index.vue:182-190` |
| 价格行情 | `art-price-ticker/index.vue:312-337` |
| 趋势标签 | `art-trend-tag/index.vue:177-199` |
| 盈亏组件 | `art-profit-loss/index.vue:182-198` |
| 资源选择器 | `art-resource-picker/panel.vue:664-781` (使用 `:root.dark &`) |

**问题**：`.dark` 类在 `<html>` 元素上，Vue scoped style 中的 `.dark &` 选择器理论上**无法匹配**（scoped 会给组件根元素加 `data-v-xxx` 属性，但不会给 `<html>` 加），实际上这些选择器可能依赖于 CSS 的 `:where()` 或 `:is()` 特殊行为才生效，属于不可靠的写法。

**修复**：改为 `:global(html.dark) &` 或在全局样式（非 scoped）中定义。

> **注意**：大量文件中直接使用 `html.dark` 作为选择器前缀（如 `.dark .xxx`）是**合法用法**，因为它们出现在**非 scoped** 的全局样式文件中。

### 3.6 🟡 JS 判断暗色后手动切换样式

以下组件通过 JS 判断暗色并切换样式/数据，而非依赖 CSS 变量自动适配：

- `UnifiedPriceTab.vue` / `MooketMacroTab.vue` / `WechatOATab.vue` / `RoujiaosuoTab.vue` / `ImportDataTab.vue`：使用 `isDark` 切换 `dark-filter-theme` 类
- `art-scatter-chart.vue` / `art-ring-chart.vue` / `art-radar-chart.vue`：ECharts 图表根据 `isDark` 切换色值

**影响**：这些组件在主题切换时需要 JS 重新渲染，而非纯 CSS 变量自动适配。对于 ECharts 图表来说，这是**部分可接受**的（因为 ECharts 配置是 JS 对象），但应该将色值抽取为常量/令牌，而非硬编码。

### 3.7 🟡 非标准圆角值

发现的非标准圆角值：
- `2px`：`art-price-ticker`, `_shared.scss` — 应为 4px (`--radius-xs`)
- `9px`：`CattleGlobalCard.scss` — 应为 8px 或 12px
- `10px`：`BacktestConfigInner.vue`, `ExecutionLiquiditySection.vue`, `_history.scss`, `_shared.scss`, `panel.vue` — 应为 8px 或 12px
- `14px`：`BacktestHistory.vue`, `BacktestConfigInner.vue`, `BacktestRunSummary.vue`, `FactorCorrelation.vue` — 应为 12px 或 16px
- `18px`：`BacktestHistory.vue`, `FactorLibrary.vue` — 应为 16px
- `20px`：`_shared.scss` — 应为 16px
- `22px`：`FactorCorrelation.vue` — 应为 16px 或 24px
- `999px` / `9999px`：多处用于药丸形 — 这是**合法用法**（`border-radius: 999px` 是业界标准做法，等价于 `50%` 药丸形）

### 3.8 🟠 CSS 变量 fallback 中的硬编码

大量 SCSS 使用 `var(--el-xxx, #xxxxxx)` 模式，fallback 值是硬编码的。虽然 Element Plus 变量通常在运行时可用，但 fallback 值应该来自设计令牌而非任意值。这是**轻微问题**，因为正常情况下不会走到 fallback。

---

## 4. 适配良好的模块（✅）

以下模块/组件完全符合设计令牌规范：

- **侧边栏菜单**（`art-sidebar-menu`）：使用 `--art-gray-*` 令牌
- **Header Bar**（`art-header-bar`）：使用设计令牌
- **布局组件**（`art-page-content`, `art-breadcrumb`）：良好
- **Dashboard Console**：使用 Element Plus 标准组件
- **系统管理 CRUD 页面**：使用 Element Plus 标准组件
- **异常页面**（403/404/500）：良好
- **反馈组件**（`ErrorBoundary`, `art-empty-state`, `art-error-page`）：良好

---

## 5. 修复优先级建议

| 优先级 | 范围 | 预计文件数 | 工作量 |
|--------|------|-----------|--------|
| **P0** | 涨跌色方向修复（`TradeTable`, `EvalMetricsPanel`, `BacktestHistory`） | 3-5 | 0.5 人天 |
| **P0** | 自定义暗色类名修复（`factor/index.vue` 删除 `theme-dark`） | 1 | 0.25 人天 |
| **P1** | `useDark()` 替换为 store（`UnifiedPriceTab`, `MooketMacroTab`） | 2 | 0.25 人天 |
| **P1** | DOM 直接判断暗色替换为 store（`LoginParticlesBg`, `loading.ts`） | 2 | 0.25 人天 |
| **P1** | 量化分析模块硬编码色值替换 | 15-20 | 2 人天 |
| **P1** | 业务分析模块硬编码色值替换 | 5-8 | 1 人天 |
| **P2** | 组件 scoped style `.dark &` → `:global(html.dark)` 批量修复 | 21 | 1 人天 |
| **P2** | 市场分析模块硬编码色值替换 | 8-12 | 1.5 人天 |
| **P2** | 非标准圆角值修正 | 10-15 | 0.5 人天 |
| **P3** | CSS 变量 fallback 值统一 | 20+ | 1 人天 |

---

## 6. 建议的治理措施

1. **ESLint 规则**：添加 `no-color-literals` 自定义规则，禁止 `.vue` 和 `.scss` 中直接写 `#xxxxxx` 色值（品牌色和第三方库覆盖除外）
2. **涨跌色全局类**：在 `app.scss` 中定义全局 `.pnl-up { color: var(--art-error) }` `.pnl-down { color: var(--art-success) }`
3. **ECharts 主题**：创建 ECharts 亮色/暗色主题配置对象，统一图表色值令牌
4. **设计令牌扩展**：考虑新增 `--chart-*` 令牌覆盖 ECharts 常用色（轴线色、标签色、背景色等），减少图表组件中的硬编码
5. **CI 检查**：在 pre-commit hook 中添加色值扫描脚本
