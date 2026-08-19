> 📋 **快速参考卡** — 内容来源：根目录 `DESIGN.md` v2.1.0 最后验证：2026-07-26 | 如有不一致以 DESIGN.md 为准。

# Art Data Platform - UI 设计快速参考卡

## 🎨 核心原则

1. **数据优先** - 界面元素不抢数据风头
2. **金融感配色** - 沉稳蓝色系为主色调
3. **清晰层级** - 标题 > 正文 > 辅助文字
4. **涨跌分明** - 绿色=上涨/盈利，红色=下跌/亏损

---

## 🆕 新增组件

### ArtTrendTag 涨跌标签

```vue
<!-- 基础用法 -->
<ArtTrendTag :value="5.23" suffix="%" />
<ArtTrendTag :value="-2.1" show-icon />

<!-- 配置项 -->
<ArtTrendTag
  :value="1234.56"
  type="profit"          <!-- 强制类型 -->
  show-sign             <!-- 显示正负号 -->
  :decimals="2"         <!-- 小数位数 -->
  size="md"             <!-- sm/md/lg -->
  bold                  <!-- 加粗 -->
/>
```

### ArtProfitLoss 盈亏数值

```vue
<!-- 基础用法 -->
<ArtProfitLoss :value="1234.56" />

<!-- 带单位 -->
<ArtProfitLoss :value="-500" unit="元" />

<!-- 百分比 -->
<ArtProfitLoss :value="5.23" value-type="percent" />

<!-- 带变化量 -->
<ArtProfitLoss :value="10000" :change="500" :change-decimals="2" />
```

### ArtStockCode 股票代码

```vue
<!-- 基础用法 -->
<ArtStockCode code="000001" name="平安银行" />

<!-- 港股 -->
<ArtStockCode code="00700" market="HK" name="腾讯控股" />

<!-- 美股 -->
<ArtStockCode code="AAPL" market="US" name="苹果" />
```

### ArtPriceTicker 实时报价

```vue
<!-- 基础用法 -->
<ArtPriceTicker :value="123.45" prefix="¥" :decimals="2" />

<!-- 带变化量 -->
<ArtPriceTicker
  :value="stockPrice"
  :show-change="true"
  :change="previousPrice"
  :show-percent="true"
/>

<!-- 大尺寸 -->
<ArtPriceTicker :value="123.45" size="lg" :animated="true" />
```

### ArtMiniChart 缩略图

```vue
<!-- 基础用法 -->
<ArtMiniChart :data="[100, 102, 98, 105, 103]" height="40px" width="80px" />

<!-- 带面积填充 -->
<ArtMiniChart :data="priceHistory" :show-area="true" :show-dot="true" />

<!-- 自定义颜色 -->
<ArtMiniChart :data="data" color="#10B981" />
```

### ArtMultiPosition 多空对比

```vue
<!-- 基础用法 -->
<ArtMultiPosition :long="65" :short="35" />

<!-- 带数值显示 -->
<ArtMultiPosition
  :long="520000"
  :short="380000"
  unit="万"
  show-value
  long-label="多头"
  short-label="空头"
/>
```

### ArtFundFlow 资金流向

```vue
<!-- 基础用法 -->
<ArtFundFlow :value="1000000" />

<!-- 流入 -->
<ArtFundFlow :value="1500000" label="主力净流入" unit="万" />

<!-- 带对比 -->
<ArtFundFlow :value="1000000" :compare-value="800000" show-compare />
```

### ArtEmptyState 空状态

```vue
<!-- 无数据 -->
<ArtEmptyState type="no-data" title="暂无数据" />

<!-- 搜索无结果 -->
<ArtEmptyState type="search-empty" description="未找到相关结果" />

<!-- 带操作按钮 -->
<ArtEmptyState
  :actions="[
    { label: '刷新', onClick: handleRefresh },
    { label: '返回', onClick: handleBack }
  ]"
/>
```

### ArtSkeleton 骨架屏

```vue
<!-- 文本骨架 -->
<ArtSkeleton type="text" :rows="3" />

<!-- 卡片骨架 -->
<ArtSkeleton type="card" />

<!-- 表格骨架 -->
<ArtSkeleton type="table" :table-columns="4" :table-rows="5" />

<!-- 自定义 -->
<ArtSkeleton type="custom" width="200px" height="100px" />
```

### ArtErrorPage 错误页面

```vue
<!-- 404 -->
<ArtErrorPage status="404" />

<!-- 500 -->
<ArtErrorPage status="500" title="服务器错误" />

<!-- 自定义操作 -->
<ArtErrorPage status="403" :custom-actions="[{ label: '联系管理员', onClick: handleContact }]" />
```

---

## 🎨 色彩速查

### 设计系统颜色（OKLCH 格式）

| 用途      | 色值      | CSS 变量        | Tailwind                 |
| --------- | --------- | --------------- | ------------------------ |
| 主色      | `#378ADD` | `--art-primary` | `oklch(0.7 0.23 260)`    |
| 上涨/盈利 | `#10B981` | `--art-success` | `oklch(0.78 0.17 166.1)` |
| 下跌/亏损 | `#EF4444` | `--art-error`   | `oklch(0.73 0.15 25.3)`  |
| 警告      | `#F59E0B` | `--art-warning` | `oklch(0.78 0.14 75.5)`  |
| 信息      | `#3B82F6` | `--art-info`    | `oklch(0.58 0.03 254.1)` |

### 灰阶（自动适配亮/暗模式）

| 层级 | 变量             | Tailwind     |
| ---- | ---------------- | ------------ |
| 正文 | `--art-gray-900` | `text-g-900` |
| 正文 | `--art-gray-700` | `text-g-700` |
| 辅助 | `--art-gray-500` | `text-g-500` |
| 占位 | `--art-gray-400` | `text-g-400` |

### 涨跌颜色辅助类

```vue
<!-- 文字颜色 -->
<span class="text-profit">+5.23%</span>
<span class="text-loss">-2.10%</span>

<!-- 背景颜色 -->
<div class="bg-profit">盈利</div>
<div class="bg-loss">亏损</div>

<!-- 边框颜色 -->
<div class="border-profit border">盈利边框</div>
```

---

## 🔤 字号速查

| 层级   | 字号 | Tailwind    | 用途     |
| ------ | ---- | ----------- | -------- |
| `xs`   | 12px | `text-xs`   | 辅助说明 |
| `sm`   | 14px | `text-sm`   | 次级文字 |
| `base` | 16px | `text-base` | 正文     |
| `lg`   | 18px | `text-lg`   | 小标题   |
| `xl`   | 20px | `text-xl`   | 区块标题 |
| `2xl`  | 24px | `text-2xl`  | 页面标题 |

### 数据展示（等宽字体）

```vue
<!-- 数字右对齐 + 等宽字体 -->
<td class="numeric">¥1,234,567.89</td>

<!-- 大数字强调 -->
<td class="numeric-lg">+12.34%</td>

<style scoped>
  .numeric {
    text-align: right;
    font-family: 'JetBrains Mono', monospace;
  }
  .numeric-lg {
    font-size: 1.25rem;
    font-weight: 600;
  }
</style>
```

---

## 📐 间距速查

| 名称      | 值   | Tailwind  | 用途       |
| --------- | ---- | --------- | ---------- |
| `space-1` | 4px  | `space-1` | 紧凑间距   |
| `space-2` | 8px  | `space-2` | 元素内部   |
| `space-3` | 12px | `space-3` | 组件内边距 |
| `space-4` | 16px | `space-4` | 标准间距   |
| `space-6` | 24px | `space-6` | 区块间距   |
| `space-8` | 32px | `space-8` | 大区块间距 |

---

## 🔲 圆角速查

| 名称          | 值     | Tailwind       | 用途         |
| ------------- | ------ | -------------- | ------------ |
| `radius-sm`   | 4px    | `rounded-sm`   | 小按钮、标签 |
| `radius-base` | 6px    | `rounded`      | 输入框       |
| `radius-md`   | 8px    | `rounded-md`   | 卡片         |
| `radius-lg`   | 12px   | `rounded-lg`   | 大卡片       |
| `radius-full` | 9999px | `rounded-full` | 圆形         |

---

## 🧱 组件模板

### 统计卡片

```vue
<ArtStatsCard
  title="总资产"
  :count="1234567.89"
  :decimals="2"
  description="较昨日 +2.35%"
  :icon="'ri:wallet-3-line'"
/>
```

### 数据表格

```vue
<table class="art-table">
  <thead>
    <tr>
      <th>股票代码</th>
      <th class="numeric">最新价</th>
      <th class="numeric">涨跌幅</th>
      <th class="numeric">盈亏</th>
    </tr>
  </thead>
  <tbody>
    <tr v-for="stock in stocks" :key="stock.code">
      <td>{{ stock.code }}</td>
      <td class="numeric">{{ formatCurrency(stock.price) }}</td>
      <td class="numeric" :class="getTrendClass(stock.change)">
        <ArtTrendTag :value="stock.change" suffix="%" />
      </td>
      <td class="numeric">
        <ArtProfitLoss :value="stock.profit" unit="元" />
      </td>
    </tr>
  </tbody>
</table>
```

### K线卡片

```vue
<div class="chart-card">
  <div class="chart-header">
    <h3 class="chart-title">K线走势</h3>
    <div class="chart-legend">
      <span class="legend-item">
        <span class="legend-dot" style="background: #10b981"></span>
        上涨
      </span>
      <span class="legend-item">
        <span class="legend-dot" style="background: #ef4444"></span>
        下跌
      </span>
    </div>
  </div>
  <ArtKLineChart :data="klineData" height="300px" />
</div>
```

---

## 📊 图表配色顺序

当需要多组数据对比时，按顺序使用：

| 序号 | 颜色      | 用途           |
| ---- | --------- | -------------- |
| 1    | `#378ADD` | 蓝 - 主要数据  |
| 2    | `#1D9E75` | 绿 - 上涨/盈利 |
| 3    | `#F59E0B` | 橙 - 警告/注意 |
| 4    | `#8B5CF6` | 紫 - 第四数据  |
| 5    | `#EF4444` | 红 - 下跌/亏损 |
| 6    | `#06B6D4` | 青 - 第六数据  |

### K线颜色

```vue
<!-- 阳线（上涨） -->
<div class="kline-up">绿色填充和边框</div>

<!-- 阴线（下跌） -->
<div class="kline-down">红色填充和边框</div>

<!-- 空心阳线 -->
<div class="kline-up-hollow">白色填充，绿色边框</div>
```

---

## 📦 导入设计令牌

### TypeScript

```typescript
import {
  Colors,
  Typography,
  Spacing,
  BorderRadius,
  formatCurrency,
  formatPercent,
  formatNumber,
  getTrendClass,
  getTrendColor
} from '@/config/design-tokens'

// 使用颜色
const profitColor = Colors.success[500] // #10b981
const lossColor = Colors.error[500] // #ef4444

// 使用工具函数
formatCurrency(1234567.89) // ¥1,234,567.89
formatPercent(5.23) // +5.23%
getTrendClass(5) // 'profit'
```

### SCSS 变量

```scss
@use '@/assets/styles/core/variables.scss' as *;

.my-component {
  color: $art-success;
  font-size: $font-size-lg;
  padding: $space-4;
  border-radius: $radius-md;
}
```

---

## ♿ 无障碍注意

- 文字与背景对比度 ≥ 4.5:1
- 点击区域最小 44x44px
- 支持 `prefers-reduced-motion`
- 涨跌颜色不作为唯一信息传达方式（配合文字/图标）

---

## 📁 相关文件

| 文件          | 路径                                           | 说明              |
| ------------- | ---------------------------------------------- | ----------------- |
| 设计系统文档  | `docs/design/UI_DESIGN_SYSTEM.md`              | 完整规范          |
| 快速参考      | `docs/design/QUICK_REFERENCE.md`               | 本文档            |
| 设计令牌 TS   | `src/config/design-tokens.ts`                  | TypeScript 常量   |
| 设计系统类型  | `src/types/design-system.ts`                   | 组件 API 类型定义 |
| SCSS 变量     | `src/assets/styles/core/variables.scss`        | SCSS 变量         |
| Tailwind 配置 | `src/assets/styles/core/tailwind.css`          | CSS 变量          |
| 响应式表格    | `src/assets/styles/core/table-responsive.scss` | 表格扩展样式      |

### 涨跌/盈亏组件

| 组件          | 路径                                          | 说明     |
| ------------- | --------------------------------------------- | -------- |
| ArtTrendTag   | `src/components/core/others/art-trend-tag/`   | 涨跌标签 |
| ArtProfitLoss | `src/components/core/others/art-profit-loss/` | 盈亏数值 |

### 金融数据组件

| 组件             | 路径                                           | 说明     |
| ---------------- | ---------------------------------------------- | -------- |
| ArtStockCode     | `src/components/core/data/art-stock-code/`     | 股票代码 |
| ArtPriceTicker   | `src/components/core/data/art-price-ticker/`   | 实时报价 |
| ArtMiniChart     | `src/components/core/data/art-mini-chart/`     | 缩略图   |
| ArtMultiPosition | `src/components/core/data/art-multi-position/` | 多空对比 |
| ArtFundFlow      | `src/components/core/data/art-fund-flow/`      | 资金流向 |

### 反馈状态组件

| 组件          | 路径                                            | 说明     |
| ------------- | ----------------------------------------------- | -------- |
| ArtEmptyState | `src/components/core/feedback/art-empty-state/` | 空状态   |
| ArtSkeleton   | `src/components/core/feedback/art-skeleton/`    | 骨架屏   |
| ArtErrorPage  | `src/components/core/feedback/art-error-page/`  | 错误页面 |

### 图表样式

| 文件      | 路径                                | 说明        |
| --------- | ----------------------------------- | ----------- |
| K线样式   | `src/assets/styles/core/kline.scss` | K线图表样式 |
| 图表 Hook | `src/hooks/core/useChart.ts`        | 图表配置    |
