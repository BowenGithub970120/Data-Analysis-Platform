# Global Cattle 数据源与数据库审计报告

**日期**：2026-08-01 **工作流**：工作流 5（技术债评估）+ 工作流 1（代码审查） **参与成员**：Cody（代码审查师）、Archi（系统架构师）、Tessa（测试专家）

---

## 📌 TL;DR（执行摘要）

- 整体结论：Global Cattle 数据库架构基本合理，但存在 **4 个废弃/重复数据库文件** 和 **nass_crop_progress 跨库重复写入** 的严重问题。测试覆盖率仅 25-30%，去重逻辑测试严重不足。
- 严重度分布：🔴严重 3 项 / 🟠高 5 项 / 🟡中 3 项 / 🟢低 1 项
- 阻塞：nass_pasture_crop 的 DB 归属配置与代码注释矛盾，需立即决策。4 个废弃 DB 文件需清理。
- 非阻塞：测试补充、架构拆分、PostgreSQL 迁移可排期推进。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                        |
| ---------- | ----------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过                                               |
| 阻塞项数量 | 3（nass 配置矛盾 + 2 个废弃 DB 需清理）                     |
| 关键行动项 | 12 条                                                       |
| 建议下一步 | 立即决策 nass 归属 → 清理 4 个废弃 DB → 修复注释 → 补充测试 |

---

## 🔍 数据库全景：19 个 DB × 44 个 Collector 完整映射

### 第一层：国家级独立数据库（14 个，data/cattle_global/）

| DB 文件 | 大小 | Collector 数 | 对应 Collector |
| --- | --- | --- | --- |
| cattle_argentina.db | 63 MB | 1 | argentina |
| cattle_brazil.db | 38 MB | 1 | brazil |
| cattle_australia.db | 10 MB | 1 | australia |
| cattle_canada.db | 11 MB | 1 | canada |
| cattle_new_zealand.db | 6 MB | 1 | new_zealand |
| cattle_uruguay.db | 9 MB | 1 | uruguay |
| cattle_mexico.db | 0.05 MB | 1 | mexico |
| cattle_paraguay.db | 0.05 MB | 1 | paraguay |
| cattle_korea.db | 0.05 MB | 1 | korea |
| cattle_south_africa.db | 0.05 MB | 1 | south_africa |
| cattle_uk.db | 19 MB | 1 | uk |
| cattle_usa.db | 178 MB | 12 | usa + mars + ams_lmr + cftc_cot + nass_pasture_crop + nass_pasture_condition + cold_storage + ers_feed_grains + ers_livestock_outlook + nass_cattle_inventory + us_drought + fas_gats |
| cattle_europe.db | 235 MB | 2 | europe + agridata |
| cattle_japan.db | 7 MB | 2 | japan + japan_estat |

### 第二层：主题数据库（4 个，data/cattle_global/）

| DB 文件 | 大小 | Collector 数 | 对应 Collector |
| --- | --- | --- | --- |
| cattle_climate.db | 46 MB | 11 | climate + grain_futures + pasture_weather + pasture_pdsi + pasture_spei + pasture_ndvi + wasde + gee_ndvi + grace + pasture_weather_125 + wb_pink_sheet |
| cattle_comtrade.db | 4 MB | 1 | comtrade |
| cattle_fao.db | 565 MB | 1 | fao |
| cattle_mla.db | 848 MB | 1 | mla |

### 第三层：全局聚合数据库（1 个）

| DB 文件          | 大小   | Collector 数 | 对应 Collector |
| ---------------- | ------ | ------------ | -------------- |
| cattle_global.db | 0.2 MB | 2            | oecd + imf_weo |

### 第四层：独立应用数据库（3 个，data/app/）

| DB 文件                 | 大小   | 用途                                |
| ----------------------- | ------ | ----------------------------------- |
| global_psd.db           | 0.9 MB | USDA FAS PS&D 供需平衡表（fas_psd） |
| shipping_freight.db     | 17 MB  | 海运运价模块                        |
| overseas_live_cattle.db | 0.8 MB | CME/CEPEA 活牛价格                  |

### 冗余/废弃数据库

| DB 文件 | 大小 | 状态 |
| --- | --- | --- |
| backend/database/cattle_japan.db | 6.6 MB | ⛔ 废弃：旧拷贝，缺少 japan_imports 和 japan_production 表 |
| backend/database/cattle_europe.db | 18 MB | ⛔ 废弃：旧拷贝，只有 10 张表（活跃版本有 20 张） |
| data/app/cattle_fao.db | 0 字节 | ⛔ 废弃：空文件，无代码引用 |
| data/app/cattle_global.db | 48 KB | ⛔ 废弃：imf_weo 为空（数据已迁移到 data/cattle_global/ 版本） |

---

## 🔴 严重问题（P0 — 必须立即修复）

### 1. nass_pasture_crop 的 DB_PATHS 映射与代码注释三方矛盾（Cody + Archi）

| 位置 | 内容 |
| --- | --- |
| `config.py:436` | `"nass_pasture_crop": self.DB_PATH_USA` → **cattle_usa.db** |
| `nass_pasture_crop_collector.py:4-5` | 注释写 "写入 **cattle_climate.db**" |
| `nass_pasture_crop_adapter.py:11` | 注释写 "输出表：**cattle_climate.db** / nass_crop_progress" |

**实际后果：** `nass_crop_progress` 表同时在两个数据库中存在：

- `cattle_usa.db.nass_crop_progress`：51,535 行（当前活跃写入目标）
- `cattle_climate.db.nass_crop_progress`：51,215 行（历史残留）

交集 51,215 行，usa 版多 320 行增量数据。`nass_pasture_condition` 同理：cattle_usa.db 有 4,180 行（活跃），cattle_climate.db 有 86,285 行（历史残留，结构不同）。

**决策建议（来自 Archi 的 ADR-003）：** 将 nass_pasture_crop 和 nass_pasture_condition 迁移到 `cattle_climate.db`。理由：

- 作物进度和牧草状况数据本质上是气候/环境相关指标
- 与 climate + pasture\_\* + grace + gee_ndvi 等数据源属于同一分析域
- 迁移后 cattle_usa.db 从 12 个 Collector 降至 10 个，cattle_climate.db 从 11 个升至 13 个，负载更均衡

### 2. nass_pasture_condition 跨库结构不一致（Cody）

`cattle_usa.db`（活跃，4,180 行）：8 列 — `state_code, state_name, week_ending, condition_class, condition_pct, year, data_type, inserted_at`

`cattle_climate.db`（历史残留，86,285 行）：7 列 — `id, state_code, state_name, year, week_ending, condition_class, value`

两表 schema 不同，说明经历了 adapter 重构但旧数据未清理。cattle_climate.db 中的 86,285 行是更早版本的 adapter 产物。

### 3. 去重逻辑几乎无测试覆盖（Tessa）

5 个去重点（agridata/argentina/australia/mars/shipping_freight）中，仅 `mars_adapter` 有 1 个去重测试（`test_skips_duplicate_on_unique_constraint`）。覆盖率：**20%**。

最完善的去重实现（agridata_adapter.\_upsert_rows：动态发现 UNIQUE 约束 → `INSERT ... ON CONFLICT DO UPDATE`）完全无测试保护。

---

## 🟠 高优先级问题（P1）

### 4. 4 个废弃数据库文件需清理（Cody + Archi）

| 文件                              | 大小   | 可释放 |
| --------------------------------- | ------ | ------ |
| backend/database/cattle_europe.db | 18 MB  | ✅     |
| backend/database/cattle_japan.db  | 6.6 MB | ✅     |
| data/app/cattle_fao.db            | 0 字节 | ✅     |
| data/app/cattle_global.db         | 48 KB  | ✅     |

**总计可释放约 24.6 MB。** 删除前备份到 `data/cattle_global/backups/`。

### 5. cattle_mla.db 820 万行单表性能风险（Archi）

`mla_report6_indicators_by_saleyard` 有 8,266,409 行，已接近 SQLite 性能退化阈值。全表扫描将消耗大量内存。建议监控增长率，规划 PostgreSQL 迁移路线图。

### 6. cattle_usa.db 12 个 Collector 串行瓶颈（Archi）

虽然有 `asyncio.Lock` 按 DB 路径分组保护（设计正确），但同 DB 内完全串行意味着 12 个 Collector 依次执行。usa Collector 的 `_fetch_external`（下载 37 张 USDA 表）如果耗时过长，会阻塞其他 11 个 Collector。

### 7. 整体测试覆盖率仅 25-30%（Tessa）

- 44 个 Collector 中仅 4 个有独立测试（uk/mars/climate/argentina）
- **Brazil collector 无任何测试**（最复杂的 Collector 之一：SECEX + CEPEA + B3）
- fetch-all 全量流程无集成测试
- test_all_core_collectors_in_registry 仅列出 27 个预期值，但实际有 44 个

### 8. OecdCollector 冗余的 `_source_db_path` 覆盖（Cody）

`oecd_collector.py:71-73` 手动覆盖 `_source_db_path`，但基类已通过完全相同逻辑处理。回退值 `DB_PATH_CATTLE_GLOBAL` 可能静默掩盖配置缺失（如果 `oecd` 不在 `DB_PATHS` 中，应报错而非静默回退）。

---

## 🟡 中等问题（P2）

### 9. config.py 注释过时（Cody）

`DB_PATH_CATTLE_GLOBAL` 属性注释写 "Cattle Global 统一数据库（DDD 重构后的主 DB）"，但 DDD 重构已放弃，当前架构是 sqlite3 直连源 DB。

### 10. nass_pasture_crop_adapter.py 职责混杂（Cody）

两个不同表、不同 Collector（`nass_pasture_crop` vs `nass_pasture_condition`）的采集逻辑共用一个 adapter 文件，降低了可维护性。

### 11. 缺少数据库监控（Archi）

无 DB 文件大小增长告警、无 SQLite 锁等待时间监控、无 Collector 执行耗时分布统计（P50/P95/P99）。

---

## 🟢 低优先级问题

### 12. DB_PATH_CATTLE_GLOBAL 命名歧义（Cody）

`DB_PATH_CATTLE_GLOBAL` 返回 `data/cattle_global/cattle_global.db`，容易与 `data/app/cattle_global.db` 混淆。建议重命名为 `DB_PATH_GLOBAL_MACRO`。

---

## 🏗️ 架构评估（来自 Archi）

### 并发控制机制（值得肯定）

`domain/services.py` 实现了按 `_source_db_path` 分组的 `asyncio.Lock`：

- 同 DB 内串行，不同 DB 间并行
- 配合所有 Adapter 的 `PRAGMA journal_mode=WAL`，读操作不阻塞写操作
- 无需引入 Redis 等外部锁服务

### ADR 汇总

| ADR | 标题 | 状态 |
| --- | --- | --- |
| ADR-001 | Collector → DB 映射决策依据（隐式规则） | 待文档化 |
| ADR-002 | 按 DB 路径分组的 asyncio.Lock 并发控制 | Accepted |
| ADR-003 | nass_pasture_crop/nass_pasture_condition 归属争议 | Proposed → 建议归入 cattle_climate.db |
| ADR-004 | backend/database/ 旧拷贝清理 | Proposed |

### 扩展性路线图

| 阶段    | 数据库           | 当前大小 | 触发条件        | 方案              |
| ------- | ---------------- | -------- | --------------- | ----------------- |
| Phase 1 | cattle_mla.db    | 848 MB   | 820 万行单表    | 迁移到 PostgreSQL |
| Phase 2 | cattle_fao.db    | 565 MB   | 年增长 > 100 MB | 迁移到 PostgreSQL |
| Phase 3 | cattle_europe.db | 235 MB   | 年增长 > 50 MB  | 迁移到 PostgreSQL |

---

## 🧪 测试覆盖评估（来自 Tessa）

### 覆盖概览

| 维度                            | 估算覆盖率  | 评级 |
| ------------------------------- | ----------- | ---- |
| Collector 实例化/注册           | ~95%        | 🟢   |
| Collector.\_fetch_external 逻辑 | ~15% (4/44) | 🔴   |
| Adapter 纯函数                  | ~25%        | 🟡   |
| 去重/数据完整性                 | ~5% (1/5)   | 🔴   |
| HTTP 错误处理                   | ~60%        | 🟡   |
| 领域实体                        | ~80%        | 🟢   |
| E2E 链路                        | ~5%         | 🔴   |
| **整体行覆盖**                  | **~25-30%** | 🔴   |

### 关键缺口

| 优先级 | 缺口 | 影响 |
| --- | --- | --- |
| P0 | Brazil collector 无任何测试 | 最复杂的 Collector，仅依赖 Registry 遍历的浅层断言 |
| P0 | 去重逻辑几乎无覆盖 | agridata/argentina/australia 去重代码无测试保护 |
| P0 | fetch-all 全量流程无集成测试 | 无法验证 44 个 Collector 并发采集的正确性 |
| P1 | USA/FAO/Comtrade 等高频 Collector 无独立测试 | 核心数据源缺少单元测试 |
| P2 | wci shipping collector 无独立 \_fetch_external 测试 |  |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 详情 |
| --- | --- | --- | --- | --- |
| 1 | **决策 nass 归属**：确认 nass_pasture_crop/nass_pasture_condition 写入 cattle_usa.db 还是 cattle_climate.db | Scarcity | P0 | 参考 Archi ADR-003，建议归入 cattle_climate.db |
| 2 | **清理重复数据**：根据决策结果，清理另一个 DB 中的残留 nass 表 | 开发者 | P0 | DROP TABLE 前先备份 |
| 3 | **删除 4 个废弃 DB**：backend/database/cattle_europe.db、cattle_japan.db、data/app/cattle_fao.db、cattle_global.db | 开发者 | P0 | 删除前备份到 data/cattle_global/backups/ |
| 4 | **修复三方注释**：更新 nass_pasture_crop_adapter.py、nass_pasture_crop_collector.py 的注释与 config.py 一致 | 开发者 | P0 | 根据决策结果统一 |
| 5 | **移除 OecdCollector 冗余覆盖**：简化 oecd_collector.py:71-73 的 \_source_db_path | 开发者 | P1 | 直接使用基类实现 |
| 6 | **为 BrazilCollector 添加单元测试**：mock fetch_brazil_secex/cepea/b3_futures | 开发者 | P1 | 当前无任何测试覆盖 |
| 7 | **为 agridata/argentina/australia 添加去重测试** | 开发者 | P1 | 5 个去重点仅 1 个有测试 |
| 8 | **为 Top 10 Collector 添加 \_fetch_external mock 测试** | 开发者 | P2 | usa/comtrade/fao/australia/canada/europe/nz/uruguay/mla/argentina |
| 9 | **添加 fetch-all 并发集成测试** | 开发者 | P2 | mock 所有 adapter |
| 10 | **添加数据库监控**：文件大小告警、锁等待时间、Collector 耗时 | SRE | P2 | >500MB 预警，>1GB 告警 |
| 11 | **修复 test_all_core_collectors_in_registry**：expected set 从 27 更新到 44 | 开发者 | P2 |  |
| 12 | **规划 PostgreSQL 迁移路线图**：cattle_mla.db（848MB）→ PostgreSQL | Archi | P3 | 820 万行单表已接近 SQLite 性能退化阈值 |

---

## ⚠️ 待完善 / 已知局限

- 本次审计基于静态代码分析和数据库结构对比，未执行实际数据采集验证
- 未检查各 Collector 的 `_fetch_external` 实现是否正确使用了 `INSERT OR IGNORE` / `ON CONFLICT` 等去重语义（仅审计了 adapter 层的去重逻辑）
- 未测试 WAL 模式下的并发写入性能（仅在代码层面确认了 asyncio.Lock 分组机制）
- cattle_climate.db 中的 `nass_pasture_condition` 表（86,285 行）与 cattle_usa.db 版本 schema 不同，两表数据可能不完全可合并

---

## 📚 数据来源 & 成员产出索引

- **Cody（代码审查师）原始产出**：完整代码审查报告，识别 3 严重 + 5 高 + 3 中 + 1 低问题
- **Archi（架构师）原始产出**：4 份 ADR + 数据库分层评估 + SQLite 并发风险分析 + PostgreSQL 迁移路线图
- **Tessa（测试专家）原始产出**：44 个 Collector 测试覆盖矩阵 + 去重逻辑测试评估 + 整体覆盖率估算（25-30%）
- **主理人补充验证**：19 个 DB 文件表结构对比（Python sqlite3 脚本）、DB_PATHS 映射验证、nass 跨库数据行数对比、废弃文件代码引用搜索

---

> 本报告由工程保障团队 AI 协作生成，关键决策（特别是 nass 归属和废弃 DB 删除）请由人类工程负责人复核。
