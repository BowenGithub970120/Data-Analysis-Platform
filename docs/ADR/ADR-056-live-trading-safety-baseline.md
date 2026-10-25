# ADR-056: 执行域资金安全基线（真实下单必须受控）

## Status

Proposed（2026-10-25 复审产出，待 owner 评审；作为 Q-P0.6 依据）

> **与既有规划的关系**：本 ADR 是《quant_analysis 架构审计 v2》P0-2 的决策化。它约束的是 trading 域中**唯一会动真钱**的路径：实盘下单。

## Context

`POST /api/v1/exchange/order` 是一条**完整贯通的真实资金路径**（exchange_router → exchange_service → live_trading/execution → Binance/Bitget/OKX/Bybit 实盘 API）。而围绕它的安全机制几乎全部只存在于界面上：

| # | 事实 | 证据 |
| --- | --- | --- |
| 1 | 风控规则**零执行** | 规则存 `risk_manager_router.py:185` 进程内 dict；全仓 `risk_rule\|RiskRule\|check_risk` 排除该文件 → 0 命中；`place_order` 校验链（`exchange_service.py:189-215`）从不查规则 |
| 2 | **默认实盘** | `factory.py:154-161` `is_demo` 假 → 实盘 URL；新账户 `is_testnet` 默认 False（`exchange_router.py:52`） |
| 3 | 无金额/数量上限 | `execution.py:104-106` 仅校验 `amount > 0` |
| 4 | 下单**无幂等** | paper trade 有 `biz_req_no`（`paper_trade_router.py:47-48`），实盘无 |
| 5 | 风控规则**跨用户共享** | `_risk_rules` 模块级 dict；`_user_id(request)`（`:220`）取出未用 |
| 6 | 失败**语义误导** | `exchange_service.py:229-231` 失败返回 HTTP 200 + `code:1` |
| 7 | 报价失败**按 base 数量下单** | `live_trading/execution.py:68-77` 异常 → `return float(base_qty)`（现货买入量差 base/quote 倍数） |
| 8 | `live_trading/` 3,996 行**零测试** | 无任何测试文件 |

## Decision

1. **实盘必须显式 opt-in**：新账户默认 `is_testnet=True`；从测试网切实盘需**显式勾选 + 二次确认**，且实盘下单请求体必须携带 `live_ack: true` 之类的显式确认位（缺省即拒单）。
2. **风控必须接入下单路径**：下单前读取**持久化**的 BLOCK 级规则（最大回撤、单标的持仓上限、日交易次数、波动熔断）并执行；规则存储从进程内 dict 迁到 DB（按 `user_id` 隔离）。UI 上可配置但后端不执行的规则**视为不存在**（未接线的规则类型从枚举中移除，不留虚假选项）。
3. **限额为必填配置**：单笔最大金额、日累计最大金额、最大持仓比例——**缺失或为 0 时拒绝下单**（fail-closed），不接受"未配置 = 不限制"。
4. **下单幂等**：与 paper trade 对齐，强制 `biz_req_no`（唯一约束），重复提交返回原单而不重复下单。
5. **失败语义**：`place_order` 失败改抛 **HTTP 5xx + 错误码**（不再 200 + `code:1`）；前端按状态码判定。
6. **报价失败 fail-closed**：取不到 ticker 时**拒绝下单**（现状按 base_qty 下单必须删除）。
7. **最小测试底线**：`live_trading/` 4 个交易所客户端补 mock-HTTP 单测（不触真实 API），至少覆盖：签名生成、测试网/实盘 URL 选择、错误响应映射、幂等去重。

## Consequences

- **正面**：把"看起来有风控"变成"真的有风控"；默认安全（测试网优先、限额必填、失败即拒）；下单路径可测。
- **负面**：收紧后用户**必须先配置限额与风控**才能实盘下单（首次使用有一次配置成本）；下单接口签名与错误语义变更需前端同步（属破坏性变更，须同批改前端与契约测试）。
- **迁移期可回滚**：可先只做 1+3+5+6（不改存储、不改风控模型），再逐步做 2+4+7。
- **不做**：不引入券商/期货对接、不做资金托管、不做复杂风控引擎（先 fail-closed 基线）。
- **决策待 owner**：限额默认值（单笔上限建议按账户配置而非硬编码）、实盘 opt-in 的交互形态。
