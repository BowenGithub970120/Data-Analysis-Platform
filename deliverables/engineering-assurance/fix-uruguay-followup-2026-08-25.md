# 遗留修复 + 全库选择性缩水扫描 — 执行报告（code-reviewer，2026-08-25）

数据库：`data/cattle_global/cattle_uruguay.db` 备份：`data/cattle_global/_backups_uruguay_followup_2026-08-25/cattle_uruguay.db`（写库前完整备份，铁律）修复脚本（保留）：`_fix_exportador_shrink.py`、`_fix_uruguay_p3_monthly.py`、`_scan_all_dbs_shrink.py` 真值文件（保留）：`tmp_inac/test_estcat_bov.xlsx`（INAC faena-establecimiento 快照，1-6 月累计）、 `_tmp_serie_destino_c7938.xlsx`（INAC 官方 destino/mercados serie 2004-2025）未 commit；未触碰已完成并验收部分（faostat_trade / grace_tws / uruguay Item1+Item2）。

---

## A. 全库"选择性缩水"扫描（P1）

### 结论

旧 `_num` 千分位 bug（2026-08-24 修复前，西语"点=千分位"）**只影响 uruguay adapter**，全库扫描（19 个 cattle\_\*.db，数值型列三层签名：3 位小数∈[1,1000) + 整数混排）确认：

| 库 | 表.列 | 判定 | 说明 |
| --- | --- | --- | --- |
| cattle_uruguay | inac_exportacion_exportador.usd_mensual | **确认缩水** | 2011~2025 + 2026-01..05 旧导入被缩 1000×；2026-07 已修复列正确 |
| cattle_uruguay | destino / mercados / producto / evolucion / faena 各表 / peso / precios | 无缩水 | destino/mercados 已修（验收）；producto/evolucion/faena/peso/precios 值量级正常、无 3 位小数缩水签名 |
| 其余 18 个 db | 全部数值列 | **假阳性** | 价格/kg、活重、百分比、指数等天然小数（如 ipcva 价格 3→30,260 ARS、faena_peso kg_pie≤653.8、uk/ams 价格 per cwt）；其 adapter 均用正确解析 `.replace(".","").replace(",",".")` |

### 修复（exportador 2025-2026，已验证）

- 规则：v≥1.0 且非整数 → 真值≥1000 被缩水（3 位小数签名）→ ×1000；v<1.0 → 真值小、不缩；整数行仅当 sum-anchor 有清晰子集才 ×1000（2025-05 CLAY S A 2.0→2000）。
- 锚：`inac_exportacion_evolucion.total_usd_mil`（官方 2026 xlsx 复核一致）== 月 usd_mensual 之和。2025-01..12 修复后残差 ≤±4（0.002%）；2026-07 未动（正确）。
- 逐出口商交叉校验：2026-07 官方 `usd_acumulado`（YTD，固定解析）== 修复后 1-5 月 + 7 月 + 6 月隐含值，47/48 出口商自洽；仅 **ZUTFRAY SA** 例外（修复后 1-5 月 8,414 + 7 月 581 > 官方累计 8,151，疑 INAC 对 ZUTFRAY 2026 下调约 844，需源 xls 复核）。
- **执行**：358 行 UPDATE（2025 全年 12 个月 + 2026-01..05），row_hash 同步重算。已 commit。
- 修复后 2026-01..05 月残差 vs 官方 evolucion：+63 / +610 / +96 / -67 / -1541（≤0.57%，为 2026-07-04 快照与 2026-08-24 快照间 INAC 修订差异，非缩水）。

### 待定（未写库）

- **inac_exportacion_exportador 2011-2024：约 3,767 行非整数"缩水签名"行确认存在**，但 2011-2024 无月度"全品类出口总额"锚（evolucion 仅 2025-26；INAC 国家/市场级端点全空：exportacion-destino/pais/getdestinos/mercados 均 0B）。修复方法已就绪（v≥1.0 非整数×1000 + sum-anchor），待取得 INAC 2011-2024 月度官方真值后执行。
- ZUTFRAY SA 2026 系列（见上）待源 xls 复核。

---

## B. mercados 2026-05 dolares Total 行缺失（P2）— 已修

- 源缺口：INAC exportacion-mercados 无 Total 行（8 市场行在）。市场行和 = 1,089,404 == destino 2026-01..05 累计 ×1000。
- 补插 `(2026,5,'Total','dolares',1,089,404)`，source_file 标注"由市场行求和派生（源缺口）"。
- 验证：市场行之和 == Total（1,089,404 == 1,089,404）✓；Total 累计链 213,593 → 457,757 → 703,976 → 861,740 → 1,089,404（月度增量与 destino 逐月一致）✓。

## C. 2026-01..05 方案 B 复核（P2）— 维持现状 + 文档化

- **拿到官方 2026 真值（聚合级）**：DIAEUtils `cmdaction=exportacion-evolucion&format=xlsx` 成功下载，2026 逐月 Bovinos/Ovinos/Otros/Total 与库内 inac_exportacion_evolucion 完全一致（1月 213,359/8,960/32,550/254,870 … 7月 256,868/2,215/35,326/294,409；年累计 1,585,518/34,342/265,559/1,885,419）。
- **国家/市场级 2026 官方真值不可得**：exportacion-destino / exportacion-pais / getdestinos / getmercados 均 0B；exportacion-mercados 仅 Total=0（26B）。→ 确认 2026 无官方 destino/mercados 真值可复核方案 B 逐行。
- **聚合级 sanity 通过**：方案 B 的 destino Total（修复后）与官方 Bovinos 月值残差 +234/+608/+92/-45/-2110（0.03~0.92%），量级正确（若仍缩水 1000× 残差将 ≈-99.9%）；mercados Total 与官方"含 ovino+otros"总量差 ~-16% 为已知口径差异（表为牛肉口径）。
- **决定**：方案 B 结果维持现状；结论写入 adapter 注释 + 本报告："待 INAC 发布 2026 国家/市场级真值后复核"。

## D. 2026-07 P3 vs P4 口径差异（P2，27 行）— 根因确认 + 已修

- **根因**：P3(inac_faena_establecimiento) 2026-07 为【累计口径】——INAC `faena-establecimiento-categoria` 在 frommonth=1..tomonth=N 时返回 1..N 月累计（源文件实测 'Faena de Bovinos entre 1/2026 y 7/2026' 行值为累计）。P4(inac_faena_establecimiento_mes) 为【月度】。但 P3 2026-01..05 是月度（==P4 逐场），2026-06 缺失(0行)，2026-07 却为累计 → 表内口径混用 = 数据错误（前端 extractSlaughterByEstablishment 会在 7 月出现 122.7 万头假尖峰）。
- **修复（重建为月度，全部来自真实 INAC 数据）**：
  - 6月月值(场,品类) = test_estcat_bov.xlsx(1-6月累计) − P3(1-5月)月度累计；
  - 7月月值(场,品类) = P3_7月累计 − test_estcat_bov.xlsx(1-6月累计)；
  - 校验：30/30 场 total == P4 6月/7月逐场（3 家名称差异归一化匹配）；月度合计 2026-06=193,620 == P4 6月；2026-07=197,336 == P4 7月。
  - 执行：删除 30 行累计 7 月行，插入 60 行（6 月 30 + 7 月 30），row_hash 按 adapter `_insert_rows` 规则生成。
  - 修复后 P3 2026-01..12 逐月合计 == P4（0 差异）。
- **adapter 注释**：uruguay_adapter.py FAENA_P3 配置处新增口径警告（勿再写累计值入月度表；下次抓取改单月区间或按累计差分转月度），已落库。

---

## 待办 / 待定清单

1. exportador 2011-2024（约 3,767 行）——待 INAC 2011-2024 月度全品类官方真值后按 `_fix_exportador_shrink.py` 方法修复。
2. ZUTFRAY SA 2026 系列——待源 xls 复核（官方累计 8,151 vs 修复后 1-5月+7月 8,995）。
3. exportador 2026-06 无行（源缺口）——非缩水问题，记录即可。
4. FAENA_P3 adapter 逻辑：建议下次迭代改单月区间/累计差分（注释已说明）。
