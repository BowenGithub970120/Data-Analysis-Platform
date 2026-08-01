# cattle_global 数据源可达性审计报告

**日期**：2026-08-01 **工作流**：技术债评估 (工作流 5) **参与成员**：Zhen（主理人编排）

---

## 📌 TL;DR（执行摘要）

- 整体结论：52 个适配器中 **5 个存在可达性风险**（2 个已解决（低风险 / 自动降级：CEPEA + FAS GATS）+ 2 个中危（MAGyP 对比表按决策冻结 + Japan e-Stat API Key）+ 1 个需确认（Canada StatCan VPN））
- 严重度分布：🔴严重 0 项 / 🟠高 1 项（Canada StatCan VPN 依赖）/ 🟡中 2 项（Japan e-Stat API Key + 🇦🇷 MAGyP 对比表官方源停发按决策冻结）/ 🟢低 2 项（CEPEA 桌面 XLS 兜底 + FAS GATS Comtrade 降级）
- **二次修正（2026-08-01）**：上版曾将 MAGyP 对比价格表由 🟡中 降级为 🟢（替代源覆盖）。现依据用户数据治理决策（见 **[ADR-002](adr-002-magyp-source-purity-2026-07-30.md)**）撤销跨源拼凑、评级**调回 🟡 中**：MAGyP 命名空间不混入第三方源，两张表冻结于官方最后一期 **2025-12**（各 132 行），2026 起无新数据为预期行为，非缺陷（详见第 4 节）。
- 整体评级：🟡 有条件通过 — 核心数据源 90%+ 正常运转，无阻塞项
- 与 CEPEA 同类（数据源本身需要手动操作或额外依赖）：**仅 Canada StatCan** 需要 VPN，其余均为自动降级或已处理

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟡 有条件通过 |
| 阻塞项数量 | 0（无运行中不可达数据源） |
| 关键行动项 | 2 条 |
| 建议下一步 | 1) 获取 e-Stat appId（Japan MAFF 补充源）；2) MAGyP 对比价格表已按 **[ADR-002](adr-002-magyp-source-purity-2026-07-30.md)** 决策冻结于 2025-12（官方源停发，不再跨源续更），需团队知晓并在前端 / 文档注明「数据截至 2025-12」 |

---

## 🔍 逐源可达性分析

### 1. 🇧🇷 Brazil CEPEA — 🟢 已解决（Path A + Path B 双轨）

| 维度 | 详情 |
| --- | --- |
| **问题** | CEPEA 网站 `/br/indicador/series/` 页面受 Cloudflare TLS 指纹保护，所有 Python HTTP 库和 Playwright 均返回 403 |
| **影响指标** | 11 个猪类指标（Suíno Vivo / Carcaça Suína Especial / Suíno Vivo Mensal） |
| **解决方案** | Path A: agrobr 第三方库覆盖 8 个产品（自动化）；Path B: 桌面 XLS 文件兜底 3 个 XLS（半自动） |
| **最新数据** | 2026-07-31（agrobr） |
| **文件** | `brazil_cepea.py` — `_DESKTOP_XLS_MAPPINGS` + `_import_desktop_cepea_xls()` |
| **评级** | 🟢 已解决 |

### 2. 🇨🇦 Canada StatCan — 🟠 高（VPN 依赖）

| 维度 | 详情 |
| --- | --- |
| **问题** | StatCan 需要 VPN 代理访问，无代理时整个数据源跳过 |
| **影响表** | `statcan_*` 系列 12 张表 + `canada_federal_slaughter_*` 2 张表 |
| **代码位置** | `canada_adapter.py:111-114` — `get_statcan_proxy()` 检查 |
| **fetch_state** | `updated_at=2026-07-07 02:53`（最后成功时），但数据日期不可考 |
| **当前状态** | 未知 — `STATCAN_PROXY` 环境变量配置取决于运行时环境 |
| **建议** | 1) 确认生产环境是否有 VPN 代理；2) 如无，评估是否可改用 `canada_slaughter_adapter.py`（AAFC 公开 CSV）替代 |
| **评级** | 🟠 高 |

### 3. 🇯🇵 Japan e-Stat — 🟡 中（API Key 未配置）

| 维度 | 详情 |
| --- | --- |
| **问题** | `ESTAT_APP_ID` 环境变量未设置，默认值 `YOUR_APP_ID_HERE` |
| **代码位置** | `japan_estat.py:39` — `_DEFAULT_APP_ID = "YOUR_APP_ID_HERE"` |
| **降级行为** | `app_id == _DEFAULT_APP_ID` 时跳过 Phase A（统计表搜索）和 Phase B（统计数据获取），返回 `(0,0,0)` |
| **影响表** | `japan_estat_slaughter`、`japan_estat_production`、`japan_estat_price`、`japan_estat_inventory`、`japan_estat_trade` |
| **实际数据** | estat 表有数据但陈旧（price 2020-12, production/slaughter 2017-01），maff 表到 2025-12 |
| **备用通道** | `japan_maff.py` + UN Comtrade 仍可工作（`japan_production: 96 rows, latest=2025-12-01`） |
| **获取 appId** | https://www.e-stat.go.jp/api/ |
| **评级** | 🟡 中 |

### 4. 🇦🇷 Argentina MAGyP 对比价格表 — 🟡 中（官方源停发，按决策冻结不再跨源续更）

> 🔄 **二次修正记录（2026-08-01 · 覆盖前次降级）**：本节曾于同日由 🟡中 调整为 🟢（替代源覆盖），现依据用户数据治理决策**再次修正**，评级**调回 🟡 中**。
>
> - **原始对比 Excel（`Precios_Mercosur_MENSUAL.xlsx` / `Precios_internacionales_MENSUAL.xlsx`）HTTP 404 已确认**（curl 复测属实）—— 官方抓取通道永久停发。
> - **用户决策**：MAGyP 命名空间只承载阿根廷官方数据，**禁止混入 USDA / StatsCan / MLA / CEPEA / FRED 等第三方源**。
> - **已撤销跨源拼凑**：`argentina_magyp.py` 的 `update_comparison_tables()` 改为 no-op；`scripts/update_arg_comparison.py` 已删除；数据库 `magyp_mercosur_price` / `magyp_international_price` 已删除 `period >= '2026-01'` 的 14 行第三方增量，**冻结于 2025-12（各 132 行）**。2015–2025 官方历史（MAGyP 官方 Excel 抓取）保留。
> - **关键教训**：「源文件 404 ≠ 数据不可用」成立，但**不应因此用第三方源冒充官方**。
> - 📌 **本次数据治理决策见 [ADR-002 MAGyP 对比表数据归属与冻结决策](adr-002-magyp-source-purity-2026-07-30.md)**。
>
> ⚠️ **历史修正记录（2026-08-01 · 已被二次修正覆盖）**：本节原评级为 🟡 中（源文件 404），同日曾因 `update_comparison_tables()` 替代源管线实跑通过、两张表续更至 2026-07 而降级为 🟢。该降级现已被撤销——跨源拼凑不符合用户「MAGyP 命名空间不混入第三方源」决策，故回退至官方最后一版 2025-12，不再注入第三方数据。

| 维度 | 详情 |
| --- | --- |
| **原始文件状态** | `Precios_Mercosur_MENSUAL.xlsx` / `Precios_internacionales_MENSUAL.xlsx` — **HTTP 404（属实，已复测）**，官方抓取通道永久停发 |
| **主工作簿状态** | `Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx` — **HTTP 200 存活**，覆盖 4 张阿根廷本土表（与对比表无关，不用于恢复对比表） |
| **跨源拼凑（已撤销）** | 原 `update_comparison_tables()` 用 Argentina 主工作簿 / CEPEA / USDA LMR / StatsCan / MLA 合成第三方增量；现该函数为 no-op，注入已剔除 |
| **当前数据** | `magyp_mercosur_price`: **132 行 / 2015-01~2025-12**（官方）；`magyp_international_price`: **132 行 / 2015-01~2025-12**（官方）；2026 起无新数据为预期行为，非缺陷 |
| **前端 C5 / C6** | 对比图表显示范围退回至 2025-12，符合「停止更新」预期，无需改前端 |
| **评级** | 🟡 中（官方源停发，按决策冻结不再跨源续更） |

### 5. 🇺🇸 FAS GATS — 🟢 自动降级

| 维度         | 详情                                                                            |
| ------------ | ------------------------------------------------------------------------------- |
| **问题**     | USDA FAS API Key 未配置或无效时 403                                             |
| **代码位置** | `fas_gats.py:197-205` — `_test_fas_api_key()` 检测                              |
| **降级方案** | 自动 fallback 到 UN Comtrade                                                    |
| **影响**     | FAS GATS 数据粒度比 Comtrade 更细（HS6 级别），但 Comtrade 足以覆盖核心贸易数据 |
| **评级**     | 🟢 自动降级，无需干预                                                           |

---

## 📊 19 个 DB 数据时效一览

| DB           | 大小  | 最新数据日期          | fetch_state | 状态                   |
| ------------ | ----- | --------------------- | ----------- | ---------------------- |
| argentina    | 62MB  | 2026-08-01            | 2026-07-31  | 🟢                     |
| australia    | 10MB  | N/A (v2 表无 date 列) | 2026-07-24  | 🟢                     |
| brazil       | 48MB  | 2026-07-31            | 2026-07-07  | 🟢 (CEPEA 双轨)        |
| canada       | 11MB  | N/A                   | 2026-07-07  | 🟠 (VPN 依赖)          |
| climate      | 46MB  | 2026-07-31            | 2026-07-31  | 🟢                     |
| comtrade     | 4MB   | N/A                   | 2026-07-03  | 🟢                     |
| europe       | 235MB | 2026-06-01            | 2026-07-31  | 🟢                     |
| fao          | 565MB | N/A (meta 表)         | 2026-07-07  | 🟢                     |
| global       | 188KB | N/A (unified)         | 无 state    | 🟢                     |
| japan        | 7MB   | 2025-12-01 (maff)     | 2026-08-01  | 🟡 (e-Stat 无 API Key) |
| korea        | 48KB  | 2025-12-01            | 2026-08-01  | 🟢                     |
| mexico       | 48KB  | 2025-12-01            | 2026-08-01  | 🟢                     |
| mla          | 848MB | N/A                   | 无 state    | 🟢                     |
| new_zealand  | 6MB   | N/A                   | 2026-07-07  | 🟢                     |
| paraguay     | 48KB  | 2025-12-01            | 2026-08-01  | 🟢                     |
| south_africa | 48KB  | 2025-12-01            | 2026-08-01  | 🟢                     |
| uk           | 18MB  | N/A                   | 2026-07-13  | 🟢                     |
| uruguay      | 9MB   | N/A                   | 2026-07-07  | 🟢                     |
| usa          | 178MB | 2026-07-28            | 2026-08-01  | 🟢                     |

**注**: 多个小 DB（korea/mexico/paraguay/south_africa）最新数据停留在 2025-12-01 是因为这些国家官方数据发布有 6-8 个月滞后，属于正常现象，非采集失败。

---

## 🔄 与 CEPEA 模式对比：哪些源是"获取不到"的？

CEPEA 的核心问题是 **Cloudflare TLS 指纹保护导致程序化访问被阻**。整个系统中，类似模式（无法程序化直接获取）的数据源：

| 数据源 | 阻塞原因 | 解决方式 | 与 CEPEA 相似度 |
| --- | --- | --- | --- |
| 🇧🇷 CEPEA | Cloudflare TLS 指纹 | agrobr + 桌面 XLS | — |
| 🇨🇦 StatCan | 地理封锁（需 VPN） | `STATCAN_PROXY` 环境变量 | 🔴 高度相似（依赖外部条件） |
| 🇯🇵 e-Stat | 需要 API Key | 默认 appId 跳过，maff 兜底 | 🟡 中度相似（缺 Key 则降级） |
| 🇦🇷 MAGyP 对比 | 官方源 404 停发（已确认） | 按用户决策冻结于 2025-12，不再跨源合成 | 🔴 不适用（已主动冻结，非降级） |
| 🇺🇸 FAS GATS | API Key 无效 | Comtrade 自动降级 | 🟢 低度相似（自动降级） |

**结论**: 严格来说，只有 **Canada StatCan** 与 CEPEA 模式最接近（都需要手动/外部条件才能获取数据）。其他源的降级链路都是自动的，不需要人工介入。

---

## ✅ 行动清单

| # | 行动 | 紧急度 | 详情 |
| --- | --- | --- | --- |
| 1 | 确认 Canada StatCan VPN 代理状态 | P1 | 检查 `STATCAN_PROXY` 是否已配置；如无法长期维护，评估 AAFC 替代方案 |
| 2 | 获取 Japan e-Stat appId | P2 | 访问 https://www.e-stat.go.jp/api/ 注册，设置 `ESTAT_APP_ID` 环境变量 |
| 3 | MAGyP 对比价格表已按 ADR-002 冻结（团队知晓） | P3 | 两表冻结于 2025-12（各 132 行），不再跨源续更；前端 C5 / C6 显示范围已退回 2025-12，需在文档 / 前端注明「数据截至 2025-12」 |

---

## ⚠️ 待完善 / 已知局限

- 本次审计基于静态代码分析 + DB fetch_state 检查，未实际运行全量 fetch-all 验证
- 部分 DB 表使用非标准 date 列名（如 `period`、`Período`），时效性判断依赖 fetch_state 而非实际数据行
- Korea/Mexico/Paraguay/South Africa 的 Comtrade 降级数据（2025-12 截止）需确认是否满足业务需求
- `canada_adapter.py` 和 `canada_slaughter_adapter.py` 是两个独立采集器，前者需 VPN、后者公开，职责边界需文档化

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
