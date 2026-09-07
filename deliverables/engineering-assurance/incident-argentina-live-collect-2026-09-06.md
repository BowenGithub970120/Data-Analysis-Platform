# Global Cattle · 阿根廷真实采集运行验证（含白名单源）

**日期**：2026-09-06 **工作流**：工作流 3（运行态分诊）+ 工作流 1（代码根因复核）混合 **参与成员**：Rex 模式实测运行（主理人执行）；Cody 前期代码审查结论复核 **前置**：增量门修复已落地（`code-review-argentina-fixes-2026-09-06.md`）；本报告为其**首次真实网络采集验证**

---

## 📌 TL;DR（执行摘要）

- 采集链路**全部跑通**：MAGyP / IPCVA / MAG 三个真实入口 4.0s / 8.6s / 52.6s 完成，无异常中断——**增量门移除修复生效**，每次运行确实都在重新抓取上游。
- **但没有任何一张表获得真正的新数据**（全表 row_delta=0、max_date 全部未变）——上游当前内容与库内一致；真正"获取不到"的是 4 类已知源 + 1 个**新揪出的可修 bug**。
- 🔴 **新发现**：`ipcva_precios_pie` **上游页面是活的**（解析出 1116 行），但**写入 0 行**——根因是**表头变音符号漂移**（`Novillo_de_Exportación` → 解析键 `Novillo_de_Exportacion`）撞上库内旧 schema 列名，1116 次 INSERT 全部抛 `no column named` 被 `_insert_rows` 静默吞掉。**此前"上游停更"白名单判断失真，实为我方可修 bug**。
- 白名单源复查结论：`magyp_mercosur/international`（ADR-002 设计冻结）与 `ipcva` 4 表（上游页面仍可解析、但无新月份发布）属不可控；3 张 orphaned 表无采集路径。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                              |
| ---------- | ----------------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（链路通、MAG 全健康；IPVCA pie 空表有可修复根因）   |
| 阻塞项数量 | 1（ipcva_precios_pie 空表 —— 可修，需代码+单表重建）              |
| 关键行动项 | 8 条                                                              |
| 建议下一步 | 修复 IPCVA 表头规范化 + 重建 pie 表（备份已在手），移除失真白名单 |

---

## 🧭 运行记录（2026-09-06 22:45–22:46 UTC+8）

前置：22:34 已做全库一致快照备份 `db_backup_2026-09-06_223417_pre-collect/cattle_argentina.db`（62.4MB，31 表）。

| 入口 | 耗时 | 结果 | 说明 |
| --- | --- | --- | --- |
| MAGyP（industry_indicators） | 4.0s | inserted=439, errors=1 | 440 行解析，439 行重写（与库内一致），1 行错误（轻微） |
| 对比表（冻结 no-op） | 0.0s | frozen: true | ADR-002：mercosur/intl 官方源已停发，禁止跨源拼凑 |
| IPCVA（Agrositio 5 页） | 8.6s | inserted=2242, errors=0 | 全部为**重写既有内容**（见下），非新增 |
| MAG（11 表） | 52.6s | inserted=50, skipped=9 | 9 表"无新增行"= 已是最新（09-04/06）；50 行重写当日数据 |

**关键反证**：日志宣称 IPCVA inserted=2242，前后对比（备份 vs 活库）却**全表 row_delta=0**。2242 = 1116(gancho)+437(consumer)+311(avg_weights)+311(production)+67(consumption)，即 5 张表的既有内容被整体重写（INSERT OR IGNORE 计数含被忽略行，见 `argentina_ipcva.py:827` count 无条件 +1）。**证明：没有任何新数据进入库。**

---

## 🔍 获取不到清单（含白名单源，按严重度）

| # | 严重度 | 表 | 现象（实测） | 判定 | 根因 | 可修? |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | `ipcva_precios_pie` | 上游页 `vista_precios.php?id=1` **解析 1116 行**但写入 0 行，表仍空 | **BROKEN（我方）** | 表头变音漂移：解析键 `Novillo_de_Exportacion`（无 é）≠ 库表列 `Novillo_de_Exportación`（有 é，`argentina_ipcva.py:817` `_insert_rows` 每行抛 `no column named` 被 `:828` 静默吞 → "done, 0 rows"，fetch_state completed=1 掩盖） | ✅ 可修（parser 列名规范化 + 单表重建） |
| 2 | 🟠高 | `magyp_cattle_price` (89) / `magyp_cattle_slaughter` (86) / `magyp_monthly_summary` (126) | max 2026-05/06，采集器无任何抓取动作 | **FROZEN（我方设计）** | `skip_auto_fetch=True` + `url=""`，无采集路径（orphaned）；前端已标"历史数据" | ⚠️ 需 ADR（派生 or 转历史静态） |
| 3 | 🟠高 | `magyp_mercosur_price` / `magyp_international_price` | WHITELISTED，max 2025-12 | **DEAD（上游+设计冻结）** | ADR-002：官方 Excel 404，冻结禁止跨源拼凑（今日实测返回 frozen no-op） | ❌ 上游 |
| 4 | 🟠高 | `ipcva_avg_weights` / `ipcva_production` | WHITELISTED，max **2024-11**（674 天） | **DEAD（上游停更）** | 页面仍可解析 311 行（重写既有），但无任何新月份 → 上游停发于 2024-11 | ❌ 上游 |
| 5 | 🟡中 | `ipcva_consumption` | WHITELISTED，max 2023-12（980 天） | DEAD（上游停更） | 同上，停发于 2023-12 | ❌ 上游 |
| 6 | 🟡中 | `ipcva_precios_gancho` | WHITELISTED，max 2026-03-10（180 天）；页可解析 1116 行（重写既有） | DEAD（上游停更） | id=2 页仍返回数据但无新月份；**白名单理由"真实最新 31-oct-23"失真**（库内实有 2026-03 行），应改注 | ❌ 上游 |
| 7 | 🟡中 | `magyp_industry_indicators` | max 2026-07（67 天），439 行重写，**errors=1** | LAG | 上游仪表盘最新止于 2026-07（官方月更节奏偏慢）；1/440 行插入失败待查 | ⚠️ 观察 |
| 8 | 🟢低 | `ipcva_consumer_prices` | max 2026-07（67 天 WARN） | LAG | 页面可解析 437 行（重写既有），无新月份 | ⚠️ 观察 |

**健康确认**：MAG 11 表全 OK，最新 2026-09-04/06（0–2 天新鲜），今日采集无异常；`mag_analitico_precios` 23.2 万行完整。

---

## 🏗️ 根因（pie 空表 · 5 Why）

1. 为什么 pie 表空？→ 今日 1116 次 INSERT 全部失败，`_insert_rows` 逐行吞异常只 debug 记录，count=0。
2. 为什么 INSERT 失败？→ `OperationalError: table ipcva_precios_pie has no column named Novillo_de_Exportacion`（回滚事务实测复现）。
3. 为什么列名对不上？→ 上游页面表头丢了变音符号（`Exportación`→`Exportacion`），解析出的 dict key 与库表既有列名（带 é）不一致。
4. 为什么 schema 没同步？→ `_ensure_table_dynamic` 只处理"表不存在/新增列"，**不处理列改名/漂移**；空表保留旧带 é schema。
5. 为什么这么久没人发现？→ `_insert_rows` 静默吞异常 + fetch_state 仍写 `completed=1` + freshness 白名单条目掩盖 → 三层盲区叠加。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | IPCVA parser 列名规范化（NFKD 去变音/显式别名映射 `Novillo_de_Exportacion`→`Novillo_de_Exportación`），并对 pie 空表做单表 DROP+增量重建（备份已在手） | 主理人 + Cody 复核 | P0 | 用户确认后立即 |
| 2 | 校准失真白名单：`ipcva_precios_gancho` 理由"真实最新 31-oct-23"→ 改"上游停更于 2026-03"；`ipcva_precios_pie` 从"上游停更"改为"可修复 bug 跟踪" | SRE（Rex） | P1 | 下个迭代 |
| 3 | `magyp_industry_indicators` errors=1 定位（440 行中 1 行失败，查 debug 日志/按行 hash 复跑） | Cody | P2 | 下个迭代 |
| 4 | 3 张 orphaned 表 ADR：从 industry_indicators 派生 or 正式转历史静态区 | Archi | P2 | 排期 |
| 5 | `_insert_rows` 静默吞异常改造：row 级失败累计并日志 WARNING + fetch_state 标记 degraded（不写 completed=1） | Cody | P1 | 下个迭代 |
| 6 | ipcva 4 张 DEAD 表 + mercosur/intl 前端统一"数据截至 YYYY-MM，来源停更"降级标注 | FE + Docu | P1 | 下个迭代 |
| 7 | `backups/` 定期备份任务（本次手动备份已建，需自动化） | SRE（Rex） | P1 | 本周 |
| 8 | MAG 全表 0–2 天新鲜维持观察；下周日再跑一次本验证流程复核增量 | SRE（Rex） | P2 | 下周日 |

---

## ⚠️ 待完善 / 已知局限

- 本次运行不改代码、不 DROP，pie 空表**维持现状**（修复需用户确认，见行动 1）。
- industry_indicators errors=1 具体行未定位（INFO 级日志不含 debug）。
- "inserted 计数含被忽略行"是 `_insert_rows` 的统计缺陷，导致日志乐观（本次已靠前后 diff 识破）——行动 5 一并修。
- ipcva_consumer_prices 67 天、industry 67 天处于 WARN/OK 边缘，需下轮确认是发布节奏还是停更。
- `ipcva_precios_pie` 仍未纳入 freshness CORE_TABLES 有效监控（空表不可见），行动 2 一并补。

---

## 📚 数据来源 & 成员产出索引

- 真实采集运行：`deliverables/engineering-assurance/_raw/argentina_collect_run.log`（111 行，含 4 入口逐表日志）
- 运行器：`deliverables/engineering-assurance/_raw/run_argentina_collect.py`
- 前后对比：`deliverables/engineering-assurance/_raw/compare_argentina_pre_post.py`（备份 vs 活库，31 表 row_delta）
- freshness 扫描：`freshness_scan --no-baseline`（exit 0，阿根廷 22 表状态见正文）
- 插入异常复现：回滚事务 INSERT 实测（`no column named Novillo_de_Exportacion`）
- 代码证据：`argentina_ipcva.py:809-832`（`_insert_rows` 静默吞异常 + count 含忽略）、`:134-143`（无行→completed=1）、fetch_state 掩盖链
- 前期结论：`code-review-argentina-dataflow-2026-09-06.md`（审计）、`code-review-argentina-fixes-2026-09-06.md`（修复）
- 备份：`db_backup_2026-09-06_223417_pre-collect/cattle_argentina.db`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。运行/写入均经用户授权；数据库写入仅发生在采集本身，修复类操作（DROP/重建）待用户确认后执行。
