> ⚠️ **已废弃** — 本文档已被根目录 `DESIGN.md` v2.1.0 替代。DESIGN.md 是唯一设计规范真相源，本文档保留仅供历史参考。设计令牌/颜色/圆角/阴影/涨跌色等全部以 DESIGN.md 为准。

# Art Data Platform - UI Design System

## 设计系统概览

**版本**: 2.0.0 **更新日期**: 2026-05-15 **设计理念**: 专业、高效、易用 — 为企业级数据管理平台打造

### 平台模块地图

```
Art Data Platform
├── 🚪 认证模块 (auth)
│   ├── 登录页面
│   ├── 注册页面
│   ├── 忘记密码
│   └── 扫码登录
│
├── 📊 仪表盘 (dashboard)
│   └── 控制台首页
│       ├── 统计卡片
│       ├── 动态数据
│       ├── 快捷入口
│       └── 待办事项
│
├── 📁 数据中心 (data-center)
│   ├── 附件管理
│   └── 基础数据
│
├── 📝 文章管理 (article)
│   ├── 文章列表
│   ├── 文章编辑
│   ├── 文章发布
│   ├── 文章详情
│   ├── 回收站
│   └── 数据统计
│
├── 📈 量化分析 (quant-analysis)
│   ├── 策略管理
│   ├── 回测分析
│   └── 实盘监控
│
├── 📈 经营分析 (business-analysis)
│   ├── 盈亏分析
│   └── 保本分析
│
├── 👥 客户分析 (customer-analysis)
│   ├── 客户画像
│   ├── 业务分析
│   └── 风险管理
│
├── 📊 市场分析 (market-analysis)
│
├── 📦 库存分析 (inventory-analysis)
│
├── 📡 系统监控 (monitor)
│
├── ⚙️ 系统设置 (system)
│
└── ⚠️ 异常页面 (exception)
    ├── 403 无权限
    ├── 404 页面不存在
    └── 500 服务器错误
```

---

## 🎨 设计原则

### 1. 专业克制的视觉风格

- **数据优先**：界面元素不抢数据风头
- **沉稳配色**：以蓝色系为主色调，适配企业级应用
- **清晰层级**：页面标题 > 区块标题 > 正文 > 辅助文字
- **统一品牌**：全平台视觉风格一致

### 2. 高效的信息展示

- 关键指标一目了然
- 支持快速扫描的数据表格
- 图表配色区分度高，便于对比分析
- 合理的留白与间距

### 3. 一致性保证

- 全平台使用统一的色彩系统
- 组件间距遵循 4px 基准网格
- 交互反馈统一（hover、active、disabled）
- 统一组件库复用

---

## 🎨 色彩系统

### 主色板（Primary Colors）

```css
/* 主题色定义 */
:root {
  /* 主色 - 沉稳的金融蓝 */
  --color-primary-50: #e6f1fb; /* 极浅蓝（背景） */
  --color-primary-100: #b5d4f4; /* 浅蓝（悬停） */
  --color-primary-200: #85b7eb; /* 淡蓝（次级） */
  --color-primary-300: #5a9ae0; /* 亮蓝（图标） */
  --color-primary-400: #378add; /* 标准蓝（主色） */
  --color-primary-500: #1a6dc7; /* 深蓝（强调） */
  --color-primary-600: #185fa5; /* 暗蓝（按钮按下） */
  --color-primary-700: #0c447c; /* 深蓝（标题） */
  --color-primary-800: #042c53; /* 极深蓝（深色文字） */
}
```

### 语义色板（Semantic Colors）

```css
/* 成功色 - 上涨/盈利 */
--color-success-400: #1d9e75; /* 标准绿 */
--color-success-500: #10b981; /* 主成功色 */
--color-success-600: #059669; /* 深绿 */

/* 警告色 - 注意/警示 */
--color-warning-400: #ef9f27;
--color-warning-500: #f59e0b; /* 主警告色 */
--color-warning-600: #d97706;

/* 错误色 - 下跌/亏损/错误 */
--color-error-400: #f09595;
--color-error-500: #ef4444; /* 主错误色 */
--color-error-600: #dc2626;

/* 信息色 - 提示/信息 */
--color-info-400: #60a5fa;
--color-info-500: #3b82f6; /* 主信息色 */
--color-info-600: #2563eb;
```

### 中性色板（Neutral Colors）

```css
/* 亮色模式灰阶 */
--gray-50: #f9fafb;
--gray-100: #f2f4f5;
--gray-200: #e6eaeb;
--gray-300: #dbdfe1;
--gray-400: #949eb7;
--gray-500: #7987a1;
--gray-600: #4d5875;
--gray-700: #383853;
--gray-800: #323251;
--gray-900: #1a1a2e;

/* 暗色模式灰阶 */
.dark {
  --gray-50: #e3e3e8;
  --gray-100: #c7c7d1;
  --gray-200: #ababba;
  --gray-300: #8f8fa3;
  --gray-400: #73738c;
  --gray-500: #505062;
  --gray-600: #393946;
  --gray-700: #17171c;
  --gray-800: #110f0f;
  --gray-900: #0a0a0f;
}
```

### 图表配色方案（Chart Palette）

```css
/* 数据可视化专用配色 - 确保区分度 */
--chart-1: #378add; /* 蓝 */
--chart-2: #1d9e75; /* 绿 */
--chart-3: #f59e0b; /* 橙 */
--chart-4: #8b5cf6; /* 紫 */
--chart-5: #ef4444; /* 红 */
--chart-6: #06b6d4; /* 青 */
--chart-7: #ec4899; /* 粉 */
--chart-8: #6366f1; /* 靛 */
```

---

## 📝 字体系统

### 字体家族

```css
/* 主字体 - 界面文字 */
--font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;

/* 数字字体 - 数据展示（等宽，易于对齐） */
--font-mono: 'JetBrains Mono', 'Fira Code', Consolas, monospace;

/* 中文优化 */
--font-chinese: 'PingFang SC', 'Microsoft YaHei', 'Noto Sans SC', sans-serif;
```

### 字号层级

```css
/* 标题系统 */
--text-xs: 0.75rem; /* 12px - 辅助说明 */
--text-sm: 0.875rem; /* 14px - 次级文字 */
--text-base: 1rem; /* 16px - 正文 */
--text-lg: 1.125rem; /* 18px - 小标题 */
--text-xl: 1.25rem; /* 20px - 区块标题 */
--text-2xl: 1.5rem; /* 24px - 页面标题 */
--text-3xl: 1.875rem; /* 30px - 大标题 */

/* 数字展示（K线、收益率等） */
--text-data-xs: 0.625rem; /* 10px - 小标签 */
--text-data-sm: 0.75rem; /* 12px - 表格数据 */
--text-data-base: 0.875rem; /* 14px - 卡片数据 */
--text-data-lg: 1rem; /* 16px - 突出数据 */
--text-data-xl: 1.25rem; /* 20px - 关键指标 */
--text-data-2xl: 1.5rem; /* 24px - 核心数据 */
```

### 字重规范

```css
--font-normal: 400; /* 正文 */
--font-medium: 500; /* 标题、按钮 */
--font-semibold: 600; /* 强调 */
--font-bold: 700; /* 极强调（少用） */
```

---

## 📐 间距系统

### 基础间距（4px 基准）

```css
--space-0: 0;
--space-1: 0.25rem; /* 4px */
--space-2: 0.5rem; /* 8px */
--space-3: 0.75rem; /* 12px */
--space-4: 1rem; /* 16px */
--space-5: 1.25rem; /* 20px */
--space-6: 1.5rem; /* 24px */
--space-8: 2rem; /* 32px */
--space-10: 2.5rem; /* 40px */
--space-12: 3rem; /* 48px */
--space-16: 4rem; /* 64px */
```

### 组件间距规范

```css
/* 卡片内边距 */
--card-padding-sm: var(--space-3); /* 12px */
--card-padding-base: var(--space-4); /* 16px */
--card-padding-lg: var(--space-6); /* 24px */

/* 元素间距 */
--element-gap-xs: var(--space-1); /* 4px */
--element-gap-sm: var(--space-2); /* 8px */
--element-gap-base: var(--space-3); /* 12px */
--element-gap-lg: var(--space-4); /* 16px */

/* 区块间距 */
--section-gap: var(--space-6); /* 24px */
--section-gap-lg: var(--space-8); /* 32px */
```

---

## 🔲 圆角与阴影

### 圆角系统

```css
/* 统一圆角规范 */
--radius-none: 0;
--radius-sm: 0.25rem; /* 4px - 小按钮、标签 */
--radius-base: 0.375rem; /* 6px - 输入框、小卡片 */
--radius-md: 0.5rem; /* 8px - 卡片、面板 */
--radius-lg: 0.75rem; /* 12px - 大卡片、模态框 */
--radius-xl: 1rem; /* 16px - 特殊容器 */
--radius-full: 9999px; /* 圆形 */
```

### 阴影系统

```css
/* 层级阴影 */
--shadow-sm: 0 1px 2px 0 rgb(0 0 0 / 0.05);
--shadow-base: 0 1px 3px 0 rgb(0 0 0 / 0.1), 0 1px 2px -1px rgb(0 0 0 / 0.1);
--shadow-md: 0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1);
--shadow-lg: 0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1);

/* 暗色模式阴影 */
.dark {
  --shadow-sm: 0 1px 2px 0 rgb(0 0 0 / 0.3);
  --shadow-base: 0 1px 3px 0 rgb(0 0 0 / 0.4);
  --shadow-md: 0 4px 6px -1px rgb(0 0 0 / 0.4);
}
```

---

## 📐 页面布局规范

### 通用页面结构

```
┌─────────────────────────────────────────────────────────┐
│ 顶部栏 (Header) - 56px 高度                               │
│ [Logo] [面包屑] [搜索] [通知] [主题切换] [用户菜单]        │
├────────────┬────────────────────────────────────────────┤
│            │ 标签页 (Tabs) - 48px 高度                    │
│ 侧边栏     ├────────────────────────────────────────────┤
│ (Sidebar)  │                                            │
│ 240px      │ 内容区域 (Content)                          │
│ 宽度可配置  │                                            │
│            │ ┌────────────────────────────────────────┐  │
│ [导航菜单]  │ │ 页面标题栏                             │  │
│            │ │ [标题] [操作按钮]                       │  │
│            │ ├────────────────────────────────────────┤  │
│            │ │                                        │  │
│            │ │ 主内容区                                │  │
│            │ │                                        │  │
│            │ └────────────────────────────────────────┘  │
└────────────┴────────────────────────────────────────────┘
```

### 页面模板分类

| 页面类型   | 特征                | 适用模块                |
| ---------- | ------------------- | ----------------------- |
| **认证页** | 全屏居中，无侧边栏  | auth                    |
| **仪表盘** | 卡片网格，统计数据  | dashboard               |
| **列表页** | 搜索 + 表格 + 分页  | article, data-center    |
| **详情页** | 左侧信息 + 右侧操作 | article, system         |
| **表单页** | 多步骤/分组表单     | quant-analysis          |
| **设置页** | 左侧菜单 + 右侧配置 | system                  |
| **分析页** | 图表为主 + 数据表格 | quant, business, market |
| **异常页** | 全屏居中，单一信息  | exception               |

---

### 1. 认证页面（Auth Pages）

适用于：`/auth/login`、`/auth/register`、`/auth/forget-password`

```vue
<!-- 认证页面模板 -->
<template>
  <div class="auth-container">
    <div class="auth-card">
      <!-- Logo -->
      <div class="auth-logo">
        <ArtLogo size="lg" />
      </div>

      <!-- 标题 -->
      <h1 class="auth-title">{{ title }}</h1>
      <p class="auth-subtitle">{{ subtitle }}</p>

      <!-- 表单 -->
      <a-form :model="form" class="auth-form">
        <!-- 表单项 -->
      </a-form>

      <!-- 底部链接 -->
      <div class="auth-footer">
        <slot name="footer" />
      </div>
    </div>
  </div>
</template>

<style lang="scss">
  .auth-container {
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    background: linear-gradient(135deg, var(--gray-50) 0%, var(--primary-50) 100%);
    padding: var(--space-4);
  }

  .auth-card {
    width: 100%;
    max-width: 400px;
    padding: var(--space-8);
    background: white;
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-lg);

    .auth-logo {
      text-align: center;
      margin-bottom: var(--space-6);
    }

    .auth-title {
      font-size: var(--text-2xl);
      font-weight: 600;
      text-align: center;
      color: var(--gray-900);
      margin-bottom: var(--space-2);
    }

    .auth-subtitle {
      font-size: var(--text-sm);
      color: var(--gray-500);
      text-align: center;
      margin-bottom: var(--space-6);
    }

    .auth-form {
      margin-bottom: var(--space-6);
    }
  }
</style>
```

**设计要点：**

- 居中展示，不使用侧边栏
- 背景使用渐变色或品牌色
- 表单简洁，字段不宜过多
- 验证码/记住我等功能放在底部

---

### 2. 仪表盘页面（Dashboard）

适用于：`/dashboard/console`

```vue
<!-- 仪表盘页面模板 -->
<template>
  <div class="dashboard-page">
    <!-- 页面标题 -->
    <div class="page-header">
      <h1 class="page-title">{{ title }}</h1>
      <div class="page-actions">
        <el-button type="primary">操作按钮</el-button>
      </div>
    </div>

    <!-- 统计卡片区 -->
    <div class="stats-grid">
      <ArtStatsCard
        v-for="stat in stats"
        :key="stat.key"
        :title="stat.title"
        :count="stat.count"
        :icon="stat.icon"
        :trend="stat.trend"
      />
    </div>

    <!-- 主内容区 - 双列布局 -->
    <div class="dashboard-content">
      <div class="dashboard-main">
        <!-- 图表卡片 -->
        <ArtCardChartCard title="数据趋势">
          <ArtLineChart :data="chartData" />
        </ArtCardChartCard>
      </div>

      <div class="dashboard-side">
        <!-- 快捷入口 -->
        <ArtCardBanner title="快捷入口">
          <QuickActions :items="quickActions" />
        </ArtCardBanner>

        <!-- 待办事项 -->
        <ArtTimelineListCard title="待办事项">
          <TodoList :items="todos" />
        </ArtTimelineListCard>
      </div>
    </div>
  </div>
</template>

<style lang="scss">
  .dashboard-page {
    padding: var(--space-6);

    .stats-grid {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: var(--space-4);
      margin-bottom: var(--space-6);

      @media (max-width: 1280px) {
        grid-template-columns: repeat(3, 1fr);
      }
      @media (max-width: 1024px) {
        grid-template-columns: repeat(2, 1fr);
      }
      @media (max-width: 640px) {
        grid-template-columns: 1fr;
      }
    }

    .dashboard-content {
      display: grid;
      grid-template-columns: 1fr 360px;
      gap: var(--space-4);

      @media (max-width: 1280px) {
        grid-template-columns: 1fr;
      }
    }
  }
</style>
```

**设计要点：**

- 顶部统计卡片，4列网格布局
- 主内容区左右分栏（主:侧 = 3:1）
- 图表自适应高度
- 响应式断点：4 → 3 → 2 → 1 列

---

### 3. 列表页面（List Page）

适用于：`/article/list`、`/data-center/*`

```vue
<!-- 列表页面模板 -->
<template>
  <div class="list-page">
    <!-- 页面标题 -->
    <div class="page-header">
      <h1 class="page-title">{{ title }}</h1>
      <div class="page-actions">
        <el-button type="primary" @click="handleCreate">
          <ArtSvgIcon icon="ri:add-line" /> 新增
        </el-button>
      </div>
    </div>

    <!-- 搜索筛选区 -->
    <div class="search-bar art-card">
      <el-form :inline="true" :model="searchForm">
        <el-form-item label="关键词">
          <el-input v-model="searchForm.keyword" placeholder="请输入" clearable />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="searchForm.status" placeholder="请选择" clearable>
            <el-option label="启用" value="1" />
            <el-option label="禁用" value="0" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">搜索</el-button>
          <el-button @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 数据表格 -->
    <div class="data-table art-card">
      <el-table :data="tableData" v-loading="loading">
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column prop="title" label="标题" min-width="200" />
        <el-table-column prop="status" label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'info'">
              {{ row.status === 1 ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="createTime" label="创建时间" width="180" />
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="handleEdit(row)">编辑</el-button>
            <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="table-pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.size"
          :total="pagination.total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next"
          @size-change="handleSizeChange"
          @current-change="handlePageChange"
        />
      </div>
    </div>
  </div>
</template>

<style lang="scss">
  .list-page {
    .search-bar {
      padding: var(--space-4);
      margin-bottom: var(--space-4);
    }

    .data-table {
      .table-pagination {
        display: flex;
        justify-content: flex-end;
        padding: var(--space-4);
        border-top: 1px solid var(--gray-100);
      }
    }
  }
</style>
```

**设计要点：**

- 搜索栏和表格分离
- 表格支持排序、分页
- 操作列固定在右侧
- 状态使用标签组件

---

### 4. 详情页面（Detail Page）

适用于：`/article/detail/:id`、`/system/user/:id`

```vue
<!-- 详情页面模板 -->
<template>
  <div class="detail-page">
    <!-- 页面标题 -->
    <div class="page-header">
      <div class="page-title-wrap">
        <el-button text @click="router.back()">
          <ArtSvgIcon icon="ri-arrow-left-line" /> 返回
        </el-button>
        <h1 class="page-title">{{ title }}</h1>
      </div>
      <div class="page-actions">
        <el-button @click="handleEdit">编辑</el-button>
        <el-button type="danger" @click="handleDelete">删除</el-button>
      </div>
    </div>

    <!-- 详情内容 -->
    <div class="detail-content">
      <div class="detail-main">
        <ArtCard title="基本信息">
          <el-descriptions :column="2" border>
            <el-descriptions-item label="名称">
              {{ info.name }}
            </el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag :type="info.status === 1 ? 'success' : 'info'">
                {{ info.status === 1 ? '启用' : '禁用' }}
              </el-tag>
            </el-descriptions-item>
            <!-- 更多字段 -->
          </el-descriptions>
        </ArtCard>

        <ArtCard title="相关数据" class="mt-4">
          <!-- 子内容 -->
        </ArtCard>
      </div>

      <div class="detail-side">
        <ArtCard title="操作日志">
          <Timeline :items="logs" />
        </ArtCard>
      </div>
    </div>
  </div>
</template>

<style lang="scss">
  .detail-page {
    .detail-content {
      display: grid;
      grid-template-columns: 1fr 320px;
      gap: var(--space-4);

      @media (max-width: 1280px) {
        grid-template-columns: 1fr;
      }
    }
  }
</style>
```

**设计要点：**

- 返回按钮在标题左侧
- 主内容与侧边栏布局
- 使用 Descriptions 组件展示字段
- 侧边栏放置辅助信息

---

### 5. 表单页面（Form Page）

适用于：`/article/publish`、`/quant-analysis/strategy/create`

```vue
<!-- 表单页面模板 -->
<template>
  <div class="form-page">
    <!-- 页面标题 -->
    <div class="page-header">
      <h1 class="page-title">{{ isEdit ? '编辑' : '新建' }}{{ moduleName }}</h1>
    </div>

    <!-- 表单区域 -->
    <div class="form-content art-card">
      <el-form ref="formRef" :model="formData" :rules="formRules" label-width="120px">
        <!-- 基本信息区块 -->
        <ArtCardSection title="基本信息">
          <el-form-item label="名称" prop="name">
            <el-input v-model="formData.name" placeholder="请输入" />
          </el-form-item>
          <el-form-item label="描述" prop="description">
            <el-input
              v-model="formData.description"
              type="textarea"
              :rows="3"
              placeholder="请输入"
            />
          </el-form-item>
        </ArtCardSection>

        <!-- 配置区块 -->
        <ArtCardSection title="配置信息" class="mt-4">
          <!-- 配置表单项 -->
        </ArtCardSection>

        <!-- 底部操作 -->
        <div class="form-actions">
          <el-button @click="router.back()">取消</el-button>
          <el-button type="primary" @click="handleSubmit" :loading="submitting"> 保存 </el-button>
        </div>
      </el-form>
    </div>
  </div>
</template>

<style lang="scss">
  .form-page {
    .form-content {
      max-width: 800px;
      padding: var(--space-6);
    }

    .form-actions {
      display: flex;
      justify-content: center;
      gap: var(--space-4);
      padding-top: var(--space-6);
      border-top: 1px solid var(--gray-100);
      margin-top: var(--space-6);
    }
  }
</style>
```

**设计要点：**

- 表单宽度限制（max-width: 800px）
- 表单项分组，使用 CardSection
- 标签左对齐，固定宽度 120px
- 底部居中放置操作按钮

---

### 6. 设置页面（Settings Page）

适用于：`/system/*`

```vue
<!-- 设置页面模板 -->
<template>
  <div class="settings-page">
    <div class="settings-layout">
      <!-- 左侧菜单 -->
      <div class="settings-menu">
        <el-menu :default-active="activeMenu" @select="handleMenuSelect">
          <el-menu-item index="basic">基本设置</el-menu-item>
          <el-menu-item index="security">安全设置</el-menu-item>
          <el-menu-item index="notification">通知设置</el-menu-item>
        </el-menu>
      </div>

      <!-- 右侧内容 -->
      <div class="settings-content">
        <ArtCard :title="currentTitle">
          <!-- 设置表单 -->
        </ArtCard>
      </div>
    </div>
  </div>
</template>

<style lang="scss">
  .settings-page {
    .settings-layout {
      display: grid;
      grid-template-columns: 200px 1fr;
      gap: var(--space-6);

      @media (max-width: 768px) {
        grid-template-columns: 1fr;

        .settings-menu {
          display: flex;
          overflow-x: auto;

          .el-menu {
            flex-direction: row;
          }
        }
      }
    }
  }
</style>
```

**设计要点：**

- 左右分栏布局
- 左侧菜单固定，右侧内容滚动
- 移动端菜单改为横向

---

### 7. 异常页面（Exception Pages）

适用于：`/403`、`/404`、`/500`

```vue
<!-- 异常页面模板 -->
<template>
  <div class="exception-page">
    <div class="exception-content">
      <!-- 插图/图标 -->
      <div class="exception-icon">
        <ArtSvgIcon :icon="icon" :size="120" />
      </div>

      <!-- 状态码 -->
      <h1 class="exception-status">{{ status }}</h1>

      <!-- 标题 -->
      <h2 class="exception-title">{{ title }}</h2>

      <!-- 描述 -->
      <p class="exception-desc">{{ description }}</p>

      <!-- 操作按钮 -->
      <div class="exception-actions">
        <el-button type="primary" @click="router.push('/')">返回首页</el-button>
        <el-button @click="router.back()">返回上一页</el-button>
      </div>
    </div>
  </div>
</template>

<style lang="scss">
  .exception-page {
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;

    .exception-content {
      text-align: center;
      padding: var(--space-8);
    }

    .exception-icon {
      color: var(--gray-300);
      margin-bottom: var(--space-4);
    }

    .exception-status {
      font-size: 120px;
      font-weight: 700;
      color: var(--primary-100);
      line-height: 1;
      margin-bottom: var(--space-4);
    }

    .exception-title {
      font-size: var(--text-2xl);
      color: var(--gray-800);
      margin-bottom: var(--space-2);
    }

    .exception-desc {
      font-size: var(--text-base);
      color: var(--gray-500);
      margin-bottom: var(--space-6);
    }

    .exception-actions {
      display: flex;
      justify-content: center;
      gap: var(--space-4);
    }
  }
</style>
```

**异常页面配置：**

| 页面 | 状态码     | 图标                    | 说明       |
| ---- | ---------- | ----------------------- | ---------- |
| 403  | 禁止访问   | `ri:forbid-line`        | 无权限访问 |
| 404  | 页面不存在 | `ri/file-search-line`   | 路由未找到 |
| 500  | 服务器错误 | `ri/error-warning-line` | 服务器异常 |

---

### 8. 空状态页面（Empty State）

适用于：列表无数据时

```vue
<!-- 空状态模板 -->
<ArtEmptyState
  type="no-data"
  title="暂无数据"
  description="当前筛选条件下没有找到任何数据，请尝试其他条件"
>
  <template #action>
    <el-button type="primary" @click="handleRefresh">刷新</el-button>
    <el-button @click="handleCreate">新建</el-button>
  </template>
</ArtEmptyState>
```

**空状态类型：**

| 类型            | 图标                | 适用场景   |
| --------------- | ------------------- | ---------- |
| `no-data`       | `ri:inbox-line`     | 列表为空   |
| `search-empty`  | `ri:search-line`    | 搜索无结果 |
| `network-error` | `ri:cloud-off-line` | 网络错误   |
| `custom`        | 自定义              | 自定义内容 |

---

## 🧱 组件规范

### 1. 数据卡片（Data Card）

```css
/* 标准统计卡片 */
.art-stats-card {
  background: var(--default-box-color);
  border: 1px solid var(--art-card-border);
  border-radius: var(--radius-lg);
  padding: var(--card-padding-base);
  transition: all 0.2s ease;
}

.art-stats-card:hover {
  box-shadow: var(--shadow-md);
  transform: translateY(-2px);
}

/* 数据卡片结构 */
.stats-card {
  /* 标签 */
  .stats-label {
    font-size: var(--text-sm);
    color: var(--gray-500);
    margin-bottom: var(--space-1);
  }

  /* 数值 */
  .stats-value {
    font-family: var(--font-mono);
    font-size: var(--text-data-xl);
    font-weight: 600;
    color: var(--gray-900);
  }

  /* 趋势指示 */
  .stats-trend {
    font-size: var(--text-xs);
    font-weight: 500;

    &.trend-up {
      color: var(--color-success-500);
    }
    &.trend-down {
      color: var(--color-error-500);
    }
  }
}
```

### 2. 表格组件（Data Table）

```css
/* 表格基础样式 */
.art-table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--text-data-sm);

  /* 表头 */
  th {
    background: var(--gray-50);
    color: var(--gray-600);
    font-weight: 500;
    text-align: left;
    padding: var(--space-3) var(--space-4);
    border-bottom: 1px solid var(--gray-200);
  }

  /* 数据行 */
  td {
    padding: var(--space-3) var(--space-4);
    border-bottom: 1px solid var(--gray-100);
    color: var(--gray-700);
  }

  /* 悬停效果 */
  tbody tr:hover {
    background: var(--gray-50);
  }

  /* 斑马纹（可选） */
  &.zebra tbody tr:nth-child(even) {
    background: var(--gray-50);
  }
}

/* 数字右对齐 */
.art-table td.numeric,
.art-table th.numeric {
  text-align: right;
  font-family: var(--font-mono);
}

/* 涨跌颜色 */
.cell-profit {
  color: var(--color-success-600);
}
.cell-loss {
  color: var(--color-error-600);
}
```

### 3. 按钮组件（Buttons）

```css
/* 按钮尺寸 */
.btn {
  padding: var(--space-2) var(--space-4);
  font-weight: 500;
  border-radius: var(--radius-base);
}
.btn-sm {
  padding: var(--space-1) var(--space-3);
  font-size: var(--text-sm);
}
.btn-lg {
  padding: var(--space-3) var(--space-6);
  font-size: var(--text-lg);
}

/* 按钮变体 */
.btn-primary {
  background: var(--color-primary-400);
  color: white;
  &:hover {
    background: var(--color-primary-500);
  }
  &:active {
    background: var(--color-primary-600);
  }
}

.btn-secondary {
  background: transparent;
  color: var(--gray-700);
  border: 1px solid var(--gray-300);
  &:hover {
    background: var(--gray-100);
  }
}

.btn-ghost {
  background: transparent;
  color: var(--gray-600);
  &:hover {
    background: var(--gray-100);
  }
}

/* 涨跌按钮 */
.btn-profit {
  background: var(--color-success-500);
  color: white;
}
.btn-loss {
  background: var(--color-error-500);
  color: white;
}
```

### 4. 标签/徽章（Tags/Badges）

```css
/* 状态标签 */
.tag {
  display: inline-flex;
  align-items: center;
  padding: var(--space-1) var(--space-2);
  font-size: var(--text-xs);
  font-weight: 500;
  border-radius: var(--radius-sm);

  &.tag-success {
    background: oklch(0.78 0.17 166.1 / 0.1);
    color: var(--color-success-600);
  }
  &.tag-warning {
    background: oklch(0.78 0.14 75.5 / 0.1);
    color: var(--color-warning-600);
  }
  &.tag-error {
    background: oklch(0.73 0.15 25.3 / 0.1);
    color: var(--color-error-600);
  }
  &.tag-info {
    background: oklch(0.58 0.03 254.1 / 0.1);
    color: var(--color-info-600);
  }
}

/* 涨跌标签 */
.tag-up {
  background: oklch(0.78 0.17 166.1 / 0.1);
  color: var(--color-success-500);
  &::before {
    content: '▲ ';
    font-size: 10px;
  }
}

.tag-down {
  background: oklch(0.73 0.15 25.3 / 0.1);
  color: var(--color-error-500);
  &::before {
    content: '▼ ';
    font-size: 10px;
  }
}
```

### 5. 表单组件（Forms）

```css
/* 输入框 */
.art-input {
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--gray-300);
  border-radius: var(--radius-base);
  font-size: var(--text-base);
  transition: all 0.2s ease;

  &:focus {
    outline: none;
    border-color: var(--color-primary-400);
    box-shadow: 0 0 0 3px oklch(0.7 0.23 260 / 0.1);
  }

  &::placeholder {
    color: var(--gray-400);
  }
}

/* 搜索框 */
.art-search {
  @extend .art-input;
  padding-left: var(--space-10);
  background-image: url('data:image/svg+xml,...'); /* 搜索图标 */
  background-repeat: no-repeat;
  background-position: var(--space-3) center;
}

/* 选择器 */
.art-select {
  @extend .art-input;
  appearance: none;
  background-image: url('data:image/svg+xml,...'); /* 下拉箭头 */
  background-repeat: no-repeat;
  background-position: right var(--space-3) center;
  padding-right: var(--space-10);
}
```

---

## 📊 图表规范

### K线图配色

```css
/* K线/股票图表专用 */
.kline-up {
  /* 阳线/上涨 */
  fill: var(--color-success-500);
  stroke: var(--color-success-500);
}

.kline-down {
  /* 阴线/下跌 */
  fill: var(--color-error-500);
  stroke: var(--color-error-500);
}

.kline-up-hollow {
  /* 阳线（空心） */
  fill: white;
  stroke: var(--color-success-500);
}

.kline-cross {
  /* 十字星 */
  fill: var(--gray-400);
}
```

### 折线图配色

```css
/* 多数据线对比 */
.line-primary {
  stroke: var(--chart-1);
} /* 蓝 - 主要数据 */
.line-secondary {
  stroke: var(--chart-2);
} /* 绿 - 对比数据 */
.line-tertiary {
  stroke: var(--chart-3);
} /* 橙 - 辅助数据 */
.line-4 {
  stroke: var(--chart-4);
} /* 紫 */
.line-5 {
  stroke: var(--chart-5);
} /* 红 */

/* 面积图填充 */
.area-primary {
  fill: oklch(0.7 0.23 260 / 0.1); /* 10% 透明度 */
}
```

### 仪表盘配色

```css
/* 仪表盘/进度条 */
.gauge-low {
  color: var(--color-error-500);
}
.gauge-medium {
  color: var(--color-warning-500);
}
.gauge-high {
  color: var(--color-success-500);
}
```

---

## 📱 响应式断点

```css
/* 响应式布局断点 */
--breakpoint-sm: 640px; /* 手机横屏/小平板 */
--breakpoint-md: 768px; /* 平板 */
--breakpoint-lg: 1024px; /* 小笔记本 */
--breakpoint-xl: 1280px; /* 标准桌面 */
--breakpoint-2xl: 1536px; /* 大屏 */

/* 容器宽度 */
.container-sm: 640px;
.container-md: 768px;
.container-lg: 1024px;
.container-xl: 1280px;
.container-2xl: 1400px;

/* 栅格 */
.grid-cols-1 {
  grid-template-columns: repeat(1, minmax(0, 1fr));
}
.grid-cols-2 {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.grid-cols-3 {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}
.grid-cols-4 {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.grid-cols-6 {
  grid-template-columns: repeat(6, minmax(0, 1fr));
}
.grid-cols-12 {
  grid-template-columns: repeat(12, minmax(0, 1fr));
}
```

### 响应式卡片布局

```css
/* Dashboard 卡片网格 */
.dashboard-grid {
  display: grid;
  gap: var(--space-4);
  grid-template-columns: repeat(4, 1fr);

  @media (max-width: 1280px) {
    grid-template-columns: repeat(3, 1fr);
  }
  @media (max-width: 1024px) {
    grid-template-columns: repeat(2, 1fr);
  }
  @media (max-width: 640px) {
    grid-template-columns: 1fr;
  }
}

/* 统计卡片网格 */
.stats-grid {
  display: grid;
  gap: var(--space-4);
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
}
```

---

## 🌙 暗色模式增强

```css
/* 暗色模式专项优化 */
.dark {
  /* K线图暗色优化 */
  .kline-up {
    fill: var(--color-success-400);
    stroke: var(--color-success-400);
  }
  .kline-down {
    fill: var(--color-error-400);
    stroke: var(--color-error-400);
  }

  /* 表格暗色优化 */
  .art-table th {
    background: var(--gray-800);
    color: var(--gray-300);
  }

  .art-table td {
    border-bottom-color: var(--gray-700);
  }
  .art-table tbody tr:hover {
    background: var(--gray-800);
  }

  /* 卡片暗色毛玻璃 */
  .art-card {
    background: rgba(255, 255, 255, 0.03);
    border-color: rgba(255, 255, 255, 0.08);
    backdrop-filter: blur(12px);
  }
}
```

---

## ♿ 无障碍设计

### 色彩对比度

```css
/* WCAG AA 标准 */
.text-primary {
  color: var(--gray-900);
} /* 对比度 > 4.5:1 */
.text-secondary {
  color: var(--gray-600);
} /* 对比度 > 4.5:1 */

/* 大文本（>18px 或 >14px 加粗） */
.text-large {
  color: var(--gray-800);
} /* 对比度 > 3:1 */

/* 交互元素焦点 */
:focus-visible {
  outline: 2px solid var(--color-primary-400);
  outline-offset: 2px;
}
```

### 触控优化

```css
/* 移动端触控区域 */
.touch-target {
  min-width: 44px;
  min-height: 44px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

/* 按钮最小尺寸 */
.btn {
  min-height: 40px;
}
```

### 减少动画

```css
@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}
```

---

## 🎯 快速开发指南

### 1. 新增页面模板

```vue
<template>
  <div class="page-container">
    <!-- 页面标题区 -->
    <div class="page-header">
      <h1 class="page-title">{{ pageTitle }}</h1>
      <div class="page-actions">
        <button class="btn btn-primary">主要操作</button>
      </div>
    </div>

    <!-- 统计卡片区 -->
    <div class="stats-grid">
      <ArtStatsCard v-for="stat in stats" :key="stat.key" v-bind="stat" />
    </div>

    <!-- 主内容区 -->
    <div class="page-content art-card">
      <!-- 表格或图表 -->
    </div>
  </div>
</template>
```

### 2. 数据显示格式

```typescript
// 货币格式化
formatCurrency(value: number): string {
  return new Intl.NumberFormat('zh-CN', {
    style: 'currency',
    currency: 'CNY',
    minimumFractionDigits: 2
  }).format(value);
}

// 百分比格式化
formatPercent(value: number): string {
  const sign = value >= 0 ? '+' : '';
  return `${sign}${value.toFixed(2)}%`;
}

// 数字格式化（千分位）
formatNumber(value: number): string {
  return new Intl.NumberFormat('zh-CN').format(value);
}

// 涨跌样式
getTrendClass(value: number): string {
  if (value > 0) return 'cell-profit';
  if (value < 0) return 'cell-loss';
  return '';
}
```

### 3. 颜色使用速查

| 场景      | 颜色 | CSS 变量              |
| --------- | ---- | --------------------- |
| 主要按钮  | 蓝色 | `--color-primary-400` |
| 上涨/盈利 | 绿色 | `--color-success-500` |
| 下跌/亏损 | 红色 | `--color-error-500`   |
| 警告/注意 | 橙色 | `--color-warning-500` |
| 信息提示  | 浅蓝 | `--color-info-500`    |
| 正文文字  | 深灰 | `--gray-700`          |
| 辅助文字  | 中灰 | `--gray-500`          |

---

## 📁 文件结构

```
src/
├── assets/
│   └── styles/
│       ├── core/
│       │   ├── variables.scss      # 设计令牌（颜色、字体、间距）
│       │   ├── typography.scss     # 字体系统
│       │   ├── components.scss     # 通用组件样式
│       │   └── animations.scss     # 动画规范
│       └── index.scss
├── components/
│   └── core/
│       ├── cards/                  # 卡片组件
│       ├── charts/                 # 图表组件
│       ├── tables/                 # 表格组件
│       └── layouts/                # 布局组件
└── views/
    └── [module]/                   # 各模块视图
```

---

## 🔄 更新日志

| 版本 | 日期 | 更新内容 |
| --- | --- | --- |
| 2.0.0 | 2026-05-15 | 扩展为全平台设计规范，新增 8 种页面模板，覆盖认证、仪表盘、列表、详情、表单、设置、异常、空状态等场景 |
| 1.0.0 | 2026-05-15 | 初始版本，定义色彩、字体、间距、组件规范 |
