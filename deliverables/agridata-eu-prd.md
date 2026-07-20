# Agridata API 集成 EU Tab — 产品需求文档 (PRD)

> 版本: v1.0 | 日期: 2026-07-20 | 作者: Alice (PM) 关联方案: [agridata-eu-integration-plan.md](./agridata-eu-integration-plan.md)

---

## 一、项目信息

| 项目           | 内容                                                                    |
| -------------- | ----------------------------------------------------------------------- |
| **语言**       | 中文                                                                    |
| **技术栈**     | 后端: FastAPI DDD (Python) / 前端: Vue 3 + TypeScript + Pinia + ECharts |
| **项目名称**   | `agridata_eu_integration`                                               |
| **关联模块**   | ART 数据分析平台 > cattle-global（牛业全球化数据系统）                  |
| **目标数据库** | `cattle_europe.db`（与现有 Eurostat 数据共存）                          |

**原始需求复述**: 将 Agridata API（欧盟农业价格公开数据）接入现有 EU Tab，填补"无价格数据"空白。后端采集全部品种（牛肉/猪肉/羊肉/乳制品/原奶/海关），前端 EU Tab 仅展示牛肉价格 + 饲料/谷物相关价格。

---

## 二、产品定义

### 2.1 Product Goals

**一句话**: 让 EU Tab 的 S2 养殖段和 S3 屠宰段展示 Agridata 牛肉胴体周度价格趋势图，并在爬虫控制台提供 Agridata 采集任务管理。

1. **EU Tab 有价可看** — S2 养殖段展示牛肉周度价格趋势折线图（€/100Kg），替代当前 EmptyState "暂无数据"
2. **采集可管可控** — 爬虫控制台 CattleGlobalPanel 新增 Agridata 采集卡片，支持手动触发 + 定时调度
3. **架构可扩展** — 后端按 `BaseCollector` 规范接入全部 6 类品种数据，前端可随需求扩展展示

### 2.2 User Stories

| # | 用户故事 | 验收标准 |
| --- | --- | --- |
| US1 | 作为**产业研究员**，我需要在 EU Tab 看到欧盟牛肉胴体周度价格走势，以便判断欧洲牛业市场行情 | S2 养殖段展示牛肉价格折线图，支持时间范围筛选，数据来自 Agridata API |
| US2 | 作为**数据运维人员**，我需要在爬虫控制台手动触发 Agridata 数据采集，并查看采集日志 | CattleGlobalPanel 出现 Agridata 卡片，点击"开始采集"后能看到进度和结果 |
| US3 | 作为**系统管理员**，我需要 Agridata 采集任务按周自动执行（每周一凌晨），减少人工操作 | 定时调度正常工作，断点续采不重复拉取已有数据 |

---

## 三、技术规范

### 3.1 Requirements Pool

#### P0 — 必须实现（核心链路：牛肉价格采集 + 前端展示）

| ID | 需求 | 说明 |
| --- | --- | --- |
| P0-1 | 新建 `agridata_adapter.py` | HTTP 调用 Agridata API `/api/beef/prices`，支持分页、限流重试、日期格式转换 |
| P0-2 | 新建 `agridata_collector.py` | 继承 `BaseCollector`，`source_name="agridata"`，写入 `cattle_europe.db` |
| P0-3 | 注册到 `COLLECTOR_REGISTRY` | `collectors/__init__.py` 添加 `"agridata": AgridataCollector` |
| P0-4 | 前端爬虫控制台新增 Agridata 卡片 | `CATTLE_GLOBAL_CARDS` 新增条目，key=`agridata`，group=`core`，order=3.5 |
| P0-5 | 前端 CountryUpstreamSection 显示牛肉价格 | 修改 `v-if` 条件：EU 国家不再跳过价格图表，改为读取 `agridata_beef_prices` |
| P0-6 | 新增数据提取器 `extractAgridataPrice()` | 从 `agridata_beef_prices` 表提取价格趋势，返回 ECharts 可用格式 |
| P0-7 | 后端 API 端点暴露 Agridata 数据 | `GET /api/v1/cattle-global/data/europe/agridata_beef_prices` |
| P0-8 | 数据清洗规则 | `dd/mm/yyyy` → `YYYY-MM-DD`，过滤 null price，"European Union" → "EU" |

#### P1 — 应该实现（扩展品种采集 + 前端预留）

| ID | 需求 | 说明 |
| --- | --- | --- |
| P1-1 | Adapter 扩展 pigmeat + sheep 端点 | 采集猪肉/羊肉价格，写入 `agridata_pigmeat_prices` / `agridata_sheep_prices` |
| P1-2 | 前端 S3 屠宰段预留猪肉价格入口 | CountryMidstreamSection 按需展示，默认折叠 |
| P1-3 | 定时调度配置 | 每周一凌晨 2:00 自动采集，复用现有调度框架 |

#### P2 — 可以实现（补充品种 + 海关数据）

| ID | 需求 | 说明 |
| --- | --- | --- |
| P2-1 | Adapter 扩展 milk + dairy 端点 | 采集原奶/乳制品价格 |
| P2-2 | Adapter 扩展 taxud 海关端点 | 采集周度进出口数据，补充现有 Comext 年度贸易数据 |
| P2-3 | 前端 S1 饲料段或 S4 消费段增加乳制品价格 | 按需扩展展示 |

### 3.2 数据流设计概要

```
Agridata API (api.tech.ec.europa.eu/agrifood)
        │
        │  HTTP GET（限流: 429 → nextAccessTime 重试）
        ▼
AgridataAdapter.fetch_prices(sector, full_refresh)
        │
        │  解析 JSON → 日期格式转换 → 去重 (member_state_code, begin_date, category)
        ▼
AgridataCollector._fetch_external()
        │
        │  INSERT OR REPLACE INTO cattle_europe.db
        ▼
cattle_europe.db (SQLite)
  ├── agridata_beef_prices     (P0)
  ├── agridata_pigmeat_prices  (P1)
  ├── agridata_sheep_prices    (P1)
  ├── agridata_milk_prices     (P2)
  └── agridata_dairy_prices    (P2)
        │
        │  GET /api/v1/cattle-global/data/europe/agridata_beef_prices
        ▼
extractAgridataPrice() → ECharts 折线图
        │
        ▼
CountryUpstreamSection.vue (S2 养殖段)
  替代 "暂无价格数据" EmptyState
```

**关键设计决策**:

- **默认只拉 EU 聚合数据** (`memberStateCodes=["EU"]`)，可按配置切换为全部 27 成员国
- **首次全量**: 2010-01-01 至今；**后续增量**: 最近 30 天，按周去重
- **断点续采**: 复用 `crawl_checkpoint` 表（`source_name='agridata'`）
- **共用 DB**: 不新建独立数据库，写入现有 `cattle_europe.db`

### 3.3 前端 UI 设计概要

**爬虫控制台卡片**:

- 位置: CattleGlobalPanel > core 分组 > 排在 europe(3) 后面
- 展示: "🇪🇺 Agridata 价格" + badges: [牛肉, 猪肉, 羊肉, 牛奶]
- 操作: 手动触发 / 查看日志 / 定时配置

**EU Tab S2 养殖段**:

- 原逻辑: `countryId === 'europe'` 时跳过价格图表（`v-if` 条件排除 EU）
- 新逻辑: EU 时读取 `agridata_beef_prices`，渲染 "牛肉胴体周度价格 (€/100Kg)" 折线图
- 图表组件: 复用 `ChartTableCard` + `buildMultiLineChart`
- 默认分类: "Adult male indicative price"（成年公牛指示价格）

### 3.4 Open Questions（待确认）

| # | 问题 | 建议 | 影响范围 |
| --- | --- | --- | --- |
| Q1 | memberStateCodes 默认只拉 `EU` 还是全部 27 国？ | **建议默认 EU**，前端下拉切换成员国 | Adapter 参数 + 前端筛选器 |
| Q2 | 历史数据从哪年开始？ | **建议 2010-01-01** | 首次采集耗时（估算 2010 至今 ~800 周） |
| Q3 | Agridata API 是否需要 API Key？ | 需确认（当前方案假设公开 API 无需认证） | Adapter 请求头配置 |
| Q4 | 前端是否需要在 S2 养殖段同时显示多个牛肉类别（Bulls / Cows / Steers）？ | **建议默认显示 "Adult male indicative price"**，下拉切换 | 前端图表配置 |
| Q5 | 定时调度频率？ | **建议每周一凌晨 2:00**（Agridata 通常周一更新前周数据） | 调度配置 |
| Q6 | 是否需要独立的 Agridata DB？ | **建议共用 `cattle_europe.db`** | 数据库文件数 |

---

## 四、实施优先级总览

```
Phase 1 (P0) ─ 2-3 天
  ├── 后端: Adapter + Collector + 注册
  ├── 前端: 爬虫卡片 + 价格图表 + 数据提取器
  └── 验证: 端到端采集→入库→前端展示

Phase 2 (P1) ─ 1-2 天
  ├── 后端: 扩展 pigmeat/sheep 端点
  └── 前端: S3 屠宰段预留猪肉价格

Phase 3 (P2) ─ 1-2 天
  ├── 后端: 扩展 milk/dairy/taxud 端点
  └── 前端: 按需扩展展示
```

---

## 五、风险与缓解

| 风险 | 概率 | 缓解措施 |
| --- | --- | --- |
| API 限流 429 导致采集超时 | 中 | 实现退避重试（等待 `nextAccessTime`），单次请求间隔 ≥2s |
| API 返回数据结构变化 | 低 | 解析时做 schema 校验，异常时写 error 日志 + 告警 |
| 与 Eurostat 日期格式不一致 | 高 | 清洗规则统一转 `YYYY-MM-DD`，入库前标准化 |
| cattle_europe.db 表膨胀 | 低 | 按 `(member_state_code, begin_date, category)` 去重，增量只拉 30 天 |
| 前端 EU Tab 展示与现有 Eurostat 图表风格不一致 | 低 | 复用 `ChartTableCard` + `buildMultiLineChart`，保持视觉一致 |
