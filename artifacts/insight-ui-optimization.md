# Insight 页面 UI 设计优化 — 交付概览

## TL;DR
6项设计优化全部完成：Hero简化、图表上移、设置面板统一、版本/偏差复盘重定位、一句话摘要

## 优化清单

| # | 优先级 | 改动 | 状态 |
|---|--------|------|------|
| 1 | P0 | Overview图表上移到决策卡之前（结论→证据→理由认知流） | ✅ |
| 2 | P1 | Hero简化：移除aside模型卡+exec pills，保留摘要+核心数字+3个metric chips | ✅ |
| 3 | P1 | 合并3个设置入口到统一InsightSettingsPanel（3个ElCollapse分组） | ✅ |
| 4 | P2 | 版本管理卡从Overview移除，入口合并到Hero操作chips | ✅ |
| 5 | P2 | 偏差复盘从Overview移至Diagnostic Tab末尾 | ✅ |
| 6 | P3 | Hero增加自然语言一句话摘要(executiveSummary) | ✅ |

## 变更文件

| 文件 | 变更类型 |
|------|---------|
| `index.vue` | 重写Hero区（简化+摘要+操作chips），移除forecast drawer |
| `InsightOverviewTab.vue` | 图表上移+移除偏差复盘+移除版本卡 |
| `InsightDiagnosticTab.vue` | 新增偏差复盘ElTable |
| `InsightSettingsPanel.vue` | 统一设置面板（3个ElCollapse分组） |
| `_hero.scss` | 新增hero-one-liner/hero-metric-chips/hero-action-chips样式，移除aside相关 |

## 验证
- vue-tsc: **0 errors** ✅
- vite build: **成功** ✅

## 认知流改进
- **改进前**: 结论→结论重复→推荐→历史跳跃→图表(第五位)→操作
- **改进后**: 一句话摘要→图表(证据)→可信度/国别(理由)→推荐→操作入口

## 设置面板架构
- **改进前**: 3个入口（forecastDrawer + settingsPanel + StructureTab按钮）
- **改进后**: 1个统一入口（520px Drawer，3个ElCollapse分组：预测参数/ML特征/季节&运行参数）
