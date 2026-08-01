# 数据源修复 Round 2：Comtrade 验证 + Japan e-Stat 全链路实现

**日期**：2026-07-30 **工作流**：数据源修复（事故响应 + 系统设计混合） **参与成员**：sre-verify（验证）、estat-builder（架构实现）

---

## 📌 TL;DR（执行摘要）

- **Comtrade 数据流**：Comtrade.db 4MB / 14,359 行 / 最新 2025，断点续传机制正常 ✅
- **5 国降级路径**：Mexico/Paraguay/Korea/Japan/South Africa 全部有数据，最新到 2025-12 ✅
- **India 空库**：根因是 UN Comtrade preview API 中 India 无任何 HS 级别贸易数据（非代码 bug）🔴，需寻找替代数据源
- **Japan e-Stat 全链路**：6 阶段完成 — Adapter/Collector/注册/前端类型/提取器/聚合器，代码结构完整但需 appId 才能实测
- **严重度分布**：🔴严重 1 项（India 无数据源）/ 🟡中 1 项（e-Stat 待实测）/ 🟢低 2 项

---

## 🎯 核心结论卡片

| 项目       | 内容                                               |
| ---------- | -------------------------------------------------- |
| 整体评级   | 🟡 有条件通过                                      |
| 阻塞项数量 | 1（India 需替代数据源）                            |
| 关键行动项 | 3 条                                               |
| 建议下一步 | 1) 寻找 India 替代数据源 2) 申请 e-Stat appId 实测 |

---

## 🔍 Round 1 修复验证

### Comtrade.db 状态 ✅

| 指标                      | 值                                           |
| ------------------------- | -------------------------------------------- |
| 文件大小                  | 4,169,728 bytes (~4.0 MB)                    |
| comtrade_trade            | 14,359 rows (最新 year=2025)                 |
| comtrade_trade_by_partner | 13,282 rows (最新 year=2024)                 |
| fetch_state               | 8,535 rows (最新 2026-07-30)                 |
| 总行数                    | 36,176                                       |
| DDL 完整性                | ✅ comtrade_trade DDL 正确，PRIMARY KEY 正常 |

**结论**：Round 1 新增 `comtrade_trade` DDL 的修复生效。之前 0 字节的 Comtrade.db 已被正常填充。断点续传（fetch_state）机制正常，不会重复拉取已有数据。

### 5 国数据库状态 ✅

| 国家         | 大小         | 表数 | 总行数 | 最新日期   | 状态 |
| ------------ | ------------ | ---- | ------ | ---------- | ---- |
| Mexico       | 40,960 bytes | 3    | 199    | 2025-12-01 | ✅   |
| Paraguay     | 40,960 bytes | 3    | 199    | 2025-12-01 | ✅   |
| Korea        | 40,960 bytes | 3    | 201    | 2025-12-01 | ✅   |
| Japan        | 40,960 bytes | 3    | 202    | 2025-12-01 | ✅   |
| South Africa | 40,960 bytes | 3    | 201    | 2025-12-01 | ✅   |

**结论**：5 国降级路径全部正常。之前误判为"仅种子数据"不准确 — 实际数据已更新到 2025-12，数据产出正常。

### India 空库 🔴

| 表               | 行数 |
| ---------------- | ---- |
| india_exports    | 0    |
| india_production | 0    |

**根因分析**：

1. Round 1 修复了 India Collector 的 Comtrade 降级路径（移除 APEDA 死代码，Comtrade 升级为主数据源）
2. 但实际运行后发现：**UN Comtrade preview API 中 India（M49=356）没有任何 HS 级别贸易数据**
3. 验证过程：6 次不同参数组合的 API 调用全部返回 count=0（HS 0201/0202/02，years 2022-2024，X/M flow）
4. 甚至印度大米（HS 1006）也返回 0 — 说明 India 根本没有向 Comtrade 报告 HS 级别数据
5. 作为 partner（进口方）的数据也不可用（preview API 中 India 作为 partner 同样无数据）

**结论**：这是数据源覆盖限制，不是代码 bug。India 需要完全不同的数据源（如印度政府 APEDA 官网、DGFT 贸易数据库、或日本 e-Stat 中 India 作为贸易伙伴的数据）。

### 采集器注册状态 ✅

| 采集器       | COLLECTOR_REGISTRY | 行号 |
| ------------ | ------------------ | ---- |
| Mexico       | ✅                 | 94   |
| Paraguay     | ✅                 | 104  |
| Korea        | ✅                 | 99   |
| Japan        | ✅                 | 98   |
| South Africa | ✅                 | 105  |
| India        | ✅                 | 97   |
| Japan e-Stat | ✅ (新增)          | —    |
| UK           | ❌ 已删除          | —    |

共 44 个采集器（43 个原有 + 1 个新增 Japan e-Stat）。

---

## 🏗️ Japan e-Stat 全链路实现

### 架构概览

```
e-Stat API v3.0
  └─ fetch_japan_estat()  (adapter/japan_estat.py)
       ├─ _fetch_estat_stats_list()  → 搜索统计表
       ├─ _fetch_estat_stats_data()  → 获取数据（分页）
       ├─ _parse_estat_values()      → JSON → 结构化
       └─ _fetch_comtrade_import()   → Comtrade 降级
            ↓
JapanEstatCollector  (collector/japan_estat_collector.py)
  └─ _TABLES: slaughter / production / price / inventory / trade
       ↓
cattle_japan.db  (与 japan_maff 共享，表名不同不冲突)
       ↓
前端: extractors-core.ts → Japan case e-Stat 优先
       ↓
组件: JapanSection.vue 等
```

### 新增文件

| 文件 | 用途 |
| --- | --- |
| `backend/.../adapters/japan_estat.py` | e-Stat API 适配器，5 张表 DDL + fetch/parse/upsert |
| `backend/.../collectors/japan_estat_collector.py` | 采集器，source_type=API |
| `src/types/cattle-global/japan-estat.ts` | 前端类型：Slaughter/Production/Price/Inventory/Trade |
| `src/utils/cattle-global/japan-estat-extractor.ts` | 前端提取器：10 个 extract 函数 + extractJapanEstatAll() |

### 修改的现有文件

| 文件 | 修改内容 |
| --- | --- |
| `collectors/__init__.py` | 添加 JapanEstatCollector import + registry 条目 |
| `backend/core/config.py` | DB_PATHS 添加 `japan_estat`（共享 cattle_japan.db） |
| `src/types/cattle-global.ts` | 添加 japan-estat 类型导出 |
| `src/utils/cattle-global/fetcher.ts` | Japan meta 更新 + 跨源过滤配置 |
| `src/utils/cattle-global/extractors-core.ts` | Japan case 添加 e-Stat 优先级（保留 MAFF 降级） |

### 数据表结构

| 表名                   | 字段                                                       | 用途     |
| ---------------------- | ---------------------------------------------------------- | -------- |
| japan_estat_slaughter  | date, area, category, head_count, carcass_weight_kg        | 屠宰统计 |
| japan_estat_production | date, area, category, production_kg, head_count            | 生产统计 |
| japan_estat_price      | date, area, category, price_jpy_per_kg, price_jpy_per_head | 价格统计 |
| japan_estat_inventory  | date, area, category, head_count                           | 存栏统计 |
| japan_estat_trade      | date, flow, partner, product, quantity_kg, value_jpy       | 贸易统计 |

### 待完成

1. **statsDataId 确认**：预置 ID `0003065345` 需通过 getStatsList API 实际搜索验证
2. **appId 申请**：需在 https://www.e-stat.go.jp/api/ 注册，设置为 `ESTAT_APP_ID` 环境变量
3. **实测验证**：首次运行后需验证响应解析是否正确（API v3.0 规范 vs 实际格式可能有差异）

---

## ✅ 行动清单

| # | 行动 | 负责角色 | 紧急度 | 说明 |
| --- | --- | --- | --- | --- |
| 1 | 寻找 India 替代数据源 | 架构 | P0 | Comtrade 无 India HS 数据，需调研 APEDA/DGFT/e-Stat 等替代源 |
| 2 | 申请 e-Stat appId + 实测 | 开发 | P1 | 注册后运行 fetch_japan_estat() 验证全链路 |
| 3 | 清理 0 字节旧 Comtrade.db | 运维 | P2 | `data/cattle_global/comtrade.db` 0 字节文件，已被 `cattle_comtrade.db` 替代 |

---

## ⚠️ 待完善 / 已知局限

- India 数据源缺失是系统性问题（UN Comtrade 不覆盖 India HS 数据），不是代码修复能解决的
- e-Stat 适配器代码完整但未实测，首次运行可能需要调整 JSON 解析逻辑
- Comtrade API 有严格限流（HTTP 429），全量拉取 8 国数据可能需要数小时（断点续传可缓解）

---

## 📚 数据来源 & 成员产出索引

- sre-verify（验证）原始产出：Comtrade.db 4MB/14,359行、6国DB状态、Registry 验证、API 429限流确认
- estat-builder（架构实现）原始产出：6 阶段全链路 — Adapter/Collector/注册/前端类型/提取器/聚合器

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
