# 仪表盘控制台重构交付报告

## 概述

将 `/dashboard/console` 页面从**全硬编码测试数据**重构为**真实 API 数据驱动**的项目首页。

## 修改文件清单

| 文件 | 操作 | 说明 |
| --- | --- | --- |
| `src/api/dashboard.ts` | 新建 | 仪表盘 API 聚合层，9 个数据源并发查询 + 降级策略 |
| `src/views/dashboard/console/modules/about-project.vue` | 重写 | 更新项目描述，快捷链接改为 量化分析/行情分析/库存分析/监控管理 |
| `src/views/dashboard/console/modules/card-list.vue` | 重写 | 从"总访问/在线/点击/新用户"改为 系统健康/CPU/内存/磁盘 实时卡片 |
| `src/views/dashboard/console/modules/active-user.vue` | 重写 | 从"用户柱状图"改为 系统资源面板（CPU/内存/磁盘进度条 + 网络流量 + 运行时长） |
| `src/views/dashboard/console/modules/sales-overview.vue` | 重写 | 从"月度访问折线图"改为 业务概览（策略数/回测数/因子数/数据源统计 + 快速跳转） |
| `src/views/dashboard/console/modules/new-user.vue` | 重写 | 从"新用户进度表"改为 最近事件表格（告警/回测/爬虫/系统事件） |
| `src/views/dashboard/console/modules/dynamic-stats.vue` | 重写 | 从"用户动态 feed"改为 服务状态面板（熔断器状态 + 版本信息） |

## 数据源

9 个后端 API 并发查询（任一失败不影响其他）：

| API                                                 | 用途                                       |
| --------------------------------------------------- | ------------------------------------------ |
| `fetchServerMetrics()`                              | CPU/内存/磁盘/网络/运行时长                |
| `fetchDashboardMetrics()`                           | 监控大盘（系统资源 + 熔断器 + 缓存命中率） |
| `GET /api/v1/scheduler/status`                      | 调度器状态                                 |
| `GET /api/v1/strategies/?page=1&page_size=1`        | 策略总数                                   |
| `GET /api/v1/backtest/?page=1&page_size=1`          | 回测总数                                   |
| `GET /api/v1/factor/registry-stats`                 | 因子总数                                   |
| `GET /api/v1/datacenter/sources?page=1&page_size=1` | 数据源统计                                 |
| `GET /api/v1/alerts/history?page=1&size=8`          | 最近告警                                   |
| `GET /api/v1/backtest/?page=1&page_size=5`          | 最近回测                                   |

## 设计决策

- **降级优先**：所有 API 调用内置 catch → 默认值，确保后端不可用时页面不白屏
- **Promise.allSettled**：9 个 API 并发请求，失败的不阻塞成功的
- **保持文件名**：复用原有组件文件名，避免路由改动
- **光主题友好**：使用设计令牌色（`text-success`/`text-warning`/`text-danger`/`text-theme`），自动适配亮暗主题
