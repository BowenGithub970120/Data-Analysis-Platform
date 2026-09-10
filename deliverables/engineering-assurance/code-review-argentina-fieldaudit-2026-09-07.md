# 阿根廷 Tab 全字段端到端复查报告

**日期**：2026-09-07 **工作流**：工作流 1（综合代码审查）+ 数据修复 **参与成员**：Cody（代码审计 / 解析器硬化，进行中）、Zhen（编排 + 全库字段体检 + 数据修复）、Rex（重跑验证，待 Cody 完成后调度）

---

## 📌 TL;DR（执行摘要）

- 按"逐个字段"要求，对阿根廷 **23 张采集表**做了全库字段级体检（每表每列非空率、日期范围、异常列名扫描）。
- **本轮修复 2 张"乱码列分裂"表**：`mag_novillitos_401`、`mag_resumen_precios`（与之前 pie 表同根的"表头混入数据值"缺陷，前端 `find('prom')` 选中乱码列导致图表断在 7/24）。
- **清理 2 张表的 `Totales` 历史脏行**：`mag_novillitos_401`（333 行）、`mag_arrendamientos`（385 行）。
- **仍有 1 个解析器级 bug**：`mag_movimientos` 存在一列名叫 `col`（旧 `_safe_identifier` 数字列名降级残留），且最近抓取行数值全 0、`total` 列 99.96% 为空 → 已移交 Cody 做解析器硬化。
- **MAGyP 月度表停留在 2026-05/06/07**：基于 9/6 成功抓取推断为上游停滞（非采集 bug），但 `magyp.gob.ar` 当前 SSL 握手失败，需择机实时复验。

## 🎯 核心结论卡片

| 项目       | 内容                                                                    |
| ---------- | ----------------------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（核心字段 bug 已修；1 解析器 bug + 上游复验待收尾）       |
| 阻塞项数量 | 0（数据主流已恢复；movimientos 退化不阻塞核心图表）                     |
| 关键行动项 | 3 条：mag_movimientos 解析器修复 / MAGyP 上游复验 / Cody 解析器硬化落地 |
| 建议下一步 | 调度 Cody 完成解析器硬化并 commit；恢复网络后复验 MAGyP 上游            |

---

## 🔍 逐字段审计发现（按严重度排序）

| # | 严重度 | 表 | 字段级问题 | 处理 | 来源 |
| --- | --- | --- | --- | --- | --- |
| 1 | 🔴 严重 | `mag_novillitos_401` | 两套互斥列：乱码 `p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom`（412 行，→2026-07-24）+ 干净 `p_r_e_c_i_o_s_prom`（17 行，→09-04）。前端选中乱码列 → 图表断 7/24；且含 333 行 `fecha='Totales'` 脏数据 | **已重建**：合并乱码→干净列、剔除 Totales，现 429 行全列非空、→09-04 | Zhen |
| 2 | 🔴 严重 | `mag_resumen_precios` | 同款乱码列分裂：`cotas_p_r_e_c_i_o_s_máximo`/`p_r_e_c_i_o_s_p_r_e_c_i_o_s_*`(4813 行,2026-07-25) + 干净 `p_r_e_c_i_o_s_*`(184 行,2026-07-28→09-04)，日期 disjoint | **已重建**：合并→干净列，现 4997 行全列非空、→09-04 | Zhen |
| 3 | 🟠 高 | `mag_movimientos` | 存在列名 `col`（数值型，9971/9968…等 20 个离散值，是数字开头列被旧 `_safe_identifier` 降级残留）；`en_pie/muertos/caídos` 历史行有值但**最近 9 月抓取行全 0**；`total` 仅 2/5050 非空 | **待 Cody 解析器硬化**（不盲改，需读上游与解析逻辑） | Zhen 诊断 / Cody |
| 4 | 🟡 中 | `magyp_*` 月度表 | `magyp_cattle_price`/`cattle_slaughter`→2026-05、`monthly_summary`→2026-06、`industry_indicators`→2026-07；均来自同一上游 Excel | 推断上游停滞（9/6 成功抓取即此 MAX）；**待 SSL 恢复后实时复验** | Zhen |
| 5 | 🟢 低 | `ipcva_precios_gancho`/`ipcva_production` | 上游停更（gancho→2023-10，production→2024-09），非 bug | 白名单降级（前端已标注） | 前序 |
| 6 | 🟢 低 | `mag_arrendamientos`/`mag_totales_cabezas`/`mag_igmag` | `fecha='Totales'` 历史脏行 | **已清**：arrendamientos 385 行、novillitos 333 行（本论）；totales_cabezas/igmag 385 行（前序） | Zhen |

### 全库异常列名扫描结果

- 修复后再次扫描 `p_r_e_c_i_o_s_p_r_e_c_i_o_s_*` / `cotas_p_r_e_c_i_o_s_*` / `total_total_*` / `kgs_total_*` / `fecha_p_r_e_c_i_o_s_*` / 列名 `col`：
  - `novillitos_401`、`resumen_precios`：**0 残留** ✅
  - 唯一残留：`mag_movimientos.col`（见 #3）

---

## 🧪 各表逐字段状态总览（23 张）

### MAG（日度，整体健康，更新至 2026-09-04/07）

| 表                        | 行数    | 日期 MAX   | 字段健康                       | 状态        |
| ------------------------- | ------- | ---------- | ------------------------------ | ----------- |
| mag_analitico_precios     | 231,856 | 2026-09-04 | 全列 100%                      | ✅          |
| mag_arrendamientos        | 856     | 2026-09-04 | 清 385 Totales 后全列有值      | ✅ 已修     |
| mag_entrada_consignatario | 31,598  | 2026-09-07 | 全列 100%                      | ✅          |
| mag_entrada_provincia     | 9,591   | 2026-09-04 | 无日期列（参考表）             | ✅ 白名单   |
| mag_igmag                 | 857     | 2026-09-04 | 全列 100%                      | ✅ 前序清脏 |
| mag_meta                  | 1       | —          | 配置表                         | ➖          |
| mag_movimientos           | 5,050   | 2026-09-07 | `col` 异常 + 近期 0 + total 空 | 🔴 待修     |
| mag_novillitos_401        | 429     | 2026-09-04 | 重建后全列 100%                | ✅ 已修     |
| mag_precios_categoria     | 17,745  | 2026-09-04 | 主列 100% / 辅助列 74%         | ✅          |
| mag_precios_ruca          | 17,345  | 2026-09-04 | 同结构                         | ✅          |
| mag_resumen_precios       | 4,997   | 2026-09-04 | 重建后全列非空                 | ✅ 已修     |
| mag_totales_cabezas       | 857     | 2026-09-04 | 全列 100%                      | ✅ 前序清脏 |

### IPCVA（多数上游停更，属正常降级）

| 表                    | 行数  | 日期 MAX          | 状态                       |
| --------------------- | ----- | ----------------- | -------------------------- |
| ipcva_avg_weights     | 311   | 无日期列(Período) | ⏸️ 设计                    |
| ipcva_consumer_prices | 437   | 无日期列(Período) | ⏸️                         |
| ipcva_consumption     | 67    | Año(年)           | 📊 白名单                  |
| ipcva_precios_gancho  | 1,116 | 2023-10           | ⏸️ 上游停更                |
| ipcva_precios_pie     | 1,116 | 2023-10           | ⏸️ 上游停更（schema 已修） |
| ipcva_production      | 311   | 无日期列          | ⏸️ 上游停更                |

### MAGyP（月度，停滞待复验）

| 表                        | 行数 | 日期 MAX | 状态             |
| ------------------------- | ---- | -------- | ---------------- |
| magyp_cattle_price        | 89   | 2026-05  | 🟡 上游待验      |
| magyp_cattle_slaughter    | 86   | 2026-05  | 🟡               |
| magyp_industry_indicators | 439  | 2026-07  | 🟡 最近          |
| magyp_monthly_summary     | 126  | 2026-06  | 🟡               |
| magyp_international_price | 132  | 2025-12  | 🔒 冻结(ADR-002) |
| magyp_mercosur_price      | 132  | 2025-12  | 🔒 冻结(ADR-002) |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修复 `mag_movimientos` 解析器：读 `argentina_mag.py` 的 `_extract_mag_headers`/`_split_mixed_header_data`，定位 `col` 列真实语义（数字列降级）+ 近期行全 0 根因，输出干净列名 | Cody | P0 | 收到本报告的下一个工作段 |
| 2 | 硬化 `argentina_mag.py` 解析器，确保 novillitos_401 / resumen_precios / movimientos 重抓不再生成乱码列或 `col` 列 | Cody | P0 | 同上 |
| 3 | 待 `magyp.gob.ar` SSL 恢复，实时复验 MAGyP 月度 Excel 最新月份；若上游确无新数据→前端 note 措辞改"上游最新发布 X 月"，若有新月份→另查抓取 bug | Rex / Zhen | P1 | 网络恢复后 |
| 4 | 将本轮全部改动（2 张表数据重建 + 解析器硬化 + 测试）commit 入库 | Zhen / Cody | P1 | 修复验证后 |
| 5 | 更新前端 `use-argentina-live-cattle-charts.ts` 选列逻辑，由 `find(k=>k.includes('prom'))` 改为精确匹配 `p_r_e_c_i_o_s_prom`，杜绝"选中乱码列"类问题复发 | 前端 | P2 | 排期 |

---

## ⚠️ 待完善 / 已知局限

- Cody 的解析器硬化代码修复尚在进行中，本报告中的数据重建是**临时止血**（使现有数据可被前端正确读取）；若后续重抓仍生成乱码列，需 Cody 的代码修复彻底闭环。
- `mag_movimientos` 的 `col` 列语义未最终确认（9761/9968 等数值疑似是某种计数/代码），在 Cody 修复前不建议前端依赖该列。
- MAGyP 上游"停滞"判定基于 9/6 成功抓取记录推断，非本次实时确认（当前 SSL 阻断）。

---

## 📚 数据来源 & 成员产出索引

- 全库字段体检脚本：`deliverables/engineering-assurance/_raw/probe_argentina_fields.py`（输出：`probe_argentina_fields.log`）
- 数据重建脚本（主上下文执行）：novillitos_401 / resumen_precios 表重建 + arrendamientos/novillitos Totales 清理
- 备份（桌面，已确认 >0）：
  - `C:\Users\Scarcity\Desktop\db_backups_argentina\db_backup_20260907_143151_pre-novillitos-fix\`（修复前）
  - `C:\Users\Scarcity\Desktop\db_backups_argentina\db_backup_20260907_143828_post-fieldfix\`（修复后）
- Cody（代码审查师）原始产出：解析器硬化 + 逐表审计（进行中，回传后补充）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
