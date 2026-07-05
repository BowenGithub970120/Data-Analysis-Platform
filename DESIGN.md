# Art Data Platform — Design System

> **当前版本**：3.0.1（唯一真相源：仓库根目录 `VERSION` 文件）
> **DESIGN.md v2.1.0** | 基于 awesome-design-md 规范
> 数据分析平台设计系统 | 参考 Linear + Supabase + Stripe 风格融合
> 本文档供 AI 编程代理（Cursor/Claude Code）直接消费
> **唯一真相来源：`src/assets/styles/core/tailwind.css :root`**

---

## 1. Visual Theme & Atmosphere

**设计哲学**：数据驱动、精确克制、专业可信。设计服务于数据可视化，让数字说话，界面本身保持低调但精细的质感。

**视觉基调**：专业量化分析工具，兼具金融级严谨与开发者工具的现代感

**核心视觉特征**：
- **数据优先** — 界面为数据可视化服务，UI 元素退居背景层
- **克制的色彩** — 主色冷静专业，语义色（涨跌）精准传递金融信息
- **微质感** — 细边框 + 浅阴影 + 半透明层叠，不做重阴影
- **精确排版** — 中文正文 + 等宽数据字号的混合体系
- **暗色优先** — 暗色模式为首要设计目标（数据大屏/长时间盯盘场景）

**光影质感情向**：
- 亮色模式：纯扁平 + 极微阴影（0-4px blur）
- 暗色模式：多层半透明表面 + 微弱发光效果（glow）

**暗色模式实现**：统一使用 `.dark` 选择器（挂载于 `<html>` 元素），**禁止**自定义 `.theme-dark` 等独立暗色类名。

---

## 2. Color Palette & Roles

> ⚠️ **所有颜色以本节和 `tailwind.css :root` 为准。本节数值与 `tailwind.css` 严格同步，若发现不一致，以 `tailwind.css` 为准并同步更新本文档。**

### Primary Colors

| Role | CSS Variable | Light Value | Dark Value | Usage |
|------|-------------|-------------|------------|-------|
| Primary | `--art-primary` | `oklch(0.70 0.23 260)` ≈ `#5B8DEF` | 同 Light | 主按钮、链接、选中态 |
| Primary Dark | `--primary-dark` | `oklch(0.58 0.23 260)` ≈ `#3B6FD4` | 同 Light | 主色 Hover/Active 深色变体 |
| Secondary | `--art-secondary` | `oklch(0.72 0.19 231.6)` ≈ `#5DA3E8` | 同 Light | 次要强调、辅助色 |

### Surface & Background

| Role | CSS Variable | Light HEX | Dark HEX | Usage |
|------|-------------|-----------|----------|-------|
| Page Background | `--default-bg-color` / `--bg-base` | `#fafbfc` | `#070707` | 页面底层背景 |
| Card / Box | `--default-box-color` | `#ffffff` | `#161618` | 卡片、面板、表格区 |
| Panel Background | `--bg-panel` | `#f2f4f5` (gray-200) | `#17171c` | 分组面板背景 |
| Brand White/Black | `--art-color` | `#ffffff` | `#000000` | 最高/最低亮色 |

### Neutral / Gray Scale

灰阶在暗色模式下自动反转，使用 CSS 变量即可自动适配。

| Token | CSS Variable | Light HEX | Dark HEX | Usage |
|-------|-------------|-----------|----------|-------|
| gray-100 | `--art-gray-100` | `#f9fafb` | `#110f0f` | 最浅背景 |
| gray-200 | `--art-gray-200` | `#f2f4f5` | `#17171c` | 面板背景 |
| gray-300 | `--art-gray-300` | `#e6eaeb` | `#393946` | 边框/分割 |
| gray-400 | `--art-gray-400` | `#dbdfe1` | `#505062` | 禁用边框 |
| gray-500 | `--art-gray-500` | `#949eb7` | `#73738c` | 占位符文字 |
| gray-600 | `--art-gray-600` | `#7987a1` | `#8f8fa3` | 辅助文字 |
| gray-700 | `--art-gray-700` | `#4d5875` | `#ababba` | 次级文字 |
| gray-800 | `--art-gray-800` | `#383853` | `#c7c7d1` | 主要文字 |
| gray-900 | `--art-gray-900` | `#323251` | `#e3e3e8` | 标题/强调文字 |

### Semantic Text Colors

| Token | CSS Variable | References | Usage |
|-------|-------------|------------|-------|
| Text Primary | `--text-primary` | `var(--art-gray-900)` | 主文字 |
| Text Secondary | `--text-secondary` | `var(--art-gray-700)` | 次级文字 |
| Text Muted | `--text-muted` | `var(--art-gray-600)` | 弱化文字 |
| Text Faint | `--text-faint` | `var(--art-gray-500)` | 极弱文字 |
| Text Inverse | `--text-inverse` | `#ffffff` (light) / `#0a0a0f` (dark) | 反色文字 |

### Surface & Borders

| Role | CSS Variable | Light | Dark |
|------|------------|-------|------|
| Card Border | `--art-card-border` | `rgba(0,0,0,0.08)` | `rgba(255,255,255,0.08)` |
| Default Border | `--default-border` | `#e2e8ee` | `rgba(255,255,255,0.10)` |
| Dashed Border | `--default-border-dashed` | `#dbdfe9` | `#363843` |

### Interactive States

| Role | CSS Variable | Light HEX | Dark HEX | Usage |
|------|-------------|-----------|----------|-------|
| Hover | `--art-hover-color` | `#edeff0` | `#252530` | 全局 hover 背景 |
| Active | `--art-active-color` | `#f2f4f5` | `#202226` | 全局 active/pressed 背景 |
| El Active | `--art-el-active-color` | `#f2f4f5` | `#2e2e38` | Element Plus 选中态 |

### Semantic Colors

| Role | CSS Variable | OKLCH | Approx. HEX | Usage |
|------|------------|-------|-------------|-------|
| Success (涨) | `--art-success` | `oklch(0.78 0.17 166.1)` | `#22C55E` | 上涨/盈利/成功 |
| Warning | `--art-warning` | `oklch(0.78 0.14 75.5)` | `#F59E0B` | 警告/注意 |
| Error (跌) | `--art-error` | `oklch(0.73 0.15 25.3)` | `#EF4444` | 下跌/亏损/错误 |
| Danger | `--art-danger` | `oklch(0.68 0.22 25.3)` | `#DC2626` | 危险操作 |
| Info | `--art-info` | `oklch(0.58 0.03 254.1)` | `#3B82F6` | 信息提示 |

**涨跌规则（A股习惯：红涨绿跌）**：
- `up` / `.profit` → `--art-error`（红色）
- `down` / `.loss` → `--art-success`（绿色）

### Shadow Colors

| Shadow Level | Light Mode | Dark Mode |
|-------------|-----------|-----------|
| xs | `rgba(0,0,0,0.04)` | `rgba(0,0,0,0.30)` |
| sm | `rgba(0,0,0,0.06)` | `rgba(0,0,0,0.40)` |
| md | `rgba(0,0,0,0.08)` | `rgba(0,0,0,0.45)` |
| lg | `rgba(0,0,0,0.10)` | `rgba(0,0,0,0.50)` |
| xl | `rgba(0,0,0,0.12)` | `rgba(0,0,0,0.55)` |
| glow-blue | — | `oklch(0.70 0.23 260 / 0.30)` |
| glow-green | — | `oklch(0.78 0.17 166.1 / 0.30)` |

### Chart Palette

| Index | Variable | HEX | Usage |
|-------|----------|-----|-------|
| 1 | `$chart-1` | `#378add` | 蓝 — 主系列 |
| 2 | `$chart-2` | `#1d9e75` | 绿 |
| 3 | `$chart-3` | `#f59e0b` | 橙 |
| 4 | `$chart-4` | `#8b5cf6` | 紫 |
| 5 | `$chart-5` | `#ef4444` | 红 |
| 6 | `$chart-6` | `#06b6d4` | 青 |
| 7 | `$chart-7` | `#ec4899` | 粉 |
| 8 | `$chart-8` | `#6366f1` | 靛 |

### Quant Module Tokens（量化模块专用，可选命名空间）

当需要与全局 `--art-*` 区分时使用 `--quant-*`。默认情况下量化组件直接使用 `--art-*` 令牌。

| Token | Value | Usage |
|-------|-------|-------|
| `--quant-btn-bg` | `rgba(91,141,239,0.15)` | 量化模块按钮背景 |
| `--quant-btn-border` | `rgba(91,141,239,0.40)` | 量化模块按钮边框 |
| `--quant-input-bg` | `rgba(255,255,255,0.04)` | 量化模块输入框背景 |

---

## 3. Typography Rules

### Font Family

```css
--font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
--font-mono: 'JetBrains Mono', 'Fira Code', 'Consolas', monospace;
--font-chinese: 'PingFang SC', 'Microsoft YaHei', 'Noto Sans SC', sans-serif;
--font-display: 'Bahnschrift', 'Segoe UI Variable Display', 'Aptos Display', sans-serif;
```

- **正文/UI**：`Inter`（拉丁）+ `PingFang SC`（中文）混合栈
- **数据/代码**：`JetBrains Mono` 等宽字体，确保数字列对齐
- **大屏展示**：`Bahnschrift` / `Segoe UI Variable Display`，用于 KPI 数值

### Type Scale

| Level | Name | Size (px / rem) | Weight | Line Height | Letter Spacing | Usage |
|-------|------|-----------------|--------|-------------|----------------|-------|
| H0 | Display Hero | 30 / 1.875rem | 800 | 1.1 | -0.02em | 页面主标题 |
| H1 | Heading 1 | 24 / 1.5rem | 700 | 1.25 | -0.01em | 区块标题 |
| H2 | Heading 2 | 20 / 1.25rem | 600 | 1.3 | 0 | 卡片标题 |
| H3 | Heading 3 | 18 / 1.125rem | 600 | 1.4 | 0 | 小标题 |
| P | Body | 16 / 1rem | 400 | 1.5 | 0 | 正文 |
| P-sm | Body Small | 14 / 0.875rem | 400 | 1.5 | 0 | 次级正文 |
| S | Caption | 13 / 0.8125rem | 400 | 1.5 | 0 | 说明文字 |
| XS | Overline | 12 / 0.75rem | 700 | 1.25 | 0.12em | UPPERCASE标签 |
| N | Nano | 11 / 0.6875rem | 400 | 1.4 | 0 | 表格标注 |

### Data Type Scale（等宽数字，固定字号）

```css
/* 所有数据字号必须包含 tabular-nums */
.data-xl { font-size: 24px; font-weight: 700; font-variant-numeric: tabular-nums; }
.data-lg { font-size: 20px; font-weight: 600; font-variant-numeric: tabular-nums; }
.data-md { font-size: 16px; font-weight: 500; font-variant-numeric: tabular-nums; }
.data-sm { font-size: 14px; font-weight: 500; font-variant-numeric: tabular-nums; }
.data-xs { font-size: 12px; font-weight: 400; font-variant-numeric: tabular-nums; }
```

| Level | Size (px / rem) | Weight | Usage |
|-------|-----------------|--------|-------|
| Data-XL | 24 / 1.5rem | 700 | KPI 大数值 |
| Data-L | 20 / 1.25rem | 600 | 重要数据 |
| Data-M | 16 / 1rem | 500 | 表格数值（默认） |
| Data-S | 14 / 0.875rem | 500 | 紧凑表格 |
| Data-XS | 12 / 0.75rem | 400 | 迷你表格/标注 |

### 设计哲学

- **标题字体**：字重阶梯递减（800→700→600），保持节奏感
- **数据字体**：等宽数字 + `font-variant-numeric: tabular-nums` 确保列对齐
- **数据字号固定 px**：不使用 fluid 缩放，避免表格列宽漂移
- **中文混排**：`Inter` 覆盖拉丁字符，系统字体栈覆盖中文字符
- **最小字号**：中文字号不低于 12px（`0.75rem`），保证可读性
- **移动端标题缩放**：`h1` 从 30px 降至 24px，`h2` 从 24px 降至 20px（via fluid-typography.scss）

---

## 4. Component Stylings

### Buttons

#### Primary Button
```css
.art-btn-primary {
  background: var(--art-primary);
  color: #ffffff;
  border: 1px solid transparent;
  border-radius: 8px;
  padding: 8px 20px;
  height: 36px;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 150ms ease;
}
.art-btn-primary:hover {
  background: var(--primary-dark);
  transform: translateY(-1px);
  box-shadow: 0 2px 8px oklch(0.70 0.23 260 / 0.30);
}
.art-btn-primary:active {
  transform: scale(0.98);
}
.art-btn-primary:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  transform: none;
}
.art-btn-primary:focus-visible {
  outline: 2px solid oklch(0.70 0.23 260 / 0.50);
  outline-offset: 2px;
}
```

#### Secondary Button
```css
.art-btn-secondary {
  background: transparent;
  color: var(--art-gray-800);
  border: 1px solid var(--art-gray-300);
  border-radius: 8px;
  padding: 8px 20px;
  height: 36px;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 150ms ease;
}
.art-btn-secondary:hover {
  background: var(--art-hover-color);
  border-color: var(--art-gray-500);
}
```

#### Ghost Button
```css
.art-btn-ghost {
  background: transparent;
  color: var(--art-gray-700);
  border: 1px solid transparent;
  border-radius: 8px;
  padding: 6px 14px;
  height: 32px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 150ms ease;
}
.art-btn-ghost:hover {
  background: var(--art-hover-color);
  color: var(--art-gray-900);
}
```

#### Danger Button
```css
.art-btn-danger {
  background: var(--art-danger);
  color: #ffffff;
  border: 1px solid transparent;
  border-radius: 8px;
  padding: 8px 20px;
  height: 36px;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 150ms ease;
}
.art-btn-danger:hover {
  opacity: 0.90;
  box-shadow: 0 2px 8px oklch(0.68 0.22 25.3 / 0.30);
}
```

#### Quant Module Button（量化专用 — 半透明背景 + 彩色边框）
```css
.quant-btn {
  background: rgba(91, 141, 239, 0.15);
  border: 1px solid rgba(91, 141, 239, 0.40);
  color: var(--art-primary);
  border-radius: 8px;
  padding: 7px 18px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 150ms ease;
}
.quant-btn:hover {
  background: rgba(91, 141, 239, 0.28);
  border-color: rgba(91, 141, 239, 0.60);
}
```

### Cards

```css
.art-card {
  background: var(--default-box-color);
  border: 1px solid var(--art-card-border);
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.04), 0 1px 2px -1px rgba(0, 0, 0, 0.06);
  transition: box-shadow 200ms ease, transform 200ms ease;
}

/* Glass card (dark mode enhanced) */
.glass-card {
  background: var(--default-box-color);
  border: 1px solid var(--art-card-border);
  border-radius: var(--radius-lg, 12px);
  box-shadow: var(--shadow-sm);
}
.dark .glass-card {
  background: rgba(255, 255, 255, 0.04);
  border-color: rgba(255, 255, 255, 0.08);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
}

/* Card with hover lift */
.art-card-lift:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
}
```

### Inputs

```css
.art-input {
  background: var(--default-box-color);
  border: 1px solid var(--default-border);
  border-radius: 8px;
  padding: 7px 12px;
  height: 36px;
  font-size: 14px;
  color: var(--art-gray-900);
  outline: none;
  transition: border-color 150ms ease, box-shadow 150ms ease;
}
.art-input:focus {
  border-color: var(--art-primary);
  box-shadow: 0 0 0 3px oklch(0.70 0.23 260 / 0.15);
}
.art-input::placeholder {
  color: var(--art-gray-500);
  font-size: 14px;
}
.art-input:disabled {
  background: var(--art-gray-200);
  color: var(--art-gray-500);
  cursor: not-allowed;
}

/* Quant module variant */
.quant-input {
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 8px;
  padding: 7px 10px;
  font-size: 13px;
  color: var(--art-gray-900);
}
.quant-input:focus {
  border-color: var(--art-primary);
  background: rgba(255, 255, 255, 0.07);
}
```

### Navigation (Sidebar)

```css
.art-sidebar {
  width: 220px;
  background: var(--default-box-color);
  border-right: 1px solid var(--art-card-border);
  transition: width 300ms ease;
}
.art-sidebar.is-collapsed {
  width: 64px;
}

/* Menu item */
.art-menu-item {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 44px;
  padding: 0 16px;
  margin: 2px 8px;
  border-radius: 8px;
  font-size: 14px;
  color: var(--art-gray-700);
  cursor: pointer;
  transition: all 150ms ease;
}
.art-menu-item:hover {
  background: var(--art-hover-color);
  color: var(--art-gray-900);
}
.art-menu-item.is-active {
  background: oklch(0.70 0.23 260 / 0.10);
  color: var(--art-primary);
  font-weight: 600;
}
```

### Badges / Tags

```css
.art-badge {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 500;
}

/* Variants */
.art-badge-default  { background: var(--art-gray-200); color: var(--art-gray-700); }
.art-badge-primary  { background: oklch(0.70 0.23 260 / 0.12); color: var(--art-primary); }
.art-badge-success  { background: oklch(0.78 0.17 166.1 / 0.12); color: var(--art-success); }
.art-badge-warning  { background: oklch(0.78 0.14 75.5 / 0.12);  color: var(--art-warning); }
.art-badge-danger   { background: oklch(0.73 0.15 25.3 / 0.12);  color: var(--art-error); }

/* Notification dot */
.art-badge-dot {
  width: 6px;
  height: 6px;
  padding: 0;
  background: #ff3860;
  border-radius: 50%;
  animation: breathe 1.5s ease-in-out infinite;
}
```

### Modals / Dialogs

```css
.art-modal-overlay {
  position: fixed;
  inset: 0;
  z-index: 1040;
  background: rgba(0, 0, 0, 0.45);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
}

.art-modal {
  background: var(--default-box-color);
  border: 1px solid var(--art-card-border);
  border-radius: 12px;
  box-shadow:
    0 20px 25px -5px rgba(0, 0, 0, 0.10),
    0 8px 10px -6px rgba(0, 0, 0, 0.08);
  padding: 24px;
  max-width: 560px;
  width: calc(100% - 48px);
  animation: dialog-open 0.3s cubic-bezier(0.32, 0.14, 0.15, 0.86);
}

@keyframes dialog-open {
  from { opacity: 0; transform: scale(0.92) translateY(8px); }
  to   { opacity: 1; transform: scale(1) translateY(0); }
}
```

### Table / Data Grid

```css
/* 表格行基础样式 */
.art-table-row {
  font-family: 'JetBrains Mono', 'Fira Code', monospace;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
  color: var(--art-gray-800);
  transition: background 150ms ease;
}
.art-table-row:hover {
  background: var(--art-hover-color);
}

/* 涨跌色列 */
.art-table-row .cell-up   { color: var(--art-error); }   /* A股红涨 */
.art-table-row .cell-down { color: var(--art-success); }  /* A股绿跌 */
```

---

## 5. Layout Principles

### Spacing System（4px 基数）

| Token | Value (px) | Value (rem) | Usage |
|-------|-----------|-------------|-------|
| `space-1` | 4px | 0.25rem | 图标与文字间距 |
| `space-2` | 8px | 0.5rem | 内联元素间距 |
| `space-3` | 12px | 0.75rem | 表单组间距、卡片小内边距 |
| `space-4` | 16px | 1rem | 标准卡片内边距、网格间距 |
| `space-5` | 20px | 1.25rem | 页面内容内边距 |
| `space-6` | 24px | 1.5rem | 区块间距、卡片大内边距 |
| `space-8` | 32px | 2rem | 大区块间距 |
| `space-12` | 48px | 3rem | 页面顶部留白 |
| `space-16` | 64px | 4rem | Hero 区域留白 |

### Grid System

```css
/* 12 列网格 */
.grid-12 {
  display: grid;
  grid-template-columns: repeat(12, 1fr);
  gap: 16px; /* space-4 */
}

/* 量化分析常用 3 列布局 */
.quant-grid-3 {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}
```

### Container & Section

| Property | Desktop (≥1280px) | Tablet (768-1279px) | Mobile (<768px) |
|----------|-------------------|---------------------|-----------------|
| Content max-width | `1440px` | `100%` | `100%` |
| Content padding | `32px` | `24px` | `16px` |
| Section gap | `24px` | `20px` | `16px` |
| Card padding | `20px` | `16px` | `12px` |

### 留白哲学

- **呼吸感优先**：内容区固定 20px 内边距，不挤压数据展示
- **卡片间距**：默认 16px，密集数据场景可用 10px
- **侧边栏**：220px 默认宽，64px 折叠态，为内容区留出充足空间
- **顶部工具区**：sticky 定位 + 12px 内边距，始终可见但不侵占内容区
- **使用 Tailwind gap 控制间距**：禁止手动 `margin` 推间距，统一用 `gap-*`

---

## 6. Depth & Elevation

### Shadow System

| Level | CSS Variable | CSS box-shadow | Z-Index Context | Usage |
|-------|-------------|----------------|-----------------|-------|
| 0 | — | `none` | 0 | Flat elements |
| 1 | `--shadow-xs` | `0 1px 2px 0 rgba(0,0,0,0.04)` | — | Subtle surface |
| 2 | `--shadow-sm` | `0 1px 3px 0 rgba(0,0,0,0.06), 0 1px 2px -1px rgba(0,0,0,0.06)` | — | Cards, panels |
| 3 | `--shadow-md` | `0 4px 12px -2px rgba(0,0,0,0.08), 0 2px 4px -2px rgba(0,0,0,0.06)` | — | Elevated cards |
| 4 | `--shadow-lg` | `0 12px 24px -4px rgba(0,0,0,0.10), 0 4px 8px -4px rgba(0,0,0,0.08)` | — | Modals, popovers |
| 5 | `--shadow-xl` | `0 20px 32px -6px rgba(0,0,0,0.12), 0 8px 16px -6px rgba(0,0,0,0.08)` | — | Drawers, full modals |

**Dark Mode Shadow Intensities**（暗色模式下阴影更深）：

| Level | Dark box-shadow |
|-------|----------------|
| xs-dark | `0 1px 2px 0 rgba(0,0,0,0.30)` |
| sm-dark | `0 1px 3px 0 rgba(0,0,0,0.40)` |
| md-dark | `0 4px 12px -2px rgba(0,0,0,0.45), 0 2px 4px -2px rgba(0,0,0,0.35)` |
| lg-dark | `0 12px 24px -4px rgba(0,0,0,0.50), 0 4px 8px -4px rgba(0,0,0,0.40)` |
| xl-dark | `0 20px 32px -6px rgba(0,0,0,0.55), 0 8px 16px -6px rgba(0,0,0,0.45)` |

**Glow Effects**（暗色模式专属）：

```css
.dark .glow-blue  { box-shadow: 0 0 20px -5px oklch(0.70 0.23 260 / 0.30); }
.dark .glow-green { box-shadow: 0 0 20px -5px oklch(0.78 0.17 166.1 / 0.30); }
```

### Surface Layers

```
Background  →  --default-bg-color       (z: 0,  page background)
Surface     →  --default-box-color       (z: 1,  cards, panels)
Elevated    →  --default-box-color + shadow-md (z: 2,  hover cards, dropdowns)
Overlay     →  rgba(0,0,0,0.45) + blur   (z: 3,  modal backdrop)
Modal       →  --default-box-color + shadow-xl (z: 4,  dialogs)
```

### Z-Index Scale

```css
--z-dropdown: 1000;
--z-sticky: 1020;
--z-fixed: 1030;
--z-modal-backdrop: 1040;
--z-modal: 1050;
--z-popover: 1060;
--z-tooltip: 1070;
```

### Backdrop Effects

```css
/* Dark mode glass card */
.dark .glass-card {
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
}

/* Modal backdrop */
.art-modal-overlay {
  backdrop-filter: blur(4px);
  -webkit-backdrop-filter: blur(4px);
}
```

---

## 7. Do's and Don'ts

### ✅ Do's

1. **始终使用 CSS 变量引用颜色** — `var(--art-primary)` / `text-g-800` / `bg-primary`，禁止硬编码 `#xxxxxx`
2. **涨跌色遵循 A 股习惯** — `.up` 用 `--art-error`（红涨），`.down` 用 `--art-success`（绿跌）
3. **数据字号用固定 px** — 表格数字用 `font-variant-numeric: tabular-nums`，不做 fluid 缩放
4. **Tailwind 做布局，SCSS 做主题** — 布局/间距/尺寸用 Tailwind class，动画/主题覆盖用 SCSS
5. **统一使用 `.dark` 暗色选择器** — 暗色模式通过 `<html class="dark">` 全局控制，禁止自定义 `.theme-dark` 等独立暗色类名
6. **触摸目标 ≥ 44px** — 移动端所有交互元素最小 44×44px
7. **所有交互元素必须有 `:focus-visible` 样式** — 键盘导航用户必须能看到焦点指示
8. **修改颜色令牌只改 `tailwind.css :root`** — 一处修改，全局同步
9. **卡片圆角统一 12px** — 特殊组件（按钮/输入框）用 8px，不要混用多套圆角
10. **过渡动画统一时长** — fast: 150ms, normal: 300ms, slow: 500ms

### ❌ Don'ts

1. **勿硬编码色值** — 禁止 `color: #0f172a`、`background: #64748b`、`bg-[#3b82f6]` 等硬编码
2. **勿在 `scoped style` 中用 `@apply` 大量 Tailwind** — 直接写在模板 class 属性中
3. **勿用 SCSS 写 Flexbox/Grid 布局** — 交给 Tailwind `flex`、`grid`、`gap-4` 等
4. **勿自定义 `box-shadow` 值** — 使用 CSS 变量 `var(--shadow-sm/md/lg)`
5. **勿覆盖 Element Plus 组件的结构类** — 仅覆盖颜色/圆角等视觉属性
6. **勿在亮色模式下使用 `backdrop-filter`** — 仅暗色模式的 glass-card 使用
7. **勿使用自定义暗色类名** — `<html class="dark">` 是唯一入口，禁止 `.theme-dark`、`.is-dark` 等
8. **勿在组件内通过 JS 判断暗色模式来切换硬编码色值** — 应依赖 CSS 变量自动适配
9. **勿忽略 `focus-visible` 样式** — 所有交互元素必须有关键盘焦点指示
10. **勿滥用 `!important`** — 仅在覆盖 Element Plus 第三方库样式时使用

---

## 8. Responsive Behavior

### Breakpoints

| Name | Width | Target | Layout Behavior |
|------|-------|--------|-----------------|
| `xs` | `< 480px` | 超小手机 | 卡片化表格，单列布局 |
| `sm` | `≥ 480px` | 大手机 | 两列网格，紧凑间距 |
| `md` | `≥ 768px` | 平板 | 侧边栏固定左侧 |
| `ml` | `≥ 960px` | 小平板/小桌面 | 量化组件三列布局启用 |
| `lg` | `≥ 1024px` | 笔记本 | 标准桌面布局 |
| `xl` | `≥ 1280px` | 大桌面 | 最大内容宽度 1440px |
| `2xl` | `≥ 1536px` | 超大屏 | 宽松留白 |
| `sidebar-collapse` | `1180px` | 侧边栏折叠 | 自动折叠侧边栏 |

### Touch Targets

```css
--touch-target-min: 44px;          /* WCAG 2.5.8 最低标准 */
--touch-target-comfortable: 48px;  /* Material Design 推荐 */
--touch-target-spacing: 8px;       /* 触摸目标最小间距 */
```

移动端（`< 768px`）规则：
- 所有 `.el-button` 最小高度 44px
- 图标按钮通过 `::after` 伪元素扩展触摸区
- 表格操作列改用下拉菜单而非行内按钮

### Content Reflow Strategy

| Breakpoint | Sidebar | Page Content | Cards |
|-----------|---------|-------------|-------|
| `< 768px` | 固定覆盖层（fixed overlay） | padding: 16px | 100% 宽度，堆叠 |
| `768-1024px` | 侧边栏 220px | padding: 24px | 2列 |
| `1024-1280px` | 侧边栏 220px | padding: 24px，max-width: 100% | 3列 |
| `> 1280px` | 侧边栏 220px | padding: 32px，max-width: 1440px | 3-4列 |

### Font Scaling

- **Fluid Typography**：标题 `h1-h4` 在 320px-1280px 视口范围内线性缩放（via `fluid-typography.scss`）
- **数据字号**：始终固定 `px` 值，不使用 fluid 缩放
- **中文最小字号**：不低于 12px（`0.75rem`），保证可读性
- **移动端标题**：`h1` 从 30px 降至 24px，`h2` 从 24px 降至 20px

### 动画性能

| Duration | Token | Usage |
|----------|-------|-------|
| 150ms | `$transition-fast` | 微交互（hover、focus、toggle） |
| 300ms | `$transition-normal` | 标准过渡（sidebar、modal、route） |
| 500ms | `$transition-slow` | 主题切换、大型面板 |

- 所有动画使用 `transform` 和 `opacity` 实现，避免触发 layout
- 暗色模式主题切换使用 `theme-change.scss` + `theme-animation.scss`

---

## 9. Agent Prompt Guide

### Quick Reference

```yaml
Project: ART 数据分析平台 (Data Analysis Platform)
Framework: Vue 3 + TypeScript + Element Plus + Tailwind CSS v4
Design Tokens: CSS variables defined in src/assets/styles/core/tailwind.css :root
SCSS Bridge: src/assets/styles/core/variables.scss (bridges CSS variables)
Style Convention: docs/style-convention.md (Tailwind for layout, SCSS for theme)
Primary Color: oklch(0.70 0.23 260) ≈ #5B8DEF
Primary Dark: oklch(0.58 0.23 260) ≈ #3B6FD4
Font: Inter + PingFang SC / JetBrains Mono (mono)
Spacing Base: 4px (0.25rem)
Border Radius: 8px (buttons/inputs), 12px (cards), 6px (badges)
Card Radius: 12px
Page Max Width: 1440px
Sidebar: 220px (default) / 64px (collapsed)
Dark Mode: html.dark (single entry point)
Focus Ring: 2px solid oklch(0.70 0.23 260 / 0.50), offset 2px
Animation: 150ms fast / 300ms normal / 500ms slow — transform + opacity only
```

### Tailwind Token Mapping

| Token Class | CSS Variable | Example Usage |
|------------|-------------|---------------|
| `text-g-900` | `var(--art-gray-900)` | 标题/强调文字 |
| `text-g-800` | `var(--art-gray-800)` | 主要文字 |
| `text-g-700` | `var(--art-gray-700)` | 次级文字 |
| `text-g-600` | `var(--art-gray-600)` | 辅助文字 |
| `text-g-500` | `var(--art-gray-500)` | 占位符/弱化文字 |
| `bg-primary` | `var(--art-primary)` | 主色背景 |
| `bg-box` | `var(--default-box-color)` | 卡片/面板背景 |
| `bg-g-200` | `var(--art-gray-200)` | 浅灰背景 |
| `bg-hover-color` | `var(--art-hover-color)` | Hover 背景 |
| `border-g-300` | `var(--art-gray-300)` | 常用边框 |
| `text-primary` / `text-error` / `text-success` / `text-warning` | 语义色 | 语义色文字 |

### Component Prompts

以下 Prompt 可直接用于 AI 编程代理生成 UI 组件：

**Prompt 1 — Art Card 卡片**
```
生成一个 Vue 3 卡片组件，严格使用 CSS 变量：
- background: var(--default-box-color)，使用 bg-box 或直接引用
- border: 1px solid var(--art-card-border)
- border-radius: 12px
- padding: 20px
- box-shadow: var(--shadow-sm)
- hover 时上移 2px + var(--shadow-md)
- 使用 Tailwind class 做内部布局
- 支持暗色模式自动切换（不写 .dark 覆盖，完全依靠 CSS 变量）
```

**Prompt 2 — Primary Button**
```
生成 Vue 3 按钮组件 Primary 变体：
- background: var(--art-primary) 即 bg-primary
- 文字: #ffffff, 14px, font-weight 500
- 高度: 36px, padding: 8px 20px, border-radius: 8px
- hover: var(--primary-dark) + box-shadow 蓝色光晕
- active: scale(0.98)
- disabled: opacity 0.45, cursor not-allowed
- focus-visible: 2px solid 主色半透明 outline
- 必须包含 Tailwind class: active:scale-98
```

**Prompt 3 — 数据表格行**
```
生成表格数据行组件：
- 字号: 14px, font-family: JetBrains Mono
- font-variant-numeric: tabular-nums 确保列对齐
- 文字色: var(--text-primary) 即 text-g-800
- hover 背景: var(--art-hover-color) 即 bg-hover-color
- 涨跌色: .cell-up → text-error（红涨），.cell-down → text-success（绿跌）
- 移动端 (<768px): 表格变为卡片式布局，每行独立卡片
```

**Prompt 4 — 页面 Hero 区**
```
生成页面顶部 Hero 区域：
- eyebrow: 12px, 700 weight, 0.12em letter-spacing, uppercase, color: primary
- 标题: 30px, 800 weight, line-height 1.1, color: text-g-900
- 描述: 14px, color: text-g-600, line-height 1.7
- 操作按钮区: 右侧对齐，使用 Primary variant
- 容器: glass-card class（暗色模式自动毛玻璃）
- 不需要写 .dark 覆盖，完全依靠 glass-card + CSS 变量
```

**Prompt 5 — 全局搜索框**
```
生成搜索输入框：
- 圆角: 8px
- 边框: 1px solid var(--default-border)
- 高度: 36px
- focus: border-color → var(--art-primary) + box-shadow ring (3px 主色 15%)
- placeholder: var(--art-gray-500) / text-g-500
- 左侧搜索图标 16px
- 支持快捷键 Cmd+K 唤起
- 背景: var(--default-box-color)
```

**Prompt 6 — 通知徽章**
```
生成通知徽章组件：
- 圆点模式: 6px, background #ff3860, border-radius 50%, 呼吸动画
- 文字模式: min-width 20px, height 18px, background #fd4e4e, 白色文字 10px
- 定位: position absolute, top 0, right 0
- 呼吸动画: opacity 0.7↔1, scale 1↔1.1, 1.5s ease-in-out infinite
```

### Iteration Guide

AI 生成 UI 时的迭代建议：

1. **先用 Tailwind class 完成布局** — 确认 flex/grid/间距/尺寸正确后，再处理颜色和主题
2. **颜色必须经过 CSS 变量** — 用 `text-g-900` 而非 `text-[#323251]`，用 `bg-primary` 而非 `bg-[#5B8DEF]`
3. **暗色模式零代码适配** — 只要用了 CSS 变量（`--art-*` / `--text-*` / `--bg-*`），暗色模式自动生效，不需要写 `.dark` 覆盖
4. **数据表格列对齐** — 必须 `font-variant-numeric: tabular-nums` + `JetBrains Mono`
5. **涨跌色 A 股习惯** — 红涨（`text-error`）绿跌（`text-success`）
6. **触摸目标检查** — 移动端所有交互元素 ≥ 44px，间距 ≥ 8px
7. **不要引入新的暗色类名** — 只用 `<html class="dark">` 控制，组件内不要自己判断暗色
8. **动画只用 transform + opacity** — 避免 `height`/`width`/`top`/`left` 动画触发 layout
9. **卡片圆角统一 12px** — 按钮/输入框用 8px，不要出现 10px/14px 等非标准圆角
10. **过渡时长统一** — 微交互 150ms，标准过渡 300ms，主题切换 500ms
11. **必须包含 `:focus-visible`** — 所有可交互元素都要有键盘焦点环（全局 `:focus-visible` 已在 app.scss 中定义基础样式）
12. **间距用 Tailwind gap** — 不要用 `margin` 手动推，用 `gap-4` / `space-y-4` 统一控制，间距值使用 `space-*` 系统（4/8/12/16/20/24/32/48/64px）

---

## Appendix A: 设计系统文件地图

```
src/assets/styles/
├── core/
│   ├── tailwind.css          ← ★ 唯一真相来源：@theme + :root + 工具类
│   ├── variables.scss        ← SCSS 桥接层（$art-* 全引用 CSS 变量）
│   ├── app.scss              ← 全局样式：卡片、Badge、焦点、触摸目标
│   ├── dark.scss             ← 暗色主题：Element Plus + 富文本 + 量化文字色
│   ├── el-light.scss         ← Element Plus 亮色覆盖
│   ├── el-dark.scss          ← Element Plus 暗色覆盖
│   ├── el-ui.scss            ← Element Plus 公共 UI 覆盖
│   ├── el-deep-utils.scss    ← :deep() 穿透工具类
│   ├── reset.scss            ← CSS Reset
│   ├── router-transition.scss← 路由切换动画
│   ├── theme-change.scss     ← 主题切换过渡
│   ├── theme-animation.scss  ← 主题切换圆形扩散动画
│   ├── table-responsive.scss ← 响应式表格
│   ├── fluid-typography.scss ← Fluid 排版
│   ├── kline.scss            ← K线图样式
│   ├── md.scss               ← Markdown 渲染样式
│   ├── mixin.scss            ← SCSS Mixins
│   └── responsive-mixins.scss← 响应式 Mixins
├── custom/
│   └── one-dark-pro.scss     ← 代码编辑器暗色主题
└── index.scss                ← 入口：汇总所有 core/*
```

## Appendix B: v2.1.0 变更记录

| 变更 | 说明 |
|------|------|
| gray-900 修复 | Light: `#323251`（对齐 tailwind.css 真值，原 DESIGN.md v1.0 错写为 `#1a1a2e`） |
| 新增 `--text-*` 语义文字色 | 新增 `--text-primary/secondary/muted/faint/inverse` 令牌 |
| 新增 `--bg-panel` / `--bg-base` | 面板和页面背景令牌，替代直接引用 gray-* |
| 新增 `--art-active-color` | 全局 active/pressed 状态背景 |
| 新增 `--art-el-active-color` | Element Plus 组件选中态专用 |
| 新增 `.dark` 唯一入口规定 | 禁止 `.theme-dark` 等自定义暗色类名 |
| 新增 Chart Palette | 8 色调色板，ECharts 直接引用 |
| 新增 Shadow Dark Intensities | 暗色模式 5 级阴影的精确 box-shadow 值 |
| 新增 Glow Effects CSS | 暗色模式 glow-blue / glow-green 完整代码 |
| 新增 Data Type Scale CSS | 5 级数据字号的完整 CSS 类定义 |
| 新增 Table/Data Grid 组件 | 表格行基础样式规范 |
| 新增 Tailwind Token Mapping | 常用 Tailwind class → CSS 变量映射表 |
| 新增动画性能规范 | transform + opacity 原则 |
| 新增 `:focus-visible` 规范 | 键盘焦点环全局 + 组件级要求 |
| 禁止硬编码色值强化 | Don'ts 中明确禁止 `bg-[#xxx]` 任意值 |
| 禁止自定义暗色类名 | Don'ts 中明确禁止 `.theme-dark` |
