# Global Cattle · 阿根廷 Tab 端到端数据源可更新性审计

**日期**：2026-09-06 **工作流**：工作流 1（代码审查）+ 工作流 3（运行态分诊）混合 **参与成员**：Cody（代码审查，已完成）· Rex（SRE 运行态分诊，已完成）· Archi（系统架构/端到端链路，已完成）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：阿根廷 Tab **主价格/入场/MAG 逐笔系列完全健康**（11 张 MAG 表 0–2 天新鲜、23 万行价格全可用）；但 **IPCVA（牛肉价格委员会）与 MAGyP 对比/月频子体系 9+ 张表或空白或陈旧超 6 个月**，且采集**增量门系统性锁死**无法自愈，是核心痛点。
- **严重度分布**：🔴严重 5 项 / 🟠高 5 项 / 🟡中 4 项 / 🟢低 2 项
- **阻塞 / 非阻塞**：主链路非阻塞；`ipcva_precios_pie` 空表为硬阻塞（数据已丢失，需联网+上游恢复重建，且 `data/cattle_global/backups/` 为空、重采前必须先手工备份）。
- **最关键的代码根因**：`argentina_ipcva.py:124-133` 与 `argentina_magyp.py:186-194` 的增量门（`completed=1` 即永久 `skip`），在控制台默认增量模式（`fullRefresh=false`）下永不重抓。MAG adapter 已移除该门（`argentina_mag.py:415`），IPCVA/MAGyP 未对齐，违反项目 ADR「数据应始终可重新抓取」。
- **上游 vs 我方**：停更新源（ipcva 4 表 Agrositio 改版、magyp 对比表 Excel 404）属不可控；**增量门锁死、8 张监控盲区表、3 张 orphaned 表属我方缺陷，应优先修**。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟡 有条件通过（主链路 OK，IPCVA/MAGyP 子体系降级） |
| 阻塞项数量 | 1（ipcva_precios_pie 空表，需上游恢复重建） |
| 关键行动项 | 11 条（P0×3 / P1×5 / P2×3） |
| 建议下一步 | 立即修增量门（解锁 7 表）+ 重建空表；本周纳管 8 张盲区表、处置 orphaned 三表；02:38 后无需重跑，本报告三视图已完整 |

---

## 🔍 审查发现（按严重度排序，三成员合并去重）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 根因分类 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | 增量门锁死 | `argentina_ipcva.py:124-133` | IPCVA 6 表 `completed=1 && last_data_date` 即 `continue`，增量模式永不重抓 | 我方代码缺陷 | 删除 completed 跳过，对齐 `argentina_mag.py:415` 的 ADR 做法，按数据日期/游标续抓 | Cody |
| 2 | 🔴严重 | 增量门锁死 | `argentina_magyp.py:186-194` | `magyp_industry_indicators`（最核心官方月频指标）同款 `if row and row[0]: skip` 门锁死 | 我方代码缺陷 | 同上，移除 completed 跳过，依赖 URL+幂等保证可重抓 | Cody |
| 3 | 🔴严重 | 数据已丢失 | `cattle_argentina.db` / `ipcva_precios_pie` | 表被清空（crawl_checkpoint 记 1116 行 → 现 0 行）；fetch_state(completed=1,row_count=0) 使增量门永久 skip；且不在 CORE_TABLES 却有 WHITELIST → 三重盲区 | 我方代码缺陷 + 上游 | 手工备份后强制全量重采重建；纳入 CORE_TABLES 并删 WHITELIST | Rex |
| 4 | 🔴严重 | orphaned 无路径 | `argentina_magyp.py:65-85,198-204` | `magyp_cattle_price/slaughter/monthly_summary` 标 `skip_auto_fetch=True,url=""` 被 continue 跳过，代码从不写这三张表，却被 dashboard 当活源+在 CORE_TABLES 监控 | 我方代码缺陷 | 从 industry_indicators 派生，或从活图移除并标"历史静态" | Cody/Archi |
| 5 | 🔴严重 | 静默丢全表 | `argentina_magyp.py:418-428` | `industry_indicators` 列数≠16 时 `_parse_excel` 直接 `return []` 静默丢全表，C1 主图失源 | 我方代码缺陷 | 列数/列名不符改抛 CRIT 告警而非 return[]；保留回归快照测试 | Archi |
| 6 | 🟠高 | 上游停更+门 | `ipcva_precios_gancho` | date 真实最新 2023-10（runbook 理由失真，实测 2026-03-10），+#1 门锁死 | 上游停更+我方放大 | 复核白名单；前端标注"数据止于 X" | Cody/Rex |
| 7 | 🟠高 | 上游停更+门 | `ipcva_production` / `ipcva_avg_weights` | 上游 2024-09 停更 + #1 门锁死 | 上游停更+我方放大 | 同上；理由补"代码门锁"维度 | Cody |
| 8 | 🟠高 | 静默冻结 | `ipcva_consumer_prices` / `ipcva_consumption` | 同被 #1 门锁死，却**未进白名单**，静默冻结；consumer_prices 09-14 跨 CRIT | 我方代码缺陷 | 修 #1 使其可续更 或 补白名单 | Cody/Rex |
| 9 | 🟠高 | 治理冻结 no-op | `argentina_magyp.py:306-362` | `magyp_international_price`/`mercosur_price` `update_comparison_tables` 为 no-op，冻结 2025-12（ADR-002，上游 Excel 404） | 上游停更+治理（预期内） | 白名单理由成立；前端标"官方冻结"水印 | Cody |
| 10 | 🟡中 | 白名单失真 | `freshness_scan.py:WHITELIST_TABLES` | `ipcva_precios_gancho` 白名单写"date 31-oct-23"，实测 `2026-03-10`；理由与实测矛盾 | 我方治理 | 人工复核上游并修正白名单条目 | Rex |
| 11 | 🟡中 | API 裁剪不足 | `fetcher.ts:562` / `router.py:520` | 日期过滤仅对 `date` 列生效；`period/month` 表拉全量再前端 filter | 我方 | 对 period 列支持服务端 date 过滤 | Archi |
| 12 | 🟡中 | 空数据静默 | `use-argentina-live-cattle-charts.ts` | 表空→computed 返回 null→图不渲染，无"暂无更新"提示，用户误以为 bug | 下游症状 | 空数据显"暂无更新"而非空白 | Archi |
| 13 | 🟡中 | 脆弱兜底 | `use-argentina-live-cattle-charts.ts:223` | `c3Option` intl 分支 `allKeys.slice(13,18)` 魔法下标，intl 缺失时取错列 | 我方 | 改显式字段映射 | Archi |
| 14 | 🟢低 | 落库→API | `router.py:506` | API 通用 `/data` 直读库，契约一致 | — | 无需改动 | Archi |
| 15 | 🟢低 | 前端无 mock | `argentina-data.ts` / `use-*.ts` | grep 全目录 0 命中硬编码常量；"画不出"=背后表空/未建 | 确认 OK | 保持 | Archi |

---

## 🏗️ 端到端数据流（Archi）

```
[爬虫控制台] CattleGlobalPanel.vue
   │ POST /api/v1/cattle-global/fetch/argentina (fullRefresh 默认 false → 增量门生效)
   ▼
[采集命令] commands.py → ArgentinaCollector._fetch_external  ※阿根廷专属
   ├─ fetch_argentina_magyp   (1 活跃 URL: industry_indicators)
   ├─ fetch_argentina_ipcva   (6 个 Agrositio 页面)
   └─ fetch_argentina_mag     (11 个 MAG 端点)
   ▼
[Adapter] 上游 URL/Excel/HTML → 清洗 → 写 cattle_argentina.db  ※阿根廷专属物理库
   │ 关键：cattle_slaughter/cattle_price/monthly_summary/mercosur/international = skip_auto_fetch（永不再拉）
   ▼
[落库] cattle_argentina.db  ▼  [API] GET /data/argentina/{table}
   ▼
[前端 API] cattle-global.ts → fetcher.ts → [Pinia] → [Loader] dashboard-loaders.ts
   ▼
[组件] ArgentinaDashboard.vue → useArgentinaLiveCattleCharts → ECharts
```

**结论**：前端作图**无任何 mock/硬编码兜底**（grep 0 命中），"画不出来"=背后表空/未建；"更新不了"=表被 `skip_auto_fetch` / 上游停更 / 冻结 / 增量门锁死。落库→API 契约一致，断点集中在**采集侧**与**监控侧**。

## 🧪 测试覆盖评估（基于现状）

- 项目全局 0 自动化测试（基线已知）。`industry_indicators` REQUIRED_FIELDS 列数契约已有 2026-08-29 修复但**缺回归测试**，本次 #5 静默丢全表问题无测试拦住。
- 建议：增量门移除后新增「增量续抓幂等」单测；industry_indicators `_MAGYP_CONTRACT_COLUMNS` 列数契约加快照回归测试。

---

## 📊 运行态分诊主表（Rex，硬数据，2026-09-06 21:42 扫描）

| 表 | max_date | 陈进度(天) | 行数 | status | 判定 | 证据 |
| --- | --- | --- | --- | --- | --- | --- |
| ipcva_precios_pie | — | — | **0** | 不可见 | **BROKEN** | checkpoint 记 1116→倒退 0；增量门锁死+不在 CORE_TABLES 却有 WHITELIST→三重盲区 |
| ipcva_precios_gancho | 2026-03-10 | 180 | 1116 | WHITELISTED | **BROKEN** | 白名单理由失真；weekly crit=18 被降级掩盖 |
| ipcva_production | 2024-11 | 674 | 311 | WHITELISTED | DEAD | 上游 Agrositio 改版停更 |
| ipcva_avg_weights | 2024-11 | 674 | 311 | WHITELISTED | DEAD | 同源同期 |
| ipcva_consumption | ≈2023 | ≈1000 | 67 | 不可见 | DEAD | 年频，未进 CORE_TABLES |
| magyp_mercosur_price | 2025-12 | 279 | 132 | WHITELISTED | DEAD | ADR-002 冻结 no-op |
| magyp_international_price | 2025-12 | 279 | 132 | WHITELISTED | DEAD | 同上 |
| magyp_cattle_price | 2026-05 | 128 | 89 | WARN | LAG→临界 | **09-08 跨 CRIT** |
| magyp_cattle_slaughter | 2026-05 | 128 | 86 | WARN | LAG→临界 | 同上 |
| ipcva_consumer_prices | 2026-07 | 67 | 437 | WARN | LAG→临界 | **09-14 跨 CRIT**；未进白名单 |
| magyp_monthly_summary | 2026-06 | 97 | 126 | 不可见 | LAG | 未进 CORE_TABLES，按 monthly 已超线无人报警 |
| magyp_industry_indicators | 2026-07 | 67 | 439 | OK | LAG | monthly_slow 内，正常滞后 |
| mag_entrada_consignatario | 2026-09-06 | 0 | 31554 | OK | OK | — |
| mag_movimientos | 2026-09-06 | 0 | 5048 | OK | OK | — |
| mag_analitico_precios | 2026-09-04 | 2 | 231856 | OK | OK | — |
| mag_precios_categoria | 2026-09-04 | 2 | 17745 | OK | OK | — |
| mag_precios_ruca | 2026-09-04 | 2 | 17345 | OK | OK | — |
| mag_resumen_precios | 2026-09-04 | 2 | 4997 | OK | OK | — |
| mag_entrada_provincia | 2026-09-04 | 2 | 9591 | 不可见 | OK | 未被扫描，实际新鲜 |
| mag_totales_cabezas | 2026-09-04 | 2 | 1242 | 不可见 | OK | last_key 被 'Totales' 污染 |
| mag_igmag | 2026-09-04 | 2 | 1242 | 不可见 | OK | 同上 |
| mag_arrendamientos | 2026-09-04 | 2 | 1241 | 不可见 | OK | 同上 |
| mag_novillitos_401 | 2026-09-04 | 2 | 429 | 不可见 | OK | 333 行 fecha='Totales' |

> 扫描全库 total=141, crit=0, warn=24, whitelisted=28, ok=89；**阿根廷零 CRIT 全部来自白名单+"未纳入扫描"，非健康**。

---

## ⚠️ 监控盲区（前端在用但 freshness_scan 不覆盖，Archi）

`CORE_TABLES['argentina']` 仅监控 15/23 张本国表，**差值 8 张前端可见但监控看不见**：

1. `magyp_monthly_summary`（B8b/B8a 图）
2. `mag_totales_cabezas`（MAG-1a/1b）
3. `mag_igmag`（MAG-1b）
4. `mag_entrada_provincia`（MAG-4）
5. `mag_arrendamientos`（MAG-7）
6. `mag_novillitos_401`（MAG-8）
7. `ipcva_consumption`（人均消费图）
8. `ipcva_precios_pie`（C3 图，已空却未监控）

> 任一张停更/清空，Dashboard 静默陈旧、监控零告警。

---

## 🚨 SEV 评级（Rex）

| 项 | 评级 | 说明 |
| --- | --- | --- |
| 阿根廷 Tab 整体 | **SEV3** | 未宕机；MAG 11 表 0–2 天新鲜，主价格链路正常 |
| ipcva_precios_pie 空表 | **SEV2** | 数据静默丢失无人知晓，控制台点了无效 |
| IPCVA 增量门系统性失效 | **SEV2** | `argentina_ipcva.py:126-131` 锁死 6 表，上游恢复也不续更 |
| 3 表临界倒计时 | **SEV3(P1)** | 09-08 两张 magyp*cattle*\* 跨 CRIT；09-14 ipcva_consumer_prices 跨 CRIT |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修增量门：移除 `argentina_ipcva.py:124-133` 与 `argentina_magyp.py:186-194` 的 `completed=1` skip，对齐 `argentina_mag.py:415` 的 ADR 续抓做法（保留 `INSERT OR IGNORE` 幂等） | Cody | P0 | 本周 |
| 2 | 重建 `ipcva_precios_pie` 空表：先手工 `cp cattle_argentina.db` 备份（backups 目录为空！），再 `fullRefresh=true` 强制全量重采；并纳入 CORE_TABLES + 删 WHITELIST 条目 | Rex | P0 | 本周 |
| 3 | `industry_indicators` 列数/列名不符改抛 CRIT 告警而非 `return []`（防 C1 主图静默失源）+ 加回归快照测试 | Cody | P0 | 本周 |
| 4 | 处置 orphaned 三表 `magyp_cattle_price/slaughter/monthly_summary`：从 industry_indicators 派生或从活图移除并标"历史静态"（消三方矛盾） | Archi | P1 | 本周 |
| 5 | 纳管监控盲区 8 张表入 `CORE_TABLES['argentina']`（MAG 日表 daily、monthly_summary/consumption 月度/年） | Archi | P1 | 本周 |
| 6 | 复核 `ipcva_precios_gancho` 白名单（实测 2026-03-10 与理由矛盾）；前端对冻结/陈旧表加"数据止于 X"水印 | Cody | P1 | 本周 |
| 7 | 09-08 前复核 `magyp_cattle_price/slaughter`；09-14 前复核 `ipcva_consumer_prices`（临界跨 CRIT） | Rex | P1 | 按日期 |
| 8 | 爬虫控制台加"强制全量"开关（当前 `fullRefresh` 恒 false，交互层无法触发 self-heal） | Rex | P1 | 本周 |
| 9 | 4 张 MAG 表 `fecha` 含 'Totales' 汇总行（385/385/385/333 行）取 max 前过滤 | Cody | P2 | 后续 |
| 10 | 白名单体检：给 STATIC 白名单加 `stagnation_ceiling` 自动过期（现成 `WhitelistKind.STALE_RECOVERABLE` 机制） | Rex | P2 | 后续 |
| 11 | 修正 `config.json` 阿根廷调度（weekly）与实际日更口径不一致 | Rex | P2 | 后续 |

---

## ⚠️ 待完善 / 已知局限

- 本次为**只读审计**，未执行任何 DELETE/DROP/UPDATE/INSERT、未修改任何源码；行动项均为待排期修复。
- 三成员（Cody/Rex/Archi）产出已落盘 `deliverables/engineering-assurance/_raw/`，结论高度互证（增量门、orphaned 三表、监控盲区、运行态硬数据一致）。
- 限流教训：平台并发上限触发 429，已改为串行调度解决；本报告无需重跑。
- 上游真实可达性（Agrositio 是否仍可访问、MAGyP 对比 Excel 是否仍 404）需人工联网复核，属 BROKEN/DEAD 判定的最后确认项。

---

## 📚 数据来源 & 成员产出索引

- Rex（SRE 运行态分诊）原始产出：`deliverables/engineering-assurance/_raw/sre-engineer-argentina.md`（含 23 表硬数据、SEV 卡、调度侧检查、止血动作）
- Cody（代码审查师）原始产出：`deliverables/engineering-assurance/_raw/code-reviewer-argentina.md`（含增量门代码确认、白名单复核、采集路径核查、注定更新不了清单）
- Archi（系统架构师）原始产出：`deliverables/engineering-assurance/_raw/architect-argentina.md`（含端到端数据流图、五层断点、契约矩阵、监控盲区 8 表、前端无 mock 确认、ADR 摘要）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
