# ADR-016: DDD 跨域编排豁免规则

**日期**: 2026-07-25 **状态**: 已接受 **决定者**: 工程保障团队

---

## 上下文

A-1 Phase 1 Legacy→DDD 迁移将 113 个模块从 `backend/modules/` 迁移到 `backend/src/apps/<domain>/infrastructure/`。迁移后扫描发现部分文件存在"跨域导入"（domain A 的 infrastructure 直接导入 domain B 的 infrastructure），需明确哪些是合理编排、哪些是违规。

## 决策

### 允许的跨域导入模式

以下模式属于 **DDD 编排层（Orchestration）**，允许跨域导入，不视为违规：

| 模式 | 说明 | 示例 |
| --- | --- | --- |
| **Workflow 编排** | workflow/infrastructure/nodes 直接导入 backtest/strategies infrastructure | `workflow/nodes/backtest_stock_node.py` → `backtest/infrastructure/experiment` |
| **EasyXT 适配层** | easyxt_core 作为外部 SDK 适配层，导入 trading/infrastructure | `easyxt_core/paper_trading.py` → `trading/infrastructure/paper_trade_engine` |
| **Service 聚合层** | backend/services/ 作为应用聚合层，跨域导入 infrastructure | `services/backtest_execution.py` → `backtest/infrastructure` + `trading/infrastructure` |

### 禁止的跨域导入模式

以下模式属于 **DDD 违规**，必须修复：

| 模式 | 说明 |
| --- | --- |
| Domain A 的 **domain** 层导入 Domain B 的 **infrastructure** | 领域层不应知道其他 bounded context 的实现细节 |
| Domain A 的 **infrastructure** 导入 Domain B 的 **domain** | 基础设施层不应直接消费其他域的核心领域模型 |
| 循环导入（A → B → A） | 任何形式 |

### 已审计的豁免清单

以下文件已被审计并标记为 DDD 编排豁免：

```
backend/src/apps/workflow/infrastructure/nodes/backtest_stock_node.py       # 编排豁免
backend/src/apps/workflow/infrastructure/nodes/factor_analysis_node.py      # 编排豁免
backend/src/apps/workflow/infrastructure/nodes/factor_analysis_chart_node.py # 编排豁免
backend/src/apps/workflow/infrastructure/nodes/factor_build_node.py         # 编排豁免
backend/src/apps/workflow/infrastructure/nodes/factor_build_pro_node.py     # 编排豁免
backend/src/apps/workflow/infrastructure/nodes/factor_ic_calculation_node.py # 编排豁免
backend/src/apps/workflow/infrastructure/nodes/factor_preprocess_node.py    # 编排豁免
backend/easyxt_core/paper_trading.py                                        # 适配层豁免
backend/services/dashboard_aggregate.py                                    # 聚合豁免（dashboard 跨域读聚合，ADR-025）
```

## 后果

### 正面

- 避免为编排层创建不必要的 application 层 facade，减少间接层
- workflow 引擎可以高效编排多个 bounded context 的功能
- 审查规则明确，减少误报

### 负面

- 需要人工判断"编排"vs"违规"的边界
- 未来如果 workflow 节点数量大幅增长，可能需要引入更正式的编排抽象

### 合规检查

- 所有豁免文件已在文件头部添加 `# DDD 编排豁免` 注释
- CI 中 `scripts/perm_lint.py` 可扩展以支持豁免白名单

---

**状态更新 (2026-07-26)**: 本 ADR 决策已在 A-1 Phase 1 Legacy→DDD 迁移中全面应用。113 个模块从 `backend/modules/` 迁移到 `backend/src/apps/<domain>/infrastructure/`，所有跨域编排豁免文件已审计标记。workflow 域作为编排层合法跨域导入多个 bounded context 的 infrastructure，CI 检查通过。
