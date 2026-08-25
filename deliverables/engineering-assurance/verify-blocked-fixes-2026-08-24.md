# 受限项修复代码验证报告（v3 最终：uruguay 数据正确性修复闭环）

**日期**：2026-08-24 **工作流**：工作流 1（代码审查 + 修复闭环验证） **参与成员**：Cody（代码审查师，审查/复核/修复 3 轮）；主理人甄宇航（数据级验证，多轮 SQLite 交叉对账）

> **版本说明**：v1 定性 uruguay 821 行为"未实跑需拆 PR"；v2 用户纠正后撤销定性、改为"已实跑但发现数据缺陷"；v3（本版）uruguay 缺陷全部修复 + 数据治理 + 复验通过，**可提交**。

---

## 📌 TL;DR（执行摘要）

- 整体结论：4 处受限项修复**真实落地、对症、数据验证生效**（不变）；uruguay 821 行经历"通道健康已实跑 → 数据缺陷 → 全修复"闭环，**数据正确性达标，可提交**。
- 修复清单（uruguay）：`_num` 千分位解析（1000 倍缩水）、EXPO_P5 静默失败（scraped_at）、插入计数虚高、FAENA_P4 口径断裂（Novillos→全品类）、m3 历史复制 bug、EXPO_P1 产品写国家表语义污染。
- 验证：FAENA_P4 1-7 月合计**全部对齐** FAENA_P2 'Bovinos'；EXPO_P5 真实落库 24 行；fetch_state 计数真实；单测 48 + collector 39 通过。
- 严重度分布（修复前 → 已修复）：🔴 5 / 🟠 3 / 🟡 3 / 🟢 2 → **当前无未修复缺陷**。
- 阻塞 / 非阻塞：**无阻塞**；剩余为业务增强与历史数据清理项（非阻塞）。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                             |
| ---------- | ---------------------------------------------------------------- |
| 整体评级   | 🟢 通过（uruguay 修复后数据正确性达标，可提交）                  |
| 阻塞项数量 | 0                                                                |
| 关键行动项 | 5 条（均为遗留增强/清理项）                                      |
| 建议下一步 | 用户 commit；后续处理 EXPO_P1/P4 端点、m3 复制排查、历史缩水数据 |

---

## 🔍 uruguay 修复闭环（缺陷 → 修复 → 验证）

| # | 缺陷 | 根因 | 修复 | 验证结果 |
| --- | --- | --- | --- | --- |
| 1 | 🔴 `_num` 千分位解析 bug（数值缩水 1000 倍） | 西语区格式"点=千分位、逗号=小数"，`_num` 只处理逗号/逗号+点，`'182.967'→182.967`、`'1.585.518'→None` | `_num` 全面实现处理矩阵（仅点/多点+无逗号/带%），+单测 30+ 实测值 | FAENA_P2 'Bovinos' 6月=193,620/7月=197,336；EXPO_P2 m7=256,868，不再缩水 |
| 2 | 🔴 EXPO_P5 静默全量失败 | 表 `scraped_at NOT NULL` 而 parser 无该字段；`INSERT OR IGNORE` 对 NOT NULL 违规静默跳过 | `_p_expo_p5` 补 `scraped_at` + `replace=True`（OR REPLACE 覆盖旧行） | EXPO_P5 hashed=24 真实落库；6月=238,024/7月=256,868（修复前 0） |
| 3 | 🟠 `_insert_rows` 计数虚高 | OR IGNORE 忽略行也 count+=1（348 报实 221） | 改 `cursor.rowcount` 统计真实插入 + `replace=True` 支持 OR REPLACE | fetch_state.row_count 与表内真实插入一致；幂等复跑返回 0 |
| 4 | 🔴 FAENA_P4 口径断裂（Novillos-only） | `faena-establecimiento-mes` 配置误传 `categoria: "Novillos"` → 6/7 月只抓 Novillos（94,045 vs 全品类 197,336），前端假腰斩 | 删除 categoria 参数，只留 `especie: Bovinos`；+回归测试（配置不得传 categoria） | 1-7 月合计全部对齐 FAENA_P2 'Bovinos'（见对账表） |
| 5 | 🔴 m3 历史复制 bug | 2026-03 的 28 行历史行 = 2026-02 逐行复制（旧导入错误，非本次引入） | 备份后 scoped 删除 m3 错误复制行，重跑写入正确值 | m3=168,115（与 FAENA_P1/P2 参照一致），NULL 复制行残留=0 |
| 6 | 🔴 EXPO_P1 产品写国家表（语义污染） | `exportacion-resumen` 返回产品维度，`inac_exportacion_destino` 是国家维度；原代码把产品名写进 `pais` 列 | 标记 `unavailable=True` + 显式告警 + fetch_state row_count=0 | EXPO_P1 hashed=0，无新污染行 |
| 7 | 🟠 FAENA_P1 / EXPO_P4 缺口 | 无对应简单端点（FAENA_P1 无 cmdaction / EXPO_P4 需 getmercados） | FAENA_P1：faena-especie ×4 品类合并补抓（1-7 月全品类填充）；EXPO_P4：unavailable + 显式 skipped | FAENA_P1 m7=197,336（= Bovinos）；EXPO_P4 显式告警 |
| 8 | 🟠 FAENA_P2 品类细分缺失 | 新代码只写 'Bovinos' 汇总 | 源 xlsx 支持 categoria → 追加 Novillos/Vacas/Terneros/Toros 细分查询 | 6/7 月品类行齐全，品类和=Bovinos 精确一致 |
| 9 | 🟡 trust_env=False | 有意为之（代理对 inac.uy 抖动），直连成功 | 保留 + 建议可配置化 | 实跑成功，不构成问题 |
| 10 | 🟡 硬编码列索引 `_FAENA_P4_VALUE_COLS` | 潜在脆弱性 | 现场验证当前布局完全正确，保留 + 注释依赖 | 列位 1→7/2→10/…/12→46 实测一致 |

### FAENA_P4 最终对账（月合计 vs FAENA_P2 'Bovinos'）

| 月   | FAENA_P4 sum  | Bovinos | 一致 | 备注            |
| ---- | ------------- | ------- | ---- | --------------- |
| 1    | 182,967       | 182,967 | ✓    | 历史行          |
| 2    | 183,133       | 183,133 | ✓    | 历史行          |
| 3    | **168,115**   | 168,115 | ✓    | 复制 bug 已修   |
| 4    | 130,357       | 130,357 | ✓    | 历史行          |
| 5    | 171,679       | 171,679 | ✓    | 历史行          |
| 6    | **193,620**   | 193,620 | ✓    | 本次修复        |
| 7    | **197,336**   | 197,336 | ✓    | 本次修复        |
| 8-12 | 0（源未发布） | None    | —    | 源面板 maxMes=7 |

## 数据治理执行记录（铁律：先备份）

1. **备份**（`data/cattle_global/_backups_uruguay_fix_2026-08-24/`）：cattle_uruguay.db（25 表行数校验一致）+ cattle_uruguay_pre_faena_p4_fix.db + cattle_uruguay_pre_m3_fix.db。
2. **删除错误行**（scoped，按 row_hash 筛选 2026-08-24 新写行，历史 NULL 行不动）：
   - 第一轮：469 行（EXPO_P1 21 / EXPO_P2 109 / EXPO_P3 60 / FAENA_P2 12 / FAENA_P3 30 / FAENA_P4 221 / FAENA_P5 7 / FAENA_P6 7 / FAENA_P7 2）——删前 COUNT 展示、删后校验 hashed=0。
   - 第二轮：FAENA_P4 hashed 221 行（Novillos-only）+ m3 历史复制 28 行。
3. **重跑**（修复后）：`fetch_uruguay` → inserted=33,659 / skipped=2（EXPO_P1/P4）/ errors=0；面板真实插入（FAENA_P4 28 行为 m3 补行，其余幂等命中）。
4. **复跑幂等**：第二次 fetch 面板仅 OR REPLACE 快照表覆盖（EXPO_P5=24/FAENA_P1=12），其余 OR IGNORE 命中返回 0——计数与幂等正确。

## 🏗️ 4 处受限项修复确认（v1/v2 结论，不变）

- `faostat_adapter.py`（Element 小写归一化 + URL 换路径）🟢 对症；遗留注释 :459 夸大待修。
- `japan_estat.py`（flow 参数 + M/X 出口补采）🟡 耗时翻倍逼近 fetch-all 超时预算。
- `grace_adapter.py`（aiohttp 下载器 + 禁用模拟回退）🟢；`_simulate_grace` 死代码待清理。
- `argentina_mag.py`（target_date 回溯 + schema-drift 加列 + 日志升级）🟡 缺 row_hash 存量表补列。
- 数据级证据（不变）：`cattle_argentina.db` `mag_resumen_precios`/`mag_novillitos_401` 2026-08-04~08-21 已补齐。

## 🧪 测试覆盖评估

- 新增 `tests/test_uruguay_adapter_fix.py`：48 用例（`_num` 矩阵 30+ 值、插入计数真实性、NOT NULL 违规、scraped_at、FAENA_P1 合并、FAENA_P2 品类配置、FAENA_P4 无 categoria 回归等）+ collector 既有 39 → **87 全部通过**。
- py_compile OK；CRLF 保留（1372 CRLF / 0 bare LF），`git diff --stat` 仅目标文件（uruguay_adapter.py + 测试），未碰其他 4 个修复文件。
- 主理人独立抽查：3 轮 SQLite 交叉对账（FAENA_P4 全月 vs Bovinos、EXPO_P5 hashed、FAENA_P2 品类和、m3 残留、fetch_state 计数）全部通过。
- 缺口：`_num`/FAENA_P4 已有单测；其余适配器修复仍无回归测试（沿用 v1 结论）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | **commit 本轮 uruguay 修复**（含 821 行改动 + 本次 7 项修复 + 测试） | 用户 | P0 | 用户决定 |
| 2 | EXPO_P1 国家级出口端点：若业务需要国家维度，研究 getproductos / 旧 .xls 直链方案（当前 unavailable+告警） | Cody + 人类负责人 | P1 | 业务确认后 |
| 3 | EXPO_P4 市场维度端点：getmercados 逐市场抓取（当前显式 skipped） | Cody | P1 | 下轮迭代 |
| 4 | m3 同类复制 bug 全库排查：其它年份/月份是否也有历史复制行（本次仅修 2026-03） | Cody | P2 | 技术债迭代 |
| 5 | 历史 EXPO_P1 缩水数据清理（如 4.249 vs 4249，历史遗留非本次引入） | Cody | P2 | 技术债迭代 |
| 6 | 4 处修复收尾：argentina row_hash 补列、japan 超时监控/预算、faostat 注释、grace 死代码清理 | Cody | P2 | 技术债迭代 |

---

## ⚠️ 待完善 / 已知局限

- **FAO 服务端仍阻塞**：`faostat_adapter.py` 代码已修复，但 FAO 侧 Trade zip 实测仍 403 / fenixservices 521，需源恢复后 `run_faostat_trade_sync()` 灌数——代码就绪 ≠ 数据就绪。
- **EXPO_P1 / EXPO_P4**：无国家级/市场级简单端点，当前显式 unavailable+告警；业务需要时另立任务。
- **历史缩水数据**：旧导入的部分 EXPO_P1 国家行（2026 前月份）值本身缩水（4.249 vs 4249），非本次引入，待整体清理。
- **FAENA_P4 8-12 月**：源面板 maxMes=7 未发布，8-12 月 hashed 行为 0 值占位（sum=0，无污染）。
- **缺少完整自动化测试**：4 处受限项修复（faostat/japan/grace/argentina）仍无回归测试。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）产出：
  - v1 审查：4 修复对症确认 + uruguay 初步处置（后撤销定性）。
  - v2 复核：基于 DB+日志+现场抓取 xlsx 三方证据，定性修正 + 7 项风险分级。
  - v3 修复 ×2：`_num`/EXPO_P5/计数/FAENA_P4/m3/EXPO_P1 修复 + 数据治理 + 测试（48+39 通过）。
- 主理人（甄宇航）验证：多轮 SQLite 交叉对账（FAENA_P4 vs Bovinos、EXPO_P5 hashed、m3 残留、fetch_state 计数、FAENA_P2 品类和）；git 改动范围核查。
- 备份：`data/cattle_global/_backups_uruguay_fix_2026-08-24/`（主备份 + pre_faena_p4_fix + pre_m3_fix）；早前 `_backups_blocked_closure_2026-08-24/`。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
