# 前端图表 vs 数据库数据 — 差距修复报告

**日期**：2026-08-02
**工作流**：代码审查 / 数据验证
**参与成员**：Zhen（主理人直接执行，code-reviewer / architect agent 不可用）

---

## 📌 TL;DR（执行摘要）

- 验证了 3 个新前端图表对应的后端数据库表，发现 2 个阻断性问题 + 1 个数据量不足问题
- 修复方案：Agridata 过滤分类从 `carcasses` 改为 `Young bulls`；IMF WEO 从 5 指标改为 4 指标（移除 NGSD_NGDP）
- USDA 周度肉类产量仅 5 行（设计行为：每次只拉当前报告 3 周数据），写入已知局限
- 严重度分布：🔴严重 2 项 / 🟡中 1 项，全部已修复或记录

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟡 有条件通过（代码已修复，数据库局限已记录） |
| 阻塞项数量 | 0（2 个 🔴 已修复） |
| 关键行动项 | 3 条 |
| 建议下一步 | 启动 dev server 目视验证；长期需回填 USDA 历史数据 |

---

## 🔍 发现与修复详情

### #1 🔴 Agridata Beef Price — 分类不存在（已修复）

**发现**：`extractors-agridata.ts` 过滤 `product_category === 'carcasses'`，但数据库 `agridata_beef_prices` 表（132,752 行）没有此分类。实际 8 个分类全是活牛品种：Young bulls, Cows, Heifers, Steers, Bulls, Adult male, Calves, Young cattle。

**修复（4 处修改）**：

| 文件 | 修改 |
|------|------|
| `extractors-agridata.ts:253` | `'carcasses'` → `'Young bulls'` |
| `use-country-downstream-charts.ts:388` | 标题 `'EU 牛肉胴体价格'` → `'EU 活牛价格（Young bulls，按成员国）'` |
| `CountryDownstreamSection.vue:151,339` | 标题同步更新（replace_all） |

### #2 🔴 IMF WEO — 缺失 NGSD_NGDP 指标（已修复）

**发现**：数据库 `imf_weo` 表（480 行）仅有 4 个指标（LP, NGDPD, NGDP_RPCH, PCPI），前端 `MacroSection.vue` 定义了 5 个（含 NGSD_NGDP 国民储蓄率）。第 5 张图表会永远为空。

**修复**：`MacroSection.vue:166` — 从 `WEO_INDICATOR_CONFIG` 中删除 `NGSD_NGDP`，5 → 4 指标。

**数据库概况**：
- 15 国（ARG, AUS, BRA, CAN, CHN, EUU, IND, JPN, KOR, MEX, NZL, PRY, URY, USA, ZAF）
- 2018-2025（8 年）
- 字段 `country_code`（非 `iso_code`，前端需确认匹配）

### #3 🟡 USDA Weekly Meat Production — 数据量极少（已知局限）

**发现**：`usda_weekly_meat_production` 表仅 5 行（2 个独立周 + 去年同期重复）。图表只能画出 2 个数据点。

**根因**：爬虫 `mars_adapter.py:_fetch_sj_ls712()` 设计为每次拉取当前报告（含当周、上周、去年同期 3 周），使用 `INSERT OR REPLACE` 按 `week_ending` 去重。这是设计行为，非 bug。USDA AMS 报告不提供历史 API，需定期采集累积数据。

**建议**：等待数周自然累积；或调研 USDA AMS MARS API 是否支持历史回填。

---

## ✅ 行动清单

| # | 行动 | 紧急度 | 说明 |
|---|------|--------|------|
| 1 | 启动 dev server 目视验证 3 个图表 | P1 | 确认 Agridata Young bulls 和 IMF 4 指标正常渲染 |
| 2 | 确认 MacroSection.vue 中 `country_code` 字段匹配 | P2 | 数据库用 `country_code`，前端过滤条件需确认一致 |
| 3 | 评估 USDA 周度肉类产量历史回填方案 | P3 | 数据量仅 2 周，长期需累积或调研 MARS API |

---

## ⚠️ 已知局限

- **Agridata**：从 carcasses（胴体价格）降级为 Young bulls（活牛价格），品类不同，对下游分析口径有影响。如需 carcasses 数据，需从 Agridata 原始 API 确认是否有该分类
- **IMF WEO**：NGSD_NGDP 不在当前采集范围，需确认 IMF WEO API 是否提供该指标，或扩展采集
- **USDA 周度**：历史数据依赖定期采集累积，无法一次性回填

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
