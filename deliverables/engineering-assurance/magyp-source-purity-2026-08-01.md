# MAGyP 对比表数据治理（撤销跨源拼凑 · 冻结于官方最后一版）

**日期**：2026-08-01 **工作流**：数据治理（ADR-002 执行，参照工作流 5 技术债评估） **参与成员**：Archi（系统架构师）、Cody（代码审查师）、Docu（技术文档师）、Zhen（主理人 / 实施）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：按用户决策，撤销 MAGyP 对比表的跨源拼凑逻辑，两张表冻结于官方最后一版 2025-12（各 132 行），2026 起无新数据为预期行为，非缺陷。
- **严重度分布**：🔴严重 0 项 / 🟠高 0 项（修复后）/ 🟡中 0 项 / 🟢低 0 项 —— 回退前审查曾发现 🟠高 1（坏测试破坏 CI）、🟡中 2（误导注释），均已闭环。
- **阻塞 / 非阻塞**：无阻塞。所有改动已验证，可合并。
- **验证**：新冻结断言测试 **1 passed**；两 Python 文件编译通过；`update_arg_comparison` 全库零残留引用。

---

## 🎯 核心结论卡片

| 项目       | 内容                                          |
| ---------- | --------------------------------------------- |
| 整体评级   | 🟢 通过（数据治理决策已落地并验证）           |
| 阻塞项数量 | 0                                             |
| 关键行动项 | 4 条                                          |
| 建议下一步 | 合并改动；前端 C5/C6 注明「数据截至 2025-12」 |

---

## 一、决策背景

用户明确指令：**MAGyP 是阿根廷的数据源，命名空间只承载阿根廷官方数据，不允许混入 USDA / StatsCan / MLA / CEPEA / FRED 等第三方源。原始对比源停止更新就停止更新，获取不到就不要获取，不要跨源拼凑。**

此前工程上为「不让对比断流」，用 `scripts/update_arg_comparison.py` 跨源拼凑向 `magyp_mercosur_price` / `magyp_international_price` 注入了 2026 年 14 行第三方增量，违反单一数据源归属原则。Archi 据此产出 **ADR-002**（已落盘），采用方案 A：冻结于官方最后一版并移除第三方注入。

---

## 二、执行情况（主理人实施）

| # | 改动 | 文件 | 说明 |
| --- | --- | --- | --- |
| 1 | `update_comparison_tables()` 改为 no-op | `argentina_magyp.py` L258-283 | 保留函数签名，返回 `{"frozen": True, ...}`，不再 import/call 跨源脚本 |
| 2 | 删除跨源拼凑脚本 | `scripts/update_arg_comparison.py` | 已物理删除，无残留引用 |
| 3 | DB 清理 14 行第三方增量 | `magyp_mercosur_price` / `magyp_international_price` | 删除 `period >= '2026-01'`，冻结于 2025-12（各 132 行），2015–2025 官方历史保留 |
| 4 | 修正误导性注释 | `argentina_magyp.py` cn_name ×2 | 删除「CEPEA/USDA/StatsCan/MLA 增量续更」描述，改为「已冻结于 2025-12，禁止跨源」 |
| 5 | 修正误导性注释 | `argentina_collector.py` L63-67, L93-95 | 同上，与 ADR-002 一致 |
| 6 | 替换坏测试 + 新增冻结断言测试 | 删 `test_update_arg_comparison.py`；新增 `test_magyp_comparison_frozen.py` | 旧测试 import 已删脚本会弄挂 pytest 收集；新测试断言两表 max period=2025-12 且无 ≥2026-01 行 |

---

## 三、代码审查闭环（Cody）

Cody 独立审查发现 5 项，均已处理：

| # | 严重度 | 问题 | 处理 |
| --- | --- | --- | --- |
| 1 | 🟠高 | 旧测试顶层 import 已删脚本 → pytest 收集失败破坏 CI | ✅ 删除旧测试 + 新增冻结断言测试（已验证 1 passed） |
| 2 | 🟡中 | `argentina_collector.py` 注释仍宣扬跨源续更 | ✅ 已改为「已冻结，禁止跨源」 |
| 3 | 🟡中 | `argentina_magyp.py` cn_name 仍描述第三方注入 | ✅ 已改为「已冻结于 2025-12」 |
| 4 | 🟢低 | `htmlcov/` / `coverage.json` 含已删函数引用（生成物） | 后续清理（不影响运行/测试） |
| 5 | 🟢低 | `update_comparison_tables` 为无 await 的 async def（略冗余） | 可接受；若清理需同步改调用方 |

整体评价：回退逻辑功能正确（no-op 无悬挂引用、调用方安全降级、DB 冻结经实测成立）。原 Request Changes 的阻塞项（#1/#2/#3）已全部消除，现可安全合并。

---

## 四、验证结果

- ✅ `py_compile`：`argentina_magyp.py` / `argentina_collector.py` / `test_magyp_comparison_frozen.py` 语法有效
- ✅ `pytest`：`test_magyp_comparison_frozen.py` **1 passed**（真实 DB 断言：两表 max period=2025-12、0 行 ≥2026-01）
- ✅ 全库 Grep：`update_arg_comparison` 在 `.py` 源码零残留引用
- ✅ DB 实测：`magyp_mercosur_price` / `magyp_international_price` 各 132 行，max period=2025-12，≥2026-01 行数=0

---

## 五、文档同步（Docu）

- ADR-002 落盘：`deliverables/engineering-assurance/adr-002-magyp-source-purity-2026-07-30.md`
- 审计报告同步：`deliverables/engineering-assurance/data-source-reachability-audit-2026-08-01.md` 第 4 节评级由 🟢（替代源覆盖）**二次修正回 🟡 中（官方源停发，按决策冻结）**，TL;DR 严重度分布与核心结论卡同步，并加「二次修正记录」框引用 ADR-002。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 合并本次全部改动（no-op + 删脚本 + DB + 注释 + 测试），已验证可合并 | 主理人 | P0 | 即时 |
| 2 | 前端 C5/C6 对比图表注明「数据截至 2025-12，官方源停发」，避免误判为采集故障 | 前端 | P1 | 下个前端迭代 |
| 3 | 若未来确需国际对比数据，建独立第三方命名空间（如 `intl_price`），不回灌 `magyp_*` | 架构 | P2 | 按需 |
| 4 | 清理 `htmlcov/` / `coverage.json` 陈旧覆盖率产物（Cody #4） | 后端 | P3 | 下次 CI 维护 |

---

## ⚠️ 待完善 / 已知局限

- 前端 C5/C6 目前仅「自然退回」显示至 2025-12，尚无显式「数据截至 2025-12」标注（属产品/前端层面，非缺陷）。
- `update_comparison_tables` 为无 await 的 async def（Cody #5），功能无碍，清理需同步改调用方，暂不处理。
- 若 MAGyP 未来恢复官方对比源，可移除 no-op 重新启用官方抓取（回退路径见 ADR-002）。

---

## 📚 数据来源 & 成员产出索引

- Archi（系统架构师）原始产出：ADR-002《MAGyP 对比表数据归属与冻结决策》— `deliverables/engineering-assurance/adr-002-magyp-source-purity-2026-07-30.md`
- Cody（代码审查师）原始产出：MAGyP 回退代码审查报告（5 项发现，#1–#3 闭环）
- Docu（技术文档师）原始产出：审计报告第 4 节二次修正 + ADR-002 落盘
- 主理人（Zhen）实施与验证：no-op 改造、脚本删除、DB 清理、注释修正、测试替换、编译/测试/DB 断言验证

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
