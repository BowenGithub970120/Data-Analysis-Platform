# server-monitor 与 cache 冗余度裁定报告

**日期**：2026-08-03
**工作流**：工作流 2（系统设计 / 架构裁定）
**参与成员**：Archi（系统架构师）

---

## 📌 TL;DR（执行摘要）

- **裁定结论：部分重叠但不冗余。** 两页面分属「系统/应用可观测性大盘」与「缓存管理与巡检工具」两个不同架构边界。
- 唯一表面交集是「缓存命中率」，但数据源、指标层次、用途均不同，不构成功能冗余。
- 用户「有 cache 就够了」的判断属范畴错误——cache 是控制台（operate / DML），server-monitor 是看板（watch / observability），二者不可互相替代。
- **cache 绝不可移除**（唯一缓存 DML 入口）；server-monitor 默认保留，仅当已具备可访问的 Grafana+Prometheus 同等看板时才可条件性移除。
- 若保留 server-monitor，其既有的 keepAlive 轮询泄漏（见前次性能报告）是**保留的前置必改项**。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟢 通过（无需合并/移除，仅需标签消歧） |
| 冗余判定 | 部分重叠但不冗余 |
| 建议动作 | 保留两者；server-monitor 命中率标签需消歧；保留前须修 keepAlive 泄漏 |
| 可移除项 | 仅 server-monitor（需满足外部看板前提）；cache 永不移除 |
| 建议下一步 | 确认是否已有 Grafana+Prometheus 等价可观测性，据此决定 server-monitor 去留 |

---

## 需求与目标

用户提出疑问：`/monitor/server-monitor` 菜单是否「没啥用」，是否 `cache` 菜单已足够覆盖其职能。本裁定目标：

1. 厘清两个页面的功能边界与数据来源；
2. 判定功能重叠度与冗余性；
3. 给出保留 / 合并 / 移除的架构建议及前提条件。

---

## 高层设计（功能对比）

| 维度 | server-monitor | cache | 是否重叠 |
|------|----------------|-------|---------|
| 页面定位 | 系统/应用实时性能监控大盘（遥测/observability） | 缓存管理与巡检工具（运维 DML） | 否，不同架构边界 |
| 核心对象 | CPU/内存/磁盘/网络/HTTP延迟/慢请求/缓存命中率趋势/DB耗时/CircuitBreaker | Key 列表、L1 命中率、L1 条目、Redis(L2) 状态 | 否 |
| 写操作(DML) | 无 | 查看值、删单 Key、清命名空间、清全部（带权限+二次确认） | 否，cache 独有 |
| 系统级遥测(CPU/内存/磁盘/网络) | 有（fetchSystemMetrics） | 无 | 否，server-monitor 独有 |
| 实时趋势 | 有（10s 轮询 + 60 点滑动窗口） | 无（仅 onMounted 一次 + 手动刷新） | 否 |
| 缓存命中率 | 应用级命中率「时间序列趋势」（Prometheus，诊断用） | L1 本地命中率「快照%」+ Redis L2 状态（健康巡检用） | 仅该单项表面相交，实质不重复 |
| 数据源 | `@/api/monitor/prometheus` + `@/api/system/monitor` | `@/api/monitor/cache` | 否，完全独立 |
| 权限点 | `monitor:server-monitor` | `monitor:cache` | 否，独立授权 |
| 路由 keepAlive | true（is-full-width） | true | 同机制、不同域 |

---

## 关键决策记录（ADR）

**ADR-003：server-monitor 与 cache 不冗余，二者保留，仅标签消歧**

- **状态**：已裁定（Accepted）
- **背景**：用户质疑 server-monitor 被 cache 覆盖。
- **决策**：不合并、不移除。server-monitor 定位「可观测性看板」，cache 定位「缓存管理控制台」，二者互补。唯一收敛动作 = 命中率标签消歧，避免用户误以为是两个重复数字。
- **标签消歧方案**：
  - server-monitor 的命中率图标注「**应用缓存命中率（趋势）**」；
  - cache 的命中率卡标注「**L1 本地命中率（快照）/ Redis 状态**」。
- **后果**：
  - 保留 server-monitor 的不可替代价值：系统级遥测（CPU/内存/磁盘/网络，cache 零覆盖）+ 实时趋势 + 应用性能诊断（HTTP延迟/慢请求/DB耗时/CircuitBreaker）。
  - 若将 server-monitor 命中率趋势从 cache 视角审视，二者口径可能不同，需避免混淆。

---

## 可运维性

- **数据源独立性**：server-monitor 依赖 Prometheus + 系统指标 API；cache 依赖缓存管理 API。任一处故障不影响另一页。
- **运维角色差异**：server-monitor 面向「需要看系统健康的人」，cache 面向「需要管理缓存内容的人」，权限点分离（`monitor:server-monitor` vs `monitor:cache`）。
- **泄漏风险（保留前置条件）**：server-monitor 当前存在 keepAlive + 缺 `onDeactivated` 的轮询泄漏（详见 `code-review-server-monitor-perf-2026-08-03.md`）。**若保留，必须先修**；若移除，泄漏随页面删除自然消失。

---

## 测试策略

- 标签消歧改动属纯前端文案，回归重点：两页命中率指标数值口径未被误改、文案正确渲染。
- 若后续决定移除 server-monitor：需补充「无 server-monitor 入口时路由/菜单不报错」的回归测试，并确认缓存管理（cache）能力不受影响。
- 若保留并修复泄漏：需补充用例验证「离开 server-monitor 路由后 10s 轮询停止、ECharts 实例被 dispose」。

---

## 文档结构

- 本报告为架构裁定，关联文档：
  - 性能评估报告：`code-review-server-monitor-perf-2026-08-03.md`（泄漏证据）
  - 系统合并设计：`system-design-server-monitor-merge-2026-07-31.md`（页面瘦身历史）
- 建议在产品文档/菜单 tooltip 中体现「server-monitor=系统看板，cache=缓存管理」的职责区分，减少用户认知混淆。

---

## 风险与权衡

### 重叠点分析（聚焦「缓存命中率」是否真重复）
**不重复**，三点理由：
1. **来源与层次不同**：server-monitor 命中率来自 Prometheus（应用整体缓存命中率时序趋势，诊断用）；cache 命中率来自 `@/api/monitor/cache` 的 fetchStats（L1 本地当前快照% + Redis L2 状态，巡检用）。口径可能不同。
2. **用途不同**：前者服务可观测性/故障诊断（趋势、拐点、关联流量/延迟）；后者服务缓存子系统健康巡检+管理（现在健不健康、能否删/清）。一是 watch，一是 operate。
3. **缺失任一都损失能力**：去掉 server-monitor 趋势→失去缓存性能退化时序洞察；去掉 cache 快照→失去管理语境下 L1/L2 健康一眼判断。互补非冗余。

### server-monitor 去留权衡
- **可移除前提**（全部满足才可移除）：
  1. 已部署 **Grafana + Prometheus** 且其看板覆盖 CPU/内存/磁盘/网络/HTTP延迟/缓存命中率趋势等同等指标；
  2. 上述外部看板对「需查看监控的角色」**可访问**（自托管产品须客户侧也有等价能力，否则不可移除）；
  3. server-monitor 非产品/合规硬性要求（无「必须提供应用内监控」SLA）；
  4. cache 管理能力保留。
- **必须保留前提**（满足任一即保留，且须先修 keepAlive 泄漏）：
  1. 无对等、角色可访问的外部可观测性（团队/客户无 Grafana 访问）；
  2. 需要自包含、零依赖的监控视图；
  3. 需把系统遥测（磁盘/网络等）与缓存管理并列呈现给同一操作者；
  4. 产品定位要求「开箱即用」的运维大盘。
- **cache 绝不可移除**：任何情况下，cache 是唯一的缓存 DML/巡检入口，无可观测性工具可替代。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | server-monitor 命中率图与 cache 命中率卡做**标签消歧**（标注「趋势/快照」与「L1/Redis」来源） | 前端 / Docu | P2 | — |
| 2 | **确认是否已有 Grafana+Prometheus 等价可观测性**，据此拍板 server-monitor 去留 | 架构 / 用户 | P1 | — |
| 3 | 若保留 server-monitor：**必须先行修复 keepAlive 轮询泄漏**（补 `onDeactivated` 停止轮询+释放图表，见 perf 报告 P0 项） | 前端 / Cody | P0（保留时） | — |
| 4 | 若决定移除 server-monitor：删除路由+组件+Prometheus 相关依赖，补回归测试，cache 能力不受影响 | 前端 / 架构 | P1（移除时） | — |

---

## ⚠️ 待完善 / 已知局限

- 本报告基于前端代码静态分析，未实际访问后端 Prometheus / Grafana 实例验证「外部看板是否已覆盖同等指标」——**去留决策高度依赖该前提，须用户/运维确认**。
- server-monitor 与 cache 的「缓存命中率」口径是否真的不同，需在数据源层（fetchStats vs fetchDashboardMetrics→transformCacheHitRate）进一步核对；本报告按架构职责推断为不同，但未逐一比对数值定义。
- 若最终移除 server-monitor，其泄漏问题随之消失，无需单独修——这是移除方案的隐性收益。

---

## 📚 数据来源 & 成员产出索引

- Archi（系统架构师）原始产出：server-monitor vs cache 冗余度裁定（功能对比表、重叠点分析、推荐方案、前提条件清单），见本文正文。
- 关联性能评估：`deliverables/engineering-assurance/code-review-server-monitor-perf-2026-08-03.md`（keepAlive 轮询泄漏证据，作为本裁定「保留前置条件」的事实基础）。
- 关联设计历史：`deliverables/engineering-assurance/system-design-server-monitor-merge-2026-07-31.md`。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
