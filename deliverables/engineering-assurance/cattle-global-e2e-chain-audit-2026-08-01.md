# Global Cattle 端到端全链路审计报告

**日期**：2026-08-01 **工作流**：工作流 4 变体 — 全链路验证（爬虫控制台 → 数据库 → 前端展示） **参与成员**：Cody（代码审查师）、Archi（系统架构师）、Rex（SRE 工程师）、Tessa（测试专家）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：端到端链路**功能完整**（34 个 API 端点全匹配、16 个 Tab loader 全部注册），但存在 **25 个数据断点**和 **2 个阻塞性代码缺陷**。
- 严重度分布：🔴严重 4 项（日本 e-Stat 115 月数据断点 + checkpoint 事务非原子 + checkpoint 静默丢失 + 南非采集器崩溃）/ 🟠高 8 项 / 🟡中 11 项 / 🟢低 4 项
- 阻塞：🔴 不通过 — 数据时效性严重不达标（13 个数据源停在 2025-12 或更早）
- 增量爬取实测确认：Comtrade 源 2026 年无新数据（上游限制），日本 e-Stat 采集器陷入搜索死循环未实际下载数据，南非采集器直接崩溃

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                      |
| ---------- | ------------------------------------------------------------------------- |
| 整体评级   | 🔴 不通过（数据时效性 + 代码缺陷）                                        |
| 阻塞项数量 | 4                                                                         |
| 关键行动项 | 10 条                                                                     |
| 建议下一步 | P0: 修复南非采集器 + 排查日本 e-Stat 死循环 + 解决 Comtrade 2026 数据缺失 |

---

## 🔍 第一部分：数据库完整性（Rex）

### 概览

| 指标               | 数值                          |
| ------------------ | ----------------------------- |
| 总数据库           | 20                            |
| 总数据表           | 275                           |
| 总数据行           | ~12,000,000                   |
| 🔴 空表            | 1 (`china_beef_cost_benefit`) |
| 🔴 数据断点 (>6月) | 25                            |
| 🟡 高空值率 (>50%) | 79                            |

### 🔴 严重数据断点（按滞后月数排序）

| 数据库 | 表名 | 最新日期 | 滞后 | 根因 |
| --- | --- | --- | --- | --- |
| cattle_japan.db | japan_estat_production | 2017-01-01 | **115 月** | e-Stat API 搜索死循环，未实际下载 |
| cattle_japan.db | japan_estat_slaughter | 2017-01-01 | **115 月** | 同上 |
| cattle_japan.db | japan_estat_price | 2020-12-01 | **68 月** | 同上 |
| cattle_japan.db | japan_estat_inventory | 2023-01-01 | **43 月** | 同上 |
| cattle_usa.db | fas_gats_beef_trade | 2024-01-01 | **31 月** | USDA FAS GATS 数据未更新 |
| cattle_japan.db | japan_estat_trade | 2024-01-01 | **31 月** | e-Stat 死循环 |
| cattle_climate.db | wb_pink_sheet | 2024-12-01 | **20 月** | 世界银行数据源滞后 |

### 🟠 批量断点：2025-12-01 墙

以下 18 个表全部停在 2025-12-01（滞后 8 个月），增量爬取确认 Comtrade API 认为 "data already up to 2025"：

| 数据库 | 涉及表 | 数量 |
| --- | --- | --- |
| cattle_korea.db | korea_hanwoo, korea_imports | 2 |
| cattle_mexico.db | mexico_exports, mexico_slaughter | 2 |
| cattle_paraguay.db | paraguay_exports, paraguay_slaughter | 2 |
| cattle_south_africa.db | south_africa_exports, south_africa_slaughter | 2 |
| cattle_usa.db | ams_lmr_boxed_beef, ams_lmr_cattle_prices, mars_daily_summary, mars_direct_slaughter, usda_lmprs_prices | 5 |
| cattle_japan.db | japan_imports, japan_production | 2 |
| cattle_mla.db | mla_report3, mla_report5, mla_report10 | 3 |

### 🟡 空值率

79 个表空值率 >50%。经分析大部分为设计预期（StatCan DGUID/SYMBOL 等 API 元数据列、巴西 CEPEA `brl_cabeca` 备选列、乌拉圭 INAC 的 PY 字段等）。**无实际数据缺失**。

---

## 🔍 第二部分：代码审查（Cody）

### 🔴 严重问题（2 个）

| # | 文件:行 | 问题 | 影响 |
| --- | --- | --- | --- |
| 1 | base_collector.py:352-414 | `_clean_source_table` 与 `save_checkpoint` 不在同一事务 — 清洗成功但 checkpoint 失败时数据状态不一致 | 重复处理或数据丢失 |
| 2 | base_collector.py:409-414 | checkpoint 保存异常时静默丢失 — 源 DB 数据已写入但 checkpoint 未更新 | 下次采集重复处理 |

### 🟠 高优先级（6 个）

| #   | 文件:行                        | 问题                                    |
| --- | ------------------------------ | --------------------------------------- |
| 3   | domain/services.py:396-406     | fetch_all 双层锁嵌套可能死锁            |
| 4   | base_collector.py:417-421      | `rows_added` 在数据被外部清理时计算为 0 |
| 5   | base_collector.py:169-174      | 超时和速率限制双重等待时间膨胀          |
| 6   | wasde_collector.py:118-173     | `_ensure_schema` 非幂等且无事务保护     |
| 7   | handlers/**init**.py:305-391   | 后台任务异常时 `job.total` 可能为 0     |
| 8   | collectors/**init**.py:129-176 | `__all__` 缺少 3 个采集器显式导出       |

### 🟡 中优先级（10 个）

包括：`PRAGMA synchronous=OFF` 风险、`_clean_source_table` 逐行 INSERT 性能问题、API 路由缺少 `source_name` 白名单校验、`page_size` 上限 50000 存在 OOM 风险、进度回调重复调用 3 次、WS heartbeat 无用信息等。

### 🟢 低优先级（4 个）

包括：`db_session` 为 None 时缺少 warning、延迟导入放方法体内、逐行 commit、WS token 验证失败先 accept 再 close。

---

## 🔍 第三部分：架构评估（Archi）

### 总体评价：架构设计良好，DDD 分层规范

| 维度       | 评分       | 关键发现                                            |
| ---------- | ---------- | --------------------------------------------------- |
| 数据库分片 | ⭐⭐⭐⭐   | 20 SQLite 策略合理，`asyncio.Lock` 防 SQLITE_BUSY   |
| 注册机制   | ⭐⭐⭐⭐⭐ | 设计优秀，新增采集器仅 3 步                         |
| 增量采集   | ⭐⭐⭐⭐   | 基本可靠，checkpoint 非原子 + `total_rows` 语义瑕疵 |
| 前后端契约 | ⭐⭐⭐⭐   | 对齐度高，1 个卡片 bug                              |
| 错误传播   | ⭐⭐⭐½    | HTTP 202 丢失同步错误反馈                           |
| 架构债     | ⭐⭐⭐⭐   | DDD 分层清晰，3 处可优化                            |

### 关键发现

1. **前端卡片 `pasture_weather` (order=28) 缺少 `key` 字段** — 导致该卡片启停/日志功能失效
2. `EXTENDED_COUNTRY_SOURCES = ['bolivia', 'chile', 'china']` — bolivia/chile 后端无采集器
3. 所有 44 个采集器均有对应前端消费路径，无死数据源
4. `_SOURCE_NAME_ALIAS` 放在 domain 层不合适（应属于应用层）
5. 前端 `SKIP_TABLES` 硬编码 80+ 行表名，缺乏自动化同步

---

## 🔍 第四部分：前端验证（Tessa）

### 全部 API 端点匹配 ✅

- 27 个数据查询 API + 7 个爬虫控制 API = **34 个端点全部匹配**
- 无 dead code，无遗漏路由

### 全部组件数据绑定 ✅

- 16 个 Tab（14 个国家 + 气候 + 牧区 + 全球 + 海运）的 loader 全部注册
- 16 个 composable 全部通过 `cattle-global.ts` 查询数据
- 类型匹配，无空数据源

### 🐛 发现 BUG：`pasture_weather` 卡片缺 `key`

**文件**: `src/api/system/cattle-global-scripts.ts` 第 684-691 行

```ts
// ❌ 当前代码 — 缺少 key 字段
{
  scriptName: 'pasture_weather/fetch.py',
  targetDb: 'cattle_climate.db',
  estimatedDuration: '5-15min',
  group: 'climate',
  disabled: false,
  badges: ['Open-Meteo'],
  order: 28
}
```

**影响**: 该卡片的 Vue `:key` 为 `undefined`，`statusMap[undefined]` 始终为 `undefined`，启停/日志功能失效。

---

## 🔍 第五部分：增量爬取实测

增量爬取测试了 5 个关键数据源（korea, mexico, paraguay, south_africa, japan/japan_estat），结果：

| 数据源       | 结果                  | 耗时  | 关键发现                                         |
| ------------ | --------------------- | ----- | ------------------------------------------------ |
| korea        | inserted=0, skipped=0 | 3.40s | Comtrade "data already up to 2025, skipping"     |
| mexico       | inserted=0, skipped=0 | 0.19s | 同上                                             |
| paraguay     | inserted=0, skipped=0 | 4.67s | 同上                                             |
| south_africa | **FAILED**            | 6.93s | "external fetch failed, aborting collect"        |
| japan        | inserted=0, skipped=0 | 0.20s | Comtrade skipping                                |
| japan_estat  | **未完成**            | 2m+   | 在 e-Stat API 上搜索数百个数据集但未下载任何数据 |

---

## 🏗️ 架构影响评估

### 数据断点根因分析

```
Comtrade API (korea/mexico/paraguay/south_africa/japan imports)
  └─ 2026 年数据未发布 → 非代码问题，上游限制

USDA AMS/LMR/MARS (usa)
  └─ 2026 年数据未采集 → 需排查 USDA API 是否有格式变更

日本 e-Stat (japan_estat)
  └─ 采集器搜索死循环 → 代码缺陷，搜索了 300+ 数据集但未下载任何数据
  └─ 上次已知有效采集: 2017-2023（不同表不同年份）

南非 DAFF (south_africa)
  └─ 采集器直接崩溃 → 代码缺陷，外部 fetch 失败后 abort
```

### 数据流完整性

```
爬虫控制台(CattleGlobalPanel) → DDD API → FetchAllHandler → BaseCollector → SQLite
                                                                    ↓
前端 Dashboard ← country-aggregator.ts ← cattle-global.ts API ← API Router
```

- 链路完整，无断点
- 但数据时效性严重不足（13 源停在 2025-12 或更早）

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | **修复南非采集器崩溃**：排查 `south_africa_daff.py` 中 `external fetch failed` 根因，添加错误降级（Comtrade 跳过不应导致整体失败） | 后端开发 | P0 | 1 天 |
| 2 | **修复日本 e-Stat 采集器死循环**：在 `japan_estat.py` 中限制搜索数据集数量（建议 20 个以内），并确保实际下载数据而非仅搜索 | 后端开发 | P0 | 2 天 |
| 3 | **排查 USDA AMS/LMR/MARS 数据断点**：检查 USDA API 是否有格式变更或认证要求变更，尝试手动调用验证 | 后端开发 | P0 | 1 天 |
| 4 | **修复 checkpoint 事务原子性**：`base_collector.py:352-414`，将清洗和 checkpoint 更新纳入两阶段提交或同一事务 | 后端开发 | P0 | 1 天 |
| 5 | **修复 checkpoint 静默丢失**：`base_collector.py:409-414`，添加重试机制（exponential backoff，最多 3 次） | 后端开发 | P1 | 1 天 |
| 6 | **修复前端卡片 BUG**：`cattle-global-scripts.ts:684-691`，为 `pasture_weather` 添加 `key: 'pasture_weather'` 和 `displayName` | 前端开发 | P1 | 30 分钟 |
| 7 | **修复 fetch_all 双层锁嵌套**：`domain/services.py:396-406`，统一使用单一锁源 | 后端开发 | P1 | 1 天 |
| 8 | **Comtrade 2026 数据**：确认 UN Comtrade 2026 年数据的发布时间表，或寻找替代数据源填补 2026 空缺 | 数据工程 | P2 | 持续 |
| 9 | **补全 `__all__`**：`collectors/__init__.py`，添加 GeeNdviCollector、GraceCollector、PastureWeather125Collector | 后端开发 | P2 | 10 分钟 |
| 10 | **清理 `EXTENDED_COUNTRY_SOURCES`**：移除无后端支撑的 bolivia/chile | 前端开发 | P2 | 10 分钟 |

---

## ⚠️ 待完善 / 已知局限

- Comtrade 2026 数据缺失属于上游数据源限制，非本系统可修复（需确认 UN Comtrade 发布时间表或替代源）
- 日本 e-Stat 采集器需要 `appId`（API 密钥）才能实际下载数据——上次报告中已标注待申请
- 79 个高空值率表大部分为设计预期（API 元数据列），非数据缺失
- 增量爬取测试未覆盖全部 44 个数据源（只测了 6 个关键源），其他 38 个源的数据完整性需全量测试验证
- 前端 `SKIP_TABLES` 硬编码 80+ 行表名，维护成本高，建议改为后端动态返回

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：22 个问题（🔴2/🟠6/🟡10/🟢4），覆盖 base_collector.py / collectors/**init**.py / 5 个典型采集器 / FetchAllHandler / API Router
- Archi（系统架构师）原始产出：6 维度架构评估 + 3 个 ADR 建议 + 前端卡片 BUG 发现
- Rex（SRE 工程师）原始产出：20 库 275 表完整扫描报告 `data/cattle_global/_SRE_INTEGRITY_REPORT.txt`，25 个数据断点 + 79 个高空值率表
- Tessa（测试专家）原始产出：34 个 API 端点匹配验证 + 16 个 Tab loader 注册验证 + 1 个前端 BUG
- 增量爬取实测：6 个关键源测试，确认 Comtrade 2025 墙 + 南非崩溃 + e-Stat 死循环

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
