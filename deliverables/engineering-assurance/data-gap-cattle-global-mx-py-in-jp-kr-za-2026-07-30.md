# 六国后端字段前端未做图分析报告 (MX/PY/IN/JP/KR/ZA)

**日期**：2026-07-30 **工作流**：数据流审计（Data Flow Audit） **参与成员**：Zhen（主理人）编排，基于前后端代码全链路分析

---

## 📌 TL;DR（执行摘要）

- 六国（墨西哥/巴拉圭/印度/日本/韩国/南非）每个国家后端有 **2 张本国表 + COMTRADE 跨源数据**，但前端只用了其中极少数字段
- 每个国家的**出口/进口表（第 2 张表）的 `destination`/`origin`、`product`、`value_*`、`quantity_kg` 等字段完全未被前端图表使用**——前端 S5 贸易段全部依赖 COMTRADE 数据，本国贸易表被闲置
- JP/KR 两国还有**价格字段**（`price_jpy_per_kg`、`price_krw_per_kg`）后端有数据但前端 S4 消费段没做图
- 总计发现 **12 类未使用字段**，分布在 12 张本国数据库表中

---

## 🎯 核心结论卡片

| 项目                 | 内容                                                |
| -------------------- | --------------------------------------------------- |
| 整体评级             | 🟡 有条件通过（数据完整但不充分展示）               |
| 未使用字段类数       | 12 类                                               |
| 未使用的本国表       | 6 张（每国 1 张出口/进口表）                        |
| 可立即做图的遗漏字段 | 3 个（JP/KR 价格 + 全部 6 国的出口/进口明细）       |
| 建议下一步           | 为六国 S4 段增加本国价格图，S5 段增加本国贸易明细图 |

---

## 📊 逐国分析：后端字段 vs 前端图表

### 概览表

| 国家 | 后端表1（已部分使用） | 后端表2（完全未用） | 前端实际渲染图表数 | 遗漏的关键字段 |
| --- | --- | --- | --- | --- |
| MX | `mexico_slaughter` | `mexico_exports` | 6 张 | `destination`, `product`, `value_usd`, `quantity_kg` |
| PY | `paraguay_slaughter` | `paraguay_exports` | 6 张 | `destination`, `product`, `value_usd`, `quantity_kg` |
| IN | `india_production` | `india_exports` | 6 张 | `destination`, `product`, `value_usd`, `quantity_kg` |
| JP | `japan_production` | `japan_imports` | 6 张 | `origin`, `product`, `value_jpy`, `quantity_kg`, `price_jpy_per_kg` |
| KR | `korea_hanwoo` | `korea_imports` | 6 张 | `origin`, `product`, `value_usd`, `quantity_kg`, `price_krw_per_kg`, `grade` |
| ZA | `south_africa_slaughter` | `south_africa_exports` | 6 张 | `destination`, `product`, `value_zar`, `quantity_kg`, `province` |

---

### 1. MX 墨西哥

#### 后端表字段

**表1：`mexico_slaughter`（已部分使用）** | 字段 | 类型 | 前端使用情况 | |------|------|-------------| | `date` | TEXT | ✅ S3 屠宰量图（`extractSlaughterProduction`） | | `state` | TEXT | ❌ 未使用——可做按州分组屠宰量图 | | `species` | TEXT | ❌ 未使用 | | `category` | TEXT | ❌ 未使用 | | `head_count` | INTEGER | ✅ S3 屠宰量图 | | `carcass_weight_kg` | REAL | ✅ S3 屠宰量图 | | `unit` | TEXT | ❌ 未使用 |

**表2：`mexico_exports`（完全未使用）** | 字段 | 类型 | 前端使用情况 | |------|------|-------------| | `date` | TEXT | ❌ 前端 S5 全用 COMTRADE，本国出口表闲置 | | `destination` | TEXT | ❌ 可做出口目的国分布 | | `product` | TEXT | ❌ 可做按产品分类出口 | | `value_usd` | REAL | ❌ 可做出口金额趋势 | | `quantity_kg` | REAL | ❌ 可做出口量趋势 |

---

### 2. PY 巴拉圭

**表1：`paraguay_slaughter`（已部分使用）** | 字段 | 类型 | 前端使用情况 | |------|------|-------------| | `date` | TEXT | ✅ | | `species` | TEXT | ❌ 未使用 | | `category` | TEXT | ❌ 未使用 | | `head_count` | INTEGER | ✅ | | `carcass_weight_kg` | REAL | ✅ |

**表2：`paraguay_exports`（完全未使用）** | 字段 | 类型 | 前端使用情况 | |------|------|-------------| | `date` | TEXT | ❌ | | `destination` | TEXT | ❌ 可做出口目的国分布 | | `product` | TEXT | ❌ 可做按产品分类出口 | | `value_usd` | REAL | ❌ | | `quantity_kg` | REAL | ❌ |

---

### 3. IN 印度

**表1：`india_production`（已部分使用）** | 字段 | 类型 | 前端使用情况 | |------|------|-------------| | `date` | TEXT | ✅ | | `state` | TEXT | ❌ 未使用——可做按邦产量分布 | | `category` | TEXT | ❌ 未使用 | | `head_count` | INTEGER | ✅ | | `production_kg` | REAL | ✅ |

**表2：`india_exports`（完全未使用）** | 字段 | 类型 | 前端使用情况 | |------|------|-------------| | `date` | TEXT | ❌ | | `destination` | TEXT | ❌ 可做水牛肉出口目的国分布 | | `product` | TEXT | ❌ 默认 'Buffalo Meat' | | `value_usd` | REAL | ❌ | | `quantity_kg` | REAL | ❌ |

---

### 4. JP 日本

**表1：`japan_production`（已部分使用）** | 字段 | 类型 | 前端使用情况 | |------|------|-------------| | `date` | TEXT | ✅ | | `category` | TEXT | ❌ 未使用——可做和牛 vs 其他品种对比 | | `head_count` | INTEGER | ✅ | | `carcass_weight_kg` | REAL | ✅ | | `price_jpy_per_kg` | REAL | 🔴 **有数据但前端未做图**——S4 消费段 `extractMultiLinePrices` 无 JP case |

**表2：`japan_imports`（完全未使用）** | 字段 | 类型 | 前端使用情况 | |------|------|-------------| | `date` | TEXT | ❌ | | `origin` | TEXT | ❌ 可做进口来源国分布 | | `product` | TEXT | ❌ | | `value_jpy` | REAL | ❌ | | `quantity_kg` | REAL | ❌ |

---

### 5. KR 韩国

**表1：`korea_hanwoo`（已部分使用）** | 字段 | 类型 | 前端使用情况 | |------|------|-------------| | `date` | TEXT | ✅ | | `category` | TEXT | ❌ 未使用——可做韩牛 vs 肉牛 vs 奶牛对比 | | `grade` | TEXT | ❌ 未使用——可做 1++/1+/1/2/3 等级对比 | | `head_count` | INTEGER | ✅ | | `price_krw_per_kg` | REAL | 🔴 **有数据但前端未做图** | | `carcass_weight_kg` | REAL | ✅ |

**表2：`korea_imports`（完全未使用）** | 字段 | 类型 | 前端使用情况 | |------|------|-------------| | `date` | TEXT | ❌ | | `origin` | TEXT | ❌ 可做进口来源国分布 | | `product` | TEXT | ❌ | | `value_usd` | REAL | ❌ | | `quantity_kg` | REAL | ❌ |

---

### 6. ZA 南非

**表1：`south_africa_slaughter`（已部分使用）** | 字段 | 类型 | 前端使用情况 | |------|------|-------------| | `date` | TEXT | ✅ | | `province` | TEXT | ❌ 未使用——可做按省屠宰量分布 | | `species` | TEXT | ❌ 未使用 | | `category` | TEXT | ❌ 未使用 | | `head_count` | INTEGER | ✅ | | `carcass_weight_kg` | REAL | ✅ |

**表2：`south_africa_exports`（完全未使用）** | 字段 | 类型 | 前端使用情况 | |------|------|-------------| | `date` | TEXT | ❌ | | `destination` | TEXT | ❌ 可做出口目的国分布 | | `product` | TEXT | ❌ | | `value_zar` | REAL | ❌ | | `quantity_kg` | REAL | ❌ |

---

## 🔍 前端渲染现状总览

六国在前端实际只渲染 **6 张图表**：

| 段 | 图表 | 数据来源 | 使用的后端字段 |
| --- | --- | --- | --- |
| S2 养殖 | 进出口贸易流（折线图） | COMTRADE | `year`, `flow`, `qty_kg`/`value_usd` |
| S2 养殖 | 净出口额（蝴蝶图） | COMTRADE | `year`, `flow`, `value_usd` |
| S3 屠宰 | 屠宰量与产量（双线图） | 本国表1 | `date`, `head_count`, `carcass_weight_kg`/`production_kg` |
| S5 出口 | 进出口贸易流（折线图） | COMTRADE | 同上 |
| S5 出口 | 出口目的地分布（树图） | COMTRADE `_by_partner` | `partner_name`, `value_usd` |
| S5 出口 | 净出口额（蝴蝶图） | COMTRADE | 同上 |

**以下段对六国为空：**

- S1 饲料：`COUNTRY_AREA_MAP` 不含六国 → FAO PPI 图为空
- S2 价格趋势：`extractPriceTrend` 无六国 case → 图为空
- S4 消费：`extractMultiLinePrices` 无六国 case → 图为空（尽管 JP/KR 有价格数据！）

---

## ✅ 行动清单

| # | 行动 | 涉及国家 | 紧急度 | 工作量 | 预期收益 |
| --- | --- | --- | --- | --- | --- |
| 1 | **S4 消费段：为 JP 增加和牛胴体价格图**（`price_jpy_per_kg` 按 `category` 分组多线） | JP | P1 | 小 | 高——填补 S4 空白 |
| 2 | **S4 消费段：为 KR 增加韩牛价格图**（`price_krw_per_kg` 按 `category`/`grade` 分组） | KR | P1 | 小 | 高——填补 S4 空白 |
| 3 | **S5 出口段：增加本国贸易明细图**（出口/进口表的 `destination`/`origin` + `value_*` 做目的国/来源国分布） | MX/PY/IN/JP/KR/ZA | P2 | 中 | 高——COMTRADE 粒度粗，本国表有更细的月度数据 |
| 4 | **S3 屠宰段：增加按维度分组图**（MX `state`、IN `state`、ZA `province` 分组屠宰量） | MX/IN/ZA | P2 | 中 | 中——增加地域维度洞察 |
| 5 | **S3 屠宰段：KR 增加按等级分组图**（`grade` 字段 1++/1+/1/2/3） | KR | P3 | 小 | 中——韩牛等级是核心指标 |
| 6 | **S5 出口段：增加按产品分类出口图**（`product` 字段） | MX/PY/IN/ZA | P3 | 小 | 中 |

---

## ⚠️ 待完善 / 已知局限

- 六国目前前端只用了每国 2 张表中的 1 张（生产/屠宰表），出口/进口表完全闲置——这是设计上的有意取舍（COMTRADE 数据覆盖更全），但丧失了本国官方数据的月度粒度优势
- 前端 `extractMultiLinePrices` 和 `extractPriceTrend` 的 switch-case 结构需要为每个国家单独添加 case，扩展性差——建议改为数据驱动（表名→字段映射配置）
- COMTRADE 数据是年度粒度，而本国表（如 `mexico_exports`）有月度数据，前端用 COMTRADE 替代本国贸易表是一种降级
- JP `japan_production` 的 `category` 字段（Wagyu 等）和 KR `korea_hanwoo` 的 `category` + `grade` 字段都有分析价值但目前被忽略

---

## 📚 数据来源 & 成员产出索引

- 前端探索 Agent（Explore）：`src/views/market-analysis/cattle-global/` 全链路代码分析
- 后端探索 Agent（Explore）：`backend/src/apps/crawler/cattle_global/` 全链路代码分析
- 前端关键文件：
  - `src/utils/cattle-global/extractors-core.ts` — extractor switch-case 逻辑
  - `src/utils/cattle-global/country-aggregator.ts` — 数据聚合
  - `src/utils/cattle-global/fetcher.ts` — API 调用与 CROSS_SOURCE_FILTERS
  - `src/views/market-analysis/cattle-global/components/sections/` — 5 段 section 组件
  - `src/views/market-analysis/cattle-global/components/dashboard/chain-sections.ts` — 六国链配置
- 后端关键文件：
  - `backend/src/apps/crawler/cattle_global/infrastructure/adapters/mexico_senasica.py` — MX DDL
  - `backend/src/apps/crawler/cattle_global/infrastructure/adapters/paraguay_senacsa.py` — PY DDL
  - `backend/src/apps/crawler/cattle_global/infrastructure/adapters/india_apeda.py` — IN DDL
  - `backend/src/apps/crawler/cattle_global/infrastructure/adapters/japan_maff.py` — JP DDL
  - `backend/src/apps/crawler/cattle_global/infrastructure/adapters/korea_krei.py` — KR DDL
  - `backend/src/apps/crawler/cattle_global/infrastructure/adapters/south_africa_daff.py` — ZA DDL

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
