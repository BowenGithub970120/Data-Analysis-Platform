# 阿根廷 tab 跨国对比表跨库拆分实施报告

**日期**：2026-07-30 **工作流**：2（系统设计 — 落地实施） **参与成员**：Archi（架构评估）、Cody（代码改动路径评估）、Rex（替代源可行性调研）、实施 workers（general-purpose ×2）、主理人（编排 + 接管收尾）

---

## 📌 TL;DR（执行摘要）

- **完成用户架构要求**：跨国对比表从"全部堆在 `cattle_argentina.db`"改为"各国数据存本国数据库 + 阿根廷 tab 跨库引用"
- **后端迁移**（commit `d64944a`）：7 个国库各建对比表、只存本国列，列名契约逐字保真
- **前端跨库拼接**（commit `c85b0fdb`）：`fetcher.ts` 新增 `fetchComparisonTable` + `argentina-data.ts` 新增 `mergeComparisonRows`，图表 C5/C6 零改动
- **数据层验证通过**：跨库拼接产出与预期一致，列名契约逐字一致，2025-12 边界无缝缝合
- **清理完成**：删除两张 `_v2` 冗余工作表，原冻结表改名 `_old` 作历史备份
- **残余缺口**（非代码问题）：巴西 MT/MS、乌拉圭、巴拉圭、澳大利亚(2) 源数据缺失，如实 NULL

---

## 🎯 核心结论卡片

| 项目       | 内容                                 |
| ---------- | ------------------------------------ |
| 整体评级   | 🟢 完成                              |
| 阻塞项数量 | 0（缺口列为源数据缺失，非阻塞）      |
| 关键行动项 | 3 条（迁移 / 前端 / 清理，均完成）   |
| 建议下一步 | 择机补齐缺口列源 或 删除 `_old` 备份 |

---

## 一、架构决策（ADR）

**决策**：每个 SQLite 数据库只存本国来源数据；阿根廷 tab 跨国对比通过**前端跨库拼接**实现（方案 A），不新建后端聚合端点。

**理由**：

- 用户明确："`data/cattle_global/cattle_argentina.db` 只存阿根廷的来源"；MAGyP 发布的对比 Excel 是"搬运"各国数据，真正源头在各机构（CEPEA / USDA / StatsCan / MLA）
- 前端拼接零后端 API 改动，复用现有 `fetcher` 的 `getSourceTables` / `fetchAllPages` / `applyCleaning`，改动量小
- 替代方案（后端新增跨库 JOIN 端点）改动后端 API，收益有限，否决

**数据归属原则**：阿根廷库只存阿根廷来源（MAGyP 主工作簿的 Argentina 列）；巴西 CEPEA 进 `cattle_brazil.db`；美国 USDA 进 `cattle_usa.db`；加拿大 StatsCan 进 `cattle_canada.db`；澳大利亚 MLA 进 `cattle_mla.db`；乌拉圭/巴拉圭各自库。

---

## 二、数据归属矩阵

| 对比表 | 列 | 数据源 | 归属库 |
| --- | --- | --- | --- |
| magyp_mercosur_price | Argentina | MAGyP 主工作簿 | cattle_argentina.db |
| magyp_mercosur_price | Brasil - SP (San Pablo) / MT / MS | CEPEA | cattle_brazil.db |
| magyp_mercosur_price | Uruguay | ACG / INAC | cattle_uruguay.db |
| magyp_mercosur_price | Paraguay | ARP | cattle_paraguay.db |
| magyp_international_price | EE.UU / Novillo Choice | USDA LMR | cattle_usa.db |
| magyp_international_price | EE.UU / Vaquillona Choice | USDA LMR | cattle_usa.db |
| magyp_international_price | Canadá / Novillo | Statistics Canada | cattle_canada.db |
| magyp_international_price | Canadá / Vaquillona | Statistics Canada | cattle_canada.db |
| magyp_international_price | Australia / Novillo (1) | MLA | cattle_mla.db |
| magyp_international_price | Australia / Novillo (2) | MLA（无对应→NULL） | cattle_mla.db |

---

## 三、实施步骤

### 1. 后端迁移（commit `d64944a`）

脚本 `scripts/migrate_comparison_to_country_dbs.py` 从 v2 表读数据，按归属矩阵写入 7 个国库。列名逐字保真（含重音 á/ô、空格、括号、序号）。阿根廷库原 132 行表改名 `magyp_mercosur_price_old` 保留。

### 2. 前端跨库拼接（commit `c85b0fdb`）

- `fetcher.ts:505` 新增 `fetchComparisonTable(dbName, tableName)` 精确拉单表
- `argentina-data.ts:129` 新增 `mergeComparisonRows()` 按 `period` 左连接
- Mercosur = 阿根廷库(Argentina) + brazil/uruguay/paraguay 库；International = usa/canada/mla 库
- 图表 C5/C6 的 `labelMap` 按西语列名硬编码，列名契约不变 → **图表层零改动**

### 3. 清理

- 删除 `magyp_mercosur_price_v2` / `magyp_international_price_v2`（冗余工作表，各国库已有真实数据）
- 国际组原冻结表改名 `magyp_international_price_old`（前端已不读，作历史备份）

---

## 四、验证结果

### 数据层验证（模拟前端 merge 逻辑，从 7 库按 period 合并）

- **MERCOSUR** 合并 138 行：Argentina（阿根廷库, 138/138）+ Brasil - SP（巴西库, 138/138）；MT/MS/UY/PY 为 NULL（源本就缺）
- **INTERNATIONAL** 合并 139 行：EE.UU×2（usa 库, 139/139）+ Canadá×2（canada 库, 137/139）+ Australia(1)（mla 库, 139/139）；Australia(2) 为 NULL
- **2025-12 边界无缝缝合**：Mercosur 同月含 Argentina=2.776（阿根廷库）+ Brasil-SP=3.912（巴西库）；Intl 同月含 EE.UU=4.657（usa）+ Canadá=4.722（canada）+ Australia=2.949（mla）——证明各列确实从各自国家库读出并合并
- 列名契约逐字一致（含重音、空格、括号、序号），前端图表 labelMap 可命中

### 类型检查

`vue-tsc --noEmit` 无新增错误（仅项目既有的 `*.test.ts` 历史类型问题，与本次无关）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 补齐巴西 MT/MS 源（CEPEA 州级 boi gordo / bezerro 序列） | 实施 | P2 | 待网络/源可用 |
| 2 | 补齐乌拉圭 ACG / 巴拉圭 ARP 周报采集 | 实施 | P2 | 待网络/源可用 |
| 3 | 澳大利亚(2) 用 MLA 第二 steer 指标补填 或 接受缺口 | 实施 | P3 | 待决策 |
| 4 | 择机删除 `_old` 历史备份（确认无需回看原 MAGyP 冻结值后） | 主理人 | P3 | 后续 |

---

## ⚠️ 待完善 / 已知局限

- 巴西 MT/MS、乌拉圭、巴拉圭：源数据缺失（Cloudflare 403 / SSL 拦截 + 无州级缓存），对比表对应列 NULL
- 澳大利亚(2)：MLA API 无对应第二指标，NULL
- 加拿大最新两月（2026-06/07）NULL（源数据本身缺）
- `_old` 表保留为历史备份（含原 MAGyP 冻结值），非活跃；如需彻底清理可删
- 前端 worker 在 `vue-tsc` 阶段疑似卡死，主理人接管静态核验 + 提交 + 数据层验证 + 清理

---

## 📚 数据来源 & 成员产出索引

- Rex（SRE 工程师）：替代公开数据源可行性调研（外部源可用性）
- Archi（系统架构师）：跨库引用架构方案评估（推荐方案 A 前端拼接）
- Cody（代码审查师）：代码改动路径评估（最小改动清单）
- 实施 workers（general-purpose）：后端迁移脚本 + 前端跨库拼接（代码落地，主理人磁盘核验）
- 主理人（甄宇航）：编排、接管收尾（类型检查 + 提交 + 数据层验证 + 清理）

**分支**：`feat/rebuild-arg-prices-alt-src`

- `48c3e45` feat: rebuild magyp_mercosur_price_v2 from alt public sources
- `d64944a` feat: add one-off migration to split \_v2 comparison tables into per-country DBs
- `c85b0fdb` feat: 阿根廷 tab 跨国对比表改为跨库拼接（各国数据存本国 DB）

**脚本**：`scripts/migrate_comparison_to_country_dbs.py`、`scripts/rebuild_arg_mercosur_v2.py`、`scripts/rebuild_arg_international_v2.py`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
