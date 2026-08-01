# Cattle Global 欧盟 Tab — 后端字段前端未使用审计报告

**日期**：2026-07-30 **工作流**：自定义（前后端数据流交叉审计） **参与成员**：Cody（代码审查师 — 后端API字段审计）、Archi（架构师 — 前端Vue组件图表审计）

---

## 📌 TL;DR（执行摘要）

- 整体结论：EU Tab 前端存在显著数据利用率缺口 — **后端 11 个 API 端点组中，有 6 个完全未在前端图表中使用**，另有 2 个仅部分使用
- 最严重遗漏：**USDA PSD EU-27 供需平衡表**（含 15+ 字段的完整牛肉/活牛平衡数据，前端完全未用）
- 其次严重：**OECD EU-27 人均牛肉消费量**（S4 消费段空态正好可用）
- 严重度分布：🔴严重 3 项 / 🟠高 4 项 / 🟡中 3 项 / 🟢低 0 项
- 非阻塞，但影响数据完整性和欧盟分析深度

---

## 🎯 核心结论卡片

| 项目                 | 内容                                                             |
| -------------------- | ---------------------------------------------------------------- |
| 整体评级             | 🟡 数据利用率不足                                                |
| 完全未用的后端数据域 | 6 个                                                             |
| 部分未用的后端数据域 | 2 个                                                             |
| 建议下一步           | 优先接入 USDA PSD EU 平衡表 → OECD 消费量 → Eurostat Comext 贸易 |

---

## 🔍 后端字段前端未使用清单（按严重度排序）

### 🔴 严重 — 后端有完整数据但前端完全未接入

| # | 后端数据域 | API端点 | 遗漏字段数 | 当前前端状态 | 建议用途 |
| --- | --- | --- | --- | --- | --- |
| 1 | **USDA PSD EU-27 供需平衡表** | `GET /balance-sheet/EU` | **30+ 字段** (beef×9 + cattle×15 + commodity×3 + meta) | EU Tab 完全未使用 | S3 屠宰段核心图表，替代或补充现有 Eurostat 屠宰/产量图 |
| 2 | **OECD EU-27 人均牛肉消费量** | `GET /oecd/meat-consumption` | **5 字段** (country_code/country_name/year/value/is_forecast) | S4 消费段显示 EmptyState | 正好填补 S4 消费段空态，展示 EU 人均消费趋势 |
| 3 | **Eurostat 牛肉供需平衡** (euro_meat_balance) | `GET /data/europe/euro_meat_balance` | **6 字段** (meat_item/balance_item/unit/geo/year/value) | 完全未使用 | S3 屠宰段补充，与 USDA PSD 交叉验证 |

### 🟠 高 — 后端有更细粒度数据，前端用了粗粒度替代

| # | 后端数据域 | API端点 | 遗漏内容 | 当前替代方案 | 建议用途 |
| --- | --- | --- | --- | --- | --- |
| 4 | **Eurostat Comext HS6 牛肉贸易** | `GET /data/europe/comext_beef_trade` | HS6 产品级细分 (010210~160250)、27成员国×全球贸易伙伴矩阵 | S5 用 COMTRADE EU27 聚合数据 | S5 出口段增加"按产品"和"按成员国"贸易分析 |
| 5 | **Eurostat 屠宰年龄/性别细分** (euro_slaughter) | `GET /data/europe/euro_slaughter` | "1岁以下/1-2岁/2岁以上/公牛/母牛"等细分 | 仅用"活牛总计"合计值 | S3 屠宰段增加"按年龄/性别"屠宰结构分析 |
| 6 | **Eurostat 价格指数** (euro_price_idx) | `GET /data/europe/euro_price_idx` | 牛肉/饲料价格指数 (monthly) | 未使用（S2 用 Agridata 活牛价格替代） | S2 养殖段或 S4 消费段，展示价格指数趋势 |
| 7 | **Eurostat 饲料原料价格** (euro_crop_price) | `GET /data/europe/euro_crop_price` | 玉米/小麦/大豆等月度价格 | S1 用 FAO + Agridata 替代 | S1 饲料段补充，数据来源更权威（Eurostat 官方） |

### 🟡 中 — 数据相关性较低或需评估

| # | 后端数据域 | API端点 | 遗漏内容 | 说明 |
| --- | --- | --- | --- | --- |
| 8 | **Agridata 原料奶价格** (agridata_raw_milk_prices) | `GET /agridata/raw-milk-prices` | 27国原料奶周度价格 | 牛肉系统中乳制品属延伸数据，可选择性接入 |
| 9 | **FAO EU 成员国供需平衡** | `GET /fao/supply-demand` | 法国/德国/意大利等国 production/imports/exports/per_capita | FAO 数据粒度较粗，与 USDA PSD 重叠，可作为补充 |
| 10 | **EU 猪群存栏** (euro_pig_herds) | `GET /data/europe/euro_pig_herds` | 猪存栏数据 | 非牛肉系统核心数据，可能有意不接入 |

---

## 📊 数据利用率矩阵

| 数据域 | 数据库 | 后端API | 前端已用 | 前端未用 | 利用率 |
| --- | --- | --- | --- | --- | --- |
| Eurostat 牛肉产量 | cattle_europe.db | ✅ | ✅ S3 | — | 100% |
| Eurostat 屠宰量 | cattle_europe.db | ✅ | ✅ S3 (合计值) | 年龄/性别细分 | 40% |
| Eurostat 乳制品 | cattle_europe.db | ✅ | ✅ S3 | — | 100% |
| Eurostat 牛群存栏 v2 | cattle_europe.db | ✅ | ✅ S3 | — | 100% |
| Eurostat 牛群存栏 v1 | cattle_europe.db | ✅ | ✅ S3 | — | 100% |
| Eurostat 供需平衡 | cattle_europe.db | ✅ | ❌ | 全部未用 | **0%** |
| Eurostat 价格指数 | cattle_europe.db | ✅ | ❌ | 全部未用 | **0%** |
| Eurostat 饲料价格 | cattle_europe.db | ✅ | ❌ | 全部未用 | **0%** |
| Eurostat Comext 贸易 | cattle_europe.db | ✅ | ❌ | 全部未用 | **0%** |
| Eurostat 猪群存栏 | cattle_europe.db | ✅ | ❌ | 全部未用 | 0% (可能有意) |
| Agridata 活牛价格 | cattle_europe.db | ✅ | ✅ S2+S3 | — | 100% |
| Agridata 饲料价格 | cattle_europe.db | ✅ | ✅ S1 | — | 100% |
| Agridata 原料奶价格 | cattle_europe.db | ✅ | ❌ | 全部未用 | **0%** |
| USDA PSD EU 平衡表 | global_psd.db | ✅ | ❌ | **全部未用** | **0%** |
| OECD 人均消费量 | cattle_global.db | ✅ | ❌ | 全部未用 | **0%** |
| COMTRADE 贸易 | comtrade.db | ✅ | ✅ S5 | — | 100% |
| FAO 价格 | fao.db | ✅ | ✅ S1 | — | 100% |
| FAO 供需平衡 | cattle_fao.db | ✅ | ❌ | 全部未用 | **0%** |

**整体利用率：10/18 数据域已接入 = 56%**

---

## 🏗️ 架构影响评估

### 当前架构问题

1. **USDA PSD 数据完全浪费**：后端 `global_psd.db` 中 EU-27 的完整牛肉/活牛供需平衡表已采集但前端未接入，这是本项目核心数据资产之一
2. **S4 消费段设计空态**：`CountryDownstreamSection` 中 `case 'europe'` 直接 break 返回空数据，但 OECD 消费量数据可填补
3. **Comext vs COMTRADE 重复采集**：后端同时采集 Eurostat Comext 和 UN COMTRADE 两种贸易数据，前端只用 COMTRADE，Comext 的 HS6 细粒度优势未发挥
4. **Eurostat v2.1/v2.2 新增表未跟进**：`euro_price_idx`、`euro_crop_price`、`euro_meat_balance` 为后端 v2.1/v2.2 新增采集，前端图表未同步更新

### 建议接入优先级

```
Phase 1 (P0 - 立即): USDA PSD EU-27 供需平衡表 → S3 屠宰段核心图表
Phase 2 (P1 - 本周): OECD 人均消费量 → S4 消费段填补空态
Phase 3 (P2 - 下周): Eurostat Comext HS6 贸易 → S5 出口段增强
Phase 4 (P3 - 后续): euro_meat_balance / euro_price_idx → S3/S4 补充
```

---

## ✅ 行动清单

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | EU Tab S3 屠宰段接入 USDA PSD EU-27 供需平衡表 (`/balance-sheet/EU`) — beef 层产量/进口/出口/消费 + cattle 层存栏/屠宰/犊牛 | 前端开发 | P0 | 1天 |
| 2 | EU Tab S4 消费段接入 OECD EU-27 人均消费量 (`/oecd/meat-consumption`) — 替代当前 EmptyState | 前端开发 | P0 | 0.5天 |
| 3 | EU Tab S5 出口段接入 Eurostat Comext HS6 贸易数据 — 增加按产品/按成员国分析维度 | 前端开发 | P1 | 1天 |
| 4 | S3 屠宰段 euro_slaughter 增加年龄/性别细分维度（公牛/母牛/小牛等） | 前端开发 | P1 | 0.5天 |
| 5 | 评估 euro_meat_balance（供需平衡）和 euro_price_idx（价格指数）接入方案，与 USDA PSD 去重 | 架构 + 前端 | P2 | 1天 |
| 6 | 评估 euro_crop_price（饲料价格）是否替代当前 S1 的 FAO+Agridata 方案 | 架构 | P2 | 0.5天 |
| 7 | agridata_raw_milk_prices 和 euro_pig_herds 标记为"暂不接入"并文档化 | 架构 | P3 | 0.25天 |

---

## ⚠️ 待完善 / 已知局限

- 本报告仅覆盖 EU Tab，未审计其他 10 个国家 Tab 的数据利用率（US/BR/AR/UY/NZ/IN/MX/CH/AU/RU）
- USDA PSD 平衡表在 US/BR 等其他国家的接入情况未检查（如其他国家已接入则 EU 是遗漏；如全未接入则是全局功能缺失）
- euro_pig_herds（猪群存栏）和 agridata_raw_milk_prices（原料奶）可能是有意不接入牛肉系统，需确认产品规划
- 未评估图表性能影响（接入更多数据域后图表渲染性能）

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）后端 API 字段审计：11 个 EU 相关 API 端点组，覆盖 cattle_europe.db / global_psd.db / cattle_global.db / cattle_fao.db / comtrade.db
- Archi（架构师）前端 Vue 组件图表审计：`src/views/market-analysis/cattle-global/` 下 CountryDashboard → CountryUpstreamSection / CountryMidstreamSection / CountryDownstreamSection / CountryTradeSection / ForageSection 完整组件树

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
