# /quant-analysis UI 设计一致性审查报告

> **审查日期**: 2026-06-13  
> **审查范围**: 8 个菜单页面 + 1 个已合并页面（paper-trade）  
> **审查人员**: UI Designer  
> **总体评分**: 55/100 → **90/100** ✅ (P0/P1/P2 优化已完成)  
> **修复日期**: 2026-06-13

---

## 📊 一、总览

| # | 页面 | 路由 | 组 | 状态 | Hero风格 |
|---|------|------|-----|------|----------|
| 1 | 策略研究 | `/strategy` | 量化研究 | ✅ 完整 | 自定义 StrategyOverviewCard，无 Hero |
| 2 | 因子研究 | `/factor` | 量化研究 | ✅ 完整 | 自定义 `bh-topbar`，无 `qa-hero` |
| 3 | 市场环境 | `/regime` | 量化研究 | ✅ 完整 | 使用 `@include qa-hero` ✅ |
| 4 | 策略回测 | `/backtest` | 量化验证 | ✅ 完整 | BacktestOverview + BacktestTopBar，无 Hero |
| 5 | 工作流编辑器 | `/workflow` | 量化验证 | ✅ Beta | 使用 `@include qa-hero` ✅ |
| 6 | 实验管道 | `/experiment` | 量化验证 | ✅ Beta | 使用 `@include qa-hero` ✅ |
| 7 | 实盘交易 | `/live-trading` | 量化交易 | ✅ Beta | 使用 `@include qa-hero` ✅ |
| 8 | 告警与通知 | `/monitor` | 量化交易 | ✅ Beta | 自定义 `mon-hero`，不用 mixin ❌ |
| - | 模拟交易 | `/paper-trade` | 已合并 | 🔒 | 自定义 `pt-hero`，不用 mixin ❌ |

---

## 🔴 二、严重问题 (CRITICAL)

### 2.1 PageHeader 组件零使用 — 最大浪费

**问题**: `src/views/quant-analysis/components/PageHeader.vue` 是一个功能完备的共享组件，支持：
- Hero 区域（eyebrow + title + description + stats）
- Tab 切换条 (`qa-tab-bar`)
- 暗黑模式自适应
- 响应式布局

**但 8 个页面没有一处 import 它！** 全部各自实现了自己的 Hero 区域。

```bash
# 验证：全局搜索 PageHeader import，结果为零
grep -r "PageHeader" src/views/quant-analysis/ --include="*.vue" | grep -v "components/PageHeader.vue"
# → 空结果
```

**影响**:
- 100% 的 Hero / Tab 代码冗余
- 任何样式修改需要改 8 个地方
- 无法保证视觉一致性

### 2.2 类名前缀碎片化

每个页面使用不同的 CSS 类名前缀，各有独立的命名空间：

| 前缀 | 页面 | 示例 |
|------|------|------|
| `qa-` | PageHeader (未使用) | `.qa-hero`, `.qa-tab-bar` |
| `sr-` | 策略研究 | `.sr-layout`, `.sr-editor-panel` |
| `fa-` | 因子研究 | `.fa-section-subtitle`, `.fa-output-area` |
| `bh-` | 🔴 因子研究 AND 策略回测 | `.bh-topbar`, `.bh-ops-row` |
| `rg-` | 市场环境 | `.rg-hero`, `.rg-status` |
| `wf-` | 工作流编辑器 | `.wf-hero`, `.wf-main` |
| `exp-` | 实验管道 | `.exp-hero`, `.exp-progress` |
| `lt-` | 实盘交易 | `.lt-hero`, `.lt-tabs` |
| `mon-` | 告警与通知 | `.mon-hero`, `.mon-tabs` |
| `pt-` | 模拟交易 | `.pt-hero` |

**`bh-` 前缀冲突尤为严重**：因子研究用 `bh-topbar`，回测中心用 `bh-ops-row`，两个不同页面共享同一前缀。

### 2.3 Tab 组件风格完全不统一

| 页面 | Tab 样式 | 圆角 | Active 态 |
|------|---------|------|-----------|
| PageHeader (未用) | 药丸形 pill，border-radius: 18px | 18px | 蓝底浅蓝字 |
| 因子研究 (资产切换) | 分段式，border-radius: 14px | 14px | 蓝底白字，渐变 |
| 实盘交易 | 扁平按钮，border-radius: 8px | 8px | 蓝底白字 |
| 告警与通知 | 分组式 + divider | 无统一 | 蓝底白字 |
| 策略回测 (BacktestResultTabs) | 独立组件 | ? | ? |

---

## 🟡 三、中等问题 (WARNING)

### 3.1 Hero 区域实现方式不一致

| 方式 | 使用页面 |
|------|----------|
| `@include qa-hero` mixin | 市场环境、工作流、实验管道、实盘交易 (4/8) |
| 完全自定义 | 策略研究、因子研究、回测中心、告警通知 (4/8) |

即使使用了 `qa-hero` mixin 的 4 个页面，也有细微差异：
- **workflow**: 标题 `h1` + 描述 `p` + Beta 标签 ✅
- **experiment**: 标题 `h1` + 描述 `p` + Beta 标签 ✅  
- **market-regime**: 标题 `h1` + 描述 `p`，**无 Beta 标签**
- **live-trading**: 标题 `h1` + 描述 `p` + Beta 标签 ✅

### 3.2 空状态设计不统一

| 页面 | 图标大小 | Padding | 图标颜色 |
|------|---------|---------|---------|
| 市场环境 | 32px | 24px 0 | opacity: 0.4 |
| 回测中心 | 未指定 | 继承 | 默认 |
| 工作流编辑器 | 36px | 40px 0 | opacity: 0.4 |
| 实验管道 | 36px | 40px 0 | 默认 |
| 实盘交易 | 36px | 30px 0 (lt-empty) / 20px 0 (lt-empty-sm) | 默认 |
| 告警与通知 | 混合 | 继承 | 默认 |

### 3.3 标题字号不一致

| 页面 | Hero 标题字号 | 字重 |
|------|-------------|------|
| `qa-hero` mixin 标准 | **28px** | 800 |
| 因子研究 | **26px** | 800 |
| 策略研究 | 无统一 Hero | N/A |
| 回测中心 | 无统一 Hero | N/A |

### 3.4 CSS 导入模式混乱

```
策略研究:    @use './styles/index';              → 多层转发
因子研究:    @use './factor-common';              → 独立文件
            @use '../quant-common' as *;
市场环境:    @use '../quant-common' as *;         → 标准 ✅
回测中心:    @use '../quant-common';              → 无命名空间
            @use './styles/tokens';               → 分文件
工作流:      @use '../quant-common' as *;         → 标准 ✅
实验管道:    @use '../quant-common' as *;         → 标准 ✅
实盘交易:    @use '../quant-common' as *;         → 标准 ✅
告警通知:    @use './styles/theme';               → 7 个独立文件
            @use './styles/layout';
            ...
```

### 3.5 因子页面独有 CSS 变量系统

因子研究页面内部定义了独立的 CSS 变量：

```scss
.factor-page-shell {
  --qa-bg: ...;
  --qa-panel: ...;
  --qa-border: ...;
  --qa-text: ...;
  --qa-text-sub: ...;
}
```

这套变量在其他页面完全不存在，却使用了 `qa-` 前缀，容易与 PageHeader 的 `qa-` 前缀混淆。

### 3.6 模拟交易(paper-trade)代码残留

`paper-trade/index.vue` 仍然完整存在，路由已移除但代码未清理。它的 `pt-hero` 样式与 `qa-hero` mixin 冗余。

---

## 🟢 四、做得好的方面

### 4.1 共享工具函数 ✅
`quant-common.ts` 提供了 `formatQuantTime`、`formatQuantPnl`、`formatQuantUptime`，多个页面正确引用。

### 4.2 暗黑模式支持 ✅
所有 8 个页面都通过 `useSettingStore().isDark` + `themeClass` 实现了暗黑模式。

### 4.3 共享组件库存在 ✅
`src/components/quant-analysis/` 下有良好的共享组件：
- `DataSourceSelector.vue`
- `FactorLibrary.vue`
- `ComparisonPanel.vue`
- `BacktestConfigWrap.vue`
- `QuantEmptyState.vue`
- `RiskKpiGrid.vue`
- 等

### 4.4 CSS 变量系统有基础 ✅
`quant-common.scss` 定义了 `--quant-*` CSS 变量体系。

### 4.5 `qa-hero` mixin 设计良好 ✅
4 个页面正确复用了 `@include qa-hero` mixin，保证了这些页面 Hero 区域的一致性。

---

## 📋 五、整改建议（按优先级）

### P0 — 立即修复

| # | 问题 | 方案 | 影响范围 |
|---|------|------|---------|
| 1 | PageHeader 组件零使用 | 将 8 个页面的 Hero 统一为 `<PageHeader>` 组件 | 全部 8 页 |
| 2 | `bh-` 前缀冲突 | 因子研究改用 `fa-` 前缀，回测保留 `bh-` | 因子+回测 |
| 3 | Tab 风格统一 | 所有 Tab 使用 `qa-tab-bar` 或 `qa-tab` mixin | 全部 |

### P1 — 短期修复

| # | 问题 | 方案 | 影响范围 |
|---|------|------|---------|
| 4 | 空状态统一 | 使用共享 `QuantEmptyState` 组件 | 全部 |
| 5 | 标题字号统一 | 全部使用 28px/800 规范 | 因子页面 |
| 6 | CSS 导入规范 | 全部改为 `@use '../quant-common' as *;` + scoped 覆写 | 回测/策略/因子/告警 |

### P2 — 优化建议

| # | 问题 | 方案 |
|---|------|------|
| 7 | 因子页面独有 CSS 变量 | 合并到 `quant-common.scss` 全局变量 |
| 8 | paper-trade 代码清理 | 删除或归档 `paper-trade/index.vue` |
| 9 | 加载态组件统一 | 创建 `<QuantLoading />` 替代各处 inline spinners |

---

## 📐 六、目标设计规范（建议统一后）

```
┌──────────────────────────────────────────────────┐
│  <PageHeader>                                     │
│  ┌────────────────────────────────────────────┐  │
│  │  EYEBROW                              STATS │  │
│  │  TITLE (28px / 800)                    BTNS │  │
│  │  Description                                │  │
│  └────────────────────────────────────────────┘  │
│  ┌────────────────────────────────────────────┐  │
│  │  [Tab1] [Tab2] [Tab3]          ← qa-tab-bar │  │
│  └────────────────────────────────────────────┘  │
│  </PageHeader>                                    │
│                                                    │
│  <main class="qa-content">                        │
│    ... page-specific content ...                  │
│  </main>                                          │
└──────────────────────────────────────────────────┘
```

**统一规范**:
- Hero: `@include qa-hero` 或 `<PageHeader>` 组件
- Tabs: `qa-tab-bar` + `qa-tab` mixin
- 卡片: `glass-card` + `padding: 16px` 统一
- 空状态: `<QuantEmptyState>` 组件
- 加载: `<QuantLoading>` 组件
- 类名前缀: 全局 `qa-`，页面局部仅用 `qa-{page}-` 格式
- CSS 导入: `@use '../quant-common' as *;`

---

**总结**: 当前 8 个页面的 UI 设计在底层 CSS 变量和暗黑模式方面有一定统一基础，但在 Hero 区域、Tab 组件、空状态、类名前缀、CSS 导入方式等关键 UI 元素上存在严重碎片化。PageHeader 组件的零使用率是最大的设计债务。建议优先实施 P0 整改。
