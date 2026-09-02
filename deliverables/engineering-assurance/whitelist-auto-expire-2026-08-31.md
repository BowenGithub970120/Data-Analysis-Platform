# 白名单自动过期机制：设计与交付报告

**日期**：2026-08-31 **工作流**：跨工作流（系统设计 + 代码审查 + 测试 + 文档） **参与成员**：Archi（系统架构师）/ Cody（代码审查师，code-reviewer-2）/ Tessa（测试专家，testing-expert-2）/ Docu（技术文档师）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：为 `freshness_scan.py` 的"上游停更/滞后"型白名单条目新增**自动探测 + 自动解除**机制。上游恢复发布后，扫描自动将该表从白名单摘除并回归 CRIT 监控，无需人工删条目。
- **方案**：采用 **方案 B（观测本地库 `max(date)` 是否突破停滞上限）**，零网络调用、与现有扫描同源，稳健且零新增故障面。方案 A（扫描期直接探测上游 API）被否决。
- **严重度分布**：🔴严重 0 项 / 🟠高 0 项（审查发现的 2 项 🟠 已修复）/ 🟡中 0 项 / 🟢低 若干（可维护性建议，已采纳其中 2 项）
- **阻塞 / 非阻塞**：无阻塞项。实现、审查、测试、文档四环全部完成且绿灯。
- **落地状态**：代码已改（未提交，待你 review 后 commit）、ADR-004 已落盘、runbook 已更新、20 项回归测试全过、ruff 0 错误。

---

## 🎯 核心结论卡片

| 项目       | 内容                                       |
| ---------- | ------------------------------------------ |
| 整体评级   | 🟢 通过（可合并，需人工 commit）           |
| 阻塞项数量 | 0                                          |
| 关键行动项 | 4 条（见下方行动清单）                     |
| 建议下一步 | 人工 review 改动 → 提交 → husky 全绿后合并 |

---

## 1. 设计决策（Archi / 方案 B）

- **机制**：白名单条目支持结构化 `WhitelistEntry(kind, stagnation_ceiling, date_cols, ...)`。
  - `kind=STALE_RECOVERABLE`（"上游停更/滞后可恢复"型）：扫描时若观测到本地库最新日期 `observed > stagnation_ceiling`，则**自动从白名单摘除、回归 CRIT 监控**，并写入账本文件 `_whitelist_auto_expired.json`（**不回改写 `.py` 源码**）。
  - 其余 kind（`STATIC`/`DESIGN_EMPTY`/`UNREACHABLE`）永不自动过期，保持人工处理。
- **观测逻辑**：复用扫描已算好的 `record["max_date"]`；对 `euro_milk_price` 这类 `period="2024M12"` 通用解析不了、走 `no_date_column` 分支的表，用 `date_cols=("year","month")` 补算观测日（`month=0` 兜底为 12 月，真实月份优先排序）。
- **持久化**：账本 `data/cattle_global/_whitelist_auto_expired.json`，原子写（tmp+replace），幂等，可审计、可人工回滚（`--restore-whitelist KEY`）。
- **fail-safe 三道防线**：`observed is None`（库/列读不到）→ 保留；`observed ≤ ceiling` → 保留；任何异常 → 保留（绝不因异常误摘除）。
- **方案 A 否决理由**：扫描循环引入上游 API 网络调用会新增鉴权/超时/稳定性故障面（"反讽地让监控受上游可用性拖累"），本场景非必需。

**纳入自动过期的 3 张表**（均已核实真实 `max ≤ ceiling`，零误判风险）：

| 表 | kind | ceiling | 观测列 | 依据 |
| --- | --- | --- | --- | --- |
| `europe.euro_milk_price` | STALE_RECOVERABLE | 2024-12-31 | year+month | 上游 2024 停更，真实观测 2024-12-01 |
| `agridata.agridata_raw_milk_prices` | STALE_RECOVERABLE | 2026-07-31 | end_date | 上游滞后约 1 月，走正常解析 |
| `grace.grace_tws` | STALE_RECOVERABLE | 2026-03-01 | date | 本地 CSV 滞后 |

**仍须人工处理的条目**（保持 STATIC，未纳入自动过期）：

- `uruguay.inac_exportacion_mercados`（design_empty，unavailable=True）
- `brazil.ipea_*`（上游整站不可达，需可达环境复核）
- `brazil.ibge_slaughter_state`（州级 trimestre 文本列无法解析）
- `argentina.ipcva_precios_gancho` / `ipcva_precios_pie`（**date 列混有 2023 停滞行与 2026 行**，`_parse_max_date` 取真实最大=2026-03-10，与 ceiling 2023-10-31 比较会**立即误过期、假恢复**，故保守保留 STATIC，Cody 评估该判断合理）

> ADR 全文：`deliverables/engineering-assurance/ADR-004-whitelist-auto-expire.md`

---

## 2. 实现改动（主理人落地）

唯一改动文件：`backend/src/apps/crawler/cattle_global/scripts/freshness_scan.py`

- 新增 `WhitelistKind(str, Enum)` 与 `@dataclass WhitelistEntry`。
- `WHITELIST_TABLES` 类型由 `dict[str, str]` 升级为 `dict[str, "WhitelistEntry | str"]`，3 个目标条目改为 `WhitelistEntry(kind=STALE_RECOVERABLE, ...)`，其余保持纯字符串（coerce 为 STATIC，行为不变）。
- 新增函数：`_as_entry` / `_observed_from_cols` / `_evaluate_auto_expire` / `_load_ledger` / `_save_ledger` / `_ledger_record` / `_effective_whitelist_keys`。
- 扫描循环集成：
  - `max_date` 计算后：对 STALE_RECOVERABLE 且 `max_date is None` 且有 `date_cols` 的表补算观测日（治 `euro_milk_price` 的 period 遮蔽）。
  - 后置降级循环：对 STALE_RECOVERABLE 条目先评估，过期则**不降级、留 CRIT 并写账本**；否则按原逻辑降级 WHITELISTED。
  - 新增 CLI `--restore-whitelist KEY`（从账本移除指定表，回滚人工再白名单）。
  - summary 增加 `auto_expired_whitelist` 字段，`logger.warning` 输出过期 key（沿用 ADR-002 可观测性约定）。

---

## 3. 审查发现与修复（Cody / code-reviewer-2）

**功能审查结论：通过**。核心 fail-safe 三道防线成立、无安全/性能回归、ipcva 保守判断合理。

审查中标记的 2 项 🟠 阻断项（husky 会拦合并）**已全部修复并复验**：

| # | 严重度 | 问题 | 修复 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | 🟠 | Ruff UP037 ×5：冗余引号类型注解（`from __future__ import annotations` 下多余） | `ruff --fix` 自动去引号 | ✅ 已修复，复检 0 错误 |
| 2 | 🟠 | `_observed_from_cols` 异常安全缺口：仅 `except sqlite3.Error`，`int(row[0])` 遇非数值抛 `ValueError` 会冒泡出 `main()` 致整扫描崩溃 | 扩为 `except Exception: return None`（观测失败=保守保留，绝不崩溃） | ✅ 已修复并验证（非数值列/缺列均返回 None 不崩） |

顺手采纳的可维护性建议：

- 🟡 `month=0` 排序边界：改为 `CASE WHEN month=0 THEN -1 ELSE month END` 让真实月份优先，避免年度占位行误判为最新。
- 其他 🟡（死枚举值、混合类型收窄、账本时间戳口径、并发保护、循环内重复计算）为建议项，本期未强制改动（行为正确且保守）。

---

## 4. 测试覆盖（Tessa / testing-expert-2）

新文件：`backend/src/apps/crawler/cattle_global/tests/test_whitelist_auto_expire.py`（**20 项全过**，~0.17s，无外部依赖）

| 覆盖点 | 内容 |
| --- | --- |
| ① `_as_entry` 兼容 | 纯字符串→STATIC；WhitelistEntry 原样返回；`WHITELIST_TABLE_ENTRIES` 全量 coerce 正确 |
| ② `_observed_from_cols` | month=0→兜底 12 月（2024-12-01）；多年份取最新；缺列/整表缺失/有行缺列三种 fail-safe 均返回 None 不抛异常 |
| ③ `_evaluate_auto_expire` | current(≤ceiling)→(False,…)、recovered(>ceiling)→(True,…)、missing(None)→(False,None)、无 ceiling→永不、边界等于 ceiling 不触发 |
| ④ 账本 | 缺失文件→`{auto_expired:[]}`；save/load 往返一致；同 key 连写两次仅 1 条（幂等）；`_effective_whitelist_keys` 过期后剔除、回滚后恢复 |
| ⑤ 集成（走 `main()`） | period 列遮蔽 year→走补算路径；recovery(2025 数据)→`auto_expired_whitelist` 含 key、状态 CRIT、账本生成；stale(仅 2024)→保持 WHITELISTED、不写账本；`--restore-whitelist` 回滚后恢复 WHITELISTED |
| ⑥ 回归 | `test_data_integrity.py::test_freshness_no_regression_against_baseline` 仍 PASSED（读独立 frozenset，未受值类型变化影响） |

**验证结果**：`pytest` 20 passed / 0 failed；`ruff` All checks passed；未污染真实 `data/cattle_global/`（DB/账本均落 `tmp_path`）。

---

## 5. 文档更新（Docu / tech-writer）

`backend/src/apps/crawler/cattle_global/docs/runbook_stale_sources_2026-08-31.md`：

- 第 2 节由"手动删除 euro_milk_price 白名单条目"重写为"STALE_RECOVERABLE 表白名单自动过期"，含废弃标注、机制说明、3 张表 ceiling/观测列表格、三种验证方式、`--restore-whitelist` 回滚命令。
- 第 4 节补充"仍需人工移除的条目"清单 + ipcva 暂未纳入自动过期说明。
- 保留 faostat_trade 重跑 SOP 与 eurostat TTL 章节（与本机制无关）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 人工 review `freshness_scan.py` 改动 → 提交（husky 已确认 ruff/pytest 全绿） | 人类工程负责人 | P0 | 本次会话结束前 |
| 2 | 将 `faostat_trade` 接回 fetch_all/FAOCollector 管线（当前 orphaned，非本机制范围，但属上游恢复后重跑前置） | 人类工程负责人 | P1 | 下个迭代 |
| 3 | 上游（Eurostat agr_r_milkpr / Agridata / GRACE CSV）恢复发布后，观察下轮扫描自动从白名单摘除并回归 CRIT（验证账本生成） | SRE / 运维 | P2 | 上游恢复后 |
| 4 | 定期清理已确证恢复的 `.py` 白名单行并退役对应账本项（避免账本无限增长，非阻塞） | 人类工程负责人 | P3 | 季度维护 |

---

## ⚠️ 待完善 / 已知局限

- **代码尚未提交**：本次仅完成实现+审查+测试+文档，未执行 git commit。提交前请确认 husky 全绿。
- **faostat_trade 返回键名不一致**：`sync_faostat_trade` 返回 `{"rows", "skipped_no_m49"}` 而非红线约定的字面 `inserted`/`skipped`（历史遗留、可选清理项，不在本机制范围）。
- **ipcva 仍需人工处理**：其 date 列混脏数据，自动过期会假恢复，保守保留 STATIC——真正恢复后需人工删条目。
- **集成测试对 `settings.DB_PATHS` 的耦合**：通过 monkeypatch 注入临时库路径，若未来 `settings` 改为不可 patch 来源需调整（已集中封装）。
- **账本并发保护**：依赖 cron 间隔 > 运行时长，两个扫描进程并发共用同名 tmp 理论上可能相互覆盖（单 cron 场景风险极低）。

---

## 📚 数据来源 & 成员产出索引

- Archi（系统架构师）原始产出：方案 B 设计 + ADR-004（`deliverables/engineering-assurance/ADR-004-whitelist-auto-expire.md`）
- Cody（代码审查师，code-reviewer-2）原始产出：审查报告（含 🟠×2 已修复 + 🟡 建议项），`ruff` 0 错误
- Tessa（测试专家，testing-expert-2）原始产出：`test_whitelist_auto_expire.py`（20 passed）+ 报告
- Docu（技术文档师）原始产出：runbook 第 2/4 节更新
- 主理人（Zhen）实现产出：`freshness_scan.py` 类型/函数/扫描循环集成改动

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
