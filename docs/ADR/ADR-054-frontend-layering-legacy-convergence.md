# ADR-054: 前端量化分层规范与遗留收敛策略

## Status

Accepted（2026-10-25，Q0-4 已执行第一/三类处置）

> **与既有规划的关系**：本 ADR 是审查报告四篇决策草案的第四篇。它把 ADR-008（store 拆分计划）与 ADR-019（前端数据访问标准）从"计划"推进到"执行面"，并裁决 v3 路由替代空壳问题。

## Context

前端量化域三个结构性问题（2026-10-25 审查实证）：

1. **遗留被"软隐藏"**：5 个 `isHide` 路由合计 ≈10,127 行仍在仓库（workflow 3,872 / experiment 1,941 / live-trading 2,150 / paper-trade 1,249 / strategy-template 915）。`strategy-workbench`（796 行）宣称"P2-1 替代 workflow + experiment"，实际 `goToWorkflow()`/`goToExperiment()` 直接 `router.push` 跳回被隐藏的旧路由——**替代未发生，壳把债藏进了菜单**。
2. **分层不一致**：repository 层只覆盖 4/9 store；`src/api/quant/index.ts` 只桶导出 2/20；`quant-shared.ts`（174 行）自述职责膨胀（承载 4 种弱关联域，ADR-008 计划拆分未做）；3 个 store 无测试；19 个文件 >500 行（最大 `AICopilotDrawer.vue` 822 行）。
3. **删除面证据**（Q-P0 执行前全仓核查）：`strategy-template` 全仓仅路由定义引用，能力已被 `strategy/components/TemplatesTab.vue` + `strategy/constants/templates/`（5 模板 1,025 行）吸收（`useStrategyTemplates.ts` 用本地常量 + `strategyApi`，不碰旧 API 客户端）；e2e（`smoke-backtest.spec.ts` 等）只访问 `/quant-analysis/backtest`，不碰将删路由。

## Decision

1. **遗留三类处置**：
   - **直接删（Q-P0 已执行）**：`strategy-template`（915 行，路由 + 目录，已证明被吸收）；`strategy-workbench` 壳（796 行，路由 + 目录——可视化编排与"策略工作台列表"是两个东西，壳不该假装替代）。
   - **真吸收后删（Q-P2）**：`paper-trade` / `live-trading` → trading 管理壳。前置：核对 `trading/index.vue` 三 Tab（模拟/实盘/风控）对旧页面能力的覆盖，缺啥补啥再删。
   - **产品决策（Q-P0 已执行推荐项）**：`workflow` / `experiment` **取消 isHide**。依据：后端 workflow app 9,989 行 + 30 个插件节点、experiment runner 929 行是真实生产能力，可视化编排编辑器是独立有效功能；隐藏它们只服务了一个并未发生的"替代"。
2. **分层统一（Q-P1）**：9 个 store 全部经 repository（factor/strategy 域补齐，或写 ADR 豁免理由，二选一不留灰色）；`api/quant/` 按上下文重组三个 barrel（research / validation / execution）；`quant-shared` 按 ADR-008 拆 4 个（quant-bridge / quant-eval / quant-results / quant-regime）；3 个无测试 store 补测试。
3. **500 行铁律**：19 个超标文件分 Q-P1/Q-P2 两批消化（backtest-hub / factor 优先），纳入 pre-commit 监控。
4. **后端模板路由本期保留**：`strategy_template_router`（`/api/v1/strategy-templates`）受 strategies 契约测试保护（`test_api_contract.py:42`），旧视图删除后前端零调用，成为孤儿面——连同 `src/api/quant/strategy-templates.ts` 客户端（仅剩其自有测试消费）留 Q-P1 评估下线，届时同步改契约基线。本期不动，保持 Q-P0 可逆性与契约稳定。

### 复审修正（2026-10-25 晚，架构审计 v2 / P0-1）

决策 1 第三类"取消 workflow/experiment 的 isHide"所依据的前提——**"workflow 30 节点是真实生产能力"——被审计 v2 证伪**：生产装配下 `GET /api/v1/workflow/nodes` 返回 `data: []`，41 个节点实现（≈4,780 行）因**无人 import 节点模块 + node_loader 指向不存在的目录**而完全不可达，可视化编排实际处于不可用状态（ADR-055 决策化）。

处置：**保留 un-hide 决定，但加前置条件**——先做 Q-P0.5 修好注册表（1 文件 + 1 条断言节点数的契约测试），再让 workflow 进入菜单；否则等于把空功能推到用户面前。ADR-055 同时要求加载器"扫描为空必须 raise"，把这类断裂从运行期搬到启动期。

**同时修正本 ADR 的量级表述**：决策 2 说"9 个 store 全部经 repository"不准确——9 个 store 中 **4 个经 repository、4 个是纯本地状态（无远端数据，仓储层不适用）、1 个（quant-strategy）经 `@/logic` 旁路直连 api**；真正的破口只有 quant-strategy 一处，但"3 个 store 无测试"的表述**严重低估**：真实缺口是 **70 个 composable 零行为测试**、3 个 store 仅"导出存在"冒烟断言。Q-P1 第 2 项据此重排。

## Consequences

- **正面**：菜单即真实功能面（workflow/experiment 恢复可见）；Q-P0 批删除 −1,711 行死代码（915 + 796）；数据流"哪来哪去"可预测（Q-P1 后）。
- **负面**：删除路由影响 i18n 两键、`API_PREFIX.STRATEGY_TEMPLATE` 一项、路由表三项——已同批同步；workflow/experiment 恢复可见后菜单多两项，属预期（真实功能本该可见）。
- **缓解**：每个删除独立可 revert；e2e/权限配置同批核查（本轮实证零影响）。
- **可逆性**：纯前端删除 + 路由元信息调整，`git revert` 即回，无数据面。
