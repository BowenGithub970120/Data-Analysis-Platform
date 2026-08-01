# 服务器监控页面合并 — 实施报告

**日期**：2026-07-31 **工作流**：工作流 2（系统设计）+ 工作流 1（代码审查） **参与成员**：Archi（架构师）、Cody（代码审查师）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：**合并完成，vue-tsc 零错误**。12 张卡片 → 8 张核心卡片，2 个 Tab → 单页两列布局
- 删除 5 张低价值卡片：健康状态（Supabase 直连安全债）、网络流量（累计值无意义）、进程信息（静态）、系统信息（静态）、重复的 system_resource（Prometheus）
- 3 个 composable → 2 个（新建 `useMonitorMetrics` 合并双数据源，简化 `useServerCharts`）
- 净减约 350 行代码，统一刷新按钮和 10s 轮询

---

## 🎯 核心结论卡片

| 项目       | 内容                   |
| ---------- | ---------------------- |
| 整体评级   | 🟢 通过                |
| 阻塞项数量 | 0                      |
| 关键行动项 | 0（已完成）            |
| 建议下一步 | 后端重启后验证页面渲染 |

---

## 📐 合并方案总结

### 删除的卡片（5 张）

| 卡片 | 原因 | 代码变更 |
| --- | --- | --- |
| 健康状态卡片 | Supabase 直连安全债，且 Supabase 挂了整个应用都不可用 | 删除模板 L8-35，删除 `fetchHealthCheck()`、`HealthCheck` 类型、`useSupabase` import、`getSupabase()` |
| 网络流量 | 展示累计字节数（bytes_sent/recv）非实时速率，无运维价值 | 删除模板 L127-154 |
| 进程信息 | 纯静态快照，不应参与 5s 轮询 | 删除模板 L157-182 |
| 系统信息 | 纯静态快照，不应参与 5s 轮询 | 删除模板 L185-216 |
| 系统资源（Prometheus） | 与系统资源区的 CPU/内存/磁盘重复 | 删除模板 L287-295，删除 `renderSystemResourceChart`、`systemResourceChartRef` |

### 保留的卡片（8 张）

| 卡片 | 位置 | 数据源 | 理由 |
| --- | --- | --- | --- |
| CPU 仪表盘 | 左列 | `fetchSystemMetrics()` → cpu | 核心资源指标 |
| 内存仪表盘 | 左列 | `fetchSystemMetrics()` → memory | 核心资源指标 |
| 磁盘使用情况 | 左列 | `fetchSystemMetrics()` → disk | 运维必备 |
| HTTP 延迟热力图 | 右列 | `fetchDashboardMetrics()` → http_latency | 性能诊断 |
| 慢请求 Top10 | 右列 | `fetchDashboardMetrics()` → slow_requests | 性能诊断 |
| 缓存命中率 | 右列 | `fetchDashboardMetrics()` → cache_hit_rate | 缓存效果监控 |
| DB 查询耗时分布 | 右列 | `fetchDashboardMetrics()` → db_query_duration | SQL 性能诊断 |
| CircuitBreaker 状态 | 右列 | `fetchDashboardMetrics()` → circuit_breaker | 有真实数据（4 个预注册熔断器） |

### 关键架构决策

**ADR-001: 数据源不统一到单一端点**

后端 `GET /api/v1/monitor/metrics` 的 `system_resource` 字段只返回 `{cpu, memory, disk, network_in, network_out}` 5 个字段，缺少 `disk_list`（磁盘分区列表）、`cpu_count`（CPU 核心数）、`cpu_frequency`（频率）、`memory_used/total`（内存详情）。前端需要这些详细信息才能正确渲染 CPU 仪表盘（显示核心数）、内存仪表盘（显示 used/total）、磁盘列表（显示各分区详情）。

**决策**：保留双数据源 `Promise.all([fetchSystemMetrics(), fetchDashboardMetrics()])`，待后端扩展 `system_resource` 字段后可以简化为单端点。

---

## 📂 文件变更清单

### 新建

- `src/views/monitor/server-monitor/composables/useMonitorMetrics.ts` — 合并双数据源，统一 10s 轮询

### 修改

- `src/views/monitor/server-monitor/index.vue` — 去掉 ElTabs，单页两列网格，删 5 张卡片
- `src/views/monitor/server-monitor/composables/useServerCharts.ts` — 移除 systemResourceChartRef，合并 init/refresh，抽取工厂函数
- `src/api/monitor/prometheus.ts` — 删除 SystemResourceData、fetchSystemResources、transformSystemResource
- `src/api/system/monitor.ts` — 删除 fetchHealthCheck、HealthCheck、useSupabase、getSupabase
- `src/api/dashboard.ts` — 移除 SystemResourceData/CircuitBreakerState 外部 import，内联类型；删除 fetchCircuitBreakers
- `src/api/monitor/__tests__/prometheus-transform.test.ts` — 移除 transformSystemResource 测试用例

### 删除

- `src/views/monitor/server-monitor/composables/useServerMetrics.ts`
- `src/views/monitor/server-monitor/composables/useAppMetrics.ts`

---

## ✅ 行动清单

| # | 行动 | 负责角色 | 紧急度 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | 后端重启验证页面渲染 | Scarcity | P1 | ⏳ 待执行 |
| 2 | 后端扩展 `system_resource` 字段（加 disk_list/cpu_count 等） | Scarcity | P2 | 可选优化 |
| 3 | 扩展后可简化为单一 API 端点 | Scarcity | P3 | 远期优化 |

---

## ⚠️ 待完善 / 已知局限

- 双数据源 `Promise.all` 是过渡方案，后端 `system_resource` 字段扩展后可以合并为一次 API 调用
- 没有新增单元测试覆盖 `useMonitorMetrics`（旧 composable 也无测试）
- 如果后端 `system_resource` 的 disk_list 在 `fetchSystemMetrics()` 中返回的是 `disk` 而非 `disk_list`，`useMonitorMetrics` 已做兼容处理：`Array.isArray(m.disk) ? m.disk : (m.disk_list ?? [])`

---

## 📚 数据来源 & 成员产出索引

- Archi（架构师）原始产出：架构合并评估（卡片评估矩阵、布局方案、ADR）
- Cody（代码审查师）原始产出：代码审查报告（安全债、路由冲突、代码重复）
- backend-researcher：后端 `GET /metrics` 端点完整字段分析，CircuitBreaker 部署确认
- frontend-researcher：前端文件行号清单、删除/保留代码精确范围

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
