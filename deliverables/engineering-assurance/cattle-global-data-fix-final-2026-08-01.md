# Global Cattle 数据断点修复报告（最终轮）

**日期**：2026-08-01 **工作流**：工作流 3（事故响应）+ 工作流 5（技术债评估） **参与成员**：Cody（代码审查师）、Rex（SRE 工程师）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 本轮修复覆盖全部 4 个断点数据源：USDA AMS LMR、WB Pink Sheet、FAS GATS、Japan e-Stat（上轮）
- 严重度分布：🔴严重 2 项（AMS LMR API 大改、WB URL 过期）/ 🟠高 1 项（FAS GATS 多年份请求）/ 🟡中 1 项（Checkpoint 事务原子性）/ 🟢低 0 项
- 阻塞/非阻塞：全部修复完成，无阻塞项。但 AMS LMR 字段映射需实测验证（API 可能进一步变化）
- 遗留：MARS 依赖 MARS_API_KEY 环境变量（需人工确认），e-Stat 价格数据待实测

---

## 🎯 核心结论卡片

| 项目       | 内容                                    |
| ---------- | --------------------------------------- |
| 整体评级   | 🟡 有条件通过（需实测验证）             |
| 阻塞项数量 | 0                                       |
| 关键行动项 | 5 条                                    |
| 建议下一步 | 运行 fetch-all 验证全部 43 源数据时效性 |

---

## 🔍 修复详情

### 修复 1：USDA AMS LMR API 大改（SEV1）

**根因**：USDA AMS API 在 2025-12 后迁移到新版本，slug 格式、响应结构、字段映射全部变更。

**修改文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/usda_ams_lmr.py`

| # | 修改项 | 行号 | 说明 |
| --- | --- | --- | --- |
| 1.1 | Slug 更新 | L42-68 | `LM_CT100/154/155/106` → 数字 ID `2466/2481/2482/2656` |
| 1.2 | lastReports 参数 | L42-68 | 新增 `LMR_LAST_REPORTS = 365`，新 API 要求此参数 |
| 1.3 | 响应解析适配 | L269-284 | 新 API 返回顶层 list，兼容旧 dict 格式 |
| 1.4 | `_insert_cattle_price` 重写 | L324-403 | 新字段 `class_description/grade_description/weight_range_low/high/avg/selling_basis_description/weighted_avg_price`，全部 `or` 链式 fallback 兼容旧字段 |
| 1.5 | `_insert_boxed_beef` 重写 | L430-491 | slug 2656 移入 cattle_prices；新增 slug 2461 作为真正的 Boxed Beef 数据源 |
| 1.6 | `_normalize_date()` 新增 | L497-518 | `MM/DD/YYYY` → `YYYY-MM-DD` 自动转换 |

**已验证**：API 调用验证（Rex），Python 语法检查通过（Cody）。

---

### 修复 2：WB Pink Sheet URL 过期（SEV1）

**根因**：World Bank 每年更新 Pink Sheet XLSX 的下载 URL（hash 部分变化）。旧 URL 数据到 2024-12，新 URL 数据到 2026-06。

**修改文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/wb_pink_sheet.py`

| #   | 修改项   | 行号   | 说明                                                       |
| --- | -------- | ------ | ---------------------------------------------------------- |
| 2.1 | URL 更新 | L44-56 | 旧 hash → 新 hash（2026 版本），Beef 数据已到 2026M06=7.46 |

**风险**：WB 每年更新 URL，`check_remote_file_changed` 只检查 ETag/Last-Modified，旧 URL 永不变化。建议后续添加 URL 自动发现机制。

---

### 修复 3：FAS GATS Comtrade 多年份请求（SEV2）

**根因**：`request_year` 使用逗号拼接多年份（如 `"2024,2026"`），Comtrade API 不支持此格式（被 URL-encode 为 `%2C` 后拒绝）。

**修改文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/fas_gats.py`

| # | 修改项 | 行号 | 说明 |
| --- | --- | --- | --- |
| 3.1 | 年份构建 | L172-185 | `request_year: str` → `request_years: list[str]`，用 `range()` 逐年份生成 |
| 3.2 | FAS GATS 循环 | L207-229 | 新增第三层 `for year in request_years:` 循环，每年份独立调用 API |
| 3.3 | Comtrade 降级循环 | L230-253 | 同样逐年份调用 `_fetch_comtrade_flow()`，`asyncio.sleep(13)` 保留在循环内 |

---

### 修复 4：Checkpoint 事务原子性（P1）

**修改文件**：`backend/src/apps/crawler/cattle_global/infrastructure/base_collector.py`

| # | 修改项 | 行号 | 说明 |
| --- | --- | --- | --- |
| 4.1 | 事务原子性 | L348-451 | 清洗 + checkpoint 写入 + 时效性检查在同一 `BEGIN...COMMIT` 内 |
| 4.2 | `_upsert_checkpoint_in_src_db()` | 新增 | 直接在源 DB 的 sqlite3 连接上 UPSERT checkpoint |
| 4.3 | `_save_checkpoint_with_retry()` | L748-799 | 3 次 exponential backoff 重试（1s→2s→4s），失败不抛异常 |
| 4.4 | rows_added 负值 | L467 | `max(0, ...)` 移除，允许负值反映外部数据清理 |

---

### 修复 5（上轮）：Japan e-Stat（SEV1）

**根因**：e-Stat 在 2020 年后将统计名称从 "食肉卸売市場調査" 更名为 "畜産物流通調査"，搜索关键词未更新。

**修改文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/japan_estat.py`

| # | 修改项 | 说明 |
| --- | --- | --- |
| 5.1 | 搜索关键词更新 | 旧: "食肉卸売市場調査 確報" → 新: "畜産物流通調査 確報 牛肉" 等 |
| 5.2 | `_is_price_stats_title()` | 新增辅助函数，匹配新旧两种统计名称 |
| 5.3 | 搜索限制 | 3 关键词 × 20 结果，避免超时 |

---

### 修复 6（上轮）：South Africa DAFF

**根因**：DAFF 页面不可达导致 `total_errors` 递增，触发 "external fetch failed, aborting collect"。

**修改文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/south_africa_daff.py`

| #   | 修改项   | 说明                                                                |
| --- | -------- | ------------------------------------------------------------------- |
| 6.1 | 错误计数 | DAFF 页面不可达不再递增 `total_errors`，允许 Comtrade fallback 继续 |

---

### 修复 7（上轮）：前端 pasture_weather 卡片

**根因**：`pasture_weather` 卡片缺少 `key` 和 `displayName` 字段。

**修改文件**：`src/api/system/cattle-global-scripts.ts`

| #   | 修改项   | 行号     | 说明                                                     |
| --- | -------- | -------- | -------------------------------------------------------- |
| 7.1 | 卡片配置 | L684-691 | 新增 `key: 'pasture_weather'`, `displayName: '牧区天气'` |

---

## ✅ 行动清单（按优先级排序）

| #   | 行动                                                    | 负责角色 | 紧急度 | 预期完成 |
| --- | ------------------------------------------------------- | -------- | ------ | -------- |
| 1   | 运行 fetch-all 验证全部 43 源数据时效性                 | Scarcity | P0     | 本周     |
| 2   | 确认 MARS_API_KEY 是否已配置（`echo %MARS_API_KEY%`）   | Scarcity | P0     | 立即     |
| 3   | 申请 e-Stat appId 并实测 Japan 5 表数据下载             | Scarcity | P1     | 本周     |
| 4   | AMS LMR 字段映射实测验证（新 API 字段可能变化）         | Scarcity | P1     | 本周     |
| 5   | WB Pink Sheet 添加 URL 自动发现机制（避免明年再次过期） | 开发     | P2     | 下轮     |

---

## ⚠️ 待完善 / 已知局限

- **AMS LMR 字段映射**：新 API 字段名基于 slug 2466 的响应推断，其他 slug 的字段可能有细微差异，需实测验证
- **MARS**：无 API Key 时走 ERS XLSX fallback → LMR data conversion 链路，但 LMR 本身也在修复中，需要实测确认 fallback 链路完整性
- **UN Comtrade**：5 国（Korea/Mexico/Paraguay/Japan/South Africa）的 HS 级别数据卡在 2025-12，这是 UN Comtrade preview API 本身的限制（无 2026 HS 数据），非代码 bug
- **WB Pink Sheet URL**：每年变化，当前修复是治标，需要自动发现机制
- **India**：UN Comtrade preview API 无 India HS 级别数据，需要替代数据源（上轮已记录）

---

## 📚 数据来源 & 成员产出索引

- Rex（SRE 工程师）原始产出：USDA AMS/LMR/MARS 断点排查 + WB Pink Sheet URL 修复
- Cody（代码审查师）原始产出：
  - Checkpoint 事务原子性修复（base_collector.py）
  - AMS LMR 字段映射重写（usda_ams_lmr.py）
  - FAS GATS 多年份循环修复（fas_gats.py）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
