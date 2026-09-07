# 阿根廷 IPCVA pie 表采集失败 — 根因分析报告

**日期**：2026-09-07 **工作流**：工作流 3（事故响应 / 采集失败根因分析） **参与成员**：甄宇航（主理人，取证主导）、Cody（代码审查，修复待执行）

---

## 📌 TL;DR（执行摘要）

- 整体结论：09-06 23:06 的 run2 重跑后，`ipcva_precios_pie` 表**仍 0 行**（采集失败），但根因已 100% 定位。
- 严重度分布：🔴严重 1 项（pie 表持续空） / 🟠高 0 项 / 🟡中 0 项 / 🟢低 0 项
- 阻塞 / 非阻塞：阻塞——阿根廷 tab 活牛价格（pie）前端作图缺失。
- **关键纠正**：上一轮判断的"上游表头变音符号漂移"是**错的**；真正根因是 `_safe_identifier()` 对**数字开头的列名**（价格区间 `390_430` 等）错误地降级为 `"col"`，导致 INSERT 列名与既有 schema 不匹配。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                              |
| ---------- | ----------------------------------------------------------------- |
| 整体评级   | 🔴 不通过（pie 表仍空，run2 未修复）                              |
| 阻塞项数量 | 1                                                                 |
| 关键行动项 | 1 条（修复 `_safe_identifier` 首字符限制）                        |
| 建议下一步 | 调度 Cody 修复 `_safe_identifier` → 重跑 pie 采集验证 1116 行写入 |

---

## 事故时间线

| 时间 | 事件 |
| --- | --- |
| 09-06 23:05 | 启动 run2（上一轮"再修复 4 处"后重跑采集） |
| 09-06 23:06 | run2 完成：IPCVA `inserted=0, errors=1`；pie 写入失败 `has no column named col`，表仍 0 行 |
| 09-07 09:34 | 主理人介入取证：实时抓取上游 HTML → `_parse_data_table` 解析 header **完全正确**（`390_430` 等），与既有 schema 吻合 |
| 09-07 09:40 | 在 `fetch_argentina_ipcva` 内部拦截：解析输出 1116 行全部 keys 正确、`rows_with_col=0`，但 `_insert_rows` 仍报 `col` |
| 09-07 09:43 | 两端对象 `id()` 一致、`rows[0].keys()` 正确 → 排除"上游漂移/header 定位错"假设 |
| 09-07 09:45 | 定位：`_insert_rows` 用 `_safe_identifier(c)` 拼列名，而 `_safe_identifier('390_430') → 'col'`；确认数字开头列名被错误 fallback |
| 09-07 09:46 | 单行验证：`_safe_identifier('390_430'/'431_460'/'461_490'/'491_520'/'520') → 'col'`，字母开头列名正常 |

## 影响范围

- **`ipcva_precios_pie`**：0 行（活牛价格，阿根廷 tab 关键指标），前端 `ArgentinaLiveCattleSection` / `ArgentinaMidstream` 相关卡片空或缺失。
- **未受影响**：其余 5 个 IPCVA 表（avg_weights/consumer_prices/consumption/gancho/production）、MAGyP（439 行）、MAG（50 行）均正常写入。
- **为什么只有 pie 中招**：pie 是唯一以"数字开头的列名"（价格区间 `390_430` 等）建表的；gancho 与其它表列名均为字母开头，`_safe_identifier` 原样返回，匹配 schema。

## SEV 评级

**SEV-2**：单数据源（活牛价格）持续缺失，不影响全站可用性，但为阿根廷 tab 核心业务指标，需优先修复。

## 根因（5 Why）

1. **Why1**：`ipcva_precios_pie` 写入报 `has no column named col`，而实际列名是 `390_430` 等。
2. **Why2**：解析阶段 `rows[0].keys()` 完全正确（`390_430` 等），说明问题不在 HTML 解析 / header 定位 / 上游漂移。
3. **Why3**：`_insert_rows` 内部用 `_safe_identifier(c)` 逐个处理列名生成 SQL，`cols` 里出现 `col`。
4. **Why4**：`_safe_identifier` 要求 `cleaned[0].isalpha() or cleaned[0] == "_"`，`390_430` 首字符为数字 → 不满足 → 直接 `return fallback`（即 `"col"`）。
5. **Why5（根因）**：该首字符字母/下划线限制**过度严格且无必要**。SQLite 在双引号包裹下列名允许数字开头；`_safe_identifier` 已先行过滤注入字符（`"`, `;`, `'`, `` ` ``）并 `strip()`，仅需保证剩余字符为 `[A-Za-z0-9_]` 即可，无需限制首字符。此限制是审计 #21 加白名单校验时引入的回归。

> 正面收益：上一轮"再修复"中把 `_insert_rows` 的静默吞错改为 `raise`，使本次 bug 从"静默 0 行"变为"可见 error"，显著加速了定位。

## 行动项

1. **修复 `_safe_identifier`**（Cody）：删除首字符字母/下划线限制，仅保留 `all(c.isalnum() or c == "_" for c in cleaned)` 检查。改后 `_safe_identifier('390_430')` 应返回 `'390_430'`。
2. **重跑 pie 采集验证**（Rex / 主理人）：增量模式重跑 `fetch_argentina_ipcva`，确认 `ipcva_precios_pie` 写入 1116 行、`period_norm` 覆盖正确。
3. **补充单元测试**（Cody）：对 `_safe_identifier` 覆盖数字开头、字母开头、带变音、空串、注入字符等用例。

## 预防措施

- `_safe_identifier` / 动态建表链路增加单测，覆盖"数字开头列名"场景（本次唯一漏网用例）。
- 采集器对"解析 header 含 `col` / `col_N`"应主动告警（当前仅 INSERT 阶段才暴露）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修复 `_safe_identifier` 首字符限制（argentina_ipcva.py:42-55） | Cody | P0 | 立即 |
| 2 | 重跑 pie 采集验证 1116 行写入 + period_norm | Rex | P0 | 修复后 |
| 3 | 补充 `_safe_identifier` 单元测试 | Cody | P1 | 本周内 |

---

## ⚠️ 待完善 / 已知局限

- run2 中 **MAGyP `errors=1`**（439/440 行成功，1 行异常）尚未深挖，需单独排查具体行。
- MAG 多表解析 0 行（日志 "source may not have updated yet"）—— 需确认是上游真无新数据，还是解析逻辑问题（非本次 pie 阻塞项）。

---

## 📚 数据来源 & 成员产出索引

- 主理人取证脚本：`deliverables/engineering-assurance/_raw/_probe_schema.py`、`_probe_pie_header.py`、`_probe_pie_header2.py`、`_probe_pie_trace.py`、`_probe_pie_flap.py`、`_probe_pie_seq.py`、`_probe_pie_inside.py`、`_probe_pie_rows.py`、`_probe_pie_both.py`、`_verify_pie_write.py`
- run2 日志：`deliverables/engineering-assurance/_raw/argentina_collect_run2.log`
- 关键实证：`_safe_identifier('390_430') -> 'col'`（Python 单行验证）
- 数据库 schema 实证：`ipcva_precios_pie` 现有列为 `date, 390_430, 431_460, 461_490, 491_520, 520, Novillo_de_Exportación, Especiales, period_norm, row_hash`
- Cody（代码审查师）原始产出：待修复执行后补充

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
