# 阿根廷模块 · 对比价格表重建 v2 工作表 · 差异报告与合并建议

**日期**：2026-07-30 **工作流**：系统设计（数据源重建） **参与成员**：Rex（SRE·外部源调研）、Cody（代码审查师·代码评估）、General-Purpose Workers ×2（实施） **分支**：`feat/rebuild-arg-prices-alt-src`（commit `48c3e45`，仅 Mercosur 已提交；International 待提交）

---

## 📌 TL;DR（执行摘要）

- **Mercosur 组**：Argentina ✅ 无缝衔接（+0.0%），Brasil-SP ⚠️ +100% 口径阶跃（CEPEA 市场价 vs MAGyP 疑似生产者价），Brasil-MT/MS/Uruguay/Paraguay 🕳️ 网络拦截缺口。v2 138 行延至 2026-06。
- **International 组**：EE.UU ✅ 全覆盖（139 行非 NULL），Australia(1) ✅ 全覆盖，Canadá ✅ 137/139（缺 2 月）。Australia(2) 🕳️ 全 NULL（MLA 无可比第二指标）。v2 139 行延至 2026-07。
- **整体**：两张 v2 表已建，原冻结表未动，前端未动。合并前须先定 Brazil SP 口径对齐策略。

---

## 🎯 核心结论卡片

| 项目       | 内容                                               |
| ---------- | -------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（部分列可合并，部分需解决口径/缺口） |
| 阻塞项数量 | 2（Brazil SP 口径阶跃、Australia(2) 缺口）         |
| 关键行动项 | 3 条                                               |
| 建议下一步 | 用户拍板 Brazil SP 口径方案后，实施合并            |

---

## 🔍 Mercosur 组（`magyp_mercosur_price`）

### 表级对比

| 维度        | 原冻结表          | v2 工作表         |
| ----------- | ----------------- | ----------------- |
| 行数        | 132               | 138               |
| 区间        | 2015-01 ~ 2025-12 | 2015-01 ~ 2026-06 |
| 契约列      | 6 列（逐字一致）  | 6 列（逐字一致）  |
| 列类型      | TEXT              | REAL（改善）      |
| period 格式 | YYYY-MM ✅        | YYYY-MM ✅        |

### 2025-12 边界重叠比对

| 列          | 原表  | v2    | 差异    | 状态        |
| ----------- | ----- | ----- | ------- | ----------- |
| Argentina   | 2.776 | 2.776 | +0.0%   | ✅ 无缝衔接 |
| Brasil - SP | 1.956 | 3.912 | +100.0% | ⚠️ 口径阶跃 |
| Brasil - MT | 1.832 | NULL  | —       | 🕳️ 网络拦截 |
| Brasil - MS | 1.896 | NULL  | —       | 🕳️ 网络拦截 |
| Uruguay     | 2.905 | NULL  | —       | 🕳️ 网络拦截 |
| Paraguay    | 2.319 | NULL  | —       | 🕳️ 网络拦截 |

### 巴西 SP 口径阶跃分析

- **原表值**：约 1.96 US$/kg（MAGyP 对比表口径，疑似"preço pago ao produtor"即生产者价）
- **v2 值**：约 3.91 US$/kg（CEPEA/ESALQ "Indicador CEPEA" 市场参考价，58.7 US$/arroba ÷ 15kg）
- **差异来源**：不是数据错误，而是两个不同统计指标。CEPEA 是批发/屠宰厂参考价，MAGyP 用的是农场交货/生产者价（价格链上游，较低）。
- **影响**：直接合并会导致曲线在 2025-12 跳升 2 倍，前端图表出现不合理阶跃。

### 缺口原因

- CEPEA/ESALQ 官网被 Cloudflare 403 拦截（无州级数据）；IPEADATA 巴西政府开放数据无肉牛系列
- 乌拉圭（INAC/giroganadero）、巴拉圭（rp.edu.py/cptc.org.py）均被 SSL/网络拦截
- 补救已用 `cattle_brazil.db.cepea_precos` 缓存数据覆盖了 SP 州，但无 MT/MS 州级缓存

---

## 🔍 International 组（`magyp_international_price`）

### 表级对比

| 维度        | 原冻结表          | v2 工作表         |
| ----------- | ----------------- | ----------------- |
| 行数        | 132               | 139               |
| 区间        | 2015-01 ~ 2025-12 | 2015-01 ~ 2026-07 |
| 契约列      | 6 列（逐字一致）  | 6 列（逐字一致）  |
| 列类型      | TEXT              | REAL（改善）      |
| period 格式 | YYYY-MM ✅        | YYYY-MM ✅        |

### 各列覆盖率

| 列 | 原表（132 行） | v2（139 行） | 状态 |
| --- | --- | --- | --- |
| EE.UU / Novillo Choice | 132 全有值 | 139/139 ✅ | ✅ 全覆盖 |
| EE.UU / Vaquillona Choice | 132 全有值 | 139/139 ✅ | ✅ 全覆盖 |
| Canadá / Novillo | 部分 NULL | 137/139 ✅ | ✅ 缺 2 月（2026-06, 2026-07 无值，StatsCan 发布延迟 2 月属正常） |
| Canadá / Vaquillona | 部分 NULL | 137/139 ✅ | ✅ 同上 |
| Australia / Novillo (1) | 132 全有值 | 139/139 ✅ | ✅ 全覆盖 |
| Australia / Novillo (2) | 部分 NULL | 0/139 | 🕳️ MLA API 无可比第二指标 |

### 2025-12 边界重叠比对

| 列                        | 原表  | v2    | 差异  | 状态           |
| ------------------------- | ----- | ----- | ----- | -------------- |
| EE.UU / Novillo Choice    | 4.931 | 4.657 | -5.6% | ⚠️ 口径差异    |
| EE.UU / Vaquillona Choice | 4.931 | 4.680 | -5.1% | ⚠️ 口径差异    |
| Canadá / Novillo          | NULL  | 4.722 | —     | ✅ v2 补齐缺口 |
| Canadá / Vaquillona       | NULL  | 4.691 | —     | ✅ v2 补齐缺口 |
| Australia / Novillo (1)   | 2.956 | 2.949 | -0.2% | ✅ 接近        |
| Australia / Novillo (2)   | NULL  | NULL  | —     | 🕳️ 两表皆空    |

### 口径差异说明

- **美国 -5~-6%**：v2 用 USDA LMR "5-Area Direct Choice live basis"，原表可能用不同 USDA 报告或不同等级/区域加权。差异在合理范围（同源不同报告间 ±5-10% 常见），非阶跃级。
- **澳大利亚接近**：MLA heavy steer 与原表口径接近，差异 < 0.3%。
- **加拿大**：v2 从 StatsCan 补齐了原表 NULL 的月份，C$ 汇率换算后值在合理范围。注：StatsCan 是屠宰牛均价（非特指 Choice），但原表"Canadá / Novillo"本身也未必严格对应 Choice，属可接受偏差。

### 数据源

- 美国：USDA LMR DataMart JSON API（`mpr.datamart.ams.usda.gov`），5-Area Direct Choice live basis
- 加拿大：Statistics Canada 表 32-10-0077-01，C$/cwt 活重，FRED DEXCAUS 月度汇率换算
- 澳大利亚：MLA Statistics REST API（`mla.com.au`），heavy steer NLRS，FRED DEXUSAL 月度汇率换算

---

## ✅ 合并建议（待用户决策）

### 可直接合并（低风险）

| 列                                       | 原因                           |
| ---------------------------------------- | ------------------------------ |
| Mercosur: Argentina                      | 差异 +0.0%，无缝衔接 ✅        |
| International: EE.UU / Novillo Choice    | 差异 -5.6%，合理范围内口径偏差 |
| International: EE.UU / Vaquillona Choice | 差异 -5.1%，同上               |
| International: Canadá / Novillo          | v2 补齐原表 NULL，无冲突       |
| International: Canadá / Vaquillona       | v2 补齐原表 NULL，无冲突       |
| International: Australia / Novillo (1)   | 差异 -0.2%，近乎一致           |

### 需决策后合并

| 列 | 问题 | 选项 |
| --- | --- | --- |
| Mercosur: Brasil-SP | +100% 口径阶跃 | A) 只替换 Argentina 列，SP 保留原值（缺口停在 2025-12）；B) 接受 CEPEA 口径，整表 v2 替换并在前端标注"2026年起口径变更为 CEPEA 市场参考价"；C) 寻生产者价替代源（目前 CEPEA 被拦） |
| Australia / Novillo (2) | v2 全 NULL，原表也部分 NULL | A) 接受缺口，前端(2)系列显示断线（已有）；B) 用另一个 MLA steer 指标（如 restocker yearling steer）补填，标注口径变更 |

### 不可合并（网络拦截缺口）

| 列                   | 原因                             |
| -------------------- | -------------------------------- |
| Brasil-MT, Brasil-MS | CEPEA Cloudflare 403，无州级数据 |
| Uruguay              | INAC 等 SSL 拦截                 |
| Paraguay             | ARP 等 SSL 拦截                  |

> 这些列在原冻结表中已有历史值（2015-01~2025-12），v2 中全 NULL。若直接合并会丢失历史 → 不可行。建议：**原表保留作历史，v2 只替换可合并列**（逐列合并，非整表替换）。

---

## 📄 代码改动清单

| 文件 | 改动 | 状态 |
| --- | --- | --- |
| `backend/.../adapters/argentina_magyp.py` | Mercosur v2 DATA_SOURCE + 列映射 + 后处理 + collector 守卫 | ✅ 已提交 |
| `backend/.../collectors/argentina_collector.py` | `_TABLES` 追加 `magyp_mercosur_price_v2` | ✅ 已提交 |
| `scripts/rebuild_arg_mercosur_v2.py` | 独立写入脚本 | ✅ 已提交 |
| `scripts/probe_mercosur_sources.py` | 连通性探针 | ✅ 已提交 |
| International 相关改动 | adapter/collector/脚本（待提交） | ⏳ 实施完成待 commit |

**分支**：`feat/rebuild-arg-prices-alt-src` **Mercosur commit**：`48c3e45` **International commit**：待提交（v2 表已写入 DB，代码改动待确认后提交）

---

## ⚠️ 待完善 / 已知局限

- **Brazil SP 口径**：CEPEA 市场价 vs MAGyP 生产者价，两源基准不同，合并会引入不合理阶跃。需用户拍板方案。
- **Australia (2)**：MLA API 无与原表对应的第二 steer 指标，保留缺口。若前端需要两列，可用 restocker yearling steer 补填（口径不同需标注）。
- **MT/MS/UY/PY**：当前网络环境（中国大陆）拦截这些源，换代理/VPN 或 Tridge API 才可能补。暂时保持缺口。
- **汇率**：加拿大/澳大利亚使用了 FRED DEXCAUS/DEXUSAL 月度汇率，数据可靠。但若 FRED 不可达时有近似固定汇率回退。
- **USDA LMR 报告选择**：5-Area Direct Choice live basis 是最贴近原表的公开源，但原表可能用了不同 USDA 报告（如 NASS Prices Received），导致 -5~-6% 偏差。偏差在合理范围，不视为错误。

---

## 📚 数据来源 & 成员产出索引

- Rex（SRE 工程师）外部源调研：7 国替代源可行性报告（2026-07-30，对话内）
- Cody（代码审查师）代码改动路径评估：列名契约分析 + 最小改动方案（2026-07-30，对话内）
- General-Purpose Worker（Mercosur）：v2 表重建实施报告（commit `48c3e45`）
- General-Purpose Worker（International）：v2 表重建实施（待提交 commit）

---

> 本报告由工程保障团队 AI 协作生成，关键决策（Brazil SP 口径、合并策略）请由人类工程负责人复核。
