# 市场分析图表组件统一规范 v1.0

> 适用菜单：`/market-analysis/macro-analysis`、`/market-analysis/cattle-global` 适用范围：两个菜单下的所有图表卡片、工具栏、标题、状态、空态、懒加载、放大查看

---

## 1. 设计原则

| 原则 | 说明 |
| --- | --- |
| **同源** | 两个菜单共用同一份 `ChartTableCard` 与 `EChartsWrapper`，CSS 变量驱动，不允许任何硬编码色值或尺寸 |
| **少层级** | 页面级 = Header + PageTitle + ChartGrid；卡片内部不再嵌 Card（参照 macro-analysis 已实践） |
| **可负担** | 长页必须懒加载；可视化 ≥6 屏时优先 IntersectionObserver |
| **可读** | 标题/单位/数据源必须 1 秒内可达；图表元素 13px+，KPI 数字 22–24px |
| **可恢复** | 任意失败状态必须明确引导（空 / 错误 / 加载中三种区分） |

---

## 2. 设计令牌（来源：根目录 DESIGN.md v2.1.0）

> 所有令牌已在根目录 `DESIGN.md` v2.1.0 中定义，并映射到 `tailwind.css :root`。**禁止** 在视图层写死 `12px` / `#5B8DEF` / `16px`，必须用变量。

### 2.1 颜色

| 用途 | Token | 备注 |
| --- | --- | --- |
| 主色 | `--art-primary` / `--art-primary-10` | 蓝；KPI 激活、按钮 hover、柱状高亮 |
| 涨跌色 | `--art-error` (红=涨) / `--art-success` (绿=跌) | A股惯例，正负柱、K线 |
| 文字主 | `--text-primary` | 标题 15px / 标题区 20px |
| 文字副 | `--text-secondary` | 副标题、按钮 |
| 文字弱 | `--text-muted` | meta、单位 |
| 边框 | `--default-border` / `--el-border-color-lighter` | 卡片边框 1px |
| 容器背景 | `--default-box-color` | 卡片底色 |
| 页面背景 | `--bg-secondary` | 整页底色 |
| 警告/过期 | `--art-warning` | 时间戳过期态 |

### 2.2 间距（4px 基准，仅声明式使用）

| Token       | 值   | 用途                             |
| ----------- | ---- | -------------------------------- |
| `--space-2` | 8px  | 卡片内部 gap、按钮 gap           |
| `--space-3` | 12px | 工具栏 padding、卡片 header 下方 |
| `--space-4` | 16px | **统一卡片 padding**、页面级 gap |
| `--space-6` | 24px | 移动端页面级 padding             |

### 2.3 圆角

| Token         | 值   | 用途                 |
| ------------- | ---- | -------------------- |
| `--radius-sm` | 6px  | 按钮、tag、切换按钮  |
| `--radius-md` | 8px  | KPI 卡片、工具栏     |
| `--radius-lg` | 12px | **图表卡片统一圆角** |

### 2.4 字体

| 用途                         | 字号    | 字重 | 颜色             |
| ---------------------------- | ------- | ---- | ---------------- |
| 页面 H1 (tab 名称)           | 20px    | 700  | `--text-primary` |
| 图表卡片标题                 | 15px    | 600  | `--text-primary` |
| Meta 标签 (频率/数据源/单位) | 12px    | 400  | `--text-muted`   |
| 工具栏标题                   | 15px    | 600  | `--text-primary` |
| KPI 数字                     | 22–24px | 700  | `--text-primary` |
| KPI 标签                     | 12px    | 400  | `--text-muted`   |
| 图表内文字                   | 11–12px | 400  | 自带 echarts     |
| 错误/空态文案                | 13px    | 400  | `--text-muted`   |

### 2.5 阴影

| Token         | 用途                 |
| ------------- | -------------------- |
| `--shadow-xs` | 页面级 header 工具栏 |
| `--shadow-sm` | 卡片 hover 提升      |
| `--shadow-md` | 弹窗、放大查看       |

---

## 3. 组件清单

### 3.1 共享组件（迁移到 `src/views/market-analysis/_shared/`）

| 组件 | 职责 | 替换关系 |
| --- | --- | --- |
| `ChartTableCard.vue` | 图表+表格切换、放大、下载、空/错误/加载态 | 替代 `cattle-global/.../ChartTableCard` 与 `macro-analysis/.../ChartTableCard` |
| `EChartsWrapper.vue` | ECharts 生命周期（init/dispose/resize/lazy） | 替代 cattle 现有版本，引入 IntersectionObserver 懒加载 |
| `MarketToolbar.vue` | 页面级工具栏：日期范围 / 切换 tab / 刷新 / 时间戳 | 抽出 macro 与 cattle 的 header 公共部分 |
| `KpiCard.vue` | 单个 KPI 卡片（趋势箭头 + YoY + 单位） | 替代 cattle 的 `KpiCards`，与 macro 的 KPI 视觉一致 |
| `MetaTag.vue` | 频率/数据源/单位三件套 | 替换 cattle 的 `ctc-meta-tag` |
| `EmptyState.vue` | 统一空态：图标 + 文案 + 可选操作 | 替换 `ElEmpty` / `ElResult` 两种风格 |
| `ChartSkeleton.vue` | 骨架屏：高度 + 行数 | 替换分散的 `<ElSkeleton :rows>` |

### 3.2 视觉布局

#### 3.2.1 页面骨架（两个菜单统一）

```
┌────────────────────────────────────────────────────────────┐
│  <MarketToolbar>         (页面顶部固定条)                    │
│  ┌─ Tabs / 国家选择 ─┐  ┌─ 日期范围 ─┐  ┌─ 时间戳 / 刷新 ─┐ │
│  └──────────────────┘  └────────────┘  └─────────────────┘ │
├────────────────────────────────────────────────────────────┤
│  H1: 当前 Tab 名称 + meta               20px / 700          │
├────────────────────────────────────────────────────────────┤
│  <ChartGrid gap=16>                                         │
│  ┌──────────────┐  ┌──────────────┐                         │
│  │  图表卡片     │  │  图表卡片     │   (按列宽自适应)         │
│  └──────────────┘  └──────────────┘                         │
└────────────────────────────────────────────────────────────┘
```

#### 3.2.2 图表卡片内部

```
┌──────────────────────────────────────┐ ← 12px 圆角，1px 边框，16px padding
│  标题 (15px/600)              按钮区  │ ← 标题区在左，按钮区在右，仅 hover 显
│  [频率] [数据源] [单位]              │ ← MetaTag 行，可选
│ ─────────────────────────────────── │
│                                      │
│        ECharts 渲染区域              │ ← 高度 280 / 360 / 400 三档
│        (360px 默认)                  │
│                                      │
└──────────────────────────────────────┘
```

按钮区元素（默认 opacity 0，hover 卡片时 opacity 1）：

- 左上：图表/表格切换图标
- 右上：放大查看图标
- 右上偏左：自定义 slot（个别图表需要导出/设置）

#### 3.2.3 响应式

| 断点       | 行为                                                                |
| ---------- | ------------------------------------------------------------------- |
| ≥ 1200px   | 工具栏一行展示；图表卡片按 12-column grid 自动分列（推荐 6/6 双联） |
| 768–1199px | 工具栏允许换行；图表卡片双联降为单列                                |
| < 768px    | 工具栏全部堆叠；图表卡片 padding 12px、标题 14px、最小高度 260px    |

#### 3.2.4 高度档位

| 类型                   | 高度  |
| ---------------------- | ----- |
| 双联对比图             | 280px |
| 单图（折线/柱状/堆叠） | 360px |
| K线/热力图/全球对比    | 400px |
| 移动端最小             | 260px |

---

## 4. 状态体系

### 4.1 三态分明

| 状态 | 触发 | 表现 | 操作 |
| --- | --- | --- | --- |
| **加载中** | 初次加载 / 切 tab | `<ChartSkeleton :rows="4" />` | 不可交互 |
| **空数据** | 接口成功但无数据 | `<EmptyState text="暂无数据" />` | 显示提示 |
| **加载失败** | 4xx/5xx | `<EmptyState type="error" text="数据加载失败"> <el-button>重试</el-button> </EmptyState>` | 提供 retry |

> 不再使用 `ElResult` 组件（视觉过重、跟主题不融合）。

### 4.2 KPI 联动规则

- 点击 KPI → 同页其它图表可通过 `chartEvents` 接收高亮键
- 当前选中 KPI 加 `--art-primary` 1px inset + `--art-primary-10` 背景
- 再次点击同一 KPI 取消选中

---

## 5. 懒加载策略

- 图表进入视口 200px 范围才执行 `echarts.init`
- 一次性触发，加载后立即 `disconnect`
- `option` 变化 → 仅 `setOption`（不重新 init）
- 父容器 ResizeObserver → `chart.resize()`
- `v-show` 切换 → 下次 `onMounted` 时检测高度，重试 init

---

## 6. 导出与放大

- 放大弹窗 85% 宽 / 70vh 高 / 顶部 4vh
- 弹窗内提供：
  - **下载图片 (PNG 2x)** — 来自 `chart.getDataURL`
  - **下载数据 (CSV)** — 来自表格反向解析
  - **关闭**
- 单图表下载：点击卡片右上角放大按钮进入弹窗
- 整页下载：保留 macro-analysis 现有 `html2canvas + jsPDF` 工具栏

---

## 7. 不允许的写法（铁律）

- ❌ 任何文件硬编码 `16px` / `#5B8DEF` / `border-radius: 12px`
- ❌ 任何文件用 ElResult 作为空态
- ❌ 在卡片内再嵌套 Card
- ❌ 标题 + 切换按钮在卡片内部常驻（必须 hover 显隐）
- ❌ 用 grid 代替 flex 做容器高度分配
- ❌ 页面级 padding > 16px（移动端可放宽到 12px）

---

## 8. 验收清单

- [ ] 两个菜单的图表卡片外框（圆角/边框/背景/阴影/间距）100% 一致
- [ ] 切换/放大按钮在两菜单下表现一致（hover 显隐 + 位置）
- [ ] KPI 卡片视觉、字号、趋势色、激活态一致
- [ ] 加载/空/错 三态在两菜单下视觉一致
- [ ] 暗色模式下两菜单颜色无硬编码残留
- [ ] 移动端 (375px) 工具栏自动堆叠、图表 ≥260px
- [ ] 滚动长页时图表按视口懒加载
- [ ] 颜色对比 ≥ 4.5:1（WCAG AA）
