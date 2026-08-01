# 跨国对比表数据归属拆分 — 架构方案与实施计划

**日期**：2026-07-30 **工作流**：工作流 2（系统设计） **参与成员**：Archi（系统架构师）、Cody（代码审查师）

---

## 📌 TL;DR（执行摘要）

- 用户要求：`cattle_argentina.db` 只存 MAGyP 阿根廷来源的数据，别国数据拆分到各自国家库，阿根廷 tab 跨库引用
- 推荐方案：**方案 A（前端拼接）** — 阿根廷 tab 调多国 `fetchCountryTables`，前端按 `period` merge，后端零改动
- 前端改动量：约 40 行（`argentina-data.ts`），图表 C5/C6 零改动
- 后端改动量：6 个 adapter 扩展 + 4 个 collector 注册 + 1 个迁移脚本，约 680 行
- 阻塞：Mercosur 的 Uruguay / Paraguay / Brasil-MT/MS 四列暂无可用数据源（v2 中为 NULL），建议分阶段推进

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                           |
| ---------- | ------------------------------------------------------------------------------ |
| 整体评级   | 🟡 有条件通过（分阶段实施）                                                    |
| 阻塞项数量 | 1（UY/PY/MT/MS 四列无替代源）                                                  |
| 关键行动项 | 5 条                                                                           |
| 建议下一步 | 先实施 International 拆分（低风险）+ Argentina 列保留，Mercosur 缺口列后续攻克 |

---

## 1. 架构决策记录 (ADR)

### ADR-001: 数据归属原则

**决策**：每个 SQLite 数据库只存本国来源的数据。阿根廷库里不塞巴西 CEPEA、澳大利亚 MLA 等别国源。阿根廷 tab 需要跨国对比时，跨数据库引用。

**理由**：

- 数据源独立性：各国数据源独立更新，互不耦合
- 复用性：巴西的 CEPEA 价格数据放在 `cattle_brazil.db` 后，巴西 tab 也可以直接展示
- 可维护性：每国 adapter 只管本国库，清晰无歧义

### ADR-002: 跨库引用方案选择

**方案 A（前端拼接，推荐）**：阿根廷 tab 分别调多国 `fetchCountryTables`，在前端 `argentina-data.ts` 按 `period` merge。C5/C6 图表只认西语列名 key，merge 后 key 不变 → 图表零改动。

**方案 B（后端聚合 API）**：新增 API 端点，后端跨库 JOIN 后返回虚拟表，前端无感。后端改动大，且当前 `SqlDataQueryRepository` 只支持单库查询。

**方案 C（SQLite ATTACH）**：ATTACH 多库后单 SQL 跨库查询。数据库文件路径需硬编码，不利于容器化部署。

| 维度     | 方案 A（前端拼接）         | 方案 B（后端聚合）          | 方案 C（SQLite ATTACH） |
| -------- | -------------------------- | --------------------------- | ----------------------- |
| 前端改动 | ~40 行                     | 0 行                        | 0 行                    |
| 后端改动 | 0 行                       | 大（新端点 + 跨库查询引擎） | 中（路径配置）          |
| 维护性   | 好（每国独立）             | 好（集中聚合）              | 差（硬编码路径）        |
| 性能     | 多次 fetch（可并行）       | 单次请求                    | 单次 SQL                |
| 已验证   | Australia MLA 已有类似模式 | 无                          | 无                      |

**结论：选择方案 A**。复用 Australia MLA 已验证的跨库模式，改动最小，风险最低。

---

## 2. 数据归属矩阵

### Mercosur 表（`magyp_mercosur_price`）

| 列 | 数据源 | 应存数据库 | 数据状态 |
| --- | --- | --- | --- |
| Argentina | MAGyP 主工作簿 | `cattle_argentina.db` | ✅ v2 已重建，0.0% 偏差 |
| Brasil - SP (San Pablo) | CEPEA/ESALQ | `cattle_brazil.db` | ✅ v2 已重建，口径阶跃 +100% |
| Brasil - MT (Rondonópolis) | CEPEA（州级 bezerro） | `cattle_brazil.db` | ❌ v2 NULL，无替代源 |
| Brasil - MS (Três Lagoas) | CEPEA（州级 bezerro） | `cattle_brazil.db` | ❌ v2 NULL，无替代源 |
| Uruguay | ACG/INAC | `cattle_uruguay.db` | ❌ v2 NULL，网络拦截 |
| Paraguay | ARP/SENACSA | `cattle_paraguay.db` | ❌ v2 NULL，网络拦截 |

### International 表（`magyp_international_price`）

| 列 | 数据源 | 应存数据库 | 数据状态 |
| --- | --- | --- | --- |
| EE.UU / Novillo Choice | USDA LMR (5-Area Direct) | `cattle_usa.db` | ✅ v2 已重建，-5~-6% 偏差 |
| EE.UU / Vaquillona Choice | USDA LMR (5-Area Direct) | `cattle_usa.db` | ✅ v2 已重建，-5~-6% 偏差 |
| Canadá / Novillo | Statistics Canada 32-10-0077-01 | `cattle_canada.db` | ✅ v2 已重建，补齐原 NULL |
| Canadá / Vaquillona | Statistics Canada 32-10-0077-01 | `cattle_canada.db` | ✅ v2 已重建，补齐原 NULL |
| Australia / Novillo (1) | MLA NLRS Heavy Steer | `cattle_australia.db` | ✅ v2 已重建，-0.2% 偏差 |
| Australia / Novillo (2) | （原表含义不明） | `cattle_australia.db` | ❌ v2 NULL，无可比指标 |

### MLA vs Australia 库选择

`cattle_mla.db` 是 MLA 专用库，`cattle_australia.db` 是澳大利亚通用库。当前 MLA 的 NLRS indicator prices 已在 `cattle_mla.db` 中。建议 Australia 列放入 `cattle_mla.db`（数据源是 MLA），保持与现有 MLA 数据一致。

---

## 3. 前端跨库拼接方案

### 数据流

```
阿根廷 tab
  ├── fetchCountryTables('argentina') → { magyp_mercosur_price: [{period, Argentina}] }
  ├── fetchCountryTables('brazil')    → { magyp_mercosur_price: [{period, "Brasil - SP..."}] }
  ├── fetchCountryTables('uruguay')   → { magyp_mercosur_price: [{period, Uruguay}] }
  ├── fetchCountryTables('paraguay')  → { magyp_mercosur_price: [{period, Paraguay}] }
  ├── fetchCountryTables('usa')       → { magyp_international_price: [{period, "EE.UU..."}] }
  ├── fetchCountryTables('canada')    → { magyp_international_price: [{period, "Canadá..."}] }
  └── fetchCountryTables('australia') → { magyp_international_price: [{period, "Australia..."}] }
                ↓
      argentina-data.ts: 按 period merge 所有结果
                ↓
      C5/C6 图表: 只认西语列名 key，零改动
```

### 前端改动文件

| 文件                                  | 改动                                              | 行数 |
| ------------------------------------- | ------------------------------------------------- | ---- |
| `argentina-data.ts`                   | L313-317 改为多国 fetcher + merge                 | ~40  |
| `fetcher.ts`                          | 不改（`fetchCountryTables` 已支持任意 CountryId） | 0    |
| `use-argentina-live-cattle-charts.ts` | 不改（labelMap key 不变）                         | 0    |

### Merge 逻辑

```ts
// 伪代码
const countries = ['argentina', 'brazil', 'uruguay', 'paraguay'] // Mercosur
const results = await Promise.all(countries.map((c) => fetchCountryTables(c)))
const mergedRows = mergeByPeriod(results.flatMap((r) => r['magyp_mercosur_price']))
// rowsToRecord 已按 timeKey 做 key → merge 只需 Object.assign 同 period 的行
```

`rowsToRecord(rows, 'period')` 已经按 period 做 key，所以 `Object.assign({}, ...samePeriodRows)` 就能完成 merge。C5/C6 的 `buildPriceSeries` 只认 key 是否匹配 labelMap，不关心数据来源。

---

## 4. 后端改动清单

### 必须改

| # | 文件 | 改动描述 | 类别 |
| --- | --- | --- | --- |
| 1 | `argentina_magyp.py` | 从 `DATA_SOURCES` 移除 mercosur/international 对比表条目；保留 Argentina 列逻辑 | adapter |
| 2 | `argentina_collector.py` | 从 `_TABLES` 移除 4 张对比表 | collector |
| 3 | 扩展 `brazil_cepea.py` | 添加 Mercosur Brasil-SP 列写入 `cattle_brazil.db`（复用 `_insert_rows`） | adapter |
| 4 | 扩展 `usa_adapter.py` | 添加 International 美国列写入 `cattle_usa.db`（迁移 USDA LMR 逻辑） | adapter |
| 5 | 扩展 `canada_adapter.py` | 添加 International 加拿大列写入 `cattle_canada.db`（迁移 StatCan 逻辑） | adapter |
| 6 | 扩展 `australia_mla.py` | 添加 International 澳大利亚列写入 `cattle_mla.db`（迁移 MLA NLRS 逻辑） | adapter |
| 7 | 4 个 collector 注册 | brazil/usa/canada/mla collector 的 `_TABLES` + `_fetch_external` | collector |
| 8 | `argentina-data.ts` | 多国 fetcher + merge | 前端 |

### 建议改

| # | 文件 | 改动描述 |
| --- | --- | --- |
| 9 | `shared/` 提取 | 将 `_insert_rows` / `_ensure_table_dynamic` / `_remap_comparison_columns` 提取到 shared 模块 |
| 10 | 迁移脚本 | `INSERT INTO SELECT` 从 `cattle_argentina.db` 拆历史数据到各国库 |
| 11 | 清理 argentina 库 | 拆分完成后删除原 4 张跨国对比表 |

### 改动量估算

| 层级           | 新增     | 修改    | 删除    | 合计     |
| -------------- | -------- | ------- | ------- | -------- |
| 后端 adapter   | ~300     | ~50     | ~80     | ~430     |
| 后端 collector | ~60      | ~10     | ~8      | ~78      |
| 后端 shared    | ~50      | 0       | 0       | ~50      |
| 迁移脚本       | ~80      | 0       | 0       | ~80      |
| 前端           | ~40      | ~5      | 0       | ~45      |
| **总计**       | **~530** | **~65** | **~88** | **~683** |

---

## 5. 分阶段实施计划

### 阶段 1：International 拆分（低风险，可立即实施）

- 目标：USA / Canada / Australia 6 列从 argentina 库迁出
- 数据源均已验证可达（USDA LMR / StatCan / MLA NLRS），v2 表已有完整数据
- 前端 Argentina tab 改为多国 fetcher 读 USA+Canada+Australia 库
- 预计改动量：~350 行

### 阶段 2：Mercosur Argentina 列保留

- 目标：Argentina 列留在 `cattle_argentina.db`，对接 MAGyP 主工作簿
- 数据源已存在且活跃（主工作簿 HTTP 200）
- 前端无需额外改动（Argentina 列从 argentina 库读，已在阶段 1 的 merge 逻辑中）

### 阶段 3：Mercosur Brasil-SP 迁移（中等风险）

- 目标：Brasil-SP 列迁入 `cattle_brazil.db`
- 数据源：CEPEA（已验证可达）
- 需解决口径阶跃问题（CEPEA 市场价 3.91 vs MAGyP 生产者价 1.96 US$/kg）
- 前端 Brazil tab 可复用此数据

### 阶段 4：Mercosur 缺口列攻克（待定）

- 目标：MT/MS/UY/PY 四列
- 阻塞原因：CEPEA/INAC/ARP 被 Cloudflare 403 / SSL 拦截
- 可选方案：换网络环境 / 引入代理 / Tridge API / 等待网络恢复
- 暂不阻塞前三个阶段

---

## 6. 对现有 v2 表和分支的处理

### `feat/rebuild-arg-prices-alt-src` 分支

**保留并提取**，不废弃。核心资产：

- `scripts/rebuild_arg_mercosur_v2.py` / `rebuild_arg_international_v2.py`：已验证的数据拉取逻辑
- `_extract_argentina_comparison` / `_remap_comparison_columns`：可复用工具函数
- `scripts/probe_mercosur_sources.py`：连通性探针

**建议**：将独立脚本的拉取逻辑提取为正式 adapter 函数，接入各国 collector 调度。

### `_v2` 表

**拆分后删除**。拆分顺序：先迁移数据到各国库 → 验证完整 → 删除 argentina 库中的 `_v2` 和原冻结表。

### 原冻结表

**建议拆分**。132 行历史数据迁移到各国库后，可在各自国家的 tab 中展示。迁移脚本：`INSERT INTO cattle_brazil.db... SELECT ... FROM cattle_argentina.db...`。

---

## 7. 风险与权衡

| 风险 | 严重度 | 缓解措施 |
| --- | --- | --- |
| 前端多次 fetch 增加延迟 | 🟢 低 | `Promise.all` 并行请求；6 次 fetch 约 200-500ms |
| 列名契约不一致导致图表静默变空 | 🟠 中 | merge 后验证 key 是否匹配 labelMap；迁移脚本保证列名逐字一致 |
| Mercosur 缺口列（UY/PY/MT/MS）前端显示空白 | 🟡 中 | 缺口列留 NULL，C5 图表自动跳过（`buildPriceSeries` 过滤 undefined） |
| Brasil-SP 口径阶跃（1.96→3.91） | 🟠 中 | 前端标注口径变更；或保留原冻结值、等找到生产者价替代源后再替换 |
| 迁移脚本 TEXT→REAL 类型转换 | 🟢 低 | `CAST(value AS REAL)`，NULL 值保留 |

---

## ✅ 行动清单

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 实施阶段 1：International 拆分（USA/Canada/Australia adapter 扩展 + collector 注册 + 前端 merge） | 实施 worker | P0 | 下次迭代 |
| 2 | 实施阶段 2：Argentina 列保留（移除 argentina adapter 中对比表条目） | 实施 worker | P0 | 同阶段 1 |
| 3 | 前端 `argentina-data.ts` 多国 fetcher + merge 改造 | 实施 worker | P0 | 同阶段 1 |
| 4 | 实施阶段 3：Brasil-SP 迁移到 `cattle_brazil.db`（含口径标注） | 实施 worker | P1 | 待拍板口径方案 |
| 5 | 一次性迁移脚本：从 argentina 库拆历史数据到各国库 | 实施 worker | P1 | 阶段 1-3 完成后 |
| 6 | 攻克 Mercosur 缺口列（UY/PY/MT/MS）— 网络/代理/Tridge API 调研 | Rex | P2 | 持续 |

---

## ⚠️ 待完善 / 已知局限

- **Mercosur 缺口列**：UY/PY/MT/MS 四列当前网络环境不可达，暂无替代源，拆分后这些列在前端显示为空白
- **Brasil-SP 口径**：CEPEA 市场价与 MAGyP 生产者价差异 +100%，需标注口径变更或等替代源
- **Australia(2) 列**：原表含义不明，MLA 无可比第二指标，拆分后该列留 NULL
- **原冻结表 TEXT 类型**：历史数据为 TEXT，迁移到新表需 CAST 为 REAL
- **`feat/rebuild-arg-prices-alt-src` 分支未推送**：代码仅在本地，需在实施前 push

---

## 📚 数据来源 & 成员产出索引

- Archi（架构师）原始产出：跨库引用架构评估报告（方案对比、数据归属矩阵、推荐方案 A）
- Cody（代码审查师）原始产出：代码改动路径评估报告（adapter/collector 现状、改动清单、分阶段计划）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
