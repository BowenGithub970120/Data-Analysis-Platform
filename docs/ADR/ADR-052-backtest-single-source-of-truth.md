# ADR-052: 回测结果单一事实源（双轨收敛）

## Status

Accepted（2026-10-25，owner 批准默认方案；收敛执行待 Q-P0 审计数据）

> **与既有规划的关系**：本 ADR 是审查报告四篇决策草案的第二篇，收敛动作排期 Q2-1（M3-6）。它是 ADR-005/ADR-028 双轨收敛尚未完成部分的收口决策。

## Context

回测结果**双轨存储**（2026-10-25 二次核查坐实，两条都是活路径，非死代码）：

- **活路径 A（legacy）**：前端 `backtest-hub` → `backtraderApi`（`src/api/quant/backtrader.ts`）→ `/api/v1/backtrader/*` → `backtest_service.py`（L141/156/167）→ `backend/src/db/backtest_history.py` → **`backtest_history` 表**（`data/app/unified.db`）。
- **活路径 B（DDD）**：`/api/v1/backtest/*` → `backtest/api/controllers.py`（L38 `get_backtest_repo` + L67/106/148/173/267/294 六端点）→ `SQLAlchemyBacktestRepository` → **`quant_backtests` / `quant_backtest_orders` / `quant_backtest_positions` 表**（同一 unified.db）。

两张表、两个仓储、两条写路径、两套读取语义。影响：① 同一笔回测在两表可能不一致，用户在不同入口看到不同结果；② **阻塞项目 P2 的读模型/CQRS-lite**——读优化前提是单一写路径；③ 阻塞 backtest 瘦身——不先收敛存储，拆内部子域会把双轨复制进每个子域。

## Decision

1. **Q-P0 先审计**（Q0-2，只读）：`backend/scripts/audit_backtest_dual_track.py` 产出两表行数、日期分布、`/api/v1/backtest/*` 与 `/api/v1/backtrader/*` 各自前端调用面、只写不读路径清单。审计报告落盘 `deliverables/gstack/backtest-dual-track-audit-2026-10-25.md`。
2. **默认方案（owner 2026-10-25 批准）**：以 `backtest_history` 为唯一记录源——数据重力（前端活路径与实际回测写入都在它上面）与读取消费面都在这边。`SQLAlchemyBacktestRepository` 改为映射 `backtest_history`（domain 模型不变，infrastructure 换表）；`quant_backtests` 三表降级为详情表（外键关联 `backtest_history.id`）或归档，以审计数据中"orders/positions 是否有独立消费方"的结论定。
3. **收敛动作按双轨纪律**：双写对拍 → 切读 → 停旧写 → 删旧路径，每步独立可回滚；**备份先行**（`db_snapshot.py --tag pre-converge-backtest`）；七步对拍协议沿用 Q3 迁移计划模板。
4. **行为锁**：backtest app 契约测试（已入库）作为回归底线；迁移期间任何数值口径变化须出对拍说明，禁止"顺便改口径"。

### 审计修正（2026-10-25，Q0-2 已完成）

Q0-2 只读审计（`backend/scripts/audit_backtest_dual_track.py`，报告 `deliverables/gstack/backtest-dual-track-audit-2026-10-25.md）推翻了"数据重力在 A 轨"的行数表述，但**强化了本决策**：

- A 轨 `backtest_history` **0 行**，但是唯一有生产写路径的一轨（`store/modules/quant-backtest.ts:147` 即发即忘同步，失败静默降级——0 行不能证明没写过，只证明没成功落库或没触发）。
- B 轨 `quant_backtests` 44 行全部是 **2026-05-20 单窗口创建的测试夹具残留**（41 pending/3 cancelled，零 completed；orders/positions 0 行）；无任何前端生产写客户端（唯一消费者是 dashboard 计数）。
- 因此收敛性质从"双活轨数据迁移对拍"降级为"**清理测试残留 + DDD 仓储改映射 A 表**"，风险显著下降；默认方案不变。
- **Q2-1 新增第一步（前置验证）**：真跑一次回测实证 A 轨端到端落库；若失败，先修 store 的静默降级（ADR-042 哲学：降级必须可见），再动存储收敛。

## Consequences

- **正面**：数据一致性（同一笔回测两入口一致）；解锁项目 P2 读模型/CQRS-lite；满足 backtest 瘦身（Q1-1）的前置条件。
- **负面**：触及在用的回测历史数据——必须备份先行；DDD 域模型若依赖 `quant_backtests` 特有字段（如 `initial_capital/commission/status` 生命周期态）会有映射成本，审计报告将量化这一项。
- **缓解**：七步对拍 + 每步可回滚 + 契约测试锁行为；审计只读零风险。
- **不做**：不借收敛之机重命名表/改 API 前缀；不动 `backtest_history` 既有列语义（纯加法）。
