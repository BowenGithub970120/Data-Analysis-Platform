# Global Cattle · 阿根廷 Tab 数据源修复记录

**日期**：2026-09-06 **工作流**：工作流 1（代码审查）落地修复 + 工作流 4（部署前检查）验证 **参与成员**：Cody（代码审查定位根因）/ Rex（运行态分诊）/ Archi（端到端链路）；主理人按用户确认的方案执行修复 **关联报告**：`code-review-argentina-dataflow-2026-09-06.md`（审计结论）

---

## 📌 TL;DR（执行摘要）

- 用户确认方案后执行「按 MAG 模式移除增量门 + 冻结/空表前端标注」，共改动 **7 个文件 12 处**（后端 4 文件 6 处 + 前端 3 文件 6 处），全部幂等、无 DROP、不依赖上游存活。
- **验证全绿**：后端 `py_compile` 全过 + `freshness_scan --no-baseline` 退出码 0、全局 `crit: 0`、阿根廷监控表 15 → 22 张；前端 `vue-tsc --noEmit` 退出码 0、零类型错误。
- 未执行任何数据库写操作（`ipcva_precios_pie` 空表按用户选择做前端标注，不赌博上游存活）。
- 遗留：上游真停更 6 张表（IPCVA 4 + MAGyP 对比 2）无法代码修复，需人工定期复核。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                                |
| ---------- | ----------------------------------------------------------------------------------- |
| 整体评级   | 🟢 通过（修复全部落地并验证）                                                       |
| 阻塞项数量 | 0（修复层面）；`ipcva_precios_pie` 空表转前端标注，非阻塞                           |
| 关键行动项 | 7 条（后端 4 / 前端 3）                                                             |
| 建议下一步 | 下次爬虫调度后复核 IPCVA/MAGyP 表是否拾取新数据；对上游停更源排期前端降级展示统一化 |

---

## ✅ 已落地修复清单（含文件:行）

### 后端（3 文件，5 处业务改动 + 1 处类型）

| # | 文件:行 | 改动 | 目的 | 验证 |
| --- | --- | --- | --- | --- |
| 1 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_ipcva.py`（原 :123-133） | 移除 `completed=1 && last_data_date` 即 skip 的增量门锁，对齐 MAG adapter（`argentina_mag.py:415` 已删） | 解锁 IPCVA 6 表每次增量重抓，靠 row_hash 主键幂等去重 | py_compile ✅ |
| 2 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_magyp.py`（原 :185-194） | 移除 MAGyP `completed=1` 即 skip 的增量门锁 | 解锁 `magyp_industry_indicators` 等续更 | py_compile ✅ |
| 3 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_magyp.py:418-428` | `_parse_excel` 契约不符（列数≠16 / 出现 col\_）由静默 `return []` 改为 `raise ValueError` | 消除 C1 Novillos 主图「上游改版即整表静默停更且零告警」隐患，失败会进日志 + 触发 freshness CRIT | py_compile ✅ |
| 4 | `backend/src/apps/crawler/cattle_global/scripts/freshness_scan.py` `CORE_TABLES["argentina"]` | 纳入 7 张盲区表（magyp_monthly_summary / mag_totales_cabezas / mag_igmag / mag_arrendamientos / mag_novillitos_401 / mag_entrada_provincia / ipcva_consumption） | 监控表 15 → 22 张，停更/清空不再零告警 | freshness 扫描 crit:0 ✅ |
| 5 | `backend/src/apps/crawler/cattle_global/scripts/freshness_scan.py` `WHITELIST_TABLES` | 无日期列的 `mag_entrada_provincia` / `ipcva_consumption` 走 no_date 白名单降级（照抄 `euro_pig_herds` 双写模式） | 避免无日期列表被误报 MISSING/CRIT | 实测 OK ✅ |
| 6 | （另确认）`argentina_mag.py:415` 增量门此前已移除 | — | — | — |

> 说明：`ipcva_precios_pie` 已随 1 解锁增量重抓能力（非监控盲区——此前已有 WHITELIST 条目，本次改由前端标注兜底，见下）。

### 前端（3 文件，6 处）

| # | 文件:行 | 卡片 | 对应表 | 标注文案 |
| --- | --- | --- | --- | --- |
| 7 | `src/types/cattle-global/common.ts:126` | `ChartMeta` 增加 `note?: string` | — | 类型基座（模板与 computed 共用） |
| 8 | `ArgentinaLiveCattleSection.vue:207` | IGMAG（B8a） | `magyp_monthly_summary`（截至 2026-06） | 历史数据，来源已停更 |
| 9 | `ArgentinaLiveCattleSection.vue:32` | 分品类活牛价格（B8b） | `magyp_monthly_summary`（截至 2026-06） | 同上 |
| 10 | `ArgentinaLiveCattleSection.vue:47` | 活牛价格（2b） | `magyp_cattle_price`（截至 2026-05） | 同上 |
| 11 | `ArgentinaMidstream.vue:371` | 屠宰量（B2） | `magyp_cattle_slaughter`（截至 2026-05） | 同上 |
| 12 | `ArgentinaLiveCattleSection.vue:76` | 饼价（C3） | `ipcva_precios_pie`（空表 0 行） | 数据缺失 / 来源已停更 |

> `ChartTableCard` 原生支持 `meta.note`（`_shared/ChartTableCard.vue:20` 渲染 `⚠️ {{ meta.note }}` + `.mac-chart-card__meta-note` 样式已存在），前端改动为纯展示、零行为变更。

---

## 🧪 验证证据

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 后端语法 | `python -m py_compile` × 3 文件 | ✅ PASS |
| 监控扫描 | `freshness_scan --no-baseline` | ✅ 退出码 0，全局 `crit: 0`，零新增误报 |
| 阿根廷监控覆盖 | 解析扫描 JSON | ✅ 15 → 22 张，8 张盲区全部纳入 |
| 前端类型 | `node node_modules/vue-tsc/bin/vue-tsc.js --noEmit` | ✅ EXIT=0，零错误 |
| 数据实证 | sqlite 直查 4 表 | ✅ 冻结 3 表 86–126 行有历史（2026-05/06），`ipcva_precios_pie` 0 行确认空 |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 下次定时/手动采集后，复核 `ipcva_*`（尤其 ipcva_precios_pie）与 `magyp_industry_indicators` 是否因增量门移除而拾取到新数据 | SRE（Rex） | P1 | 下个采集周期后 |
| 2 | 对 6 张上游真停更表（ipcva_production / avg_weights / consumer_prices / consumption + magyp_mercosur / international）在 WHITELIST 基础上做前端统一「数据截至 YYYY-MM」降级展示 | FE + Docu | P1 | 下个迭代 |
| 3 | `magyp_*` 3 张冻结表长期方案：从 `magyp_industry_indicators` 派生 or 正式从活图移除（ADR 决策） | Archi | P2 | 待排期 |
| 4 | 为「MAGyP 契约 raise」补回归测试（构造列数≠16 的 Excel 断言抛错），防静默回归 | Tessa | P1 | 下个迭代 |
| 5 | `backups/` 目录为空——为 `cattle_argentina.db` 建立定期备份任务（任何未来全量重采前的前置条件） | SRE（Rex） | P1 | 本周 |

---

## ⚠️ 待完善 / 已知局限

- **上游不可控**：IPCVA 4 表（Agrositio 2023-10 / 2024-09 改版停更）、MAGyP 2 张对比价（Excel 404，ADR-002 冻结）为上游停更，白名单理由仍成立，本次未动。
- **空表未重建**：`ipcva_precios_pie` 按用户选择仅前端标注，未强制全量重抓（依赖上游存活，且需先手工备份 DB）。
- **前端标注为手动埋点**：本次 5 处 note 为一次性标注；若后续恢复数据源需人工移除，未做「有数据自动隐藏 note」的联动（可后续优化）。
- **未跑真实采集**：增量门移除的效果需下一次实际调度验证（本次为只读修复 + 静态/类型验证，未触发网络采集）。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：`deliverables/engineering-assurance/_raw/code-reviewer-argentina.md`
- Rex（SRE）运行态分诊：`deliverables/engineering-assurance/_raw/sre-engineer-argentina.md`
- Archi（架构师）端到端链路：`deliverables/engineering-assurance/_raw/architect-argentina.md`
- 审计结论报告：`deliverables/engineering-assurance/code-review-argentina-dataflow-2026-09-06.md`
- 运行验证：`freshness_scan --no-baseline`（stdout JSON）、`vue-tsc --noEmit`（EXIT=0）、sqlite 直查（4 表 max date/行数）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。修复动作经用户逐项确认后执行（增量门按 MAG 模式移除 / 冻结表前端标注 / 空表前端标注）。
