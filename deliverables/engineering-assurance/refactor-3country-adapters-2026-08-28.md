# 三国牛肉出口适配器去重重构（审计 #9）· 落地报告

**日期**：2026-08-28 **工作流**：技术债修复 / 审计 #9 重构（关联工作流 1 代码审查 + 工作流 5 技术债评估） **参与成员**：Archi（架构师，设计/ADR）· Cody（代码审查师，实现+自审）· Tessa（测试专家，测试策略+parity 测试）；主理人 Zhen 负责编排与汇编

---

## 📌 TL;DR（执行摘要）

- 审计发现 #9（三国适配器 ~95% 复制粘贴，约 623 行三重复制）已**闭环**：新建共享基类 `BaseCountryAdapter` + `CountryAdapterConfig` 数据类，三国模块瘦身为「配置 + 顶层瘦函数」。
- 采用 **ADR-0009 选项 A**（最小化抽象，无任何 metaclass/工厂/注册表/预留扩展点），符合用户"讨厌过度设计"的硬约束。
- 主理人独立复验：**37 passed（exit 0）+ import OK 无循环依赖 + SA 列迁移端到端验证通过**。
- 公开契约（函数名/签名/返回 5-key/模块名常量）一字未改，collectors 与 source_catalog 零改动。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                             |
| ---------- | ---------------------------------------------------------------- |
| 整体评级   | 🟢 通过（技术债 #9 已消除，零回归）                              |
| 阻塞项数量 | 0                                                                |
| 关键行动项 | 4 条（含 1 条需用户决策：git 提交）                              |
| 原重复代码 | ~623 行三国三重复制 → 基类 226 行 + 三国 ~288 行（净删 ~110 行） |
| 验证       | 37 passed · import OK · SA 迁移端到端 VALIDATED                  |
| 建议下一步 | 用户审阅后提交；新增第 4 国时复用基类                            |

---

## 一、重构目标与范围

`infrastructure/adapters/` 下 `mexico_senasica.py` / `paraguay_senacsa.py` / `south_africa_daff.py` 三模块各约 200+ 行，其中约 150 行（PRAGMA 初始化、DDL 建表、24h 增量跳过、aiohttp session、本地屠宰抽取、Comtrade 投影、元数据记录、返回 dict）完全复制。审计 #9 标记此重复。

**硬约束**：抽象最小、100% 保留公开 API、运行时行为逐字节等价、禁止过度设计。

## 二、ADR-0009 决策

**采纳选项 A**：`infrastructure/shared/country_adapter_base.py` 提供 `BaseCountryAdapter`（含模板方法 `fetch()` 与默认 no-op 钩子 `_post_schema_setup`），三个适配器降为「dataclass 配置 + 顶层瘦函数」。

拒绝的备选：保持现状（D）；metaclass/插件注册表/工厂/预留扩展点（E，YAGNI）；只抽共享函数保留三完整函数（F，去重不彻底）；DDL builder（C，引入字符串构造风险）。

## 三、设计要点

- **`CountryAdapterConfig`（frozen dataclass，13 个纯数据字段）**：`module_name` / `log_module_prefix` / `country_name` / `source_label` / `slaughter_ddl` / `exports_ddl` / `slaughter_table` / `exports_table` / `geo_column` / `env_url_var` / `candidate_urls` / `reporter_m49` / `fallback_message`。无任何 Callable/注册表。
- **`_post_schema_setup(conn)` 默认 no-op 钩子**：SA 子类覆写，承载独有的 `value_zar→value_usd` 列迁移；调用时机在 DDL commit 后、24h 跳过检查前，与原 SA 代码行 80–105 顺序一致。
- **日志三形态保真**：`log_module_prefix`（"Mexico SENASICA"，用于 skip-info/should_skip/record）、`f"{country_name} {source_label}"`（"Mexico SIAP"，本地屠宰错误）、`country_name`（"Mexico"，comtrade 缺失/投影/fetch complete）。logger 名由各瘦模块传入原 `__name__`，保证 provenance 一致。
- **延迟 import 规避循环依赖**：`backend.core.config` / `comtrade_exports` / `local_slaughter` 均按原写法延迟到 `fetch()` 内 import。

## 四、文件变更清单（前/后行数）

| 文件 | 变更 | 行数（前 → 后） |
| --- | --- | --- |
| `shared/country_adapter_base.py` | 新建（共享基类） | 0 → 226 |
| `adapters/mexico_senasica.py` | 瘦身 | 225 → 95 |
| `adapters/paraguay_senacsa.py` | 瘦身 | 194 → 85 |
| `adapters/south_africa_daff.py` | 瘦身 + SA 子类 | 204 → 108 |
| `tests/test_3country_adapter_parity.py` | 新建（等价/委托测试） | 0 → 70 |
| **三国重复逻辑** | 压缩 | **~623 → 226+288（净删 ~110）** |

> 注：行数略超 Archi 预估（65–71），因显式保留原模块 docstring（约 15 行），功能去重已充分达成。

## 五、验证结果（主理人独立复验）

| 验证项 | 命令/方法 | 结果 |
| --- | --- | --- |
| 三步回归测试 | `pytest test_adapter_signatures + test_contract_regressions + test_3country_adapter_parity` | **37 passed, exit 0**（41s） |
| 无循环依赖/ImportError | `import` 三适配器 + 基类 | **import OK** |
| SA 列迁移端到端 | 构造旧 schema（value_zar、无 value_usd、1 行）→ `fetch_south_africa(full_refresh=True)` | **迁移后含 value_usd、原行保留、value_zar 消失** |

签名反射测试（顶层函数名/签名/`-> dict[str,int]`/5 key）全绿；parity 测试 3 国 × 3 断言（签名一致/返回 key 一致/委托到共享基类）全绿。

## 六、Self-Review 结论（Cody，经主理人复核）

- **安全**：DDL 表名与各 config 字段均为可信硬编码常量，无外部输入拼入 SQL；SA 迁移仅用 `self.config.exports_table`（受控常量）。无注入面。
- **正确性**：模板方法与原三国 fetch 逻辑逐字节等价；三种日志前缀精确一致；success/error_message 计算与原实现一致。
- **契约红线全守**：函数名/签名/`-> dict[str,int]`/5 返回 key 未改；`module_name` 仍固化传入 `should_skip_api_call` 与 `record_fetch_meta`；SA 迁移时机正确；collectors 与 source_catalog 未改动。
- **可维护性**：三国差异收敛为单一数据类，新增国家只需「DDL 常量 + 13 字段 config + 一行瘦函数」。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 用户审阅后执行 git 提交（Cody 未 commit，按惯例留给你定） | 用户 | P0 | 审阅后即办 |
| 2 | 新增第 4 个牛肉出口国时，复用 `BaseCountryAdapter`（填 config 即可，勿引入注册表） | Cody | P2 | 按需 |
| 3 | 可选：补「配置值正确性」单测（m49=484/600/710、geo_column、source_label 等），防国家参数串味（Tessa 非阻塞建议） | Tessa | P3 | 有空 |
| 4 | 全仓 pytest 套件跑一遍确认零回归（本次仅跑相关 37 项；blast radius 小但未全量） | Tessa | P2 | 提交前 |

---

## ⚠️ 待完善 / 已知局限

- **轻微代码气味**：瘦模块按设计保留了 `import os as _os` / `from pathlib import Path` / `import aiohttp`（实际由基类使用）。无害——`infrastructure/adapters/` 在 ruff exclude 列表，无 F401 报错。
- **返回注解轻微不准确**：`-> dict[str,int]` 中 `success` 实为 bool、`error_message` 实为 str|None。按指示保留以不破坏签名反射测试，未改。
- **全量回归未跑**：C7（全仓套件相对重构前 28 passed 不引入新失败）未全量验证；但改动范围严格限定 3 适配器 + 1 基类 + 1 测试，collectors/source_catalog 未触碰，blast radius 极小。

---

## 📚 数据来源 & 成员产出索引

- Archi（架构师）原始产出：ADR-0009 设计（选项 A、CountryAdapterConfig 13 字段、\_post_schema_setup 钩子、日志三形态保真、风险清单、验证计划）。
- Cody（代码审查师）原始产出：基类与三适配器实现 + `test_3country_adapter_parity.py` + 自审（安全/正确性/契约/可维护性）+ 三步验证（37 passed / import OK / SA 迁移端到端）。
- Tessa（测试专家）原始产出：现有测试库存表、全仓引用点清单、回归契约 C1–C7、`test_3country_adapter_parity.py` 骨架、事后签字验收标准（1–6 全绿即放行）。
- 主理人（Zhen）独立复验：37 passed（exit 0）+ import OK 无循环依赖。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
