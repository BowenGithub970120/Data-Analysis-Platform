# /monitor/server-monitor 性能消耗评估

**日期**：2026-08-03
**工作流**：工作流 1（代码审查 · 性能专项）
**参与成员**：Cody（代码审查师）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：**消耗偏重（Heavy）**。单次刷新成本仅「中等」（7 个 ECharts 实例 + 每 10s 两次并行请求，属正常大盘负载）。
- 真正的瓶颈：**keepAlive 缓存 + 组件缺 `onDeactivated`**。路由 `keepAlive: true`，但定时器/图表/监听的清理只写在 `onUnmounted`，而 keep-alive 下的页面离开不触发 `onUnmounted` → 10s 轮询、7 个 ECharts 实例、resize 监听在用户离开后**全部常驻后台并持续重绘**。
- 严重度分布：🔴严重 1 项 / 🟠高 2 项 / 🟡中 2 项 / 🟢低 3 项
- 阻塞 / 非阻塞：**非功能阻塞**，但属持续资源泄漏，建议尽快修复（P0）。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟡 有条件通过（修复 #1 泄漏后转 🟢） |
| 阻塞项数量 | 1（#1 keepAlive 后台泄漏） |
| 关键行动项 | 5 条 |
| 建议下一步 | 优先补 `onActivated`/`onDeactivated`，把清理逻辑下沉到 `onDeactivated`（或评估直接去掉 `keepAlive`） |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
|---|--------|------|---------|---------|---------|------|
| 1 | 🔴严重 | 内存泄漏 / 定时器 | `index.vue:268-273`(清理)、`:170`/`:251-266`(生命周期)、`router/modules/monitor.ts:21` | 组件仅 `onMounted`+`onUnmounted`，**缺 `onActivated`/`onDeactivated`**。keepAlive 下离开页面不触发 `onUnmounted`，导致 `stopAutoRefresh()`、`disposeAll()`、`removeEventListener('resize')` 全部不执行。`setInterval(10s)`（`useMonitorMetrics.ts:144`）永久后台运行。 | 增加 `onActivated`/`onDeactivated`，把 `stopAutoRefresh()` + `removeEventListener` + `disposeAll()` 移到 `onDeactivated`；`onUnmounted` 保留作兜底。 | Cody |
| 2 | 🟠高 | 轮询 / 可见性 | `useMonitorMetrics.ts:150-155` | `visibilitychange` 仅在**整页隐藏**时暂停轮询；SPA 路由切换（最常见、标签页仍可见）时轮询**不暂停**。与 #1 叠加 = 离开后台仍每 10s 拉取。 | 由 `onDeactivated` 控制轮询生命周期；`visibilitychange` 保留作「切到别的标签页」兜底。 | Cody |
| 3 | 🟠高 | 内存泄漏 / 图表 | `useServerCharts.ts:401-414` + `index.vue:271` | `disposeAll()` 只在 `onUnmounted` 调用，keepAlive 下不触发 → **7 个 ECharts(Canvas) 实例常驻内存**，并被后台轮询持续 `setOption` 重绘，canvas 显存/内存无法回收。 | 随 #1：在 `onDeactivated` 中 `charts.disposeAll()` 释放 canvas；`onActivated` 按需 `initAllCharts`（init 成本很低）。 | Cody |
| 4 | 🟡中 | 网络 / 竞态 | `useMonitorMetrics.ts:86-138` + `api/system/monitor.ts:292` | `fetchAll` **无 in-flight 防重入标志**；轮询 10s，但 `fetchServerMetrics` 超时达 **12s**。慢后端时上一轮未返回、下一轮已发起 → 并发请求，且两轮同时写响应式数据（last-writer-wins，可能闪现旧数据）。 | `fetchAll` 加 `inFlight` 标志（在途直接 return）；或共享 `AbortController` 取消上一轮；超时缩到 < 轮询间隔（如 8s）。 | Cody |
| 5 | 🟡中 | 事件监听 / ResizeObserver | `index.vue:262-265` + `useServerCharts.ts:377-398` | `window` resize 监听与 `ResizeObserver` 仅在 `onUnmounted` 移除；keepAlive 下永久驻留。离开后多次缩放窗口会反复对**隐藏 DOM** 上的 7 个图表 `resize()`（空耗 CPU + 潜在报错）。 | 随 #1 在 `onDeactivated` 中 `removeEventListener('resize')` + `chartResizeObserver.disconnect()`。 | Cody |
| 6 | 🟢低 | 渲染冗余 | `useServerCharts.ts:312-340` + `:353-356` | `initAllCharts` 每次 `dispose()`+重建 5 个 app 图表；`refreshAllCharts` 在 `appCharts.length===0` 时整批重建（重建比 `setOption` 贵得多）。正常轮询下不触发，但一旦进入空态会高频重建。 | 仅数据变化时用 `setOption` 增量更新；必要时 `setOption(opt, { notMerge:false, lazyUpdate:true })`。 | Cody |
| 7 | 🟢低 | 依赖 / 死代码 | `api/system/monitor-dashboard.ts`(整文件) | 业务实际走 `@/api/monitor/prometheus`，`monitor-dashboard.ts` **未被业务 import**（仅测试引用），属死代码。 | 删除该文件，或统一收敛到 prometheus 实现，减少混淆与维护负担。 | Cody |
| 8 | 🟢低 | 依赖体积 | `plugins/echarts.ts:11-84` | 已按需引入（`echarts/core` + `echarts/charts`），做得好；但全局注册 **12 种图表 + 14 个组件**，含本页未用的 Pie/Map/Radar/Candlestick/Treemap/Sankey 等。影响是**项目级首屏**成本，非本路由独有。 | 本路由级无需改动；如需瘦身可在构建期对 ECharts 做路由级分包 / 动态 import。 | Cody |

---

## 🏗️ 架构影响评估（keepAlive 缓存错配）

项目级 keep-alive 机制已确认：

- `src/components/core/layouts/art-page-content/index.vue:20` — `<KeepAlive :max="8" :exclude="keepAliveExclude">`
- `:22`/`:29` — 当 `route.meta.keepAlive` 为真时组件被缓存。server-monitor 的 `pageWrapperClass` 为 `is-full-width`（≠ `is-full-page`），故 `isFullPage` 为 false，**KeepAlive 确实包裹该路由**。

**错配链路**：`keepAlive: true`（缓存）→ 离开页面走 `onDeactivated` → `onUnmounted` 永不触发 → `stopAutoRefresh()` / `disposeAll()` / `removeEventListener('resize')` 不执行 → 定时器 + 7 实例 + 监听常驻。**单次修复 #1（补 `onDeactivated` 清理）即可把"离开页面后的后台开销"直接降为 0。**

兜底方案：若此页不需要保留滚动位置/表单状态，直接去掉 `router/modules/monitor.ts:21` 的 `keepAlive: true`，即可从框架层面彻底规避整类缓存泄漏——改动最小、最彻底。

---

## 🧪 测试覆盖评估

- `useMonitorMetrics`（含 `startAutoRefresh` / `stopAutoRefresh` / `fetchAll` 防重入逻辑）**无单元测试**（2026-07-31 合并报告已标注）。
- 生命周期清理逻辑（#1/#3/#5 的根因）**缺乏自动化回归测试**，导致 "keepAlive + 缺 onDeactivated" 这类泄漏在上线前未被捕获。
- 建议补充：针对 `onActivated`/`onDeactivated` 下定时器启动/停止、`disposeAll` 释放实例的组件测试，防止回归。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | 补 `onActivated`/`onDeactivated`，把清理逻辑（stopAutoRefresh + removeEventListener + disposeAll）下沉到 `onDeactivated`；`onUnmounted` 保留作兜底。一次性根治 #1/#2/#3/#5。 | Cody（前端） | P0 | 1 天内 |
| 2 | `fetchAll` 加 `inFlight` 防并发 + 将 `fetchServerMetrics` 超时从 12s 缩到 <10s（#4）。 | Cody（前端） | P1 | 2 天内 |
| 3 | 评估 server-monitor 是否真的需要 `keepAlive`；若不需要直接去掉 `router/modules/monitor.ts:21` 的 `keepAlive: true`（最彻底兜底）。 | Archi / Scarcity | P1 | 决策后 1 天内 |
| 4 | 图表 `resize`/`dispose` 生命周期与路由可见性绑定（随 #1 完成）：`onDeactivated` 中 `disposeAll()` + `chartResizeObserver.disconnect()` + `removeEventListener('resize')`。 | Cody（前端） | P0 | 随 #1 |
| 5 | 清理死代码 `api/system/monitor-dashboard.ts` + 评估 ECharts 路由级分包（#7/#8，低优先级）。 | Cody（前端） | P3 | 择期 |

---

## ⚠️ 待完善 / 已知局限

- 本次为**静态代码分析**，未做实际 Lighthouse / Performance profiling 量化（无运行时数据支撑，结论基于代码路径与机制推断）。
- `useMonitorMetrics` 及生命周期清理逻辑**缺少单元测试**，建议补回归测试（见测试覆盖评估）。
- ECharts 全局注册 12 图 14 组件属**项目级首屏**成本，非本路由独有的性能问题。
- 双数据源 `Promise.allSettled([fetchSystemMetrics, fetchDashboardMetrics])` 为过渡方案（历史报告 ADR-001），后端 `system_resource` 字段扩展后可合并为单端点，进一步降低网络开销。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：`server-monitor 性能消耗评估` 完整报告 —— 覆盖轮询/定时器、网络请求、渲染开销、内存泄漏、依赖体积 5 个维度，含 8 项发现（🔴1/🟠2/🟡2/🟢3）及优先级优化清单。本报告据此汇编。
- 主理人（Zhen）交叉验证：`art-page-content/index.vue` KeepAlive 包裹机制、`monitor.ts:21` 路由 meta、历史合并报告（2026-07-31）背景。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
