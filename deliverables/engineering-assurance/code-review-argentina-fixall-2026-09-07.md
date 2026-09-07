# 阿根廷 cattle 数据采集 — 全量排查修复报告

**日期**：2026-09-07 **工作流**：工作流 1（综合代码审查）+ 工作流 3（事故响应验证） **参与成员**：Cody（代码审查/修复）、Rex（SRE 验证，因子环境网络中断改由主理人主环境执行验证）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：全部 3 个排查项已修复，并经真实采集验证生效。`ipcva_precios_pie` 从 **0 行 → 1116 行**，`MAGyP errors` 从 **1 → 0**，`MAG` 多表 0 行确认为**上游当日未发布（非 bug）**。
- **严重度分布**：🔴严重 1 项（pie 0 行）/ 🟠高 1 项（MAGyP errors=1）/ 🟡中 1 项（MAG 0 行，已确认非缺陷）
- **阻塞 / 非阻塞**：**无阻塞**，阿根廷 tab 数据链路已恢复端到端可更新。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟢 通过 |
| 阻塞项数量 | 0 |
| 关键行动项 | 2 条（历史脏数据清理 / 死代码清理） |
| 建议下一步 | 清理 `mag_totales_cabezas`/`mag_igmag` 的 `fecha='Totales'` 脏行；统一 `argentina_magyp.py` 死代码 `_safe_identifier` |

---

## 🔍 修复发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | 正确性 | `argentina_ipcva.py:42` | `_safe_identifier()` 要求列名首字符必须字母/下划线，导致**数字开头列名**（价格区间 `390_430`/`431_460`/`461_490`/`491_520`/`520`）被降级成 `"col"`，INSERT 拼出 `"col"` 与库里真实列名 `390_430` 不匹配 → pie 表 1116 行 0 写入（`has no column named col`） | 改为仅白名单校验：含注入字符（`" ' ; \``）直接回退 fallback，否则要求全字符为字母/数字/下划线（Unicode 字母 `é/ñ` 也合规），空串回退 | Cody |
| 2 | 🟠高 | 正确性 | `argentina_magyp.py:461` | `_parse_excel` 未过滤 Excel 末尾合计/平均行（无 `year`/`month`），被记 1 个 error（数据未丢失，仅指标误报） | 解析阶段过滤缺 `year`/`month` 的非周期汇总行 | Cody |
| 3 | 🟡中 | 非缺陷 | `argentina_mag.py` | MAG 9 个端点解析 0 行 | 实时抓取证明 parser 正常、有数据的端点（`mag_movimientos` 6 行、`mag_entrada_consignatario` 44 行）能拿到数据，其余为上游当日未发布报告类型 → **非 bug，未改代码** | Cody |
| 4 | 🟢低 | 防复现 | `argentina_mag.py:160` | 同源 `_safe_identifier` 潜在缺陷（MAG 也可能用到数字列名） | 同步应用与 #1 相同的修复 | Cody |
| 5 | 🟢低 | 测试 | `backend/tests/test_argentina_safe_identifier.py` | 缺回归测试（本次唯一漏网的回归点） | 新增 7 个用例覆盖数字开头/字母开头/变音/空串/注入字符 | Cody |

### 🏗️ 架构影响评估

无架构调整。改动均局限在数据采集适配层（adapter）的列名净化与解析过滤逻辑，不改变表结构、API 契约或前端契约。前序轮次已移除 `completed=1` 增量门、`_insert_rows` 失败硬化、`_COL_NAME_ALIASES` 变音归一，本次 `_safe_identifier` 修复与之互补，共同构成 pie 表修复闭环。

---

## 🧪 验证结果（真实采集重跑，非合成数据）

**备份**：`db_backup_20260907_110608_pre-verify-fix`（已另存至桌面 `C:\Users\Scarcity\Desktop\db_backups_argentina\`）

**行数探针（BEFORE → AFTER）**：

| 表                          | BEFORE | AFTER    | 结论        |
| --------------------------- | ------ | -------- | ----------- |
| `ipcva_precios_pie`         | 0      | **1116** | ✅ 修复生效 |
| `ipcva_precios_gancho`      | 1116   | 1116     | ✅ 无回归   |
| `magyp_industry_indicators` | 439    | 439      | ✅ 数据完整 |

**pie 最新抽样**：`('31-oct-23', 390_430=2.44, 431_460=2.45, Novillo_de_Exportación=2.07)` —— 价格区间列现已写入真实数值（修复前为 NULL/未写入）。

**各源 fetch 汇总**：

| 源 | inserted | errors | 说明 |
| --- | --- | --- | --- |
| IPCVA | **1116** | 0 | pie 1116 行全写入；gancho/avg_weights/consumer/production 因已是最新 `no new rows` |
| MAGyP | **439** | **0** | errors 由 1 降为 0（合计行被过滤，439 行数据不丢） |
| MAG | 50 | 0 | `mag_movimientos` 6 + `mag_entrada_consignatario` 44 有数据；其余端点 0 行 = 上游未发布 |

**单测**：`pytest backend/tests/test_argentina_safe_identifier.py` → **7 passed**。`_safe_identifier('390_430') → '390_430'`、`('') → 'col'`、`('a;b') → 'col'`（防注入）均符合预期。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 提交全部未提交改动（含前序轮次 aliases / insert 硬化 / 增量门移除 + 本次 `_safe_identifier` 修复 + `_parse_excel` 过滤 + 单测）并 review | 人类工程负责人 | P0 | 本次 |
| 2 | 清理历史脏数据：先备份后执行 `DELETE FROM mag_totales_cabezas WHERE fecha='Totales'`（同法 `mag_igmag`） | 主理人/DBA | P1 | 本周 |
| 3 | 统一 `argentina_magyp.py:39` 死代码 `_safe_identifier`（实际 INSERT 走 `_safe_quote_ident`，保留旧逻辑无影响但易误导） | Cody | P2 | 下个迭代 |

---

## ⚠️ 待完善 / 已知局限

- **验证环境**：Rex 子环境网络被代理 `ECONNRESET` 中断（502），验证改由主理人主环境执行（同一份代码、同一上游），结果真实有效。
- **历史脏数据**：`mag_totales_cabezas` / `mag_igmag` 历史库中存在 `fecha='Totales'` 的脏行（`MAX(fecha)='Totales'`），当前 parser 已跳过，属早期版本残留，非本次 0 行根因，待单独清理。
- **前序遗留未提交改动较多**，建议一次性 review 提交，避免分批混乱。
- 备份现位于桌面 `C:\Users\Scarcity\Desktop\db_backups_argentina\`（4 份，共 250MB），含本次 `pre-verify-fix` 及前序 `pre-collect`/`pre-repair`/`pre-pie-verify`。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：代码审查与修复报告（含 diff 简述、单测 7 passed、备份 `.bak` 三份）
- Rex（SRE 工程师）：子环境网络失败（未产出）；验证改由主理人执行
- 主理人验证日志：`deliverables/engineering-assurance/_raw/verify_fix_run3.log`（含 BACKUP / BEFORE-AFTER / SUMMARY_JSON / PIE_SAMPLE）
- 验证脚本：`deliverables/engineering-assurance/_raw/verify_fix_run3.py`
- 前序根因报告：`deliverables/engineering-assurance/incident-argentina-pie-insert-fail-2026-09-07.md`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
