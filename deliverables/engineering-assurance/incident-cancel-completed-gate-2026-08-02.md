# 取消 completed=1 永久跳过限制 · 乌拉圭采集器治本修复

**日期**：2026-08-02 **工作流**：工作流 3（事故响应 / 配置与调度缺陷修复） **参与成员**：甄宇航（主理人，直接实施）+ 代码级核实（Cody 视角）

---

## 📌 TL;DR（执行摘要）

- 用户指令：「不要搞限制，导致数据永远无法更新，取消 complete=1」。
- 已定位 `completed=1` 作为"永久不再抓取"开关的精确位置：`uruguay_adapter.py::fetch_uruguay()` 在增量模式下读 `fetch_state.completed=1` 即 `continue` 跳过整个面板。
- 已移除该跳过逻辑（EXPO/FAENA 两处），并将写入固定为 `completed=0`（仅作观测标记，不再阻塞）；同时将 `_update_frequency` 由 `monthly:15` 改为 `daily`，消除整源月频冻结。
- **关键发现（必须告知）**：3 张周度表 `inac_weekly_slaughter_bovinos / inac_weekly_slaughter_ovinos / inac_weekly_dressing_dcp3_bdd` **当前没有任何活体抓取路径**——`fetch_uruguay` 的 `PANEL_TABLE_MAP` 根本不含它们，`completed=1` 标记是历史导入脚本写的、与重拉无关。因此"取消 completed=1"**不会**让这 3 张表自动更新，必须单独补 INAC 周度面板抓取（见行动项 P0-3）。
- 提交：`e9da9d8f`（pre-commit 全绿）。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                        |
| ---------- | ----------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（乌拉圭面板已解除冻结；周度表缺口待补）       |
| 阻塞项数量 | 1（周度表无抓取路径，非本次开关问题）                       |
| 关键行动项 | 3 条（见下方行动清单）                                      |
| 建议下一步 | 评估其余 ~12 个适配器是否按同原则推广；补 INAC 周度面板抓取 |

---

## 事故时间线

| 时间 | 事件 |
| --- | --- |
| 本轮早前 | 排查澳洲/全局日期格式 bug，顺带发现乌拉圭周度表 `completed=1` 且数据过期（~36 天） |
| 此前处理 | 手动将 3 张周度表 `fetch_state.completed` 由 1 改为 0 临时解锁 |
| 用户最新指令 | 「不要搞限制，导致数据永远无法更新，取消 complete=1」——指出"completed=1 作为限制"本身不对 |
| 本轮调查 | 通读 `base_collector.py` / `incremental_utils.py` / `uruguay_adapter.py` / `uruguay_collector.py` / `domain/services.py`，确认跳过与频率机制 |
| 本轮修复 | 移除 `uruguay_adapter` 两处 `completed=1` 跳过块 + 写入改 0；频率改 daily；编译 + pre-commit 通过；commit `e9da9d8f` |

---

## 影响范围

- **直接受影响（已修复）**：乌拉圭 `EXPO_P1~P6` + `FAENA_P1~P7` 共 13 个面板。原 `completed=1` 后这些面板被永久冻结，INAC 发布新数据也抓不到。
- **间接受影响（本次发现缺口）**：乌拉圭 3 张周度表（见下「根因 5 Why」第 5 层）。
- **系统性同类（未在本轮改动，待评估）**：`completed=1` 跳过模式存在于约 14 个 cattle_global 适配器（见「预防措施」）。

---

## SEV 评级

- **SEV-2（中高）**：`completed=1` 作为永久跳过开关，导致已抓取面板无法获取上游增量更新；属"静默数据陈旧"类缺陷，用户不可见直到图表停滞。
- 周度表无抓取路径属 P0 功能缺口（数据完全不更新），但与 `completed=1` 机制无因果关系。

---

## 根因（5 Why）

1. **为什么乌拉圭部分数据长期不更新？** → 调度器按 `_update_frequency` 在绝大多数日期跳过整源，且 `fetch_uruguay` 对已 `completed=1` 面板直接 `continue`。
2. **为什么设成 `monthly:15`？** → 设计时将乌拉圭整体视为"月度源"，但 `_TABLES` 实际混入了 3 张周度表，频率粒度与表粒度不匹配。
3. **为什么 `completed=1` 会永久跳过？** → `fetch_uruguay` 在 `if not full_refresh:` 分支读 `fetch_state.completed`，若为 1 就 `continue`，且每次成功抓取后又写回 `completed=1`——形成"抓一次即永不再抓"的闭环。
4. **为什么需要 `completed` 这个标记？** → 原设计用 `completed` 表示"该 slice 已抓过"，意图是避免重复抓取；但把它当成了"无需再抓"的语义。
5. **根因（架构语义错误）**：`completed` 的语义被错误地实现为"永久终止抓取"，而非"上次成功抓取的观测标记"。正确语义应是：抓取幂等（依赖 `row_hash` 主键 + `INSERT OR IGNORE`），因此每次调度都应尝试重新抓取，上游有新数据即增量入库，无新数据则空跑无副作用。同时调度频率应与表粒度解耦（周度表应有周度窗口）。

---

## 🔍 关键发现：周度表无活体抓取路径（重要）

`fetch_uruguay()` 仅遍历 `EXPO_P1~P6` 与 `FAENA_P1~P7`（`PANEL_TABLE_MAP` 共 13 个映射），**3 张周度表不在其中**：

- `inac_weekly_slaughter_bovinos`
- `inac_weekly_slaughter_ovinos`
- `inac_weekly_dressing_dcp3_bdd`

全仓检索确认：这 3 张表仅在 `COLUMN_MAPPINGS`（列定义）、`data_cleaner.py`（清洗规则）、`uruguay_collector._TABLES`（采集登记）、前端 `sample_data.py` 中出现；**没有任何生产代码向它们 INSERT 数据**，无 legacy `scrape_inac.py`。

因此：

- 早期手动把它们的 `fetch_state.completed` 改成 0 只是改了个"历史遗留的观测标记"，**不会触发任何重新抓取**。
- 本轮"取消 completed=1"修复的是 13 个 EXPO/FAENA 面板，对周度表无直接影响。
- 要让周度表真正更新，必须在 `fetch_uruguay` 中**新增 INAC 周度面板抓取路径**（INAC DIAEUtils 的周度 `cmdaction`）并注册到 `PANEL_TABLE_MAP`。这是独立的功能开发，非配置开关。

---

## 🧪 修复内容

| 文件 | 改动 | 行号 |
| --- | --- | --- |
| `uruguay_adapter.py` | 移除 EXPO 面板 `if not full_refresh: SELECT completed ... continue` 跳过块 | 原 270-278 |
| `uruguay_adapter.py` | 移除 FAENA 面板同上跳过块 | 原 316-324 |
| `uruguay_adapter.py` | `INSERT OR REPLACE INTO fetch_state ... 1 ...` → `0`（completed 仅作观测标记，不再为 1） | 原 297 / 341 |
| `uruguay_collector.py` | `_update_frequency: "monthly:15"` → `"daily"`（消除整源月频冻结；显式 `full_refresh` 仍可绕过） | 25 |

**幂等保证**：抓取写入使用 `row_hash` 主键 + `INSERT OR IGNORE`（`_insert_rows`），重复抓取不会产生重复行；`completed=0` 后每次调度都会重新下载 XLSX 并 upsert，上游增量自然入库。

**验证**：

- `python -m py_compile` 两个文件 → COMPILE_OK
- 项目 pre-commit（ruff check + ruff format + eslint 等）→ 全绿
- commit `e9da9d8f` on `feat/rebuild-arg-prices-alt-src`

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 重启后端服务，使 `period_norm` 候选链变更 + 本轮乌拉圭改动加载生效，验证 API 恢复 | 运维/主理人 | P0 | 立即 |
| 2 | 验证乌拉圭 EXPO/FAENA 13 面板抓取：触发一次 fetch，确认 `completed=0` 且新数据入库（幂等） | 主理人 | P0 | 本周 |
| 3 | **补 INAC 周度面板抓取路径**：在 `fetch_uruguay` 新增周度 `cmdaction` 抓取并注册到 `PANEL_TABLE_MAP`，让 3 张周度表有活体数据源（当前最大缺口） | 主理人/Archi | P0 | 待排期 |
| 4 | 系统评估其余 ~12 个含 `completed=1` 跳过模式的适配器，按"completed 仅作观测标记"原则逐一改造（注意 Comtrade/SECEX/ABS 等结合 `_slice_done`/90 天过期机制，需逐个确认语义，避免一刀切破坏增量） | Archi + Cody | P1 | 下周 |
| 5 | 统一 `fetch_state` 表的 3 种 schema（6/7/9-10 列）差异，避免跨源写入报错 | Archi | P2 | 待排期 |

---

## ⚠️ 待完善 / 已知局限

- 周度表抓取路径缺失是本次未解决的功能缺口（见关键发现），需独立开发，非配置开关可解。
- 改为 `daily` 后，乌拉圭每次调度都会重新下载 13 个 INAC XLSX（Playwright 自动化），有一定带宽/CPU 开销；但因幂等，无数据副作用。如对成本敏感，可改为 `weekly:MON`（仍保证周度新鲜度，且远优于原 `monthly:15`）。
- `fetch_uruguay` 的 `full_refresh` 参数移除跳过逻辑后已不再被引用（保留签名以兼容调用方），无 lint 风险（ruff 默认未启用 ARG001，pyflakes 不标记未用参数）。
- 其余 ~12 个适配器的同类 `completed=1` 跳过未在本轮改动，避免一次性大范围行为变更引入回归。

---

## 📚 数据来源 & 成员产出索引

- 主理人（甄宇航）直接实施产出：
  - `backend/src/apps/crawler/cattle_global/infrastructure/adapters/uruguay_adapter.py`（移除 2 处跳过块 + 写入改 0）
  - `backend/src/apps/crawler/cattle_global/infrastructure/collectors/uruguay_collector.py`（频率 daily）
  - commit `e9da9d8f`
- 代码级核实依据（grep / Read）：
  - `base_collector.py:110` `should_collect()`（频率智能调度，仅 `domain/services.py:305` 调用）
  - `incremental_utils.py:55` `_FETCH_STATE_DDL`（无 `completed` 列，与适配器内 `fetch_state` 是两回事）
  - `uruguay_adapter.py` `PANEL_TABLE_MAP`（仅 13 面板，无周度表）
  - 全仓 `INSERT OR REPLACE INTO fetch_state ... 1 ...` 盘点（~14 个适配器）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
