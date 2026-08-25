# uruguay 遗留修复 + 全库缩水扫描收口（followup）

**日期**：2026-08-25 **工作流**：工作流 1（遗留修复 + 数据扫描闭环） **参与成员**：Cody（代码审查师，执行）；主理人甄宇航（独立验收）

---

## 📌 TL;DR（执行摘要）

- 非阻塞遗留 3 项全部修复：**P3 2026-06/07 口径混用重建、mercados 2026-05 Total 补插、exportador 缩水修复（2025-2026）**；2026 方案 B 复核维持并文档化。
- 全库"选择性缩水"扫描：唯一确认缩水表 = `inac_exportacion_exportador.usd_mensual`（约 6,700+ 行受影响，其中 2011-2024 约 3,767 行待官方真值）；其余 18 个 db + uruguay 其他表均为假阳性。
- 严重度：本次修复 🔴 1（P3 假尖峰）/ 🟠 2（mercados Total 缺失、exportador 缩水）；全部闭环。
- 阻塞 / 非阻塞：**无阻塞**；剩余为"待官方真值"类待定项。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                 |
| ---------- | ---------------------------------------------------- |
| 整体评级   | 🟢 通过（可提交）                                    |
| 阻塞项数量 | 0                                                    |
| 关键行动项 | 4 条（commit + 3 待定）                              |
| 建议下一步 | 用户 commit；exportador 2011-2024 待 INAC 真值后修复 |

---

## 🔍 修复明细（含验证）

| # | 项 | 根因 | 修复 | 验证 |
| --- | --- | --- | --- | --- |
| D | P3 2026-06/07 口径混用（27 行差异） | P3 2026-07 是**累计 YTD**（faena-establecimiento-categoria 源返回 1..N 月累计，源文件实测）、1-5 月是月度、6 月缺失 → 前端 7 月画成 122.7 万头**假尖峰** | 用 test_estcat_bov.xlsx（1-6 月累计）+ P3 1-5 月月度重建 6/7 月月度行（删 30 累计行、插 60 行）；adapter FAENA_P3 配置加口径警告注释 | P3 2026-01..07 == P4 逐月 **0 差异**（193,620 / 197,336）；30/30 场 total==P4 |
| B | mercados 2026-05 dolares Total 缺失 | 源文件缺口 | 补插 Total=1,089,404（市场行求和派生），source_file 标注 derived | 市场行和==Total；累计链 213,593→457,757→703,976→861,740→1,089,404 与 destino 逐月一致 |
| A | exportador 缩水（usd_mensual） | 旧 `_num` 选择性缩水（≥1000 行缩水） | 2025-01..12 + 2026-01..05 共 358 行 ×1000（含 sum-anchor 修正 2025-05 CLAY S A 整数行）；锚=官方 evolucion | 2025 残差 ≤±4；2026-07 官方 usd_acumulado 交叉校验 47/48 自洽；无残留 v≥1.0 非整数 |
| C | 2026 方案 B 复核 | 2026 国家/市场级无官方真值（端点 0B） | 已拿到官方聚合真值（evolucion xlsx 与库内逐月一致）；方案 B 聚合级 sanity 通过（destino Total vs 官方 Bovinos 残差 0.03~0.92%）→ 维持现状 + 文档化"待 INAC 发布 2026 国家/市场级真值后复核" | 残差 0.03~0.92% |

## 🔍 全库扫描结论（Task A 扩展）

- **唯一确认缩水表**：`inac_exportacion_exportador.usd_mensual`（2011~2025 全年 + 2026-01..05，约 6,700+ 行）。
- 已修复：2025-01..12 + 2026-01..05 共 358 行。
- **待定**：2011-2024 约 3,767 行确认缩水但**无月度官方真值锚**（evolucion 仅 2025-26；INAC 国家/市场级端点全空）→ 修复方法就绪（`_fix_exportador_shrink.py`）待真值。
- 例外：ZUTFRAY SA 2026 单家（官方累计 8,151 vs 修复后 1-5 月+7 月 8,995）待源 xls 复核。
- 其余 18 个 db + uruguay 其他表均**假阳性**（价格/活重/百分比天然小数，adapter 解析正确）。

## 🧪 独立验收（主理人抽查）

- `PRAGMA integrity_check` = **ok**
- P3 2026-01..07 逐月 == P4（182,967/183,133/168,115/130,357/171,679/193,620/197,336）
- mercados 2026-05 Total=1,089,404 == 市场 dolares 和（derived 标注明确）
- exportador 2025-01/05 抽样（BILACOR=8,129 / BREEDERS=17,918 等千美元合理）；2025-2026 非整数残留 = **0**
- 备份：`_backups_uruguay_followup_2026-08-25/`（写库前完整备份）

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | **commit 全部改动**（含本轮 followup 修复） | 用户 | P0 | 用户决定 |
| 2 | exportador 2011-2024 约 3,767 行：待 INAC 月度官方真值后按 `_fix_exportador_shrink.py` 修复 | Cody | P2 | INAC 真值发布后 |
| 3 | FAENA_P3 adapter：改单月区间请求或累计差分转月度（注释已说明，待排期） | Cody | P2 | 下轮迭代 |
| 4 | ZUTFRAY SA 2026 单家例外：待源 xls 复核 | Cody | P2 | 源可取时 |

---

## ⚠️ 待完善 / 已知局限

- **未 commit**：全部改动停留工作区。
- **exportador 2011-2024**：确认缩水但无真值无法安全修复（宁缺毋错，不猜）。
- **ZUTFRAY SA 2026**：单家累计口径与修复后月度存在差，待源文件确认。
- **2026 国家/市场级真值**：INAC 端点 0B，待发布后复核方案 B。
- FAENA_P3 adapter 长期方案（单月区间/差分转月度）未实现，仅注释说明。

---

## 📚 数据来源 & 成员产出索引

- Cody 产出：`_fix_uruguay_followup_2026-08-25.md`（工作区根，完整执行报告）；脚本 `_fix_exportador_shrink.py` / `_fix_uruguay_p3_monthly.py` / `_scan_all_dbs_shrink.py`；真值 `tmp_inac/test_estcat_bov.xlsx`、`_tmp_serie_destino_c7938.xlsx`、官方 evolucion xlsx。
- 主理人验收：PRAGMA integrity_check、P3==P4 逐月对账、mercados Total==和、exportador 残留检查。
- 备份：`_backups_uruguay_followup_2026-08-25/`（本轮）+ 前序 5 个备份目录。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
